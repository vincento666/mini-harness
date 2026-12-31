"""宿主运行时状态：一个进程持有的会话表（H1 design D3）。

这一层只放「服务比会话活得久」需要的东西：服务器级默认设置、会话上限、许可开关。
单个会话的队列 / 取消 / 审批在 `HostSession` 里；HTTP 路由在 `cli/host.py`。
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import uuid
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from mini_harness.attachments import AttachmentStore, StoredAttachment, default_root
from mini_harness.commands import RESERVED, execute_command
from mini_harness.components import SubagentStatus, subagent_status_of, with_approval, with_team
from mini_harness.credentials import CREDENTIALS_UNAVAILABLE
from mini_harness.events import (
    EventLog,
    EventRecord,
    LogReadFailure,
    LogWriteFailure,
    read_events,
)
from mini_harness.events.fold import PLAN_POLICY_VERSION, PURPOSE_COMPACTION, Message
from mini_harness.goals import GoalRound
from mini_harness.loop import (
    APPROVAL_MODES,
    ENTRY_HOST,
    PROVIDER_NAMES,
    PROVIDER_PRESETS,
    REASONING_EFFORTS,
    SANDBOX_LEVELS,
    STOP_MODEL_COMPLETED,
    STOP_REASONS,
    STOP_TEAM_BUDGET_EXCEEDED,
    ProviderEndpoint,
    SessionEnv,
    SessionSettings,
    end_session,
    next_goal_round,
    run_turn,
    settle_turn,
    start_session,
    take_team_message,
)
from mini_harness.loop.settings import (
    DEFAULT_REASONING_EFFORT,
    ApprovalMode,
    SandboxLevel,
)
from mini_harness.loop.turn_loop import emit_member_turn_receipt, wait_team_message
from mini_harness.provider.contract import Provider, ProviderFailure
from mini_harness.provider.effort import EffortLevel
from mini_harness.provider.effort import resolve as resolve_effort
from mini_harness.schedule.runtime import Scheduler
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
from mini_harness.session.delegation import DelegationState, WriteLeaseTable
from mini_harness.session.stream import SessionStream
from mini_harness.skill_providers import skills_view
from mini_harness.skills import Skill, skill_content_body
from mini_harness.tools.fences import (
    UNAVAILABLE_APPROVAL_GATE,
    UNAVAILABLE_QUESTION_GATE,
    ApprovalDecision,
)
from mini_harness.tools.subagent import MemberApprovalGate
from mini_harness.tools.team_messaging import (
    AGENT_INBOX_DEPTH,
    ANSWERED,
    INVALIDATED,
    QUESTION_NOT_FOUND,
    TEAM_QUEUE_FULL,
    TEAM_TARGET_UNKNOWN,
    TIMED_OUT,
    AgentMember,
    AgentMessage,
    TeamDelivery,
)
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
# `wait_agent` 的轮询间隔：等的是「队友本轮收尾」，不造事件、不订阅（C-07 design §4）。
WAIT_POLL_SECONDS = 0.02
# 成员收尾的等待上限（C-10）：取消已置位时它在一个轮询间隔内就收尾；超过上限就强制
# 取消后台任务，避免根收尾被一个卡死的 provider 永久挂住。
MEMBER_STOP_TIMEOUT_SECONDS = 30.0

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
    parent_tool_call_id: str | None,
) -> dict[str, object]:
    """列表与详情共用的一条形状（C-03 的十键）：启动扫描、子会话登记、活句柄都用它。

    `parent_tool_call_id` 是父会话里那条 `tool/call` 的 id，根会话是 `None`；它是
    加字段——既有九键的名称与语义不变，只读九键的旧壳照常渲染（C-03）。
    """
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
        "parent_tool_call_id": parent_tool_call_id,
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
            parent_tool_call_id=start.payload.get("parent_tool_call_id"),
        )
    return index


@dataclass
class ChildEntry:
    """一个正在跑的子会话（进程内，不落盘）：只放读面需要的引用，不放 `HostSession`。

    放进 `state.sessions` 会让子会话意外获得审批门 / 队列 / `stream` 与根配额语义
    （design §7 F2），所以这里只留 `EventLog` 与派生标题。
    """

    log: EventLog
    parent_session_id: str | None
    parent_tool_call_id: str | None
    title: str
    workspace: str
    created_at: str
    depth: int
    # 子会话自己的取消事件：`spawn` 传给 `run_session_env(cancel=…)` 的同一个对象。
    # 只在进程内持有，不进 `view()`（读面仍是九键）；取消的唯一真相仍是子日志里的
    # `error/abort` 与 `session/end(ABORTED)`（C-02 design §2.1）。
    cancel: asyncio.Event
    # 成员的审批登记面（S3-A）：`tool_call_id` → 等 HTTP 应答的 future，语义与根会话
    # `HostSession.approvals` 相同；成员不在 `state.sessions` 里，所以应答端点查两处。
    approvals: dict[str, asyncio.Future[bool | None]] = field(default_factory=dict)
    # 取消已置位：门据此把等着的应答读成 `UNAVAILABLE`，不默认批准（与根会话同一条）。
    stopping: bool = False
    # 成员身份（C-06）：只在进程内，不进 `view()`、不落盘。`name` 为空表示这不是成员
    # （普通 subagent）；`roster_root` 是所属根会话 id（深度上限是 1，父就是根）。
    name: str | None = None
    preset: str | None = None
    roster_root: str | None = None
    # 子日志写出首条记录后，`created_at` 换成与收尾登记同源的 `records[0].ts`
    # （UAT O1：它是公开排序键，running → ended 不能漂）。在此之前用登记时刻兜底。
    stamped: bool = False
    turns: int = 0
    turns_seq: int = -1
    # 派生状态的水位与缓存（C-06）：`status_seq` 是算这段状态时的 `last_seq`，
    # 只有日志前进才重算，与 `turns_seq` 同一套打折办法。
    status_seq: int = -1
    status_cache: SessionStatus = SESSION_RUNNING
    # 续聊成员（S3-C1）：`resumed` 让旧的 `session/end` 末条读成 `idle`（resume 本身
    # 零写盘），也让取消面知道这条没有轮到取消。`env` / `task` 只在续聊成员上有值：
    # 派发出来的成员由 `run_session_env` 与 `member_tasks` 持有，宿主这里两个都是 `None`。
    env: SessionEnv | None = None
    task: asyncio.Task[None] | None = None
    resumed: bool = False

    def live_turns(self) -> int:
        """`turns` 与收尾登记同一口径：数子日志里的 `turn/start`；只在日志前进时重算。"""
        if self.turns_seq != self.log.last_seq:
            records = read_events(self.log.path)
            if not isinstance(records, LogReadFailure):
                self.turns = sum(1 for record in records if record.type == "turn/start")
                self.turns_seq = self.log.last_seq
        return self.turns

    def started_at(self) -> str:
        """`created_at` 的单一来源：子日志首条记录的 `ts`；日志还空时用登记时刻。"""
        if not self.stamped:
            records = read_events(self.log.path)
            if not isinstance(records, LogReadFailure) and records:
                self.created_at = records[0].ts
                self.stamped = True
        return self.created_at

    def view(self) -> dict[str, object]:
        """与 `HostSession.view()` 同形；`last_seq` 每次现算，查询不写任何记录。

        `status` 取派生值（C-06）：活条目只可能是 `running` / `idle`；`ended` 永远来自
        索引（条目已被摘掉），所以这条路径不需要它。
        """
        return _session_entry(
            session_id=self.log.session_id,
            title=self.title,
            status=derive_member_status(self),
            workspace=self.workspace,
            created_at=self.started_at(),
            last_seq=self.log.last_seq,
            # 运行中的轮数现算，与收尾登记同一算法（design §4）。
            turns=self.live_turns(),
            parent_session_id=self.parent_session_id,
            depth=self.depth,
            parent_tool_call_id=self.parent_tool_call_id,
        )


def derive_member_status(entry: ChildEntry) -> SessionStatus:
    """成员三态的单一算法（C-06）：只读子日志末条，按 `last_seq` 折扣重算。

    末条是 `turn/end` → `idle`（轮收尾但条目还活着）；其它（含还没有任何记录、
    或收尾竞态下已写出 `session/end` 而条目尚未摘掉）→ `running`。谓词是「末条」而不是
    「出现过」：`turn/end` 之后若又开了新轮，状态要回到 `running`。查询不写记录、
    不改 `last_seq`，所以 `replay` 与日志逐字节都不受影响；读不出日志时按 `running`
    读（1.1 的既有缺口），也不写缓存水位，下次查询仍会重试。

    续聊成员（S3-C1）多一条：`resumed` 的条目末条是旧的 `session/end`，它就是 `idle`——
    resume 不写任何记录（P2），不能因此把一条「等人说话」的成员读成 `running`。
    """
    if entry.status_seq != entry.log.last_seq:
        records = read_events(entry.log.path)
        if isinstance(records, LogReadFailure):
            return SESSION_RUNNING
        tail = records[-1].type if records else None
        entry.status_cache = (
            SESSION_IDLE
            if tail == "turn/end" or (entry.resumed and tail == "session/end")
            else SESSION_RUNNING
        )
        entry.status_seq = entry.log.last_seq
    return entry.status_cache


@dataclass(frozen=True)
class MemberView:
    """roster 的一条只读投影（C-06）：只给进程内消费者（C-07 的 `list_agents`、C-10 的策略、
    C-11 将来的加法端点），MUST NOT 直接进任何现有响应——读面九键与端点清单不动。
    """

    name: str
    session_id: str
    status: SessionStatus
    preset: str | None
    last_seq: int
    started_at: str


def roster_of(state: HostState, root_session_id: str) -> list[MemberView]:
    """某个根会话名下**活着的**成员的只读投影（C-06）：扁平、只投影、不写记录。

    roster 的唯一真相是活登记表（`state.children`），Team 策略、工具与壳 MUST NOT 另存
    一份。扁平靠「成员的 `roster_root` 是根而不是成员」：深度上限是 1，成员不能再派，
    所以拿成员自己的 id 来查只会得到空集合（不抛异常）。
    """
    return [
        MemberView(
            name=entry.name,
            session_id=session_id,
            status=derive_member_status(entry),
            preset=entry.preset,
            last_seq=entry.log.last_seq,
            started_at=entry.started_at(),
        )
        for session_id, entry in state.children.items()
        if entry.name is not None and entry.roster_root == root_session_id
    ]


def _agent_name(state: HostState, session_id: str) -> str | None:
    """发送方的 roster 名字：只有成员有名字，根会话（Lead）没有。"""
    entry = state.children.get(session_id)
    return None if entry is None else entry.name


def _team_root(state: HostState, session_id: str) -> str | None:
    """发送方所属的团队根：成员取 `roster_root`，根会话取它自己。

    普通 subagent（没有名字）与不在任何表里的会话都返回 `None`——它们没有 Team 面，
    因此既发不出消息也收不到可寻址的消息。
    """
    entry = state.children.get(session_id)
    if entry is not None:
        return entry.roster_root
    return session_id if session_id in state.sessions else None


@dataclass(frozen=True)
class _Target:
    """一个解析后的收件人：`session_id` 是唯一寻址键，`name` 只用于回执文案。"""

    session_id: str
    name: str | None


def _resolve_target(state: HostState, sender_id: str, target: str) -> _Target | None:
    """按 roster 名字（同一 roster 内唯一，C-06）或 `session_id` 解析收件人。

    可寻址集合是**同一团队**：根会话（Lead）的成员，以及成员眼里的 Lead 与队友。
    跨团队、普通 subagent、已收尾的成员都解析不到，由调用方回 `TEAM_TARGET_UNKNOWN`。
    """
    root = _team_root(state, sender_id)
    if root is None:
        return None
    if target == root:
        return _Target(root, None)
    members = roster_of(state, root)
    for member in members:
        if member.name == target:
            return _Target(member.session_id, member.name)
    for member in members:
        if member.session_id == target:
            return _Target(member.session_id, member.name)
    return None


def _target_busy(state: HostState, session_id: str) -> bool:
    """目标是否还在跑：根会话看 `status`，成员看子日志末条。

    比读面的三态窄一格：`session/end` 之后读面仍按 `running` 兜底（收尾竞态的条目尚未摘掉），
    但 `wait_agent` 等的是「收尾」这件事，它已经发生了。
    """
    handle = state.sessions.get(session_id)
    if handle is not None:
        return handle.status == SESSION_RUNNING
    entry = state.children.get(session_id)
    if entry is None:
        return False
    records = read_events(entry.log.path)
    if isinstance(records, LogReadFailure):
        return True
    return bool(records) and records[-1].type not in {"turn/end", "session/end"}


def deliver_to_session(state: HostState, session_id: str, message: AgentMessage) -> TeamDelivery:
    """把一条团队消息放进接收方的 Inbox，**不写任何日志**（单写者，ADR-0072）。

    接收方在轮边界经它自己的 `run_turn` 落账：空闲的根会话立刻被唤醒开新轮；正在跑的
    接收方留队到本轮收尾。队列满时显式失败，不静默丢、不覆盖已有消息。
    """
    handle = state.sessions.get(session_id)
    if handle is not None and handle.status == SESSION_ENDED:
        return TeamDelivery(TEAM_TARGET_UNKNOWN, f"目标会话 {session_id} 已经结束")
    if handle is None and session_id not in state.children:
        return TeamDelivery(TEAM_TARGET_UNKNOWN, f"团队里没有可投递的目标：{session_id}")
    inbox = state.inbox(session_id)
    if len(inbox) >= AGENT_INBOX_DEPTH:
        return TeamDelivery(
            TEAM_QUEUE_FULL,
            f"{message.from_name or message.from_session_id} 的消息没有投递："
            f"{session_id} 的团队消息队列已满 {AGENT_INBOX_DEPTH} 条",
        )
    inbox.append(message)
    woke = handle is not None and handle.status == SESSION_IDLE
    if woke and handle is not None:
        # 空闲的根会话立刻开新轮：消息就是这一轮的开启输入（源码仍是投递者）。
        opening = inbox.popleft()
        _begin_turn(handle, opening.content, message_source=opening.source())
    depth = len(inbox)
    return TeamDelivery(
        "OK",
        f"已投递给 {session_id}（{'已开新轮' if woke else '等它本轮收尾'}，队列 {depth} 条）",
        meta={"to_session_id": session_id, "queued": not woke, "depth": depth},
    )


@dataclass(frozen=True)
class HumanMessage(AgentMessage):
    """人从宿主 HTTP 面投进成员收件箱的一条消息：它是 `AgentMessage` 的子类型，
    走**同一条** Inbox 与同一个取件口（`TeamChannel.take`），不新造事件类型 / 通道 /
    `source.kind`——落账写代码现值 `{"kind": "user"}`（与 `chat` 入口那条逐字段相同，ADR-0072），
    所以读 `source` 的判据一行都不用改。
    """

    from_session_id: str = ""

    def source(self) -> dict[str, Any]:
        return {"kind": "user"}


def deliver_human_message(state: HostState, session_id: str, content: str) -> TeamDelivery:
    """把一条人打的正文投进**运行中成员**的收件箱：只入队，不打断、不写日志。

    成员忙（这一轮还没收尾）→ 留队，等它本轮 `turn/end` 之后在轮边界按序取出；成员停在
    轮边界等消息（`team_idle_seconds` 默认 0 也是永久等）→ 它自己的取件口在下一个轮询间隔
    内取走并开新轮，两种情况都不碰进行中的模型请求或工具调用（只在轮边界注入）。入队不等于
    一定取走：取消置位后跳过取件、`TEAM_BUDGET_EXCEEDED` 取件前 `break`、`settle_turn` 失败
    提前返回，这三条路径收尾时随 Inbox 丢弃消息，不重投、不报错给投递方。根会话不走这里：
    仍由 `submit_message` 负责「空闲立即起轮、忙时深度 1 排队」，口径不变。
    """
    entry = state.children.get(session_id)
    if entry is None or entry.name is None:
        return TeamDelivery(TEAM_TARGET_UNKNOWN, f"没有运行中的成员会话：{session_id}")
    inbox = state.inbox(session_id)
    if len(inbox) >= AGENT_INBOX_DEPTH:
        return TeamDelivery(
            TEAM_QUEUE_FULL,
            f"消息没有投递：{session_id} 的收件箱已满 {AGENT_INBOX_DEPTH} 条",
        )
    busy = derive_member_status(entry) == SESSION_RUNNING
    inbox.append(HumanMessage(content=content))
    depth = len(inbox)
    return TeamDelivery(
        "OK",
        f"已投递给成员 {session_id}（{'等它本轮收尾' if busy else '它空闲，轮边界取件后即开新轮'}，"
        f"队列 {depth} 条）",
        meta={"to_session_id": session_id, "queued": busy, "depth": depth},
    )


def register_child_started(
    state: HostState,
    env: SessionEnv,
    parent_tool_call_id: str | None,
    task: str,
    cancel: asyncio.Event,
    *,
    name: str | None = None,
    preset: str | None = None,
    resumed: bool = False,
) -> bool:
    """子会话派发成功即登记（M12 design D7 的起点）：不要求它先写出 `session/start`。

    条目只在进程内存里：不落盘、不追加事件、不改协议。标题在这里**一次定下**，来源
    是委派任务正文（spawn 入参；那时子日志还是空的），收尾登记沿用它、不再重算
    （C-03）。取消句柄与条目同一次写入：读面看见它的那一刻，取消面就能命中它（C-02）。

    `name` / `preset` 非空时这条是成员（C-06）：`roster_root` 取父会话 id。同一 roster
    内重名不登记、返回 `False`（查重与写入在同一次同步调用里，没有两个同名都成功的
    窗口）；结果词由调用方给，宿主不持词表（C-06 design F3）。

    `resumed`（S3-C1）标记「这是已结束成员的续聊」：resume 本身零写盘、零起轮，只登记
    条目并让它持有自己的运行环境（驱动任务由 `start_member_drive` 随后挂上）。
    """
    session_id = env.log.session_id
    roster_root = env.settings.parent_session_id if name is not None else None
    if name is not None and any(
        entry.name == name and entry.roster_root == roster_root for entry in state.children.values()
    ):
        return False
    state.children[session_id] = ChildEntry(
        log=env.log,
        parent_session_id=env.settings.parent_session_id,
        parent_tool_call_id=parent_tool_call_id,
        title=derive_title(task, session_id=session_id),
        workspace=str(env.settings.workspace.resolve()),
        created_at=datetime.now(UTC).isoformat(),
        depth=env.settings.depth,
        cancel=cancel,
        name=name,
        preset=preset,
        roster_root=roster_root,
        env=env if resumed else None,
        resumed=resumed,
    )
    if name is not None:
        # 成员的审批门在 `_prepare` 里就建好了（那时还没有条目），登记时补上登记面（S3-A）。
        # 超时取宿主启动期那份快照，与根会话同一条映射：`0` 是无限等待，其余照原值。
        gate = env.approval_gate
        if isinstance(gate, MemberApprovalGate):
            timeout = (
                None if state.approval_timeout_seconds == 0 else state.approval_timeout_seconds
            )
            gate.bind(state.children[session_id], timeout=timeout)
    return True


def cancel_child(state: HostState, session_id: str) -> bool:
    """取消一个**运行中**的子会话：命中活登记就置位并返回 True，否则 False（不写记录）。

    只发信号：不等收尾、不摘条目、不碰父会话。收尾仍走子会话自己的取消路径
    （`error/abort` → `step/end` → `turn/end` → `session/end`）。

    续聊成员（S3-C1）停在轮边界时由它自己的驱动收取消：有驱动就置位；驱动不在（还没被
    消息唤醒）时置位也没人看，直接摘条目并回 `False`——与取消面对同一条已收尾索引条目回
    `{"cancelled": false}` 同口径。
    停在审批上的成员一并了结（S3-A）：未决 future 以 `None` 收尾，门读成 `UNAVAILABLE`
    ——与根会话 `cancel_session` 同一条「取消不默认批准」。条目摘掉之后同一个 id 应答 404。
    """
    entry = state.children.get(session_id)
    if entry is None:
        return False
    if entry.resumed and (entry.task is None or entry.task.done()):
        drop_child(state, session_id)
        return False
    entry.stopping = True
    entry.cancel.set()
    for answer in entry.approvals.values():
        if not answer.done():
            answer.set_result(None)
    return True


def drop_child(state: HostState, session_id: str) -> None:
    """从活登记表移除（幂等）：收尾后残留 `running` 比少一条更糟。

    它的 Inbox 一起丢掉（C-07）：目标已经不可寻址，留着只会在内存里堆孤儿消息。
    未决审批同一次丢掉（S3-A）：条目没了，应答端点只能按「没有待决的审批」回 404。
    它为等答案挂起的问题也一起作废（S3-B）：成员退场之后答案没有去处。
    """
    entry = state.children.pop(session_id, None)
    if entry is not None:
        entry.approvals.clear()
    state.inboxes.pop(session_id, None)
    for question in state.member_questions.values():
        if question.session_id == session_id:
            _invalidate_question(question)


def register_child_session(
    state: HostState,
    env: SessionEnv,
    *,
    title: str | None = None,
    entry: ChildEntry | None = None,
) -> None:
    """子会话收尾时登记进列表（M12 design D7）：它已经结束，只读，单独一条日志。

    `title` 是派发时刻由 spawn 入参定下的标题（C-03）：给了就用它，MUST NOT 从日志
    重算——同一条子会话收尾前后的标题必须逐字相同。只有拿不到活条目时（派发期登记
    抛异常被吞）才回落到日志派生。

    父 SSE 流不转发子流：这里只登记列表条目，不订阅事件、也不进父会话的队列。
    日志读不出或为空时仍要登记：收尾（含失败）之后 SHALL 能按 `ended` 查到它，
    标题、创建时间、轮数与父子字段用派发时的活条目兜底，`last_seq` 取日志的内存游标。
    """
    records = read_events(env.log.path)
    if isinstance(records, LogReadFailure) or not records:
        fallback_title = title if title is not None else (None if entry is None else entry.title)
        state.index[env.log.session_id] = _session_entry(
            session_id=env.log.session_id,
            title=derive_title(fallback_title, session_id=env.log.session_id),
            status=SESSION_ENDED,
            workspace=(str(env.settings.workspace.resolve()) if entry is None else entry.workspace),
            created_at=(datetime.now(UTC).isoformat() if entry is None else entry.created_at),
            last_seq=env.log.last_seq,
            turns=0 if entry is None else entry.turns,
            parent_session_id=(
                env.settings.parent_session_id if entry is None else entry.parent_session_id
            ),
            depth=env.settings.depth if entry is None else entry.depth,
            parent_tool_call_id=(
                env.settings.parent_tool_call_id if entry is None else entry.parent_tool_call_id
            ),
        )
        return
    # 正常路径不重算标题：只有拿不到活条目时才走日志派生。
    resolved = (
        title if title is not None else _title_from_records(records, session_id=env.log.session_id)
    )
    state.index[env.log.session_id] = _session_entry(
        session_id=env.log.session_id,
        title=resolved,
        status=SESSION_ENDED,
        workspace=str(env.settings.workspace.resolve()),
        created_at=records[0].ts,
        last_seq=env.log.last_seq,
        turns=sum(1 for record in records if record.type == "turn/start"),
        parent_session_id=env.settings.parent_session_id,
        depth=env.settings.depth,
        parent_tool_call_id=env.settings.parent_tool_call_id,
    )


def child_finished(state: HostState, env: SessionEnv) -> None:
    """子会话收尾：先取活条目的标题、摘活条目，再由既有路径写索引（`ended`）；顺序不能反。

    标题在这里交接（C-03）：活条目是派发时刻 spawn 入参的派生结果，收尾登记沿用它，
    不再从日志重算。索引登记读日志失败时（`register_child_session` 提前返回）活条目
    也必须已经消失，所以移除不放在登记成功之后。

    成员收尾给它的 Lead 发一条完成通知（C-07 2.5）：同一条 `user/message(agent)` 通道，
    因此通知也要在摘条目之前发——寻址与 `from_name` 都取自活条目。
    """
    entry = state.children.get(env.log.session_id)
    if entry is not None and entry.name is not None and entry.roster_root is not None:
        notify_lead(state, env, name=entry.name, roster_root=entry.roster_root)
    drop_child(state, env.log.session_id)
    register_child_session(state, env, title=None if entry is None else entry.title, entry=entry)


#: 完成通知里正文的上限：Lead 需要「收尾了、做成了什么」，不需要队友的整段过程。
NOTICE_SUMMARY_LIMIT = 600


def _member_receipt(records: Sequence[EventRecord]) -> tuple[SubagentStatus, str, str]:
    """收尾词、原词与最后一段正文：`status` 与结构化回执**同一张表**（BL-08）。

    `stop_reason` 取子日志 `turn/end` / `session/end` 的最后一条（`session/end` 在后面，
    所以拿到的就是收尾词）；表外的词原样返回，由 `subagent_status_of` 落到失败侧。
    """
    stop_reason = ""
    for record in records:
        if record.type in {"turn/end", "session/end"}:
            reason = record.payload.get("stop_reason")
            if isinstance(reason, str):
                stop_reason = reason
    summary = ""
    for record in reversed(records):
        if record.type == "model/response" and record.payload.get("purpose") is None:
            content = record.payload.get("content")
            if isinstance(content, str):
                summary = content
                break
    return subagent_status_of(stop_reason), stop_reason, summary


def notify_lead(state: HostState, env: SessionEnv, *, name: str, roster_root: str) -> None:
    """成员收尾 → 给 Lead 一条完成通知（ADR-0072 的同一载体），Lead 不必轮询。

    正文的 `status=` 与 `subagent` 回执同表同值；`stop_reason=` 带原词，让「取消 / 预算熔断 /
    模型失败」在同一份正文里可分辨。
    """
    records = read_events(env.log.path)
    if isinstance(records, LogReadFailure) or not records:
        return
    status, stop_reason, summary = _member_receipt(records)
    text = summary[:NOTICE_SUMMARY_LIMIT] or "它没有留下收尾文本。"
    deliver_to_session(
        state,
        roster_root,
        AgentMessage(
            content=f"成员 {name} 收尾：status={status}；stop_reason={stop_reason}；{text}",
            from_session_id=env.log.session_id,
            from_name=name,
        ),
    )


def member_turn_receipt(
    state: HostState, env: SessionEnv, *, turn: int, stop_reason: str, steps: int
) -> None:
    """成员每轮收尾 → 给 Lead 一条短回执（复用 `notify_lead` 的载体与来源词）。

    正文三段：轮末（轮号 / `stop_reason` / 累计步数）+ 末条助手摘要 + 任务进度（轮数与步数，
    不另记进度字段）；摘要与 `notify_lead` 同一处、同一上限。不是成员、已摘掉条目或读不出
    子日志时什么都不发：回执不是事实来源，不写任何日志。
    """
    entry = state.children.get(env.log.session_id)
    if entry is None or entry.name is None or entry.roster_root is None:
        return
    records = read_events(entry.log.path)
    if isinstance(records, LogReadFailure) or not records:
        return
    _, _, summary = _member_receipt(records)
    text = summary[:NOTICE_SUMMARY_LIMIT] or "这一轮没有留下文本。"
    deliver_to_session(
        state,
        entry.roster_root,
        AgentMessage(
            content=(
                f"成员 {entry.name} 第 {turn} 轮收尾：stop_reason={stop_reason}；"
                f"累计 {steps} 步；{text}"
            ),
            from_session_id=env.log.session_id,
            from_name=entry.name,
        ),
    )


def cancel_members(state: HostState, *, root_session_id: str) -> None:
    """置位一个根会话 roster 内全部成员的取消位（BL-05）：只发信号，不等收尾、不写记录。

    「谁是我名下的成员」只有这一个谓词：活登记表里 `entry.roster_root` 等于根会话 id。
    取消面（`cancel_session` 的级联）与收尾面（`stop_members`）共用它——放宽成「全部
    `children`」会把别的根的成员一起停掉，收紧成别的条件会漏掉 teammate。
    """
    for session_id, entry in list(state.children.items()):
        if entry.roster_root == root_session_id:
            cancel_child(state, session_id)


async def stop_members(state: HostState, *, root_session_id: str) -> None:
    """根会话收尾：取消并等它 roster 内的全部成员收尾（C-10；v1 没有自动回收定时器）。

    成员的后台任务句柄在 Lead 的 `DelegationState.member_tasks` 里；先置取消位（成员自己
    走取消路径写 `session/end`），再等任务结束。超时只影响等待——任务被强制取消，
    不让根收尾被一个卡死的 provider 永久挂住。

    根句柄缺失时（HTTP 的 `DELETE` 走不到这里，判据走单元级）没有任务可等：置位之后
    立即返回，**不进等待**——等一份不存在的账本只会白等到超时。

    续聊成员（S3-C1）不占 Lead 的 `member_tasks`：驱动任务挂在各自的 `ChildEntry` 上，这里
    按 roster 一并等，否则根收尾会先于成员的 `session/end` 返回。
    """
    cancel_members(state, root_session_id=root_session_id)
    handle = state.sessions.get(root_session_id)
    tasks = [] if handle is None else list(handle.env.delegation.member_tasks.values())
    tasks.extend(
        entry.task
        for entry in list(state.children.values())
        if entry.roster_root == root_session_id and entry.task is not None
    )
    if not tasks:
        return
    _, pending = await asyncio.wait(tasks, timeout=MEMBER_STOP_TIMEOUT_SECONDS)
    for task in pending:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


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
        plan_payload: dict[str, object] = {"active": outcome.plan_active}
        if outcome.plan_active:
            # 与 chat 同形：版本位只在进入这一侧写（`bl06`）。
            plan_payload["policy"] = PLAN_POLICY_VERSION
        written = handle.log.append("plan/mode", plan_payload)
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


# 会话内模型选择端点只认这九个键（host-api「会话内模型选择端点」）；`proxy` 等一律拒。
MODEL_SELECTION_KEYS = frozenset(
    {
        "provider",
        "model",
        "base_url",
        "api_key_env",
        "window",
        "reserve",
        "fixture",
        "vision",
        "reasoning_effort",
    }
)


@dataclass(frozen=True)
class QueuedMessage:
    """队列里的一条人类消息：正文、附件定位符与引用快照一起排队，出队时逐字段还原。"""

    content: str
    attachments: tuple[StoredAttachment, ...] = ()
    # 定时任务触发的消息带这一项，随出队一起还原（`user/message.payload.trigger`）。
    trigger: Mapping[str, Any] | None = None
    # 引用快照（S3-D）：已由 `resolve_quote` 固化，随消息一起排队 / 开轮，原样落账。
    quote: Mapping[str, object] | None = None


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
    # 生效的思考强度；`None` 是「这个模型没有强度开关」，一个字段都不发。
    reasoning_effort: EffortLevel | None
    # 被降级掉的原档位（请求值或沿用值）；`None` 表示没降级。
    degraded_from: EffortLevel | None = None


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
    # 生效档位；`None` 是「这个模型没有强度开关」，装上后记 `off`（不发任何字段）。
    reasoning_effort: EffortLevel | None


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
    # 词表外是客户端 bug（400）；「模型不支持这一档」不是错误，按下面的规则降级。
    requested_effort: EffortLevel | None = None
    raw_effort = body.get("reasoning_effort")
    if raw_effort is not None:
        if raw_effort not in REASONING_EFFORTS:
            return Failure(
                "INVALID_ARGUMENT",
                f"reasoning_effort 只接受 {' / '.join(REASONING_EFFORTS)}",
                EXIT_INVALID_ARGUMENT,
            )
        requested_effort = raw_effort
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
        reuse_current = current_endpoint is not None and (
            given_base_url is None or given_base_url == current_endpoint.base_url
        )
        reusable = current_endpoint if reuse_current else None
        base_url = given_base_url or (reusable.base_url if reusable else None) or preset.base_url
        model = given_model or (reusable.model if reusable else None) or preset.model
        # 换 base_url 就是换端点：新端点不能借用旧端点上那条记录的密钥名（跨端点隔离）。
        api_key_env = (
            given_key_env
            or (reusable.api_key_env if reusable is not None else None)
            or preset.api_key_env
        )
        if base_url is None or model is None or api_key_env is None:
            return Failure(
                "MODEL_UNAVAILABLE",
                f"provider {provider_name} 的 model / base_url / api_key_env 没有解析出来",
                EXIT_INVALID_ARGUMENT,
            )
        endpoint = ProviderEndpoint(base_url=base_url, model=model, api_key_env=api_key_env)

    # 强度：请求值 → 当前值（同 provider）→ 该模型默认档；不被支持就显式降级。
    effort, degraded_from = resolve_effort(
        provider_name,
        None if endpoint is None else endpoint.model,
        requested_effort,
        current.reasoning_effort if same_provider else DEFAULT_REASONING_EFFORT,
    )

    built = build_provider(
        provider_name,
        base_url=None if endpoint is None else endpoint.base_url,
        model=None if endpoint is None else endpoint.model,
        api_key_env=None if endpoint is None else endpoint.api_key_env,
        # 出口是启动期事实：切换沿用会话的代理，请求体不能改它。
        proxy=current.proxy,
        reasoning_effort=effort,
        fixture=fixture,
        environ=environ,
        vision=vision,
        attachment_root=state.attachments.root,
        api_key_file=current.api_key_file,
    )
    if isinstance(built, ProviderBuildFailure):
        # 凭据失败有自己的码（500）：它既不是「形状不对」也不是「模型不可用」。
        if built.code == CREDENTIALS_UNAVAILABLE:
            return Failure(built.code, built.detail, EXIT_INVALID_ARGUMENT)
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
        reasoning_effort=effort,
    )
    return ModelSelection(
        provider=provider_name,
        model=None if built_endpoint is None else built_endpoint.model,
        base_url=None if built_endpoint is None else built_endpoint.base_url,
        api_key_env=None if built_endpoint is None else built_endpoint.api_key_env,
        window=window,
        reserve=reserve,
        fixture=fixture,
        vision=vision,
        reasoning_effort=effort,
        degraded_from=degraded_from,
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
    # 装配期由宿主注入、进程环境里没有的凭据（`MINIHNS_PROVIDER_TOKEN` → provider 记录的
    # token）。会话内切换沿用这一份：只读 `os.environ` 会找不到只在建会话时注入的 token。
    provider_env: Mapping[str, str]
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    status: SessionStatus = SESSION_IDLE
    stream_ended: bool = False
    queue: deque[QueuedMessage] = field(default_factory=deque)
    # 本会话上传过的附件（id → 元数据）：消息里只接受这些 id（不区分「别处的」与「不存在」）。
    attachments: dict[str, StoredAttachment] = field(default_factory=dict)
    cancel: asyncio.Event | None = None
    approvals: dict[str, asyncio.Future[bool | None]] = field(default_factory=dict)
    questions: dict[str, asyncio.Future[str | None]] = field(default_factory=dict)
    # 确认卡（`schedule_confirm_write_plan`）应答：`plan_id` → future；不持久化。
    plans: dict[str, asyncio.Future[str | None]] = field(default_factory=dict)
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
    # 宿主状态的反向引用（C-10）：根会话收尾要连带它的 roster，成员表在 `HostState` 上。
    # 只给进程内使用，不进 `view()`、不落盘。
    state: HostState | None = None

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

        `parent_session_id` / `depth` / `parent_tool_call_id` 是父子字段：根会话是
        `None` / 0 / `None`。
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
            parent_tool_call_id=self.settings.parent_tool_call_id,
        )


MemberQuestionStatus = Literal["pending", "answered", "timed_out", "invalidated"]


@dataclass
class MemberQuestion:
    """成员 `ask_lead` 的一次提问（S3-B）：四个账本字段 + 进程内的挂起句柄。

    `status` 是进程内的状态位，不进账本快照：`pending` 只在等答案时成立，`answered`
    写下四个字段，`timed_out` 是超时 fail-closed，`invalidated` 是重派/成员退场作废。
    """

    question_id: str
    session_id: str
    question: str
    options: tuple[str, ...] = ()
    task_id: str | None = None
    status: MemberQuestionStatus = "pending"
    answer: str | None = None
    answered_by: str | None = None
    answered_at: str | None = None
    #: 成员那次工具调用正在等的 future：`answer_question` 了结它（作废时以 `None` 收尾）。
    #: 「一律上人」档不走它：问题直接投给根会话的问答门。
    future: asyncio.Future[str | None] | None = None


def _question_timeout(state: HostState) -> float | None:
    """提问的等待上限：与审批门同一条映射（`0` 是无限等待，其余照启动值）。"""
    return None if state.approval_timeout_seconds == 0 else state.approval_timeout_seconds


def _invalidate_question(entry: MemberQuestion) -> bool:
    """把一条**未决**问题标成作废并叫醒等它的人；已回答/已超时的原样返回 False。

    叫醒用的是 `None`：结果词由等待侧按 `status` 映射成 `INVALIDATED`，账本不写答案。
    """
    if entry.status != "pending":
        return False
    entry.status = "invalidated"
    if entry.future is not None and not entry.future.done():
        entry.future.set_result(None)
    return True


def invalidate_task_questions(state: HostState, task_id: str) -> int:
    """任务重派：同一 `task_id` 的旧问题一律作废（卡 2 B7），返回作废条数。

    Step 1 的任务账本与调度器合入前，触发点是「同一个 `task_id` 的新提问」：新 attempt
    提问那一刻，旧 attempt 的挂起以 `INVALIDATED` 收尾，旧 `question_id` 不再可答。
    """
    return sum(
        _invalidate_question(entry)
        for entry in state.member_questions.values()
        if entry.task_id == task_id and entry.status == "pending"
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
        scheduler: Scheduler | None = None,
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
        self.sessions: dict[str, HostSession] = {}
        # 正在跑的子会话（M12）：进程内存里的活登记表，不落盘、不占 `MAX_SESSIONS`。
        self.children: dict[str, ChildEntry] = {}
        # 团队消息的收件箱（C-07）：每接收方一条，进程内、不落盘、跨重启不恢复。
        self.inboxes: dict[str, deque[AgentMessage]] = {}
        # 成员提问账本（S3-B）：`question_id` → 条目；四个账本字段 + 挂起句柄。
        # Step 1 的任务账本合入前只在进程内，不跨重启（卡 2 的依赖项）。
        self.member_questions: dict[str, MemberQuestion] = {}
        # Team 投递面：所有接线会话共用一份，寻址与排队都读上面两张表（不另存副本）。
        self.team = HostTeamChannel(self)
        # 写作用域租约（BL-01）：所有根会话共用一张表，跨会话互斥；子会话继承父的那张。
        self.leases = WriteLeaseTable()
        self.index: dict[str, dict[str, object]] = _scan_session_index(defaults)
        # 定时任务调度器：只有 `host --http` 启动时装配；独立的 HostState（测试）没有它，
        # `/schedules` 路由据此回 503，而不是假装支持。
        self.scheduler = scheduler

    def inbox(self, session_id: str) -> deque[AgentMessage]:
        """接收方的团队消息队列（按需建，上限 `AGENT_INBOX_DEPTH`）。"""
        inbox = self.inboxes.get(session_id)
        if inbox is None:
            inbox = deque()
            self.inboxes[session_id] = inbox
        return inbox

    def session_count(self) -> int:
        return len(self.sessions)

    def active_session_count(self) -> int:
        """上限只数还在跑的会话；`ended` 留着给列表读，不占额度。"""
        return sum(1 for handle in self.sessions.values() if handle.status != SESSION_ENDED)


class HostTeamChannel:
    """宿主实现的 Team 投递面（C-07）：寻址、排队、唤醒与打断都只在宿主进程内存里。

    唯一真相是 `HostState` 的会话表与活登记表；本类不另存 roster、不写日志——消息由
    接收方自己的 `run_turn` 落账（`seq` 单点分配，ADR-0072 的单写者纪律）。
    """

    def __init__(self, state: HostState) -> None:
        self._state = state

    def take(self, session_id: str) -> AgentMessage | None:
        """轮边界的唯一取件口：内核在 `turn/end` 之后问一次，有消息就再开一轮。"""
        inbox = self._state.inboxes.get(session_id)
        if not inbox:
            return None
        return inbox.popleft()

    def receipt_turn(self, *, sender: SessionEnv, turn: int, stop_reason: str, steps: int) -> None:
        """成员轮末回执（内核在每轮 `turn/end` 之后调一次）：只投递，不写子日志。"""
        member_turn_receipt(self._state, sender, turn=turn, stop_reason=stop_reason, steps=steps)

    def roster(self, sender: SessionEnv) -> list[AgentMember]:
        """发送方以外的那几位：Lead 看队友，成员看 Lead 与队友；不含任务正文。

        不含发送方自己——它不需要从名单里认识自己；`from_session_id` 由消息随身带。
        """
        state = self._state
        sender_id = sender.log.session_id
        root = _team_root(state, sender_id)
        if root is None:
            return []
        listed: list[AgentMember] = []
        lead = state.sessions.get(root)
        if lead is not None and root != sender_id:
            listed.append(
                AgentMember(
                    name=None,
                    session_id=root,
                    role="lead",
                    status=lead.status,
                    preset=None,
                    turns=lead.turns,
                )
            )
        for member in roster_of(state, root):
            if member.session_id == sender_id:
                continue
            entry = state.children.get(member.session_id)
            listed.append(
                AgentMember(
                    name=member.name,
                    session_id=member.session_id,
                    role="member",
                    status=member.status,
                    preset=member.preset,
                    turns=0 if entry is None else entry.live_turns(),
                )
            )
        return listed

    def deliver(self, *, sender: SessionEnv, target: str, content: str) -> TeamDelivery:
        sender_id = sender.log.session_id
        resolved = _resolve_target(self._state, sender_id, target)
        if resolved is None:
            return TeamDelivery(TEAM_TARGET_UNKNOWN, f"团队里没有可寻址的目标：{target}")
        message = AgentMessage(
            content=content,
            from_session_id=sender_id,
            from_name=_agent_name(self._state, sender_id),
        )
        return deliver_to_session(self._state, resolved.session_id, message)

    async def wait(self, *, sender: SessionEnv, target: str, timeout: float) -> TeamDelivery:
        """等目标本轮收尾：只读派生状态，不写记录、不占队列（design §4）。"""
        resolved = _resolve_target(self._state, sender.log.session_id, target)
        if resolved is None:
            return TeamDelivery(TEAM_TARGET_UNKNOWN, f"团队里没有可等待的目标：{target}")
        try:
            async with asyncio.timeout(timeout):
                while _target_busy(self._state, resolved.session_id):
                    await asyncio.sleep(WAIT_POLL_SECONDS)
        except TimeoutError:
            return TeamDelivery("TOOL_TIMEOUT", f"等了 {timeout:g} s，{target} 这一轮还没收尾")
        return TeamDelivery("OK", f"{target} 已经收尾", meta={"to_session_id": resolved.session_id})

    def interrupt(self, *, sender: SessionEnv, target: str) -> TeamDelivery:
        """只发取消信号（C-02 的通道）：不等收尾、不摘条目，收尾走被取消者自己的路径。

        可打断集合是**发送方名下的 roster**：成员查自己的 id 得到空集，所以队友打断
        Lead 的请求按「没有可打断的目标」拒绝（v1 的权限面，权限表留 C-10）。
        """
        session_id: str | None = None
        for member in roster_of(self._state, sender.log.session_id):
            if member.name == target or member.session_id == target:
                session_id = member.session_id
                break
        if session_id is None:
            return TeamDelivery(TEAM_TARGET_UNKNOWN, f"没有可打断的队友：{target}")
        if not cancel_child(self._state, session_id):
            return TeamDelivery("TOOL_IO_FAILED", f"{target} 已经收尾：没有可取消的轮")
        return TeamDelivery(
            "OK",
            f"已给 {target} 发取消信号；它按取消路径自己收尾，不销毁会话",
            meta={"to_session_id": session_id},
        )

    async def stop(self, *, sender: SessionEnv, target: str) -> TeamDelivery:
        """取消一个成员并等它收尾（C-10）：返回时条目已摘掉，状态已经收敛到 `ended`。

        可停止集合与可打断集合同一份（发送方名下的 roster）；根会话不在其中，成员也
        停不了自己。等待复用 `wait_agent` 的轮询间隔，不新增第二条真相。
        """
        state = self._state
        resolved = _resolve_target(state, sender.log.session_id, target)
        if resolved is None:
            return TeamDelivery(TEAM_TARGET_UNKNOWN, f"团队里没有可停止的成员：{target}")
        session_id = resolved.session_id
        if session_id not in {item.session_id for item in roster_of(state, sender.log.session_id)}:
            return TeamDelivery(TEAM_TARGET_UNKNOWN, f"没有可停止的成员：{target}")
        if not cancel_child(state, session_id):
            return TeamDelivery(TEAM_TARGET_UNKNOWN, f"{target} 已经收尾：没有可停止的成员")
        try:
            async with asyncio.timeout(MEMBER_STOP_TIMEOUT_SECONDS):
                while session_id in state.children:
                    await asyncio.sleep(WAIT_POLL_SECONDS)
        except TimeoutError:
            return TeamDelivery(
                "TOOL_TIMEOUT",
                f"等了 {MEMBER_STOP_TIMEOUT_SECONDS:g} s，{target} 这一轮还没收尾",
            )
        return TeamDelivery("OK", f"成员 {target} 已经收尾", meta={"to_session_id": session_id})

    async def ask(
        self,
        *,
        sender: SessionEnv,
        question: str,
        options: Sequence[str],
        task_id: str | None,
    ) -> TeamDelivery:
        """成员向 Lead 提问（S3-B）：按 Lead 的分流档走三条路。

        挂起在工具执行段里发生：这段时间成员日志只有 `tool/call`，没有 `tool/result`。
        问不到人（没有在世的 Lead、分流关闭）时立刻以 `QUESTION_UNAVAILABLE` 收尾，不建条目；
        超时 fail-closed 记 `TIMED_OUT`；同一个 `task_id` 的新提问把旧问题作废成 `INVALIDATED`。
        """
        state = self._state
        root = _team_root(state, sender.log.session_id)
        lead = None if root is None else state.sessions.get(root)
        if lead is None:
            return TeamDelivery("QUESTION_UNAVAILABLE", "团队里没有在世的 Lead：问题保持未决")
        routing = lead.settings.team_question_routing
        if routing == "off":
            return TeamDelivery("QUESTION_UNAVAILABLE", "问题分流已关闭：问题保持未决")
        if task_id is not None:
            invalidate_task_questions(state, task_id)
        entry = MemberQuestion(
            question_id=uuid.uuid4().hex,
            session_id=sender.log.session_id,
            question=question,
            options=tuple(options),
            task_id=task_id,
        )
        pending: asyncio.Future[str | None] = asyncio.get_running_loop().create_future()
        entry.future = pending
        state.member_questions[entry.question_id] = entry
        try:
            if routing == "human":
                await self._ask_human(lead, entry)
            else:
                self._notify_question(lead.log.session_id, sender, entry)
                async with asyncio.timeout(_question_timeout(state)):
                    await pending
        except TimeoutError:
            entry.status = "timed_out"
        finally:
            # 等的人被取消（成员退场）时条目不能留在 `pending`：下一次应答必须查不到它。
            if entry.status == "pending":
                entry.status = "invalidated"
        if entry.status == "answered":
            return TeamDelivery(
                ANSWERED,
                entry.answer or "",
                meta={"question_id": entry.question_id, "task_id": entry.task_id},
            )
        if entry.status == "timed_out":
            return TeamDelivery(
                TIMED_OUT,
                "问题没有答案：等待超时，按未决继续",
                meta={"question_id": entry.question_id},
            )
        return TeamDelivery(
            INVALIDATED,
            "问题已作废：同一个任务有了新的一次提问",
            meta={"question_id": entry.question_id},
        )

    async def _ask_human(self, lead: HostSession, entry: MemberQuestion) -> None:
        """「一律上人」档：把问题投给根会话的问答门（`ask_user` 的同一个 HTTP 面）。"""
        answer = await lead.env.question_gate.request(
            question_id=entry.question_id, question=entry.question, options=entry.options
        )
        if answer is None:
            entry.status = "timed_out"
            return
        entry.answer = answer
        entry.answered_by = lead.log.session_id
        entry.answered_at = datetime.now(UTC).isoformat()
        entry.status = "answered"

    def _notify_question(
        self, root_session_id: str, sender: SessionEnv, entry: MemberQuestion
    ) -> None:
        """默认档：把问题投进 Lead 的收件箱（空闲的 Lead 因此被叫醒开一轮）。

        回执不是事实来源：投不进（Lead 刚好收尾）就只等超时，不写任何日志。
        """
        name = _agent_name(self._state, sender.log.session_id) or entry.session_id
        options = f"（选项：{' / '.join(entry.options)}）" if entry.options else ""
        deliver_to_session(
            self._state,
            root_session_id,
            AgentMessage(
                content=(
                    f"成员 {name} 提问{options}：{entry.question}\n"
                    f'待回答的 question_id 是 "{entry.question_id}"：能决就用 answer_question '
                    "回答它；不能决时再用你自己的 ask_user 上人。"
                ),
                from_session_id=entry.session_id,
                from_name=name,
            ),
        )

    def answer(self, *, sender: SessionEnv, question_id: str, answer: str) -> TeamDelivery:
        """Lead 回答一条成员提问（S3-B）：只了结 question，不触碰审批（B5）。

        不存在、已回答、已超时与已作废的 `question_id` 一律 `QUESTION_NOT_FOUND`：
        「没有待回答的问题」是同一个事实，不按原因分叉（B4）。
        """
        entry = self._state.member_questions.get(question_id)
        if (
            entry is None
            or entry.future is None
            or entry.future.done()
            or entry.status != "pending"
        ):
            return TeamDelivery(QUESTION_NOT_FOUND, f"没有待回答的问题：{question_id}")
        entry.answer = answer
        entry.answered_by = sender.log.session_id
        entry.answered_at = datetime.now(UTC).isoformat()
        entry.status = "answered"
        entry.future.set_result(answer)
        return TeamDelivery(
            "OK",
            f"已回答 {question_id}",
            meta={"question_id": question_id, "answered_by": entry.answered_by},
        )


def _session_env(
    prepared: Prepared, *, leases: WriteLeaseTable, team: HostTeamChannel, member: bool = False
) -> SessionEnv:
    """装配结果 + host 的 approval 组件 → 一次会话的运行时环境。

    租约表由宿主注入：同一宿主的所有根会话共用一张（BL-01），子会话再继承父的那张。
    Team 面（C-07）也在这里挂好：`session/start.tools` 由环境派生，必须先于任何写日志
    的动作完成接线，否则日志记的是「挂 team 之前」的工具集（ISSUE-1）。

    `member`（S3-C1）是续聊成员：两道门与派发出来的成员同口径（`UNAVAILABLE`），MUST NOT
    落到 `STDIN_APPROVAL_GATE`——宿主进程没有 tty 可问。
    """
    components = with_approval(prepared.components, "unavailable" if member else "host")
    if prepared.settings.team_enabled:
        # 只有 Team preset 的会话才接通道、把六个工具并进工具面（D2 —— 不是所有宿主
        # 会话的默认能力）。子会话从 `parent.components` 继承通道，因此成员也能向 Lead
        # 与队友说话；普通会话的子代理工具表一行不变。
        components = with_team(components, team)
    env = SessionEnv(
        provider=prepared.provider,
        log=prepared.log,
        settings=prepared.settings,
        components=components,
        delegation=DelegationState(leases=leases),
    )
    if member:
        return replace(
            env,
            approval_gate=UNAVAILABLE_APPROVAL_GATE,
            question_gate=UNAVAILABLE_QUESTION_GATE,
        )
    return env


def _injected_credentials(environ: Mapping[str, str]) -> dict[str, str]:
    """装配期注入、与进程环境不同的那几项：只有它们该跟着会话走。

    `_bind_provider` 把 provider 记录的密钥来源（v2 变量名 / v1 注入）交给装配层，
    这份值不在 `os.environ` 里；其余键仍以进程环境为准（运行期 export 的密钥照常生效）。
    """
    return {key: value for key, value in environ.items() if os.environ.get(key) != value}


def _wire_handle(
    state: HostState,
    prepared: Prepared,
    env: SessionEnv,
    *,
    created_at: str,
    environ: Mapping[str, str],
) -> HostSession:
    """把一个装配好的会话接成 host 句柄：chunk sink、两道门、子会话登记、事件订阅。"""
    handle = HostSession(
        settings=prepared.settings,
        log=prepared.log,
        env=env,
        provider_env=_injected_credentials(environ),
        created_at=created_at,
        state=state,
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
        plan_gate=HostPlanGate(handle),
        stream=handle.stream,
    )

    # 本会话派生的子代理：起跑即登记、收尾即摘条目并写索引（M12）；两者都不占根配额。
    def on_child_started(
        child_env: SessionEnv,
        tool_call_id: str | None,
        task: str,
        cancel: asyncio.Event,
    ) -> bool:
        # 成员身份取子会话设置里的一个来源（C-10）：`team_spawn` 填了名字，普通 subagent
        # 没有。登记返回的布尔必须回传给策略——它据此回滚重名的那条子会话。
        settings = child_env.settings
        return register_child_started(
            state,
            child_env,
            tool_call_id,
            task,
            cancel,
            name=settings.team_member_name,
            preset=settings.subagent_preset,
        )

    handle.env.delegation.on_child_started = on_child_started
    handle.env.delegation.on_child_finished = lambda child_env: child_finished(state, child_env)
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
    env = _session_env(prepared, leases=state.leases, team=state.team)
    started = start_session(prompt="", entry=ENTRY_HOST, env=env)
    if started is not None:
        return Failure(
            started.failure_code or started.stop_reason,
            started.detail,
            EXIT_INTERNAL_ERROR,
        )
    handle = _wire_handle(
        state, prepared, env, created_at=datetime.now(UTC).isoformat(), environ=environ
    )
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
        api_key_file=settings.api_key_file,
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


class HostPlanGate:
    """host 的确认卡应答门：把 `plan_id` 登记成 future，等 HTTP 回程。

    不做超时：过期惰性判定（读 / 应答 / 执行 / 渲染时比较 `expires_at`），不新增独立定时器。
    """

    def __init__(self, handle: HostSession) -> None:
        self._handle = handle

    async def request(self, *, plan_id: str, question: str) -> str | None:
        if plan_id in self._handle.plans:
            return None
        loop = asyncio.get_running_loop()
        answer: asyncio.Future[str | None] = loop.create_future()
        self._handle.plans[plan_id] = answer
        try:
            text = await answer
        finally:
            self._handle.plans.pop(plan_id, None)
        if text is None or self._handle.stopping:
            return None
        return text


def resolve_plan_answer(handle: HostSession, plan_id: str, *, answer: str) -> bool:
    """把一次 HTTP 提交的计划决策交给正在等待的门；未知或已失效的 id 返回 False。"""
    pending = handle.plans.get(plan_id)
    if pending is None or pending.done():
        return False
    pending.set_result(answer)
    return True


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


def resolve_member_approval(
    state: HostState, session_id: str, tool_call_id: str, *, approve: bool
) -> bool:
    """成员侧的应答入口（S3-A）：找到那条活登记项，把结论交给它的审批门。

    查找范围是「运行中成员」这一处，不是全部 `children`：没有名字的是普通 subagent，
    它的门恒为不可用，应答面不该存在（与 `/messages` 的成员判定同一条）。
    """
    entry = state.children.get(session_id)
    if entry is None or entry.name is None:
        return False
    answer = entry.approvals.get(tool_call_id)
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
    quote: Mapping[str, object] | None = None,
    attachments: Sequence[StoredAttachment] = (),
    trigger: Mapping[str, Any] | None = None,
) -> MessageAccepted | Failure:
    """空闲时直接起轮；轮进行中入深度 1 的队列；队列已满是一条 409 的结果。

    `quote` 是已由 `resolve_quote` 固化的引用快照（卡 5）：随消息一起排队 / 开轮，原样落账。
    `trigger` 只由定时任务调度器传：它进 `user/message.payload.trigger`，壳发的消息没有。
    """
    if handle.status == SESSION_ENDED:
        return Failure("SESSION_NOT_FOUND", "会话已经结束", EXIT_INVALID_ARGUMENT)
    if handle.status == SESSION_RUNNING:
        if handle.queue:
            return Failure("SESSION_BUSY", "会话的待跑队列已满", EXIT_INVALID_ARGUMENT)
        handle.queue.append(
            QueuedMessage(
                content=content,
                attachments=tuple(attachments),
                trigger=trigger,
                quote=quote,
            )
        )
        _adopt_title(handle, content, title)
        return MessageAccepted(turn_id=None, queued=True)
    turn_id = _begin_turn(
        handle,
        content,
        quote=quote,
        attachments=tuple(attachments),
        trigger=trigger,
    )
    _adopt_title(handle, content, title)
    return MessageAccepted(turn_id=turn_id, queued=False)


# 引用快照的正文上限（卡 5 / Q7）：超出只截断，不摘要；`digest` 对原文取。
QUOTE_TEXT_LIMIT = 2000


def resolve_quote(log: EventLog, quote_seq: int) -> dict[str, object] | Failure:
    """按 `quote_seq` 从日志固化引用快照（卡 5 的 Q1 / Q4 / Q5 / Q7）。

    只认已定稿的非摘要 assistant 文本：`model/response`、不是压缩摘要、不是中断残段、
    正文非空。五键 `{seq, role, text, digest, truncated}` 一次写死进 `user/message`，之后
    回放与续聊都不重算（Q6）；`digest` 对**原文**取 SHA-256，截断只影响 `text`。
    """
    records = read_events(log.path)
    if isinstance(records, LogReadFailure):
        return Failure("LOG_UNREADABLE", f"读不出会话日志：{log.session_id}", EXIT_INTERNAL_ERROR)
    target = next((record for record in records if record.seq == quote_seq), None)
    if target is None:
        return Failure(
            "QUOTE_TARGET_NOT_FOUND", f"日志里没有 seq={quote_seq} 的记录", EXIT_INVALID_ARGUMENT
        )
    content = target.payload.get("content")
    if (
        target.type != "model/response"
        or not isinstance(content, str)
        or not content
        or target.payload.get("purpose") == PURPOSE_COMPACTION
        or target.payload.get("interrupted") is True
    ):
        return Failure(
            "QUOTE_TARGET_NOT_QUOTABLE",
            f"seq={quote_seq}（{target.type}）不是已定稿的 assistant 文本",
            EXIT_INVALID_ARGUMENT,
        )
    return {
        "seq": target.seq,
        "role": "assistant",
        "text": content[:QUOTE_TEXT_LIMIT],
        "digest": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "truncated": len(content) > QUOTE_TEXT_LIMIT,
    }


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
            # 没有强度开关的模型落成 `off`：`model/request` 记的是这一轮实际生效的档位。
            reasoning_effort=pending.reasoning_effort or "off",
        )
        env = replace(env, provider=pending.provider, settings=settings)
    if permission is not None:
        settings = replace(settings, sandbox=permission.sandbox, approval=permission.approval)
        env = replace(env, settings=settings)
    handle.env = env
    handle.settings = settings


def _begin_turn(
    handle: HostSession,
    content: str | None,
    goal_round: GoalRound | None = None,
    *,
    message_source: Mapping[str, Any] | None = None,
    quote: Mapping[str, object] | None = None,
    attachments: Sequence[StoredAttachment] = (),
    trigger: Mapping[str, Any] | None = None,
) -> str:
    """开一轮。`message_source` 只由团队消息给（`{"kind": "agent", …}`），人话是缺省。

    两者不会同时给：goal 轮次的来源由 `goal_round` 自己派生（`run_turn` 里判）。
    """
    _apply_pending(handle)
    handle.turns += 1
    turn_id = f"s{handle.turns}"
    handle.status = SESSION_RUNNING
    cancel = asyncio.Event()
    handle.cancel = cancel
    handle.task = asyncio.create_task(
        _run_turn(
            handle,
            turn_id,
            content,
            cancel,
            goal_round,
            message_source=message_source,
            quote=quote,
            attachments=attachments,
            trigger=trigger,
        )
    )
    return turn_id


async def _run_turn(
    handle: HostSession,
    turn_id: str,
    content: str | None,
    cancel: asyncio.Event,
    goal_round: GoalRound | None = None,
    *,
    message_source: Mapping[str, Any] | None = None,
    quote: Mapping[str, object] | None = None,
    attachments: Sequence[StoredAttachment] = (),
    trigger: Mapping[str, Any] | None = None,
) -> None:
    failed = False
    budget_cut = False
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
            message_trigger=None if goal_round is not None else trigger,
            goal_round=goal_round,
            # 团队消息开启的轮：来源随轮首那条 `user/message` 一起落账（C-07）；人话的
            # 引用快照同理，随同一条记录落账（卡 5）。
            message_source=message_source,
            quote=quote,
        )
        handle.steps += turn.steps
        # 团队预算熔断是**这次运行**的收尾（C-08）：会话以同词 `session/end` 结束，
        # 不回到 idle，也不再开轮——预算已经花掉，再跑一步只会立刻再熔断一次。
        budget_cut = turn.stop_reason == STOP_TEAM_BUDGET_EXCEEDED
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
        if budget_cut:
            handle.queue.clear()
            ended = end_session(
                env=handle.env, stop_reason=STOP_TEAM_BUDGET_EXCEEDED, steps=handle.steps
            )
            handle.status = SESSION_ENDED
            handle.stream_ended = True
            handle.ended_by_failure = ended is not None
        elif failed:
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
                _begin_turn(
                    handle,
                    queued.content,
                    quote=queued.quote,
                    attachments=queued.attachments,
                    trigger=queued.trigger,
                )
            elif (team_message := take_team_message(handle.env)) is not None:
                # 队友的消息在轮边界开新轮，也压过目标的自动续轮（同一份「人优先」口径）。
                _begin_turn(handle, team_message.content, message_source=team_message.source())
            elif decision is not None and decision.kind == "continue":
                assert decision.goal is not None
                _begin_turn(
                    handle,
                    None,
                    GoalRound(goal=decision.goal, round=decision.round),
                )
        if handle.status == SESSION_ENDED and handle.state is not None:
            # 根会话收尾连带它的 roster（C-10）：成员是进程内资产，不能留成孤儿。
            await stop_members(handle.state, root_session_id=handle.log.session_id)


def cancel_session(handle: HostSession) -> bool:
    """只取消当前轮；没有轮在跑返回 False（一条记录都不写）。

    轮如果停在 approval 上，未决的 future 塌成 `UNAVAILABLE`（design D7），门不默认批准。

    取消会级联到 roster 内的成员（BL-05 人裁 A 案）：人按「停止」时不该有队友留在后台
    继续烧 token。级联**只置取消位**（`cancel_members`），不等待、不摘条目——`202` 必须
    在成员收尾之前返回，成员的 `session/end` 仍由它自己的取消路径写。根空闲时在下面
    第一句就返回 `False`，所以那个分支一个成员都不碰。
    """
    if handle.status != SESSION_RUNNING or handle.cancel is None:
        return False
    handle.cancel.set()
    if handle.state is not None:
        cancel_members(handle.state, root_session_id=handle.log.session_id)
    for pending in handle.questions.values():
        if not pending.done():
            pending.set_result(None)
    for answer in handle.approvals.values():
        if not answer.done():
            answer.set_result(None)
    for plan in handle.plans.values():
        if not plan.done():
            plan.set_result(None)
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
    # 跨重启 resume 也要恢复「显式给了密钥文件」这条事实，否则回落 `.env`（V7 回归）。
    "api_key_file",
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
) -> HostSession | ChildEntry | Failure:
    """同进程已结束的会话置回 idle；磁盘索引里的会话从日志重装配（跨重启）。

    重装配零写盘：只 `EventLog.open` 续号，不补 `session/start`；首条新消息到达才续写。
    索引只收尾部闭合（末条 `session/end`）的日志，硬杀未闭合日志走 404（缺口处理留 CLI
    `--resume`）。

    已收尾的 Team 成员（索引条目带 `depth=1` 与父链两键）走**成员路径**（S3-C1）：保留
    Lead 绑定、名字 / preset 与 roster 条目，读面仍是十键；Lead 不在世时回
    `SESSION_READ_ONLY`（ADR-0081）。只有拿不到成员身份的条目才退化成根会话。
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
    if session_id in state.children:
        # 活着的成员（含已经续聊回来的）：它没有「已结束」这个状态，与根会话同口径。
        return Failure("SESSION_BUSY", "成员会话还在，不能 resume", EXIT_INVALID_ARGUMENT)
    indexed = state.index.get(session_id)
    if indexed is None:
        return Failure("SESSION_NOT_FOUND", f"没有会话 {session_id}", EXIT_INVALID_ARGUMENT)
    if _is_member_entry(indexed):
        return _resume_member(state, session_id, indexed, environ)
    return _reassemble_session(state, session_id, environ)


def _is_member_entry(indexed: Mapping[str, object]) -> bool:
    """索引条目是不是一个成员：父链三键都在（`depth=1`）。普通子代理没有名字，也按根续。"""
    return (
        indexed.get("depth") == 1
        and indexed.get("parent_session_id") is not None
        and indexed.get("parent_tool_call_id") is not None
    )


@dataclass(frozen=True)
class _ResumeFacts:
    """从一份闭合日志里取出的重装配事实：记录本身、`session/start`、设置与围栏根。"""

    records: list[EventRecord]
    start: EventRecord
    values: dict[str, Any]
    workspace: str | None


def _resume_facts(state: HostState, session_id: str) -> _ResumeFacts | Failure:
    """读日志 → 校验起点 → 折出重装配要的设置：根会话与成员共用这一段。"""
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
    workspace = _resume_workspace(state, start)
    if isinstance(workspace, Failure):
        return workspace
    return _ResumeFacts(
        records=records, start=start, values=_restored_values(records, start), workspace=workspace
    )


def _resume_workspace(state: HostState, start: EventRecord) -> str | Failure | None:
    """围栏根：远程可达模式固定为启动根；loopback 交给 `assemble` 自己从日志读。"""
    fixed = state.fixed_workspace
    if fixed is None:
        # loopback：不把日志值当显式 workspace 传下去——`assemble` 自己从日志读，
        # 目录缺失才会按 `WORKSPACE_MISSING` 失败（显式 workspace 不做存在性检查）。
        return None
    log_workspace = start.payload.get("workspace")
    if not isinstance(log_workspace, str) or Path(log_workspace).resolve() != fixed.resolve():
        return Failure(
            "INVALID_ARGUMENT",
            f"远程会话的工作区由启动期固定为 {fixed}",
            EXIT_INVALID_ARGUMENT,
        )
    return str(fixed)


def _restored_values(records: Sequence[EventRecord], start: EventRecord) -> dict[str, Any]:
    """重装配的设置：`session/start` 兜底，最后一次请求 / 最后一次权限切换优先。"""
    values = {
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
            # 强度也以「最后一条实际请求」为准：重启后新会话沿用旧档位，不回落到启动配置。
            "reasoning_effort",
        ):
            value = last_request.payload.get(key)
            if value is not None:
                values[key] = value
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
                values[key] = value
    # 视觉能力的回落顺序是「最后一条 model/request → session/start → false」：
    # 旧日志两处都缺键时按关处理，不借重启进程的配置文件。
    values.setdefault("vision", False)
    return values


def _reassemble_session(
    state: HostState, session_id: str, environ: Mapping[str, str]
) -> HostSession | Failure:
    """从日志事实重建一个 idle 句柄：工作区/围栏/模型设置都取 `session/start`。

    父链（`parent_session_id` / `depth` / `parent_tool_call_id`）不在这条路径上：
    `assemble` 的 host 入口不接收这三项，所以复活出来的必然是根会话；它们只作历史
    事实留在日志与索引条目里（`resume_session` 的 docstring 是这条口径的定案处）。
    """
    facts = _resume_facts(state, session_id)
    if isinstance(facts, Failure):
        return facts
    prepared = assemble(
        replace(state.defaults, resume=session_id, workspace=facts.workspace, **facts.values),
        environ,
        entry=ENTRY_HOST,
        allow_danger_full_access=state.allow_danger_full_access,
        allow_auto_approval=state.allow_auto_approval,
        write_deny_provider=state.write_deny_provider,
        attachment_root=state.attachments.root,
    )
    if isinstance(prepared, Failure):
        return prepared
    handle = _wire_handle(
        state,
        prepared,
        _session_env(prepared, leases=state.leases, team=state.team),
        created_at=facts.start.ts,
        environ=environ,
    )
    # 续轮的轮/步编号从日志事实接着数，不从 1 重来（turn_id 是 `s{轮次}`）。
    handle.turns = sum(1 for record in facts.records if record.type == "turn/start")
    handle.steps = sum(1 for record in facts.records if record.type == "step/start")
    _seed_attachments(handle, facts.records)
    handle.title = _stored_title(handle.log.path) or _title_from_records(
        facts.records, session_id=session_id
    )
    return handle


def _member_identity(
    lead_log_path: Path, parent_tool_call_id: str
) -> tuple[str, str | None, str] | Failure:
    """成员身份的唯一来源：Lead 日志里派发它的那条 `tool/call`（`team_spawn` 的入参）。

    名字 / preset / 任务正文都从 Lead 的日志反查，读不出派发记录就是「认不出这是谁」——
    不能退化成根会话续聊（那会丢掉团队归属，ADR-0081）。
    """
    records = read_events(lead_log_path)
    if isinstance(records, LogReadFailure) or not records:
        return Failure(
            "LOG_UNREADABLE",
            f"读不出 Lead 会话日志：{lead_log_path.stem}",
            EXIT_INTERNAL_ERROR,
        )
    for record in records:
        if record.type != "tool/call" or record.payload.get("name") != "team_spawn":
            continue
        if record.payload.get("tool_call_id") != parent_tool_call_id:
            continue
        arguments = record.payload.get("arguments")
        name = arguments.get("name") if isinstance(arguments, Mapping) else None
        preset = arguments.get("preset") if isinstance(arguments, Mapping) else None
        task = arguments.get("task") if isinstance(arguments, Mapping) else None
        if isinstance(name, str) and name:
            return (
                name,
                preset if isinstance(preset, str) else None,
                task if isinstance(task, str) else "",
            )
        break
    return Failure(
        "SESSION_NOT_FOUND",
        f"Lead 日志里没有 {parent_tool_call_id} 的派发记录",
        EXIT_INVALID_ARGUMENT,
    )


# Lead 不在世时成员会话的只读原因（S3-C1）：宿主错误信封只有 code/detail，原因写进 detail。
LEAD_UNAVAILABLE = "lead_unavailable：Lead 会话不在世，成员会话只读"


def _resume_member(
    state: HostState,
    session_id: str,
    indexed: Mapping[str, object],
    environ: Mapping[str, str],
) -> ChildEntry | Failure:
    """已结束成员续聊：保留团队归属，重挂运行时但不写 `session/start`（S3-C1）。

    归属链只活在进程内：`depth=1` + 父链两键 + 名字 / preset 由 Lead 日志反查，条目登记
    回 `state.children`（roster 的唯一真相）。围栏按成员自己日志里的 `sandbox` 与工作区
    恢复，MUST NOT 退化成宿主启动默认值。
    """
    lead_id = indexed.get("parent_session_id")
    tool_call_id = indexed.get("parent_tool_call_id")
    assert isinstance(lead_id, str) and isinstance(tool_call_id, str)
    lead = state.sessions.get(lead_id)
    if lead is None or lead.status == SESSION_ENDED:
        # 只读：可看历史（`/history/events` 走索引，不经这里），不能续聊、不能改归属。
        return Failure("SESSION_READ_ONLY", LEAD_UNAVAILABLE, EXIT_INVALID_ARGUMENT)
    limit = lead.settings.team_max_members
    if len(roster_of(state, lead_id)) >= limit:
        return Failure(
            "TOO_MANY_MEMBERS",
            f"同时在世的成员上限是 {limit}，{session_id} 没能续上",
            EXIT_INVALID_ARGUMENT,
        )
    identity = _member_identity(lead.log.path, tool_call_id)
    if isinstance(identity, Failure):
        return identity
    name, preset, task = identity
    facts = _resume_facts(state, session_id)
    if isinstance(facts, Failure):
        return facts
    prepared = assemble(
        replace(state.defaults, resume=session_id, workspace=facts.workspace, **facts.values),
        environ,
        entry=ENTRY_HOST,
        allow_danger_full_access=state.allow_danger_full_access,
        allow_auto_approval=state.allow_auto_approval,
        write_deny_provider=state.write_deny_provider,
        attachment_root=state.attachments.root,
    )
    if isinstance(prepared, Failure):
        return prepared
    prepared = replace(
        prepared,
        settings=replace(
            prepared.settings,
            depth=1,
            parent_session_id=lead_id,
            parent_tool_call_id=tool_call_id,
            team_enabled=True,
            team_member_name=name,
            subagent_preset=preset,
        ),
    )
    env = _session_env(prepared, leases=state.leases, team=state.team, member=True)
    title = task or str(indexed.get("title") or "")
    if not register_child_started(
        state,
        env,
        tool_call_id,
        title,
        asyncio.Event(),
        name=name,
        preset=preset,
        resumed=True,
    ):
        return Failure(
            "INVALID_ARGUMENT",
            f"成员名字 {name} 已经在 {lead_id} 的 roster 里",
            EXIT_INVALID_ARGUMENT,
        )
    return state.children[session_id]


def start_member_drive(state: HostState, session_id: str) -> asyncio.Task[None] | None:
    """给停在 idle 的续聊成员起后台驱动：已有驱动在跑就复用，非续聊成员返回 `None`。

    与 `team_spawn` 的成员任务同一个用处——让成员活过这次 HTTP 请求（`stop_members` 等它）。
    """
    entry = state.children.get(session_id)
    if entry is None or not entry.resumed or entry.env is None:
        return None
    if entry.task is not None and not entry.task.done():
        return entry.task
    entry.task = asyncio.create_task(_drive_resumed_member(state, entry, entry.env))
    return entry.task


async def _drive_resumed_member(state: HostState, entry: ChildEntry, env: SessionEnv) -> None:
    """续聊成员的轮驱动（S3-C1）：不写 `session/start`，只补「若干轮 → 收尾」这一段。

    卡 4 的白名单不含 `loop/turn_loop.py`，所以不复用 `run_session_env`（它第一步固定写
    `session/start`）。逐点照它的口径：轮边界取件、每轮恰一次 `run_turn` + `settle_turn` +
    `member_turn_receipt`，取消置位或预算熔断时收尾；轮 / 步编号从日志事实接着数（`s{轮次}`）。
    """
    records = read_events(entry.log.path)
    if isinstance(records, LogReadFailure):
        return
    turns = sum(1 for record in records if record.type == "turn/start")
    steps = sum(1 for record in records if record.type == "step/start")
    cancel = entry.cancel
    turn = None
    while True:
        message = None if cancel.is_set() else take_team_message(env)
        if message is None:
            # 已有消息先取（取件先于等待）；停在轮边界就是可观察的 `idle`。
            message = await wait_team_message(env, cancel, env.settings.team_idle_seconds)
        if message is None:
            break
        turn = await run_turn(
            env=env,
            turn_id=f"s{turns + 1}",
            first_step_index=steps + 1,
            cancel=cancel,
            user_message=message.content,
            message_source=message.source(),
        )
        if turn.stop_reason not in STOP_REASONS:
            # 内核坏了：不再开轮，也不写 `session/end`（与 `run_session_env` 同一条口径）。
            return
        turns += 1
        steps += turn.steps
        settlement = settle_turn(env=env, turn=turn, steps=steps, goal_round=False)
        if settlement.failure is not None:
            return
        emit_member_turn_receipt(env, turn=turns, stop_reason=turn.stop_reason, steps=steps)
        if turn.stop_reason == STOP_TEAM_BUDGET_EXCEEDED:
            break
    if turn is not None:
        end_session(env=env, stop_reason=turn.stop_reason, steps=steps)
    # 收尾登记与派发路径同一个回调：摘活条目、写索引（父链仍取 settings）、通知 Lead。
    child_finished(state, env)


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
        for plan in handle.plans.values():
            if not plan.done():
                plan.set_result(None)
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
        # 服务退出也是 v1 的三条回收路径之一（C-10）：每个根会话名下的成员一起收尾。
        await stop_members(state, root_session_id=handle.log.session_id)
