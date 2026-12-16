"""seam ⑥：`GET /sessions/{id}/tools`（B1 只读工具 Schema 面）。

判据钉外部可观察值：`name` 集合与 `session/start.payload.tools` 逐项同名，
`parameters.type == "object"`，活句柄 200、已结束与未知 404。
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from mini_harness.events import LogReadFailure, read_events
from test_cli_host import (
    HOST_TOKEN,
    _create_session,
    _free_port,
    _headers,
    _mock_fixture,
    _start_host,
    _stop,
    _wait_for_health,
    _wait_until_idle,
)

MISSING_ID = "0" * 32


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    root = tmp_path_factory.mktemp("tools")
    (root / "ws").mkdir()
    fixture = _mock_fixture(root)
    port = _free_port()
    process = _start_host(
        root, port, HOST_TOKEN, "--session-dir", str(root / "sessions"), "--fixture", str(fixture)
    )
    _wait_for_health(port)
    yield SimpleNamespace(root=root, port=port, fixture=fixture)
    _stop(process)


@pytest.fixture
def client(host: SimpleNamespace) -> httpx.Client:
    with httpx.Client(
        trust_env=False, base_url=f"http://127.0.0.1:{host.port}", timeout=10.0
    ) as opened:
        yield opened


def _start_payload(session_dir: Path, session_id: str) -> dict[str, object]:
    records = read_events(session_dir / f"{session_id}.jsonl")
    assert not isinstance(records, LogReadFailure)
    start = next(record for record in records if record.type == "session/start")
    return dict(start.payload)


def test_tools_match_the_session_start_payload(client: httpx.Client, host: SimpleNamespace) -> None:
    session_id = _create_session(client, host.root / "ws", host.fixture)
    response = client.get(f"/sessions/{session_id}/tools", headers=_headers())
    assert response.status_code == 200, response.text
    body = response.json()
    assert list(body) == ["tools"]

    started = _start_payload(host.root / "sessions", session_id)
    expected = started["tools"]
    assert isinstance(expected, list)
    assert [tool["name"] for tool in body["tools"]] == expected
    assert len(body["tools"]) == len(expected)
    for tool in body["tools"]:
        assert set(tool) == {"name", "description", "parameters"}
        assert isinstance(tool["description"], str) and tool["description"]
        assert tool["parameters"]["type"] == "object"


def test_a_running_session_still_lists_tools(client: httpx.Client, host: SimpleNamespace) -> None:
    session_id = _create_session(client, host.root / "ws", host.fixture)
    client.post(f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "任务"})
    response = client.get(f"/sessions/{session_id}/tools", headers=_headers())
    assert response.status_code == 200, response.text
    _wait_until_idle(client, session_id)


def test_unknown_and_ended_sessions_are_404(client: httpx.Client, host: SimpleNamespace) -> None:
    unknown = client.get(f"/sessions/{MISSING_ID}/tools", headers=_headers())
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "SESSION_NOT_FOUND"

    session_id = _create_session(client, host.root / "ws", host.fixture)
    ended = client.delete(f"/sessions/{session_id}", headers=_headers())
    assert ended.status_code == 200, ended.text
    after = client.get(f"/sessions/{session_id}/tools", headers=_headers())
    assert after.status_code == 404
    assert after.json()["error"]["code"] == "SESSION_NOT_FOUND"


def test_only_get_is_registered(client: httpx.Client, host: SimpleNamespace) -> None:
    session_id = _create_session(client, host.root / "ws", host.fixture)
    response = client.post(f"/sessions/{session_id}/tools", headers=_headers(), json={})
    assert response.status_code == 405
    assert "GET" in response.headers.get("Allow", "")


def test_the_response_is_json_encodable_without_secret_echo(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    session_id = _create_session(client, host.root / "ws", host.fixture)
    text = client.get(f"/sessions/{session_id}/tools", headers=_headers()).text
    parsed = json.loads(text)
    assert isinstance(parsed["tools"], list)
    assert HOST_TOKEN not in text
