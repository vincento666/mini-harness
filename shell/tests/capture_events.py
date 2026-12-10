"""从真实 mock 会话捕获无游标 `/events` 的 durable 帧，落成 `tests/fixtures/*.jsonl`。

用法（在 `shell/` 下）：`uv run --project .. python tests/capture_events.py`
只保存 durable 帧（带 `id` 的 EventRecord），snapshot / stream/end / delta 不进来。
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SHELL_ROOT = Path(__file__).resolve().parents[1]
TOKEN = "capture-token-0123456789abcdef012345"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def request(port: int, method: str, path: str, body: object | None = None) -> tuple[int, bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    headers = {"Authorization": f"Bearer {TOKEN}"}
    payload = None
    if body is not None:
        payload = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    try:
        conn.request(method, path, body=payload, headers=headers)
        response = conn.getresponse()
        return response.status, response.read()
    finally:
        conn.close()


def wait_ready(port: int) -> None:
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            status, _ = request(port, "GET", "/health")
            if status == 200:
                return
        except OSError:
            pass
        time.sleep(0.1)
    raise SystemExit("宿主未在 30 秒内就绪")


def wait_turn(port: int, session_id: str, min_seq: int) -> int:
    deadline = time.time() + 30
    while time.time() < deadline:
        status, data = request(port, "GET", "/sessions")
        if status == 200:
            for entry in json.loads(data)["sessions"]:
                if (
                    entry["session_id"] == session_id
                    and entry["status"] == "idle"
                    and entry["last_seq"] >= min_seq
                ):
                    return int(entry["last_seq"])
        time.sleep(0.1)
    raise SystemExit("轮次未在 30 秒内完成")


def capture(port: int, session_id: str, last_seq: int) -> list[dict[str, object]]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    conn.request(
        "GET",
        f"/sessions/{session_id}/events",
        headers={"Authorization": f"Bearer {TOKEN}", "Accept": "text/event-stream"},
    )
    response = conn.getresponse()
    frames: list[dict[str, object]] = []
    held: list[str] = []
    seen = -1
    try:
        while seen < last_seq:
            line = response.readline()
            if not line:
                break
            text = line.decode("utf-8").rstrip("\n")
            if text.startswith("data: "):
                held.append(text[6:])
            elif text == "" and held:
                record = json.loads("\n".join(held))
                held = []
                if isinstance(record, dict) and "seq" in record and "type" in record:
                    frames.append(record)
                    seen = int(record["seq"])
    finally:
        conn.close()
    return frames


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="tests/fixtures/mock-turn.jsonl")
    args = parser.parse_args()

    port = free_port()
    with tempfile.TemporaryDirectory() as temp:
        workspace = Path(temp) / "ws"
        workspace.mkdir()
        session_dir = Path(temp) / "sessions"
        env = {**os.environ, "MINIHNS_HOST_TOKEN": TOKEN}
        minihns = str(Path(sys.executable).with_name("minihns"))
        host = subprocess.Popen(
            [
                minihns,
                "host",
                "--http",
                "--port",
                str(port),
                "--workspace",
                str(workspace),
                "--session-dir",
                str(session_dir),
            ],
            cwd=SHELL_ROOT,
            env=env,
        )
        try:
            wait_ready(port)
            status, data = request(
                port,
                "POST",
                "/sessions",
                {
                    "provider": "mock",
                    "fixture": "e2e/fixtures/turns.json",
                    "workspace": str(workspace),
                },
            )
            if status != 201:
                raise SystemExit(f"创建会话失败：{status} {data!r}")
            session_id = str(json.loads(data)["session_id"])
            status, data = request(
                port,
                "POST",
                f"/sessions/{session_id}/messages",
                {"content": "差分捕获"},
            )
            if status != 202:
                raise SystemExit(f"发送消息失败：{status} {data!r}")
            last_seq = wait_turn(port, session_id, 4)
            frames = capture(port, session_id, last_seq)
            request(port, "DELETE", f"/sessions/{session_id}")
        finally:
            host.terminate()
            host.wait(timeout=10)

    out = SHELL_ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "\n".join(json.dumps(frame, ensure_ascii=False) for frame in frames) + "\n",
        encoding="utf-8",
    )
    print(f"捕获 {len(frames)} 条 durable 帧 → {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
