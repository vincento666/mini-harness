"""seam ⑥：`minihns web` 控制面黑盒判据（C1）。

真起子进程 + 真 HTTP：用户令牌与服务令牌只走环境变量，端口取空闲端口，进程在 finally 里收掉。
"""

from __future__ import annotations

import os
import socket
from pathlib import Path

from cli_blackbox import _cli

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
