"""`minihns serve` 的 HTTP 层：绑定、事件流路由、断开处理（design D7）。

这一层只读那份日志，不写任何东西进会话：客户端断开、慢读、从未连接都不是取消信号。
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from pathlib import Path

from aiohttp import web

from mini_harness.events import EventLog, EventRecord, LogReadFailure, LogTail, read_events
from mini_harness.session.stream import SessionStream, StreamChunk

# 默认监听地址。19387 是 DSH 的 desktop profile 在这台机器上的端口
# （`dsh-desktop-host/lib/index.js:231-235`），mini 故意错开，免得两个 harness 抢同一个端口。
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 19400

# host 的词表照 DSH 的 `dsh-host-webserver`：`host: union("127.0.0.1","0.0.0.0")`。
SERVE_HOSTS: tuple[str, ...] = ("127.0.0.1", "0.0.0.0")

# 事件流只有这一条路径；其它路径是 aiohttp 默认的 404。
EVENTS_PATH = "/events"
# 日志是追加写的文件，事件流跟它的方式是轮询偏移（design D6）。
TAIL_POLL_SECONDS = 0.02
# 续读游标的两个来源与优先级：查询参数覆盖 `Last-Event-ID` header（event-stream 规格）。
CURSOR_QUERY = "from"
CURSOR_HEADER = "Last-Event-ID"
# 没有游标时从第一条记录之前开始：日志的第一条 `seq` 是 0。
NO_CURSOR = -1
_CURSOR_DIGITS = re.compile(r"[0-9]+")


@dataclass(frozen=True)
class BindFailure:
    """绑定失败：它是 session 开始之前的参数错误，不是运行期故障。"""

    host: str
    port: int
    detail: str


def sse_frame(record: EventRecord) -> bytes:
    """一条记录一帧：`id` 是 `seq`、`event` 是事件类型、`data` 是那一行的 JSON。"""
    return (
        f"id: {record.seq}\n"
        f"event: {record.type}\n"
        f"data: {json.dumps(record.model_dump(mode='json'), ensure_ascii=False)}\n\n"
    ).encode()


def stream_end_frame(payload: dict[str, object]) -> bytes:
    """Host 主动终止标记：无 `id`、不落日志；物理断线不发。

    `stream/end` 与 durable 帧（`sse_frame`）同住这里：serve 与 host 两端的编码
    必须逐字节同形，放一处就不会长出两种形状。
    """
    return f"event: stream/end\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()


def delta_frame(payload: dict[str, object]) -> bytes:
    """兼容旧客户端的 ephemeral 增量帧：无 `id`，不落日志。"""
    event = "reasoning/delta" if payload.get("kind") == "reasoning" else "model/delta"
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()


def chunk_frame(chunk: StreamChunk) -> bytes:
    """`model/chunk`：会话层 chunk 的 SSE 编码，无 `id`、不参与 `Last-Event-ID`。"""
    return (
        f"event: model/chunk\ndata: {json.dumps(chunk.payload(), ensure_ascii=False)}\n\n"
    ).encode()


class DeltaProjection:
    """把一条 chunk 投影成兼容 delta 帧 + `model/chunk` 帧；不持有计数。

    兼容帧的 `index` 取 chunk 的 `legacy_index`（生产者在会话级计数），所以中途
    连接的客户端不会从 0 重来（design D3）。
    """

    def frames(self, chunk: StreamChunk) -> list[bytes]:
        if chunk.type == "text-delta":
            return [
                delta_frame(
                    {
                        "step_id": chunk.step_id,
                        "index": chunk.legacy_index,
                        "text": chunk.text,
                    }
                ),
                chunk_frame(chunk),
            ]
        if chunk.type == "reasoning-delta":
            return [
                delta_frame(
                    {
                        "step_id": chunk.step_id,
                        "index": chunk.legacy_index,
                        "text": chunk.text,
                        "kind": "reasoning",
                    }
                ),
                chunk_frame(chunk),
            ]
        return [chunk_frame(chunk)]


class StreamPump:
    """一条 SSE 连接的 chunk 队列：把已排队的 chunk 编成帧，按需冲刷。

    `model/request` 写出之前，该步的 chunk 不冲刷：chunk 是 provider 调用期间产生的，
    必须排在请求之后（design D3）。调用方在写出 `model/request` 后调 `begin_step`。
    """

    def __init__(self, stream: SessionStream) -> None:
        self._stream = stream
        self._queue = stream.subscribe()
        self._projection = DeltaProjection()
        self._requested: set[str] = set()

    def begin_step(self, step_id: str) -> None:
        """这一步的 durable `model/request` 已经写出：它的 chunk 从此可以冲刷。"""
        self._requested.add(step_id)

    def drain_chunks(self) -> list[bytes]:
        frames: list[bytes] = []
        held: list[StreamChunk] = []
        while not self._queue.empty():
            chunk = self._queue.get_nowait()
            if chunk.step_id in self._requested:
                frames.extend(self._projection.frames(chunk))
            else:
                held.append(chunk)
        # 未到公开时机的 chunk 按原序放回；本连接刚清空过队列，不会溢出。
        for chunk in held:
            self._queue.put_nowait(chunk)
        return frames

    def close(self) -> None:
        self._stream.unsubscribe(self._queue)


def _cursor(request: web.Request) -> int:
    """读出续读游标：`?from=<seq>` 覆盖 `Last-Event-ID`，两者都没有时从第一条记录开始。

    游标是「读到过的那条记录的 `seq`」，所以第一帧是它之后的一条；日志的第一条 `seq` 是 0，
    所以 `0` 是合法游标。负数或非整数是这条请求的参数错误，与会话无关：aiohttp 把
    `HTTPBadRequest` 变成 400 响应。
    """
    raw = request.query.get(CURSOR_QUERY)
    if raw is None:
        raw = request.headers.get(CURSOR_HEADER)
    if raw is None:
        return NO_CURSOR
    if not _CURSOR_DIGITS.fullmatch(raw):
        raise web.HTTPBadRequest(text=f"INVALID_ARGUMENT: 游标不是非负整数：{raw}")
    return int(raw)


class ServeServer:
    """一个进程一个会话：HTTP 层是那份日志的实时投影。"""

    def __init__(
        self,
        *,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
        stream: SessionStream | None = None,
    ) -> None:
        self.host = host
        self.port = port
        # `--stream` 时非空：订阅进程内 EventLog 与会话 chunk，收尾发 `stream/end`。
        self._stream = stream
        # 会话收尾时置位：事件流跟到这一位就结束，进程跟着结束。
        self.session_finished = asyncio.Event()
        self._application = web.Application()
        self._application.router.add_get(EVENTS_PATH, self._events)
        self._runner: web.AppRunner | None = None
        self._log_path: Path | None = None
        self._log: EventLog | None = None

    def attach(self, log_path: Path) -> None:
        """把这份日志交给事件流。绑定在先、日志在后（design D3），所以这是分开的两步。"""
        self._log_path = log_path

    def attach_live(self, log: EventLog) -> None:
        """`--stream` 模式：除路径外还要进程内 EventLog，用来订阅 durable 与 chunk。

        进程内订阅保证「先写 `model/request`、再冲刷 chunk、再写 `model/response`」的因果
        顺序；不订阅时退回文件轮询（默认路径，帧序列与之前逐点相同）。
        """
        self._log = log
        self._log_path = log.path

    async def bind(self) -> BindFailure | None:
        """绑定并接收连接。端口被占时 `TCPSite.start()` 里的 `create_server` 抛 `OSError`。

        失败当场塌成 `BindFailure`。aiohttp 3.14 的顺序是 `runner.setup()` 先跑、站点后建：
        `BaseSite.__init__` 在 `runner.server is None` 时直接抛 `RuntimeError`
        （`web_runner.py:56-57`）。
        """
        runner = web.AppRunner(self._application)
        try:
            await runner.setup()
            await web.TCPSite(runner, self.host, self.port).start()
        except OSError as error:
            await runner.cleanup()
            return BindFailure(host=self.host, port=self.port, detail=str(error))
        self._runner = runner
        return None

    async def _events(self, request: web.Request) -> web.StreamResponse:
        """`GET /events`：从日志开头跟到会话收尾，一条记录一帧。"""
        # 绑定与 `attach` 之间没有 await，请求处理器不可能在日志存在之前跑起来。
        assert self._log_path is not None
        if self._stream is not None:
            return await self._stream_events(request)
        # 游标在 prepare 之前判：坏游标是 400 响应，不是一个开了一半的事件流。
        tail = LogTail(self._log_path, after=_cursor(request))
        response = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
        await response.prepare(request)
        while True:
            records = tail.read_new()
            if isinstance(records, LogReadFailure):
                # 读日志失败是 Host 侧的主动终止：先发 `stream/end` 再关流（seam ⑥），
                # 客户端分得清「会话正常收尾」与「Host 主动断」。帧无 `id`、不落日志；
                # 物理断线仍然不发帧。
                await response.write(
                    stream_end_frame({"reason": "error", "code": "LOG_UNREADABLE"})
                )
                return response
            try:
                for record in records:
                    await response.write(sse_frame(record))
            except ConnectionResetError:
                # 客户端挂断：这条连接到此结束，会话不受影响，也不产生任何事件。
                return response
            if self.session_finished.is_set():
                return response
            await asyncio.sleep(TAIL_POLL_SECONDS)

    async def _stream_events(self, request: web.Request) -> web.StreamResponse:
        """`--stream` 路径：进程内订阅 durable 与 chunk，收尾先冲 chunk 再发 `stream/end`。"""
        assert self._log is not None and self._stream is not None
        cursor = _cursor(request)
        response = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
        await response.prepare(request)
        after = cursor
        events: asyncio.Queue[EventRecord] = asyncio.Queue()
        unsubscribe = self._log.subscribe(events.put_nowait)
        pump = StreamPump(self._stream)
        try:
            backlog = read_events(self._log.path)
            if isinstance(backlog, LogReadFailure):
                await response.write(
                    stream_end_frame({"reason": "error", "code": "LOG_UNREADABLE"})
                )
                return response
            for record in backlog:
                if record.seq > after:
                    for frame in pump.drain_chunks():
                        await response.write(frame)
                    await response.write(sse_frame(record))
                    after = record.seq
                    if record.type == "model/request":
                        pump.begin_step(str(record.payload.get("step_id", "")))
            while True:
                try:
                    while not events.empty():
                        record = events.get_nowait()
                        if record.seq <= after:
                            continue
                        # 写 durable 记录之前先冲掉已排队的 chunk：工具片段与 block-end
                        # 必须出现在最终 `model/response` 之前（design D3）。
                        for frame in pump.drain_chunks():
                            await response.write(frame)
                        await response.write(sse_frame(record))
                        after = record.seq
                        if record.type == "model/request":
                            pump.begin_step(str(record.payload.get("step_id", "")))
                    for frame in pump.drain_chunks():
                        await response.write(frame)
                except ConnectionResetError:
                    return response
                if self.session_finished.is_set():
                    await response.write(stream_end_frame({"reason": "session_ended"}))
                    return response
                await asyncio.sleep(TAIL_POLL_SECONDS)
        finally:
            unsubscribe()
            pump.close()

    async def close(self) -> None:
        """结束监听。会话收尾就是进程退出，所以监听跟着一起结束。"""
        if self._runner is not None:
            await self._runner.cleanup()
            self._runner = None
