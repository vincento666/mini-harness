"""seam ②：host 的 approval 门——只等 HTTP 回程，不读 stdin，超时是 UNAVAILABLE。

seam ⑥ 判的是「一次写怎么经 HTTP 被批准/拒绝」；这里判门的两个不可见分支：
等不到人时塌成什么、以及它绝不碰 stdin。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.host import (
    HostApprovalGate,
    HostQuestionGate,
    HostSession,
    HostState,
    create_session,
    resolve_approval,
    resolve_question,
)
from mini_harness.session.stream import CHUNK_QUEUE_MAX, StreamChunk


def _handle(tmp_path: Path) -> HostSession:
    fixture = tmp_path / "turns.json"
    fixture.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    state = HostState(
        defaults=AssemblyRequest(
            provider="mock",
            fixture=str(fixture),
            session_dir=str(tmp_path / "sessions"),
        )
    )
    handle = create_session(state, state.defaults, {})
    assert isinstance(handle, HostSession)
    return handle


def _handle_with_timeout(tmp_path: Path, seconds: float) -> HostSession:
    fixture = tmp_path / "turns.json"
    fixture.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    state = HostState(
        defaults=AssemblyRequest(
            provider="mock",
            fixture=str(fixture),
            session_dir=str(tmp_path / "sessions"),
        ),
        approval_timeout_seconds=seconds,
    )
    handle = create_session(state, state.defaults, {})
    assert isinstance(handle, HostSession)
    return handle


@pytest.mark.parametrize(("seconds", "expected"), [(0.0, None), (5.0, 5.0), (300.0, 300.0)])
def test_the_configured_timeout_reaches_both_gates(
    tmp_path: Path, seconds: float, expected: float | None
) -> None:
    handle = _handle_with_timeout(tmp_path, seconds)

    assert handle.env.approval_gate._timeout is expected
    assert handle.env.question_gate._timeout is expected


@pytest.mark.asyncio
async def test_a_none_timeout_waits_for_the_http_answer(tmp_path: Path) -> None:
    handle = _handle(tmp_path)
    gate = HostApprovalGate(handle, timeout=None)
    task = asyncio.create_task(
        gate.request(tool_call_id="call-1", tool_name="write", detail="notes.md")
    )

    await asyncio.sleep(0.05)
    assert not task.done()
    assert resolve_approval(handle, "call-1", approve=True)
    assert await task == "APPROVED"


@pytest.mark.asyncio
async def test_the_question_gate_also_honors_none_and_short_timeouts(tmp_path: Path) -> None:
    handle = _handle(tmp_path)
    gate = HostQuestionGate(handle, timeout=None)
    task = asyncio.create_task(
        gate.request(question_id="q-1", question="选一个", options=("a", "b"))
    )

    await asyncio.sleep(0.05)
    assert not task.done()
    assert resolve_question(handle, "q-1", answer="a")
    assert await task == "a"

    short = HostQuestionGate(handle, timeout=0.05)
    assert await short.request(question_id="q-2", question="选一个", options=("a", "b")) is None


async def test_host_session_broadcasts_chunks_to_subscribers(tmp_path: Path) -> None:
    handle = _handle(tmp_path)
    # 没有订阅者时 publish 也不该影响回合。
    await handle.stream.publish(StreamChunk("text-delta", "t0", 0, text="先"))

    queue = handle.stream.subscribe()
    await handle.stream.publish(StreamChunk("text-delta", "t1", 1, text="你", legacy_index=0))
    await handle.stream.publish(StreamChunk("text-delta", "t1", 1, text="好", legacy_index=1))

    first = queue.get_nowait()
    second = queue.get_nowait()
    assert (first.step_id, first.text, first.legacy_index) == ("t1", "你", 0)
    assert (second.step_id, second.text, second.legacy_index) == ("t1", "好", 1)
    assert queue.empty()

    handle.stream.unsubscribe(queue)
    await handle.stream.publish(StreamChunk("text-delta", "t1", 1, text="退订之后"))
    assert queue.empty()


async def test_a_slow_chunk_subscriber_drops_old_chunks(tmp_path: Path) -> None:
    handle = _handle(tmp_path)
    queue = handle.stream.subscribe()

    for number in range(CHUNK_QUEUE_MAX + 5):
        await handle.stream.publish(
            StreamChunk("text-delta", "t1", 0, text=str(number), legacy_index=number)
        )

    assert queue.qsize() == CHUNK_QUEUE_MAX
    assert queue.get_nowait().legacy_index == 5


async def test_an_expired_approval_is_unavailable(tmp_path: Path) -> None:
    handle = _handle(tmp_path)
    gate = HostApprovalGate(handle, timeout=0.1)

    decision = await gate.request(tool_call_id="call-1", tool_name="write", detail="notes.md")

    assert decision == "UNAVAILABLE"
    assert handle.approvals == {}


class _Trap:
    """可读的 tty 替身：谁读它谁就被记下来。"""

    def __init__(self) -> None:
        self.reads = 0

    def isatty(self) -> bool:
        return True

    def readline(self) -> str:
        self.reads += 1
        return "y\n"


async def test_the_host_gate_never_reads_stdin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    handle = _handle(tmp_path)
    trap = _Trap()
    monkeypatch.setattr("sys.stdin", trap)
    gate = HostApprovalGate(handle, timeout=0.1)

    decision = await gate.request(tool_call_id="call-1", tool_name="write", detail="notes.md")

    assert decision == "UNAVAILABLE"
    assert trap.reads == 0
