"""Team 消息面（C-07）：四个工具的契约与投递通道的形状。

工具只做参数与结果词；寻址、排队、唤醒与打断由宿主拥有（`session/host.py`）——
与 `subagent` 工具「工具只做参数与结果映射、生命周期归策略」同一条分工（ADR-0071）。

控件面只在宿主给会话挂上投递通道（`SessionComponents.team`）时出现在模型工具表里：
普通 `subagent` 与没有 Team 的会话一行不变。
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol

from pydantic import ConfigDict, Field, field_validator

from mini_harness.session.delegation import MAX_MEMBERS
from mini_harness.tools.fences import DispatchContext
from mini_harness.tools.registry import (
    CAPABILITY_TEAM,
    CAPABILITY_TEAM_LEAD,
    CAPABILITY_TEAM_MEMBER,
    ToolArgs,
    ToolDefinition,
    ToolOutcome,
    ToolResult,
)

if TYPE_CHECKING:
    from mini_harness.loop.turn_loop import SessionEnv

#: 每个接收方的团队消息队列上限（design §4）。满时 `send_message` 显式失败，不静默丢。
AGENT_INBOX_DEPTH = 64

#: 团队消息的两个新结果词（design F2 / F3）：目标不可达、队列已满。
TEAM_TARGET_UNKNOWN: ToolOutcome = "TEAM_TARGET_UNKNOWN"
TEAM_QUEUE_FULL: ToolOutcome = "TEAM_QUEUE_FULL"
#: 成员重名（C-10 / F1）：名字被占用与名字不合法是两类事实，不复用 `TOOL_ARGS_INVALID`。
TEAM_NAME_TAKEN: ToolOutcome = "TEAM_NAME_TAKEN"

#: 成员问 Lead 的结果词（卡 2 S3-B）：拿到回答 / 问题不存在 / 等不到回答 / 被作废。
#: 「关闭」档与「团队里没有在世的 Lead」复用既有的 `QUESTION_UNAVAILABLE`。
ANSWERED: ToolOutcome = "ANSWERED"
QUESTION_NOT_FOUND: ToolOutcome = "QUESTION_NOT_FOUND"
TIMED_OUT: ToolOutcome = "TIMED_OUT"
INVALIDATED: ToolOutcome = "INVALIDATED"

#: `wait_agent` 的默认与最长等待：只等接收方本轮收尾，不造事件（design §4）。
WAIT_AGENT_SECONDS = 30.0
MAX_WAIT_AGENT_SECONDS = 600.0

#: 成员名字的形状（C-10）：小写、可读、可寻址，与 roster 的寻址键同一套规则。
MEMBER_NAME_PATTERN = r"^[a-z][a-z0-9_-]{0,31}$"

#: `team_spawn` 的失败结果词（C-10）：与 `subagent` 同一张映射，只多一个重名词。
_MEMBER_FAILURE_WORDS: dict[str, ToolOutcome] = {
    "invalid_args": "TOOL_ARGS_INVALID",
    "denied_by_approval": "DENIED_BY_APPROVAL",
    "denied_by_fence": "DENIED_BY_FENCE",
    "io_failed": "TOOL_IO_FAILED",
    "depth_exceeded": "DEPTH_EXCEEDED",
    "activation_limit": "ACTIVATION_LIMIT_REACHED",
    "name_taken": TEAM_NAME_TAKEN,
}


@dataclass(frozen=True)
class AgentMessage:
    """一条团队消息：接收方在轮首把它写成 `user/message(source=agent)`。

    它**不是** durable 事实：只在宿主进程内排队，接收方取走后由它自己的 `EventLog`
    追加（单写者，ADR-0072）。跨重启不承诺恢复。
    """

    content: str
    from_session_id: str
    from_name: str | None = None

    def source(self) -> dict[str, Any]:
        """写进 `user/message.payload.source` 的那个加法字段（`from_name` 可选）。"""
        source: dict[str, Any] = {"kind": "agent", "from_session_id": self.from_session_id}
        if self.from_name is not None:
            source["from_name"] = self.from_name
        return source


@dataclass(frozen=True)
class AgentMember:
    """`list_agents` 的一行：roster 的只读投影（C-06），不含任务正文与过程。"""

    name: str | None
    session_id: str
    #: `lead` 是团队根，`member` 是它名下的队友。
    role: str
    status: str
    preset: str | None
    turns: int

    def payload(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "session_id": self.session_id,
            "role": self.role,
            "status": self.status,
            "preset": self.preset,
            "turns": self.turns,
        }


@dataclass(frozen=True)
class TeamDelivery:
    """一次投递 / 等待 / 打断的结果；失败也是结果（不变量 B）。"""

    outcome: ToolOutcome
    content: str
    meta: dict[str, Any] | None = None


class TeamChannel(Protocol):
    """宿主实现的团队投递面：工具只经它说话，内核只在轮边界取件。

    `take` 是**唯一**的取件口，由轮循环在 `turn/end` 之后调用一次：有消息就再开一轮，
    没有就按原路径收尾。它因此也是「只在步/轮边界投递」那条纪律的落点。
    """

    def take(self, session_id: str) -> AgentMessage | None: ...

    def roster(self, sender: SessionEnv) -> Sequence[AgentMember]: ...

    def deliver(self, *, sender: SessionEnv, target: str, content: str) -> TeamDelivery: ...

    async def wait(self, *, sender: SessionEnv, target: str, timeout: float) -> TeamDelivery: ...

    def interrupt(self, *, sender: SessionEnv, target: str) -> TeamDelivery: ...

    async def stop(self, *, sender: SessionEnv, target: str) -> TeamDelivery:
        """取消一个成员并等它收尾（C-10）：返回时条目已摘掉，不留 `running` 残留。"""
        ...

    async def ask(
        self,
        *,
        sender: SessionEnv,
        question: str,
        options: Sequence[str],
        task_id: str | None,
    ) -> TeamDelivery:
        """成员向 Lead 提问（S3-B）：挂起到 Lead 用 `answer_question` 作答。

        挂起发生在工具执行段里，因此只有 `tool/call`、没有 `tool/result`——轮在等，
        没有 `step/end` 也没有 `turn/end`（B1）。
        """
        ...

    def answer(self, *, sender: SessionEnv, question_id: str, answer: str) -> TeamDelivery:
        """Lead 回答一条成员提问（S3-B）：不触碰审批，只有 `answer_question` 走这里。"""
        ...


def _channel(context: DispatchContext) -> tuple[TeamChannel | None, SessionEnv | None]:
    """工具侧的通道与会话：没有通道就没有 Team 面（普通会话不会走到这里）。"""
    session = context.session
    if session is None:
        return None, None
    return session.components.team, session


def _no_channel(outcome: ToolOutcome = "TOOL_IO_FAILED") -> ToolResult:
    return ToolResult(outcome, "当前会话没有 Team 消息通道：Team 工具只在宿主会话里可用")


class SendMessageArgs(ToolArgs):
    """`send_message`：一个会话发给另一个会话的一段文本。"""

    model_config = ConfigDict(extra="forbid")

    to: str = Field(description="收件人的 roster 名字，或它的 session id")
    content: str = Field(description="消息正文：收件人在它的下一个轮边界看到它")

    @field_validator("to", "content")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("不能是空白")
        return value


class ListAgentsArgs(ToolArgs):
    """`list_agents`：只看 roster，不带参数。"""

    model_config = ConfigDict(extra="forbid")


class WaitAgentArgs(ToolArgs):
    """`wait_agent`：等一个队友本轮收尾；不造事件、不占队列。"""

    model_config = ConfigDict(extra="forbid")

    to: str = Field(description="队友的 roster 名字，或它的 session id")
    timeout_seconds: float = Field(
        default=WAIT_AGENT_SECONDS, ge=0.1, le=MAX_WAIT_AGENT_SECONDS, description="最长等待秒数"
    )


class InterruptAgentArgs(ToolArgs):
    """`interrupt_agent`：打断 Lead 名下一个正在跑的队友（走 C-02 的取消通道）。"""

    model_config = ConfigDict(extra="forbid")

    to: str = Field(description="队友的 roster 名字，或它的 session id")


class TeamSpawnArgs(ToolArgs):
    """`team_spawn` 的入参（C-10）：名字、任务，以及可选的部署 preset。"""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        pattern=MEMBER_NAME_PATTERN,
        description="成员名字：小写字母开头，只含小写字母 / 数字 / 下划线 / 连字符，最长 32",
    )
    task: str = Field(description="成员第一轮的自足任务提示词：它看不到 Lead 的历史")
    preset: str | None = Field(default=None, description="部署白名单里的 preset id")

    @field_validator("task")
    @classmethod
    def _task_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("task 不能是空白")
        return value


class TeamStopArgs(ToolArgs):
    """`team_stop` 的入参（C-10）：一个成员名字（或它的 session id）。"""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(description="要停止的成员：roster 名字或 session id")


class AskLeadArgs(ToolArgs):
    """`ask_lead` 的入参（S3-B）：成员向 Lead 提一个问题并等回答。"""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(description="要 Lead 决的问题：写清背景、卡点与你倾向的选项")
    options: list[str] = Field(default_factory=list, description="可选：希望 Lead 从中挑的候选答案")
    task_id: str | None = Field(default=None, description="可选：这次提问挂在哪条任务上")

    @field_validator("question")
    @classmethod
    def _question_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("不能是空白")
        return value


class AnswerQuestionArgs(ToolArgs):
    """`answer_question` 的入参（S3-B）：Lead 回答一条成员提问。"""

    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(description="`ask_lead` 返回的 question id")
    answer: str = Field(description="回答正文：原样成为成员那次工具调用的结果")

    @field_validator("answer", "question_id")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("不能是空白")
        return value


async def _send_message(args: SendMessageArgs, context: DispatchContext) -> ToolResult:
    channel, session = _channel(context)
    if channel is None or session is None:
        return _no_channel()
    delivery = channel.deliver(sender=session, target=args.to, content=args.content)
    return ToolResult(delivery.outcome, delivery.content, meta=delivery.meta)


async def _list_agents(args: ListAgentsArgs, context: DispatchContext) -> ToolResult:
    channel, session = _channel(context)
    if channel is None or session is None:
        return _no_channel()
    members = [member.payload() for member in channel.roster(session)]
    # 空 roster 不是错误：Lead 还没派成员时它就该是空的（不变量 B 的「失败才是结果」）。
    # `max_members` 是 `MAX_MEMBERS` 的读面消费者（C-10）：Lead 据此知道还能建几个。
    return ToolResult(
        "OK",
        _render_members(members),
        meta={"agents": members, "max_members": MAX_MEMBERS},
    )


def _render_members(members: Sequence[dict[str, Any]]) -> str:
    if not members:
        return "团队里还没有队友。"
    lines = [
        f"- {item['name'] or '(lead)'}：{item['role']}，{item['status']}，"
        f"轮次 {item['turns']}，id {item['session_id']}"
        for item in members
    ]
    return "\n".join(lines)


async def _wait_agent(args: WaitAgentArgs, context: DispatchContext) -> ToolResult:
    channel, session = _channel(context)
    if channel is None or session is None:
        return _no_channel()
    delivery = await channel.wait(sender=session, target=args.to, timeout=args.timeout_seconds)
    return ToolResult(delivery.outcome, delivery.content, meta=delivery.meta)


async def _interrupt_agent(args: InterruptAgentArgs, context: DispatchContext) -> ToolResult:
    channel, session = _channel(context)
    if channel is None or session is None:
        return _no_channel()
    delivery = channel.interrupt(sender=session, target=args.to)
    return ToolResult(delivery.outcome, delivery.content, meta=delivery.meta)


async def _team_spawn(args: TeamSpawnArgs, context: DispatchContext) -> ToolResult:
    session = context.session
    if session is None:
        return ToolResult("TOOL_IO_FAILED", "当前派发上下文没有会话运行时：不能在会话外建成员")
    # 延迟导入：`components` 在模块级引用本模块，这里再引用它会成环。
    from mini_harness.components import SubagentRequest

    outcome = session.components.subagent.spawn_member(
        SubagentRequest(task=args.task, preset=args.preset, name=args.name),
        session,
        parent_tool_call_id=context.tool_call_id,
    )
    if outcome.status == "ok":
        return ToolResult(
            "OK",
            f"成员已创建：{outcome.session_id}",
            meta={"member": {"session_id": outcome.session_id}},
        )
    return ToolResult(
        _MEMBER_FAILURE_WORDS[outcome.status],
        outcome.detail or outcome.status,
        meta={"status": outcome.status},
    )


async def _team_stop(args: TeamStopArgs, context: DispatchContext) -> ToolResult:
    channel, session = _channel(context)
    if channel is None or session is None:
        return _no_channel()
    delivery = await channel.stop(sender=session, target=args.name)
    return ToolResult(delivery.outcome, delivery.content, meta=delivery.meta)


async def _ask_lead(args: AskLeadArgs, context: DispatchContext) -> ToolResult:
    channel, session = _channel(context)
    if channel is None or session is None:
        return _no_channel()
    delivery = await channel.ask(
        sender=session,
        question=args.question,
        options=tuple(args.options),
        task_id=args.task_id,
    )
    return ToolResult(delivery.outcome, delivery.content, meta=delivery.meta)


async def _answer_question(args: AnswerQuestionArgs, context: DispatchContext) -> ToolResult:
    channel, session = _channel(context)
    if channel is None or session is None:
        return _no_channel()
    delivery = channel.answer(sender=session, question_id=args.question_id, answer=args.answer)
    return ToolResult(delivery.outcome, delivery.content, meta=delivery.meta)


def team_tool_definitions() -> list[ToolDefinition]:
    """八个 Team 工具；只由 `with_team` 在宿主装配时并进会话工具面。

    六个是团队共用面（`team` 能力），两个按角色发（S3-B）：`answer_question` 只进 Lead
    的表，`ask_lead` 只进成员的表（B3）。
    """
    return [
        ToolDefinition(
            name="send_message",
            description=(
                "给团队里的一个队友或 Lead 发一条消息。它在收件人的下一个轮边界成为那一轮的"
                "开启输入；收件人正在跑一轮时排队等本轮收尾，不会打断它。"
            ),
            args_model=SendMessageArgs,
            mutates=False,
            run=_send_message,
            concurrency="parallel",
            capability=CAPABILITY_TEAM,
        ),
        ToolDefinition(
            name="list_agents",
            description="列出本团队的 Lead 与队友（名字、状态、轮次）；只看 roster，不改任何状态。",
            args_model=ListAgentsArgs,
            mutates=False,
            run=_list_agents,
            concurrency="parallel",
            capability=CAPABILITY_TEAM,
        ),
        ToolDefinition(
            name="wait_agent",
            description=(
                "等一个队友本轮收尾（最长 600 s）。它只等待，不写记录、不占消息队列；"
                "队友的收尾通知会作为消息自动到达。"
            ),
            args_model=WaitAgentArgs,
            mutates=False,
            run=_wait_agent,
            concurrency="parallel",
            capability=CAPABILITY_TEAM,
        ),
        ToolDefinition(
            name="interrupt_agent",
            description=(
                "打断 Lead 名下一个正在跑的队友：只发取消信号，不销毁它的会话；"
                "它按取消路径自己收尾，日志里留下完整的收尾记录。"
            ),
            args_model=InterruptAgentArgs,
            mutates=False,
            run=_interrupt_agent,
            concurrency="parallel",
            capability=CAPABILITY_TEAM,
        ),
        ToolDefinition(
            name="team_spawn",
            description=(
                "建一个带名字的团队成员并立刻返回：它在后台跑自己的轮，跨轮存活，"
                "轮收尾后停在 idle 等消息。名字在同一团队内唯一；额度与 subagent 共用。"
            ),
            args_model=TeamSpawnArgs,
            mutates=False,
            run=_team_spawn,
            concurrency="parallel",
            capability=CAPABILITY_TEAM,
            requires_network=True,
        ),
        ToolDefinition(
            name="team_stop",
            description=(
                "停一个成员并等它收尾：返回时它已经是 ended，不存在 running 残留。"
                "不存在的名字返回 TEAM_TARGET_UNKNOWN。"
            ),
            args_model=TeamStopArgs,
            mutates=False,
            run=_team_stop,
            concurrency="parallel",
            capability=CAPABILITY_TEAM,
        ),
        ToolDefinition(
            name="ask_lead",
            description=(
                "向 Lead 提一个问题并等它回答：你在等的这一轮里不会再产生新的步骤。"
                "Lead 不在世时返回 QUESTION_UNAVAILABLE。"
            ),
            args_model=AskLeadArgs,
            mutates=False,
            run=_ask_lead,
            concurrency="parallel",
            capability=CAPABILITY_TEAM_MEMBER,
        ),
        ToolDefinition(
            name="answer_question",
            description=(
                "回答一条成员用 ask_lead 提出的问题：答案原样成为那次工具调用的结果。"
                "问题不存在或已回答时返回 QUESTION_NOT_FOUND；它不触碰审批。"
            ),
            args_model=AnswerQuestionArgs,
            mutates=False,
            run=_answer_question,
            concurrency="parallel",
            capability=CAPABILITY_TEAM_LEAD,
        ),
    ]
