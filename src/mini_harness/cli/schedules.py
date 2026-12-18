"""定时任务的宿主侧：任务校验、会话执行器与视图。

纯逻辑（表达式 / 到期 / 记录）在 `mini_harness.schedule`；这一层只做三件宿主才有的事：
把任务定义变成一次会话（工作区与 provider 取自任务）、把结果读成成功/失败、把状态转成
界面能用的视图。权限三项默认全关，打开任何一项都要宿主启动期先放行（ADR-0071）。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime

from mini_harness.cli.provider_store import (
    LOCAL_TOKEN_PLACEHOLDER,
    TOKEN_ENV_NAME,
    ProviderStore,
    find,
)
from mini_harness.events import LogReadFailure, read_events
from mini_harness.schedule.model import ScheduledTask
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
    bound = replace(
        request,
        provider=record.provider,
        base_url=record.base_url,
        model=record.model,
        api_key_env=TOKEN_ENV_NAME,
        proxy=record.proxy or None,
        vision=record.vision,
    )
    return bound, {**environ, TOKEN_ENV_NAME: record.token or LOCAL_TOKEN_PLACEHOLDER}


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


def _bad(detail: str) -> Failure:
    return Failure("INVALID_ARGUMENT", detail, EXIT_INVALID_ARGUMENT)
