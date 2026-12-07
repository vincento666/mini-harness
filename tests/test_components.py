"""seam ①/④：组件组合的清单、三个策略接缝与会话隔离。"""

from __future__ import annotations

import asyncio
import itertools
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import pytest

from mini_harness.components import (
    DEFAULT_COMPONENTS,
    ComponentInfo,
    DefaultContextPolicy,
    DefaultToolPolicy,
    NullMemoryStore,
    NullSkillCatalog,
    NullSubagentPolicy,
    SessionComponents,
    SubagentOutcome,
    SubagentRequest,
    bind_tool,
    compose_components,
)
from mini_harness.context.budget import shadowed_range
from mini_harness.events import EventRecord, read_events
from mini_harness.events.fold import AssembledContext, Message, fold
from mini_harness.loop import ENTRY_RUN, run_turn, start_session
from mini_harness.loop.settings import SessionSettings
from mini_harness.memory import FileMemoryStore, MemoryDocument, render_memory
from mini_harness.provider import FixtureProvider, ProviderFailure
from mini_harness.provider.contract import (
    AssistantTurn,
    DeltaSink,
    ReasoningSink,
    ToolDeltaSink,
    ToolSpec,
)
from mini_harness.skills import Skill, SkillDiscovery
from mini_harness.tools import ToolRegistry
from tool_harness import (
    build_session_env,
    full_registry,
    run_session_fixture,
    timed_registry,
    tool_call,
    turn_entry,
)

SENTINEL = "SENTINEL-组件接缝"
SENTINEL_MEMORY = "SENTINEL-记忆正文"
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
class SentinelMemoryStore:
    info: ComponentInfo = field(
        default_factory=lambda: ComponentInfo("memory/sentinel", "test", "deadbeef0000")
    )

    def _document(self, scope: str) -> MemoryDocument | None:
        if scope != "project":
            return None
        return MemoryDocument(
            scope=scope,
            path="MEMORY.md",
            content=SENTINEL_MEMORY,
            digest="sha256:0",
            bytes=len(SENTINEL_MEMORY.encode()),
            truncated=False,
        )

    def load(self, scope: str) -> MemoryDocument | None:
        return self._document(scope)

    def read(self, scope: str) -> str | None:
        return SENTINEL_MEMORY if scope == "project" else None

    def write(self, scope: str, content: str, *, enforce_budget: bool = True) -> None:
        raise AssertionError("本用例不写记忆")

    def display(self, scope: str) -> str:
        return scope


@dataclass(frozen=True)
class SentinelSkillCatalog:
    """清单与正文都由组件提供的假目录；用来证明轮循环不写死技能来源。"""

    info: ComponentInfo = field(
        default_factory=lambda: ComponentInfo("skill/sentinel", "test", "deadbeef0000")
    )

    def snapshot(self) -> SkillDiscovery:
        return SkillDiscovery(
            (Skill(name="sentinel", description="哨兵技能", rank=1, path=Path("/tmp/s.md")),), True
        )

    def get(self, name: str) -> str | None:
        return "哨兵正文" if name == "sentinel" else None

    def scoped(self, directories: Sequence[Path], source: str) -> SentinelSkillCatalog:
        return self


@dataclass(frozen=True)
class SentinelSubagentPolicy:
    info: ComponentInfo = field(
        default_factory=lambda: ComponentInfo("subagent/sentinel", "test", "deadbeef0000")
    )

    def allowed_presets(self) -> tuple[str, ...]:
        return ()

    async def spawn(
        self, request: SubagentRequest, parent: Any, *, parent_tool_call_id: str | None
    ) -> SubagentOutcome:
        return SubagentOutcome(status="ok", final_text="哨兵文本")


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
        on_tool_delta: ToolDeltaSink | None = None,
    ) -> AssistantTurn | ProviderFailure:
        self.calls.append(list(messages))
        return await self._inner.generate(
            messages,
            tools,
            signal,
            on_delta=on_delta,
            on_reasoning=on_reasoning,
            on_tool_delta=on_tool_delta,
        )


class OverflowProvider:
    async def generate(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        signal: asyncio.Event,
        on_delta: DeltaSink | None = None,
        on_reasoning: ReasoningSink | None = None,
        on_tool_delta: ToolDeltaSink | None = None,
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


def test_unbound_default_tool_policy_raises() -> None:
    with pytest.raises(RuntimeError, match="未绑定 registry"):
        DefaultToolPolicy().specs()


def test_default_components_use_an_empty_skill_catalog() -> None:
    catalog = DEFAULT_COMPONENTS.skill

    assert isinstance(catalog, NullSkillCatalog)
    assert catalog.info.id == "skill/none"
    assert catalog.snapshot().skills == ()
    assert catalog.snapshot().complete is True
    assert catalog.get("tdd") is None
    assert catalog.scoped((Path("/tmp/preset"),), "preset:x") is catalog


def test_default_components_use_a_null_subagent_policy() -> None:
    policy = DEFAULT_COMPONENTS.subagent

    assert isinstance(policy, NullSubagentPolicy)
    assert policy.info.id == "subagent/none"
    assert policy.allowed_presets() == ()

    outcome = asyncio.run(policy.spawn(SubagentRequest(task="x"), None, parent_tool_call_id=None))  # type: ignore[arg-type]
    assert outcome.status == "io_failed"
    assert "未装配子代理策略" in outcome.detail


def test_fake_subagent_policy_appears_in_the_manifest(tmp_path: Path) -> None:
    components = replace(DEFAULT_COMPONENTS, subagent=SentinelSubagentPolicy())
    log, _ = asyncio.run(
        run_session_fixture(
            tmp_path,
            "s-subagent-fake",
            FixtureProvider(entries=[{"content": "done", "finish_reason": "stop"}]),
            components=components,
        )
    )

    assert _ids(_start_payload(_events(log)))[-2] == "subagent/sentinel"


def test_session_start_records_component_manifest(tmp_path: Path) -> None:
    components = compose_components(
        SessionSettings(workspace=tmp_path, provider_name="mock", max_steps=2, approval="auto"),
        registry=ToolRegistry(),
        memory=FileMemoryStore(project=tmp_path / "MEMORY.md", user=tmp_path / "home/MEMORY.md"),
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
        "tool/default",
        "context/default",
        "compaction/default",
        "failure/default",
        "memory/file",
        "skill/none",
        "subagent/none",
        "runner/win32" if sys.platform == "win32" else "runner/posix",
    ]
    assert len(components) == 10
    assert all(set(item) == {"id", "version", "config_hash"} for item in components)
    assert all(not item["id"].startswith("/") for item in components)


def test_fake_memory_store_changes_injection(tmp_path: Path) -> None:
    provider = RecordingProvider(
        FixtureProvider(entries=[{"content": "done", "finish_reason": "stop"}])
    )
    components = replace(DEFAULT_COMPONENTS, memory=SentinelMemoryStore())
    log, _ = asyncio.run(
        run_session_fixture(tmp_path, "s-memory-fake", provider, components=components)
    )

    events = _events(log)
    loaded = [event for event in events if event.type == "memory/loaded"]
    assert [event.payload["scope"] for event in loaded] == ["project"]
    document = SentinelMemoryStore()._document("project")
    assert document is not None
    expected = render_memory(document)
    assert loaded[0].payload["content"] == expected
    assert _ids(_start_payload(events))[-4] == "memory/sentinel"
    assert any(SENTINEL_MEMORY in message.content for message in provider.calls[0])


def test_fake_skill_catalog_appears_in_the_manifest(tmp_path: Path) -> None:
    components = replace(DEFAULT_COMPONENTS, skill=SentinelSkillCatalog())
    log, _ = asyncio.run(
        run_session_fixture(
            tmp_path,
            "s-skill-fake",
            FixtureProvider(entries=[{"content": "done", "finish_reason": "stop"}]),
            components=components,
        )
    )

    assert _ids(_start_payload(_events(log)))[-3] == "skill/sentinel"
    assert _ids(_start_payload(_events(log)))[-2] == "subagent/none"


def test_default_components_use_unavailable_memory_store() -> None:
    store = DEFAULT_COMPONENTS.memory
    assert isinstance(store, NullMemoryStore)
    assert store.info.id == "memory/none"
    assert store.load("project") is None
    assert store.read("user") is None
    with pytest.raises(OSError):
        store.write("project", "- x\n")


def test_fake_context_policy_changes_assembly_without_turn_loop_branch(tmp_path: Path) -> None:
    provider = RecordingProvider(
        FixtureProvider(entries=[{"content": "done", "finish_reason": "stop"}])
    )
    components = replace(DEFAULT_COMPONENTS, context=SentinelContextPolicy())
    log, _ = asyncio.run(
        run_session_fixture(tmp_path, "s-sentinel", provider, components=components)
    )

    assert _ids(_start_payload(_events(log)))[3] == "context/sentinel"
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


@dataclass(frozen=True)
class HidingToolPolicy:
    registry: ToolRegistry | None = None
    info: ComponentInfo = field(
        default_factory=lambda: ComponentInfo("tool/hide-bash", "test", "deadbeef0000")
    )
    hidden: str = "bash"

    def bind(self, registry: ToolRegistry) -> HidingToolPolicy:
        return replace(self, registry=registry)

    def _registry(self) -> ToolRegistry:
        assert self.registry is not None
        return self.registry

    def specs(self) -> list[ToolSpec]:
        return [spec for spec in self._registry().specs() if spec.name != self.hidden]

    def lookup(self, name: str) -> Any:
        return None if name == self.hidden else self._registry().lookup(name)

    def concurrency(self, definition: Any) -> Any:
        return definition.concurrency or ("exclusive" if definition.mutates else "parallel")

    @property
    def max_parallel(self) -> int:
        return 8


@dataclass(frozen=True)
class SerialToolPolicy:
    registry: ToolRegistry | None = None
    info: ComponentInfo = field(
        default_factory=lambda: ComponentInfo("tool/serial", "test", "deadbeef0000")
    )

    def bind(self, registry: ToolRegistry) -> SerialToolPolicy:
        return replace(self, registry=registry)

    def specs(self) -> list[ToolSpec]:
        assert self.registry is not None
        return self.registry.specs()

    def lookup(self, name: str) -> Any:
        assert self.registry is not None
        return self.registry.lookup(name)

    def concurrency(self, definition: Any) -> Any:
        return "exclusive"

    @property
    def max_parallel(self) -> int:
        return 8


@dataclass(frozen=True)
class RelaxedToolPolicy:
    registry: ToolRegistry | None = None
    info: ComponentInfo = field(
        default_factory=lambda: ComponentInfo("tool/relaxed", "test", "deadbeef0000")
    )

    def bind(self, registry: ToolRegistry) -> RelaxedToolPolicy:
        return replace(self, registry=registry)

    def specs(self) -> list[ToolSpec]:
        assert self.registry is not None
        return self.registry.specs()

    def lookup(self, name: str) -> Any:
        assert self.registry is not None
        return self.registry.lookup(name)

    def concurrency(self, definition: Any) -> Any:
        return "parallel"

    @property
    def max_parallel(self) -> int:
        return 0


class RecordingToolsProvider:
    def __init__(self, inner: FixtureProvider) -> None:
        self._inner = inner
        self.tools: list[list[str]] = []

    async def generate(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        signal: asyncio.Event,
        on_delta: DeltaSink | None = None,
        on_reasoning: ReasoningSink | None = None,
        on_tool_delta: ToolDeltaSink | None = None,
    ) -> AssistantTurn | ProviderFailure:
        self.tools.append([spec.name for spec in tools])
        return await self._inner.generate(
            messages,
            tools,
            signal,
            on_delta=on_delta,
            on_reasoning=on_reasoning,
            on_tool_delta=on_tool_delta,
        )


def _overlaps(intervals: list[tuple[str, float, float]]) -> bool:
    ordered = sorted(intervals, key=lambda item: item[1])
    return any(
        later_start < earlier_end
        for (_, _, earlier_end), (_, later_start, _) in itertools.pairwise(ordered)
    )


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
        on_tool_delta: ToolDeltaSink | None = None,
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


def test_fake_tool_policy_hides_surface_and_dispatch(tmp_path: Path) -> None:
    registry = full_registry()
    provider = RecordingToolsProvider(
        FixtureProvider(
            entries=[
                turn_entry(tool_call("bash", "c1", command="echo hi")),
                {"content": "done", "finish_reason": "stop"},
            ]
        )
    )
    components = bind_tool(replace(DEFAULT_COMPONENTS, tool=HidingToolPolicy()), registry)
    log, _ = asyncio.run(
        run_session_fixture(
            tmp_path,
            "s-hide",
            provider,
            max_steps=2,
            registry=registry,
            components=components,
        )
    )

    events = _events(log)
    assert "bash" not in _start_payload(events)["tools"]
    requests = [event.payload["tools"] for event in events if event.type == "model/request"]
    assert requests and all("bash" not in names for names in requests)
    assert all("bash" not in names for names in provider.tools)
    outcomes = [event.payload["outcome"] for event in events if event.type == "tool/result"]
    assert outcomes == ["UNKNOWN_TOOL"]


def test_fake_tool_policy_serializes_parallel_calls(tmp_path: Path) -> None:
    observed: list[tuple[str, float, float]] = []
    registry = timed_registry(observed)
    components = bind_tool(replace(DEFAULT_COMPONENTS, tool=SerialToolPolicy()), registry)
    provider = FixtureProvider(
        entries=[
            turn_entry(
                tool_call("read", "c1", file_path="a.md"),
                tool_call("read", "c2", file_path="b.md"),
            ),
            {"content": "done", "finish_reason": "stop"},
        ]
    )
    asyncio.run(
        run_session_fixture(
            tmp_path,
            "s-serial",
            provider,
            max_steps=2,
            registry=registry,
            components=components,
        )
    )

    assert len(observed) == 2
    assert not _overlaps(observed)


def test_tool_policy_cannot_relax_kernel_bounds(tmp_path: Path) -> None:
    writes: list[tuple[str, float, float]] = []
    write_registry = timed_registry(writes)
    components = bind_tool(replace(DEFAULT_COMPONENTS, tool=RelaxedToolPolicy()), write_registry)
    provider = FixtureProvider(
        entries=[
            turn_entry(
                tool_call("write", "c1", file_path="a.md", content="a"),
                tool_call("write", "c2", file_path="b.md", content="b"),
            ),
            {"content": "done", "finish_reason": "stop"},
        ]
    )
    asyncio.run(
        run_session_fixture(
            tmp_path,
            "s-relaxed-write",
            provider,
            max_steps=2,
            registry=write_registry,
            components=components,
        )
    )
    assert len(writes) == 2
    assert not _overlaps(writes)

    # max_parallel=0 被夹到 1：批次不死锁，两个调用都跑完。
    reads: list[tuple[str, float, float]] = []
    read_registry = timed_registry(reads)
    read_components = bind_tool(
        replace(DEFAULT_COMPONENTS, tool=RelaxedToolPolicy()), read_registry
    )
    read_provider = FixtureProvider(
        entries=[
            turn_entry(
                tool_call("glob", "c1", pattern="*.md"),
                tool_call("glob", "c2", pattern="*.txt"),
            ),
            {"content": "done", "finish_reason": "stop"},
        ]
    )
    asyncio.run(
        run_session_fixture(
            tmp_path,
            "s-relaxed-read",
            read_provider,
            max_steps=2,
            registry=read_registry,
            components=read_components,
        )
    )
    assert len(reads) == 2
    assert not _overlaps(reads)


def test_two_sessions_keep_their_own_tool_policy(tmp_path: Path) -> None:
    registry = full_registry()
    fake = bind_tool(replace(DEFAULT_COMPONENTS, tool=HidingToolPolicy()), registry)
    entries: list[Any] = [
        turn_entry(tool_call("bash", "c1", command="echo hi")),
        {"content": "done", "finish_reason": "stop"},
        turn_entry(tool_call("bash", "c2", command="echo hi")),
        {"content": "done", "finish_reason": "stop"},
    ]
    log_a, env_a = build_session_env(
        tmp_path,
        "s-tool-a",
        FixtureProvider(entries=entries),
        max_steps=2,
        registry=registry,
        components=fake,
    )

    async def run_both() -> None:
        start_session(prompt="A", entry=ENTRY_RUN, env=env_a)
        await run_turn(env=env_a, turn_id="a-1", first_step_index=1, cancel=asyncio.Event())
        await run_session_fixture(
            tmp_path,
            "s-tool-b",
            FixtureProvider(entries=[{"content": "done", "finish_reason": "stop"}]),
            registry=registry,
            components=DEFAULT_COMPONENTS,
        )
        await run_turn(env=env_a, turn_id="a-2", first_step_index=1, cancel=asyncio.Event())

    asyncio.run(run_both())

    events_a = _events(log_a)
    assert "bash" not in _start_payload(events_a)["tools"]
    assert [event.payload["outcome"] for event in events_a if event.type == "tool/result"] == [
        "UNKNOWN_TOOL",
        "UNKNOWN_TOOL",
    ]
    log_b = next(path for path in tmp_path.glob("*.jsonl") if "s-tool-b" in path.name)
    assert "bash" in _start_payload(_events_at(log_b))["tools"]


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
    assert _ids(_start_payload(_events(log_a)))[3] == "context/sentinel"
    a_messages = [
        message["content"]
        for event in _events(log_a)
        if event.type == "context/assembled"
        for message in event.payload["messages"]
    ]
    assert SENTINEL in a_messages
    assert _ids(_start_payload(events_b))[3] == "context/default"
    b_messages = [
        message["content"]
        for event in events_b
        if event.type == "context/assembled"
        for message in event.payload["messages"]
    ]
    assert SENTINEL not in b_messages
