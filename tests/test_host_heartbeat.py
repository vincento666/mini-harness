"""SSE 空闲心跳：注释帧无字段、不落日志、不推进游标；历史回放不发。"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from aiohttp.test_utils import TestClient, TestServer

from mini_harness.cli.host import HEARTBEAT_SECONDS, HostServer
from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.host import HostSession, HostState, create_session
from test_cli_host import (
    HOST_TOKEN,
    _create_session,
    _free_port,
    _headers,
    _mock_fixture,
    _start_host,
    _stop,
    _wait_for_health,
)

TOKEN = "heartbeat-token-" + "h" * 32


async def _start(tmp_path: Path) -> tuple[TestClient, HostSession]:
    fixture = tmp_path / "turns.json"
    fixture.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    request = AssemblyRequest(
        workspace=str(tmp_path),
        provider="mock",
        fixture=str(fixture),
        session_dir=str(tmp_path / "sessions"),
    )
    state = HostState(defaults=request)
    handle = create_session(state, request, {"MINIHNS_HOME": str(tmp_path / "home")})
    assert isinstance(handle, HostSession)
    server = HostServer(host="127.0.0.1", port=0, tokens=(TOKEN,), state=state)
    client = TestClient(TestServer(server._application))
    await client.start_server()
    return client, handle


async def _line(response, timeout: float = 2.0) -> bytes:
    return await asyncio.wait_for(response.content.readline(), timeout)


async def _drain_frame(response) -> dict[str, bytes]:
    """读到空行为止，返回这一帧的字段；注释行不在字段里。"""
    fields: dict[str, bytes] = {}
    while True:
        line = await _line(response)
        if line in (b"\n", b""):
            return fields
        name, _, value = line.partition(b":")
        fields[name.decode()] = value.strip()


async def _next_event_frame(response) -> dict[str, bytes]:
    """跳过注释心跳，返回下一个有字段的帧。"""
    while True:
        frame = await _drain_frame(response)
        if frame:
            return frame


def test_heartbeat_interval_is_the_contract_value() -> None:
    assert HEARTBEAT_SECONDS == 15.0


@pytest.mark.asyncio
async def test_an_idle_event_stream_sends_comment_heartbeats(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("mini_harness.cli.host.HEARTBEAT_SECONDS", 0.05)
    client, handle = await _start(tmp_path)
    try:
        response = await client.get(
            f"/sessions/{handle.log.session_id}/events",
            headers={"Authorization": f"Bearer {TOKEN}"},
        )
        assert response.status == 200

        first = await _next_event_frame(response)
        assert first["event"] == b"session/start"
        written = len(handle.log.path.read_text(encoding="utf-8").splitlines())

        line = await _line(response)
        assert line == b": keepalive\n"
        assert len(handle.log.path.read_text(encoding="utf-8").splitlines()) == written

        handle.log.append("user/message", {"content": "心跳之后"})
        frame = await _next_event_frame(response)
        assert frame["event"] == b"user/message"
        assert frame["id"] == str(handle.last_seq).encode()
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_history_replay_has_no_heartbeat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("mini_harness.cli.host.HEARTBEAT_SECONDS", 0.05)
    client, handle = await _start(tmp_path)
    try:
        response = await client.get(
            f"/sessions/{handle.log.session_id}/history/events?from=0",
            headers={"Authorization": f"Bearer {TOKEN}"},
        )
        body = await response.read()
    finally:
        await client.close()

    assert response.status == 200
    assert b": keepalive" not in body
    assert b"history_complete" in body


def test_a_subprocess_host_emits_heartbeat_on_idle_events(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _mock_fixture(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(session_dir))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=25.0
        ) as client:
            session_id = _create_session(client, workspace, fixture)
            with client.stream(
                "GET", f"/sessions/{session_id}/events", headers=_headers()
            ) as response:
                assert response.status_code == 200
                for line in response.iter_lines():
                    if line.startswith(":"):
                        assert line == ": keepalive"
                        break
                else:
                    pytest.fail("20 秒内没有收到心跳注释帧")
    finally:
        _stop(process)
