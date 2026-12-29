"""定时任务的宿主侧：任务校验、会话执行器与视图。

纯逻辑（表达式 / 到期 / 记录）在 `mini_harness.schedule`；这一层只做三件宿主才有的事：
把任务定义变成一次会话（工作区与 provider 取自任务）、把结果读成成功/失败、把状态转成
界面能用的视图。权限三项默认全关，打开任何一项都要宿主启动期先放行（ADR-0071）。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from mini_harness.cli.provider_store import (
    LOCAL_TOKEN_PLACEHOLDER,
    TOKEN_ENV_NAME,
    ProviderStore,
    find,
)
from mini_harness.credentials import CredentialFailure, Credentials, detect_keychain
from mini_harness.events import LogReadFailure, read_events
from mini_harness.schedule.expressions import ScheduleError, parse_schedule, parse_timezone
from mini_harness.schedule.model import Permissions, ScheduledTask, build_task
from mini_harness.schedule.runtime import RunResult, Scheduler
from mini_harness.schedule.store import ScheduleStore
from mini_harness.session.assembly import EXIT_INVALID_ARGUMENT, AssemblyRequest, Failure
from mini_harness.session.host import (
    SESSION_ENDED,
    HostSession,
    HostState,
    close_session,
    create_session,
    submit_message,
)

TASK_FIELDS = frozenset(
    {
        "name",
        "prompt",
        "kind",
        "expression",
        "timezone",
        "workspace",
        "provider_id",
        "permissions",
        "enabled",
    }
)
_STOP_OK = "MODEL_COMPLETED"


def make_scheduler(state: HostState, environ: Mapping[str, str]) -> Scheduler:
    """宿主启动时装配一个调度器：存储与执行器都按宿主的配置目录与环境变量走。"""
    return Scheduler(
        store=ScheduleStore.for_environ(environ),
        runner=lambda task: run_task(state, environ, task),
        clock=lambda: datetime.now(UTC),
    )


async def run_task(state: HostState, environ: Mapping[str, str], task: ScheduledTask) -> RunResult:
    """一次触发：新建会话 → 投递带 `trigger` 的消息 → 等轮结束 → 收尾。"""
    resolved = _request_for(state, environ, task)
    if isinstance(resolved, Failure):
        return RunResult.failure(resolved.code)
    request, run_environ = resolved
    created = create_session(state, request, run_environ)
    if isinstance(created, Failure):
        return RunResult.failure(created.code)
    handle = created
    accepted = submit_message(handle, task.prompt, trigger={"kind": "schedule", "id": task.id})
    if isinstance(accepted, Failure):
        close_session(handle)
        return RunResult.failure(accepted.code)
    turn = handle.task
    if turn is not None:
        await turn
    session_id = handle.log.session_id
    stop_reason = _stop_reason(handle)
    if handle.status != SESSION_ENDED:
        # 跑完就关：`MAX_SESSIONS` 只数还在跑的会话，不关的话第四次运行之后建不出新会话。
        close_session(handle)
    if stop_reason == _STOP_OK and not handle.ended_by_failure:
        return RunResult.success(session_id)
    return RunResult.failure(stop_reason or "NO_TURN_END", session_id)


def _request_for(
    state: HostState, environ: Mapping[str, str], task: ScheduledTask
) -> tuple[AssemblyRequest, Mapping[str, str]] | Failure:
    """任务定义 → 装配请求；`provider_id` 为空表示跟随宿主默认 provider。"""
    fixed = state.fixed_workspace
    if fixed is not None and task.workspace != str(fixed):
        return _bad(f"远程会话的工作区由启动期固定为 {fixed}")
    request = replace(
        state.defaults,
        workspace=task.workspace,
        sandbox="danger-full-access" if task.permissions.danger_full_access else "workspace-write",
        approval="auto" if task.permissions.auto_approval else "ask",
        network_access=task.permissions.network,
    )
    if task.provider_id == "":
        return request, environ
    records, _ = ProviderStore.for_environ(environ).load()
    record = find(records, task.provider_id)
    if record is None:
        return _bad(f"没有 provider {task.provider_id}")
    if record.base_url == "" or record.model == "":
        return _bad(f"provider {task.provider_id} 还没有默认模型")
    if record.token != "":
        api_key_env = TOKEN_ENV_NAME
        run_environ: Mapping[str, str] = {**environ, TOKEN_ENV_NAME: record.token}
    else:
        current = Credentials(
            environ=environ,
            api_key_file=state.defaults.api_key_file,
            keychain=detect_keychain(),
        ).resolve(record.api_key_env)
        if isinstance(current, CredentialFailure):
            return Failure(current.code, current.detail, EXIT_INVALID_ARGUMENT)
        if isinstance(current, str):
            api_key_env = record.api_key_env
            run_environ = environ
        elif record.mode == "custom":
            api_key_env = TOKEN_ENV_NAME
            run_environ = {**environ, TOKEN_ENV_NAME: LOCAL_TOKEN_PLACEHOLDER}
        else:
            api_key_env = record.api_key_env
            run_environ = environ
    bound = replace(
        request,
        provider=record.provider,
        base_url=record.base_url,
        model=record.model,
        api_key_env=api_key_env,
        proxy=record.proxy or None,
        vision=record.vision,
    )
    return bound, run_environ


def _stop_reason(handle: HostSession) -> str | None:
    """最后一轮的 `turn/end.stop_reason`；读不出日志就没有。"""
    events = read_events(handle.log.path)
    if isinstance(events, LogReadFailure):
        return None
    for event in reversed(events):
        if event.type == "turn/end":
            value = event.payload.get("stop_reason")
            return value if isinstance(value, str) else None
    return None


def task_from_body(
    state: HostState, environ: Mapping[str, str], body: object
) -> ScheduledTask | Failure:
    """新建：九个字段里除 `enabled` / `permissions` 外都必需；先全校验再落盘。"""
    fields = _fields(body)
    if isinstance(fields, Failure):
        return fields
    missing = sorted(TASK_FIELDS - {"permissions", "enabled"} - set(fields))
    if missing:
        return _bad(f"缺少字段：{' / '.join(missing)}")
    values: dict[str, str] = {}
    for key in ("name", "prompt", "kind", "expression", "timezone", "workspace", "provider_id"):
        value = fields[key]
        if not isinstance(value, str):
            return _bad(f"{key} 必须是字符串")
        values[key] = value
    for key in ("name", "prompt"):
        if not values[key].strip():
            return _bad(f"{key} 不能为空")
    enabled = fields.get("enabled", True)
    if not isinstance(enabled, bool):
        return _bad("enabled 必须是布尔值")
    permissions = permissions_of(fields.get("permissions"), state)
    if isinstance(permissions, Failure):
        return permissions
    workspace = _workspace(state, values["workspace"])
    if isinstance(workspace, Failure):
        return workspace
    checked = _provider_check(environ, values["provider_id"])
    if isinstance(checked, Failure):
        return checked
    try:
        task = build_task(
            name=values["name"].strip(),
            prompt=values["prompt"],
            kind=values["kind"],
            expression=values["expression"],
            timezone_name=values["timezone"],
            workspace=values["workspace"],
            provider_id=values["provider_id"],
            permissions=permissions,
            now=datetime.now(UTC),
        )
    except ScheduleError as error:
        return _bad(str(error))
    task.enabled = enabled
    return task


def patch_task(
    state: HostState,
    environ: Mapping[str, str],
    task: ScheduledTask,
    body: object,
) -> Failure | None:
    """编辑 / 启停：只改给出的键；任一校验失败时一条字段都不动。"""
    fields = _fields(body)
    if isinstance(fields, Failure):
        return fields
    if not fields:
        return _bad("请求体里没有任何要改的字段")
    candidate = {
        "name": task.name,
        "prompt": task.prompt,
        "kind": task.kind,
        "expression": task.expression,
        "timezone": task.timezone,
        "workspace": task.workspace,
        "provider_id": task.provider_id,
    }
    for key in ("name", "prompt", "kind", "expression", "timezone", "workspace", "provider_id"):
        if key not in fields:
            continue
        value = fields[key]
        if not isinstance(value, str):
            return _bad(f"{key} 必须是字符串")
        candidate[key] = value
    for key in ("name", "prompt"):
        if not candidate[key].strip():
            return _bad(f"{key} 不能为空")
    enabled = fields.get("enabled", task.enabled)
    if not isinstance(enabled, bool):
        return _bad("enabled 必须是布尔值")
    permissions = task.permissions
    if "permissions" in fields:
        checked = permissions_of(fields["permissions"], state)
        if isinstance(checked, Failure):
            return checked
        permissions = checked
    if "workspace" in fields:
        workspace = _workspace(state, candidate["workspace"])
        if isinstance(workspace, Failure):
            return workspace
    if "provider_id" in fields:
        provider = _provider_check(environ, candidate["provider_id"])
        if isinstance(provider, Failure):
            return provider
    try:
        parse_schedule(candidate["kind"], candidate["expression"])
        parse_timezone(candidate["timezone"])
    except ScheduleError as error:
        return _bad(str(error))
    rescheduled = (task.kind, task.expression, task.timezone) != (
        candidate["kind"],
        candidate["expression"],
        candidate["timezone"],
    )
    task.name = candidate["name"].strip()
    task.prompt = candidate["prompt"]
    task.kind = candidate["kind"]
    task.expression = candidate["expression"]
    task.timezone = candidate["timezone"]
    task.workspace = candidate["workspace"]
    task.provider_id = candidate["provider_id"]
    task.permissions = permissions
    task.enabled = enabled
    if rescheduled:
        # 换了表达式/时区就从现在起算，不拿旧表达式的计划时刻补跑。
        task.last_slot = datetime.now(UTC).isoformat()
    # 任何成功 PATCH 都清零连续失败与暂停原因：改内容就是「重新开始」的信号（host-api spec）。
    task.consecutive_failures = 0
    task.paused_reason = None
    return None


def permissions_of(value: object, state: HostState) -> Permissions | Failure:
    """三项权限：缺省全关；打开危险全权限 / 自动批准要宿主启动期先放行。"""
    if value is None:
        return Permissions()
    if not isinstance(value, Mapping):
        return _bad("permissions 必须是对象")
    unknown = sorted(set(value) - {"danger_full_access", "auto_approval", "network"})
    if unknown:
        return _bad(f"permissions 里有不认识的键：{' / '.join(str(key) for key in unknown)}")
    flags: dict[str, bool] = {}
    for key in ("danger_full_access", "auto_approval", "network"):
        flag = value.get(key, False)
        if not isinstance(flag, bool):
            return _bad(f"permissions.{key} 必须是布尔值")
        flags[key] = flag
    permissions = Permissions(
        danger_full_access=flags["danger_full_access"],
        auto_approval=flags["auto_approval"],
        network=flags["network"],
    )
    if permissions.danger_full_access and not state.allow_danger_full_access:
        return _bad("宿主没有 --allow-danger-full-access，定时任务不能开完全访问")
    if permissions.auto_approval and not state.allow_auto_approval:
        return _bad("宿主没有 --allow-auto-approval，定时任务不能开自动批准")
    return permissions


def task_view(scheduler: Scheduler, task: ScheduledTask) -> dict[str, object]:
    return {
        "id": task.id,
        "name": task.name,
        "prompt": task.prompt,
        "kind": task.kind,
        "expression": task.expression,
        "timezone": task.timezone,
        "workspace": task.workspace,
        "provider_id": task.provider_id,
        "permissions": task.permissions.payload(),
        "enabled": task.enabled,
        "created_at": task.created_at,
        "next_run_at": scheduler.next_run_at(task),
        "last_run": None if task.last_run is None else task.last_run.payload(),
        "consecutive_failures": task.consecutive_failures,
        "paused_reason": task.paused_reason,
    }


def _fields(body: object) -> dict[str, object] | Failure:
    if not isinstance(body, Mapping):
        return _bad("请求体必须是 JSON 对象")
    unknown = sorted(set(body) - TASK_FIELDS)
    if unknown:
        return _bad(f"请求体里有不认识的字段：{' / '.join(str(key) for key in unknown)}")
    return dict(body)


def _workspace(state: HostState, workspace: str) -> Failure | None:
    fixed = state.fixed_workspace
    if fixed is not None and workspace != str(fixed):
        return _bad(f"远程会话的工作区由启动期固定为 {fixed}")
    path = Path(workspace)
    if not path.is_absolute():
        return _bad("workspace 必须是绝对路径")
    if not path.is_dir():
        return _bad(f"workspace 不存在或不是目录：{workspace}")
    return None


def _provider_check(environ: Mapping[str, str], provider_id: str) -> Failure | None:
    """空串是「跟随宿主默认 provider」；给了 id 就必须存在且已配模型。"""
    if provider_id == "":
        return None
    records, _ = ProviderStore.for_environ(environ).load()
    record = find(records, provider_id)
    if record is None:
        return _bad(f"没有 provider {provider_id}")
    if record.base_url == "" or record.model == "":
        return _bad(f"provider {provider_id} 还没有默认模型")
    return None


def _bad(detail: str) -> Failure:
    return Failure("INVALID_ARGUMENT", detail, EXIT_INVALID_ARGUMENT)
