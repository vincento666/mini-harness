"""seam ①：会话层统一增量流（session-stream）。"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from mini_harness.events import read_events
from mini_harness.events.record import EventRecord
from mini_harness.events.writer import LogWriteFailure
from mini_harness.loop import run_turn
from mini_harness.provider import AssistantTurn, FixtureProvider, ProviderFailure
from mini_harness.session.stream import (
    ChunkProducer,
    SessionStream,
    StreamChunk,
)
from mini_harness.tools import ToolRegistry
from tool_harness import build_session_env, run_session_fixture


async def _collect(stream: SessionStream) -> list[StreamChunk]:
    received: list[StreamChunk] = []

    async def consumer(chunk: StreamChunk) -> None:
        received.append(chunk)

    stream.add_consumer(consumer)
    return received


def _shape(chunks: list[StreamChunk]) -> list[tuple[str, int]]:
    """(type, block_index)：块号配对与顺序只看这两列。"""
    return [(chunk.type, chunk.block_index) for chunk in chunks]


async def test_reasoning_then_text_then_tool_blocks_pair_up() -> None:
    stream = SessionStream()
    received = await _collect(stream)
    producer = ChunkProducer(stream, "t1")

    await producer.reasoning(0, "想")
    await producer.text("答")
    await producer.tool(0, "c1", "read", '{"file_path"')
    await producer.close()

    assert _shape(received) == [
        ("block-start", 0),
        ("reasoning-delta", 0),
        ("block-end", 0),
        ("block-start", 1),
        ("text-delta", 1),
        ("block-end", 1),
        ("block-start", 2),
        ("tool-call-delta", 2),
        ("block-end", 2),
    ]
    assert received[0].kind == "reasoning"
    assert received[3].kind == "text"
    assert received[6].kind == "tool-call"
    assert received[6].call_id == "c1"
    assert received[6].name == "read"
    assert received[7].index == 0
    assert received[7].fragment == '{"file_path"'
    # 思考的兼容序号沿用 provider 给的 index；正文用每步本地计数。
    assert received[1].legacy_index == 0
    assert received[4].legacy_index == 0


async def test_block_index_restarts_per_step() -> None:
    stream = SessionStream()
    received = await _collect(stream)

    first = ChunkProducer(stream, "t1")
    await first.text("一")
    await first.close()
    second = ChunkProducer(stream, "t2")
    await second.text("二")
    await second.close()

    assert [(chunk.step_id, chunk.block_index) for chunk in received] == [
        ("t1", 0),
        ("t1", 0),
        ("t1", 0),
        ("t2", 0),
        ("t2", 0),
        ("t2", 0),
    ]


async def test_text_legacy_index_counts_non_empty_deltas_per_step() -> None:
    stream = SessionStream()
    received = await _collect(stream)
    producer = ChunkProducer(stream, "t1")

    await producer.text("a")
    await producer.text("")
    await producer.text("b")
    await producer.text("c")
    await producer.close()

    deltas = [chunk for chunk in received if chunk.type == "text-delta"]
    assert [chunk.legacy_index for chunk in deltas] == [0, 1, 2]


async def test_empty_text_and_reasoning_open_no_block_and_send_no_chunk() -> None:
    stream = SessionStream()
    received = await _collect(stream)
    producer = ChunkProducer(stream, "t1")

    await producer.text("")
    await producer.reasoning(0, "")
    await producer.close()

    assert received == []


async def test_empty_tool_fragment_still_sends_once_block_is_open() -> None:
    stream = SessionStream()
    received = await _collect(stream)
    producer = ChunkProducer(stream, "t1")

    await producer.tool(0, "c1", "read", "")
    await producer.tool(0, "c1", "read", "")
    await producer.close()

    assert _shape(received) == [
        ("block-start", 0),
        ("tool-call-delta", 0),
        ("tool-call-delta", 0),
        ("block-end", 0),
    ]
    assert [chunk.fragment for chunk in received[1:3]] == ["", ""]


async def test_two_tool_indexes_stay_open_until_close() -> None:
    stream = SessionStream()
    received = await _collect(stream)
    producer = ChunkProducer(stream, "t1")

    await producer.tool(0, "c0", "read", "a")
    await producer.tool(1, "c1", "write", "b")
    await producer.tool(0, "c0", "read", "c")
    await producer.close()

    assert _shape(received) == [
        ("block-start", 0),
        ("tool-call-delta", 0),
        ("block-start", 1),
        ("tool-call-delta", 1),
        ("tool-call-delta", 0),
        ("block-end", 0),
        ("block-end", 1),
    ]
    assert [received[1].index, received[3].index, received[4].index] == [0, 1, 0]
    assert [chunk.block_index for chunk in received if chunk.type == "tool-call-delta"] == [
        0,
        1,
        0,
    ]


async def test_close_is_idempotent() -> None:
    stream = SessionStream()
    received = await _collect(stream)
    producer = ChunkProducer(stream, "t1")

    await producer.text("答")
    await producer.close()
    await producer.close()

    assert _shape(received) == [
        ("block-start", 0),
        ("text-delta", 0),
        ("block-end", 0),
    ]


def test_payload_key_sets_are_fixed_per_type() -> None:
    assert StreamChunk("block-start", "t1", 0, kind="text").payload() == {
        "type": "block-start",
        "step_id": "t1",
        "block_index": 0,
        "kind": "text",
    }
    assert StreamChunk(
        "block-start", "t1", 2, kind="tool-call", call_id="c1", name="read"
    ).payload() == {
        "type": "block-start",
        "step_id": "t1",
        "block_index": 2,
        "kind": "tool-call",
        "call_id": "c1",
        "name": "read",
    }
    assert StreamChunk("text-delta", "t1", 1, text="答").payload() == {
        "type": "text-delta",
        "step_id": "t1",
        "block_index": 1,
        "text": "答",
    }
    assert StreamChunk("reasoning-delta", "t1", 0, text="想").payload() == {
        "type": "reasoning-delta",
        "step_id": "t1",
        "block_index": 0,
        "text": "想",
    }
    assert StreamChunk(
        "tool-call-delta", "t1", 2, index=0, call_id="c1", name="read", fragment="x"
    ).payload() == {
        "type": "tool-call-delta",
        "step_id": "t1",
        "block_index": 2,
        "index": 0,
        "call_id": "c1",
        "name": "read",
        "fragment": "x",
    }
    assert StreamChunk("block-end", "t1", 2).payload() == {
        "type": "block-end",
        "step_id": "t1",
        "block_index": 2,
    }


async def test_each_subscriber_sees_the_same_chunks() -> None:
    stream = SessionStream()
    first = stream.subscribe()
    second = stream.subscribe()
    producer = ChunkProducer(stream, "t1")

    await producer.text("答")
    await producer.close()

    def drain(queue: asyncio.Queue[StreamChunk]) -> list[str]:
        return [queue.get_nowait().type for _ in range(queue.qsize())]

    assert drain(first) == ["block-start", "text-delta", "block-end"]
    assert drain(second) == ["block-start", "text-delta", "block-end"]


async def test_full_queue_drops_oldest_without_raising() -> None:
    stream = SessionStream()
    queue = stream.subscribe()
    producer = ChunkProducer(stream, "t1")

    # 一条文本块 + 300 个非空片段：队列上限 256，最旧的被丢掉，不抛、不阻塞。
    await producer.text("start")
    for _ in range(300):
        await producer.text("x")

    assert queue.qsize() == 256
    assert queue.full()
    kept = [queue.get_nowait() for _ in range(queue.qsize())]
    assert kept[-1].text == "x"
    # 队列里剩下的仍是同一块的片段：丢帧只截断，不换块。
    assert all(chunk.block_index == 0 for chunk in kept)


class _SinkSpyProvider:
    """记录步循环交来的三条 sink；按 reasoning → tool → text 的顺序各发一段。"""

    def __init__(self, *, fail: bool = False, cancel: bool = False) -> None:
        self.sinks: tuple[object, object, object] = (None, None, None)
        self._fail = fail
        self._cancel = cancel

    async def generate(
        self,
        messages: object,
        tools: object,
        signal: asyncio.Event,
        on_delta: object = None,
        on_reasoning: object = None,
        on_tool_delta: object = None,
    ) -> AssistantTurn | ProviderFailure:
        self.sinks = (on_delta, on_reasoning, on_tool_delta)
        if callable(on_reasoning):
            await on_reasoning("", 0, "想")
        if callable(on_tool_delta):
            await on_tool_delta("", 0, "c1", "read", "{")
        if callable(on_delta):
            await on_delta("答")
        if self._fail:
            return ProviderFailure("PROVIDER_ERROR", "上游挂了")
        if self._cancel:
            signal.set()
        return AssistantTurn(content="答", finish_reason="stop")


async def test_step_loop_installs_three_sinks_only_when_stream_is_set(tmp_path: Path) -> None:
    provider = _SinkSpyProvider()
    _log, env = build_session_env(tmp_path, "s-no-stream", provider)

    await run_turn(env=env, turn_id="s1", first_step_index=1, cancel=asyncio.Event())

    assert provider.sinks == (None, None, None)


async def test_step_loop_turns_provider_sinks_into_chunks(tmp_path: Path) -> None:
    stream = SessionStream()
    received = await _collect(stream)
    provider = _SinkSpyProvider()

    _log, env = build_session_env(tmp_path, "s-stream-on", provider, stream=stream)
    await run_turn(env=env, turn_id="s1", first_step_index=1, cancel=asyncio.Event())

    assert provider.sinks[0] is not None
    assert provider.sinks[1] is not None
    assert provider.sinks[2] is not None
    assert _shape(received) == [
        ("block-start", 0),
        ("reasoning-delta", 0),
        ("block-end", 0),
        ("block-start", 1),
        ("tool-call-delta", 1),
        ("block-start", 2),
        ("text-delta", 2),
        ("block-end", 1),
        ("block-end", 2),
    ]
    assert [chunk.step_id for chunk in received] == ["t1"] * len(received)


async def test_stream_without_consumers_still_records_durable_streamed_facts(
    tmp_path: Path,
) -> None:
    log, _outcome = await run_session_fixture(
        tmp_path,
        "s-headless-stream",
        FixtureProvider(entries=[{"content": "答", "finish_reason": "stop", "deltas": ["答"]}]),
        registry=ToolRegistry(),
        stream=SessionStream(),
    )
    response = next(record for record in read_events(log.path) if record.type == "model/response")

    assert response.payload["streamed"] is True
    assert response.payload["first_token_ms"] is not None


async def test_empty_text_delta_produces_no_chunk_and_stays_unstreamed(tmp_path: Path) -> None:
    stream = SessionStream()
    received = await _collect(stream)
    log, _outcome = await run_session_fixture(
        tmp_path,
        "s-empty-delta",
        FixtureProvider(entries=[{"content": "答", "finish_reason": "stop", "deltas": [""]}]),
        registry=ToolRegistry(),
        stream=stream,
    )
    response = next(record for record in read_events(log.path) if record.type == "model/response")

    assert received == []
    assert response.payload["streamed"] is False
    assert response.payload["first_token_ms"] is None


async def test_provider_failure_closes_the_open_block(tmp_path: Path) -> None:
    stream = SessionStream()
    received = await _collect(stream)

    _log, env = build_session_env(
        tmp_path, "s-stream-fail", _SinkSpyProvider(fail=True), stream=stream
    )
    await run_turn(env=env, turn_id="s1", first_step_index=1, cancel=asyncio.Event())

    assert _shape(received) == [
        ("block-start", 0),
        ("reasoning-delta", 0),
        ("block-end", 0),
        ("block-start", 1),
        ("tool-call-delta", 1),
        ("block-start", 2),
        ("text-delta", 2),
        ("block-end", 1),
        ("block-end", 2),
    ]


async def test_producer_emitted_tracks_any_chunk_including_tool_fragments() -> None:
    stream = SessionStream()
    producer = ChunkProducer(stream, "t1")

    assert producer.emitted is False
    await producer.text("")
    assert producer.emitted is False
    await producer.tool(0, "c1", "read", "")
    assert producer.emitted is True


async def test_durable_sink_runs_before_consumers_and_queues() -> None:
    order: list[str] = []
    payloads: list[dict[str, object]] = []

    def sink(chunk: StreamChunk) -> EventRecord:
        order.append("durable")
        payloads.append(chunk.payload())
        return EventRecord(
            schema_version=2,
            type="assistant/chunk",
            session_id="s",
            seq=len(payloads) - 1,
            ts="t",
            payload=chunk.payload(),
        )

    stream = SessionStream(durable=sink)
    queue = stream.subscribe()

    async def consumer(chunk: StreamChunk) -> None:
        order.append("consumer")

    stream.add_consumer(consumer)
    producer = ChunkProducer(stream, "t1")
    await producer.text("答")

    assert order == ["durable", "consumer", "durable", "consumer"]
    assert payloads[0] == {"type": "block-start", "step_id": "t1", "block_index": 0, "kind": "text"}
    assert payloads[1]["text"] == "答"
    assert queue.get_nowait().type == "block-start"


async def test_durable_failure_stops_writing_but_keeps_streaming() -> None:
    calls: list[StreamChunk] = []
    failure = LogWriteFailure(path=Path("x.jsonl"), detail="磁盘满了")

    def sink(chunk: StreamChunk) -> LogWriteFailure:
        calls.append(chunk)
        return failure

    stream = SessionStream(durable=sink)
    received = await _collect(stream)
    producer = ChunkProducer(stream, "t1")

    await producer.text("一")
    await producer.text("二")
    await producer.close()

    assert stream.write_failure is failure
    assert len(calls) == 1
    assert [chunk.type for chunk in received] == [
        "block-start",
        "text-delta",
        "text-delta",
        "block-end",
    ]


async def test_step_loop_stops_when_chunk_append_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """chunk 追加失败是步的结果：不写成功 response，轮以 LOG_WRITE_FAILED 收尾。"""
    stream = SessionStream()
    log, env = build_session_env(tmp_path, "s-chunk-write-fail", _SinkSpyProvider(), stream=stream)
    stream.attach_durable(lambda chunk: log.append("assistant/chunk", chunk.payload()))
    real_append = log.append

    def failing_append(event_type: str, payload: dict[str, object]) -> object:
        if event_type == "assistant/chunk":
            return LogWriteFailure(path=log.path, detail="磁盘满了")
        return real_append(event_type, payload)

    monkeypatch.setattr(log, "append", failing_append)

    outcome = await run_turn(env=env, turn_id="s1", first_step_index=1, cancel=asyncio.Event())

    assert outcome.failure_code == "LOG_WRITE_FAILED"
    types = [record.type for record in read_events(log.path)]
    assert "assistant/chunk" not in types
    assert "model/response" not in types


async def test_cancel_after_streaming_closes_the_open_block_without_fake_delta(
    tmp_path: Path,
) -> None:
    stream = SessionStream()
    received = await _collect(stream)

    _log, env = build_session_env(
        tmp_path, "s-stream-cancel", _SinkSpyProvider(cancel=True), stream=stream
    )
    await run_turn(env=env, turn_id="s1", first_step_index=1, cancel=asyncio.Event())

    types = [chunk.type for chunk in received]
    assert types[-1] == "block-end"
    assert types.count("block-end") == 3
    # 取消没有补任何 provider 没发过的文本。
    assert [chunk.text for chunk in received if chunk.type == "text-delta"] == ["答"]
    assert [chunk.text for chunk in received if chunk.type == "reasoning-delta"] == ["想"]
