"""seam ⑥/⑦：运行中的子会话在宿主列表里可见（B7）。

子代理 spawn 之后、跑起来之前就登记成 `running`；收尾改成 `ended` 并补 `turns` / `last_seq`。
运行中的子会话 `POST /resume` 是 409（索引里的非 ended 条目不能被重装配）。
"""

from __future__ import annotations

import json
import time
from types import SimpleNamespace

import httpx
import pytest

from test_cli_host import (
    HOST_TOKEN,
    _create_session,
    _free_port,
    _headers,
    _start_host,
    _stop,
    _wait_for_health,
    _wait_until_idle,
)

SLOW_CHILD_FIXTURE = [
    {
        "content": "派一个慢的",
        "finish_reason": "tool_calls",
        "tool_calls": [{"id": "c1", "name": "subagent", "arguments": {"task": "慢任务"}}],
    },
    {
        "content": "先跑一条慢命令",
        "finish_reason": "tool_calls",
        "tool_calls": [
            {
                "id": "c2",
                "name": "bash",
                "arguments": {"command": "sleep 5", "timeout_seconds": 5},
            }
        ],
    },
    {"content": "父结束", "finish_reason": "stop"},
]


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    root = tmp_path_factory.mktemp("child-running")
    (root / "ws").mkdir()
    fixture = root / "slow-child.json"
    fixture.write_text(json.dumps(SLOW_CHILD_FIXTURE, ensure_ascii=False), encoding="utf-8")
    port = _free_port()
    process = _start_host(
        root,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(root / "sessions"),
        "--allow-auto-approval",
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


def _child_entry(items: list[dict[str, object]], root: str) -> dict[str, object] | None:
    return next((item for item in items if item.get("parent_session_id") == root), None)


def _wait_for_running_child(
    client: httpx.Client, root: str, timeout: float = 10.0
) -> tuple[dict[str, object], float]:
    started = time.monotonic()
    deadline = started + timeout
    while time.monotonic() < deadline:
        listed = client.get("/sessions", headers=_headers()).json()["sessions"]
        child = _child_entry(listed, root)
        if child is not None:
            return child, time.monotonic() - started
        time.sleep(0.02)
    pytest.fail("运行中的子会话没有出现在 /sessions")


def _frames(text: str) -> list[dict[str, str]]:
    frames: list[dict[str, str]] = []
    for block in text.strip().split("\n\n"):
        frame: dict[str, str] = {}
        for line in block.splitlines():
            if ":" not in line:
                continue
            key, _, value = line.partition(":")
            frame[key.strip()] = value.strip()
        if frame:
            frames.append(frame)
    return frames


def test_a_running_child_is_registered_and_resumable_only_after_it_ends(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    root = _create_session(client, host.root / "ws", host.fixture, approval="auto")
    posted = time.monotonic()
    response = client.post(
        f"/sessions/{root}/messages", headers=_headers(), json={"content": "任务"}
    )
    assert response.status_code == 202, response.text

    child, _ = _wait_for_running_child(client, root)
    visible = time.monotonic() - posted
    child_id = str(child["session_id"])

    assert visible < 1.0, f"运行中子会话 {visible:.3f}s 后才出现在 /sessions"
    assert child["status"] == "running"
    assert child["depth"] == 1
    assert child["parent_session_id"] == root
    assert child["turns"] == 0

    detail = client.get(f"/sessions/{child_id}", headers=_headers())
    assert detail.status_code == 200, detail.text
    assert detail.json()["status"] == "running"

    busy = client.post(f"/sessions/{child_id}/resume", headers=_headers())
    assert busy.status_code == 409, busy.text
    assert busy.json()["error"]["code"] == "SESSION_BUSY"

    live = client.get(f"/sessions/{child_id}/events", headers=_headers())
    assert live.status_code == 404, live.text
    assert live.json()["error"]["code"] == "SESSION_NOT_FOUND"

    history = client.get(f"/sessions/{child_id}/history/events?from=0", headers=_headers())
    assert history.status_code == 200, history.text
    last = _frames(history.text)[-1]
    assert last["event"] == "stream/end"
    assert "history_complete" in last["data"]

    assert client.post(f"/sessions/{root}/cancel", headers=_headers()).status_code == 202
    _wait_until_idle(client, root)

    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        listed = client.get("/sessions", headers=_headers()).json()["sessions"]
        ended = next((item for item in listed if item["session_id"] == child_id), None)
        if ended is not None and ended["status"] == "ended":
            break
        time.sleep(0.05)
    assert ended is not None and ended["status"] == "ended"
    assert int(ended["turns"]) >= 1
    assert int(ended["last_seq"]) > 0
    assert ended["parent_session_id"] == root
    assert ended["depth"] == 1
