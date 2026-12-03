"""会话级组件组合：把可替换策略的契约、默认实现与清单放在一处。

组合在会话开始时一次完成；轮循环只经 `SessionEnv.components` 调用，不写死策略。
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Protocol

from mini_harness.context.budget import (
    budget_reading,
    estimate_tokens,
    pressure_budget,
    shadowed_range,
    trigger_line,
)
from mini_harness.events.fold import AssembledContext, Message, fold, fold_range
from mini_harness.events.record import EventRecord
from mini_harness.provider.contract import ProviderFailure

if TYPE_CHECKING:
    from mini_harness.loop.settings import SessionSettings

SUMMARY_INSTRUCTION = (
    "把上面的对话压缩成一段摘要：任务是什么、已经做了什么、下一步是什么；保留文件路径与关键结论。"
)
COMPONENT_VERSION = "1.0.0"


def _config_hash(config: dict[str, Any]) -> str:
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
    info: ComponentInfo = ComponentInfo("context/default", COMPONENT_VERSION, _config_hash({}))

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
    info: ComponentInfo = ComponentInfo("compaction/default", COMPONENT_VERSION, _config_hash({}))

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
    info: ComponentInfo = ComponentInfo("failure/default", COMPONENT_VERSION, _config_hash({}))

    def is_overflow(self, failure: ProviderFailure) -> bool:
        return failure.code == "PROVIDER_CONTEXT_OVERFLOW"


@dataclass(frozen=True)
class SessionComponents:
    provider: ComponentInfo
    approval: ComponentInfo
    context: ContextPolicy
    compaction: CompactionPolicy
    failure: FailurePolicy

    def payload(self) -> list[dict[str, str]]:
        return [
            item.payload()
            for item in (
                self.provider,
                self.approval,
                self.context.info,
                self.compaction.info,
                self.failure.info,
            )
        ]


DEFAULT_COMPONENTS = SessionComponents(
    provider=ComponentInfo("provider/default", COMPONENT_VERSION, _config_hash({})),
    approval=ComponentInfo("approval/default", COMPONENT_VERSION, _config_hash({})),
    context=DefaultContextPolicy(),
    compaction=DefaultCompactionPolicy(),
    failure=DefaultFailurePolicy(),
)


def compose_components(
    settings: SessionSettings, *, approval_id: str | None = None
) -> SessionComponents:
    mode = approval_id if approval_id is not None else settings.approval
    return SessionComponents(
        provider=ComponentInfo(
            f"provider/{settings.provider_name}", COMPONENT_VERSION, _config_hash({})
        ),
        approval=ComponentInfo(f"approval/{mode}", COMPONENT_VERSION, _config_hash({})),
        context=DefaultContextPolicy(),
        compaction=DefaultCompactionPolicy(),
        failure=DefaultFailurePolicy(),
    )


def with_approval(components: SessionComponents, approval_id: str) -> SessionComponents:
    return replace(
        components,
        approval=ComponentInfo(f"approval/{approval_id}", COMPONENT_VERSION, _config_hash({})),
    )
