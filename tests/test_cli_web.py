"""seam ⑥：`minihns web` 控制面黑盒判据（C1）。

真起子进程 + 真 HTTP：用户令牌与服务令牌只走环境变量，端口取空闲端口，进程在 finally 里收掉。
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import httpx
import pytest

from cli_blackbox import _cli, _cli_process

WEB_TOKEN = "web-test-token-" + "w" * 32
SERVICE_TOKEN = "h1-test-token-" + "s" * 32


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _env(
    *,
    web: str | None = WEB_TOKEN,
    service: str | None = SERVICE_TOKEN,
    extra: dict[str, str] | None = None,
) -> dict[str, str]:
    env = dict(os.environ)
    for key in ("MINIHNS_WEB_TOKEN", "MINIHNS_WEB_TOKEN_PREVIOUS", "MINIHNS_HOST_TOKEN"):
        env.pop(key, None)
    if web is not None:
        env["MINIHNS_WEB_TOKEN"] = web
    if service is not None:
        env["MINIHNS_HOST_TOKEN"] = service
    if extra:
        env.update(extra)
    return env


def _port_listening(port: int) -> bool:
    with socket.socket() as sock:
        sock.settimeout(0.2)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def _wait_for_port(port: int, timeout: float = 25.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _port_listening(port):
            return
        time.sleep(0.05)
    pytest.fail(f"端口 {port} 没有在超时内开始监听")


def _stop(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        process.wait(timeout=10)
        return
    process.terminate()
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=10)


def _start_host(cwd: Path, port: int) -> subprocess.Popen[str]:
    creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    return _cli_process(
        "host",
        "--http",
        "--port",
        str(port),
        cwd=cwd,
        env=_env(web=None),
        creationflags=creationflags,
    )


def _start_web(
    cwd: Path, port: int, upstream: str, *extra: str, env: dict[str, str] | None = None
) -> subprocess.Popen[str]:
    creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    return _cli_process(
        "web",
        "--port",
        str(port),
        "--upstream",
        upstream,
        *extra,
        cwd=cwd,
        env=_env() if env is None else env,
        creationflags=creationflags,
    )


def _user_headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {WEB_TOKEN}"}
    if extra:
        headers.update(extra)
    return headers


@pytest.fixture
def web_stack(tmp_path: Path) -> Iterator[tuple[int, int]]:
    """真 host + 真 web：返回 (host_port, web_port)。"""
    host_port = _free_port()
    web_port = _free_port()
    host = _start_host(tmp_path, host_port)
    web = _start_web(tmp_path, web_port, f"http://127.0.0.1:{host_port}")
    try:
        _wait_for_port(host_port)
        _wait_for_port(web_port)
        yield host_port, web_port
    finally:
        _stop(web)
        _stop(host)


class _RecordingUpstream:
    """记录型上游桩：只记请求（方法/路径/头/正文），回固定 JSON，可选 SSE 流。

    桩只服务单元测试，不算完成判据（ADR-0024）；行为一致性另用真 host 判。
    """

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.sse_frames: list[bytes] = []
        self.sse_delay = 0.0
        self.active_streams = 0
        self._lock = threading.Lock()
        recorder = self

        class _Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _record(self) -> tuple[str, bytes]:
                length = int(self.headers.get("content-length", "0") or "0")
                body = self.rfile.read(length) if length else b""
                with recorder._lock:
                    recorder.requests.append(
                        {
                            "method": self.command,
                            "path": self.path,
                            "headers": {k.lower(): v for k, v in self.headers.items()},
                            "body": body,
                        }
                    )
                return self.path, body

            def _json(self) -> None:
                self._record()
                encoded = json.dumps({"ok": True}).encode()
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(encoded)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(encoded)

            do_GET = _json
            do_POST = _json
            do_PUT = _json
            do_PATCH = _json
            do_DELETE = _json
            do_OPTIONS = _json

            def do_HEAD(self) -> None:
                self._json()

            def log_message(self, *args: Any) -> None:
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def port(self) -> int:
        return int(self._server.server_address[1])

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def __enter__(self) -> _RecordingUpstream:
        self._thread.start()
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._server.shutdown()
        self._server.server_close()


def _assert_bad_start(
    tmp_path: Path,
    port: int,
    *args: str,
    env: dict[str, str],
    detail: str,
) -> None:
    result = _cli("web", "--port", str(port), *args, cwd=tmp_path, env=env)
    assert result.returncode == 2, (result.stdout, result.stderr)
    assert detail in result.stderr, result.stderr
    if 1 <= port <= 65535:
        assert not _port_listening(port)
    assert list(tmp_path.rglob("*.jsonl")) == []


def _upstream() -> str:
    return f"http://127.0.0.1:{_free_port()}"


# 1.1 坏启动全形状：退出码 2 + stderr detail + 端口未监听 + 无日志文件。


def test_missing_web_token_exits_before_bind(tmp_path: Path) -> None:
    port = _free_port()
    _assert_bad_start(
        tmp_path,
        port,
        "--upstream",
        _upstream(),
        env=_env(web=None),
        detail="MINIHNS_WEB_TOKEN",
    )


def test_short_web_token_is_rejected(tmp_path: Path) -> None:
    port = _free_port()
    _assert_bad_start(
        tmp_path,
        port,
        "--upstream",
        _upstream(),
        env=_env(web="short"),
        detail="MINIHNS_WEB_TOKEN",
    )


def test_previous_token_must_be_long_and_distinct(tmp_path: Path) -> None:
    port = _free_port()
    _assert_bad_start(
        tmp_path,
        port,
        "--upstream",
        _upstream(),
        env=_env(extra={"MINIHNS_WEB_TOKEN_PREVIOUS": "short"}),
        detail="MINIHNS_WEB_TOKEN_PREVIOUS",
    )
    _assert_bad_start(
        tmp_path,
        port,
        "--upstream",
        _upstream(),
        env=_env(extra={"MINIHNS_WEB_TOKEN_PREVIOUS": WEB_TOKEN}),
        detail="MINIHNS_WEB_TOKEN_PREVIOUS",
    )


def test_service_token_is_required(tmp_path: Path) -> None:
    port = _free_port()
    _assert_bad_start(
        tmp_path,
        port,
        "--upstream",
        _upstream(),
        env=_env(service=None),
        detail="MINIHNS_HOST_TOKEN",
    )
    _assert_bad_start(
        tmp_path,
        port,
        "--upstream",
        _upstream(),
        env=_env(service="short"),
        detail="MINIHNS_HOST_TOKEN",
    )


def test_upstream_shape_is_validated(tmp_path: Path) -> None:
    port = _free_port()
    for bad in (
        "127.0.0.1:19410",
        "http://127.0.0.1:19410/sessions",
        "http://127.0.0.1:19410?x=1",
        "ftp://127.0.0.1:19410",
    ):
        _assert_bad_start(
            tmp_path,
            port,
            "--upstream",
            bad,
            env=_env(),
            detail="--upstream",
        )


def test_port_and_host_bounds_are_validated(tmp_path: Path) -> None:
    _assert_bad_start(
        tmp_path,
        70000,
        "--upstream",
        _upstream(),
        env=_env(),
        detail="--port",
    )
    _assert_bad_start(
        tmp_path,
        _free_port(),
        "--host",
        "0.0.0.0",
        "--upstream",
        _upstream(),
        env=_env(),
        detail="--host",
    )
    _assert_bad_start(
        tmp_path,
        _free_port(),
        "--host",
        "example.com",
        "--upstream",
        _upstream(),
        env=_env(),
        detail="--host",
    )


def test_non_loopback_requires_tls(tmp_path: Path) -> None:
    _assert_bad_start(
        tmp_path,
        _free_port(),
        "--host",
        "192.168.1.5",
        "--upstream",
        _upstream(),
        env=_env(),
        detail="TLS",
    )


def test_tls_material_must_pair_and_load(tmp_path: Path) -> None:
    cert = tmp_path / "cert.pem"
    cert.write_text("not a certificate", encoding="utf-8")
    _assert_bad_start(
        tmp_path,
        _free_port(),
        "--tls-cert",
        str(cert),
        "--upstream",
        _upstream(),
        env=_env(),
        detail="--tls-cert",
    )
    key = tmp_path / "key.pem"
    key.write_text("not a key", encoding="utf-8")
    _assert_bad_start(
        tmp_path,
        _free_port(),
        "--tls-cert",
        str(cert),
        "--tls-key",
        str(key),
        "--upstream",
        _upstream(),
        env=_env(),
        detail="TLS",
    )


def test_static_dir_and_trusted_host_are_validated(tmp_path: Path) -> None:
    empty = tmp_path / "static"
    empty.mkdir()
    _assert_bad_start(
        tmp_path,
        _free_port(),
        "--static-dir",
        str(empty),
        "--upstream",
        _upstream(),
        env=_env(),
        detail="index.html",
    )
    _assert_bad_start(
        tmp_path,
        _free_port(),
        "--trusted-host",
        "bad host",
        "--upstream",
        _upstream(),
        env=_env(),
        detail="--trusted-host",
    )


def test_bind_failure_exits_two(tmp_path: Path) -> None:
    with socket.socket() as occupied:
        occupied.bind(("127.0.0.1", 0))
        occupied.listen()
        port = int(occupied.getsockname()[1])
        result = _cli(
            "web",
            "--port",
            str(port),
            "--upstream",
            _upstream(),
            cwd=tmp_path,
            env=_env(),
        )
    assert result.returncode == 2, (result.stdout, result.stderr)
    assert "绑定失败" in result.stderr


# 1.3 好启动后 `/api/health` 与直连 host `/health` 逐字节相同。


def test_api_health_matches_direct_host(web_stack: tuple[int, int]) -> None:
    host_port, web_port = web_stack
    direct = httpx.get(f"http://127.0.0.1:{host_port}/health", trust_env=False, timeout=5)
    assert direct.status_code == 200
    via = httpx.get(
        f"http://127.0.0.1:{web_port}/api/health",
        headers=_user_headers(),
        trust_env=False,
        timeout=5,
    )
    assert via.status_code == 200, via.text
    assert via.content == direct.content


# 1.5 上游只收到服务端语义：Host / Authorization 被改写，浏览器语义与转发头不存在。


def test_upstream_sees_only_server_side_semantics(tmp_path: Path) -> None:
    with _RecordingUpstream() as upstream:
        web_port = _free_port()
        web = _start_web(tmp_path, web_port, upstream.base_url)
        try:
            _wait_for_port(web_port)
            response = httpx.get(
                f"http://127.0.0.1:{web_port}/api/sessions?from=3",
                headers=_user_headers(
                    {
                        "Origin": f"http://127.0.0.1:{web_port}",
                        "Sec-Fetch-Site": "same-origin",
                        "X-Forwarded-For": "203.0.113.9",
                    }
                ),
                trust_env=False,
                timeout=5,
            )
            assert response.status_code == 200, response.text
            assert len(upstream.requests) == 1
            seen = upstream.requests[0]
            assert seen["path"] == "/sessions?from=3"
            headers = seen["headers"]
            assert headers["host"] == f"127.0.0.1:{upstream.port}"
            assert headers["authorization"] == f"Bearer {SERVICE_TOKEN}"
            for absent in (
                "origin",
                "sec-fetch-site",
                "x-forwarded-for",
                "x-forwarded-proto",
                "x-forwarded-host",
            ):
                assert absent not in headers
            assert WEB_TOKEN not in json.dumps(
                {"path": seen["path"], "headers": headers, "body": seen["body"].decode()}
            )
        finally:
            _stop(web)
