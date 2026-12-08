"""seam ②：SSE 慢读者在队列积压时收到 `stream/end(slow_consumer)` 并断开。

黑盒的「读者完全不读」会被内核发送/接收缓冲吸收，无法稳定复现队列积压；
这里把队列上限压到 2，并在一次不让出事件循环的同步突发里把队列打满，
再断言处理协程发出终止帧——判据钉的是「积压 → 终止帧」这条机制。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

from mini_harness.cli.host import HostServer
from mini_harness.events.record import EventRecord
from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.host import HostState, create_session

TOKEN = "slow-consumer-token-" + "s" * 32


def _record(seq: int) -> EventRecord:
    return EventRecord(
        schema_version=2,
        type="user/message",
        session_id="0" * 32,
        seq=seq,
        ts="2026-12-08T00:00:00+00:00",
        payload={"content": f"m{seq}"},
    )


@pytest.mark.asyncio
async def test_overflowing_subscriber_gets_stream_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("mini_harness.session.host.EVENT_QUEUE_MAX", 2)
    fixture = tmp_path / "turns.json"
    fixture.write_text(json.dumps([{"content": "好", "finish_reason": "stop"}]), encoding="utf-8")
    request = AssemblyRequest(
        workspace=str(tmp_path),
        provider="mock",
        fixture=str(fixture),
        session_dir=str(tmp_path / "sessions"),
    )
    state = HostState(defaults=request)
    handle = create_session(state, request, {"MINIHNS_HOME": str(tmp_path / "home")})
    assert not hasattr(handle, "code"), handle
    session_id = handle.log.session_id
    server = HostServer(host="127.0.0.1", port=0, tokens=(TOKEN,), state=state)

    async with TestClient(TestServer(server._application)) as client:
        task = asyncio.create_task(
            client.get(
                f"/sessions/{session_id}/events",
                headers={"Authorization": f"Bearer {TOKEN}"},
            )
        )
        for _ in range(200):
            if handle.event_subscribers:
                break
            await asyncio.sleep(0.01)
        assert handle.event_subscribers

        # 同步突发：期间不让出事件循环，订阅队列必然越过上限并被标记。
        for seq in range(10):
            handle.publish_event(_record(seq))
        assert len(handle.slow_consumers) == 1

        response = await task
        body = await response.text()
        response.close()

    assert "stream/end" in body
    assert "slow_consumer" in body
    assert handle.slow_consumers == set()
