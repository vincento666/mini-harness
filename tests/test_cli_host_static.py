"""seam ⑥：`host --static-dir` 的只读静态资源判据（A①）。

真子进程 + 真 HTTP 或裸 socket。裸 socket 用于三件 httpx 会替我们「修正」的事：
重复斜杠、编码斜杠、HEAD 的 wire 上是否有 body。

静态文件按**原字节**服务，所以夹具一律 `newline="\\n"` 写、断言的读侧把 CRLF 归一成 `\\n`：
`content-length` 那一条仍钉死字节数（LF 三字节的假设没有放宽）。
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
from pathlib import Path

import httpx
import pytest

from cli_blackbox import _cli
from test_cli_host import HOST_TOKEN, _free_port, _headers, _start_host, _stop, _wait_for_health


def _static_root(base: Path) -> Path:
    root = base / "static"
    (root / "assets" / "langs").mkdir(parents=True)
    # 结尾带 `\n` 的资产一律 `newline="\n"`：Windows 的文本模式会写成 CRLF，
    # 而静态端点回的是磁盘字节，判据就会多出一个 `\r`。
    (root / "index.html").write_text("<html>shell-fixture</html>", encoding="utf-8", newline="\n")
    (root / "assets" / "app.js").write_text("console.log('ok')\n", encoding="utf-8", newline="\n")
    (root / "assets" / "langs" / "zh.js").write_text(
        "console.log('zh')\n", encoding="utf-8", newline="\n"
    )
    (root / "assets" / "x.bin").write_bytes(b"BINARY")
    (root / "favicon.svg").write_text("<svg/>", encoding="utf-8", newline="\n")
    (root / "manifest.webmanifest").write_text('{"name":"fixture"}', encoding="utf-8", newline="\n")
    (base / "secret.txt").write_text("TOPSECRET", encoding="utf-8", newline="\n")
    return root


def _raw(port: int, method: str, path: str) -> tuple[int, dict[str, str], bytes]:
    request = f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n\r\n"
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


def _run_host(port: int, static_root: Path, session_dir: Path):
    process = _start_host(
        static_root.parent,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(session_dir),
        "--static-dir",
        str(static_root),
    )
    _wait_for_health(port)
    return process


def _bad_static_dir_start(
    base: Path, static_dir: Path, port: int
) -> subprocess.CompletedProcess[str]:
    return _cli(
        "host",
        "--http",
        "--port",
        str(port),
        "--session-dir",
        str(base / "sessions"),
        "--static-dir",
        str(static_dir),
        cwd=base,
        env={**os.environ, "MINIHNS_HOST_TOKEN": HOST_TOKEN},
    )


def test_without_the_flag_static_paths_stay_unauthorized(tmp_path: Path) -> None:
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(tmp_path / "sessions"))
    try:
        _wait_for_health(port)
        with httpx.Client(trust_env=False, base_url=f"http://127.0.0.1:{port}") as client:
            assert client.get("/").status_code == 401
            assert client.get("/assets/app.js").status_code == 401
            assert client.get("/health").status_code == 200
    finally:
        _stop(process)


def test_static_assets_are_served_without_a_token(tmp_path: Path) -> None:
    root = _static_root(tmp_path)
    port = _free_port()
    process = _run_host(port, root, tmp_path / "sessions")
    try:
        with httpx.Client(trust_env=False, base_url=f"http://127.0.0.1:{port}") as client:
            index = client.get("/")
            assert index.status_code == 200
            assert index.headers["content-type"] == "text/html; charset=utf-8"
            assert index.headers["x-content-type-options"] == "nosniff"
            assert index.headers["cache-control"] == "no-store"
            assert index.text == "<html>shell-fixture</html>"

            script = client.get("/assets/app.js")
            assert script.status_code == 200
            assert script.headers["content-type"] == "text/javascript; charset=utf-8"
            assert script.text.replace("\r\n", "\n") == "console.log('ok')\n"

            nested = client.get("/assets/langs/zh.js")
            assert nested.status_code == 200
            assert nested.headers["content-type"] == "text/javascript; charset=utf-8"

            assert client.get("/favicon.svg").status_code == 200
            manifest = client.get("/manifest.webmanifest")
            assert manifest.status_code == 200
            assert manifest.headers["content-type"] == "application/manifest+json"

        status, headers, body = _raw(port, "HEAD", "/")
        assert status == 200
        assert body == b""
        assert headers["content-length"] == str(len("<html>shell-fixture</html>"))
    finally:
        _stop(process)


def test_static_paths_still_enforce_source_fences(tmp_path: Path) -> None:
    root = _static_root(tmp_path)
    port = _free_port()
    process = _run_host(port, root, tmp_path / "sessions")
    try:
        with httpx.Client(trust_env=False, base_url=f"http://127.0.0.1:{port}") as client:
            assert client.get("/", headers={"Origin": "https://evil.example"}).status_code == 403
            assert client.get("/", headers={"Origin": "null"}).status_code == 403
            assert client.get("/", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    finally:
        _stop(process)


def test_the_exemption_does_not_widen_to_api_or_other_methods(tmp_path: Path) -> None:
    root = _static_root(tmp_path)
    port = _free_port()
    process = _run_host(port, root, tmp_path / "sessions")
    try:
        with httpx.Client(trust_env=False, base_url=f"http://127.0.0.1:{port}") as client:
            assert client.get("/sessions").status_code == 401
            assert client.get("/sessions", headers=_headers()).status_code == 200
            assert client.get("/nope").status_code == 401
            assert client.get("/assets").status_code == 401
            assert client.get("/assets/").status_code == 401

            no_token = client.post("/assets/app.js")
            assert no_token.status_code == 401

            with_token = client.post("/assets/app.js", headers=_headers())
            assert with_token.status_code == 405
            assert with_token.text == ""
            assert with_token.headers["allow"] == "GET, HEAD"

        assert _raw(port, "GET", "/assets//x")[0] == 404
        assert _raw(port, "GET", "/assets/app.js/")[0] == 404
    finally:
        _stop(process)


def test_traversal_and_unknown_extensions_are_rejected(tmp_path: Path) -> None:
    root = _static_root(tmp_path)
    port = _free_port()
    process = _run_host(port, root, tmp_path / "sessions")
    try:
        status, _, body = _raw(port, "GET", "/assets/..%2f..%2fsecret.txt")
        assert status == 404
        assert b"TOPSECRET" not in body

        assert _raw(port, "GET", "/assets/x.bin")[0] == 404
        assert _raw(port, "GET", "/assets/nope.js")[0] == 404
    finally:
        _stop(process)


@pytest.mark.skipif(sys.platform == "win32", reason="符号链接在 Windows 需要额外权限")
def test_a_symlink_outside_the_root_is_rejected(tmp_path: Path) -> None:
    root = _static_root(tmp_path)
    (root / "assets" / "leak.txt").symlink_to(tmp_path / "secret.txt")
    port = _free_port()
    process = _run_host(port, root, tmp_path / "sessions")
    try:
        status, _, body = _raw(port, "GET", "/assets/leak.txt")
        assert status == 404
        assert b"TOPSECRET" not in body
    finally:
        _stop(process)


def test_a_bad_static_dir_fails_before_binding(tmp_path: Path) -> None:
    port = _free_port()
    missing = tmp_path / "missing"
    a_file = tmp_path / "a-file"
    a_file.write_text("x", encoding="utf-8")
    empty = tmp_path / "empty"
    empty.mkdir()

    for bad in (missing, a_file, empty):
        result = _bad_static_dir_start(tmp_path, bad, port)
        assert result.returncode == 2, result.stderr
        assert "INVALID_ARGUMENT" in result.stderr
        assert not (tmp_path / "sessions").exists()

    # 端口先被占住：若校验晚于 bind，stderr 会是绑定失败；现在必须是静态目录错误。
    with socket.socket() as holder:
        holder.bind(("127.0.0.1", port))
        holder.listen()
        result = _bad_static_dir_start(tmp_path, missing, port)
    assert result.returncode == 2
    assert "--static-dir" in result.stderr
    assert "绑定失败" not in result.stderr


@pytest.mark.skipif(sys.platform == "win32", reason="符号链接在 Windows 需要额外权限")
def test_an_index_symlink_escaping_the_root_is_a_startup_error(tmp_path: Path) -> None:
    root = _static_root(tmp_path)
    (root / "index.html").unlink()
    (root / "index.html").symlink_to(tmp_path / "secret.txt")
    result = _bad_static_dir_start(tmp_path, root, _free_port())
    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr
    assert "--static-dir" in result.stderr
