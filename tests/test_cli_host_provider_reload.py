"""seam ⑥：provider 记录的改动在已存在会话的**下一个轮边界**生效（provider-hot-reload）。

判据钉「值」：同一条附件在改配置前后两次请求里分别是 `image_url` 与占位行；
`session/start.payload.vision` 是创建时快照、不随后续改动改写；进行中的轮整轮用旧值。
wire 由本机 OpenAI 兼容桩按**请求体原文**记录，不经 provider 内部结构。
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from typing import ClassVar

import httpx
import pytest

from test_cli_host import (
    HOST_TOKEN,
    _free_port,
    _headers,
    _start_host,
    _stop,
    _wait_for_health,
    _wait_until_idle,
)

_PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 64
_SECRET = "sk-hot-reload-secret-123456"
_HOST_ENV = "MINIHNS_CONFIG_DIR"


class _ChatHandler(BaseHTTPRequestHandler):
    """最小 OpenAI 兼容端点：把请求体原文记下来，回一段固定 SSE。"""

    protocol_version = "HTTP/1.1"
    bodies: ClassVar[list[dict[str, object]]] = []
    auth: ClassVar[list[str]] = []
    gate: ClassVar[threading.Event | None] = None
    lock: ClassVar[threading.Lock] = threading.Lock()

    def do_POST(self) -> None:
        length = int(self.headers.get("content-length", "0"))
        parsed = json.loads(self.rfile.read(length))
        with _ChatHandler.lock:
            _ChatHandler.bodies.append(parsed)
            _ChatHandler.auth.append(self.headers.get("authorization", ""))
        gate = _ChatHandler.gate
        if gate is not None:
            gate.wait(timeout=25)
        chunks = [
            {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "好"}}]},
            {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            {
                "choices": [],
                "usage": {"prompt_tokens": 8, "completion_tokens": 1, "total_tokens": 9},
            },
        ]
        payload = "".join(f"data: {json.dumps(chunk)}\n\n" for chunk in chunks) + "data: [DONE]\n\n"
        data = payload.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_args: object) -> None:
        return


@pytest.fixture(scope="module")
def stub() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _ChatHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Iterator[SimpleNamespace]:
    root = tmp_path_factory.mktemp("provider-reload")
    (root / "ws").mkdir()
    config = root / "config"
    port = _free_port()
    previous = os.environ.get(_HOST_ENV)
    os.environ[_HOST_ENV] = str(config)
    try:
        process = _start_host(root, port, HOST_TOKEN, "--session-dir", str(root / "sessions"))
        _wait_for_health(port)
    finally:
        if previous is None:
            os.environ.pop(_HOST_ENV, None)
        else:
            os.environ[_HOST_ENV] = previous
    yield SimpleNamespace(root=root, port=port, config=config)
    _stop(process)


@pytest.fixture
def client(host: SimpleNamespace) -> Iterator[httpx.Client]:
    with httpx.Client(
        trust_env=False, base_url=f"http://127.0.0.1:{host.port}", timeout=40.0
    ) as opened:
        _ChatHandler.bodies.clear()
        _ChatHandler.auth.clear()
        _ChatHandler.gate = None
        yield opened


def _provider(client: httpx.Client, base_url: str, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "mode": "custom",
        "base_url": base_url,
        "model": "stub-model",
        "token": _SECRET,
        "vision": True,
    }
    body.update(overrides)
    response = client.post("/providers", headers=_headers(), json=body)
    assert response.status_code in (200, 201), response.text
    return response.json()["provider"]


def _session(client: httpx.Client, host: SimpleNamespace, provider_id: str) -> str:
    response = client.post(
        "/sessions",
        headers=_headers(),
        json={"provider_id": provider_id, "workspace": str(host.root / "ws")},
    )
    assert response.status_code == 201, response.text
    return response.json()["session_id"]


def _upload(client: httpx.Client, session_id: str) -> str:
    response = client.post(
        f"/sessions/{session_id}/attachments",
        headers={
            **_headers(),
            "X-Attachment-Name": "shot.png",
            "Content-Type": "image/png",
        },
        content=_PNG,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _send(client: httpx.Client, session_id: str, attachment_id: str) -> None:
    accepted = client.post(
        f"/sessions/{session_id}/messages",
        headers=_headers(),
        json={"content": "看图", "attachments": [attachment_id]},
    )
    assert accepted.status_code == 202, accepted.text
    _wait_until_idle(client, session_id)


def _log(host: SimpleNamespace, session_id: str) -> list[dict[str, object]]:
    path = host.root / "sessions" / f"{session_id}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _payloads(entries: list[dict[str, object]], event_type: str) -> list[dict[str, object]]:
    return [
        entry["payload"]  # type: ignore[misc]
        for entry in entries
        if entry["type"] == event_type
    ]


def _user_contents(body: dict[str, object]) -> list[object]:
    messages = body["messages"]
    assert isinstance(messages, list)
    return [item["content"] for item in messages if item.get("role") == "user"]


def _has_image(body: dict[str, object]) -> bool:
    return any(isinstance(content, list) for content in _user_contents(body))


def _has_placeholder(body: dict[str, object], attachment_id: str) -> bool:
    return any(
        isinstance(content, str) and "当前模型未开启视觉" in content
        for content in _user_contents(body)
    )


def test_editing_the_provider_changes_the_next_turn_wire(
    client: httpx.Client, host: SimpleNamespace, stub: str
) -> None:
    """改 `vision` 后同一条会话的下一轮就降级：wire 由 image_url 变占位行。"""
    provider = _provider(client, stub)
    session_id = _session(client, host, str(provider["id"]))
    attachment_id = _upload(client, session_id)
    _send(client, session_id, attachment_id)
    assert _has_image(_ChatHandler.bodies[-1])
    before_edit = _log(host, session_id)

    edited = client.post(
        "/providers",
        headers=_headers(),
        json={
            "id": provider["id"],
            "mode": "custom",
            "base_url": stub,
            "model": "stub-model",
            "vision": False,
        },
    )
    assert edited.status_code == 200, edited.text
    # 改配置不写 durable 事件：编辑前后日志逐条相同。
    assert _log(host, session_id) == before_edit

    _send(client, session_id, attachment_id)
    assert _has_placeholder(_ChatHandler.bodies[-1], attachment_id)

    entries = _log(host, session_id)
    assert _payloads(entries, "session/start")[0]["vision"] is True
    assert [payload["vision"] for payload in _payloads(entries, "model/request")] == [True, False]
    client.delete(f"/sessions/{session_id}", headers=_headers())


def test_a_running_turn_keeps_the_old_configuration(
    client: httpx.Client, host: SimpleNamespace, stub: str
) -> None:
    """轮进行中改记录不碰这一轮：同一条请求仍是 image_url，下一轮才降级。"""
    provider = _provider(client, stub)
    session_id = _session(client, host, str(provider["id"]))
    attachment_id = _upload(client, session_id)
    gate = threading.Event()
    _ChatHandler.gate = gate
    accepted = client.post(
        f"/sessions/{session_id}/messages",
        headers=_headers(),
        json={"content": "看图", "attachments": [attachment_id]},
    )
    assert accepted.status_code == 202, accepted.text
    deadline = time.monotonic() + 25.0
    while not _ChatHandler.bodies and time.monotonic() < deadline:
        time.sleep(0.05)
    assert _ChatHandler.bodies, "模型请求没有到达桩"
    edited = client.post(
        "/providers",
        headers=_headers(),
        json={
            "id": provider["id"],
            "mode": "custom",
            "base_url": stub,
            "model": "stub-model",
            "vision": False,
        },
    )
    assert edited.status_code == 200, edited.text
    _ChatHandler.gate = None
    gate.set()
    _wait_until_idle(client, session_id)
    assert _has_image(_ChatHandler.bodies[0])
    assert _payloads(_log(host, session_id), "model/request")[0]["vision"] is True
    client.delete(f"/sessions/{session_id}", headers=_headers())


def test_editing_the_model_and_token_reaches_the_next_turn(
    client: httpx.Client, host: SimpleNamespace, stub: str
) -> None:
    """`model` / `token` 与 `vision` 同一条热更新：下一轮的请求体与 Authorization 都换新值。"""
    provider = _provider(client, stub)
    session_id = _session(client, host, str(provider["id"]))
    attachment_id = _upload(client, session_id)
    _send(client, session_id, attachment_id)
    assert _ChatHandler.bodies[-1]["model"] == "stub-model"

    edited = client.post(
        "/providers",
        headers=_headers(),
        json={
            "id": provider["id"],
            "mode": "custom",
            "base_url": stub,
            "model": "stub-model-2",
            "token": "sk-rotated-987654",
        },
    )
    assert edited.status_code == 200, edited.text

    _send(client, session_id, attachment_id)
    assert _ChatHandler.bodies[-1]["model"] == "stub-model-2"
    assert _ChatHandler.auth[-1] == "Bearer sk-rotated-987654"
    payload = _payloads(_log(host, session_id), "model/request")[-1]
    assert payload["model"] == "stub-model-2"
    client.delete(f"/sessions/{session_id}", headers=_headers())


def test_a_provider_session_can_switch_vision_with_the_model_endpoint(
    client: httpx.Client, host: SimpleNamespace, stub: str
) -> None:
    """`/model` 与热更新同一条解析路径：provider 引用型会话不能再因缺 token 被拒。"""
    provider = _provider(client, stub, vision=False)
    session_id = _session(client, host, str(provider["id"]))
    switched = client.post(
        f"/sessions/{session_id}/model", headers=_headers(), json={"vision": True}
    )
    assert switched.status_code == 200, switched.text
    assert switched.json()["selection"]["vision"] is True
    attachment_id = _upload(client, session_id)
    _send(client, session_id, attachment_id)
    assert _has_image(_ChatHandler.bodies[-1])
    client.delete(f"/sessions/{session_id}", headers=_headers())
