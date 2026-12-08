"""seam ①：会话层统一增量流（session-stream）。"""

from __future__ import annotations

import asyncio

from mini_harness.session.stream import (
    ChunkProducer,
    SessionStream,
    StreamChunk,
)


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
