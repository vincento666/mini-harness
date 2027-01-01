"""seam ⑥：`minihns web` 控制面黑盒判据（C1）。

真起子进程 + 真 HTTP：用户令牌与服务令牌只走环境变量，端口取空闲端口，进程在 finally 里收掉。
"""

from __future__ import annotations

import contextlib
import json
import os
import socket
import subprocess
import sys
import tempfile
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


# Windows 上一次收尾只能靠 `CTRL_BREAK_EVENT`，`terminate()` 不行：那是 `TerminateProcess`，
# 进程没有机会跑收尾，`coverage run` 的 partial 数据文件根本不会落盘——web 子进程那段真启动
# 代码因此在 Windows 上整整少了 115 行记账（分母 289 只测到 164，见 ADR-0078 与 pyproject 的
# `show_missing`）。web / host 都把 `SIGBREAK` 收成同一个停止事件（`cli/web.py` 的
# `_install_stop_handlers`、`cli/host.py` 的 `_install_stop_handlers`），所以这一发走的是
# 「正常返回 0」的收尾路径。
#
# 三个形态都是必需的：
#   · 子进程**独占一张控制台**（`_CREATION_FLAGS`）：广播的粒度是整张控制台，组号只能是 0
#     （非零时函数返回成功、组内收不到，见 `tests/cli_blackbox.py` 里探针的记录），和 pytest
#     共用一张就会把测试进程一起打死（run 50448114229 实测以 130 死掉）。
#   · 投递者是**一次性**子进程：一个进程只能挂一张控制台，pytest 挂上目标的就再也回不到自己
#     那张，后续用例全失真。它自己也在这一发的射程内，所以装一个返回 TRUE 的**系统级**处理器
#     （`SetConsoleCtrlHandler` 的回调）把自己摘出来——只装 Python 的 `SIGBREAK` 处理器不够：
#     run 51626390222 上只装它时，helper 被自己那一发打死（exit 0xC000013A），读数没打出来。
#   · 用 CTRL_BREAK 而不是 CTRL_C：runner 的进程链自带「忽略 Ctrl-C」位（`SetConsoleCtrlHandler
#     (NULL, TRUE)`，随 `CreateProcess` 继承），CTRL_C 出生即聋；这个位只关 CTRL_C，管不到
#     CTRL_BREAK，所以这里省掉 `tests/cli_blackbox.py` 里那张中转进程。
_CTRL_BREAK_HELPER = """
import ctypes
import ctypes.wintypes as wt
import signal
import sys

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STILL_ACTIVE = 259
CTRL_BREAK_EVENT = 1

target = int(sys.argv[1])
report = sys.argv[2]
kernel32 = ctypes.windll.kernel32
kernel32.AttachConsole.argtypes = [wt.DWORD]
kernel32.AttachConsole.restype = wt.BOOL
kernel32.GenerateConsoleCtrlEvent.argtypes = [wt.DWORD, wt.DWORD]
kernel32.GenerateConsoleCtrlEvent.restype = wt.BOOL
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
kernel32.GetExitCodeProcess.restype = wt.BOOL
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.CloseHandle.restype = wt.BOOL
kernel32.SetConsoleCtrlHandler.argtypes = [ctypes.c_void_p, wt.BOOL]
kernel32.SetConsoleCtrlHandler.restype = wt.BOOL

_IGNORE = ctypes.WINFUNCTYPE(wt.BOOL, wt.DWORD)


@_IGNORE
def _swallow(event):
    return True


def _say(text):
    # 读数落文件而不是 stdout：这一发可能把 helper 自己打死，管道里的东西会一起没。
    with open(report, "a", encoding="utf-8") as sink:
        sink.write(text + "\\n")
        sink.flush()


kernel32.SetConsoleCtrlHandler(ctypes.cast(_swallow, ctypes.c_void_p), True)
signal.signal(signal.SIGBREAK, lambda signum, frame: None)
kernel32.FreeConsole()
attached = int(bool(kernel32.AttachConsole(target)))
_say(f"attach={attached} attach_error={0 if attached else kernel32.GetLastError()}")
if attached:
    generated = int(bool(kernel32.GenerateConsoleCtrlEvent(CTRL_BREAK_EVENT, 0)))
    _say(f"generate={generated} generate_error={0 if generated else kernel32.GetLastError()}")
    kernel32.FreeConsole()

handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, target)
alive = 0
if handle:
    code = wt.DWORD()
    if kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
        alive = int(code.value == STILL_ACTIVE)
    kernel32.CloseHandle(handle)
_say(f"alive={alive}")
sys.exit(0)
"""

# 被控制台事件打死的进程退这个码（`STATUS_CONTROL_C_EXIT`）。helper 报这个码本身就是投递
# 成功的证据：那一发只可能是它自己刚广播的（它出生在 pytest 那张控制台上，`FreeConsole` 之后
# 只挂过目标那张）。
_STATUS_CONTROL_C_EXIT = 0xC000013A


def _send_ctrl_break(pid: int) -> None:
    """往 `pid` 所在的那张控制台广播一次 Ctrl-Break，读 helper 落在文件里的读数。

    目标已经退出的那种「挂不上」放行：那说明这一发本来就没有接收端。其余情况拿不到两份读数
    就报错，不静默降级成 `terminate()`——降级会让覆盖率缺口悄悄回来。
    """
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "reading.txt"
        delivery = subprocess.run(
            [sys.executable, "-c", _CTRL_BREAK_HELPER, str(pid), str(report)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        lines = report.read_text(encoding="utf-8").split() if report.exists() else []
    reading = dict(item.split("=", 1) for item in lines if "=" in item)
    delivered = reading.get("generate") == "1" or delivery.returncode == _STATUS_CONTROL_C_EXIT
    if reading.get("attach") == "1" and delivered:
        return
    if reading.get("attach") == "0" and reading.get("alive") == "0":
        return
    raise RuntimeError(
        f"Ctrl-Break 没投进 {pid} 那张控制台：读数 {reading}，"
        f"helper exit {delivery.returncode}，stderr {delivery.stderr.strip()!r}"
    )


# Windows 上建子进程就得独占一张控制台，理由见上面 `_CTRL_BREAK_HELPER` 那段。
# `CREATE_NEW_CONSOLE` 同时隐含新进程组（文档写明与 `CREATE_NEW_PROCESS_GROUP` 同用时后者被忽略）。
_CREATION_FLAGS = subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0


def _stop(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        process.wait(timeout=10)
        return
    if sys.platform == "win32":
        _send_ctrl_break(process.pid)
    else:
        process.terminate()
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=10)
    else:
        # 优雅收尾的回归：uvicorn 默认会在关闭后重抛信号，进程直接死掉（返回码 -15），
        # 覆盖率与收尾都走不完。web 必须像 host 一样自管信号、正常返回 0。
        assert process.returncode == 0, f"进程未优雅退出：{process.returncode}"


def _start_host(cwd: Path, port: int, *extra: str) -> subprocess.Popen[str]:
    return _cli_process(
        "host",
        "--http",
        "--port",
        str(port),
        *extra,
        cwd=cwd,
        env=_env(web=None),
        creationflags=_CREATION_FLAGS,
    )


def _start_web(
    cwd: Path, port: int, upstream: str, *extra: str, env: dict[str, str] | None = None
) -> subprocess.Popen[str]:
    return _cli_process(
        "web",
        "--port",
        str(port),
        "--upstream",
        upstream,
        *extra,
        cwd=cwd,
        env=_env() if env is None else env,
        creationflags=_CREATION_FLAGS,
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
    SSE 模式下按 `sse_frames` 逐帧写、帧间停 `sse_delay` 秒，并记下每帧写出的时刻；
    写完最后一帧后保持连接，直到客户端断开（用于断连取消判据）。
    """

    def __init__(
        self,
        *,
        sse_frames: list[bytes] | None = None,
        sse_delay: float = 0.0,
        status: int = 200,
        body: dict[str, Any] | None = None,
    ) -> None:
        self.requests: list[dict[str, Any]] = []
        self.sse_frames = sse_frames
        self.sse_delay = sse_delay
        self.status = status
        self.body = body
        self.send_times: list[float] = []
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
                payload = {"ok": True} if recorder.body is None else recorder.body
                encoded = json.dumps(payload).encode()
                self.send_response(recorder.status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(encoded)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(encoded)

            def _sse(self) -> None:
                self._record()
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.send_header("cache-control", "no-cache")
                self.end_headers()
                with recorder._lock:
                    recorder.active_streams += 1
                try:
                    for index, frame in enumerate(recorder.sse_frames or []):
                        if index > 0 and recorder.sse_delay:
                            time.sleep(recorder.sse_delay)
                        with recorder._lock:
                            recorder.send_times.append(time.monotonic())
                        self.wfile.write(frame)
                        self.wfile.flush()
                    # 最后一帧之后保持连接，直到客户端关：断连判据要靠它观察回落。
                    self.connection.settimeout(0.2)
                    while True:
                        try:
                            if not self.connection.recv(1):
                                break
                        except TimeoutError:
                            continue
                except OSError:
                    pass
                finally:
                    with recorder._lock:
                        recorder.active_streams -= 1

            def do_GET(self) -> None:
                if recorder.sse_frames is not None and self.path.endswith("/events"):
                    self._sse()
                else:
                    self._json()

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


def _raw_request(
    port: int,
    method: str,
    path: str,
    headers: dict[str, str] | None = None,
    *,
    include_host: bool = True,
) -> tuple[int, dict[str, str], bytes]:
    """原始 HTTP/1.1 请求：精确控制 Host 与其它头（httpx 不方便省掉 Host）。"""
    lines = [f"{method} {path} HTTP/1.1"]
    merged = dict(headers or {})
    if include_host:
        lines.append(f"Host: {merged.pop('Host', f'127.0.0.1:{port}')}")
    for key, value in merged.items():
        lines.append(f"{key}: {value}")
    lines.append("Connection: close")
    lines.append("")
    lines.append("")
    with socket.create_connection(("127.0.0.1", port), timeout=10) as sock:
        sock.sendall("\r\n".join(lines).encode("latin-1"))
        chunks: list[bytes] = []
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)
    data = b"".join(chunks)
    head, _, body = data.partition(b"\r\n\r\n")
    head_lines = head.decode("latin-1").split("\r\n")
    status = int(head_lines[0].split(" ")[1])
    parsed = {}
    for line in head_lines[1:]:
        key, _, value = line.partition(":")
        parsed[key.strip().lower()] = value.strip()
    return status, parsed, body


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
    _assert_bad_start(tmp_path, port, env=_env(), detail="--upstream")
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


def test_stop_signal_as_soon_as_port_listens_exits_zero(tmp_path: Path) -> None:
    """端口一可连就收到停止信号也必须优雅收尾：信号处理器要早于 bind 安装。"""
    web_port = _free_port()
    web = _start_web(tmp_path, web_port, _upstream())
    try:
        _wait_for_port(web_port)
        _stop(web)
    finally:
        if web.poll() is None:
            web.kill()
            web.wait(timeout=10)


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


# 1.4 控制面的上游 httpx 客户端不读环境代理：环境里给一个打不通的 HTTP_PROXY，上游请求仍直连
# （ADR-0006 第 2 条的同一口径；08 契约 TOOL-3）。NO_PROXY 必须显式清空，否则上游主机被豁免，
# 环境代理本来就不会生效，这条判据就杀不死 `trust_env=True`。


def test_web_client_ignores_environment_proxy(tmp_path: Path) -> None:
    with _RecordingUpstream() as upstream:
        web_port = _free_port()
        proxy_env = {
            "HTTP_PROXY": "http://127.0.0.1:1",
            "http_proxy": "http://127.0.0.1:1",
            "HTTPS_PROXY": "http://127.0.0.1:1",
            "https_proxy": "http://127.0.0.1:1",
            "NO_PROXY": "",
            "no_proxy": "",
        }
        web = _start_web(
            tmp_path,
            web_port,
            upstream.base_url,
            env=_env(extra=proxy_env),
        )
        try:
            _wait_for_port(web_port)
            response = httpx.get(
                f"http://127.0.0.1:{web_port}/api/health",
                headers=_user_headers(),
                trust_env=False,
                timeout=5,
            )
            assert response.status_code == 200, response.text
            assert len(upstream.requests) == 1
        finally:
            _stop(web)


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
            assert response.headers.get("server") == "uvicorn"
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


# 1.7 来源栅栏与 CORS：拒绝的请求不打上游；预检不要令牌、不回通配。


def test_fence_rejects_without_touching_upstream(tmp_path: Path) -> None:
    with _RecordingUpstream() as upstream:
        web_port = _free_port()
        web = _start_web(tmp_path, web_port, upstream.base_url)
        try:
            _wait_for_port(web_port)
            # 缺 Host
            status, _, _ = _raw_request(web_port, "GET", "/api/health", {}, include_host=False)
            assert status == 400
            # Host 不在放行名单
            status, _, _ = _raw_request(
                web_port, "GET", "/api/health", {"Host": "evil.example", **_user_headers()}
            )
            assert status == 403
            # 跨站 Fetch Metadata 优先于 Origin 例外
            status, _, _ = _raw_request(
                web_port,
                "GET",
                "/api/health",
                {
                    "Origin": f"http://127.0.0.1:{web_port}",
                    "Sec-Fetch-Site": "cross-site",
                    **_user_headers(),
                },
            )
            assert status == 403
            # Origin: null 一律拒绝
            status, _, _ = _raw_request(
                web_port, "GET", "/api/health", {"Origin": "null", **_user_headers()}
            )
            assert status == 403
            # 异 authority
            status, _, _ = _raw_request(
                web_port,
                "GET",
                "/api/health",
                {"Origin": "http://evil.example", **_user_headers()},
            )
            assert status == 403
            assert upstream.requests == []
        finally:
            _stop(web)


def test_options_preflight_needs_no_token_and_echoes_origin(tmp_path: Path) -> None:
    with _RecordingUpstream() as upstream:
        web_port = _free_port()
        web = _start_web(tmp_path, web_port, upstream.base_url)
        try:
            _wait_for_port(web_port)
            status, headers, body = _raw_request(
                web_port,
                "OPTIONS",
                "/api/sessions",
                {
                    "Origin": f"http://127.0.0.1:{web_port}",
                    "Access-Control-Request-Method": "POST",
                },
            )
            assert status == 204, body
            assert headers["access-control-allow-origin"] == f"http://127.0.0.1:{web_port}"
            allowed = headers["access-control-allow-headers"].lower()
            assert "authorization" in allowed
            assert "content-type" in allowed
            assert "*" not in headers["access-control-allow-origin"]
            assert upstream.requests == []
        finally:
            _stop(web)


# 1.9 用户鉴权先于路由；错令牌不打上游；第 11 次失败 429。


def test_user_auth_precedes_routing_and_does_not_touch_upstream(tmp_path: Path) -> None:
    with _RecordingUpstream() as upstream:
        web_port = _free_port()
        web = _start_web(tmp_path, web_port, upstream.base_url)
        try:
            _wait_for_port(web_port)
            missing = httpx.get(
                f"http://127.0.0.1:{web_port}/api/sessions", trust_env=False, timeout=5
            )
            assert missing.status_code == 401
            wrong = httpx.get(
                f"http://127.0.0.1:{web_port}/api/sessions",
                headers={"Authorization": "Bearer wrong-token"},
                trust_env=False,
                timeout=5,
            )
            assert wrong.status_code == 401
            unauthenticated_missing_route = httpx.get(
                f"http://127.0.0.1:{web_port}/api/does-not-exist",
                trust_env=False,
                timeout=5,
            )
            assert unauthenticated_missing_route.status_code == 401
            assert upstream.requests == []
        finally:
            _stop(web)


def test_eleventh_auth_failure_is_rate_limited(tmp_path: Path) -> None:
    with _RecordingUpstream() as upstream:
        web_port = _free_port()
        web = _start_web(tmp_path, web_port, upstream.base_url)
        try:
            _wait_for_port(web_port)
            statuses = []
            for _ in range(11):
                response = httpx.get(
                    f"http://127.0.0.1:{web_port}/api/sessions",
                    headers={"Authorization": "Bearer wrong-token"},
                    trust_env=False,
                    timeout=5,
                )
                statuses.append(response.status_code)
            assert statuses[:10] == [401] * 10
            assert statuses[10] == 429
            assert "retry-after" in response.headers
            assert upstream.requests == []
        finally:
            _stop(web)


# 1.11 变更类限流、1 MiB 体量上限、路径穿越拒绝。


def test_mutating_requests_are_rate_limited(tmp_path: Path) -> None:
    with _RecordingUpstream() as upstream:
        web_port = _free_port()
        web = _start_web(tmp_path, web_port, upstream.base_url)
        try:
            _wait_for_port(web_port)
            with httpx.Client(trust_env=False, timeout=10) as client:
                statuses = [
                    client.post(
                        f"http://127.0.0.1:{web_port}/api/sessions", headers=_user_headers()
                    ).status_code
                    for _ in range(121)
                ]
            assert statuses[:120] == [200] * 120
            assert statuses[120] == 429
            assert len(upstream.requests) == 120
        finally:
            _stop(web)


def test_body_limit_boundary(tmp_path: Path) -> None:
    limit = 1024 * 1024
    with _RecordingUpstream() as upstream:
        web_port = _free_port()
        web = _start_web(tmp_path, web_port, upstream.base_url)
        try:
            _wait_for_port(web_port)
            url = f"http://127.0.0.1:{web_port}/api/sessions/s1/messages"
            with httpx.Client(trust_env=False, timeout=20) as client:
                allowed = client.post(url, headers=_user_headers(), content=b"x" * limit)
                assert allowed.status_code == 200, allowed.text
                assert len(upstream.requests) == 1
                too_large = client.post(url, headers=_user_headers(), content=b"x" * (limit + 1))
                assert too_large.status_code == 413
            assert len(upstream.requests) == 1
        finally:
            _stop(web)


def test_encoded_path_traversal_is_rejected(tmp_path: Path) -> None:
    with _RecordingUpstream() as upstream:
        web_port = _free_port()
        web = _start_web(tmp_path, web_port, upstream.base_url)
        try:
            _wait_for_port(web_port)
            for path in ("/api/%2e%2e/sessions", "/api/..%2fsessions"):
                status, _, _ = _raw_request(web_port, "GET", path, _user_headers())
                assert status == 400, path
            assert upstream.requests == []
        finally:
            _stop(web)


# 1.13 静态托管：免 Bearer 但栅栏仍在；nosniff / no-store / MIME 白名单；逃逸 404。


def _make_static_dir(tmp_path: Path) -> Path:
    root = tmp_path / "static"
    (root / "assets" / "nested").mkdir(parents=True)
    (root / "index.html").write_text("<html>ui</html>", encoding="utf-8")
    (root / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (root / "assets" / "nested" / "deep.css").write_text("body{}", encoding="utf-8")
    (root / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / "outside.txt").write_text("secret", encoding="utf-8")
    with contextlib.suppress(OSError):
        (root / "assets" / "leak.txt").symlink_to(tmp_path / "outside.txt")
    return root


def test_static_files_are_exempt_from_bearer_but_not_from_fence(tmp_path: Path) -> None:
    root = _make_static_dir(tmp_path)
    with _RecordingUpstream() as upstream:
        web_port = _free_port()
        web = _start_web(tmp_path, web_port, upstream.base_url, "--static-dir", str(root))
        try:
            _wait_for_port(web_port)
            index = httpx.get(f"http://127.0.0.1:{web_port}/index.html", trust_env=False)
            assert index.status_code == 200
            assert index.text == "<html>ui</html>"
            assert index.headers["content-type"].startswith("text/html")
            assert index.headers["x-content-type-options"] == "nosniff"
            assert index.headers["cache-control"] == "no-store"

            root_index = httpx.get(f"http://127.0.0.1:{web_port}/", trust_env=False)
            assert root_index.status_code == 200
            assert root_index.text == "<html>ui</html>"

            asset = httpx.get(f"http://127.0.0.1:{web_port}/assets/app.js", trust_env=False)
            assert asset.status_code == 200
            assert asset.headers["content-type"].startswith("text/javascript")
            assert asset.headers["x-content-type-options"] == "nosniff"

            nested = httpx.get(
                f"http://127.0.0.1:{web_port}/assets/nested/deep.css", trust_env=False
            )
            assert nested.status_code == 200
            assert nested.headers["content-type"].startswith("text/css")

            cross_site = _raw_request(
                web_port, "GET", "/index.html", {"Sec-Fetch-Site": "cross-site"}
            )
            assert cross_site[0] == 403

            leak = httpx.get(f"http://127.0.0.1:{web_port}/assets/leak.txt", trust_env=False)
            assert leak.status_code == 404
            escaped, _, _ = _raw_request(web_port, "GET", "/assets/..%2f..%2foutside.txt", {})
            assert escaped == 404

            wrong_method = _raw_request(web_port, "POST", "/index.html", {})
            assert wrong_method[0] == 405
            assert "GET" in wrong_method[1]["allow"]
            assert "HEAD" in wrong_method[1]["allow"]

            assert upstream.requests == []
        finally:
            _stop(web)


def test_static_paths_are_404_without_static_dir(tmp_path: Path) -> None:
    with _RecordingUpstream() as upstream:
        web_port = _free_port()
        web = _start_web(tmp_path, web_port, upstream.base_url)
        try:
            _wait_for_port(web_port)
            for path in ("/", "/index.html", "/assets/app.js", "/favicon.svg"):
                response = httpx.get(f"http://127.0.0.1:{web_port}{path}", trust_env=False)
                assert response.status_code == 404, path
        finally:
            _stop(web)


# 1.15 / 1.16 表驱动一致性：同一组请求经控制面与直连 host，状态码/正文/选定头相同。


def _mock_fixture(tmp_path: Path) -> Path:
    fixture = tmp_path / "turns.json"
    fixture.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    return fixture


def _compare(
    host_port: int,
    web_port: int,
    method: str,
    path: str,
    *,
    json_body: object | None = None,
    compare_body: bool = True,
    header_names: tuple[str, ...] = ("content-type",),
) -> tuple[httpx.Response, httpx.Response]:
    with httpx.Client(trust_env=False, timeout=20) as client:
        direct = client.request(
            method,
            f"http://127.0.0.1:{host_port}{path}",
            headers={"Authorization": f"Bearer {SERVICE_TOKEN}"},
            json=json_body,
        )
        proxied = client.request(
            method,
            f"http://127.0.0.1:{web_port}/api{path}",
            headers=_user_headers(),
            json=json_body,
        )
    assert direct.status_code == proxied.status_code, (
        method,
        path,
        direct.status_code,
        proxied.status_code,
        direct.text,
        proxied.text,
    )
    if compare_body:
        assert direct.content == proxied.content, (method, path, direct.text, proxied.text)
    for name in header_names:
        assert direct.headers.get(name) == proxied.headers.get(name), (method, path, name)
    return direct, proxied


def test_table_driven_consistency_with_direct_host(
    web_stack: tuple[int, int], tmp_path: Path
) -> None:
    host_port, web_port = web_stack
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "note.md").write_text("# note\n正文\n", encoding="utf-8")
    fixture = _mock_fixture(tmp_path)
    with httpx.Client(trust_env=False, timeout=20) as client:
        created = client.post(
            f"http://127.0.0.1:{host_port}/sessions",
            headers={"Authorization": f"Bearer {SERVICE_TOKEN}"},
            json={"workspace": str(workspace), "provider": "mock", "fixture": str(fixture)},
        )
    assert created.status_code == 201, created.text
    session_id = str(created.json()["session_id"])
    unknown = "0" * 32

    health, _ = _compare(host_port, web_port, "GET", "/health")
    assert health.json()["protocol"] == 1

    _compare(host_port, web_port, "GET", "/sessions")
    _compare(host_port, web_port, "GET", f"/sessions/{session_id}")
    _compare(host_port, web_port, "GET", "/commands")
    _compare(host_port, web_port, "GET", f"/sessions/{session_id}/projections/todos")
    _compare(host_port, web_port, "GET", f"/sessions/{session_id}/history/events?from=0")
    _compare(
        host_port,
        web_port,
        "GET",
        f"/sessions/{session_id}/artifacts/note.md",
        header_names=(
            "content-type",
            "x-content-type-options",
            "content-security-policy",
            "cache-control",
        ),
    )
    _compare(host_port, web_port, "GET", f"/sessions/{session_id}/artifacts/missing.md")
    _compare(host_port, web_port, "GET", f"/sessions/{unknown}")
    _compare(
        host_port, web_port, "POST", f"/sessions/{unknown}/messages", json_body={"content": "x"}
    )
    _compare(
        host_port,
        web_port,
        "POST",
        f"/sessions/{unknown}/commands",
        json_body={"name": "help", "arguments": ""},
    )
    _compare(host_port, web_port, "POST", f"/sessions/{unknown}/cancel")
    _compare(host_port, web_port, "POST", f"/sessions/{unknown}/resume")
    _compare(
        host_port,
        web_port,
        "POST",
        f"/sessions/{unknown}/approvals/c1",
        json_body={"decision": "approve"},
    )
    _compare(
        host_port, web_port, "POST", f"/sessions/{unknown}/questions/q1", json_body={"answer": "a"}
    )
    _compare(
        host_port,
        web_port,
        "POST",
        f"/sessions/{session_id}/artifacts/note.md",
        header_names=("allow",),
    )
    _compare(host_port, web_port, "OPTIONS", "/sessions", compare_body=False)
    _compare(
        host_port,
        web_port,
        "HEAD",
        "/health",
        compare_body=False,
        header_names=("content-length",),
    )

    direct, proxied = _compare(
        host_port,
        web_port,
        "POST",
        "/sessions",
        json_body={"workspace": str(workspace), "provider": "mock", "fixture": str(fixture)},
        compare_body=False,
    )
    assert set(direct.json()) == set(proxied.json())
    assert direct.status_code == 201

    # `/api` 与 `/api/` 本身由控制面 404（上游根路径不是可反代面）。
    for path in ("/api", "/api/"):
        response = httpx.get(
            f"http://127.0.0.1:{web_port}{path}", headers=_user_headers(), trust_env=False
        )
        assert response.status_code == 404, path


# 1.17 / 1.18 SSE：不缓冲（因果序）、心跳可见、断连取消上游、无 Content-Length。


def _read_sse(
    url: str, headers: dict[str, str], *, count: int = 1
) -> tuple[list[str], list[float], dict[str, str]]:
    lines: list[str] = []
    times: list[float] = []
    seen_headers: dict[str, str] = {}
    timeout = httpx.Timeout(connect=5.0, read=None, write=None, pool=None)
    with (
        httpx.Client(trust_env=False, timeout=timeout) as client,
        client.stream("GET", url, headers=headers) as response,
    ):
        seen_headers = dict(response.headers)
        assert response.status_code == 200, response.read()
        for line in response.iter_lines():
            if not line.strip():
                continue
            lines.append(line)
            times.append(time.monotonic())
            if len(lines) >= count:
                break
    return lines, times, seen_headers


def _sse_stack(tmp_path: Path, upstream: _RecordingUpstream) -> tuple[int, subprocess.Popen[str]]:
    port = _free_port()
    process = _start_web(tmp_path, port, upstream.base_url)
    _wait_for_port(port)
    return port, process


def test_sse_is_not_buffered_causal_order(tmp_path: Path) -> None:
    frames = [b"data: first\n\n", b"data: second\n\n"]
    with _RecordingUpstream(sse_frames=frames, sse_delay=0.3) as upstream:
        port, web = _sse_stack(tmp_path, upstream)
        try:
            lines, times, headers = _read_sse(
                f"http://127.0.0.1:{port}/api/sessions/s1/events",
                _user_headers(),
                count=2,
            )
            assert lines == ["data: first", "data: second"]
            assert "content-length" not in {key.lower() for key in headers}
            assert headers["content-type"].startswith("text/event-stream")
            with upstream._lock:
                send_second = upstream.send_times[1]
            # 因果序：第一帧到达客户端必须早于上游写第二帧；缓冲实现必红。
            assert times[0] < send_second
        finally:
            _stop(web)


def test_sse_frames_match_direct_and_keepalive_is_visible(tmp_path: Path) -> None:
    frames = [b": keepalive\n\n", b"data: x\n\n"]
    with (
        _RecordingUpstream(sse_frames=frames) as direct_upstream,
        _RecordingUpstream(sse_frames=frames) as web_upstream,
    ):
        port, web = _sse_stack(tmp_path, web_upstream)
        try:
            direct_lines, _, _ = _read_sse(
                f"http://127.0.0.1:{direct_upstream.port}/sessions/s1/events",
                {"Authorization": f"Bearer {SERVICE_TOKEN}"},
                count=2,
            )
            proxied_lines, _, _ = _read_sse(
                f"http://127.0.0.1:{port}/api/sessions/s1/events",
                _user_headers(),
                count=2,
            )
            assert proxied_lines == direct_lines
            assert proxied_lines == [": keepalive", "data: x"]
        finally:
            _stop(web)


def test_client_disconnect_cancels_upstream_stream(tmp_path: Path) -> None:
    with _RecordingUpstream(sse_frames=[b"data: one\n\n"]) as upstream:
        port, web = _sse_stack(tmp_path, upstream)
        try:
            _read_sse(
                f"http://127.0.0.1:{port}/api/sessions/s1/events",
                _user_headers(),
                count=1,
            )
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline:
                with upstream._lock:
                    if upstream.active_streams == 0:
                        break
                time.sleep(0.05)
            with upstream._lock:
                assert upstream.active_streams == 0
        finally:
            _stop(web)


def test_sse_first_byte_overhead_is_bounded(tmp_path: Path) -> None:
    frames = [b"data: x\n\n"]

    def first_byte(url: str, headers: dict[str, str]) -> float:
        started = time.monotonic()
        _read_sse(url, headers, count=1)
        return time.monotonic() - started

    with (
        _RecordingUpstream(sse_frames=frames) as direct_upstream,
        _RecordingUpstream(sse_frames=frames) as web_upstream,
    ):
        port, web = _sse_stack(tmp_path, web_upstream)
        try:
            direct = min(
                first_byte(
                    f"http://127.0.0.1:{direct_upstream.port}/sessions/s1/events",
                    {"Authorization": f"Bearer {SERVICE_TOKEN}"},
                )
                for _ in range(3)
            )
            proxied = min(
                first_byte(f"http://127.0.0.1:{port}/api/sessions/s1/events", _user_headers())
                for _ in range(3)
            )
            assert proxied - direct <= max(0.05, 0.5 * direct)
        finally:
            _stop(web)


# 1.19 / 1.20 上游不可达是 502 信封；上游错误原样透传，不被 502 覆盖。


def test_unreachable_upstream_is_502_envelope(tmp_path: Path) -> None:
    dead_port = _free_port()
    web_port = _free_port()
    web = _start_web(tmp_path, web_port, f"http://127.0.0.1:{dead_port}")
    try:
        _wait_for_port(web_port)
        response = httpx.get(
            f"http://127.0.0.1:{web_port}/api/sessions",
            headers=_user_headers(),
            trust_env=False,
            timeout=10,
        )
        assert response.status_code == 502
        assert response.json()["error"]["code"] == "UPSTREAM_UNAVAILABLE"
    finally:
        _stop(web)


def test_upstream_errors_pass_through_unchanged(tmp_path: Path) -> None:
    cases = (
        (404, {"error": {"code": "SESSION_NOT_FOUND", "detail": "没有会话 s1"}}),
        (429, {"error": {"code": "SESSION_BUSY", "detail": "会话正忙"}}),
    )
    for status, body in cases:
        with _RecordingUpstream(status=status, body=body) as upstream:
            web_port = _free_port()
            web = _start_web(tmp_path, web_port, upstream.base_url)
            try:
                _wait_for_port(web_port)
                response = httpx.get(
                    f"http://127.0.0.1:{web_port}/api/sessions/s1",
                    headers=_user_headers(),
                    trust_env=False,
                    timeout=10,
                )
                assert response.status_code == status
                assert response.json() == body
            finally:
                _stop(web)


# 1.21 用户令牌打不通数据面；重启控制面不丢会话；protocol 与 capabilities 不变。


def test_user_token_cannot_open_data_plane(web_stack: tuple[int, int]) -> None:
    host_port, _ = web_stack
    with httpx.Client(trust_env=False, timeout=10) as client:
        denied = client.get(
            f"http://127.0.0.1:{host_port}/sessions",
            headers={"Authorization": f"Bearer {WEB_TOKEN}"},
        )
        assert denied.status_code == 401
        allowed = client.get(
            f"http://127.0.0.1:{host_port}/sessions",
            headers={"Authorization": f"Bearer {SERVICE_TOKEN}"},
        )
        assert allowed.status_code == 200


def test_restarting_control_plane_keeps_sessions(tmp_path: Path) -> None:
    host_port = _free_port()
    host = _start_host(tmp_path, host_port)
    web: subprocess.Popen[str] | None = None
    restarted: subprocess.Popen[str] | None = None
    try:
        _wait_for_port(host_port)
        web_port = _free_port()
        web = _start_web(tmp_path, web_port, f"http://127.0.0.1:{host_port}")
        _wait_for_port(web_port)
        workspace = tmp_path / "ws"
        workspace.mkdir()
        fixture = _mock_fixture(tmp_path)
        with httpx.Client(trust_env=False, timeout=20) as client:
            created = client.post(
                f"http://127.0.0.1:{web_port}/api/sessions",
                headers=_user_headers(),
                json={
                    "workspace": str(workspace),
                    "provider": "mock",
                    "fixture": str(fixture),
                },
            )
            assert created.status_code == 201, created.text
            session_id = str(created.json()["session_id"])
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                view = client.get(
                    f"http://127.0.0.1:{web_port}/api/sessions/{session_id}",
                    headers=_user_headers(),
                )
                assert view.status_code == 200, view.text
                if view.json()["status"] == "idle":
                    break
                time.sleep(0.05)
            before = (view.json()["status"], view.json()["last_seq"])
        _stop(web)
        web = None

        restarted_port = _free_port()
        restarted = _start_web(tmp_path, restarted_port, f"http://127.0.0.1:{host_port}")
        _wait_for_port(restarted_port)
        with httpx.Client(trust_env=False, timeout=20) as client:
            sessions = client.get(
                f"http://127.0.0.1:{restarted_port}/api/sessions", headers=_user_headers()
            )
            assert sessions.status_code == 200
            found = {
                item["session_id"]: item
                for item in sessions.json()["sessions"]
                if item.get("session_id") == session_id
            }
            assert found, sessions.text
            after = (found[session_id]["status"], found[session_id]["last_seq"])
        assert after == before
    finally:
        if restarted is not None:
            _stop(restarted)
        if web is not None:
            _stop(web)
        _stop(host)


def test_protocol_and_capabilities_are_unchanged(web_stack: tuple[int, int]) -> None:
    host_port, web_port = web_stack
    with httpx.Client(trust_env=False, timeout=10) as client:
        direct = client.get(f"http://127.0.0.1:{host_port}/health")
        via = client.get(f"http://127.0.0.1:{web_port}/api/health", headers=_user_headers())
    assert direct.json()["protocol"] == 1
    assert via.json()["protocol"] == 1
    assert set(via.json()["capabilities"]) == set(direct.json()["capabilities"])
    assert set(via.json()) == set(direct.json())


# 1.22 / 1.23 `--help` 形状；只起 host、不起控制面时直连调试能力不变。


def test_web_help_lists_control_plane_flags(tmp_path: Path) -> None:
    result = _cli("web", "--help", cwd=tmp_path)
    assert result.returncode == 0
    for flag in (
        "--host",
        "--port",
        "--upstream",
        "--static-dir",
        "--tls-cert",
        "--tls-key",
        "--trusted-host",
    ):
        assert flag in result.stdout, flag
    top = _cli("--help", cwd=tmp_path)
    assert "web" in top.stdout


def test_host_standalone_without_control_plane(tmp_path: Path) -> None:
    static_dir = _make_static_dir(tmp_path)
    host_port = _free_port()
    host = _start_host(tmp_path, host_port, "--static-dir", str(static_dir))
    try:
        _wait_for_port(host_port)
        with httpx.Client(trust_env=False, timeout=10) as client:
            health = client.get(f"http://127.0.0.1:{host_port}/health")
            assert health.status_code == 200
            assert health.json()["protocol"] == 1

            authorized = {"Authorization": f"Bearer {SERVICE_TOKEN}"}
            assert (
                client.get(f"http://127.0.0.1:{host_port}/sessions", headers=authorized).status_code
                == 200
            )
            assert (
                client.get(f"http://127.0.0.1:{host_port}/commands", headers=authorized).status_code
                == 200
            )
            assert client.get(f"http://127.0.0.1:{host_port}/sessions").status_code == 401

            index = client.get(f"http://127.0.0.1:{host_port}/")
            assert index.status_code == 200
            assert index.headers["x-content-type-options"] == "nosniff"
            assert index.headers["cache-control"] == "no-store"

        status, _, _ = _raw_request(host_port, "OPTIONS", "/sessions", {})
        assert status == 204

        workspace = tmp_path / "ws"
        workspace.mkdir()
        fixture = _mock_fixture(tmp_path)
        with httpx.Client(trust_env=False, timeout=20) as client:
            created = client.post(
                f"http://127.0.0.1:{host_port}/sessions",
                headers={"Authorization": f"Bearer {SERVICE_TOKEN}"},
                json={
                    "workspace": str(workspace),
                    "provider": "mock",
                    "fixture": str(fixture),
                },
            )
            assert created.status_code == 201, created.text
            session_id = str(created.json()["session_id"])
            with client.stream(
                "GET",
                f"http://127.0.0.1:{host_port}/sessions/{session_id}/history/events?from=0",
                headers={"Authorization": f"Bearer {SERVICE_TOKEN}"},
            ) as stream:
                assert stream.status_code == 200
                text = "".join(stream.iter_text())
            assert "stream/end" in text
            assert "history_complete" in text
    finally:
        _stop(host)
