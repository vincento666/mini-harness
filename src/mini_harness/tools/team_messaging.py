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

from mini_harness.tools.fences import DispatchContext
from mini_harness.tools.registry import (
    CAPABILITY_TEAM,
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

#: `wait_agent` 的默认与最长等待：只等接收方本轮收尾，不造事件（design §4）。
WAIT_AGENT_SECONDS = 30.0
MAX_WAIT_AGENT_SECONDS = 600.0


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
    return ToolResult("OK", _render_members(members), meta={"agents": members})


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


def team_tool_definitions() -> list[ToolDefinition]:
    """四个 Team 工具；只由 `with_team` 在宿主装配时并进会话工具面。"""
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
    ]
