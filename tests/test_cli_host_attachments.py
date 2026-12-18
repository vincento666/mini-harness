"""seam ⑥：附件上传端点与带附件的消息（真实 host 子进程）。

判据钉「值」：`id` 等于独立算出的 sha256、同字节只落一份、超限不留文件、日志只有元数据。
存储根落在 `MINIHNS_CONFIG_DIR`（与 `providers.json` 同一个配置目录）。
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from mini_harness.attachments import MAX_ATTACHMENT_BYTES
from test_cli_host import (
    HOST_TOKEN,
    _create_session,
    _free_port,
    _headers,
    _mock_fixture,
    _next_frame,
    _slow_fixture,
    _start_host,
    _stop,
    _wait_for_health,
    _wait_for_log,
    _wait_until_idle,
)

_PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 6341  # 6349 字节的「PNG」：判据只认 magic bytes
_PNG_SHA256 = hashlib.sha256(_PNG).hexdigest()
_TEXT = "你好，附件".encode()

# 一个 host 同时最多 4 个会话：每条判据自己开一个、用完就关。
# `MINIHNS_CONFIG_DIR` 在启动宿主的那一刻读，随后还原，不影响别的测试。
_HOST_ENV = "MINIHNS_CONFIG_DIR"


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Iterator[SimpleNamespace]:
    root = tmp_path_factory.mktemp("attachments")
    (root / "ws").mkdir()
    fixture = _mock_fixture(root)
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
    yield SimpleNamespace(root=root, port=port, fixture=fixture, config=config)
    _stop(process)


@pytest.fixture
def client(host: SimpleNamespace) -> Iterator[httpx.Client]:
    with httpx.Client(
        trust_env=False, base_url=f"http://127.0.0.1:{host.port}", timeout=60.0
    ) as opened:
        yield opened


@pytest.fixture
def session(client: httpx.Client, host: SimpleNamespace) -> Iterator[str]:
    session_id = _create_session(client, host.root / "ws", host.fixture)
    yield session_id
    client.delete(f"/sessions/{session_id}", headers=_headers())


def _upload(
    client: httpx.Client,
    session_id: str,
    data: bytes,
    *,
    name: str = "shot.png",
    content_type: str = "image/png",
) -> httpx.Response:
    return client.post(
        f"/sessions/{session_id}/attachments",
        headers={
            **_headers(),
            "X-Attachment-Name": name,
            "Content-Type": content_type,
        },
        content=data,
    )


def _stored_files(config: Path) -> list[Path]:
    root = config / "attachments"
    return sorted(path for path in root.rglob("*") if path.is_file()) if root.is_dir() else []


def _last_seq(client: httpx.Client, session_id: str) -> int:
    response = client.get(f"/sessions/{session_id}", headers=_headers())
    assert response.status_code == 200
    return int(response.json()["last_seq"])


def _entries(log: Path) -> list[dict[str, object]]:
    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline:
        if log.is_file():
            text = log.read_text(encoding="utf-8")
            if text.strip():
                return [json.loads(line) for line in text.splitlines() if line.strip()]
        time.sleep(0.05)
    raise AssertionError(f"日志没有出现：{log}")


def _payloads(log: Path, event_type: str) -> list[dict[str, object]]:
    return [
        entry["payload"]  # type: ignore[misc]
        for entry in _entries(log)
        if entry["type"] == event_type
    ]


def test_upload_returns_the_content_hash(
    client: httpx.Client, host: SimpleNamespace, session: str
) -> None:
    before = _last_seq(client, session)

    response = _upload(client, session, _PNG, name="shot.png")

    assert response.status_code == 201, response.text
    assert response.json() == {
        "id": _PNG_SHA256,
        "name": "shot.png",
        "mime": "image/png",
        "bytes": len(_PNG),
    }
    # 上传不写 durable 事件、不触发模型调用。
    assert _last_seq(client, session) == before


def test_same_bytes_are_stored_once(
    client: httpx.Client, host: SimpleNamespace, session: str
) -> None:
    before = set(_stored_files(host.config))

    unique = _PNG + b"dedupe"
    first = _upload(client, session, unique)
    second = _upload(client, session, unique, name="renamed.png")

    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"] == hashlib.sha256(unique).hexdigest()
    added = set(_stored_files(host.config)) - before
    assert len(added) == 1
    stored = next(iter(added))
    assert stored.name == hashlib.sha256(unique).hexdigest()
    assert stored.parent.name == hashlib.sha256(unique).hexdigest()[:2]
    if os.name == "posix":
        assert stat.S_IMODE(stored.stat().st_mode) == 0o600


def test_oversized_upload_leaves_no_file(
    client: httpx.Client, host: SimpleNamespace, session: str
) -> None:
    before = set(_stored_files(host.config))

    response = _upload(client, session, _PNG + b"\x00" * MAX_ATTACHMENT_BYTES)

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "ATTACHMENT_TOO_LARGE"
    assert set(_stored_files(host.config)) == before


def test_type_is_decided_by_content(client: httpx.Client, session: str) -> None:
    renamed = _upload(client, session, _TEXT, name="note.png", content_type="image/png")
    assert renamed.status_code == 201, renamed.text
    assert renamed.json()["mime"] == "text/plain; charset=utf-8"

    archive = _upload(client, session, b"RIFF\x00\x00\x00\x00WAVE", name="a.zip")
    assert archive.status_code == 415
    assert archive.json()["error"]["code"] == "ATTACHMENT_TYPE_UNSUPPORTED"


def _png(width: int, height: int) -> bytes:
    """一张真的 24 位 PNG：尺寸解析判据要读 IHDR，占位字节骗不过它。"""
    import struct
    import zlib

    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x00" * (width * 3) for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def test_upload_returns_the_image_size(
    client: httpx.Client, host: SimpleNamespace, session: str
) -> None:
    """上传时解析尺寸：201 响应与 `user/message` 里都带 `width` / `height`。"""
    image = _png(640, 480)

    response = _upload(client, session, image, name="shot.png")

    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["width"], body["height"]) == (640, 480)

    client.post(
        f"/sessions/{session}/messages",
        headers=_headers(),
        json={"content": "看图", "attachments": [body["id"]]},
    )
    _wait_until_idle(client, session)
    log = host.root / "sessions" / f"{session}.jsonl"
    message = next(item for item in _payloads(log, "user/message") if item["content"] == "看图")
    assert message["attachments"] == [body]


def test_fallback_pointer_becomes_structured_fields(
    client: httpx.Client, host: SimpleNamespace, session: str
) -> None:
    """`~fb-<id>-<ext>` 后缀只活在协议里：落盘前剥掉，换成结构化字段。"""
    fallback = _upload(client, session, _png(320, 240), name="shot.png").json()
    webp = b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP"

    response = _upload(
        client,
        session,
        webp,
        name=f"shot.webp~fb-{fallback['id']}-png",
        content_type="image/webp",
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["name"] == "shot.webp"
    assert body["fallback_id"] == fallback["id"]
    assert body["fallback_mime"] == "image/png"

    client.post(
        f"/sessions/{session}/messages",
        headers=_headers(),
        json={"content": "看图", "attachments": [body["id"]]},
    )
    _wait_until_idle(client, session)
    log = host.root / "sessions" / f"{session}.jsonl"
    message = next(item for item in _payloads(log, "user/message") if item["content"] == "看图")
    assert message["attachments"] == [body]
    assert "~fb-" not in log.read_text(encoding="utf-8")


def test_unknown_image_bytes_are_rejected(client: httpx.Client, session: str) -> None:
    """BMP 之类「像图片」的字节不按文本收下，也不落盘。"""
    bmp = b"BM" + b"\x00" * 62

    response = _upload(client, session, bmp, name="shot.bmp", content_type="image/bmp")

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "ATTACHMENT_TYPE_UNSUPPORTED"


def test_bytes_that_are_not_utf8_are_rejected(client: httpx.Client, session: str) -> None:
    response = _upload(client, session, b"\xff\xfe\xfd\xfc", name="broken.txt")

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "ATTACHMENT_TYPE_UNSUPPORTED"


def test_filename_does_not_become_a_path(
    client: httpx.Client, host: SimpleNamespace, session: str
) -> None:
    response = _upload(client, session, _TEXT, name="../../etc/passwd")

    assert response.status_code == 201, response.text
    assert response.json()["name"] == "passwd"
    assert list(host.config.rglob("passwd")) == []


def test_a_missing_name_is_rejected(client: httpx.Client, session: str) -> None:
    response = client.post(
        f"/sessions/{session}/attachments",
        headers={**_headers(), "Content-Type": "image/png"},
        content=_PNG,
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"


def test_message_records_attachment_metadata_only(
    client: httpx.Client, host: SimpleNamespace, session: str
) -> None:
    uploaded = _upload(client, session, _PNG).json()

    accepted = client.post(
        f"/sessions/{session}/messages",
        headers=_headers(),
        json={"content": "看图", "attachments": [uploaded["id"]]},
    )

    assert accepted.status_code == 202, accepted.text
    _wait_until_idle(client, session)
    log = host.root / "sessions" / f"{session}.jsonl"
    message = _payloads(log, "user/message")[0]
    assert message["content"] == "看图"
    assert message["attachments"] == [uploaded]
    line = log.read_text(encoding="utf-8")
    assert "base64" not in line and "data:" not in line


def test_attachments_only_message_starts_a_turn(
    client: httpx.Client, host: SimpleNamespace, session: str
) -> None:
    uploaded = _upload(client, session, _TEXT, name="note.txt").json()

    accepted = client.post(
        f"/sessions/{session}/messages",
        headers=_headers(),
        json={"content": "", "attachments": [uploaded["id"]]},
    )

    assert accepted.status_code == 202, accepted.text
    _wait_until_idle(client, session)
    log = host.root / "sessions" / f"{session}.jsonl"
    message = _payloads(log, "user/message")[0]
    assert message["content"] == ""
    assert message["attachments"] == [uploaded]


def test_unknown_attachment_rejects_the_whole_message(client: httpx.Client, session: str) -> None:
    before = _last_seq(client, session)

    response = client.post(
        f"/sessions/{session}/messages",
        headers=_headers(),
        json={"content": "看图", "attachments": ["0" * 64]},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"
    assert _last_seq(client, session) == before


def test_attachments_are_scoped_to_their_session(
    client: httpx.Client, host: SimpleNamespace, session: str
) -> None:
    other = _create_session(client, host.root / "ws", host.fixture)
    try:
        uploaded = _upload(client, session, _PNG).json()
        response = client.post(
            f"/sessions/{other}/messages",
            headers=_headers(),
            json={"attachments": [uploaded["id"]]},
        )
    finally:
        client.delete(f"/sessions/{other}", headers=_headers())

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"


def test_at_most_four_attachments_per_message(client: httpx.Client, session: str) -> None:
    uploaded = _upload(client, session, _PNG).json()

    response = client.post(
        f"/sessions/{session}/messages",
        headers=_headers(),
        json={"attachments": [uploaded["id"]] * 5},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"


def test_the_queue_keeps_the_attachments(tmp_path: Path) -> None:
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _slow_fixture(workspace, tmp_path)
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=30.0
        ) as client:
            session_id = _create_session(client, workspace, fixture, approval="auto")
            log = session_dir / f"{session_id}.jsonl"
            client.post(
                f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第一句"}
            )
            _wait_for_log(log, '"tool/call"')
            uploaded = _upload(client, session_id, _PNG).json()
            queued = client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "第二句", "attachments": [uploaded["id"]]},
            )
            assert queued.status_code == 202, queued.text
            assert queued.json()["queued"] is True
            _wait_until_idle(client, session_id)

            # skill-config 之后每条用户消息前会多一条 user 角色的 <system-reminder>，
            # 所以按「这一句说什么」定位，而不是按下标（下标会随技能注入漂移）。
            messages = _payloads(log, "user/message")
            queued_message = next(m for m in messages if m["content"] == "第二句")
            assert queued_message["attachments"] == [uploaded]
    finally:
        _stop(process)


def test_snapshot_carries_the_attachment_metadata(client: httpx.Client, session: str) -> None:
    uploaded = _upload(client, session, _PNG).json()
    client.post(
        f"/sessions/{session}/messages",
        headers=_headers(),
        json={"content": "看图", "attachments": [uploaded["id"]]},
    )
    _wait_until_idle(client, session)

    with client.stream(
        "GET", f"/sessions/{session}/events?snapshot=1", headers=_headers()
    ) as response:
        first = _next_frame(response.iter_lines())
    assert first["event"] == "snapshot"
    snapshot = json.loads(first["data"])
    user_messages = [message for message in snapshot["messages"] if message["role"] == "user"]
    # 同一条链路上还可能有技能注入的 <system-reminder>（也是 user 角色），按内容定位这条消息。
    attached = next(message for message in user_messages if message["content"] == "看图")
    assert attached["attachments"] == [uploaded]


def test_the_attachment_route_is_post_only(client: httpx.Client, session: str) -> None:
    for method in ("GET", "HEAD"):
        response = client.request(method, f"/sessions/{session}/attachments", headers=_headers())
        assert response.status_code == 405
        assert "POST" in response.headers.get("Allow", "")

    missing = client.post(
        "/sessions/" + "0" * 32 + "/attachments",
        headers={**_headers(), "X-Attachment-Name": "shot.png"},
        content=_PNG,
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "SESSION_NOT_FOUND"
