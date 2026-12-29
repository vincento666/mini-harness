"""seam ②：host 的 approval 门——只等 HTTP 回程，不读 stdin，超时是 UNAVAILABLE。

seam ⑥ 判的是「一次写怎么经 HTTP 被批准/拒绝」；这里判门的两个不可见分支：
等不到人时塌成什么、以及它绝不碰 stdin。S3-A 之后，运行中成员的审批门与根会话同一条
纪律，区别只在登记面：`POST /sessions/{成员id}/approvals/{tool_call_id}` 也解得开。
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from aiohttp.test_utils import TestClient, TestServer

from mini_harness.cli.host import HostServer
from mini_harness.events import EventLog, read_events
from mini_harness.loop import ENTRY_SUBAGENT, SessionEnv, run_session_env
from mini_harness.provider import FixtureProvider
from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.host import (
    HostApprovalGate,
    HostQuestionGate,
    HostSession,
    HostState,
    cancel_child,
    create_session,
    register_child_started,
    resolve_approval,
    resolve_member_approval,
    resolve_question,
)
from mini_harness.session.stream import CHUNK_QUEUE_MAX, StreamChunk
from mini_harness.tools.subagent import MemberApprovalGate
from tool_harness import DONE, build_session_env, tool_call_entry

TOKEN = "approval-member-" + "a" * 32
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
#: 成员会话 id 必须过宿主的 `SESSION_ID_PATTERN`（32 位小写十六进制）。
MEMBER_ID = "b2" * 16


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


# --- S3-A：运行中成员的审批通道 -------------------------------------------


def _team_state(tmp_path: Path, *, timeout: float = 300.0) -> tuple[HostState, HostSession]:
    """一个有 Lead 会话的宿主：成员要靠它挂 roster_root。"""
    (tmp_path / "workspace").mkdir()
    fixture = tmp_path / "turns.json"
    fixture.write_text(json.dumps([DONE], ensure_ascii=False), encoding="utf-8")
    state = HostState(
        defaults=AssemblyRequest(
            workspace=str(tmp_path / "workspace"),
            provider="mock",
            fixture=str(fixture),
            session_dir=str(tmp_path / "sessions"),
        ),
        allow_auto_approval=True,
        approval_timeout_seconds=timeout,
    )
    lead = create_session(state, state.defaults, {})
    assert isinstance(lead, HostSession)
    return state, lead


def _member_env(
    tmp_path: Path, state: HostState, lead: HostSession
) -> tuple[EventLog, SessionEnv, asyncio.Event]:
    """一个已登记的成员：`approval="ask"`、审批门是宿主可应答的那个（与生产同一构造）。"""
    entries = [tool_call_entry("write", "c2", file_path="notes.md", content="写进去\n"), DONE]
    log, env = build_session_env(
        tmp_path / "children",
        MEMBER_ID,
        FixtureProvider(entries=entries),
        workspace=tmp_path / "workspace",
        session_dir=tmp_path / "children",
        approval="ask",
        approval_gate=MemberApprovalGate(),
    )
    env = replace(
        env,
        settings=replace(
            env.settings, parent_session_id=lead.log.session_id, depth=1, team_member_name="builder"
        ),
    )
    cancel = asyncio.Event()
    assert register_child_started(state, env, "c1", "成员任务", cancel, name="builder") is True
    return log, env, cancel


async def _member_turn(
    tmp_path: Path, *, timeout: float = 300.0
) -> tuple[HostState, EventLog, asyncio.Event, asyncio.Task[Any], TestClient]:
    """起一个已登记的成员，并等到它落在审批请求上：三支判据共用这一段。"""
    state, lead = _team_state(tmp_path, timeout=timeout)
    log, env, cancel = _member_env(tmp_path, state, lead)
    server = HostServer(host="127.0.0.1", port=0, tokens=(TOKEN,), state=state)
    client = TestClient(TestServer(server._application))
    await client.start_server()
    task = asyncio.create_task(
        run_session_env(prompt="改文件", entry=ENTRY_SUBAGENT, env=env, cancel=cancel)
    )
    await _until(lambda: _payloads(log, "approval/request"))
    return state, log, cancel, task, client


async def _settle(task: asyncio.Task[Any], cancel: asyncio.Event, client: TestClient) -> None:
    cancel.set()
    await asyncio.wait_for(task, timeout=10)
    await client.close()


def _payloads(log: EventLog, event_type: str) -> list[dict[str, Any]]:
    records = read_events(log.path)
    assert isinstance(records, list), records
    return [record.payload for record in records if record.type == event_type]


async def _until(check: Callable[[], Any], *, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while not check():
        assert time.monotonic() < deadline, "等的事实没发生"
        await asyncio.sleep(0.01)


@pytest.mark.parametrize(
    ("decision", "outcome", "fence_code"),
    [("approve", "OK", None), ("deny", "DENIED_BY_APPROVAL", "APPROVAL_DENIED")],
)
async def test_a_member_write_is_answered_over_http(
    tmp_path: Path, decision: str, outcome: str, fence_code: str | None
) -> None:
    """S3-A A2/A3：`POST /sessions/{成员id}/approvals/{id}` 批准或拒绝，成员按结论收尾。"""
    _state, log, cancel, task, client = await _member_turn(tmp_path)
    try:
        call_id = _payloads(log, "approval/request")[-1]["tool_call_id"]
        response = await client.post(
            f"/sessions/{MEMBER_ID}/approvals/{call_id}",
            json={"decision": decision},
            headers=HEADERS,
        )
        assert response.status == 200, await response.text()
        assert await response.json() == {"resolved": True}
        await _until(lambda: _payloads(log, "tool/result"))
        assert [item["outcome"] for item in _payloads(log, "tool/result")] == [outcome]
        codes = [item["code"] for item in _payloads(log, "error/fence")]
        assert codes == ([] if fence_code is None else [fence_code])
        # 批准才落盘：写工具真的执行过，不是「问过了但没放行」。
        target = tmp_path / "workspace" / "notes.md"
        assert target.exists() is (decision == "approve")
    finally:
        await _settle(task, cancel, client)


async def test_a_member_approval_fails_closed_when_nobody_answers(tmp_path: Path) -> None:
    """S3-A A4：超时后成员自己收尾（fail-closed），之后同一个 id 再应答是 404。"""
    _state, log, cancel, task, client = await _member_turn(tmp_path, timeout=0.2)
    try:
        call_id = _payloads(log, "approval/request")[-1]["tool_call_id"]
        await _until(lambda: _payloads(log, "tool/result"))
        assert [item["outcome"] for item in _payloads(log, "tool/result")] == ["DENIED_BY_APPROVAL"]
        assert [item["code"] for item in _payloads(log, "error/fence")] == ["APPROVAL_UNAVAILABLE"]
        assert not (tmp_path / "workspace" / "notes.md").exists()
        late = await client.post(
            f"/sessions/{MEMBER_ID}/approvals/{call_id}",
            json={"decision": "approve"},
            headers=HEADERS,
        )
        assert late.status == 404
    finally:
        await _settle(task, cancel, client)


async def test_cancelling_a_member_clears_its_pending_approval(tmp_path: Path) -> None:
    """S3-A A5：等审批时取消成员 → 登记面清空、日志闭合、之后同一个 id 应答 404。"""
    state, log, cancel, task, client = await _member_turn(tmp_path)
    try:
        call_id = _payloads(log, "approval/request")[-1]["tool_call_id"]
        assert cancel_child(state, MEMBER_ID) is True
        cancel.set()
        await asyncio.wait_for(task, timeout=10)
        # 取消把未决审批以 `None` 了结，门自己把那条 future 清掉：登记面回到空。
        assert state.children[MEMBER_ID].approvals == {}
        assert resolve_member_approval(state, MEMBER_ID, call_id, approve=True) is False
        assert _payloads(log, "session/end")
    finally:
        cancel.set()
        await client.close()
