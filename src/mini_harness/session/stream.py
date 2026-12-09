"""会话层统一增量流：provider 的三条 sink 收敛成 `StreamChunk`。

流式入口把每个 chunk 另写成一条 `assistant/chunk` durable 记录（P3）；非流式入口只
在进程内广播。durable 真相仍是 `model/response`（session-stream / durable-stream-chunks
design）。
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal

from mini_harness.events.record import EventRecord
from mini_harness.events.writer import LogWriteFailure

ChunkType = Literal[
    "block-start",
    "text-delta",
    "reasoning-delta",
    "tool-call-delta",
    "block-end",
]
BlockKind = Literal["reasoning", "text", "tool-call"]

# 每条 SSE 连接的 chunk 队列上限：满则丢最旧，不反压 provider（design D5）。
CHUNK_QUEUE_MAX = 256

ChunkConsumer = Callable[["StreamChunk"], Awaitable[None]]
ChunkSink = Callable[["StreamChunk"], EventRecord | LogWriteFailure]


@dataclass(frozen=True)
class StreamChunk:
    """一个 ephemeral 增量。字段按类型取用，`payload()` 只带该类型的键。"""

    type: ChunkType
    step_id: str
    block_index: int
    kind: str = ""
    text: str = ""
    index: int = 0
    legacy_index: int = 0
    call_id: str = ""
    name: str = ""
    fragment: str = ""

    def payload(self) -> dict[str, object]:
        """durable `assistant/chunk` 与兼容帧共用的载荷：按类型固定键集，不出现空占位键。"""
        data: dict[str, object] = {
            "type": self.type,
            "step_id": self.step_id,
            "block_index": self.block_index,
        }
        if self.type == "block-start":
            data["kind"] = self.kind
            if self.kind == "tool-call":
                data["call_id"] = self.call_id
                data["name"] = self.name
        elif self.type in ("text-delta", "reasoning-delta"):
            data["text"] = self.text
        elif self.type == "tool-call-delta":
            data["index"] = self.index
            data["call_id"] = self.call_id
            data["name"] = self.name
            data["fragment"] = self.fragment
        return data


class SessionStream:
    """一次会话一条流：进程内消费者（终端渲染器）与 SSE 连接队列都挂在这里。

    `durable` 非空时，每个 chunk 先追加成一条 `assistant/chunk`；追加失败会停用 sink
    并记在 `write_failure`，由步循环按 `LOG_WRITE_FAILED` 收尾（不变量 B）。
    """

    def __init__(self, durable: ChunkSink | None = None) -> None:
        self._durable = durable
        self._write_failure: LogWriteFailure | None = None
        self._consumers: list[ChunkConsumer] = []
        self._queues: set[asyncio.Queue[StreamChunk]] = set()

    @property
    def write_failure(self) -> LogWriteFailure | None:
        """首条 chunk 追加失败；没有失败是 `None`。"""
        return self._write_failure

    def attach_durable(self, durable: ChunkSink) -> None:
        """装配晚于流创建时（serve 先绑端口、host 先建 handle）再挂 durable sink。"""
        self._durable = durable

    def add_consumer(self, consumer: ChunkConsumer) -> None:
        """进程内消费者：`publish` 时逐个 `await`。"""
        self._consumers.append(consumer)

    def subscribe(self) -> asyncio.Queue[StreamChunk]:
        """一条 SSE 连接一个队列；调用方在断开时退订。"""
        queue: asyncio.Queue[StreamChunk] = asyncio.Queue(maxsize=CHUNK_QUEUE_MAX)
        self._queues.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[StreamChunk]) -> None:
        self._queues.discard(queue)

    async def publish(self, chunk: StreamChunk) -> None:
        """先追加 durable，再喂进程内消费者，最后广播给连接队列；队列满丢最旧。"""
        if self._durable is not None:
            result = self._durable(chunk)
            if isinstance(result, LogWriteFailure):
                self._write_failure = result
                self._durable = None
        for consumer in list(self._consumers):
            await consumer(chunk)
        for queue in list(self._queues):
            if queue.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    queue.get_nowait()
            with contextlib.suppress(asyncio.QueueFull):
                queue.put_nowait(chunk)


class ChunkProducer:
    """把一步的三条 provider sink 收敛成带块边界的 chunk 序列。

    - 正文与思考同一时刻只开一个块；切换时先关旧块。
    - 工具参数按 wire `index` 各开一个块，可以同时开着，直到 `close()`。
    - `close()` 幂等：只发 `block-end`，不补 delta；成功、失败、取消三条路都走它。
    """

    def __init__(self, stream: SessionStream, step_id: str) -> None:
        self._stream = stream
        self._step_id = step_id
        self._next_block = 0
        # 未关块的分配顺序：close 按它发 block-end。
        self._open: list[int] = []
        self._linear_kind: BlockKind | None = None
        self._linear_block: int | None = None
        self._tool_blocks: dict[int, int] = {}
        self._text_index = 0
        self._closed = False
        self._emitted = False

    @property
    def emitted(self) -> bool:
        """本 attempt 是否产生过任何 chunk（含块边界与工具片段）；重试边界用它。"""
        return self._emitted

    async def text(self, text: str) -> None:
        if not text:
            return
        if self._linear_kind != "text":
            await self._close_linear()
            self._linear_block = self._allocate()
            self._linear_kind = "text"
            await self._emit(
                StreamChunk("block-start", self._step_id, self._linear_block, kind="text")
            )
        legacy_index = self._text_index
        self._text_index += 1
        assert self._linear_block is not None
        await self._emit(
            StreamChunk(
                "text-delta",
                self._step_id,
                self._linear_block,
                text=text,
                legacy_index=legacy_index,
            )
        )

    async def reasoning(self, index: int, text: str) -> None:
        if not text:
            return
        if self._linear_kind != "reasoning":
            await self._close_linear()
            self._linear_block = self._allocate()
            self._linear_kind = "reasoning"
            await self._emit(
                StreamChunk("block-start", self._step_id, self._linear_block, kind="reasoning")
            )
        assert self._linear_block is not None
        await self._emit(
            StreamChunk(
                "reasoning-delta",
                self._step_id,
                self._linear_block,
                text=text,
                legacy_index=index,
            )
        )

    async def tool(self, index: int, call_id: str, name: str, fragment: str) -> None:
        block = self._tool_blocks.get(index)
        if block is None:
            await self._close_linear()
            block = self._allocate()
            self._tool_blocks[index] = block
            await self._emit(
                StreamChunk(
                    "block-start",
                    self._step_id,
                    block,
                    kind="tool-call",
                    call_id=call_id,
                    name=name,
                )
            )
        # 空片段在块已存在时照发：客户端据此知道该调用还活着（design D3）。
        await self._emit(
            StreamChunk(
                "tool-call-delta",
                self._step_id,
                block,
                index=index,
                call_id=call_id,
                name=name,
                fragment=fragment,
            )
        )

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for block in list(self._open):
            await self._emit(StreamChunk("block-end", self._step_id, block))
        self._open.clear()
        self._linear_kind = None
        self._linear_block = None

    def _allocate(self) -> int:
        block = self._next_block
        self._next_block += 1
        self._open.append(block)
        return block

    async def _close_linear(self) -> None:
        block = self._linear_block
        if block is None:
            return
        await self._emit(StreamChunk("block-end", self._step_id, block))
        with contextlib.suppress(ValueError):
            self._open.remove(block)
        self._linear_kind = None
        self._linear_block = None

    async def _emit(self, chunk: StreamChunk) -> None:
        self._emitted = True
        await self._stream.publish(chunk)
