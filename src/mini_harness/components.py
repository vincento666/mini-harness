"""会话级组件组合：把可替换策略的契约、默认实现与清单放在一处。

组合在会话开始时一次完成；轮循环只经 `SessionEnv.components` 调用，不写死策略。
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, Protocol

from mini_harness.context.budget import (
    budget_reading,
    estimate_tokens,
    pressure_budget,
    shadowed_range,
    trigger_line,
)
from mini_harness.events.fold import AssembledContext, Message, fold, fold_range
from mini_harness.events.record import EventRecord
from mini_harness.provider.contract import ProviderFailure, ToolSpec
from mini_harness.skills import SkillDiscovery
from mini_harness.tools.command_runner import CommandRunner, default_command_runner
from mini_harness.tools.registry import (
    CAPABILITY_TEAM,
    CAPABILITY_TEAM_LEAD,
    CAPABILITY_TEAM_MEMBER,
    ToolRegistry,
)
from mini_harness.tools.team_messaging import TeamChannel, team_tool_definitions
from mini_harness.tools.write_deny import WriteDenyProvider

if TYPE_CHECKING:
    from mini_harness.loop.settings import SessionSettings
    from mini_harness.loop.turn_loop import SessionEnv
    from mini_harness.memory import MemoryDocument
    from mini_harness.tools.registry import Capability, ConcurrencyClass, ToolDefinition

SUMMARY_INSTRUCTION = (
    "把上面的对话压缩成一段摘要：任务是什么、已经做了什么、下一步是什么；保留文件路径与关键结论。"
)
COMPONENT_VERSION = "1.0.0"
# 并行只读调用的默认上限；内核调度会把它夹在 [1, 8]。
DEFAULT_MAX_PARALLEL_TOOLS = 8


def config_hash(config: dict[str, Any]) -> str:
    payload = json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()[:12]


@dataclass(frozen=True)
class ComponentInfo:
    """一个组件的可寻址清单项；`config_hash` 只哈希配置，不哈希运行期输入。"""

    id: str
    version: str
    config_hash: str

    def payload(self) -> dict[str, str]:
        return {"id": self.id, "version": self.version, "config_hash": self.config_hash}


class ContextPolicy(Protocol):
    @property
    def info(self) -> ComponentInfo: ...

    def assemble(self, events: Sequence[EventRecord]) -> AssembledContext: ...

    def should_compact(
        self,
        events: Sequence[EventRecord],
        messages: Sequence[Message],
        settings: SessionSettings,
    ) -> bool: ...


class CompactionPolicy(Protocol):
    @property
    def info(self) -> ComponentInfo: ...

    def shadowed_range(
        self, events: Sequence[EventRecord], settings: SessionSettings
    ) -> dict[str, int] | None: ...

    def summary_messages(
        self,
        events: Sequence[EventRecord],
        context: AssembledContext,
        rng: dict[str, int],
        settings: SessionSettings,
    ) -> list[Message] | None: ...

    def tokens_after(
        self, events: Sequence[EventRecord], rng: dict[str, int], summary: str
    ) -> int: ...


class FailurePolicy(Protocol):
    @property
    def info(self) -> ComponentInfo: ...

    def is_overflow(self, failure: ProviderFailure) -> bool: ...


class ToolPolicy(Protocol):
    """会话内的工具事实源：模型可见工具面、派发解析与调度类别。

    `specs` 与 `lookup` 必须同源；被遮蔽的工具在派发时得到 `UNKNOWN_TOOL`。
    """

    @property
    def info(self) -> ComponentInfo: ...

    def bind(self, registry: ToolRegistry) -> ToolPolicy: ...

    def filtered(self, capabilities: frozenset[str]) -> ToolPolicy: ...

    @property
    def registry(self) -> ToolRegistry | None: ...

    def specs(self) -> list[ToolSpec]: ...

    def lookup(self, name: str) -> ToolDefinition | None: ...

    def concurrency(self, definition: ToolDefinition) -> ConcurrencyClass: ...

    @property
    def max_parallel(self) -> int: ...


class MemoryStore(Protocol):
    """会话内的记忆事实源：两个 scope 的加载、读取、写入与展示名。

    `memory` 工具与子会话都只经 `SessionComponents.memory` 使用它；
    `load` 返回渲染前文档（不存在为 `None`），`read` 返回原文，`write` 原子写。
    """

    @property
    def info(self) -> ComponentInfo: ...

    def load(self, scope: str) -> MemoryDocument | None: ...

    def read(self, scope: str) -> str | None: ...

    def write(self, scope: str, content: str, *, enforce_budget: bool = True) -> None: ...

    def display(self, scope: str) -> str: ...

    def topic_dir(self, scope: str) -> Path: ...

    def topic_path(self, scope: str, slug: str) -> Path: ...


@dataclass(frozen=True)
class NullMemoryStore:
    """空记忆：没有任何 scope 可读；写入按缺失后端失败，映射成 `TOOL_IO_FAILED`。

    只用于 `DEFAULT_COMPONENTS` 与未配置记忆的测试组合；生产装配注入 `FileMemoryStore`。
    """

    info: ComponentInfo = ComponentInfo("memory/none", COMPONENT_VERSION, config_hash({}))

    def load(self, scope: str) -> MemoryDocument | None:
        return None

    def read(self, scope: str) -> str | None:
        return None

    def write(self, scope: str, content: str, *, enforce_budget: bool = True) -> None:
        raise OSError("没有可写的记忆后端")

    def display(self, scope: str) -> str:
        return scope

    def topic_dir(self, scope: str) -> Path:
        raise OSError("没有可读的记忆后端")

    def topic_path(self, scope: str, slug: str) -> Path:
        raise OSError("没有可读的记忆后端")


class SkillCatalog(Protocol):
    """会话内的技能事实源：清单、正文与派生层。

    `snapshot` 每次重新发现；`get` 的正文由拥有该名字的层提供；`scoped` 派生一层
    更近的目录（近层同名胜出），父目录视图不变。
    """

    @property
    def info(self) -> ComponentInfo: ...

    def snapshot(self) -> SkillDiscovery: ...

    def get(self, name: str) -> str | None: ...

    def scoped(self, directories: Sequence[Path], source: str) -> SkillCatalog: ...


@dataclass(frozen=True)
class NullSkillCatalog:
    """空技能目录：没有技能；派生层仍是空目录。"""

    info: ComponentInfo = ComponentInfo("skill/none", COMPONENT_VERSION, config_hash({}))

    def snapshot(self) -> SkillDiscovery:
        return SkillDiscovery((), True)

    def get(self, name: str) -> str | None:
        return None

    def scoped(self, directories: Sequence[Path], source: str) -> NullSkillCatalog:
        return self


@dataclass(frozen=True)
class SubagentRequest:
    """一次委派的参数；工具把入参翻译成它，生命周期由策略决定。"""

    task: str
    max_steps: int | None = None
    sandbox: str | None = None
    preset: str | None = None
    # Team 成员的名字（C-10）：非空表示这是一个成员，由 `team_spawn` 传入。
    # 名字的唯一性与「成员」身份都只取这一个来源（普通 `subagent` 恒为 `None`）。
    name: str | None = None


SubagentStatus = Literal[
    "ok",
    "invalid_args",
    "denied_by_approval",
    "denied_by_fence",
    "io_failed",
    "depth_exceeded",
    "activation_limit",
    "name_taken",
]

#: `stop_reason` → 状态词：**唯一**一张表（BL-08）。
#: 键必须恰是 `loop.turn_loop.STOP_REASONS`（判据 `tests/test_team_member_receipt.py` 盯着），
#: 值必须落在 `SubagentStatus` 的八词内——本表不新增任何词。
#: 宿主通知（`session/host.py`）与 `subagent` 工具（`tools/subagent.py`）都从
#: `subagent_status_of` 取值，两处 `status` 因此逐字相等。
_STOP_REASON_STATUS: dict[str, SubagentStatus] = {
    # 正常收尾：沿用 `_child_outcome` 的 else 分支，零行为变化。
    "MODEL_COMPLETED": "ok",
    "TOOL_CALLS": "ok",
    "MAX_STEPS": "ok",
    "CONTEXT_WINDOW_EXCEEDED": "ok",
    # 模型调用失败：既有语义。
    "PROVIDER_ERROR": "io_failed",
    "NETWORK_ERROR": "io_failed",
    # 团队预算熔断：C-08 / F2 裁定复用 `io_failed`，不新造词。
    "TEAM_BUDGET_EXCEEDED": "io_failed",
    # 围栏拒绝：审批面由 `failure_code` 的 `APPROVAL_` 前缀细分（见 `subagent_status_of`）。
    "FENCE_DENIED": "denied_by_fence",
    # 取消级联：落失败侧、正文带原词；不新增 `cancelled`（扩八词属 L3）。
    "ABORTED": "io_failed",
}


def subagent_status_of(stop_reason: str | None, failure_code: str | None = None) -> SubagentStatus:
    """收尾词 → 状态词（BL-08 的唯一映射）：表外的词落 `io_failed`，不冒充完成。"""
    if stop_reason == "FENCE_DENIED" and (failure_code or "").startswith("APPROVAL_"):
        return "denied_by_approval"
    if stop_reason is None:
        return "io_failed"
    return _STOP_REASON_STATUS.get(stop_reason, "io_failed")


@dataclass(frozen=True)
class SubagentOutcome:
    """委派的结构化结果；工具只把它映射为既有结果词与文案。"""

    status: SubagentStatus
    session_id: str = ""
    final_text: str = ""
    stop_reason: str | None = None
    failure_code: str | None = None
    detail: str = ""


class SubagentPolicy(Protocol):
    """会话级的委派策略：拥有 spawn 的全部生命周期，工具只做参数与结果映射。"""

    @property
    def info(self) -> ComponentInfo: ...

    def allowed_presets(self) -> tuple[str, ...]: ...

    async def spawn(
        self,
        request: SubagentRequest,
        parent: SessionEnv,
        *,
        parent_tool_call_id: str | None,
    ) -> SubagentOutcome: ...

    def spawn_member(
        self,
        request: SubagentRequest,
        parent: SessionEnv,
        *,
        parent_tool_call_id: str | None,
    ) -> SubagentOutcome:
        """建一个成员并立刻返回；成员在后台跨轮存活，直到 `team_stop` / 根收尾（C-10）。"""
        ...


@dataclass(frozen=True)
class NullSubagentPolicy:
    """未装配子代理策略：拒绝派发；只用于 `DEFAULT_COMPONENTS` 与裸测试组合。"""

    info: ComponentInfo = ComponentInfo("subagent/none", COMPONENT_VERSION, config_hash({}))

    def allowed_presets(self) -> tuple[str, ...]:
        return ()

    async def spawn(
        self,
        request: SubagentRequest,
        parent: SessionEnv,
        *,
        parent_tool_call_id: str | None,
    ) -> SubagentOutcome:
        return SubagentOutcome(status="io_failed", detail="未装配子代理策略")

    def spawn_member(
        self,
        request: SubagentRequest,
        parent: SessionEnv,
        *,
        parent_tool_call_id: str | None,
    ) -> SubagentOutcome:
        return SubagentOutcome(status="io_failed", detail="未装配子代理策略")


def _drop_leading_unit(body: list[Message]) -> list[Message]:
    """从头部丢一个完整单位：带调用的 assistant 与回答它的 tool 消息一起丢（ADR-0023）。"""
    first = body[0]
    if not first.tool_calls:
        return body[1:]
    called = {call["id"] for call in first.tool_calls if isinstance(call.get("id"), str)}
    rest = body[1:]
    cut = 0
    while cut < len(rest) and rest[cut].role == "tool" and rest[cut].tool_call_id in called:
        cut += 1
    return rest[cut:]


@dataclass(frozen=True)
class DefaultContextPolicy:
    info: ComponentInfo = ComponentInfo("context/default", COMPONENT_VERSION, config_hash({}))

    def assemble(self, events: Sequence[EventRecord]) -> AssembledContext:
        return fold(events)

    def should_compact(
        self,
        events: Sequence[EventRecord],
        messages: Sequence[Message],
        settings: SessionSettings,
    ) -> bool:
        return budget_reading(events, messages) > trigger_line(
            settings.window,
            settings.reserve,
            threshold_ratio=settings.compaction_threshold_ratio,
            headroom_tokens=settings.compaction_headroom_tokens,
        )


@dataclass(frozen=True)
class DefaultCompactionPolicy:
    info: ComponentInfo = ComponentInfo("compaction/default", COMPONENT_VERSION, config_hash({}))

    def shadowed_range(
        self, events: Sequence[EventRecord], settings: SessionSettings
    ) -> dict[str, int] | None:
        return shadowed_range(
            events,
            settings.window,
            retain_ratio=settings.compaction_retain_ratio,
            retain_tokens=settings.compaction_retain_tokens,
        )

    def summary_messages(
        self,
        events: Sequence[EventRecord],
        context: AssembledContext,
        rng: dict[str, int],
        settings: SessionSettings,
    ) -> list[Message] | None:
        header = context.messages[:1]
        instruction = Message(role="user", content=SUMMARY_INSTRUCTION)
        summary_budget = pressure_budget(settings.window, settings.reserve)
        body = fold_range(events, start=rng["start"], end=rng["end"])
        while body and estimate_tokens([*header, *body, instruction]) > summary_budget:
            body = _drop_leading_unit(body)
        if not body:
            return None
        return [*header, *body, instruction]

    def tokens_after(self, events: Sequence[EventRecord], rng: dict[str, int], summary: str) -> int:
        surviving = [
            event for event in events if event.seq < rng["start"] or event.seq > rng["end"]
        ]
        return budget_reading(surviving, fold(surviving).messages) + estimate_tokens(
            [Message(role="system", content=summary)]
        )


@dataclass(frozen=True)
class DefaultFailurePolicy:
    info: ComponentInfo = ComponentInfo("failure/default", COMPONENT_VERSION, config_hash({}))

    def is_overflow(self, failure: ProviderFailure) -> bool:
        return failure.code == "PROVIDER_CONTEXT_OVERFLOW"


@dataclass(frozen=True)
class DefaultToolPolicy:
    """默认工具策略：持有会话 registry，工具面与派发解析同源。"""

    registry: ToolRegistry | None = None
    info: ComponentInfo = ComponentInfo("tool/default", COMPONENT_VERSION, config_hash({}))

    def bind(self, registry: ToolRegistry) -> DefaultToolPolicy:
        return replace(self, registry=registry)

    def filtered(self, capabilities: frozenset[str]) -> DefaultToolPolicy:
        return replace(self, registry=self._require_registry().filtered(capabilities))

    def _require_registry(self) -> ToolRegistry:
        if self.registry is None:
            raise RuntimeError("ToolPolicy 未绑定 registry：请经 bind_tool 在组合期绑定")
        return self.registry

    def specs(self) -> list[ToolSpec]:
        return self._require_registry().specs()

    def lookup(self, name: str) -> ToolDefinition | None:
        return self._require_registry().lookup(name)

    def concurrency(self, definition: ToolDefinition) -> ConcurrencyClass:
        if definition.concurrency is not None:
            return definition.concurrency
        return "exclusive" if definition.mutates else "parallel"

    @property
    def max_parallel(self) -> int:
        return DEFAULT_MAX_PARALLEL_TOOLS


@dataclass(frozen=True)
class SessionComponents:
    provider: ComponentInfo
    approval: ComponentInfo
    tool: ToolPolicy
    context: ContextPolicy
    compaction: CompactionPolicy
    failure: FailurePolicy
    memory: MemoryStore
    skill: SkillCatalog
    subagent: SubagentPolicy
    runner: CommandRunner
    # Team 投递通道（C-07）：宿主装配时挂上，缺省 `None` 表示这个会话没有 Team 面。
    # 它不进 `payload()`：通道是进程内能力，不是可寻址的组件事实，加进去会改
    # `session/start.components` 的形状（冻结面）。
    team: TeamChannel | None = None

    def payload(self) -> list[dict[str, str]]:
        return [
            item.payload()
            for item in (
                self.provider,
                self.approval,
                self.tool.info,
                self.context.info,
                self.compaction.info,
                self.failure.info,
                self.memory.info,
                self.skill.info,
                self.subagent.info,
                self.runner.info,
            )
        ]


def bind_tool(components: SessionComponents, registry: ToolRegistry) -> SessionComponents:
    """组合期把工具策略绑定到会话 registry；运行期不再重绑。"""
    return replace(components, tool=components.tool.bind(registry))


DEFAULT_COMPONENTS = SessionComponents(
    provider=ComponentInfo("provider/default", COMPONENT_VERSION, config_hash({})),
    approval=ComponentInfo("approval/default", COMPONENT_VERSION, config_hash({})),
    tool=DefaultToolPolicy(),
    context=DefaultContextPolicy(),
    compaction=DefaultCompactionPolicy(),
    failure=DefaultFailurePolicy(),
    memory=NullMemoryStore(),
    skill=NullSkillCatalog(),
    subagent=NullSubagentPolicy(),
    runner=default_command_runner(),
)


def compose_components(
    settings: SessionSettings,
    *,
    registry: ToolRegistry,
    approval_id: str | None = None,
    memory: MemoryStore | None = None,
    skill: SkillCatalog | None = None,
    subagent: SubagentPolicy | None = None,
    write_deny: WriteDenyProvider | None = None,
) -> SessionComponents:
    mode = approval_id if approval_id is not None else settings.approval
    return SessionComponents(
        provider=ComponentInfo(
            f"provider/{settings.provider_name}", COMPONENT_VERSION, config_hash({})
        ),
        approval=ComponentInfo(f"approval/{mode}", COMPONENT_VERSION, config_hash({})),
        tool=DefaultToolPolicy(registry),
        context=DefaultContextPolicy(),
        compaction=DefaultCompactionPolicy(),
        failure=DefaultFailurePolicy(),
        memory=memory if memory is not None else NullMemoryStore(),
        skill=skill if skill is not None else NullSkillCatalog(),
        subagent=subagent if subagent is not None else NullSubagentPolicy(),
        runner=default_command_runner(write_deny),
    )


def with_approval(components: SessionComponents, approval_id: str) -> SessionComponents:
    return replace(
        components,
        approval=ComponentInfo(f"approval/{approval_id}", COMPONENT_VERSION, config_hash({})),
    )


def with_team(
    components: SessionComponents, channel: TeamChannel, *, member: bool = False
) -> SessionComponents:
    """Team opt-in（ADR-0071）：挂上投递通道，并把 Team 工具并进会话工具面。

    只在宿主给会话接线时调用；没接线的会话（含普通 `subagent` 与没有宿主的 CLI 入口）
    工具面一行不变。`member=True` 是成员视角（S3-B）：两个角色面各有自己的能力标记，
    因此谁也继承不到对方那个工具（B3）。
    """
    registry = components.tool.registry
    role: Capability = CAPABILITY_TEAM_MEMBER if member else CAPABILITY_TEAM_LEAD
    definitions = [
        definition
        for definition in team_tool_definitions()
        if definition.capability in (CAPABILITY_TEAM, role)
    ]
    if registry is None:  # 还没绑定 registry 的组合：通道照挂，工具面等 bind_tool
        return replace(components, team=channel)
    known = {definition.name for definition in registry.definitions()}
    extra = [definition for definition in definitions if definition.name not in known]
    return replace(
        components,
        team=channel,
        tool=components.tool.bind(ToolRegistry([*registry.definitions(), *extra])),
    )
