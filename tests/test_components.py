"""seam ①/④：组件组合的清单、三个策略接缝与会话隔离。"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from mini_harness.components import (
    DEFAULT_COMPONENTS,
    ComponentInfo,
    DefaultContextPolicy,
    SessionComponents,
    compose_components,
)
from mini_harness.context.budget import shadowed_range
from mini_harness.events import EventRecord, read_events
from mini_harness.events.fold import AssembledContext, Message, fold
from mini_harness.loop import ENTRY_RUN, run_turn, start_session
from mini_harness.loop.settings import SessionSettings
from mini_harness.provider import FixtureProvider, ProviderFailure
from mini_harness.provider.contract import AssistantTurn, DeltaSink, ReasoningSink, ToolSpec
from tool_harness import build_session_env, run_session_fixture

SENTINEL = "SENTINEL-组件接缝"
BIG_TEXT = "x" * 100000


@dataclass(frozen=True)
class SentinelContextPolicy:
    info: ComponentInfo = field(
        default_factory=lambda: ComponentInfo("context/sentinel", "test", "deadbeef0000")
    )

    def assemble(self, events: Sequence[EventRecord]) -> AssembledContext:
        context = fold(events)
        sentinel = Message(role="user", content=SENTINEL)
        return AssembledContext(
            messages=[*context.messages, sentinel],
            header_fingerprint=context.header_fingerprint,
        )

    def should_compact(
        self, events: Sequence[EventRecord], messages: Sequence[Message], settings: Any
    ) -> bool:
        return DefaultContextPolicy().should_compact(events, messages, settings)


@dataclass(frozen=True)
class NoCompactionPolicy:
    info: ComponentInfo = field(
        default_factory=lambda: ComponentInfo("compaction/none", "test", "deadbeef0000")
    )

    def shadowed_range(self, events: Sequence[EventRecord], settings: Any) -> dict[str, int] | None:
        return None

    def summary_messages(
        self,
        events: Sequence[EventRecord],
        context: AssembledContext,
        rng: dict[str, int],
        settings: Any,
    ) -> list[Message] | None:
        return None

    def tokens_after(self, events: Sequence[EventRecord], rng: dict[str, int], summary: str) -> int:
        return 0


@dataclass(frozen=True)
class FakeSummaryPolicy:
    info: ComponentInfo = field(
        default_factory=lambda: ComponentInfo("compaction/fake-summary", "test", "deadbeef0000")
    )

    def shadowed_range(self, events: Sequence[EventRecord], settings: Any) -> dict[str, int] | None:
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
        settings: Any,
    ) -> list[Message] | None:
        return [Message(role="user", content="FAKE-SUMMARY")]

    def tokens_after(self, events: Sequence[EventRecord], rng: dict[str, int], summary: str) -> int:
        return 0


@dataclass(frozen=True)
class NotOverflowPolicy:
    info: ComponentInfo = field(
        default_factory=lambda: ComponentInfo("failure/never-overflow", "test", "deadbeef0000")
    )

    def is_overflow(self, failure: ProviderFailure) -> bool:
        return False


class RecordingProvider:
    def __init__(self, inner: FixtureProvider) -> None:
        self._inner = inner
        self.calls: list[list[Message]] = []

    async def generate(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        signal: asyncio.Event,
        on_delta: DeltaSink | None = None,
        on_reasoning: ReasoningSink | None = None,
    ) -> AssistantTurn | ProviderFailure:
        self.calls.append(list(messages))
        return await self._inner.generate(
            messages, tools, signal, on_delta=on_delta, on_reasoning=on_reasoning
        )


class OverflowProvider:
    async def generate(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        signal: asyncio.Event,
        on_delta: DeltaSink | None = None,
        on_reasoning: ReasoningSink | None = None,
    ) -> AssistantTurn | ProviderFailure:
        return ProviderFailure("PROVIDER_CONTEXT_OVERFLOW", "太大")


def _events(log) -> list[EventRecord]:
    return _events_at(log.path)


def _events_at(path: Path) -> list[EventRecord]:
    events = read_events(path)
    assert isinstance(events, list)
    return events


def _start_payload(events: list[EventRecord]) -> dict[str, Any]:
    start = next(event for event in events if event.type == "session/start")
    return start.payload


def _ids(payload: dict[str, Any]) -> list[str]:
    return [item["id"] for item in payload["components"]]


def test_session_start_records_component_manifest(tmp_path: Path) -> None:
    components = compose_components(
        SessionSettings(workspace=tmp_path, provider_name="mock", max_steps=2, approval="auto")
    )
    log, _ = asyncio.run(
        run_session_fixture(
            tmp_path,
            "s-components",
            FixtureProvider(entries=[{"content": "done", "finish_reason": "stop"}]),
            provider_name="mock",
            components=components,
        )
    )
    components = _start_payload(_events(log))["components"]
    assert [item["id"] for item in components] == [
        "provider/mock",
        "approval/auto",
        "context/default",
        "compaction/default",
        "failure/default",
    ]
    assert all(set(item) == {"id", "version", "config_hash"} for item in components)
    assert all(not item["id"].startswith("/") for item in components)


def test_fake_context_policy_changes_assembly_without_turn_loop_branch(tmp_path: Path) -> None:
    provider = RecordingProvider(
        FixtureProvider(entries=[{"content": "done", "finish_reason": "stop"}])
    )
    components = replace(DEFAULT_COMPONENTS, context=SentinelContextPolicy())
    log, _ = asyncio.run(
        run_session_fixture(tmp_path, "s-sentinel", provider, components=components)
    )

    assert _ids(_start_payload(_events(log)))[2] == "context/sentinel"
    assembled = next(e for e in _events(log) if e.type == "context/assembled")
    assert SENTINEL in [message["content"] for message in assembled.payload["messages"]]
    assert SENTINEL in [message.content for message in provider.calls[0]]


def test_fake_compaction_policy_disables_compaction(tmp_path: Path) -> None:
    provider = FixtureProvider(
        entries=[
            {
                "content": BIG_TEXT,
                "finish_reason": "tool_calls",
                "tool_calls": [{"id": "c1", "name": "read", "arguments": {"file_path": "a.md"}}],
            },
            {"content": "done", "finish_reason": "stop"},
        ]
    )
    components = replace(DEFAULT_COMPONENTS, compaction=NoCompactionPolicy())
    log, outcome = asyncio.run(
        run_session_fixture(
            tmp_path,
            "s-nocompact",
            provider,
            window=20000,
            reserve=100,
            components=components,
        )
    )

    assert outcome.stop_reason == "CONTEXT_WINDOW_EXCEEDED"
    assert not [e for e in _events(log) if e.type == "compaction/summary"]


def test_fake_failure_policy_disables_overflow_retry(tmp_path: Path) -> None:
    components = replace(DEFAULT_COMPONENTS, failure=NotOverflowPolicy())
    log, outcome = asyncio.run(
        run_session_fixture(
            tmp_path,
            "s-noretry",
            OverflowProvider(),
            max_steps=2,
            components=components,
        )
    )

    assert outcome.stop_reason == "PROVIDER_ERROR"
    assert len([e for e in _events(log) if e.type == "model/request"]) == 1


def test_fake_context_policy_applies_after_compaction(tmp_path: Path) -> None:
    provider = RecordingProvider(
        FixtureProvider(
            entries=[
                {
                    "content": BIG_TEXT,
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "read", "arguments": {"file_path": "a.md"}}
                    ],
                },
                {"content": "summary", "finish_reason": "stop"},
                {"content": "done", "finish_reason": "stop"},
            ]
        )
    )
    components = replace(DEFAULT_COMPONENTS, context=SentinelContextPolicy())
    log, outcome = asyncio.run(
        run_session_fixture(
            tmp_path,
            "s-sentinel-compaction",
            provider,
            window=30000,
            reserve=100,
            components=components,
        )
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    events = _events(log)
    assert [e for e in events if e.type == "compaction/summary"]
    assert len(provider.calls) == 3
    assert SENTINEL in [message.content for message in provider.calls[0]]
    assert SENTINEL in [message.content for message in provider.calls[2]]


class ScriptedProvider:
    def __init__(self, entries: list[Any]) -> None:
        self._entries = list(entries)
        self.calls: list[list[Message]] = []

    async def generate(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        signal: asyncio.Event,
        on_delta: DeltaSink | None = None,
        on_reasoning: ReasoningSink | None = None,
    ) -> AssistantTurn | ProviderFailure:
        self.calls.append(list(messages))
        entry = self._entries.pop(0)
        if isinstance(entry, ProviderFailure):
            return entry
        return AssistantTurn(
            content=entry["content"], tool_calls=(), finish_reason=entry["finish_reason"]
        )


def _two_turn_env(
    tmp_path: Path,
    entries: list[Any],
    components: SessionComponents,
) -> tuple[Any, Any, ScriptedProvider]:
    provider = ScriptedProvider(entries)
    log, env = build_session_env(
        tmp_path, "s-retry", provider, window=100000, components=components
    )
    return log, env, provider


async def _run_two_turns(env: Any) -> None:
    start_session(prompt="第一轮", entry=ENTRY_RUN, env=env)
    await run_turn(env=env, turn_id="t-1", first_step_index=1, cancel=asyncio.Event())
    await run_turn(env=env, turn_id="t-2", first_step_index=1, cancel=asyncio.Event())


def test_fake_context_policy_applies_on_overflow_retry(tmp_path: Path) -> None:
    components = replace(DEFAULT_COMPONENTS, context=SentinelContextPolicy())
    _log, env, provider = _two_turn_env(
        tmp_path,
        [
            {"content": BIG_TEXT, "finish_reason": "stop"},
            ProviderFailure("PROVIDER_CONTEXT_OVERFLOW", "太大"),
            {"content": "summary", "finish_reason": "stop"},
            {"content": "done", "finish_reason": "stop"},
        ],
        components,
    )

    asyncio.run(_run_two_turns(env))

    assert SENTINEL in [message.content for message in provider.calls[3]]


def test_fake_failure_policy_skips_retry_with_history(tmp_path: Path) -> None:
    components = replace(DEFAULT_COMPONENTS, failure=NotOverflowPolicy())
    log, env, provider = _two_turn_env(
        tmp_path,
        [
            {"content": BIG_TEXT, "finish_reason": "stop"},
            ProviderFailure("PROVIDER_CONTEXT_OVERFLOW", "太大"),
            {"content": "summary", "finish_reason": "stop"},
            {"content": "done", "finish_reason": "stop"},
        ],
        components,
    )

    asyncio.run(_run_two_turns(env))

    assert len(provider.calls) == 2
    assert not [e for e in _events(log) if e.type == "compaction/summary"]


def test_fake_compaction_policy_controls_summary_request(tmp_path: Path) -> None:
    provider = RecordingProvider(
        FixtureProvider(
            entries=[
                {
                    "content": BIG_TEXT,
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "read", "arguments": {"file_path": "a.md"}}
                    ],
                },
                {"content": "real-summary", "finish_reason": "stop"},
                {"content": "done", "finish_reason": "stop"},
            ]
        )
    )
    components = replace(DEFAULT_COMPONENTS, compaction=FakeSummaryPolicy())
    _, outcome = asyncio.run(
        run_session_fixture(
            tmp_path,
            "s-fake-summary",
            provider,
            window=30000,
            reserve=100,
            components=components,
        )
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    assert "FAKE-SUMMARY" in [message.content for message in provider.calls[1]]


def test_two_sessions_keep_their_own_components(tmp_path: Path) -> None:
    fake = replace(DEFAULT_COMPONENTS, context=SentinelContextPolicy())
    log_a, env_a = build_session_env(
        tmp_path,
        "s-a",
        FixtureProvider(
            entries=[
                {"content": "done", "finish_reason": "stop"},
                {"content": "done", "finish_reason": "stop"},
            ]
        ),
        components=fake,
    )

    async def run_both() -> None:
        start_session(prompt="任务", entry=ENTRY_RUN, env=env_a)
        await run_turn(env=env_a, turn_id="a-1", first_step_index=1, cancel=asyncio.Event())
        await run_session_fixture(
            tmp_path,
            "s-b",
            FixtureProvider(entries=[{"content": "done", "finish_reason": "stop"}]),
            components=DEFAULT_COMPONENTS,
        )
        await run_turn(env=env_a, turn_id="a-2", first_step_index=1, cancel=asyncio.Event())

    asyncio.run(run_both())

    log_b = next(path for path in tmp_path.glob("*.jsonl") if "s-b" in path.name)
    events_b = _events_at(log_b)
    assert _ids(_start_payload(_events(log_a)))[2] == "context/sentinel"
    a_messages = [
        message["content"]
        for event in _events(log_a)
        if event.type == "context/assembled"
        for message in event.payload["messages"]
    ]
    assert SENTINEL in a_messages
    assert _ids(_start_payload(events_b))[2] == "context/default"
    b_messages = [
        message["content"]
        for event in events_b
        if event.type == "context/assembled"
        for message in event.payload["messages"]
    ]
    assert SENTINEL not in b_messages
