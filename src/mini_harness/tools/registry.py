"""工具契约：定义、入参模型、结果。`ToolDefinition` 是内核侧定义，`ToolSpec` 是给模型的窄契约。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any, ClassVar, Literal, Protocol

from pydantic import BaseModel

from mini_harness.provider.contract import ToolSpec
from mini_harness.tools.fences import DispatchContext
from mini_harness.tools.log_policy import LogWritePolicy


class ToolArgs(BaseModel):
    """工具入参基类。`target_path` 回答「这次要动哪个路径」，没有路径的工具返回 None。"""

    #: 读/写由同一次调用的参数决定时为 True：计划拦截要等参数校验之后才能判。
    per_call_mutates: ClassVar[bool] = False

    def target_path(self) -> str | None:
        return None

    def approval_detail(self) -> str:
        """问人时展示的关键参数。有目标路径的工具默认就是它，没有路径的自己说清要干什么。"""
        return self.target_path() or ""

    def mutates(self) -> bool:
        """这次调用会不会改动。没有「同一次调用里只读」的工具用默认值；有读/写两个动作的覆写它。"""
        return True


Capability = Literal["present", "ask_user", "team", "team_lead", "team_member"]
CAPABILITY_PRESENT: Capability = "present"
CAPABILITY_ASK_USER: Capability = "ask_user"
#: Team 能力由**组合**给（宿主挂上投递通道时），不由入口声明：见 `components.with_team`。
CAPABILITY_TEAM: Capability = "team"
#: 团队里的两个角色面（S3-B）：`answer_question` 只进 Lead 的表，`ask_lead` 只进成员的表；
#: 两者都不属于 `team`，因此普通 `subagent` 与另一角色的会话都继承不到（B3）。
CAPABILITY_TEAM_LEAD: Capability = "team_lead"
CAPABILITY_TEAM_MEMBER: Capability = "team_member"

ToolOutcome = Literal[
    "OK",
    "UNKNOWN_TOOL",
    "TOOL_ARGS_INVALID",
    "PATH_NOT_FOUND",
    "IS_A_DIRECTORY",
    "NOT_A_DIRECTORY",
    "NOT_UTF8_TEXT",
    "WRITE_WITHOUT_READ",
    "STALE_EDIT",
    "EDIT_TARGET_NOT_FOUND",
    "EDIT_TARGET_AMBIGUOUS",
    "TOOL_IO_FAILED",
    "MEMORY_FULL",
    "MEMORY_DUPLICATE",
    "MEMORY_CONSOLIDATION_REJECTED",
    "MEMORY_INDEX_MODE",
    "TOOL_TIMEOUT",
    "TOOL_CANCELLED",
    "NETWORK_DISABLED",
    "NETWORK_ERROR",
    "ABORTED_BEFORE_DISPATCH",
    "TOOL_OUTCOME_UNKNOWN",
    "DENIED_BY_PLAN",
    "QUESTION_UNAVAILABLE",
    "PLAN_ROUND_LIMIT",
    "PRESENT_INVALID_PATH",
    "TODO_PARALLEL_DISABLED",
    "GOAL_ALREADY_ACTIVE",
    "GOAL_AUTHORITY_REQUIRED",
    "GOAL_INVALID_TRANSITION",
    "GOAL_REF_STALE",
    "GOAL_RESUME_BY_TOOL_DENIED",
    "GOAL_BLOCK_TOO_EARLY",
    "DENIED_BY_FENCE",
    "DENIED_BY_APPROVAL",
    "DEPTH_EXCEEDED",
    "ACTIVATION_LIMIT_REACHED",
    "TEAM_TARGET_UNKNOWN",
    "TEAM_QUEUE_FULL",
    "TEAM_NAME_TAKEN",
    "ANSWERED",
    "QUESTION_NOT_FOUND",
    "TIMED_OUT",
    "INVALIDATED",
]


@dataclass(frozen=True)
class ToolResult:
    """一次工具派发的结果。失败也是结果，不是异常。"""

    outcome: ToolOutcome
    content: str
    # 收尾留下的审计信息（M14b：剪枝的 chars/digest/spill）；不进折叠、不进上下文。
    meta: dict[str, Any] | None = None


ToolExecutor = Callable[[Any, DispatchContext], Awaitable[ToolResult]]
# 审批内容简报（A-7）：进入审批门**之前**现算一段给人看的内容——状态 / schema / 上下文 / 改动理由
# 这类信息要现读才能给，所以它是异步的；`None` 表示沿用 `args.approval_detail()`。
ApprovalBrief = Callable[[Any, DispatchContext], Awaitable[str]]

# 调度类别：只读可并发，会改动/需独占的调用是 barrier。`mutates` 仍供围栏与 approval 使用。
ConcurrencyClass = Literal["parallel", "exclusive"]


@dataclass(frozen=True)
class ToolDefinition:
    """一个工具：给模型的说明、入参校验模型、会不会改动（决定要不要问人）、执行入口。"""

    name: str
    description: str
    args_model: type[ToolArgs]
    mutates: bool
    run: ToolExecutor
    concurrency: ConcurrencyClass | None = None
    # 宿主能力：None 表示任何入口都能用；有值时只在入口声明了该能力时注册。
    capability: Capability | None = None
    # 网络能力：会在执行期访问外网的工具有此标记，联网权限关闭时派发前即拒。
    requires_network: bool = False
    # 审批简报钩子：给了就在提问前算一段审批内容，并进 `detail` 与 `approval/request` 载荷。
    approval_brief: ApprovalBrief | None = None
    # 日志写入前策略：模块在工具定义旁声明；缺省按 `mutates` 推导（写 → 入参侧全擦、
    # 结果侧原样；读 → 原样）。不进 `specs()`，对线上形状无影响。
    log_policy: LogWritePolicy | None = None

    def __post_init__(self) -> None:
        """没显式声明时按 `mutates` 推导；显式声明优先。"""
        if self.concurrency is None:
            object.__setattr__(self, "concurrency", "exclusive" if self.mutates else "parallel")


class ToolCatalog(Protocol):
    """派发所需的只读工具面：把一个名字解析成定义。"""

    def lookup(self, name: str) -> ToolDefinition | None: ...


class ToolRegistry:
    """按名字查工具定义。"""

    def __init__(self, tools: Sequence[ToolDefinition] = ()) -> None:
        self._tools: dict[str, ToolDefinition] = {tool.name: tool for tool in tools}

    def lookup(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def definitions(self) -> list[ToolDefinition]:
        """全部定义，按注册顺序；委派按它给子会话筛工具表。"""
        return list(self._tools.values())

    def filtered(self, capabilities: frozenset[str]) -> ToolRegistry:
        """只保留「不依赖宿主能力」或「能力已声明」的定义；注册顺序不变。"""
        return ToolRegistry(
            [
                tool
                for tool in self._tools.values()
                if tool.capability is None or tool.capability in capabilities
            ]
        )

    def specs(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                name=tool.name,
                description=tool.description,
                parameters=tool.args_model.model_json_schema(),
            )
            for tool in self._tools.values()
        ]
