"""UAT 共享夹具：录制型假 OpenAI 兼容端点 + minihns host 启停。只读仓库，不改产品代码。"""

from __future__ import annotations

import json
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx

ROOT = Path("/workspace/uat-credentials-v3")
BIN = ROOT / ".venv/bin/minihns"
HOST_TOKEN = "uat-host-token-0123456789abcdef0123456789"


class Recorder:
    def __init__(self) -> None:
        self.items: list[dict[str, object]] = []
        self.lock = threading.Lock()

    def add(self, item: dict[str, object]) -> None:
        with self.lock:
            self.items.append(item)

    def snapshot(self) -> list[dict[str, object]]:
        with self.lock:
            return list(self.items)


REC = Recorder()


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args: object) -> None:  # 静音
        return

    def do_GET(self) -> None:  # /v1/models
        body = json.dumps({"data": [{"id": "uat-model"}]}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        length = int(self.headers.get("content-length") or 0)
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw or b"{}")
        except ValueError:
            payload = {}
        REC.add(
            {
                "path": self.path,
                "authorization": self.headers.get("authorization"),
                "model": payload.get("model"),
                "stream": payload.get("stream"),
            }
        )
        chunks = [
            {
                "id": "chatcmpl-uat",
                "object": "chat.completion.chunk",
                "choices": [
                    {"index": 0, "delta": {"role": "assistant", "content": "pong"}, "finish_reason": None}
                ],
            },
            {
                "id": "chatcmpl-uat",
                "object": "chat.completion.chunk",
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        ]
        data = ("".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n").encode()
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def start_endpoint() -> tuple[ThreadingHTTPServer, str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    return server, f"http://127.0.0.1:{port}/v1"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def base_env() -> dict[str, str]:
    """干净基线：去掉继承环境里可能当密钥用的变量，避免覆盖被测的三层优先级。"""
    import os

    env = {k: v for k, v in os.environ.items()}
    for name in ("DEEPSEEK_API_KEY", "OPENROUTER_API_KEY", "MINIHNS_PROVIDER_TOKEN"):
        env.pop(name, None)
    return env


class Host:
    def __init__(self, env: dict[str, str], extra_args: tuple[str, ...] = ()) -> None:
        self.port = free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.proc = subprocess.Popen(
            [str(BIN), "host", "--http", "--host", "127.0.0.1", "--port", str(self.port), *extra_args],
            cwd=str(ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.env = env

    def wait_ready(self, timeout: float = 40.0) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.proc.poll() is not None:
                return False
            try:
                response = httpx.get(f"{self.url}/health", headers=self.headers, timeout=0.5)
                if response.status_code == 200:
                    return True
            except httpx.HTTPError:
                pass
            time.sleep(0.1)
        return False

    @property
    def headers(self) -> dict[str, str]:
        return {"authorization": f"Bearer {HOST_TOKEN}"}

    def call(self, method: str, path: str, body: object | None = None, timeout: float = 30.0):
        return httpx.request(
            method, f"{self.url}{path}", headers=self.headers, json=body, timeout=timeout
        )

    def stop(self) -> tuple[str, str]:
        self.proc.terminate()
        try:
            out, err = self.proc.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            out, err = self.proc.communicate()
        return out, err


def wait_request(before: int, timeout: float = 30.0) -> dict[str, object] | None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        snapshot = REC.snapshot()
        if len(snapshot) > before:
            return snapshot[before]
        time.sleep(0.05)
    return None


def send_message(host: Host, session_id: str, content: str) -> tuple[int, str]:
    """发一条消息并等这一轮的请求打完；429 时退避重试。"""
    for _ in range(60):
        before = len(REC.snapshot())
        response = host.call("POST", f"/sessions/{session_id}/messages", {"content": content})
        if response.status_code != 429:
            if response.status_code >= 300:
                return response.status_code, response.text
            seen = wait_request(before)
            time.sleep(0.8)
            return response.status_code, json.dumps(seen, ensure_ascii=False)
        time.sleep(0.3)
    return 429, "会话一直忙"


def make_home(tmp: Path, config: Path | None = None) -> tuple[Path, Path]:
    home = tmp / "home"
    home.mkdir(parents=True, exist_ok=True)
    home.chmod(0o700)
    conf = config or (tmp / "config")
    conf.mkdir(parents=True, exist_ok=True)
    return home, conf


def env_for(home: Path, conf: Path, extra: dict[str, str] | None = None) -> dict[str, str]:
    env = base_env()
    env["MINIHNS_HOME"] = str(home)
    env["MINIHNS_CONFIG_DIR"] = str(conf)
    env["MINIHNS_HOST_TOKEN"] = HOST_TOKEN
    env.update(extra or {})
    return env


def write_v2(config: Path, records: list[dict[str, object]], default_id: str | None = None) -> None:
    payload = {"version": 2, "default_id": default_id, "providers": records}
    (config / "providers.json").write_text(json.dumps(payload), encoding="utf-8")


def write_v1(config: Path, records: list[dict[str, object]], default_id: str | None = None) -> None:
    payload = {"version": 1, "default_id": default_id, "providers": records}
    (config / "providers.json").write_text(json.dumps(payload), encoding="utf-8")
