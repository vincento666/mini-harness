"""seam ⑤：Provider 契约与 mock Provider。"""

from __future__ import annotations

import asyncio
import inspect
import json
from pathlib import Path

from mini_harness.provider import (
    AssistantTurn,
    FixtureLoadFailure,
    FixtureProvider,
    ProviderFailure,
    load_fixture_provider,
)
from paths import HELLO_SCENARIO


async def test_mock_provider_exposes_only_generate_with_optional_delta_sink() -> None:
    provider = load_fixture_provider(HELLO_SCENARIO)

    methods = [
        name
        for name in dir(provider)
        if not name.startswith("_") and callable(getattr(provider, name))
    ]
    assert methods == ["generate"]
    assert list(inspect.signature(provider.generate).parameters) == [
        "messages",
        "tools",
        "signal",
        "on_delta",
        "on_reasoning",
        "on_tool_delta",
    ]


async def test_generate_without_a_sink_is_unchanged() -> None:
    provider = FixtureProvider(entries=[{"content": "ok", "finish_reason": "stop"}])

    turn = await provider.generate([], [], asyncio.Event(), on_delta=None)

    assert isinstance(turn, AssistantTurn)
    assert turn.content == "ok"


async def test_mock_emits_fixture_deltas() -> None:
    seen: list[str] = []

    async def sink(text: str) -> None:
        seen.append(text)

    provider = FixtureProvider(
        entries=[
            {
                "content": "你好",
                "deltas": ["你", "好"],
                "finish_reason": "stop",
            }
        ]
    )

    turn = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert seen == ["你", "好"]
    assert turn.content == "你好"


async def test_a_fixture_without_deltas_emits_nothing() -> None:
    seen: list[str] = []

    async def sink(text: str) -> None:
        seen.append(text)

    provider = FixtureProvider(entries=[{"content": "旧 fixture", "finish_reason": "stop"}])

    turn = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert turn.content == "旧 fixture"
    assert seen == []


async def test_a_non_string_delta_is_a_schema_failure() -> None:
    async def sink(text: str) -> None:
        raise AssertionError("不会走到这里")

    provider = FixtureProvider(
        entries=[{"content": "x", "deltas": ["ok", 3], "finish_reason": "stop"}]
    )

    outcome = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_SCHEMA_INVALID"


async def test_generate_returns_an_assistant_turn() -> None:
    provider = load_fixture_provider(HELLO_SCENARIO)

    turn = await provider.generate([], [], asyncio.Event())

    assert isinstance(turn, AssistantTurn)
    assert turn.content == "hello from fixture"
    assert turn.finish_reason == "stop"
    assert turn.tool_calls == []


async def test_generate_replays_the_fixture_entries_in_order() -> None:
    provider = FixtureProvider(
        entries=[
            {
                "content": "first",
                "finish_reason": "tool_calls",
                "tool_calls": [{"id": "c1", "name": "read"}],
            },
            {"content": "second", "finish_reason": "stop"},
            {"content": "third", "finish_reason": "stop"},
        ]
    )

    contents = [(await provider.generate([], [], asyncio.Event())).content for _ in range(3)]

    assert contents == ["first", "second", "third"]


async def test_exhausted_fixture_is_a_provider_exhausted_failure() -> None:
    provider = FixtureProvider(entries=[{"content": "only", "finish_reason": "stop"}])
    await provider.generate([], [], asyncio.Event())

    outcome = await provider.generate([], [], asyncio.Event())

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_EXHAUSTED"


async def test_fixture_entry_missing_finish_reason_is_a_schema_failure() -> None:
    provider = FixtureProvider(entries=[{"content": "no finish reason"}])

    outcome = await provider.generate([], [], asyncio.Event())

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_SCHEMA_INVALID"


async def test_mock_emits_fixture_tool_deltas_in_order() -> None:
    seen: list[tuple[str, int, str, str, str]] = []

    async def sink(step_id: str, index: int, call_id: str, name: str, fragment: str) -> None:
        seen.append((step_id, index, call_id, name, fragment))

    provider = FixtureProvider(
        entries=[
            {
                "content": "",
                "finish_reason": "tool_calls",
                "tool_calls": [{"id": "c1", "name": "bash", "arguments": {"command": "ls"}}],
                "tool_deltas": [
                    {"index": 0, "arguments": '{"comm'},
                    {"index": 0, "name": "", "arguments": 'and": "ls"}'},
                ],
            }
        ]
    )

    turn = await provider.generate([], [], asyncio.Event(), on_tool_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert seen == [
        ("", 0, "c1", "bash", '{"comm'),
        ("", 0, "c1", "", 'and": "ls"}'),
    ]
    assert turn.tool_calls[0].arguments == {"command": "ls"}


async def test_a_fixture_without_tool_deltas_emits_none() -> None:
    seen: list[object] = []

    async def sink(step_id: str, index: int, call_id: str, name: str, fragment: str) -> None:
        seen.append((step_id, index, call_id, name, fragment))

    provider = FixtureProvider(
        entries=[
            {
                "content": "",
                "finish_reason": "tool_calls",
                "tool_calls": [{"id": "c1", "name": "bash", "arguments": {"command": "ls"}}],
            }
        ]
    )

    turn = await provider.generate([], [], asyncio.Event(), on_tool_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert seen == []


async def test_a_bad_tool_delta_shape_is_a_schema_failure() -> None:
    async def sink(step_id: str, index: int, call_id: str, name: str, fragment: str) -> None:
        raise AssertionError("不会走到这里")

    provider = FixtureProvider(
        entries=[
            {
                "content": "",
                "finish_reason": "tool_calls",
                "tool_calls": [{"id": "c1", "name": "bash"}],
                "tool_deltas": [{"index": 9, "arguments": "{}"}],
            }
        ]
    )

    outcome = await provider.generate([], [], asyncio.Event(), on_tool_delta=sink)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_SCHEMA_INVALID"


def _bad_tool_deltas_entry(tool_deltas: object) -> dict[str, object]:
    return {
        "content": "",
        "finish_reason": "tool_calls",
        "tool_calls": [{"id": "c1", "name": "bash", "arguments": {"command": "ls"}}],
        "tool_deltas": tool_deltas,
    }


def test_a_fixture_with_tool_deltas_but_no_calls_is_invalid(tmp_path: Path) -> None:
    path = tmp_path / "orphan-tool-deltas.json"
    path.write_text(
        json.dumps(
            [
                {
                    "content": "",
                    "finish_reason": "tool_calls",
                    "tool_deltas": [{"index": 0, "arguments": "{}"}],
                }
            ]
        ),
        encoding="utf-8",
    )

    outcome = load_fixture_provider(path)

    assert isinstance(outcome, FixtureLoadFailure)
    assert "tool_deltas" in outcome.detail


def test_a_fixture_tool_delta_missing_arguments_is_invalid(tmp_path: Path) -> None:
    path = tmp_path / "missing-arguments.json"
    path.write_text(json.dumps([_bad_tool_deltas_entry([{"index": 0}])]), encoding="utf-8")

    outcome = load_fixture_provider(path)

    assert isinstance(outcome, FixtureLoadFailure)
    assert "tool_deltas" in outcome.detail


def test_a_fixture_tool_delta_with_bad_index_is_invalid(tmp_path: Path) -> None:
    path = tmp_path / "bad-index.json"
    path.write_text(
        json.dumps([_bad_tool_deltas_entry([{"index": "0", "arguments": "{}"}])]),
        encoding="utf-8",
    )

    outcome = load_fixture_provider(path)

    assert isinstance(outcome, FixtureLoadFailure)
    assert "tool_deltas" in outcome.detail


def test_a_fixture_tool_delta_with_bad_id_is_invalid(tmp_path: Path) -> None:
    path = tmp_path / "bad-id.json"
    path.write_text(
        json.dumps([_bad_tool_deltas_entry([{"index": 0, "arguments": "{}", "id": 3}])]),
        encoding="utf-8",
    )

    outcome = load_fixture_provider(path)

    assert isinstance(outcome, FixtureLoadFailure)
    assert "tool_deltas" in outcome.detail


def test_a_fixture_with_non_string_deltas_is_invalid(tmp_path: Path) -> None:
    path = tmp_path / "bad-deltas.json"
    path.write_text(
        json.dumps([{"content": "x", "finish_reason": "stop", "deltas": 7}]),
        encoding="utf-8",
    )

    outcome = load_fixture_provider(path)

    assert isinstance(outcome, FixtureLoadFailure)
    assert "deltas" in outcome.detail
