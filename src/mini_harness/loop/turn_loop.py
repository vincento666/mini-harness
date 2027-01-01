"""显式轮主循环：记账 → 装配上下文 → 调模型 → 派发工具 → 判定停止。"""

from __future__ import annotations

import asyncio
import json
import os
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol, get_args, runtime_checkable

from mini_harness.components import (
    DEFAULT_MAX_PARALLEL_TOOLS,
    SessionComponents,
    ToolPolicy,
)
from mini_harness.context.budget import (
    budget_reading,
    pressure_budget,
    trigger_line,
)
from mini_harness.contracts import contract_home, load_contracts, render_removed
from mini_harness.events.fold import (
    GOAL_POLICY_VERSION,
    PURPOSE_COMPACTION,
    AssembledContext,
    Message,
    assembled_payload,
    fold_plan_mode,
)
from mini_harness.events.projection import project
from mini_harness.events.reader import LogReadFailure, read_events
from mini_harness.events.record import EventRecord
from mini_harness.events.writer import EventLog, LogWriteFailure
from mini_harness.goals import (
    GoalRound,
    GoalRuntime,
    GoalSnapshot,
    abort_goal,
    advance_round,
    entry_of,
    exhaust_goal,
    fold_goal,
    opened_by_human,
    render_goal_round,
)
from mini_harness.loop.goal_driver import NO_CONTINUE_REASONS, RoundDecision, next_round
from mini_harness.loop.settings import SessionSettings, TeamBudget
from mini_harness.memory import SCOPES, MemoryState, render_memory
from mini_harness.provider.contract import (
    AssistantTurn,
    Block,
    DeltaSink,
    Provider,
    ProviderFailure,
    ReasoningBlock,
    ReasoningSink,
    TextBlock,
    ToolCall,
    ToolDeltaSink,
    Usage,
)
from mini_harness.session.delegation import DelegationState
from mini_harness.session.stream import ChunkProducer, SessionStream
from mini_harness.skills import catalog_digest, render_catalog_message
from mini_harness.tools.dispatch import ApprovalAsked, DispatchOutcome, dispatch_tool_call
from mini_harness.tools.fences import (
    STDIN_APPROVAL_GATE,
    UNAVAILABLE_PLAN_GATE,
    UNAVAILABLE_QUESTION_GATE,
    ApprovalGate,
    DispatchContext,
    PlanGate,
    QuestionGate,
    reads_from_records,
)
from mini_harness.tools.registry import (
    CAPABILITY_ASK_USER,
    CAPABILITY_PRESENT,
    ToolCatalog,
    ToolResult,
)
from mini_harness.tools.team_messaging import AgentMessage

# `turn/end.stop_reason` 的词表：常量与 `Literal` 同源，加一个值只改这一处。
StopReason = Literal[
    "MODEL_COMPLETED",
    "TOOL_CALLS",
    "MAX_STEPS",
    "PROVIDER_ERROR",
    "NETWORK_ERROR",
    "ABORTED",
    "FENCE_DENIED",
    "CONTEXT_WINDOW_EXCEEDED",
    "TEAM_BUDGET_EXCEEDED",
]

STOP_MODEL_COMPLETED = "MODEL_COMPLETED"
STOP_TOOL_CALLS = "TOOL_CALLS"
STOP_MAX_STEPS = "MAX_STEPS"
STOP_PROVIDER_ERROR = "PROVIDER_ERROR"
STOP_NETWORK_ERROR = "NETWORK_ERROR"
STOP_ABORTED = "ABORTED"
STOP_FENCE_DENIED = "FENCE_DENIED"
STOP_CONTEXT_WINDOW_EXCEEDED = "CONTEXT_WINDOW_EXCEEDED"
STOP_TEAM_BUDGET_EXCEEDED = "TEAM_BUDGET_EXCEEDED"
STOP_REASONS: frozenset[str] = frozenset(get_args(StopReason))

# 哪个入口开的这个会话：`session/start.payload.entry` 只有这四个值（design D1；H1 加 `host`）。
SessionEntry = Literal["run", "chat", "serve", "host", "subagent"]
ENTRY_RUN: SessionEntry = "run"
ENTRY_CHAT: SessionEntry = "chat"
ENTRY_SERVE: SessionEntry = "serve"
ENTRY_HOST: SessionEntry = "host"
ENTRY_SUBAGENT: SessionEntry = "subagent"


def capabilities_for_entry(entry: SessionEntry) -> frozenset[str]:
    """本次入口声明的宿主能力：chat 与 host 有壳/有人在，其余入口是 headless 面。"""
    if entry in (ENTRY_CHAT, ENTRY_HOST):
        return frozenset({CAPABILITY_PRESENT, CAPABILITY_ASK_USER})
    return frozenset()


# provider 失败码里只有这一种触发请求级压缩与一次重试（ADR-0019）。
PROVIDER_CONTEXT_OVERFLOW = "PROVIDER_CONTEXT_OVERFLOW"

# 这两类是「无法联网」：请求根本没走通，不是上游返回了错误状态。命中即停轮，不续步。
NETWORK_FAILURE_CODES: frozenset[str] = frozenset({"PROVIDER_TRANSPORT", "PROVIDER_TIMEOUT"})

# 工具结果里表示网络不可用的两个词：权限拒绝与执行期网络故障。命中即停轮。
NETWORK_TOOL_OUTCOMES: frozenset[str] = frozenset({"NETWORK_DISABLED", "NETWORK_ERROR"})

# 同一步里同时在跑的只读调用上限；会改动文件的调用不吃这个额度，它们串行。
MAX_PARALLEL_TOOLS = DEFAULT_MAX_PARALLEL_TOOLS

# 被超时或取消打断的结果词，各配一条 `tool/cancelled`。
CANCELLED_OUTCOMES: frozenset[str] = frozenset({"TOOL_TIMEOUT", "TOOL_CANCELLED"})


@dataclass(frozen=True)
class RunOutcome:
    """一次运行的结果：CLI 层据此映射退出码。"""

    session_id: str
    stop_reason: str
    steps: int
    failure_code: str | None = None
    detail: str = ""


@dataclass
class SkillCatalogState:
    """模型目录的状态：上次发出的指纹与消息 seq（M14+）。"""

    last_digest: str | None = None
    last_seq: int | None = None


@dataclass
class ContractState:
    """工作区契约的状态：上次发出的指纹、消息 seq 与路径（M14a）。"""

    last_digest: str | None = None
    last_seq: int | None = None
    last_paths: tuple[str, ...] = ()


@dataclass
class QuestionRuntime:
    """本轮最后一个没有答案的问题（进程内，不落盘）。轮首清零，轮尾还在就不自动续跑。"""

    pending: str | None = None


@dataclass
class BudgetRuntime:
    """团队预算的运行级读数（C-08 / D11）：token、已完成步数、运行起点。

    唯一的写者是步末（每步加该步 `usage` 的四桶、步数 +1），读者是同一步末的预算判定；
    `started_at` 在**第一次开轮**时打点（不是进程启动、也不是 `ts`），所以宿主里人机之间的
    空闲不计入墙钟。它不落盘：日志里的 `step/end.stop_reason` 已经是结论，`replay` 不重算。
    """

    started_at: float | None = None
    tokens: int = 0
    steps: int = 0

    def mark_started(self, now: float) -> None:
        if self.started_at is None:
            self.started_at = now

    def consume(self, usage: Usage) -> None:
        """一步的用量进总账：四桶相加，`reasoning` 是 `output` 的子集，不再加一次。"""
        self.tokens += (
            usage.input_tokens
            + usage.cache_read_tokens
            + usage.cache_write_tokens
            + usage.output_tokens
        )

    def exceeded(self, limits: TeamBudget, *, now: float) -> str | None:
        """超限的维度说明（`token` / `墙钟` / `步数`），没超返回 `None`。"""
        if limits.max_tokens and self.tokens > limits.max_tokens:
            return f"token {self.tokens} 超过上限 {limits.max_tokens}"
        if limits.max_wall_seconds and self.started_at is not None:
            elapsed = now - self.started_at
            if elapsed > limits.max_wall_seconds:
                return f"墙钟 {elapsed:.1f}s 超过上限 {limits.max_wall_seconds}s"
        if limits.max_steps and self.steps >= limits.max_steps:
            return f"步数 {self.steps} 达到上限 {limits.max_steps}"
        return None


# 步末钩子：`(step_id, content)`。入口用它补打在流式里没有增量的那一步（chat 的渲染器）；
# host 与 `--no-stream` 不装——前者由 SSE 的 durable 帧承载，后者由轮末投影打印。
StepEndSink = Callable[[str, str], None]


@dataclass(frozen=True)
class SessionEnv:
    """一次会话的冻结环境：轮调用不再一路结伴（ADR-0002 第 21 条）。

    `cancel` 故意不在这里——每一轮一个取消事件（design D7），它是轮的入参而不是会话的。
    """

    provider: Provider
    log: EventLog
    settings: SessionSettings
    components: SessionComponents
    approval_gate: ApprovalGate = STDIN_APPROVAL_GATE
    question_gate: QuestionGate = UNAVAILABLE_QUESTION_GATE
    # 确认卡应答门（`schedule_confirm_write_plan`）：缺省无人值守；宿主挂 HostPlanGate。
    plan_gate: PlanGate = UNAVAILABLE_PLAN_GATE
    # 会话层统一增量流（session-stream）：正文、思考、工具参数三条 sink 都收敛到这里。
    # 为空时不装任何 sink，provider 走非流式路径，行为与加这个能力之前逐点相同。
    stream: SessionStream | None = None
    # 步末回退（restore-chat-streaming）：`step/end` 落盘之后、下一步开始之前调用。
    on_step_end: StepEndSink | None = None
    # 委派账本：活跃子代理数与宿主登记回调（M12）；每个会话一份。
    delegation: DelegationState = field(default_factory=DelegationState)
    skill_catalog: SkillCatalogState = field(default_factory=SkillCatalogState)
    # 工作区契约：每 turn 观察两份 AGENTS.md，指纹变了才重发；首页目录取自环境。
    contracts_home: Path = field(default_factory=lambda: contract_home(os.environ))
    contracts: ContractState = field(default_factory=ContractState)
    # 基础记忆（MEM1）：store 在会话组合里，随 `components.memory`；观察状态随会话。
    memory_state: MemoryState = field(default_factory=MemoryState)
    # 目标武装位（M13）：进程内，不落盘（design D5）。
    goal_runtime: GoalRuntime = field(default_factory=GoalRuntime)
    # 本轮里最后一个没有答案的问题（`ask_user` 的 `QUESTION_UNAVAILABLE`）。
    # 轮首清零；轮尾还在就是「等人回答」，驱动据此不再自动续跑（design D11）。
    questions: QuestionRuntime = field(default_factory=QuestionRuntime)
    # 团队预算的运行级读数（C-08）：一个会话一份，跨轮累积；缺省全关时不参与判定。
    budget: BudgetRuntime = field(default_factory=BudgetRuntime)


@dataclass(frozen=True)
class TurnOutcome:
    """一轮怎么停的。会话是否继续由入口决定（ADR-0011），内核只报这一轮。

    `tool_calls` 是本轮真正派发过的工具调用数（含失败；取消/未派发不算）。驱动的停滞
    判定只看它：零调用的 goal 轮次是空转，不再开下一轮（D14）。
    """

    stop_reason: str
    steps: int
    failure_code: str | None = None
    detail: str = ""
    tool_calls: int = 0


def _append_all(
    log: EventLog, events: Sequence[tuple[str, dict[str, Any]]]
) -> LogWriteFailure | None:
    """按顺序追加一组事件；第一个写失败就是结果，后续事件不再写。"""
    for event_type, payload in events:
        outcome = log.append(event_type, payload)
        if isinstance(outcome, LogWriteFailure):
            return outcome
    return None


@dataclass(frozen=True)
class InternalFailure:
    """执行区间逃出来的异常：不是工具的结果，是内核自己的故障。

    `code` 故意在 `StopReason` 词表外——写不出 `step/end`，也就不写；它走 `error/internal`。
    """

    code: str
    detail: str
    tool_call_id: str | None = None


def _turn_failure(
    failure: LogWriteFailure | LogReadFailure | InternalFailure, steps: int
) -> TurnOutcome:
    """内核失败作为轮的结果。`stop_reason` 取失败码，它不是 `step/end` 的词表值：
    内核坏了就写不出 `step/end`，也就写不出 `turn/end`。"""
    return TurnOutcome(
        stop_reason=failure.code,
        steps=steps,
        failure_code=failure.code,
        detail=failure.detail,
    )


def _run_outcome(log: EventLog, outcome: TurnOutcome) -> RunOutcome:
    """轮的结果加上 session id 就是一次运行的结果。"""
    return RunOutcome(
        session_id=log.session_id,
        stop_reason=outcome.stop_reason,
        steps=outcome.steps,
        failure_code=outcome.failure_code,
        detail=outcome.detail,
    )


@dataclass
class _BatchOutcome:
    """一个派发批次的结果：内核失败（日志层坏了，或执行区间逃出了异常），或第一个围栏拒绝。"""

    failure: LogWriteFailure | LogReadFailure | InternalFailure | None = None
    denial_code: str | None = None
    denial_detail: str = ""
    # 网络类结果：第一个命中就是本轮的停机理由（`NETWORK_DISABLED` / `NETWORK_ERROR`）。
    network_code: str | None = None
    network_detail: str = ""
    network_call_id: str | None = None
    # 真正派发出去、产出了结果的调用数。取消与「未派发」不算动作（D14）。
    tool_calls: int = 0


async def _race_with_cancel(
    call: ToolCall,
    registry: ToolCatalog,
    context: DispatchContext,
    approval_gate: ApprovalGate,
    cancel: asyncio.Event,
    on_approval_request: ApprovalAsked,
) -> DispatchOutcome:
    """取消置位时打断正在执行的调用：被打断的那一条塌成 `TOOL_CANCELLED`。

    `dispatch_tool_call` 自己会把 `CancelledError` 塌成结果词；拿不到那个结果时这里补一条，
    于是「有 `tool/call` 必有 `tool/result`」不依赖工具配合。**只有 `CancelledError` 有这个兜底**：
    从执行区间逃出来的其它异常是内核故障，改名成取消就是往日志里写一件没发生过的事。
    """
    running = asyncio.create_task(
        dispatch_tool_call(call, registry, context, approval_gate, on_approval_request)
    )
    watcher = asyncio.create_task(cancel.wait())
    _, pending = await asyncio.wait({running, watcher}, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()
    settled = await asyncio.gather(running, watcher, return_exceptions=True)
    if isinstance(settled[0], DispatchOutcome):
        return settled[0]
    if isinstance(settled[0], asyncio.CancelledError):
        return DispatchOutcome(
            ToolResult("TOOL_CANCELLED", f"取消打断了正在执行的调用：{call.name}")
        )
    raise settled[0]


def _present_payload(call: ToolCall, result: ToolResult) -> dict[str, Any] | None:
    """`present` 成功时落一条产物事件；路径与标题来自工具 meta。"""
    if call.name != "present" or result.outcome != "OK" or result.meta is None:
        return None
    path = result.meta.get("present_path")
    title = result.meta.get("present_title")
    if not isinstance(path, str) or not isinstance(title, str):
        return None
    return {"path": path, "title": title}


def _todo_event_payload(call: ToolCall, outcome: str) -> dict[str, Any] | None:
    """`todo` 成功的调用落一条整表事件；其它工具或失败调用返回 None。"""
    if call.name != "todo" or outcome != "OK":
        return None
    items = call.arguments.get("items")
    if not isinstance(items, list):
        return None
    normalized: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            return None
        normalized.append(
            {
                "id": item.get("id"),
                "text": item.get("text"),
                "status": item.get("status", "pending"),
            }
        )
    return {"items": normalized}


_PLAN_CONFIRM_TOOL = "schedule_confirm_write_plan"
_PLAN_WRITE_TOOLS = frozenset(
    {"schedule_create_item", "schedule_update_item", "schedule_delete_item"}
)
# 事件写入侧对确认卡写路径脱敏——只留标识与控制键；排班正文（title/日期/时间）不进日志。
# 写工具入参不含 `reason`（`extra="forbid"` → 是无效入参）；非法调用带的 `reason` 文本同样不落日志。
_SCHEDULE_WRITE_KEEP_KEYS = ("id", "planId", "rowId", "toInbox", "expectedVersion")


def _redact_plan_arguments(name: Any, arguments: Any) -> dict[str, Any]:
    """确认卡计划正文不进会话事件日志（11 契约 §1 硬规则）。

    - `schedule_confirm_write_plan`：`rows[*]` 携带排班正文
      （title/plainDate/startsAt/endsAt/reason）→ 只留 `rowId` / `op` / `targetId` 与
      `rows_count`，正文只在进程内存里。
    - 三个写工具（`schedule_create_item` / `_update_item` / `_delete_item`）：显式传入的排班字段
      （含冲突调整重试的时间覆盖与同值 body）→ 只留 `id` / `planId` / `rowId` / `toInbox` /
      `expectedVersion`，其余不落日志（含非法调用带的 `reason` 文本）。
    别的工具原样返回。
    """
    raw = arguments if isinstance(arguments, dict) else {}
    if name == _PLAN_CONFIRM_TOOL:
        out = {key: value for key, value in raw.items() if key != "rows"}
        rows = raw.get("rows")
        if isinstance(rows, list):
            out["rows_count"] = len(rows)
            out["rows"] = [
                {k: row[k] for k in ("rowId", "op", "targetId") if k in row}
                for row in rows
                if isinstance(row, dict)
            ]
        return out
    if name in _PLAN_WRITE_TOOLS and _on_plan_write_path(raw):
        # 只脱敏确认卡写路径（入参里带确认卡引用键）；非确认卡写路径行为不变。
        return {key: value for key, value in raw.items() if key in _SCHEDULE_WRITE_KEEP_KEYS}
    return dict(raw)


def _on_plan_write_path(raw: dict[str, Any]) -> bool:
    """这次写工具调用是不是确认卡写路径：入参里出现确认卡引用键（`planId` 或 `rowId`）。

    按「键出现」判定，不要求两键都是合法字符串：非法形状（`planId=123`、只带 `planId`）
    同样是模型引用确认卡，其参数与校验错误文本也必须脱敏，否则非法调用反而漏正文。
    """
    return "planId" in raw or "rowId" in raw


def _redact_write_result(name: str, arguments: Any, content: str) -> str:
    """确认卡写路径的 `tool/result` 不回显整条 item（排班正文不进 tool/result 与后续上下文）。"""
    raw = arguments if isinstance(arguments, dict) else {}
    if name not in _PLAN_WRITE_TOOLS or not _on_plan_write_path(raw) or not content:
        return content
    try:
        payload = json.loads(content)
    except ValueError:
        # 非 JSON 内容里只有**入参校验错误**会带入参值：`dispatch` 在 `args_model.model_validate`
        # 失败时产出的 `工具 {name} 的入参不合法：{ValidationError}`（Pydantic `input_value`）。
        # 其余纯文本结果（审批被拒「没有获得批准：…」、取消、只读档位围栏拒绝、日志写失败等）
        # 是内核自产、不含入参值 —— 保持原样，不得误改成「入参不合法」。
        prefix = f"工具 {name} 的入参不合法"
        if not content.startswith(prefix):
            return content
        return f"工具 {name} 的入参不合法（确认卡写路径，不回显入参值）"
    if not isinstance(payload, dict):
        return content
    item = payload.get("item")
    if isinstance(item, dict):
        # 任何排班正文字段都不留在 tool/result：只留标识（结果回卡与单行撤销要 id）。
        payload = {**payload, "item": {key: item[key] for key in ("id",) if key in item}}
        return json.dumps(payload, ensure_ascii=False)
    return content


def _redact_plan_blocks(blocks: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """`model/response.blocks` / `model/attempt.partial_blocks` 里的工具调用同样脱敏。"""
    out: list[dict[str, Any]] = []
    for block in blocks:
        if isinstance(block, dict) and block.get("type") == "tool-call":
            out.append(
                {
                    **block,
                    "arguments": _redact_plan_arguments(block.get("name"), block.get("arguments")),
                }
            )
        else:
            out.append(block)
    return out


def _approval_request_payload(
    step_id: str, call: ToolCall, brief: str | None = None
) -> dict[str, Any]:
    """`approval/request` 的形状；计划复核额外带 `purpose` 与计划正文（M14c）。

    `brief` 是工具在提问前现算的审批简报（A-7）：宿主的审批门只看这条落盘记录，壳的审批条
    也只读它——所以四类信息必须随记录一起走，不能只留在 `detail` 里。
    """
    payload: dict[str, Any] = {
        "step_id": step_id,
        "tool_call_id": call.id,
        "name": call.name,
        "arguments": _redact_plan_arguments(call.name, call.arguments),
    }
    if call.name == "exit_plan_mode":
        payload["purpose"] = "plan-review"
        payload["plan"] = call.arguments.get("plan", "")
    if brief:
        payload["brief"] = brief
    plan_id, row_id = call.arguments.get("planId"), call.arguments.get("rowId")
    if (
        call.name in ("schedule_create_item", "schedule_update_item", "schedule_delete_item")
        and isinstance(plan_id, str)
        and isinstance(row_id, str)
    ):
        # 确认卡凭证消费留痕（ADR-0083 G4）：沿用 `approval/request`，带 source/plan_id/row_id。
        payload["source"] = "plan_card"
        payload["plan_id"] = plan_id
        payload["row_id"] = row_id
    return payload


async def _dispatch_batch(
    *,
    log: EventLog,
    step_id: str,
    calls: Sequence[ToolCall],
    tool: ToolPolicy,
    settings: SessionSettings,
    approval_gate: ApprovalGate,
    cancel: asyncio.Event,
    session: SessionEnv | None = None,
) -> _BatchOutcome:
    """派发一步声明的工具调用批次：只读的并发、会改动文件的串行。

    `tool/call` 由「前一个已经轮到过——开始派发或放弃」这条链保证按声明顺序落盘；结果在产生时落盘
    （`settle`），所以 `tool/result` 之间是完成顺序。围栏拒绝之后，还没开始的调用不再派发
    （连 `tool/call` 都不写），已经开始的照常跑完并落结果。取消置位之后不再派发：未派发的落一对
    记录（`tool/call` 加 `ABORTED_BEFORE_DISPATCH`），已经开始的被打断并落 `TOOL_CANCELLED`。
    前缀只在本批次开始时取样一次，整批共用。
    """
    prefix = read_events(log.path)
    if isinstance(prefix, LogReadFailure):
        return _BatchOutcome(failure=prefix)
    context = DispatchContext.from_settings(
        settings,
        reads=reads_from_records(prefix, settings.workspace),
        session=session,
        plan_active=fold_plan_mode(prefix),
        question_gate=None if session is None else session.question_gate,
        plan_gate=None if session is None else session.plan_gate,
        goal=fold_goal(prefix),
        todos=project(prefix, "todos")["value"],
        human_driven=opened_by_human(prefix),
        entry=entry_of(prefix),
    )

    # `started` 是「轮到过：开始派发或放弃」；`finished` 是「整个跑完」。
    started: list[asyncio.Event] = [asyncio.Event() for _ in calls]
    finished: list[asyncio.Event] = [asyncio.Event() for _ in calls]
    exclusive: list[bool] = []
    for call in calls:
        definition = tool.lookup(call.name)
        # 策略只能追加独占，不能把内核判定的 exclusive 改回 parallel（E 不变量）。
        exclusive.append(
            definition is not None
            and (
                definition.concurrency == "exclusive" or tool.concurrency(definition) == "exclusive"
            )
        )
    stop = asyncio.Event()
    # 策略只能收窄并行上限；下限 1 防止 0/负数把批次卡死。
    read_slots = asyncio.Semaphore(max(1, min(tool.max_parallel, MAX_PARALLEL_TOOLS)))
    exclusive_slot = asyncio.Lock()
    outcome = _BatchOutcome()

    def begin(index: int, call: ToolCall) -> bool:
        failure = _append_all(
            log,
            [
                (
                    "tool/call",
                    _approval_request_payload(step_id, call),
                )
            ],
        )
        started[index].set()
        if failure is not None:
            outcome.failure = failure
            stop.set()
            return False
        return True

    def ask_logged(call: ToolCall, brief: str | None = None) -> bool:
        """「要问人」在提问之前先落盘：`approval/request` 先到日志，再到人跟前（D12）。

        写不进去就不问人——这一批已经注定失败，把人挂在提问前没有意义。
        """
        failure = _append_all(
            log,
            [
                (
                    "approval/request",
                    _approval_request_payload(step_id, call, brief),
                )
            ],
        )
        if failure is not None:
            outcome.failure = failure
            stop.set()
            return False
        return True

    def escaped(call: ToolCall, error: BaseException) -> None:
        """执行区间逃出来的异常不是结果：写 `error/internal`，让 run 以内部错误收尾。"""
        detail = f"{call.name}：{type(error).__name__}: {error}"
        written = _append_all(
            log,
            [
                (
                    "error/internal",
                    {"step_id": step_id, "tool_call_id": call.id, "detail": detail},
                )
            ],
        )
        outcome.failure = (
            written if written is not None else InternalFailure("INTERNAL_ERROR", detail, call.id)
        )
        stop.set()

    def settle(call: ToolCall, dispatched: DispatchOutcome) -> None:
        """结果在产生时落盘：一个调用跑完就把它的事件写进日志，不等同批其他调用（ADR-0012）。

        落盘顺序因此是完成顺序。单个调用自己的相对顺序不变：`approval/response` 在
        `tool/result` 之前，`tool/cancelled` 紧跟它，`error/fence` 在配对的 `tool/result` 之后。
        """
        written: list[tuple[str, dict[str, Any]]] = []
        if dispatched.approval is not None:
            # `approval/request` 已经在提问之前落盘了（`ask_logged`），这里只补结论。
            written.append(
                (
                    "approval/response",
                    {
                        "step_id": step_id,
                        "tool_call_id": call.id,
                        "decision": dispatched.approval,
                    },
                )
            )
        result_payload: dict[str, Any] = {
            "step_id": step_id,
            "tool_call_id": call.id,
            "outcome": dispatched.result.outcome,
            "content": _redact_write_result(call.name, call.arguments, dispatched.result.content),
        }
        if dispatched.result.meta is not None:
            result_payload.update(dispatched.result.meta)
        # 停滞判定只看「有没有真的派发过一个调用」：取消、未派发、围栏拒绝都不算动作。
        if (
            dispatched.result.outcome not in CANCELLED_OUTCOMES
            and dispatched.result.outcome != "ABORTED_BEFORE_DISPATCH"
        ):
            outcome.tool_calls += 1
        written.append(("tool/result", result_payload))
        if dispatched.plan_exit:
            written.append(("plan/mode", {"active": False}))
        todo_payload = _todo_event_payload(call, dispatched.result.outcome)
        if todo_payload is not None:
            written.append(("todo/updated", todo_payload))
        present_payload = _present_payload(call, dispatched.result)
        if present_payload is not None:
            written.append(("present/artifact", present_payload))
        if dispatched.result.outcome in CANCELLED_OUTCOMES:
            written.append(
                (
                    "tool/cancelled",
                    {"step_id": step_id, "tool_call_id": call.id},
                )
            )
        if dispatched.fence_code is not None:
            written.append(
                (
                    "error/fence",
                    {
                        "step_id": step_id,
                        "tool_call_id": call.id,
                        "code": dispatched.fence_code,
                        "path": dispatched.path,
                        "raw_path": dispatched.raw_path,
                        "detail": dispatched.result.content,
                    },
                )
            )

        failure = _append_all(log, written)
        if failure is not None:
            outcome.failure = failure
            stop.set()
            return
        if dispatched.result.outcome in NETWORK_TOOL_OUTCOMES:
            # 网络不可用是轮的停机理由：不把余下的调用继续跑完，也不让模型下一步再试。
            stop.set()
            if outcome.network_code is None:
                outcome.network_code = dispatched.result.outcome
                outcome.network_detail = dispatched.result.content
                outcome.network_call_id = call.id
            return
        if dispatched.fence_code is not None:
            stop.set()
            if outcome.denial_code is None:
                outcome.denial_code = dispatched.fence_code
                outcome.denial_detail = dispatched.result.content

    def not_dispatched(call: ToolCall) -> None:
        """没开始的调用的那个结果词：`ABORTED_BEFORE_DISPATCH`（ADR-0011）。

        不配 `tool/cancelled`：「被打断」预设它开始过（design D5）。
        """
        settle(
            call,
            DispatchOutcome(
                ToolResult(
                    "ABORTED_BEFORE_DISPATCH",
                    f"取消在派发之前置位，这个调用没有开始：{call.name}",
                )
            ),
        )

    def abandoned(index: int, call: ToolCall) -> None:
        """取消置位后没轮到派发的调用：落一对记录。

        它被声明过，就要在日志里有个交代——步收尾后会话续跑时，assistant 的工具请求必须配平。
        """
        if not begin(index, call):
            return
        not_dispatched(call)

    async def one(index: int, call: ToolCall) -> None:
        try:
            await dispatch_one(index, call)
        except Exception as error:
            escaped(call, error)
        finally:
            # 放弃派发也要把这两条链传下去：否则排在它后面的调用会永远等一个不会开始的调用。
            started[index].set()
            finished[index].set()

    async def dispatch_one(index: int, call: ToolCall) -> None:
        if index > 0:
            await started[index - 1].wait()
            if exclusive[index] or exclusive[index - 1]:
                # 只有一对相邻的只读调用允许同时在跑；沾上「要改动」的都排队。
                # 于是「拒绝之后的调用不再派发」是这条规则保证的，不是碰巧的调度顺序。
                await finished[index - 1].wait()
        if exclusive[index]:
            async with exclusive_slot:
                # 拿到独占权之后才决定要不要开始：串行链上「已声明」不等于「已派发」。
                if cancel.is_set():
                    abandoned(index, call)
                    return
                if stop.is_set():
                    return
                if not begin(index, call):
                    return
                settle(
                    call,
                    await _race_with_cancel(call, tool, context, approval_gate, cancel, ask_logged),
                )
            return
        if cancel.is_set():
            abandoned(index, call)
            return
        if stop.is_set():
            return
        if not begin(index, call):
            return
        async with read_slots:
            # 拿到额度之后才决定要不要开始：排队期间「已声明」不等于「已派发」（design D5）。
            if cancel.is_set():
                not_dispatched(call)
                return
            settle(
                call,
                await _race_with_cancel(call, tool, context, approval_gate, cancel, ask_logged),
            )

    await asyncio.gather(*(one(index, call) for index, call in enumerate(calls)))
    if outcome.failure is not None and not isinstance(outcome.failure, InternalFailure):
        # 日志层坏了：后面的事件都写不出去。
        return outcome

    # 结果已经在 `settle` 里逐个落盘了；这里只交代批次结局。
    return outcome


# 摘要那次调用的指令文本：它进摘要调用的上下文，不进任何步的上下文。
# 文本本身在 components.py，轮循环从这里导入以保持旧导入路径可用。


def _retry_events(
    step_id: str, turn: AssistantTurn | ProviderFailure
) -> list[tuple[str, dict[str, Any]]]:
    """重试事实随结果回到步循环，由循环写进日志（不变量 A）。"""
    return [
        ("model/retry", {"step_id": step_id, "attempt": attempt.attempt, "status": attempt.status})
        for attempt in turn.attempts
    ]


@dataclass
class DeltaState:
    """本步流式事实：是否收到过非空 delta，以及首个 delta 与请求起点的时间。

    取消分叉要用 `streamed_any`：流过就说明屏幕上已有半句，不能再把半条回复写成 durable 真相；
    没流过就说明模型已完整返回、只是没流式，取消不该吞掉整段（restore-chat-streaming）。
    `first_delta_at` / `request_started_at` 只给 durable 的 `first_token_ms` 用。
    """

    streamed_any: bool = False
    first_delta_at: float | None = None
    request_started_at: float | None = None


def _first_token_ms(delta_state: DeltaState) -> float | None:
    """从请求起点到第一个非空 delta 的毫秒数；没有 delta 或没有起点时为 null。"""
    if delta_state.first_delta_at is None or delta_state.request_started_at is None:
        return None
    return round((delta_state.first_delta_at - delta_state.request_started_at) * 1000, 1)


def _notify_step_end(env: SessionEnv, step_id: str, content: str, steps: int) -> TurnOutcome | None:
    """调步末钩子。渲染器的故障不该打断一轮：记一条 `error/internal`，`step/end` 已经在盘上。"""
    if env.on_step_end is None:
        return None
    try:
        env.on_step_end(step_id, content)
    except Exception as error:
        written = env.log.append(
            "error/internal",
            {"step_id": step_id, "code": "RENDER_FAILED", "detail": str(error)},
        )
        if isinstance(written, LogWriteFailure):
            return _turn_failure(written, steps)
    return None


def _forward_reasoning(sink: ReasoningSink | None, step_id: str) -> ReasoningSink | None:
    """把宿主 sink 包成 provider 只认 `(index, text)` 的回调，绑定当前步。"""
    if sink is None:
        return None

    async def forward(_step_id: str, index: int, text: str) -> None:
        await sink(step_id, index, text)

    return forward


@dataclass
class _StepCapture:
    """收当前步已交付的 reasoning/text 前缀；取消/失败时它就是 interrupted/attempt 的内容。"""

    reasoning: list[str]
    text: list[str]

    def __init__(self) -> None:
        self.reasoning = []
        self.text = []

    def blocks(self) -> list[Block]:
        blocks: list[Block] = []
        if self.reasoning:
            blocks.append(ReasoningBlock(text="".join(self.reasoning)))
        if self.text:
            blocks.append(TextBlock(text="".join(self.text)))
        return blocks


def _capture_sinks(
    capture: _StepCapture,
    producer: ChunkProducer | None,
    delta_state: DeltaState | None = None,
) -> tuple[DeltaSink | None, ReasoningSink | None, ToolDeltaSink | None]:
    """把 provider sink 包成「先收前缀、再交给 chunk 生产者」；生产者没有也收。

    工具参数片段不写 `_StepCapture`，也不碰 `streamed_any` / `first_delta_at`：
    那是正文与思考的取消分叉与首 token 指标才认的事实（design §2.3）。
    """

    async def text(text_value: str) -> None:
        capture.text.append(text_value)
        if delta_state is not None and text_value:
            delta_state.streamed_any = True
            if delta_state.first_delta_at is None:
                delta_state.first_delta_at = time.monotonic()
        if producer is not None:
            await producer.text(text_value)

    async def reasoning(_step_id: str, index: int, text_value: str) -> None:
        capture.reasoning.append(text_value)
        if delta_state is not None and text_value:
            delta_state.streamed_any = True
            if delta_state.first_delta_at is None:
                delta_state.first_delta_at = time.monotonic()
        if producer is not None:
            await producer.reasoning(index, text_value)

    async def tool(_step_id: str, index: int, call_id: str, name: str, fragment: str) -> None:
        if producer is not None:
            await producer.tool(index, call_id, name, fragment)

    return text, reasoning, tool


def _abort_turn(
    log: EventLog,
    step_id: str,
    steps: int,
    blocks: Sequence[Block] = (),
    *,
    evidence: bool = False,
    delta_state: DeltaState | None = None,
) -> TurnOutcome:
    """流式取消的收尾：有已交付前缀写 interrupted message，否则只写 attempt + abort。"""
    events: list[tuple[str, dict[str, Any]]] = []
    if blocks:
        events.append(
            (
                "model/response",
                {
                    "step_id": step_id,
                    "content": "\n".join(
                        block.text for block in blocks if isinstance(block, TextBlock)
                    ),
                    "blocks": [block.model_dump(mode="json") for block in blocks],
                    "tool_calls": [],
                    "finish_reason": "interrupted",
                    "interrupted": True,
                    "streamed": delta_state.streamed_any if delta_state is not None else False,
                    "first_token_ms": (
                        _first_token_ms(delta_state) if delta_state is not None else None
                    ),
                },
            )
        )
    else:
        if evidence:
            events.append(
                (
                    "model/attempt",
                    {
                        "step_id": step_id,
                        "status": "aborted",
                        "error_code": STOP_ABORTED,
                        "partial_blocks": [],
                    },
                )
            )
    events.extend(
        [
            ("error/abort", {"step_id": step_id, "code": STOP_ABORTED, "detail": "取消被置位"}),
            ("step/end", {"step_id": step_id, "stop_reason": STOP_ABORTED}),
        ]
    )
    failure = _append_all(log, events)
    if failure is not None:
        return _turn_failure(failure, steps)
    return TurnOutcome(stop_reason=STOP_ABORTED, steps=steps)


async def _provider_error(
    log: EventLog,
    step_id: str,
    failure: ProviderFailure,
    steps: int,
    retry_events: Sequence[tuple[str, dict[str, Any]]],
    partial_blocks: Sequence[Block] = (),
) -> TurnOutcome:
    """provider 失败作为**步**收尾：有前缀先写 attempt，再 `error/model` + `step/end`（design D7）。

    轮的边界与 `session/end` 不在这里——它们归轮与入口（ADR-0011）。
    """
    attempt = (
        [
            (
                "model/attempt",
                {
                    "step_id": step_id,
                    "status": "error",
                    "error_code": failure.code,
                    "partial_blocks": _redact_plan_blocks(
                        [block.model_dump(mode="json") for block in partial_blocks]
                    ),
                },
            )
        ]
        if partial_blocks
        else []
    )
    network = failure.code in NETWORK_FAILURE_CODES
    detail = f"无法联网：{failure.detail}" if network else failure.detail
    stop_reason = STOP_NETWORK_ERROR if network else STOP_PROVIDER_ERROR
    written = _append_all(
        log,
        [
            *retry_events,
            *attempt,
            ("error/model", {"step_id": step_id, "code": failure.code, "detail": detail}),
            ("step/end", {"step_id": step_id, "stop_reason": stop_reason}),
        ],
    )
    if written is not None:
        return _turn_failure(written, steps)
    return TurnOutcome(
        stop_reason=stop_reason,
        steps=steps,
        failure_code=failure.code,
        detail=detail,
    )


async def _context_overflow(
    log: EventLog,
    step_id: str,
    steps: int,
    detail: str,
    retry_events: Sequence[tuple[str, dict[str, Any]]] = (),
) -> TurnOutcome:
    """上下文装不下时是**步**终止结果不是异常（不变量 D）：不调模型，直接收尾。

    两条触发路径共用这里——估算兜底与 provider 报出的超限产出同一个停止理由。会话是否结束归入口。
    """
    written = _append_all(
        log,
        [
            *retry_events,
            (
                "error/context",
                {"step_id": step_id, "code": STOP_CONTEXT_WINDOW_EXCEEDED, "detail": detail},
            ),
            ("step/end", {"step_id": step_id, "stop_reason": STOP_CONTEXT_WINDOW_EXCEEDED}),
        ],
    )
    if written is not None:
        return _turn_failure(written, steps)
    return TurnOutcome(
        stop_reason=STOP_CONTEXT_WINDOW_EXCEEDED,
        steps=steps,
        failure_code=STOP_CONTEXT_WINDOW_EXCEEDED,
        detail=detail,
    )


def _trigger_line(settings: SessionSettings) -> int:
    """从冻结设置算触发线：四个压缩参数只在装配时取一次。"""
    return trigger_line(
        settings.window,
        settings.reserve,
        threshold_ratio=settings.compaction_threshold_ratio,
        headroom_tokens=settings.compaction_headroom_tokens,
    )


def _budget_triple(
    settings: SessionSettings, events: Sequence[EventRecord], messages: Sequence[Message]
) -> str:
    """溢出的 `detail` 里那三个数并排：预算读数、压力预算、触发线（ADR-0026）。

    死区只有靠这三个数并排才看得出来——只给触发线，读日志的人判断不了「离窗口还有多远」。
    两条触发路径共用 `_context_overflow`，也就共用这一串。
    """
    reading = budget_reading(events, messages)
    pressure = pressure_budget(settings.window, settings.reserve)
    line = _trigger_line(settings)
    return f"预算读数 {reading}、压力预算 {pressure}、触发线 {line}"


def _request_payload(
    step_id: str,
    tools: Sequence[str],
    settings: SessionSettings,
    purpose: str | None = None,
) -> dict[str, Any]:
    """一条 `model/request`：这次调用实际用的那组选择，就地写在它自己身上。

    选择不落成独立事件（ADR-0065），所以这里写的是**该步的 `settings`**，不是
    `session/start` 的创建时快照；`fixture` 只在 mock 下存在。
    """
    endpoint = settings.endpoint
    payload: dict[str, Any] = {
        "step_id": step_id,
        "tools": list(tools),
        "provider": settings.provider_name,
        "model": None if endpoint is None else endpoint.model,
        "base_url": None if endpoint is None else endpoint.base_url,
        "api_key_env": None if endpoint is None else endpoint.api_key_env,
        "window": settings.window,
        "reserve": settings.reserve,
        "vision": settings.vision,
        # 该步实际生效的思考强度：会话内可切，与其余选择同一口径写在请求自己身上。
        "reasoning_effort": settings.reasoning_effort,
    }
    if settings.fixture is not None:
        payload["fixture"] = settings.fixture
    if purpose is not None:
        payload["purpose"] = purpose
    return payload


@dataclass(frozen=True)
class _RetriedRequest:
    """请求级压缩之后重试拿回的那一次调用：结果连同它带回的重试事实。"""

    generated: AssistantTurn
    retry_events: list[tuple[str, dict[str, Any]]]


async def _recover_overflowed_request(
    *,
    log: EventLog,
    step_id: str,
    steps: int,
    settings: SessionSettings,
    provider: Provider,
    cancel: asyncio.Event,
    events: Sequence[EventRecord],
    context: AssembledContext,
    failure: ProviderFailure,
    retry_events: Sequence[tuple[str, dict[str, Any]]],
    components: SessionComponents,
    producer: ChunkProducer | None = None,
    on_delta: DeltaSink | None = None,
    delta_state: DeltaState | None = None,
    on_reasoning: ReasoningSink | None = None,
    on_tool_delta: ToolDeltaSink | None = None,
) -> _RetriedRequest | TurnOutcome:
    """provider 报出上下文超限时先压一次、再重试一次，上限 1 次（ADR-0019）。

    照 DSH 的 `agent/request-error`：只有上下文超限这一种失败触发这种重试，上限是它的
    `maxOverflowRetries` 默认 1。压不动（没有可遮蔽的内容）就直接把原失败塌成溢出；
    重试仍报同一失败也一样塌。两条路都不写 `error/model`。
    """
    compacted = await _compact_if_over_line(
        log=log,
        step_id=step_id,
        settings=settings,
        provider=provider,
        cancel=cancel,
        events=events,
        context=context,
        components=components,
    )
    if isinstance(compacted, (LogWriteFailure, LogReadFailure)):
        if producer is not None:
            await producer.close()
        return _turn_failure(compacted, steps)
    if isinstance(compacted, ProviderFailure):
        if producer is not None:
            await producer.close()
        return await _provider_error(log, step_id, compacted, steps, [])

    reread = read_events(log.path)
    if isinstance(reread, LogReadFailure):
        return _turn_failure(reread, steps)
    # `_compact_if_over_line` 的 `None` 只说「没失败」：真压没压要看日志里这一步的摘要记录。
    compacted_here = any(
        event.type == "compaction/summary" and event.payload.get("step_id") == step_id
        for event in reread
    )
    if not compacted_here:
        if producer is not None:
            await producer.close()
        return await _context_overflow(
            log,
            step_id,
            steps,
            (
                f"provider 报出上下文超限且无可遮蔽的内容：{failure.detail}"
                f"（{_budget_triple(settings, reread, context.messages)}）"
            ),
            retry_events,
        )

    folded = components.context.assemble(reread)
    tool_specs = components.tool.specs()
    tool_names = [spec.name for spec in tool_specs]
    # 重试发出去的是遮蔽之后那份表层：快照先落，日志说的就是实际发出去的（ADR-0019）。
    written = _append_all(
        log,
        [
            ("context/assembled", assembled_payload(step_id, folded)),
            ("model/request", _request_payload(step_id, tool_names, settings)),
        ],
    )
    if written is not None:
        if producer is not None:
            await producer.close()
        return _turn_failure(written, steps)

    # 重试是另一次 generate：本步的增量事实从头算（design D6 的「含压缩重试」）。
    if delta_state is not None:
        delta_state.streamed_any = False
        delta_state.first_delta_at = None
        delta_state.request_started_at = time.monotonic()
    generated = await provider.generate(
        folded.messages,
        tool_specs,
        cancel,
        on_delta=on_delta,
        on_reasoning=on_reasoning,
        on_tool_delta=on_tool_delta,
    )
    attempts = _retry_events(step_id, generated)
    if isinstance(generated, ProviderFailure):
        if producer is not None:
            await producer.close()
        if components.failure.is_overflow(generated):
            return await _context_overflow(
                log,
                step_id,
                steps,
                (
                    f"请求级压缩之后 provider 仍报上下文超限：{generated.detail}"
                    f"（{_budget_triple(settings, reread, folded.messages)}）"
                ),
                attempts,
            )
        return await _provider_error(log, step_id, generated, steps, attempts)
    return _RetriedRequest(generated=generated, retry_events=attempts)


async def _compact_if_over_line(
    *,
    log: EventLog,
    step_id: str,
    settings: SessionSettings,
    provider: Provider,
    cancel: asyncio.Event,
    events: Sequence[EventRecord],
    context: AssembledContext,
    components: SessionComponents,
) -> ProviderFailure | LogWriteFailure | LogReadFailure | None:
    """越线时压缩一次：调模型生成摘要、写一条 `compaction/summary`（design D1 与 D2）。

    没有可遮蔽的内容、或那段裁到最小仍装不进窗口时什么都不写、返回 `None`：调用方重新读数，
    那条路通向溢出。
    """
    rng = components.compaction.shadowed_range(events, settings)
    if rng is None:
        return None
    tokens_before = budget_reading(events, context.messages)

    summary = components.compaction.summary_messages(events, context, rng, settings)
    if summary is None:
        return None

    written = _append_all(
        log,
        [("model/request", _request_payload(step_id, (), settings, purpose=PURPOSE_COMPACTION))],
    )
    if written is not None:
        return written

    generated = await provider.generate(
        # 摘要请求只装本次要遮蔽的那一段（ADR-0023）：受保护头部加区间折出的对话，
        # 不是整份表层——整份表层正是它要缩小的那个东西。
        summary,
        [],
        cancel,
    )
    if isinstance(generated, ProviderFailure):
        return generated

    tokens_after = components.compaction.tokens_after(events, rng, generated.content)
    written = _append_all(
        log,
        [
            *_retry_events(step_id, generated),
            (
                "model/response",
                {
                    "step_id": step_id,
                    "content": generated.content,
                    "tool_calls": [],
                    "usage": generated.usage.model_dump(mode="json"),
                    "finish_reason": generated.finish_reason,
                    "purpose": PURPOSE_COMPACTION,
                    "streamed": False,
                    "first_token_ms": None,
                },
            ),
            (
                "compaction/summary",
                {
                    "step_id": step_id,
                    "shadowed_range": rng,
                    "summary": generated.content,
                    "tokens_before": tokens_before,
                    "tokens_after": tokens_after,
                },
            ),
        ],
    )
    if written is not None:
        return written
    return None


def start_session(*, prompt: str, entry: SessionEntry, env: SessionEnv) -> TurnOutcome | None:
    """写 `session/start`。成功返回 None，日志层坏了就返回失败结果。"""
    settings = env.settings
    start_payload: dict[str, Any] = {
        "entry": entry,
        "workspace": str(Path(settings.workspace).resolve()),
        "provider": settings.provider_name,
        "max_steps": settings.max_steps,
        "append_system_prompt": settings.append_system_prompt,
        "goal_policy": GOAL_POLICY_VERSION,
        "prompt": prompt,
        "sandbox": settings.sandbox,
        "approval": settings.approval,
        # 开关请求值（m15b）：`danger-full-access` 会绕过 OS 层，所以它不代表每次调用都套了。
        "os_write_deny": settings.os_write_deny,
        # 工具联网权限：只约束网络类工具，不改变 provider 自己的端点连接。
        "network_access": settings.network_access,
        "components": env.components.payload(),
        "reasoning_effort": settings.reasoning_effort,
        "window": settings.window,
        "reserve": settings.reserve,
        # 视觉能力是创建时快照；会话内替换只改 `model/request` 与下一轮（session 规格）。
        "vision": settings.vision,
        "compaction_threshold_ratio": settings.compaction_threshold_ratio,
        "compaction_headroom_tokens": settings.compaction_headroom_tokens,
        "compaction_retain_ratio": settings.compaction_retain_ratio,
        "compaction_retain_tokens": settings.compaction_retain_tokens,
        "tools": [spec.name for spec in env.components.tool.specs()],
        # 本次入口声明的宿主能力：回放只读日志，不重新问当前宿主（host-tool-gating）。
        "capabilities": sorted(settings.capabilities),
    }
    if settings.discovery_workspace is not None:
        # 项目锚 = 发现根（不是会话 workspace）：`recall` 只在这个锚内检索（ADR-0054）。
        start_payload["project_root"] = str(Path(settings.discovery_workspace).resolve())
    if settings.platform is not None:
        # 平台事实由入口填（ADR-0029）：`session/start` 原样写下去，折叠头部据此出运行环境块。
        start_payload["platform"] = dict(settings.platform)
    if settings.parent_session_id is not None:
        # 子会话的父子关系（M12）：根会话不写这两项，视图里回落成 null / 0。
        start_payload["parent_session_id"] = settings.parent_session_id
        start_payload["depth"] = settings.depth
        # 委派声明进受保护头部：子会话的权限范围固定、被拒的操作不要重试（照 DSH 的
        # `subagent:delegation`）。落在 `session/start` 里，回放折叠的是同一份事实。
        start_payload["delegated"] = True
        if settings.parent_tool_call_id is not None:
            start_payload["parent_tool_call_id"] = settings.parent_tool_call_id
    model_skills = [skill for skill in settings.skills if skill.model_invocable]
    if model_skills:
        # 模型面只列模型可调的技能（skill-invocation-policy）；正文不进 payload。
        start_payload["skills"] = [
            {
                "name": skill.name,
                "description": skill.description,
                "rank": skill.rank,
                "source": skill.source,
                "path": str(skill.path),
                "model_invocable": skill.model_invocable,
                "user_invocable": skill.user_invocable,
            }
            for skill in model_skills
        ]
    if not settings.skills_complete:
        start_payload["skills_incomplete"] = True
    if settings.subagent_preset is not None:
        # 子会话用哪一档部署 preset（M14）：回放不依赖配置，审计与对照要它。
        start_payload["preset"] = settings.subagent_preset
    if settings.preset_persona is not None:
        start_payload["preset_persona"] = settings.preset_persona
    if settings.endpoint is not None:
        # 记的是密钥环境变量的名字，不是它的值（cli spec：密钥 MUST NOT 进 payload）。
        start_payload["base_url"] = settings.endpoint.base_url
        start_payload["model"] = settings.endpoint.model
        start_payload["api_key_env"] = settings.endpoint.api_key_env
    if settings.api_key_file is not None:
        # 显式 `--api-key-file` 的路径（不是值）：跨重启 resume 靠它恢复「显式给出」这条事实。
        start_payload["api_key_file"] = settings.api_key_file

    failure = _append_all(
        env.log,
        [
            ("session/start", start_payload),
        ],
    )
    if failure is not None:
        return _turn_failure(failure, 0)
    return None


async def run_turn(
    *,
    env: SessionEnv,
    turn_id: str,
    first_step_index: int,
    cancel: asyncio.Event,
    user_message: str | None = None,
    message_source: Mapping[str, Any] | None = None,
    message_trigger: Mapping[str, Any] | None = None,
    user_attachments: Sequence[Mapping[str, Any]] = (),
    goal_round: GoalRound | None = None,
    quote: Mapping[str, Any] | None = None,
) -> TurnOutcome:
    """跑一轮：一条输入展开的那串往返。轮内上限是 `max_steps`，会话级没有上限。

    轮的边界在这里落盘——`turn/start` 在第一个 `step/start` 之前、`turn/end` 在最后一个
    `step/end` 之后（design D3）。这里不写 `session/end`：会话是否结束由入口决定（ADR-0011）。

    `user_message` 是开启这一轮的那条输入：给了就写成一条 `user/message`，落在轮边界之内
    （design D5）。不给是 `run`——它的人话住在 `session/start`（design D6 记的不对称）。

    `message_source` 区分这条输入是人打的还是目标轮次注入的（M13）：缺省 `{"kind": "user"}`。

    `quote` 是服务端固化好的引用快照（卡 5 / S3-D）：有值时原样写进 `user/message.payload.quote`，
    `content` 不受影响；上下文注入在 `events.fold` 里把它摊成 `<quoted_message>` 定界块。

    `goal_round` 是 goal 轮次的唯一入口：正文与来源都由它派生，且由 `_run_steps` 在首条
    `context/assembled` 之后与它同批补写 `goal/updated`（装配成功才消耗额度，ADR-0043）。
    """
    # 轮首清空：上一轮没答完的问题不带进新轮（与 `todos` 的轮作用域同一条边界）。
    env.questions.pending = None
    # 团队预算的墙钟从**第一次开轮**算起：进程启动与宿主里人机之间的空闲都不计入。
    env.budget.mark_started(time.monotonic())
    if goal_round is not None:
        if user_message is not None or message_source is not None:
            raise ValueError("goal_round 与 user_message / message_source 不能同时给")
        user_message = render_goal_round(goal_round.goal, goal_round.round)
        message_source = {
            "kind": "goal",
            "goal_id": goal_round.goal.id,
            "revision": goal_round.goal.revision,
            "round": goal_round.round,
        }
    opening: list[tuple[str, dict[str, Any]]] = [
        (
            "turn/start",
            {
                "turn_id": turn_id,
                "sandbox": env.settings.sandbox,
                "approval": env.settings.approval,
            },
        )
    ]
    if user_message is not None:
        source: dict[str, Any] = (
            {"kind": "user"} if message_source is None else dict(message_source)
        )
        payload: dict[str, Any] = {
            "turn_id": turn_id,
            "content": user_message,
            "source": source,
        }
        # 引用快照（卡 5 / S3-D）：服务端按 `quote_seq` 固化好的五键，原样落账；`content`
        # 仍只放本次输入，被引用文本只住在 `quote.text` 里（Q2）。没有引用时 payload 与旧同形。
        if quote is not None:
            payload["quote"] = dict(quote)
        if message_trigger is not None:
            # 定时任务触发的这条消息（加法字段）：`{"kind": "schedule", "id": <task_id>}`。
            # 人在壳里发的消息没有这一项，旧记录缺它仍是合法历史。
            payload["trigger"] = dict(message_trigger)
        if user_attachments:
            # 只写定位符：字节在旁路存储里，日志里没有 base64、路径或 provider URL。
            payload["attachments"] = [dict(item) for item in user_attachments]
        opening.append(("user/message", payload))
    failure = _append_all(env.log, opening)
    if failure is not None:
        return _turn_failure(failure, 0)

    outcome = await _run_steps(
        env=env,
        turn_id=turn_id,
        first_step_index=first_step_index,
        cancel=cancel,
        goal_round=goal_round,
    )
    if outcome.stop_reason not in STOP_REASONS:
        # 内核坏了：写不出 `step/end`，也就不写 `turn/end`。
        return outcome
    written = _append_all(
        env.log,
        [
            (
                "turn/end",
                {
                    "turn_id": turn_id,
                    "stop_reason": outcome.stop_reason,
                    "steps": outcome.steps,
                    "tool_calls": outcome.tool_calls,
                },
            ),
        ],
    )
    if written is not None:
        return _turn_failure(written, outcome.steps)
    return outcome


def _catalog_shadowed(events: Sequence[EventRecord], seq: int) -> bool:
    for event in events:
        if event.type != "compaction/summary":
            continue
        shadowed = event.payload.get("shadowed_range")
        if isinstance(shadowed, Mapping):
            start = shadowed.get("start")
            end = shadowed.get("end")
            if isinstance(start, int) and isinstance(end, int) and start <= seq <= end:
                return True
    return False


def _adopt_catalog(env: SessionEnv, events: Sequence[EventRecord]) -> None:
    """续跑/回放时从最新的目录消息恢复指纹，避免重复注入。"""
    for event in reversed(events):
        if event.type == "user/message" and event.payload.get("source") == "skill-catalog":
            digest = event.payload.get("digest")
            if isinstance(digest, str):
                env.skill_catalog.last_digest = digest
                env.skill_catalog.last_seq = event.seq
            return


def _adopt_contracts(env: SessionEnv, events: Sequence[EventRecord]) -> None:
    """续跑/回放时从最新的契约消息恢复指纹，避免重复注入。"""
    for event in reversed(events):
        if event.type == "user/message" and event.payload.get("source") == "workspace-instructions":
            digest = event.payload.get("digest")
            if isinstance(digest, str):
                env.contracts.last_digest = digest
                env.contracts.last_seq = event.seq
                scopes = event.payload.get("scopes")
                if isinstance(scopes, list):
                    env.contracts.last_paths = tuple(
                        str(item.get("path")) for item in scopes if isinstance(item, dict)
                    )
            return


def _maybe_emit_contracts(env: SessionEnv, turn_id: str) -> LogWriteFailure | None:
    """装配前观察工作区契约：首轮注入、指纹变了替换、两份都没了退休。"""
    # 项目契约锚发现根（默认模式是启动目录），不是会话工作区——否则默认模式下契约静默失效。
    render = load_contracts(
        env.settings.discovery_workspace or env.settings.workspace, env.contracts_home
    )
    events = read_events(env.log.path)
    if isinstance(events, LogReadFailure):
        return None
    state = env.contracts
    if state.last_digest is None and state.last_seq is None:
        _adopt_contracts(env, events)
    if render.text:
        shadowed = state.last_seq is not None and _catalog_shadowed(events, state.last_seq)
        if state.last_digest == render.digest and not shadowed:
            return None
        payload: dict[str, Any] = {
            "turn_id": turn_id,
            "content": render.text,
            "source": "workspace-instructions",
            "digest": render.digest,
            "scopes": [
                {
                    "scope": item.scope,
                    "path": item.path,
                    "digest": item.digest,
                    "bytes": item.bytes,
                    "truncated": item.truncated,
                }
                for item in render.scopes
            ],
        }
    else:
        if state.last_digest is None or state.last_digest == render.digest:
            return None
        payload = {
            "turn_id": turn_id,
            "content": render_removed(state.last_paths or ("AGENTS.md",)),
            "source": "workspace-instructions",
            "removed": True,
            "digest": render.digest,
            "scopes": [],
        }
    record = env.log.append("user/message", payload)
    if isinstance(record, LogWriteFailure):
        return record
    state.last_digest = render.digest
    state.last_seq = record.seq
    state.last_paths = tuple(item.path for item in render.scopes)
    return None


def _adopt_memory(env: SessionEnv, events: Sequence[EventRecord]) -> None:
    """resume 时从可见的 `memory/loaded` 回填观察状态，避免重复注入。"""
    state = env.memory_state
    for event in events:
        if event.type != "memory/loaded":
            continue
        scope = str(event.payload.get("scope", ""))
        if scope not in SCOPES:
            continue
        if event.payload.get("removed"):
            state.last_seq.pop(scope, None)
            state.absent.add(scope)
        else:
            state.last_seq[scope] = event.seq
            state.absent.discard(scope)


def _maybe_emit_memory(env: SessionEnv, turn_id: str) -> LogWriteFailure | None:
    """装配前观察两个 scope：会话开始冻结注入，遮蔽后重读当前文件重发一次。"""
    store = env.components.memory
    events = read_events(env.log.path)
    if isinstance(events, LogReadFailure):
        return None
    state = env.memory_state
    if not state.last_seq and not state.absent:
        _adopt_memory(env, events)
    for scope in SCOPES:
        if scope in state.absent:
            continue
        document = store.load(scope)
        if document is None:
            if scope not in state.last_seq:
                state.absent.add(scope)
            continue
        last_seq = state.last_seq.get(scope)
        shadowed = last_seq is not None and _catalog_shadowed(events, last_seq)
        if last_seq is not None and not shadowed:
            continue
        topic_dir = store.topic_dir(scope) if document.indexed else None
        payload = {
            "turn_id": turn_id,
            "scope": scope,
            "path": document.path,
            "digest": document.digest,
            "bytes": document.bytes,
            "truncated": document.truncated,
            "content": render_memory(document, topic_dir=topic_dir),
        }
        if topic_dir is not None:
            payload["kind"] = "index"
            payload["dir"] = str(topic_dir)
        record = env.log.append("memory/loaded", payload)
        if isinstance(record, LogWriteFailure):
            return record
        state.last_seq[scope] = record.seq
    return None


def _maybe_emit_catalog(env: SessionEnv, turn_id: str) -> LogWriteFailure | None:
    """装配前观察技能目录：首轮注入、指纹变了替换、清空退休、压缩后重建。"""
    discovery = env.components.skill.snapshot()
    model_skills = tuple(skill for skill in discovery.skills if skill.model_invocable)
    digest = catalog_digest(model_skills, discovery.complete)
    events = read_events(env.log.path)
    if isinstance(events, LogReadFailure):
        return None
    state = env.skill_catalog
    if state.last_digest is None and state.last_seq is None:
        _adopt_catalog(env, events)
    shadowed = state.last_seq is not None and _catalog_shadowed(events, state.last_seq)
    if state.last_digest == digest and not shadowed:
        return None
    if not model_skills and discovery.complete and state.last_digest is None and not shadowed:
        return None
    record = env.log.append(
        "user/message",
        {
            "turn_id": turn_id,
            "content": render_catalog_message(model_skills, discovery.complete),
            "source": "skill-catalog",
            "incomplete": not discovery.complete,
            "digest": digest,
        },
    )
    if isinstance(record, LogWriteFailure):
        return record
    state.last_digest = digest
    state.last_seq = record.seq
    return None


async def _run_steps(
    *,
    env: SessionEnv,
    turn_id: str,
    first_step_index: int,
    cancel: asyncio.Event,
    goal_round: GoalRound | None = None,
) -> TurnOutcome:
    """轮内的显式步循环：记账 → 装配上下文 → 调模型 → 派发工具 → 判定停止。"""
    log = env.log
    provider = env.provider
    tool = env.components.tool
    settings = env.settings
    approval_gate = env.approval_gate
    stop_reason = STOP_MODEL_COMPLETED
    denial_code: str | None = None
    denial_detail = ""
    steps = 0
    tool_calls = 0
    for offset in range(settings.max_steps):
        turn_index = first_step_index + offset
        steps = offset + 1
        step_id = f"t{turn_index}"
        tool_names = [spec.name for spec in tool.specs()]
        delta_state = DeltaState()
        capture = _StepCapture()
        producer: ChunkProducer | None = None
        if env.stream is None:
            text_sink = None
            reasoning_sink = None
            tool_sink = None
        else:
            producer = ChunkProducer(env.stream, step_id)
            text_sink, reasoning_sink, tool_sink = _capture_sinks(capture, producer, delta_state)

        failure = _append_all(log, [("step/start", {"step_id": step_id})])
        if failure is not None:
            return _turn_failure(failure, steps)

        failure = _maybe_emit_contracts(env, turn_id)
        if failure is not None:
            return _turn_failure(failure, steps)

        failure = _maybe_emit_memory(env, turn_id)
        if failure is not None:
            return _turn_failure(failure, steps)

        failure = _maybe_emit_catalog(env, turn_id)
        if failure is not None:
            return _turn_failure(failure, steps)

        events = read_events(log.path)
        if isinstance(events, LogReadFailure):
            return _turn_failure(events, steps)
        context = env.components.context.assemble(events)
        # 装配之内的一次压缩（design D5）：越线才压缩，一次装配最多一次，取消在场时不压缩。
        if (
            env.components.context.should_compact(events, context.messages, settings)
            and not cancel.is_set()
        ):
            compacted = await _compact_if_over_line(
                log=log,
                step_id=step_id,
                settings=settings,
                provider=provider,
                cancel=cancel,
                events=events,
                context=context,
                components=env.components,
            )
            if isinstance(compacted, (LogWriteFailure, LogReadFailure)):
                return _turn_failure(compacted, steps)
            if isinstance(compacted, ProviderFailure):
                return await _provider_error(log, step_id, compacted, steps, [])
            events = read_events(log.path)
            if isinstance(events, LogReadFailure):
                return _turn_failure(events, steps)
            context = env.components.context.assemble(events)
            reading = budget_reading(events, context.messages)
            # 溢出判据是压力预算 `W - O`：触发线只决定这次装配要不要尝试压缩。
            # 小窗口下触发线可以比保留预算还小，拿它判溢出会在真墙之前自己撞墙。
            pressure = pressure_budget(settings.window, settings.reserve)
            if reading > pressure:
                # 措辞跟着日志里的事实走：真写过摘要才说「压缩之后」；什么都没遮蔽才说
                # 「无可遮蔽」；有可遮蔽的那一段、只是它本身就装不进窗口，就说它装不下。
                compacted_here = any(
                    event.type == "compaction/summary" and event.payload.get("step_id") == step_id
                    for event in events
                )
                if compacted_here:
                    head = f"压缩之后预算读数 {reading} 仍超过压力预算 {pressure}"
                elif env.components.compaction.shadowed_range(events, settings) is None:
                    head = f"无可遮蔽的内容，预算读数 {reading} 已超过压力预算 {pressure}"
                else:
                    head = f"可遮蔽的那一段本身就装不下，预算读数 {reading} 超过压力预算 {pressure}"
                return await _context_overflow(
                    log, step_id, steps, f"{head}（触发线 {_trigger_line(settings)}）"
                )

        opening: list[tuple[str, dict[str, Any]]] = [
            ("context/assembled", assembled_payload(step_id, context))
        ]
        if goal_round is not None and offset == 0:
            # 额度在首条 context/assembled 落盘之后才计：这一轮真的装进了上下文才算数，
            # 装配之前失败（注入、折叠、压缩）不扣轮次（ADR-0043）。
            advanced = advance_round(goal_round.goal, goal_round.round)
            opening.append(("goal/updated", {"goal": advanced.model_dump(exclude_none=True)}))
        opening.append(("model/request", _request_payload(step_id, tool_names, settings)))
        failure = _append_all(log, opening)
        if failure is not None:
            return _turn_failure(failure, steps)

        request_started = time.monotonic()
        delta_state.request_started_at = request_started
        try:
            generated = await provider.generate(
                context.messages,
                tool.specs(),
                cancel,
                on_delta=text_sink,
                on_reasoning=reasoning_sink,
                on_tool_delta=tool_sink,
            )
            # 重试事实由 provider 带回、由循环写进日志：provider 不碰日志（不变量 A）。
            retry_events = _retry_events(step_id, generated)
            if isinstance(generated, ProviderFailure) and env.components.failure.is_overflow(
                generated
            ):
                if producer is not None and producer.emitted:
                    # 已经吐过 chunk：再重试会让两次 attempt 的片段混进同一个块。
                    await producer.close()
                    return await _context_overflow(
                        log,
                        step_id,
                        steps,
                        f"流式已产生增量，不再压缩重试：{generated.detail}",
                        retry_events,
                    )
                if producer is not None:
                    # attempt 1 没有 chunk：关掉它，重试换一个新的生产者与块计数。
                    await producer.close()
                    assert env.stream is not None
                    producer = ChunkProducer(env.stream, step_id)
                    text_sink, reasoning_sink, tool_sink = _capture_sinks(
                        capture, producer, delta_state
                    )
                # provider 报出的超限先压一次再重试一次；救不动时与估算兜底同一个结果
                # （不变量 D）：不写 `error/model`。
                recovered = await _recover_overflowed_request(
                    log=log,
                    step_id=step_id,
                    steps=steps,
                    settings=settings,
                    provider=provider,
                    cancel=cancel,
                    events=events,
                    context=context,
                    failure=generated,
                    retry_events=retry_events,
                    components=env.components,
                    producer=producer,
                    on_delta=text_sink,
                    delta_state=delta_state,
                    on_reasoning=reasoning_sink,
                    on_tool_delta=tool_sink,
                )
                if isinstance(recovered, TurnOutcome):
                    return recovered
                generated, retry_events = recovered.generated, recovered.retry_events
        finally:
            # 成功、失败、取消三条路都在这里收块：只发 block-end，不补 delta（design D3）。
            if producer is not None:
                await producer.close()

        if env.stream is not None and env.stream.write_failure is not None:
            return _turn_failure(env.stream.write_failure, steps)

        if isinstance(generated, ProviderFailure):
            if generated.code == "PROVIDER_ABORTED" and env.stream is not None and cancel.is_set():
                return _abort_turn(
                    log,
                    step_id,
                    steps,
                    capture.blocks(),
                    evidence=True,
                    delta_state=delta_state,
                )
            return await _provider_error(
                log, step_id, generated, steps, retry_events, capture.blocks()
            )

        if cancel.is_set() and delta_state.streamed_any:
            # 流式读取中途取消：已交付前缀写成 interrupted message，不写半条成功 response。
            # 没流过增量时走下面的正常路径——模型其实已经完整返回，取消不该吞掉整段。
            return _abort_turn(
                log, step_id, steps, capture.blocks(), evidence=True, delta_state=delta_state
            )

        failure = _append_all(
            log,
            [
                *retry_events,
                (
                    "model/response",
                    {
                        "step_id": step_id,
                        "content": generated.content,
                        "blocks": _redact_plan_blocks(
                            [block.model_dump(mode="json") for block in generated.blocks]
                        ),
                        "tool_calls": [
                            {
                                **call.model_dump(mode="json"),
                                "arguments": _redact_plan_arguments(call.name, call.arguments),
                            }
                            for call in generated.tool_calls
                        ],
                        "usage": generated.usage.model_dump(mode="json"),
                        "finish_reason": generated.finish_reason,
                        "streamed": delta_state.streamed_any,
                        "first_token_ms": _first_token_ms(delta_state),
                    },
                ),
            ],
        )
        if failure is not None:
            return _turn_failure(failure, steps)

        fence_denied = False
        batch = await _dispatch_batch(
            log=log,
            step_id=step_id,
            calls=generated.tool_calls,
            tool=tool,
            settings=settings,
            approval_gate=approval_gate,
            cancel=cancel,
            session=env,
        )
        if batch.failure is not None:
            return _turn_failure(batch.failure, steps)
        tool_calls += batch.tool_calls
        if batch.network_code is not None:
            written = _append_all(
                log,
                [
                    (
                        "error/network",
                        {
                            "step_id": step_id,
                            "tool_call_id": batch.network_call_id,
                            "code": batch.network_code,
                            "detail": batch.network_detail,
                        },
                    ),
                    ("step/end", {"step_id": step_id, "stop_reason": STOP_NETWORK_ERROR}),
                ],
            )
            if written is not None:
                return _turn_failure(written, steps)
            return TurnOutcome(
                stop_reason=STOP_NETWORK_ERROR,
                steps=steps,
                failure_code=batch.network_code,
                detail=batch.network_detail,
                tool_calls=tool_calls,
            )
        if batch.denial_code is not None:
            fence_denied = True
            denial_code = batch.denial_code
            denial_detail = batch.denial_detail

        # 步末预算读数（C-08）：本步用量进总账、已完成步数 +1，再按部署上限判定。
        # 三个维度全关时整段跳过——不拿 0 当上限，也不改任何既有判定。
        budget_detail: str | None = None
        if settings.team_budget.enabled:
            env.budget.consume(generated.usage)
            env.budget.steps += 1
            budget_detail = env.budget.exceeded(settings.team_budget, now=time.monotonic())

        if cancel.is_set():
            stop_reason = STOP_ABORTED
        elif fence_denied:
            stop_reason = STOP_FENCE_DENIED
        elif budget_detail is not None:
            # 预算优先于 `MAX_STEPS`（轮内软上限）与「模型自己收尾」：超限是部署声明的硬上限，
            # 这一步必须以预算词显式收尾，不能被读成「这一步正常完成」。
            stop_reason = STOP_TEAM_BUDGET_EXCEEDED
        elif not generated.tool_calls:
            stop_reason = STOP_MODEL_COMPLETED
        elif steps == settings.max_steps:
            stop_reason = STOP_MAX_STEPS
        else:
            stop_reason = STOP_TOOL_CALLS

        closing_events: list[tuple[str, dict[str, Any]]] = []
        if cancel.is_set():
            closing_events.append(
                (
                    "error/abort",
                    {"step_id": step_id, "code": STOP_ABORTED, "detail": "取消被置位"},
                )
            )
        closing_events.append(("step/end", {"step_id": step_id, "stop_reason": stop_reason}))

        failure = _append_all(log, closing_events)
        if failure is not None:
            return _turn_failure(failure, steps)

        # 步末回退：`step/end` 已落盘、下一步还没开始。放在这里而不是轮末，
        # 同轮里「前一步没增量、后一步流式」才不会倒序（restore-chat-streaming design D3.1）。
        notified = _notify_step_end(env, step_id, generated.content, steps)
        if notified is not None:
            return notified

        if (
            cancel.is_set()
            or fence_denied
            or budget_detail is not None
            or not generated.tool_calls
            or steps == settings.max_steps
        ):
            break

    return TurnOutcome(
        stop_reason=stop_reason,
        steps=steps,
        failure_code=denial_code,
        detail=budget_detail or denial_detail,
        tool_calls=tool_calls,
    )


def end_session(*, env: SessionEnv, stop_reason: str, steps: int) -> TurnOutcome | None:
    """写 `session/end`。成功返回 None，日志层坏了就返回失败结果。"""
    failure = _append_all(env.log, [("session/end", {"stop_reason": stop_reason, "steps": steps})])
    if failure is not None:
        return _turn_failure(failure, steps)
    return None


async def run_session(
    *,
    prompt: str,
    entry: SessionEntry,
    provider: Provider,
    log: EventLog,
    settings: SessionSettings,
    components: SessionComponents,
    cancel: asyncio.Event,
    approval_gate: ApprovalGate = STDIN_APPROVAL_GATE,
    stream: SessionStream | None = None,
    on_step_end: StepEndSink | None = None,
) -> RunOutcome:
    """一次性入口（`run` / `serve`）：开始会话、恰一轮、结束会话。

    轮编号与步编号都从 1 起；REPL 自己数轮、给下一个轮起始编号（design D3）。
    """
    env = SessionEnv(
        provider=provider,
        log=log,
        settings=settings,
        components=components,
        approval_gate=approval_gate,
        stream=stream,
        on_step_end=on_step_end,
    )
    return await run_session_env(prompt=prompt, entry=entry, env=env, cancel=cancel)


def goal_after(log: EventLog) -> GoalSnapshot | LogReadFailure | None:
    """按日志折当前目标；读不动就把失败往上抛，不猜。"""
    events = read_events(log.path)
    if isinstance(events, LogReadFailure):
        return events
    return fold_goal(events)


def next_goal_round(env: SessionEnv) -> GoalRound | None:
    """已武装、`active`、还有额度时算出下一轮；否则 `None`。

    `/goal resume` 的即时驱动（chat 与 host）共用这一份判定：命令层只负责确认
    「武装位确实从假翻到真」，目标相位与额度在这里读一次。
    """
    if not env.goal_runtime.armed:
        return None
    goal = goal_after(env.log)
    if isinstance(goal, LogReadFailure) or goal is None or goal.phase != "active":
        return None
    if goal.rounds_started >= goal.max_rounds:
        return None
    return GoalRound(goal=goal, round=goal.rounds_started + 1)


def exhaust_goal_rounds(
    *, env: SessionEnv, decision: RoundDecision, steps: int
) -> TurnOutcome | None:
    """额度用尽：落 `blocked{round-limit}` 并解除武装。写不进日志就是轮失败。"""
    assert decision.goal is not None
    blocked = exhaust_goal(decision.goal)
    written = env.log.append("goal/updated", {"goal": blocked.model_dump(exclude_none=True)})
    if isinstance(written, LogWriteFailure):
        return _turn_failure(written, steps)
    env.goal_runtime.armed = False
    return None


@dataclass(frozen=True)
class RoundSettlement:
    """一轮之后的收尾结果：判定 + 可能的写日志失败（失败时入口应当收会话）。"""

    decision: RoundDecision
    failure: TurnOutcome | None = None


def settle_turn(
    *, env: SessionEnv, turn: TurnOutcome, steps: int, goal_round: bool
) -> RoundSettlement:
    """轮后收尾的唯一实现：读目标、判下一轮、把该落的副作用落掉。

    `run` / `chat` / `host` 三处入口都调它，避免「host 只有命令面、没有驱动」这类分叉
    （2026-11-20 人裁）。它自己不打印、不决定入口怎么停——只回答「接下来该不该开轮」。
    """
    goal = goal_after(env.log)
    if isinstance(goal, LogReadFailure):
        return RoundSettlement(RoundDecision("stop"), _turn_failure(goal, steps))
    # 连续空转轮数：goal 轮次零工具调用加一，有动作清零；人类轮一律清零
    # （人参与了，空转链断了）。只有 `stall_rounds > 0` 时这个数才参与判定。
    if goal_round:
        env.goal_runtime.idle_rounds = (
            env.goal_runtime.idle_rounds + 1 if turn.tool_calls == 0 else 0
        )
    else:
        env.goal_runtime.idle_rounds = 0
    decision = next_round(
        goal=goal,
        armed=env.goal_runtime.armed,
        stop_reason=turn.stop_reason,
        question_pending=env.questions.pending is not None,
        idle_rounds=env.goal_runtime.idle_rounds,
        stall_rounds=env.settings.goal.stall_rounds,
        goal_round=goal_round,
    )
    if decision.kind == "exhausted":
        return RoundSettlement(
            decision, exhaust_goal_rounds(env=env, decision=decision, steps=steps)
        )
    if decision.kind == "stalled":
        # 空转不改相位、不落事件：`armed` 本来就是进程内的自动推进开关（D14）。
        # 计数清零，`/goal resume` 之后重新给满阈值。
        env.goal_runtime.armed = False
        env.goal_runtime.idle_rounds = 0
        return RoundSettlement(decision)
    if decision.kind == "stop" and turn.stop_reason in NO_CONTINUE_REASONS:
        return RoundSettlement(decision, close_failed_round(env=env, turn=turn))
    return RoundSettlement(decision)


def close_failed_round(*, env: SessionEnv, turn: TurnOutcome) -> TurnOutcome | None:
    """失败收尾：一律解除武装；`ABORTED`（人取消）另把 `active` 目标置 `paused`。

    其余失败 `phase` 留在 `active`——上游抖动不该替人决定目标作废，人 `/goal resume` 即可。
    """
    env.goal_runtime.armed = False
    if turn.stop_reason != STOP_ABORTED:
        return None
    goal = goal_after(env.log)
    if isinstance(goal, LogReadFailure):
        return _turn_failure(goal, turn.steps)
    if goal is None or goal.phase != "active":
        return None
    written = env.log.append(
        "goal/updated", {"goal": abort_goal(goal).model_dump(exclude_none=True)}
    )
    if isinstance(written, LogWriteFailure):
        return _turn_failure(written, turn.steps)
    return None


def take_team_message(env: SessionEnv) -> AgentMessage | None:
    """轮边界的团队消息取件（C-07）：没有 Team 面的会话恒为 `None`。

    取件口只有 `TeamChannel.take` 一个：它因此同时是「只在步/轮边界投递」那条纪律的落点
    （ADR-0072）。消息由接收方自己的 `EventLog` 在下一轮轮首落账，`seq` 单点分配。
    """
    channel = env.components.team
    return None if channel is None else channel.take(env.log.session_id)


# 成员在轮边界等消息的轮询间隔（C-10）：与宿主 `wait_agent` 同一量级，不新增通知通道。
MEMBER_POLL_SECONDS = 0.02


@runtime_checkable
class TurnReceiptChannel(Protocol):
    """成员轮末回执的投递口：内核只认这一个方法名，不认宿主类型；回执仍走同一条投递通道
    （`user/message(source=agent)`），不新增事件类型与通道。
    """

    def receipt_turn(
        self, *, sender: SessionEnv, turn: int, stop_reason: str, steps: int
    ) -> None: ...


def emit_member_turn_receipt(env: SessionEnv, *, turn: int, stop_reason: str, steps: int) -> None:
    """成员每轮收尾后向 Lead 投一条短回执；不是成员或通道没有这个面时什么都不做。"""
    channel = env.components.team
    if channel is None or not isinstance(channel, TurnReceiptChannel):
        return
    channel.receipt_turn(sender=env, turn=turn, stop_reason=stop_reason, steps=steps)


async def wait_team_message(
    env: SessionEnv, cancel: asyncio.Event, timeout: float = 0.0
) -> AgentMessage | None:
    """成员在轮边界阻塞等一条团队消息（C-10）：取消已置位时立刻返回 `None`。

    等待仍走 `take_team_message` 这一个取件口，所以「只在轮边界投递」的纪律不变；
    消息到达后由接收方自己开新轮并落账（单写者，ADR-0072）。

    `timeout`（BL-03）是空闲上限的秒数：`0` 或负数关闭、与加这个上限之前逐点等价；正数时按
    **单调时钟**的死线判定，到点返回 `None`——调用点因此不需要新分支，成员照既有 `break` →
    `session/end` 收尾，终态词仍是最后一轮自己的 `stop_reason`。取件先于死线、取消先于两者。
    """
    deadline = None if timeout <= 0 else time.monotonic() + timeout
    while not cancel.is_set():
        message = take_team_message(env)
        if message is not None:
            return message
        if deadline is not None and time.monotonic() >= deadline:
            return None
        await asyncio.sleep(MEMBER_POLL_SECONDS)
    return None


async def run_session_env(
    *, prompt: str, entry: SessionEntry, env: SessionEnv, cancel: asyncio.Event
) -> RunOutcome:
    """在已装配好的 `env` 上跑一次性会话：开始、按目标轮次展开若干轮、结束。

    `run` / `serve` 从 `run_session` 走到这里；`subagent` 直接带着子会话的 env 调用它——
    「开始 → 若干轮 → 结束」只有一份实现。

    轮数由目标决定（design D3）：没有可续跑的目标时恰一轮；目标 `active` 且已武装时，
    每个 `turn/end` 之后按 `next_round` 判定，续跑就再开一轮。驱动不另起协程：判定与
    开轮在同一个协程里顺序做完，写日志成功即准入。团队消息是**同一个循环**里的第三种
    「再开一轮」的理由（C-07）：停轮之后 Inbox 还有消息就再开一轮，不新增第二条循环。
    """
    log = env.log
    started = start_session(prompt=prompt, entry=entry, env=env)
    if started is not None:
        return _run_outcome(log, started)

    turns = 0
    steps = 0
    goal_round: GoalRound | None = None
    # 成员（C-10）：轮收尾后不停会话，在轮边界等消息；普通子代理仍是一轮即收尾。
    member = env.settings.team_member_name is not None
    turn = await run_turn(env=env, turn_id="s1", first_step_index=1, cancel=cancel)
    while True:
        if turn.stop_reason not in STOP_REASONS:
            # 内核坏了：不再开轮。日志层还能写就补一条 `session/end`，让收尾（含失败）
            # 仍是尾部闭合的 ended 条目；写不进去时读面才靠登记侧兜底。
            ended = end_session(env=env, stop_reason=turn.stop_reason, steps=steps + turn.steps)
            return _run_outcome(log, turn if ended is None else ended)
        turns += 1
        steps += turn.steps

        settlement = settle_turn(env=env, turn=turn, steps=steps, goal_round=goal_round is not None)
        if settlement.failure is not None:
            return _run_outcome(log, settlement.failure)
        if member:
            # 轮末回执（本轮已经落账 `turn/end`）：投给 Lead 的同一条收件箱，不写子日志。
            emit_member_turn_receipt(env, turn=turns, stop_reason=turn.stop_reason, steps=steps)
        decision = settlement.decision
        if decision.kind != "continue":
            if member and turn.stop_reason == STOP_TEAM_BUDGET_EXCEEDED:
                # 预算熔断是收尾理由：成员 MUST NOT 把它当成「还能等下一条消息」（C-10）。
                break
            # 团队消息在**轮边界**取件（C-07）：停轮判定之后先看 Inbox，再决定收会话。
            # 取消已置位时不取——被打断的会话要按取消路径收尾，不能被消息续命。
            message = None if cancel.is_set() else take_team_message(env)
            if message is None and member:
                # 成员在轮边界阻塞等消息（C-10）：这就是可观察的 `idle`；上限默认 0（关闭）。
                message = await wait_team_message(env, cancel, env.settings.team_idle_seconds)
            if message is None:
                # `stop` / `exhausted` / `awaiting_input` / `stalled` 都回到入口：
                # 一次性入口没有人可等，问题未决时直接收会话（目标保持 active，下次 resume 再续）。
                break
            turn = await run_turn(
                env=env,
                turn_id=f"s{turns + 1}",
                first_step_index=steps + 1,
                cancel=cancel,
                user_message=message.content,
                message_source=message.source(),
            )
            # 这一轮由队友消息开启，不是目标的自动续轮：空转计数按「有人参与」清零
            # （`settle_turn(goal_round=False)` 的那条分支），否则上一段的 goal_round
            # 会把它的零工具调用记到目标头上。
            goal_round = None
            continue

        assert decision.goal is not None
        goal_round = GoalRound(goal=decision.goal, round=decision.round)
        turn = await run_turn(
            env=env,
            turn_id=f"s{turns + 1}",
            first_step_index=steps + 1,
            cancel=cancel,
            goal_round=goal_round,
        )

    ended = end_session(env=env, stop_reason=turn.stop_reason, steps=steps)
    if ended is not None:
        return _run_outcome(log, ended)
    # 轮数可能大于一，`steps` 是这次会话的累计；失败码仍取最后一轮。
    return RunOutcome(
        session_id=log.session_id,
        stop_reason=turn.stop_reason,
        steps=steps,
        failure_code=turn.failure_code,
        detail=turn.detail,
    )
