"""seam ⑥：host 的远程传输基线（绑定/TLS/信任栅栏/token/限额/固定工作区）。"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

from cli_blackbox import _cli, _cli_process
from mini_harness.events import read_events

HOST_TOKEN = "remote-test-token-" + "x" * 32
PREVIOUS_TOKEN = "remote-previous-token-" + "y" * 32
MACOS = sys.platform == "darwin"
BWRAP = shutil.which("bwrap")
WRITE_DENY_AVAILABLE = MACOS or bool(BWRAP)
pytestmark = pytest.mark.skipif(
    not WRITE_DENY_AVAILABLE, reason="远程门槛需要一个可用的 OS 写拒绝后端"
)


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _host_env(**overrides: str) -> dict[str, str]:
    env = dict(os.environ)
    env["MINIHNS_HOST_TOKEN"] = HOST_TOKEN
    env.update(overrides)
    return env


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {HOST_TOKEN}"}


def _start_host(
    cwd: Path, port: int, *extra: str, env: dict[str, str] | None = None
) -> subprocess.Popen[str]:
    return _cli_process(
        "host",
        "--http",
        "--port",
        str(port),
        *extra,
        cwd=cwd,
        env=env or _host_env(),
    )


def _wait_for_health(port: int, timeout: float = 25.0) -> httpx.Response:
    deadline = time.monotonic() + timeout
    with httpx.Client(trust_env=False, timeout=0.5) as client:
        while time.monotonic() < deadline:
            try:
                return client.get(f"http://127.0.0.1:{port}/health")
            except httpx.HTTPError:
                time.sleep(0.05)
    pytest.fail("host 没有在超时内响应 /health")


def _stop(process: subprocess.Popen[str]) -> int:
    if process.poll() is not None:
        return process.wait(timeout=10)
    process.terminate()
    try:
        return process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        process.kill()
        return process.wait(timeout=10)


def _fixture(tmp_path: Path) -> Path:
    fixture = tmp_path / "turns.json"
    fixture.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    return fixture


def _create_session(
    client: httpx.Client,
    workspace: Path,
    fixture: Path,
    headers: dict[str, str] | None = None,
    **overrides: object,
) -> httpx.Response:
    return client.post(
        "/sessions",
        headers=headers or _headers(),
        json={
            "workspace": str(workspace),
            "provider": "mock",
            "fixture": str(fixture),
            **overrides,
        },
    )


def _open_sse_socket(
    port: int, session_id: str, host_header: str = ""
) -> tuple[socket.socket, int]:
    sock = socket.create_connection(("127.0.0.1", port), timeout=5)
    host_line = host_header or f"127.0.0.1:{port}"
    request = (
        f"GET /sessions/{session_id}/events HTTP/1.1\r\n"
        f"Host: {host_line}\r\n"
        f"Authorization: Bearer {HOST_TOKEN}\r\n"
        "Accept: text/event-stream\r\n\r\n"
    )
    sock.sendall(request.encode())
    status_line = sock.makefile("rb").readline().decode("utf-8", errors="replace")
    status = int(status_line.split(" ")[1]) if " " in status_line else 0
    return sock, status


def _make_cert(tmp_path: Path) -> tuple[Path, Path]:
    cert = tmp_path / "cert.pem"
    key = tmp_path / "key.pem"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-keyout",
            str(key),
            "-out",
            str(cert),
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
        ],
        check=True,
        capture_output=True,
    )
    return cert, key


def test_run_does_not_know_host_only_flags(tmp_path: Path) -> None:
    result = _cli("run", "-p", "x", "--trusted-host", "a.example", cwd=tmp_path)
    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr


def test_tls_half_and_invalid_trusted_hosts_exit_two(tmp_path: Path) -> None:
    cases = (
        ["--tls-cert", str(tmp_path / "cert.pem")],
        ["--tls-key", str(tmp_path / "key.pem")],
        ["--trusted-host", "%61pp.example"],
        ["--trusted-host", "app.example:0443"],
    )
    for extra in cases:
        result = _cli("host", "--http", *extra, cwd=tmp_path, env=_host_env())
        assert result.returncode == 2, extra
        assert "INVALID_ARGUMENT" in result.stderr, extra
        assert list(tmp_path.rglob("*.jsonl")) == []


def test_wildcard_and_hostname_bind_are_rejected(tmp_path: Path) -> None:
    for host in ("0.0.0.0", "::", "example.com"):
        result = _cli("host", "--http", "--host", host, cwd=tmp_path, env=_host_env())
        assert result.returncode == 2, host
        assert "INVALID_ARGUMENT" in result.stderr, host


def test_non_loopback_without_tls_is_rejected(tmp_path: Path) -> None:
    result = _cli(
        "host",
        "--http",
        "--host",
        "192.168.1.10",
        "--os-write-deny",
        cwd=tmp_path,
        env=_host_env(),
    )
    assert result.returncode == 2
    assert "--tls-cert" in result.stderr
    assert list(tmp_path.rglob("*.jsonl")) == []


def test_bad_certificate_does_not_fall_back_to_http(tmp_path: Path) -> None:
    port = _free_port()
    result = _cli(
        "host",
        "--http",
        "--port",
        str(port),
        "--tls-cert",
        str(tmp_path / "missing.pem"),
        "--tls-key",
        str(tmp_path / "missing.key"),
        cwd=tmp_path,
        env=_host_env(),
    )
    assert result.returncode == 2
    assert "TLS" in result.stderr
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=0.5).close()


def test_remote_gates_require_write_deny_and_forbid_danger_full_access(tmp_path: Path) -> None:
    no_deny = _cli("host", "--http", "--trusted-host", "app.example", cwd=tmp_path, env=_host_env())
    assert no_deny.returncode == 2
    assert "os-write-deny" in no_deny.stderr

    danger = _cli(
        "host",
        "--http",
        "--trusted-host",
        "app.example",
        "--os-write-deny",
        "--allow-danger-full-access",
        cwd=tmp_path,
        env=_host_env(),
    )
    assert danger.returncode == 2
    assert "danger-full-access" in danger.stderr


def test_identical_rotation_tokens_are_rejected(tmp_path: Path) -> None:
    env = _host_env(MINIHNS_HOST_TOKEN_PREVIOUS=HOST_TOKEN)
    result = _cli("host", "--http", cwd=tmp_path, env=env)
    assert result.returncode == 2
    assert "INVALID_ARGUMENT" in result.stderr


def test_a_short_token_is_rejected_before_bind(tmp_path: Path) -> None:
    sessions = tmp_path / "sessions"
    env = _host_env(MINIHNS_HOST_TOKEN="x" * 31)
    result = _cli("host", "--http", "--session-dir", str(sessions), cwd=tmp_path, env=env)
    assert result.returncode == 2
    assert "短于 32" in result.stderr
    assert not sessions.exists() or not list(sessions.iterdir())


def test_rotation_window_accepts_both_tokens(tmp_path: Path) -> None:
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        env=_host_env(MINIHNS_HOST_TOKEN_PREVIOUS=PREVIOUS_TOKEN),
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            current = client.get("/sessions", headers=_headers())
            previous = client.get(
                "/sessions", headers={"Authorization": f"Bearer {PREVIOUS_TOKEN}"}
            )
        assert current.status_code == 200
        assert previous.status_code == 200
    finally:
        _stop(process)


def test_tls_listener_serves_https_and_prints_the_scheme(tmp_path: Path) -> None:
    cert, key = _make_cert(tmp_path)
    port = _free_port()
    process = _start_host(tmp_path, port, "--tls-cert", str(cert), "--tls-key", str(key))
    try:
        deadline = time.monotonic() + 25.0
        response: httpx.Response | None = None
        with httpx.Client(trust_env=False, verify=False, timeout=0.5) as client:
            while time.monotonic() < deadline:
                try:
                    response = client.get(f"https://127.0.0.1:{port}/health")
                    break
                except httpx.HTTPError:
                    time.sleep(0.05)
        assert response is not None and response.status_code == 200
        assert "https://" in (process.stderr.readline() if process.stderr else "")
    finally:
        _stop(process)


def test_trusted_host_fence_and_cors(tmp_path: Path) -> None:
    port = _free_port()
    process = _start_host(tmp_path, port, "--trusted-host", "app.example", "--os-write-deny")
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            allowed = client.get(
                "/sessions",
                headers={
                    **_headers(),
                    "Host": "app.example",
                    "Origin": "https://app.example",
                },
            )
            foreign_origin = client.get(
                "/sessions",
                headers={
                    **_headers(),
                    "Host": "app.example",
                    "Origin": "https://evil.example",
                },
            )
            foreign_host = client.get("/sessions", headers={**_headers(), "Host": "evil.example"})
            null_origin = client.get(
                "/sessions", headers={**_headers(), "Host": "app.example", "Origin": "null"}
            )
            cross_site = client.get(
                "/sessions",
                headers={
                    **_headers(),
                    "Host": "app.example",
                    "Sec-Fetch-Site": "cross-site",
                },
            )
            health_evil = client.get("/health", headers={"Host": "evil.example"})

        assert allowed.status_code == 200
        assert allowed.headers.get("Access-Control-Allow-Origin") == "https://app.example"
        assert foreign_origin.status_code == 403
        assert foreign_host.status_code == 403
        assert null_origin.status_code == 403
        assert cross_site.status_code == 403
        assert health_evil.status_code == 403

        with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
            raw.sendall(b"GET /health HTTP/1.1\r\nConnection: close\r\n\r\n")
            reply = raw.recv(4096).decode("utf-8", errors="replace")
        assert "400" in reply.splitlines()[0]
    finally:
        _stop(process)


def test_remote_workspace_is_fixed_at_startup(tmp_path: Path) -> None:
    port = _free_port()
    workspace = tmp_path / "fixed"
    workspace.mkdir()
    session_dir = tmp_path / "sessions"
    fixture = _fixture(tmp_path)
    process = _start_host(
        tmp_path,
        port,
        "--trusted-host",
        "app.example",
        "--os-write-deny",
        "--workspace",
        str(workspace),
        "--session-dir",
        str(session_dir),
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            rejected = _create_session(
                client,
                tmp_path / "other",
                fixture,
                headers={**_headers(), "Host": "app.example"},
            )
            accepted = client.post(
                "/sessions",
                headers={**_headers(), "Host": "app.example"},
                json={"provider": "mock", "fixture": str(fixture)},
            )
        assert rejected.status_code == 400
        assert rejected.json()["error"]["code"] == "INVALID_ARGUMENT"
        assert accepted.status_code == 201, accepted.text
        session_id = accepted.json()["session_id"]
        records = read_events(session_dir / f"{session_id}.jsonl")
        assert isinstance(records, list)
        start = next(record for record in records if record.type == "session/start")
        assert start.payload["workspace"] == str(workspace)
    finally:
        _stop(process)


def test_request_body_over_one_mib_is_413(tmp_path: Path) -> None:
    port = _free_port()
    process = _start_host(tmp_path, port)
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            response = client.post(
                "/sessions",
                headers={**_headers(), "Content-Type": "application/json"},
                content=b"{" + b" " * (1024 * 1024) + b"}",
            )
        assert response.status_code == 413
        assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
        assert list(tmp_path.rglob("*.jsonl")) == []
    finally:
        _stop(process)


def test_per_session_sse_limit_is_four(tmp_path: Path) -> None:
    port = _free_port()
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _fixture(tmp_path)
    process = _start_host(tmp_path, port, "--session-dir", str(session_dir))
    sockets: list[tuple[socket.socket, int]] = []
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            created = _create_session(client, workspace, fixture)
            assert created.status_code == 201, created.text
            session_id = created.json()["session_id"]
        for _ in range(4):
            opened = _open_sse_socket(port, session_id)
            sockets.append(opened)
            assert opened[1] == 200
        extra = _open_sse_socket(port, session_id)
        assert extra[1] == 429
        extra[0].close()

        # 关闭一条后名额释放：再开一条应回到 200。
        sockets[0][0].close()
        time.sleep(0.3)
        reopened = _open_sse_socket(port, session_id)
        assert reopened[1] == 200
        sockets.append(reopened)
    finally:
        for sock, _ in sockets:
            sock.close()
        _stop(process)


def test_global_sse_limit_is_eight(tmp_path: Path) -> None:
    port = _free_port()
    session_dir = tmp_path / "sessions"
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    fixture = _fixture(tmp_path)
    process = _start_host(tmp_path, port, "--session-dir", str(session_dir))
    sockets: list[tuple[socket.socket, int]] = []
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=5.0
        ) as client:
            session_ids = []
            for _ in range(3):
                created = _create_session(client, workspace, fixture)
                assert created.status_code == 201, created.text
                session_ids.append(created.json()["session_id"])
        for index in range(8):
            opened = _open_sse_socket(port, session_ids[index // 3])
            sockets.append(opened)
            assert opened[1] == 200
        extra = _open_sse_socket(port, session_ids[2])
        assert extra[1] == 429
        extra[0].close()
    finally:
        for sock, _ in sockets:
            sock.close()
        _stop(process)


def test_mutating_rate_limit_and_retry_after(tmp_path: Path) -> None:
    port = _free_port()
    process = _start_host(tmp_path, port)
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            path = "/sessions/" + "0" * 32 + "/cancel"
            for _ in range(120):
                assert client.post(path, headers=_headers()).status_code == 404
            limited = client.post(path, headers=_headers())
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "RATE_LIMITED"
        assert int(limited.headers["Retry-After"]) >= 1
    finally:
        _stop(process)


def test_auth_failure_rate_limit(tmp_path: Path) -> None:
    port = _free_port()
    process = _start_host(tmp_path, port)
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            for _ in range(10):
                assert (
                    client.get("/sessions", headers={"Authorization": "Bearer wrong"}).status_code
                    == 401
                )
            limited = client.get("/sessions", headers={"Authorization": "Bearer wrong"})
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "RATE_LIMITED"
    finally:
        _stop(process)
