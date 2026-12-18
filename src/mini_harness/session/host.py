"""宿主运行时状态：一个进程持有的会话表（H1 design D3）。

这一层只放「服务比会话活得久」需要的东西：服务器级默认设置、会话上限、许可开关。
单个会话的队列 / 取消 / 审批在 `HostSession` 里；HTTP 路由在 `cli/host.py`。
"""

from __future__ import annotations

import asyncio
import os
import uuid
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from mini_harness.attachments import AttachmentStore, StoredAttachment, default_root
from mini_harness.commands import RESERVED, execute_command
from mini_harness.components import with_approval
from mini_harness.events import (
    EventLog,
    EventRecord,
    LogReadFailure,
    LogWriteFailure,
    read_events,
)
from mini_harness.events.fold import Message
from mini_harness.goals import GoalRound
from mini_harness.loop import (
    APPROVAL_MODES,
    ENTRY_HOST,
    PROVIDER_NAMES,
    PROVIDER_PRESETS,
    SANDBOX_LEVELS,
    STOP_MODEL_COMPLETED,
    STOP_REASONS,
    ProviderEndpoint,
    SessionEnv,
    SessionSettings,
    end_session,
    next_goal_round,
    run_turn,
    settle_turn,
    start_session,
)
from mini_harness.loop.settings import ApprovalMode, SandboxLevel
from mini_harness.provider.contract import Provider, ProviderFailure
from mini_harness.session.assembly import (
    EXIT_INTERNAL_ERROR,
    EXIT_INVALID_ARGUMENT,
    AssemblyRequest,
    Failure,
    Prepared,
    ProviderBuildFailure,
    assemble,
    build_provider,
)
from mini_harness.session.stream import SessionStream
from mini_harness.skill_providers import skills_view
from mini_harness.skills import Skill, skill_content_body
from mini_harness.tools.fences import ApprovalDecision
from mini_harness.tools.write_deny import WriteDenyProvider

# 同时在跑的会话上限（H1 spec：默认 4）。
MAX_SESSIONS = 4
# 审批等待上限（H1 spec：默认 300 s）；超时塌成 UNAVAILABLE，不默认批准。
# `0` 表示无限等待（OQ18）；健康快照按原值如实报告，未来的 `--approval-timeout` 接上它。
APPROVAL_TIMEOUT_SECONDS = 300.0
# 每个会话的排队深度：忙碌时最多再排一条消息，`/health` 的 capabilities 如实报告。
QUEUE_DEPTH = 1
# 每个 SSE 连接的 durable 事件订阅队列上限（host-single-user-remote）：
# 超过就断开该读者，不反压日志追加。
EVENT_QUEUE_MAX = 1024

# 会话状态：只有这三个值（H1 spec）。
SessionStatus = Literal["idle", "running", "ended"]
SESSION_IDLE: SessionStatus = "idle"
SESSION_RUNNING: SessionStatus = "running"
SESSION_ENDED: SessionStatus = "ended"


SESSION_TITLE_LIMIT = 80
TITLE_ELLIPSIS = "…"
# 标题的模型总结（A③ 的补充）：另发一次请求，5 s 内没有可用结果就保持派生标题。
TITLE_TIMEOUT_SECONDS = 5.0
# 壳等标题的上限：比 `TITLE_TIMEOUT_SECONDS` 多一格，让任务先自己收口再回。
TITLE_WAIT_SECONDS = 6.0
# 标题不进日志：持久化在 `<日志>.title`，启动扫描优先读它（A③ 仍以日志为事件真源）。
TITLE_FILE_SUFFIX = ".title"
TITLE_SYSTEM_PROMPT = (
    "用不超过 20 个字概括用户要解决的问题，只输出标题本身，不要引号、句号或任何解释。"
)
# 模型爱加的中英文引号与句末标点：用码点写，避免 ruff 把全角符号当成混淆字符（RUF001）。
_TITLE_WRAPPERS = "\"'\u201c\u201d\u2018\u2019\u300c\u300d\u300e\u300f\u300a\u300b"
_TITLE_TRAILERS = ".\u3002!\uff01?\uff1f"


def derive_title(*candidates: object, session_id: str) -> str:
    """首条消息 / 开场提示折叠空白后截 80 码点；全空回落 id 前 8 位（A③）。"""
    for candidate in candidates:
        if not isinstance(candidate, str):
            continue
        text = " ".join(candidate.split())
        if not text:
            continue
        if len(text) <= SESSION_TITLE_LIMIT:
            return text
        return text[:SESSION_TITLE_LIMIT] + TITLE_ELLIPSIS
    return session_id[:8]


def _is_human_message(record: EventRecord) -> bool:
    """`user/message` 里只有人打的是候选：注入来源是字符串，目标轮次是 `kind == "goal"`。"""
    if record.type != "user/message":
        return False
    source = record.payload.get("source")
    if source is None:
        return True
    return isinstance(source, dict) and source.get("kind") == "user"


def _first_human_message_text(records: Sequence[EventRecord]) -> str | None:
    """首条人类消息的正文；技能命令回取 `command/run.raw_input`（与派生标题同一个源）。"""
    for position, record in enumerate(records):
        if not _is_human_message(record):
            continue
        content = record.payload.get("content")
        if not isinstance(content, str):
            return None
        command = next(
            (prior for prior in reversed(records[:position]) if prior.type == "command/run"),
            None,
        )
        if command is not None:
            name = command.payload.get("name")
            raw = command.payload.get("raw_input")
            if (
                isinstance(name, str)
                and isinstance(raw, str)
                and content.startswith(f'<skill_content name="{name}">')
            ):
                return raw
        return content
    return None


def _title_from_records(records: Sequence[EventRecord], *, session_id: str) -> str:
    """从日志派生标题：首条人类消息（技能展开体回取 `command/run.raw_input`）→ prompt → id。"""
    start = next((record for record in records if record.type == "session/start"), None)
    prompt = start.payload.get("prompt") if start is not None else None
    return derive_title(_first_human_message_text(records), prompt, session_id=session_id)


def _title_file(log_path: Path) -> Path:
    return log_path.with_name(log_path.name + TITLE_FILE_SUFFIX)


def _stored_title(log_path: Path) -> str | None:
    """模型总结出来的标题（sidecar）；读不出或为空按没有处理，回落派生标题。"""
    try:
        title = _title_file(log_path).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return title or None


def _store_title(log_path: Path, title: str) -> None:
    """标题不进日志：另写 `<日志>.title`；写不进去只丢持久化，不影响会话（A③）。"""
    try:
        _title_file(log_path).write_text(title, encoding="utf-8")
    except OSError:
        return


def _clean_generated_title(raw: str) -> str | None:
    """模型的回答收拾成一行标题：去引号与句末标点，超长按派生标题的同一条上限截断。"""
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    if not lines:
        return None
    text = " ".join(lines[0].split()).strip(_TITLE_WRAPPERS)
    text = text.rstrip(_TITLE_TRAILERS)
    if not text:
        return None
    if len(text) <= SESSION_TITLE_LIMIT:
        return text
    return text[:SESSION_TITLE_LIMIT] + TITLE_ELLIPSIS


def _session_entry(
    *,
    session_id: str,
    title: str,
    status: str,
    workspace: str,
    created_at: str,
    last_seq: int,
    turns: int,
    parent_session_id: str | None,
    depth: int,
) -> dict[str, object]:
    """列表与详情共用的一条形状（M12 加父子字段）：启动扫描、子会话登记、活句柄都用它。"""
    return {
        "session_id": session_id,
        "title": title,
        "status": status,
        "workspace": workspace,
        "created_at": created_at,
        "last_seq": last_seq,
        "turns": turns,
        "parent_session_id": parent_session_id,
        "depth": depth,
    }


def _session_dir_of(defaults: AssemblyRequest) -> Path:
    return Path(defaults.session_dir) if defaults.session_dir else Path.cwd() / "sessions"


def _scan_session_index(defaults: AssemblyRequest) -> dict[str, dict[str, object]]:
    """启动时扫 session 目录，只索引尾部闭合（末条是 `session/end`）的日志。

    「尾部闭合」而不是「含 session/end」：resume 之后日志会在旧收尾记录后面续写，
    若进程再次硬杀，尾部未闭合但整份日志里仍有旧 `session/end`——那种日志不该能
    经 Host resume 静默续写（缺口留给 CLI `--resume`）。
    """
    session_dir = _session_dir_of(defaults)
    index: dict[str, dict[str, object]] = {}
    if not session_dir.is_dir():
        return index
    for path in sorted(session_dir.glob("*.jsonl")):
        records = read_events(path)
        if isinstance(records, LogReadFailure) or not records:
            continue
        start = next((record for record in records if record.type == "session/start"), None)
        if start is None or records[-1].type != "session/end":
            continue
        session_id = path.stem
        turns = sum(1 for record in records if record.type == "turn/start")
        index[session_id] = _session_entry(
            session_id=session_id,
            title=_stored_title(path) or _title_from_records(records, session_id=session_id),
            status=SESSION_ENDED,
            workspace=str(start.payload.get("workspace", "")),
            created_at=start.ts,
            last_seq=records[-1].seq,
            turns=turns,
            parent_session_id=start.payload.get("parent_session_id"),
            depth=int(start.payload.get("depth", 0)),
        )
    return index


def register_child_session(state: HostState, env: SessionEnv) -> None:
    """子会话收尾时登记进列表（M12 design D7）：它已经结束，只读，单独一条日志。

    父 SSE 流不转发子流：这里只登记列表条目，不订阅事件、也不进父会话的队列。
    读不出日志就登记不了——那也不该把父轮拖垮（调用方吞掉异常）。
    """
    records = read_events(env.log.path)
    if isinstance(records, LogReadFailure) or not records:
        return
    state.index[env.log.session_id] = _session_entry(
        session_id=env.log.session_id,
        title=_title_from_records(records, session_id=env.log.session_id),
        status=SESSION_ENDED,
        workspace=str(env.settings.workspace.resolve()),
        created_at=records[0].ts,
        last_seq=env.log.last_seq,
        turns=sum(1 for record in records if record.type == "turn/start"),
        parent_session_id=env.settings.parent_session_id,
        depth=env.settings.depth,
    )


@dataclass(frozen=True)
class CommandResponse:
    """一条命令的结果：给客户端的文本、ok 与执行之后的游标。"""

    ok: bool
    text: str
    cursor: int


def visible_skills(handle: HostSession) -> tuple[Skill, ...]:
    """命令面与模型目录同源：直接读会话组件目录的快照。"""
    return skills_view(handle.env.components.skill)


def run_command(handle: HostSession, name: str, arguments: str) -> CommandResponse | Failure:
    """执行一条命令：写 `command/run` + `command/done`，不开轮、不建模型消息（M14）。"""
    if handle.status == SESSION_ENDED:
        return Failure("SESSION_NOT_FOUND", "会话已经结束", EXIT_INVALID_ARGUMENT)
    if name == "plan" and handle.status == SESSION_RUNNING:
        return Failure("SESSION_BUSY", "会话运行中不能切换计划模式", EXIT_INVALID_ARGUMENT)
    if name not in RESERVED:
        return Failure("UNKNOWN_COMMAND", f"未知命令：{name}", EXIT_INVALID_ARGUMENT)
    records = read_events(handle.log.path)
    command_id = uuid.uuid4().hex
    # 命令执行前的武装位：`/goal resume` 只在「从假翻到真」时立刻驱动下一轮。
    was_armed = handle.env.goal_runtime.armed
    # `command/run` 先落：`/goal` 的 `goal/updated` 排在它之后，回放时因果不倒置。
    handle.log.append(
        "command/run",
        {"command_id": command_id, "name": name, "raw_input": f"/{name} {arguments}".rstrip()},
    )
    outcome = execute_command(
        name,
        arguments,
        handle.env.components.skill,
        [] if isinstance(records, LogReadFailure) else records,
        handle.env,
    )
    assert outcome is not None  # RESERVED 与 execute_command 的已知集合同源
    handle.log.append(
        "command/done", {"command_id": command_id, "ok": outcome.ok, "text": outcome.text}
    )
    if outcome.plan_active is not None:
        written = handle.log.append("plan/mode", {"active": outcome.plan_active})
        if isinstance(written, LogWriteFailure):
            return Failure("INTERNAL", "计划状态写不进日志", EXIT_INTERNAL_ERROR)
    if (
        name == "goal"
        and arguments.strip() == "resume"
        and outcome.ok
        and not was_armed
        and handle.status == SESSION_IDLE
    ):
        # 与 chat 的 D12 对齐：命令把武装位放开之后立刻开下一轮，不等客户端再 POST 一条。
        goal_round = next_goal_round(handle.env)
        if goal_round is not None:
            _begin_turn(handle, None, goal_round)
    return CommandResponse(ok=outcome.ok, text=outcome.text, cursor=handle.last_seq)


# 会话记录里只有 `api_key_env` 的名字，没有密钥。进程环境缺这个名字时按端点回查
# provider 仓库：provider 引用型会话的 `/model` 与跨重启 resume 都靠它补 token。
ProviderTokenLookup = Callable[[str, "str | None", "str | None"], "str | None"]


def _with_provider_token(
    environ: Mapping[str, str],
    *,
    lookup: ProviderTokenLookup | None,
    key_env: object,
    provider: object,
    base_url: object,
    model: object,
) -> Mapping[str, str]:
    """`api_key_env` 在环境里缺值时，用端点回查到的 token 补进这份环境。"""
    if lookup is None or not isinstance(key_env, str) or key_env == "":
        return environ
    if key_env in environ or not isinstance(provider, str):
        return environ
    token = lookup(
        provider,
        base_url if isinstance(base_url, str) else None,
        model if isinstance(model, str) else None,
    )
    if not token:
        return environ
    return {**environ, key_env: token}


# 会话内模型选择端点只认这八个键（host-api「会话内模型选择端点」）；`proxy` 等一律拒。
MODEL_SELECTION_KEYS = frozenset(
    {"provider", "model", "base_url", "api_key_env", "window", "reserve", "fixture", "vision"}
)


@dataclass(frozen=True)
class QueuedMessage:
    """队列里的一条人类消息：正文与附件定位符一起排队，出队时逐字段还原。"""

    content: str
    attachments: tuple[StoredAttachment, ...] = ()


@dataclass(frozen=True)
class ModelSelection:
    """解析后的完整选择（进程内）；`fixture` 只在 mock 下有值。"""

    provider: str
    model: str | None
    base_url: str | None
    api_key_env: str | None
    window: int
    reserve: int
    fixture: str | None
    vision: bool


@dataclass(frozen=True)
class PendingSelection:
    """已经建好的替换件，等下一个轮边界装到 `env` 上（design §2）。"""

    provider: Provider
    provider_name: str
    endpoint: ProviderEndpoint | None
    window: int
    reserve: int
    fixture: str | None
    vision: bool


@dataclass(frozen=True)
class HotProviderConfig:
    """provider 记录在轮边界的样子：与 `/model` 的选择同形，`token` 已换成可用值。

    只由宿主层构造（它才读得到 provider 仓库）；会话层只负责「变了就排进下一轮」。
    """

    provider: str
    base_url: str
    model: str
    proxy: str
    token: str
    vision: bool


def _selection_text(body: Mapping[str, object], key: str) -> str | Failure | None:
    """请求体里的一个字符串键：缺省是 `None`（这一层没给），非字符串或空串是坏形状。"""
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        return Failure("INVALID_ARGUMENT", f"{key} 必须是非空字符串", EXIT_INVALID_ARGUMENT)
    return value


def _selection_window(body: Mapping[str, object], key: str, fallback: int) -> int | Failure:
    """`window` / `reserve`：缺省保持会话当前值；给出时必须是正整数。"""
    value = body.get(key)
    if value is None:
        return fallback
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return Failure("INVALID_ARGUMENT", f"{key} 必须是正整数", EXIT_INVALID_ARGUMENT)
    return value


def select_model(
    state: HostState,
    handle: HostSession,
    body: Mapping[str, object],
    environ: Mapping[str, str],
) -> ModelSelection | Failure:
    """解析 → 校验 → 当场建 `Provider` → 写入 `handle.pending`（design §2）。

    校验失败只返回 `Failure`：`pending` 与 `env` 都不动，回落到任何默认都不是这里的选项。
    """
    unknown = set(body) - MODEL_SELECTION_KEYS
    if unknown:
        return Failure(
            "INVALID_ARGUMENT",
            f"不接受的键：{' / '.join(sorted(unknown))}",
            EXIT_INVALID_ARGUMENT,
        )
    current = handle.settings
    raw_provider = body.get("provider")
    if raw_provider is not None and (not isinstance(raw_provider, str) or not raw_provider):
        return Failure("INVALID_ARGUMENT", "provider 必须是非空字符串", EXIT_INVALID_ARGUMENT)
    provider_name = current.provider_name if raw_provider is None else raw_provider
    if provider_name not in PROVIDER_NAMES:
        return Failure(
            "MODEL_UNAVAILABLE",
            f"未知 provider {provider_name}：只接受 {' / '.join(PROVIDER_NAMES)}",
            EXIT_INVALID_ARGUMENT,
        )
    same_provider = provider_name == current.provider_name
    given_model = _selection_text(body, "model")
    if isinstance(given_model, Failure):
        return given_model
    given_base_url = _selection_text(body, "base_url")
    if isinstance(given_base_url, Failure):
        return given_base_url
    given_key_env = _selection_text(body, "api_key_env")
    if isinstance(given_key_env, Failure):
        return given_key_env
    given_fixture = _selection_text(body, "fixture")
    if isinstance(given_fixture, Failure):
        return given_fixture
    window = _selection_window(body, "window", current.window)
    if isinstance(window, Failure):
        return window
    reserve = _selection_window(body, "reserve", current.reserve)
    if isinstance(reserve, Failure):
        return reserve
    raw_vision = body.get("vision")
    if raw_vision is not None and not isinstance(raw_vision, bool):
        return Failure("INVALID_ARGUMENT", "vision 必须是布尔值", EXIT_INVALID_ARGUMENT)
    vision = current.vision if raw_vision is None else raw_vision
    if window <= reserve:
        return Failure(
            "INVALID_ARGUMENT",
            f"window 必须大于 reserve：window={window}、reserve={reserve}",
            EXIT_INVALID_ARGUMENT,
        )

    endpoint: ProviderEndpoint | None
    fixture: str | None
    if provider_name == "mock":
        endpoint = None
        if given_model or given_base_url or given_key_env:
            return Failure(
                "INVALID_ARGUMENT",
                "provider mock 不使用 model / base_url / api_key_env",
                EXIT_INVALID_ARGUMENT,
            )
        # fixture 的解析顺序：请求体 → 会话当前 mock 选择 → 宿主启动 fixture（design §1）。
        inherited = current.fixture if same_provider else None
        fixture = given_fixture or inherited or state.defaults.fixture
        if fixture is None:
            return Failure(
                "MODEL_UNAVAILABLE",
                "provider mock 需要一个 fixture 路径",
                EXIT_INVALID_ARGUMENT,
            )
    else:
        if given_fixture is not None:
            return Failure(
                "INVALID_ARGUMENT",
                f"provider {provider_name} 不使用 fixture",
                EXIT_INVALID_ARGUMENT,
            )
        fixture = None
        preset = PROVIDER_PRESETS[provider_name]
        current_endpoint = current.endpoint if same_provider else None
        base_url = (
            given_base_url
            or (current_endpoint.base_url if current_endpoint is not None else None)
            or preset.base_url
        )
        model = (
            given_model
            or (current_endpoint.model if current_endpoint is not None else None)
            or preset.model
        )
        api_key_env = (
            given_key_env
            or (current_endpoint.api_key_env if current_endpoint is not None else None)
            or preset.api_key_env
        )
        if base_url is None or model is None or api_key_env is None:
            return Failure(
                "MODEL_UNAVAILABLE",
                f"provider {provider_name} 的 model / base_url / api_key_env 没有解析出来",
                EXIT_INVALID_ARGUMENT,
            )
        endpoint = ProviderEndpoint(base_url=base_url, model=model, api_key_env=api_key_env)

    # provider 引用型会话的密钥只在仓库里：进程环境缺 `api_key_env` 时按端点回查一次。
    if endpoint is not None:
        environ = _with_provider_token(
            environ,
            lookup=state.provider_token_for,
            key_env=endpoint.api_key_env,
            provider=provider_name,
            base_url=endpoint.base_url,
            model=endpoint.model,
        )

    built = build_provider(
        provider_name,
        base_url=None if endpoint is None else endpoint.base_url,
        model=None if endpoint is None else endpoint.model,
        api_key_env=None if endpoint is None else endpoint.api_key_env,
        # 出口是启动期事实：切换沿用会话的代理，请求体不能改它。
        proxy=current.proxy,
        reasoning_effort=current.reasoning_effort,
        fixture=fixture,
        environ=environ,
        vision=vision,
        attachment_root=state.attachments.root,
    )
    if isinstance(built, ProviderBuildFailure):
        code = "INVALID_ARGUMENT" if built.kind == "invalid" else "MODEL_UNAVAILABLE"
        return Failure(code, built.detail, EXIT_INVALID_ARGUMENT)
    provider, built_endpoint = built

    handle.pending = PendingSelection(
        provider=provider,
        provider_name=provider_name,
        endpoint=built_endpoint,
        window=window,
        reserve=reserve,
        fixture=fixture,
        vision=vision,
    )
    # 显式换到别的 provider / 端点就是脱离 provider 记录：记录之后的改动不再覆盖这次选择。
    if provider_name != current.provider_name or (
        current.endpoint is not None
        and built_endpoint is not None
        and built_endpoint.base_url != current.endpoint.base_url
    ):
        handle.provider_id = None
        handle.provider_snapshot = None
    return ModelSelection(
        provider=provider_name,
        model=None if built_endpoint is None else built_endpoint.model,
        base_url=None if built_endpoint is None else built_endpoint.base_url,
        api_key_env=None if built_endpoint is None else built_endpoint.api_key_env,
        window=window,
        reserve=reserve,
        fixture=fixture,
        vision=vision,
    )


# 会话内权限切换端点只认这两个键：显式两条轴，路径 / 密钥 / OS 开关一律不由客户端报。
PERMISSION_KEYS = frozenset({"sandbox", "approval"})


@dataclass(frozen=True)
class PermissionAxes:
    """解析后的围栏两条轴（进程内）；等下一个轮边界装进 `settings`。"""

    sandbox: SandboxLevel
    approval: ApprovalMode


def select_permission(
    state: HostState,
    handle: HostSession,
    body: Mapping[str, object],
) -> PermissionAxes | Failure:
    """校验 → 查词表 → 查能力门控 → 写 `handle.pending_permission`。

    任何失败只返回 `Failure`：`pending_permission` 与 `env.settings` 都不动。
    """
    unknown = set(body) - PERMISSION_KEYS
    if unknown:
        extra = ", ".join(sorted(str(key) for key in unknown))
        return Failure(
            "INVALID_ARGUMENT",
            f"权限端点只接受 sandbox 与 approval：多了 {extra}",
            EXIT_INVALID_ARGUMENT,
        )
    sandbox = body.get("sandbox")
    if not isinstance(sandbox, str) or sandbox not in SANDBOX_LEVELS:
        return Failure(
            "INVALID_ARGUMENT",
            f"sandbox 只接受 {' / '.join(SANDBOX_LEVELS)}",
            EXIT_INVALID_ARGUMENT,
        )
    approval = body.get("approval")
    if not isinstance(approval, str) or approval not in APPROVAL_MODES:
        return Failure(
            "INVALID_ARGUMENT",
            f"approval 只接受 {' / '.join(APPROVAL_MODES)}",
            EXIT_INVALID_ARGUMENT,
        )
    # 能力门控与创建会话同源：许可只在宿主启动期给，客户端不能自报。
    if sandbox == "danger-full-access" and not state.allow_danger_full_access:
        return Failure(
            "PERMISSION_UNAVAILABLE",
            "sandbox: danger-full-access 需要服务器启动时显式给 --allow-danger-full-access",
            EXIT_INVALID_ARGUMENT,
        )
    if approval == "auto" and not state.allow_auto_approval:
        return Failure(
            "PERMISSION_UNAVAILABLE",
            "approval: auto 需要服务器启动时显式给 --allow-auto-approval",
            EXIT_INVALID_ARGUMENT,
        )
    selected = PermissionAxes(sandbox=sandbox, approval=approval)
    handle.pending_permission = selected
    return selected


@dataclass
class HostSession:
    """一个会话的全部运行时句柄：一个 env、一个队列、一个取消事件、一组审批 future。"""

    settings: SessionSettings
    log: EventLog
    env: SessionEnv
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    status: SessionStatus = SESSION_IDLE
    stream_ended: bool = False
    queue: deque[QueuedMessage] = field(default_factory=deque)
    # 本会话上传过的附件（id → 元数据）：消息里只接受这些 id（不区分「别处的」与「不存在」）。
    attachments: dict[str, StoredAttachment] = field(default_factory=dict)
    cancel: asyncio.Event | None = None
    approvals: dict[str, asyncio.Future[bool | None]] = field(default_factory=dict)
    questions: dict[str, asyncio.Future[str | None]] = field(default_factory=dict)
    event_subscribers: set[asyncio.Queue[EventRecord]] = field(default_factory=set)
    # 只由 append observer 标记；`_events` 看到后发 `stream/end(slow_consumer)` 并断开。
    slow_consumers: set[asyncio.Queue[EventRecord]] = field(default_factory=set)
    # 会话层统一增量流（session-stream）：SSE 连接从这里订 ephemeral chunk。
    stream: SessionStream = field(default_factory=SessionStream)
    task: asyncio.Task[None] | None = None
    stopping: bool = False
    ended_by_failure: bool = False
    # 两个独立的里程表：`turns` 数轮（`turn/start`），`steps` 数步（`step/start`）。
    turns: int = 0
    steps: int = 0
    # 首条消息被接受后固定（A③）；`None` 时 `view()` 回落 id 前 8 位。
    title: str | None = None
    # 模型总结标题：独立 provider 实例（只根会话建），请求不进日志、不占轮次。
    title_provider: Provider | None = None
    title_task: asyncio.Task[None] | None = None
    # 只尝试一次：失败/超时之后保持派生标题，不在每条消息后重试。
    title_attempted: bool = False
    # 当前标题是否来自模型总结（`POST /sessions/{id}/title` 的 `generated`）。
    title_generated: bool = False
    # 已建好、等下一个轮边界装上的模型选择（design §2）；切换不落事件（ADR-0065）。
    pending: PendingSelection | None = None
    # 已校验、等下一个轮边界装上的围栏两条轴（design §2）；同上，切换不落事件（ADR-0067）。
    pending_permission: PermissionAxes | None = None
    # 本会话引用的 provider 记录：`provider_id` 只活在宿主进程里（日志与视图都没有）。
    provider_id: str | None = None
    # 上一次轮边界装上的记录快照；`None` 表示还没对过，下一个轮边界无条件对齐一次。
    provider_snapshot: HotProviderConfig | None = None
    # 轮边界热更新：宿主层注入的闭包（读 provider 仓库 → `apply_provider_config`）。
    reload_provider: Callable[[], None] | None = None

    @property
    def last_seq(self) -> int:
        return self.log.last_seq

    def subscribe_events(self) -> asyncio.Queue[EventRecord]:
        """一个 SSE 连接一个 durable 事件队列；满 1024 条即被视为慢读者。"""
        queue: asyncio.Queue[EventRecord] = asyncio.Queue(maxsize=EVENT_QUEUE_MAX)
        self.event_subscribers.add(queue)
        return queue

    def unsubscribe_events(self, queue: asyncio.Queue[EventRecord]) -> None:
        self.event_subscribers.discard(queue)
        self.slow_consumers.discard(queue)

    def publish_event(self, record: EventRecord) -> None:
        """append observer：把新 durable 记录推进所有连接队列；满则标记慢读者。"""
        for queue in list(self.event_subscribers):
            if queue in self.slow_consumers:
                continue
            try:
                queue.put_nowait(record)
            except asyncio.QueueFull:
                self.slow_consumers.add(queue)

    def view(self) -> dict[str, object]:
        """`GET /sessions` / `GET /sessions/{id}` 的一条：不返回密钥或 Authorization。

        `parent_session_id` / `depth` 是 M12 的父子字段：根会话是 `None` 与 0。
        """
        return _session_entry(
            session_id=self.log.session_id,
            title=self.title or self.log.session_id[:8],
            status=self.status,
            workspace=str(self.settings.workspace.resolve()),
            created_at=self.created_at,
            last_seq=self.last_seq,
            turns=self.turns,
            parent_session_id=self.settings.parent_session_id,
            depth=self.settings.depth,
        )


class HostState:
    """服务器级状态：默认设置、许可、会话表。"""

    def __init__(
        self,
        *,
        defaults: AssemblyRequest,
        allow_danger_full_access: bool = False,
        allow_auto_approval: bool = False,
        write_deny_provider: WriteDenyProvider | None = None,
        fixed_workspace: Path | None = None,
        approval_timeout_seconds: float = APPROVAL_TIMEOUT_SECONDS,
        attachments: AttachmentStore | None = None,
        provider_token_for: ProviderTokenLookup | None = None,
    ) -> None:
        self.defaults = defaults
        self.allow_danger_full_access = allow_danger_full_access
        self.allow_auto_approval = allow_auto_approval
        # 启动期已探过的 OS 写拒绝后端（m15b）；`None` 是没有开启或没有装配。
        self.write_deny_provider = write_deny_provider
        # 远程可达时由启动期固定一个工作区根；请求体不能换它。
        self.fixed_workspace = fixed_workspace
        # 审批门超时的启动期快照；`0` 表示无限等待，不做夹值。
        self.approval_timeout_seconds = approval_timeout_seconds
        # 附件字节的旁路存储：默认与 provider 凭据同一个配置目录（`MINIHNS_CONFIG_DIR`）。
        self.attachments = attachments or AttachmentStore(default_root(os.environ))
        # provider 引用型会话的 token 回查（宿主层注入）：日志里只有环境变量名。
        self.provider_token_for = provider_token_for
        self.sessions: dict[str, HostSession] = {}
        self.index: dict[str, dict[str, object]] = _scan_session_index(defaults)

    def session_count(self) -> int:
        return len(self.sessions)

    def active_session_count(self) -> int:
        """上限只数还在跑的会话；`ended` 留着给列表读，不占额度。"""
        return sum(1 for handle in self.sessions.values() if handle.status != SESSION_ENDED)


def _session_env(prepared: Prepared) -> SessionEnv:
    """装配结果 + host 的 approval 组件 → 一次会话的运行时环境。"""
    return SessionEnv(
        provider=prepared.provider,
        log=prepared.log,
        settings=prepared.settings,
        components=with_approval(prepared.components, "host"),
    )


def _wire_handle(
    state: HostState, prepared: Prepared, env: SessionEnv, *, created_at: str
) -> HostSession:
    """把一个装配好的会话接成 host 句柄：chunk sink、两道门、子会话登记、事件订阅。"""
    handle = HostSession(
        settings=prepared.settings, log=prepared.log, env=env, created_at=created_at
    )
    handle.stream.attach_durable(
        lambda chunk: prepared.log.append("assistant/chunk", chunk.payload())
    )
    # `0` 是「无限等待」的启动语义，门只接受秒数或 None；映射只在这一处做。
    timeout = None if state.approval_timeout_seconds == 0 else state.approval_timeout_seconds
    handle.env = replace(
        env,
        approval_gate=HostApprovalGate(handle, timeout=timeout),
        question_gate=HostQuestionGate(handle, timeout=timeout),
        stream=handle.stream,
    )
    # 本会话派生的子代理收尾时登记进列表（M12）；它们不占 `MAX_SESSIONS` 的额度。
    handle.env.delegation.on_child_finished = lambda child_env: register_child_session(
        state, child_env
    )
    prepared.log.subscribe(handle.publish_event)
    state.sessions[prepared.log.session_id] = handle
    return handle


def create_session(
    state: HostState,
    request: AssemblyRequest,
    environ: Mapping[str, str],
) -> HostSession | Failure:
    """装配并开一个空闲会话：写 `session/start`（`entry=host`、`prompt=""`），不跑轮。"""
    if state.active_session_count() >= MAX_SESSIONS:
        return Failure(
            "TOO_MANY_SESSIONS",
            f"同时在跑的会话上限是 {MAX_SESSIONS}",
            EXIT_INVALID_ARGUMENT,
        )
    prepared = assemble(
        request,
        environ,
        entry=ENTRY_HOST,
        allow_danger_full_access=state.allow_danger_full_access,
        allow_auto_approval=state.allow_auto_approval,
        write_deny_provider=state.write_deny_provider,
        attachment_root=state.attachments.root,
    )
    if isinstance(prepared, Failure):
        return prepared
    env = _session_env(prepared)
    started = start_session(prompt="", entry=ENTRY_HOST, env=env)
    if started is not None:
        return Failure(
            started.failure_code or started.stop_reason,
            started.detail,
            EXIT_INTERNAL_ERROR,
        )
    handle = _wire_handle(state, prepared, env, created_at=datetime.now(UTC).isoformat())
    # 标题只给根会话：子会话的标题由派发任务派生（M12）。
    if handle.settings.depth == 0:
        handle.title_provider = _title_provider(handle.settings, environ)
    return handle


def _title_provider(settings: SessionSettings, environ: Mapping[str, str]) -> Provider | None:
    """标题请求的 provider：与会话同设置、独立实例（mock 的 fixture 计数不与首轮互抢）。"""
    endpoint = settings.endpoint
    built = build_provider(
        settings.provider_name,
        base_url=None if endpoint is None else endpoint.base_url,
        model=None if endpoint is None else endpoint.model,
        api_key_env=None if endpoint is None else endpoint.api_key_env,
        proxy=settings.proxy,
        reasoning_effort=settings.reasoning_effort,
        fixture=settings.fixture,
        environ=environ,
    )
    if isinstance(built, ProviderBuildFailure):
        return None
    return built[0]


async def _generate_title(handle: HostSession, content: str) -> None:
    """用首条消息另发一次模型请求；失败、超时、空文本都保持派生标题，日志一个字不写。"""
    provider = handle.title_provider
    if provider is None:
        return
    messages = [
        Message(role="system", content=TITLE_SYSTEM_PROMPT),
        Message(role="user", content=content),
    ]
    try:
        generated = await asyncio.wait_for(
            provider.generate(messages, [], asyncio.Event()),
            timeout=TITLE_TIMEOUT_SECONDS,
        )
    except Exception:
        # 标题是锦上添花：超时与适配器的意外异常都回落派生标题，不把会话拖垮。
        return
    if isinstance(generated, ProviderFailure):
        return
    title = _clean_generated_title(generated.content)
    if title is None:
        return
    handle.title = title
    handle.title_generated = True
    _store_title(handle.log.path, title)


def _start_title(handle: HostSession) -> None:
    """首条人类消息已在日志里才起任务；只试一次，之后的调用只等已起的那个。"""
    if handle.title_attempted or handle.title_task is not None or handle.title_provider is None:
        return
    records = read_events(handle.log.path)
    if isinstance(records, LogReadFailure):
        return
    content = _first_human_message_text(records)
    if content is None:
        return
    handle.title_attempted = True
    handle.title_task = asyncio.create_task(_generate_title(handle, content))


async def request_title(handle: HostSession, *, timeout: float = TITLE_WAIT_SECONDS) -> None:
    """壳在首条消息之后调用：按需启动并等待标题请求（超时只放弃等待，不取消任务）。"""
    _start_title(handle)
    task = handle.title_task
    if task is None:
        return
    await asyncio.wait({task}, timeout=timeout)


class HostApprovalGate:
    """host 的 approval 门：把 `tool_call_id` 登记成 future，等 HTTP 回程。

    它 MUST NOT 读 stdin：没有 HTTP 应答时只等超时，超时塌成 `UNAVAILABLE`，不默认批准。
    """

    def __init__(
        self, handle: HostSession, *, timeout: float | None = APPROVAL_TIMEOUT_SECONDS
    ) -> None:
        self._handle = handle
        self._timeout = timeout

    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> ApprovalDecision:
        # 同一会话同一时刻只可能有一个待审批项（design D7）；撞上重复登记说明调用方坏了，
        # 门只能回 UNAVAILABLE，不能覆盖掉正在等的那个 future。
        if tool_call_id in self._handle.approvals:
            return "UNAVAILABLE"
        loop = asyncio.get_running_loop()
        answer: asyncio.Future[bool | None] = loop.create_future()
        self._handle.approvals[tool_call_id] = answer
        try:
            async with asyncio.timeout(self._timeout):
                approved = await answer
        except TimeoutError:
            return "UNAVAILABLE"
        finally:
            self._handle.approvals.pop(tool_call_id, None)
        if approved is None or self._handle.stopping:
            return "UNAVAILABLE"
        return "APPROVED" if approved else "DENIED"


class HostQuestionGate:
    """host 的问答门：把 `question_id` 登记成 future，等 HTTP 回程；超时塌成 None。"""

    def __init__(
        self, handle: HostSession, *, timeout: float | None = APPROVAL_TIMEOUT_SECONDS
    ) -> None:
        self._handle = handle
        self._timeout = timeout

    async def request(
        self, *, question_id: str, question: str, options: Sequence[str]
    ) -> str | None:
        if question_id in self._handle.questions:
            return None
        loop = asyncio.get_running_loop()
        answer: asyncio.Future[str | None] = loop.create_future()
        self._handle.questions[question_id] = answer
        try:
            async with asyncio.timeout(self._timeout):
                text = await answer
        except TimeoutError:
            return None
        finally:
            self._handle.questions.pop(question_id, None)
        if text is None or self._handle.stopping:
            return None
        return text


def resolve_question(handle: HostSession, question_id: str, *, answer: str) -> bool:
    """把一次 HTTP 回答交给正在等待的门；未知或已失效的 id 返回 False。"""
    pending = handle.questions.get(question_id)
    if pending is None or pending.done():
        return False
    pending.set_result(answer)
    return True


def resolve_approval(handle: HostSession, tool_call_id: str, *, approve: bool) -> bool:
    """把一次 HTTP 应答交给正在等待的门；未知或已失效的 id 返回 False。"""
    answer = handle.approvals.get(tool_call_id)
    if answer is None or answer.done():
        return False
    answer.set_result(approve)
    return True


@dataclass(frozen=True)
class MessageAccepted:
    """一次 `POST /messages` 的结果：直接起轮时带 `turn_id`，排队时为 `None`。"""

    turn_id: str | None
    queued: bool


def expand_skill_command(
    handle: HostSession, skill: Skill, instruction: str
) -> MessageAccepted | Failure:
    """技能命令 + 指令：写两件套，再把正文与指令作为一条消息投递（空闲起轮、忙时排队）。"""
    if handle.status == SESSION_ENDED:
        return Failure("SESSION_NOT_FOUND", "会话已经结束", EXIT_INVALID_ARGUMENT)
    body = handle.env.components.skill.get(skill.name)
    if body is None:
        return Failure("INVALID_ARGUMENT", f"读不出技能正文：{skill.name}", EXIT_INVALID_ARGUMENT)
    command_id = uuid.uuid4().hex
    raw_input = f"/{skill.name} {instruction}".rstrip()
    handle.log.append(
        "command/run",
        {
            "command_id": command_id,
            "name": skill.name,
            "raw_input": raw_input,
        },
    )
    handle.log.append(
        "command/done",
        {"command_id": command_id, "ok": True, "text": f"已加载技能 {skill.name}"},
    )
    prompt = instruction.strip() or f"（用户调用了技能 {skill.name}，请按技能执行。）"
    return submit_message(handle, skill_content_body(skill, body, prompt), title=raw_input)


def submit_message(
    handle: HostSession,
    content: str,
    *,
    title: str | None = None,
    attachments: Sequence[StoredAttachment] = (),
) -> MessageAccepted | Failure:
    """空闲时直接起轮；轮进行中入深度 1 的队列；队列已满是一条 409 的结果。"""
    if handle.status == SESSION_ENDED:
        return Failure("SESSION_NOT_FOUND", "会话已经结束", EXIT_INVALID_ARGUMENT)
    if handle.status == SESSION_RUNNING:
        if handle.queue:
            return Failure("SESSION_BUSY", "会话的待跑队列已满", EXIT_INVALID_ARGUMENT)
        handle.queue.append(QueuedMessage(content=content, attachments=tuple(attachments)))
        _adopt_title(handle, content, title)
        return MessageAccepted(turn_id=None, queued=True)
    turn_id = _begin_turn(handle, content, attachments=tuple(attachments))
    _adopt_title(handle, content, title)
    return MessageAccepted(turn_id=turn_id, queued=False)


def _adopt_title(handle: HostSession, content: str, title: str | None) -> None:
    """只在消息被接受后设置一次；`title` 是调用方给的候选（技能命令的 raw_input）。"""
    if handle.title is not None:
        return
    handle.title = derive_title(title, content, session_id=handle.log.session_id)


def _apply_pending(handle: HostSession) -> None:
    """把待生效的模型选择与权限装上：只换 `Provider`、窗口与两条轴，不重建组件。

    在 `create_task` 之前调用，所以正在跑的轮整轮仍用旧值（design §2）。
    """
    pending, handle.pending = handle.pending, None
    permission, handle.pending_permission = handle.pending_permission, None
    if pending is None and permission is None:
        return
    settings = handle.settings
    env = handle.env
    if pending is not None:
        settings = replace(
            env.settings,
            provider_name=pending.provider_name,
            endpoint=pending.endpoint,
            window=pending.window,
            reserve=pending.reserve,
            fixture=pending.fixture,
            vision=pending.vision,
        )
        env = replace(env, provider=pending.provider, settings=settings)
    if permission is not None:
        settings = replace(settings, sandbox=permission.sandbox, approval=permission.approval)
        env = replace(env, settings=settings)
    handle.env = env
    handle.settings = settings


def apply_provider_config(
    handle: HostSession,
    record: HotProviderConfig,
    *,
    environ: Mapping[str, str],
    attachment_root: Path | None,
) -> None:
    """记录变了就排一个「下一轮生效」的替换；没变什么都不做（不落事件）。

    与 `select_model` 共用 `build_provider`：把「解析后的选择」建成 `Provider` 只有这一处。
    失败只保留上一轮的选择——记录坏了不该把正在用的会话打断。
    """
    if handle.provider_snapshot == record:
        return
    current = handle.settings
    endpoint = current.endpoint
    if endpoint is None or record.provider != current.provider_name:
        return
    key_env = endpoint.api_key_env
    built = build_provider(
        record.provider,
        base_url=record.base_url,
        model=record.model,
        api_key_env=key_env,
        # 记录里空串表示「没有代理」：装配层的约定是 `None`，别把空串当代理送进校验。
        proxy=record.proxy or None,
        reasoning_effort=current.reasoning_effort,
        fixture=None,
        environ={**environ, key_env: record.token},
        vision=record.vision,
        attachment_root=attachment_root,
    )
    if isinstance(built, ProviderBuildFailure):
        return
    provider, new_endpoint = built
    handle.pending = PendingSelection(
        provider=provider,
        provider_name=record.provider,
        endpoint=new_endpoint,
        window=current.window,
        reserve=current.reserve,
        fixture=None,
        vision=record.vision,
    )
    handle.provider_snapshot = record


def _begin_turn(
    handle: HostSession,
    content: str | None,
    goal_round: GoalRound | None = None,
    *,
    attachments: Sequence[StoredAttachment] = (),
) -> str:
    # 轮边界先对齐 provider 记录，再装上待生效的替换：正在跑的那一轮握着旧 `env`，不受影响。
    if handle.reload_provider is not None:
        handle.reload_provider()
    _apply_pending(handle)
    handle.turns += 1
    turn_id = f"s{handle.turns}"
    handle.status = SESSION_RUNNING
    cancel = asyncio.Event()
    handle.cancel = cancel
    handle.task = asyncio.create_task(
        _run_turn(handle, turn_id, content, cancel, goal_round, attachments)
    )
    return turn_id


async def _run_turn(
    handle: HostSession,
    turn_id: str,
    content: str | None,
    cancel: asyncio.Event,
    goal_round: GoalRound | None = None,
    attachments: Sequence[StoredAttachment] = (),
) -> None:
    failed = False
    decision = None
    try:
        turn = await run_turn(
            env=handle.env,
            turn_id=turn_id,
            first_step_index=handle.steps + 1,
            cancel=cancel,
            user_message=None if goal_round is not None else content,
            user_attachments=()
            if goal_round is not None
            else tuple(item.payload() for item in attachments),
            goal_round=goal_round,
        )
        handle.steps += turn.steps
        # 词表外才是内核失败；FENCE_DENIED / CONTEXT_WINDOW_EXCEEDED 也带 failure_code，
        # 但它们只停轮、会话仍可用（ADR-0019 / design D6）。
        failed = turn.stop_reason not in STOP_REASONS
        if not failed:
            # 轮后收尾与 chat / run 同一份实现：host 不再只有命令面而没有驱动（2026-11-20）。
            settlement = settle_turn(
                env=handle.env,
                turn=turn,
                steps=handle.steps,
                goal_round=goal_round is not None,
            )
            if settlement.failure is not None:
                failed = True
            else:
                decision = settlement.decision
    finally:
        handle.cancel = None
        handle.task = None
        if failed:
            handle.status = SESSION_ENDED
            handle.stream_ended = True
            handle.ended_by_failure = True
            handle.queue.clear()
        else:
            handle.status = SESSION_IDLE
            if handle.stopping:
                handle.queue.clear()
            elif handle.queue:
                # 人话优先：DSH 的 `competingQueued` 让自动轮次让位（design D13）。
                queued = handle.queue.popleft()
                _begin_turn(handle, queued.content, attachments=queued.attachments)
            elif decision is not None and decision.kind == "continue":
                assert decision.goal is not None
                _begin_turn(
                    handle,
                    None,
                    GoalRound(goal=decision.goal, round=decision.round),
                )


def cancel_session(handle: HostSession) -> bool:
    """只取消当前轮；没有轮在跑返回 False（一条记录都不写）。

    轮如果停在 approval 上，未决的 future 塌成 `UNAVAILABLE`（design D7），门不默认批准。
    """
    if handle.status != SESSION_RUNNING or handle.cancel is None:
        return False
    handle.cancel.set()
    for pending in handle.questions.values():
        if not pending.done():
            pending.set_result(None)
    for answer in handle.approvals.values():
        if not answer.done():
            answer.set_result(None)
    return True


def close_session(handle: HostSession) -> Failure | None:
    """空闲时写 `session/end`；轮在跑与已关闭都交给调用方映射成 409 / 404。"""
    if handle.status == SESSION_RUNNING:
        return Failure("SESSION_BUSY", "会话正在跑一轮", EXIT_INVALID_ARGUMENT)
    if handle.status == SESSION_ENDED:
        return Failure("SESSION_NOT_FOUND", "会话已经结束", EXIT_INVALID_ARGUMENT)
    ended = end_session(
        env=handle.env,
        stop_reason=STOP_MODEL_COMPLETED,
        steps=handle.steps,
    )
    if ended is not None:
        return Failure(
            ended.failure_code or ended.stop_reason,
            ended.detail,
            EXIT_INTERNAL_ERROR,
        )
    handle.status = SESSION_ENDED
    handle.stream_ended = True
    return None


# `session/start` 里可以原样恢复成装配请求的设置：跨重启重装配从日志取值，
# 不借重启进程的启动默认值（显式 `--workspace` 只影响围栏根，见 resume_session）。
# 压缩参数只由配置层给、不进 `AssemblyRequest`，重装配按重启进程的配置取值。
_RESUME_SETTING_FIELDS = (
    "provider",
    "base_url",
    "model",
    "api_key_env",
    "max_steps",
    "window",
    "reserve",
    "append_system_prompt",
    "sandbox",
    "approval",
    "reasoning_effort",
    "os_write_deny",
    "vision",
)


def resume_session(
    state: HostState, session_id: str, environ: Mapping[str, str]
) -> HostSession | Failure:
    """同进程已结束的会话置回 idle；磁盘索引里的会话从日志重装配（跨重启）。

    重装配零写盘：只 `EventLog.open` 续号，不补 `session/start`；首条新消息到达才续写。
    索引只收尾部闭合（末条 `session/end`）的日志，硬杀未闭合日志走 404（缺口处理留 CLI
    `--resume`）。
    """
    handle = state.sessions.get(session_id)
    if handle is not None:
        if handle.status != SESSION_ENDED:
            return Failure("SESSION_BUSY", "只有已结束的会话可以 resume", EXIT_INVALID_ARGUMENT)
        handle.status = SESSION_IDLE
        handle.stopping = False
        handle.ended_by_failure = False
        # close_session 会把活流标记成已收尾；不清掉它，resume 后的 /events 会立刻
        # `stream/end: session_ended`，新轮回答永远到不了界面。
        handle.stream_ended = False
        handle.queue.clear()
        return handle
    if session_id not in state.index:
        return Failure("SESSION_NOT_FOUND", f"没有会话 {session_id}", EXIT_INVALID_ARGUMENT)
    return _reassemble_session(state, session_id, environ)


def _reassemble_session(
    state: HostState, session_id: str, environ: Mapping[str, str]
) -> HostSession | Failure:
    """从日志事实重建一个 idle 句柄：工作区/围栏/模型设置都取 `session/start`。"""
    records = read_events(_session_dir_of(state.defaults) / f"{session_id}.jsonl")
    if isinstance(records, LogReadFailure) or not records:
        return Failure("LOG_UNREADABLE", f"读不出会话日志：{session_id}", EXIT_INTERNAL_ERROR)
    start = next((record for record in records if record.type == "session/start"), None)
    if start is None:
        return Failure(
            "SESSION_NOT_FOUND",
            f"会话 {session_id} 的日志没有 session/start",
            EXIT_INVALID_ARGUMENT,
        )
    log_workspace = start.payload.get("workspace")
    fixed = state.fixed_workspace
    if fixed is not None:
        # 远程可达模式：围栏根固定为启动根；日志工作区不同就拒绝，不静默改根。
        if not isinstance(log_workspace, str) or Path(log_workspace).resolve() != fixed.resolve():
            return Failure(
                "INVALID_ARGUMENT",
                f"远程会话的工作区由启动期固定为 {fixed}",
                EXIT_INVALID_ARGUMENT,
            )
        workspace: str | None = str(fixed)
    else:
        # loopback：不把日志值当显式 workspace 传下去——`assemble` 自己从日志读，
        # 目录缺失才会按 `WORKSPACE_MISSING` 失败（显式 workspace 不做存在性检查）。
        workspace = None
    restored = {
        key: start.payload[key]
        for key in _RESUME_SETTING_FIELDS
        if start.payload.get(key) is not None
    }
    # 选择以「最后一次实际请求」为准（design §5）：`session/start` 只是缺字段时的兜底。
    # 只覆盖这条记录里真正出现过的字段，旧日志（无选择字段）逐点同旧。
    last_request = next(
        (
            record
            for record in reversed(records)
            if record.type == "model/request" and isinstance(record.payload.get("provider"), str)
        ),
        None,
    )
    if last_request is not None:
        for key in (
            "provider",
            "model",
            "base_url",
            "api_key_env",
            "window",
            "reserve",
            "fixture",
            "vision",
        ):
            value = last_request.payload.get(key)
            if value is not None:
                restored[key] = value
    # 权限以「最后一条带 approval 的 turn/start」为准（design §4）：`session/start` 只是兜底。
    last_turn = next(
        (
            record
            for record in reversed(records)
            if record.type == "turn/start" and isinstance(record.payload.get("approval"), str)
        ),
        None,
    )
    if last_turn is not None:
        for key in ("sandbox", "approval"):
            value = last_turn.payload.get(key)
            if value is not None:
                restored[key] = value
    # 视觉能力的回落顺序是「最后一条 model/request → session/start → false」：
    # 旧日志两处都缺键时按关处理，不借重启进程的配置文件。
    restored.setdefault("vision", False)
    # provider 引用型会话的密钥只在仓库里：重启后进程环境没有这个名字，按记录里的端点回查。
    environ = _with_provider_token(
        environ,
        lookup=state.provider_token_for,
        key_env=restored.get("api_key_env"),
        provider=restored.get("provider"),
        base_url=restored.get("base_url"),
        model=restored.get("model"),
    )
    prepared = assemble(
        replace(state.defaults, resume=session_id, workspace=workspace, **restored),
        environ,
        entry=ENTRY_HOST,
        allow_danger_full_access=state.allow_danger_full_access,
        allow_auto_approval=state.allow_auto_approval,
        write_deny_provider=state.write_deny_provider,
        attachment_root=state.attachments.root,
    )
    if isinstance(prepared, Failure):
        return prepared
    handle = _wire_handle(state, prepared, _session_env(prepared), created_at=start.ts)
    # 续轮的轮/步编号从日志事实接着数，不从 1 重来（turn_id 是 `s{轮次}`）。
    handle.turns = sum(1 for record in records if record.type == "turn/start")
    handle.steps = sum(1 for record in records if record.type == "step/start")
    _seed_attachments(handle, records)
    handle.title = _stored_title(handle.log.path) or _title_from_records(
        records, session_id=session_id
    )
    return handle


def _seed_attachments(handle: HostSession, records: Sequence[EventRecord]) -> None:
    """跨重启恢复「本会话上传过的附件」：日志里出现过的定位符重新登记，旧记录缺键就跳过。"""
    for record in records:
        if record.type != "user/message":
            continue
        raw = record.payload.get("attachments")
        if not isinstance(raw, list):
            continue
        for item in raw:
            if not isinstance(item, dict):
                continue
            attachment_id = item.get("id")
            name = item.get("name")
            mime = item.get("mime")
            size = item.get("bytes")
            if (
                isinstance(attachment_id, str)
                and isinstance(name, str)
                and isinstance(mime, str)
                and isinstance(size, int)
                and not isinstance(size, bool)
            ):
                handle.attachments.setdefault(
                    attachment_id,
                    StoredAttachment(id=attachment_id, name=name, mime=mime, bytes=size),
                )


async def shutdown(state: HostState) -> None:
    """服务退出：取消所有轮、等它们写完收尾记录，再为每个会话写 `session/end`。"""
    handles = list(state.sessions.values())
    for handle in handles:
        handle.stopping = True
        if handle.cancel is not None:
            handle.cancel.set()
        for pending in handle.questions.values():
            if not pending.done():
                pending.set_result(None)
        for answer in handle.approvals.values():
            if not answer.done():
                answer.set_result(None)
    tasks = [handle.task for handle in handles if handle.task is not None]
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
    # 标题请求不写日志，退出时直接取消：不必等网络超时把进程拖住。
    title_tasks = [handle.title_task for handle in handles if handle.title_task is not None]
    for task in title_tasks:
        task.cancel()
    if title_tasks:
        await asyncio.gather(*title_tasks, return_exceptions=True)
    for handle in handles:
        if handle.status == SESSION_RUNNING:
            # 轮没有在取消后收尾（极端情况）：不让它留成半条，直接补 `session/end`。
            handle.status = SESSION_IDLE
        if handle.ended_by_failure:
            # 内核失败把会话标成 ended，但 spec 要求退出时为每个会话写 `session/end`。
            end_session(
                env=handle.env,
                stop_reason=STOP_MODEL_COMPLETED,
                steps=handle.steps,
            )
            handle.ended_by_failure = False
        elif handle.status == SESSION_IDLE:
            close_session(handle)
