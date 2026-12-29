"""seam ⑥：会话工作区工件只读端点（A②）。真子进程 + 真 HTTP；异常路径用裸 socket。

工件是**原字节**服务（不经文本模式），所以夹具一律 `newline="\\n"` 写、断言一律把 CRLF 归一成
`\\n` 再比：判据钉的是内容，不钉宿主平台的换行风格。
"""

from __future__ import annotations

import socket
import sys
from pathlib import Path

import httpx
import pytest

from cli_blackbox import _cli
from mini_harness.events.writer import EventLog
from test_cli_host import HOST_TOKEN, _free_port, _headers, _start_host, _stop, _wait_for_health

AUTH = {"Authorization": f"Bearer {HOST_TOKEN}"}


def _raw(port: int, path: str, method: str = "GET") -> tuple[int, dict[str, str], bytes]:
    request = (
        f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n"
        f"Authorization: Bearer {HOST_TOKEN}\r\n\r\n"
    )
    with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
        sock.sendall(request.encode("ascii"))
        chunks: list[bytes] = []
        while True:
            data = sock.recv(65536)
            if not data:
                break
            chunks.append(data)
    head, _, body = b"".join(chunks).partition(b"\r\n\r\n")
    lines = head.split(b"\r\n")
    status = int(lines[0].split()[1])
    headers: dict[str, str] = {}
    for line in lines[1:]:
        name, _, value = line.partition(b":")
        headers[name.decode("ascii").lower()] = value.strip().decode("ascii")
    return status, headers, body


def _fixture(base: Path) -> Path:
    fixture = base / "fixture.json"
    fixture.write_text('[{"content":"收到","finish_reason":"stop"}]', encoding="utf-8")
    return fixture


def _start_mock_host(base: Path, port: int, workspace: Path, session_dir: Path):
    process = _start_host(
        base,
        port,
        HOST_TOKEN,
        "--provider",
        "mock",
        "--fixture",
        str(_fixture(base)),
        "--workspace",
        str(workspace),
        "--session-dir",
        str(session_dir),
    )
    _wait_for_health(port)
    return process


def _create_session(port: int) -> str:
    with httpx.Client(trust_env=False, timeout=10) as client:
        response = client.post(f"http://127.0.0.1:{port}/sessions", json={}, headers=_headers())
    assert response.status_code == 201, response.text
    return str(response.json()["session_id"])


def _url(port: int, session_id: str, path: str) -> str:
    return f"http://127.0.0.1:{port}/sessions/{session_id}/artifacts/{path}"


def test_artifacts_require_a_token(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    sessions = tmp_path / "sessions"
    sessions.mkdir()
    port = _free_port()
    process = _start_mock_host(tmp_path, port, ws, sessions)
    try:
        session_id = _create_session(port)
        (ws / "a.md").write_text("hello\n", encoding="utf-8", newline="\n")
        with httpx.Client(trust_env=False, timeout=10) as client:
            assert client.get(_url(port, session_id, "a.md")).status_code == 401
            assert client.get(_url(port, session_id, "a.md"), headers=_headers()).status_code == 200
    finally:
        _stop(process)


def test_live_and_ended_sessions_serve_their_own_workspaces(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    sessions = tmp_path / "sessions"
    sessions.mkdir()
    port = _free_port()
    process = _start_mock_host(tmp_path, port, ws, sessions)
    try:
        session_id = _create_session(port)
        # `newline="\n"`：文本模式在 Windows 会把 `\n` 翻成 `\r\n`，端点回的是磁盘字节，
        # 判据就会差一个字节（Content-Length 与正文一起偏）。
        (ws / "a.md").write_text("hello\n", encoding="utf-8", newline="\n")
        with httpx.Client(trust_env=False, timeout=10) as client:
            response = client.get(_url(port, session_id, "a.md"), headers=_headers())
            assert response.status_code == 200
            assert response.text.replace("\r\n", "\n") == "hello\n"
            assert client.get(_url(port, "0" * 32, "a.md"), headers=_headers()).status_code == 404
    finally:
        _stop(process)

    # 已结束会话：run 写日志，host 用**不同**的 --workspace 启动，只能靠索引分支读到。
    ws2 = tmp_path / "ws2"
    ws2.mkdir()
    other = tmp_path / "other"
    other.mkdir()
    run = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(_fixture(tmp_path)),
        "--workspace",
        str(ws2),
        "--session-dir",
        str(sessions),
        cwd=tmp_path,
    )
    assert run.returncode == 0, run.stderr
    (ws2 / "out.md").write_text("done\n", encoding="utf-8", newline="\n")
    ended = next(path.stem for path in sessions.glob("*.jsonl") if path.stem != session_id)

    port2 = _free_port()
    process2 = _start_mock_host(tmp_path, port2, other, sessions)
    try:
        with httpx.Client(trust_env=False, timeout=10) as client:
            response = client.get(_url(port2, ended, "out.md"), headers=_headers())
            assert response.status_code == 200
            assert response.text.replace("\r\n", "\n") == "done\n"
    finally:
        _stop(process2)


@pytest.mark.skipif(sys.platform == "win32", reason="符号链接在 Windows 需要额外权限")
def test_a_symlinked_workspace_root_is_resolved(tmp_path: Path) -> None:
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real)
    sessions = tmp_path / "sessions"
    sessions.mkdir()
    port = _free_port()
    process = _start_mock_host(tmp_path, port, link, sessions)
    try:
        session_id = _create_session(port)
        (real / "link.md").write_text("via-link\n", encoding="utf-8", newline="\n")
        with httpx.Client(trust_env=False, timeout=10) as client:
            response = client.get(_url(port, session_id, "link.md"), headers=_headers())
            assert response.status_code == 200
            assert response.text.replace("\r\n", "\n") == "via-link\n"
    finally:
        _stop(process)


def test_an_indexed_session_without_a_workspace_is_not_found(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    sessions.mkdir()
    log = EventLog.create(sessions, "e" * 32)
    assert isinstance(log, EventLog)
    log.append("session/start", {"entry": "run"})
    log.append("session/end", {})
    port = _free_port()
    process = _start_mock_host(tmp_path, port, tmp_path, sessions)
    try:
        with httpx.Client(trust_env=False, timeout=10) as client:
            response = client.get(_url(port, "e" * 32, "a.md"), headers=_headers())
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "SESSION_NOT_FOUND"
    finally:
        _stop(process)


def test_paths_are_fenced_and_session_logs_are_denied(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "docs").mkdir()
    (ws / "docs" / "a.md").write_text("ok\n", encoding="utf-8", newline="\n")
    sessions = ws / ".sessions"
    sessions.mkdir()
    (tmp_path / "secret.txt").write_text("TOPSECRET", encoding="utf-8")
    port = _free_port()
    process = _start_mock_host(tmp_path, port, ws, sessions)
    try:
        session_id = _create_session(port)
        cases = [
            "/sessions/{}/artifacts/..%2f..%2fsecret.txt",
            "/sessions/{}/artifacts//x",
            "/sessions/{}/artifacts/a.md/",
            "/sessions/{}/artifacts/a%00b.md",
        ]
        for template in cases:
            status, _, body = _raw(port, template.format(session_id))
            assert status == 400, (template, status, body)
            assert b"TOPSECRET" not in body

        logs = sessions / f"{session_id}.jsonl"
        assert logs.is_file()
        status, _, body = _raw(
            port, f"/sessions/{session_id}/artifacts/.sessions/{session_id}.jsonl"
        )
        assert status == 403
        assert b"session/start" not in body

        with httpx.Client(trust_env=False, timeout=10) as client:
            missing = client.get(_url(port, session_id, "a-missing.md"), headers=_headers())
            assert missing.status_code == 404
            assert missing.json()["error"]["code"] == "ARTIFACT_NOT_FOUND"
            directory = client.get(_url(port, session_id, "docs"), headers=_headers())
            assert directory.status_code == 404
            empty = client.get(
                f"http://127.0.0.1:{port}/sessions/{session_id}/artifacts", headers=_headers()
            )
            assert empty.status_code == 404
            assert empty.json()["error"]["code"] == "ARTIFACT_NOT_FOUND"
    finally:
        _stop(process)


@pytest.mark.skipif(sys.platform == "win32", reason="符号链接在 Windows 需要额外权限")
def test_a_symlink_outside_the_workspace_is_rejected(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    sessions = tmp_path / "sessions"
    sessions.mkdir()
    (tmp_path / "secret.txt").write_text("TOPSECRET", encoding="utf-8")
    (ws / "leak.txt").symlink_to(tmp_path / "secret.txt")
    port = _free_port()
    process = _start_mock_host(tmp_path, port, ws, sessions)
    try:
        session_id = _create_session(port)
        status, _, body = _raw(port, f"/sessions/{session_id}/artifacts/leak.txt")
        assert status == 400
        assert b"TOPSECRET" not in body
    finally:
        _stop(process)


def test_media_types_and_headers(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    (ws / "img").mkdir(parents=True)
    sessions = tmp_path / "sessions"
    sessions.mkdir()
    (ws / "a.md").write_text("# hi\n", encoding="utf-8", newline="\n")
    (ws / "page.html").write_text("<script>alert(1)</script>", encoding="utf-8")
    (ws / "pic.svg").write_text("<svg/>", encoding="utf-8")
    (ws / ".env").write_text("SECRET=1\n", encoding="utf-8", newline="\n")
    (ws / "Makefile").write_text("all:\n", encoding="utf-8", newline="\n")
    (ws / "img" / "x.png").write_bytes(b"PNGDATA")
    (ws / "raw.bin").write_bytes(b"BINARY")
    port = _free_port()
    process = _start_mock_host(tmp_path, port, ws, sessions)
    try:
        session_id = _create_session(port)
        with httpx.Client(trust_env=False, timeout=10) as client:
            for name in ("a.md", "page.html", "pic.svg", ".env", "Makefile"):
                response = client.get(_url(port, session_id, name), headers=_headers())
                assert response.status_code == 200, name
                assert response.headers["content-type"] == "text/plain; charset=utf-8", name
                assert response.headers["x-content-type-options"] == "nosniff"
                assert response.headers["content-security-policy"] == "sandbox"
                assert response.headers["cache-control"] == "no-store"

            image = client.get(_url(port, session_id, "img/x.png"), headers=_headers())
            assert image.status_code == 200
            assert image.headers["content-type"] == "image/png"

            unsupported = client.get(_url(port, session_id, "raw.bin"), headers=_headers())
            assert unsupported.status_code == 415
            assert unsupported.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"

        status, headers, body = _raw(port, f"/sessions/{session_id}/artifacts/a.md", "HEAD")
        assert status == 200
        assert body == b""
        assert headers["content-length"] == str(len("# hi\n"))
    finally:
        _stop(process)


def test_methods_and_zero_writes(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    sessions = tmp_path / "sessions"
    sessions.mkdir()
    (ws / "a.md").write_text("hello\n", encoding="utf-8", newline="\n")
    port = _free_port()
    process = _start_mock_host(tmp_path, port, ws, sessions)
    try:
        session_id = _create_session(port)
        with httpx.Client(trust_env=False, timeout=10) as client:
            base = f"http://127.0.0.1:{port}"
            before = client.get(f"{base}/sessions", headers=_headers()).json()["sessions"]
            before_count = len(list(sessions.iterdir()))

            assert client.post(_url(port, session_id, "a.md")).status_code == 401
            denied = client.post(_url(port, session_id, "a.md"), headers=_headers())
            assert denied.status_code == 405
            assert denied.text == ""
            assert denied.headers["allow"] == "GET, HEAD"

            for _ in range(3):
                assert (
                    client.get(_url(port, session_id, "a.md"), headers=_headers()).status_code
                    == 200
                )

            after = client.get(f"{base}/sessions", headers=_headers()).json()["sessions"]
            assert len(list(sessions.iterdir())) == before_count
            assert after == before
    finally:
        _stop(process)
