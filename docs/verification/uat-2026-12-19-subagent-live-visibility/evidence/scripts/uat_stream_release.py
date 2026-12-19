"""边界：同一子会话「连上→读一帧→断开」四次后，第五次仍能连（流计数按断开释放）。"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path("/tmp/uat-run")
EVID = ROOT / "evidence"
CLI = Path("/tmp/uat-vis/.venv/bin/minihns")
TOKEN = "uat-release-token-" + "r" * 24
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> int:
    state = ROOT / "release-state"
    subprocess.run(["rm", "-rf", str(state)], check=False)
    sessions, workspace = state / "sessions", state / "ws"
    sessions.mkdir(parents=True)
    workspace.mkdir(parents=True)
    fixture = state / "slow.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "派一个子代理",
                    "finish_reason": "tool_calls",
                    "tool_calls": [{"id": "c1", "name": "subagent", "arguments": {"task": "慢任务"}}],
                },
                {
                    "content": "先跑一条慢命令",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {
                            "id": "c2",
                            "name": "bash",
                            "arguments": {"command": "sleep 90", "timeout_seconds": 120},
                        }
                    ],
                },
                {"content": "子会话的答案", "finish_reason": "stop"},
                {"content": "父结束", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [
            str(CLI), "host", "--http", "--port", str(port),
            "--session-dir", str(sessions), "--workspace", str(workspace),
            "--provider", "mock", "--fixture", str(fixture), "--allow-auto-approval",
        ],
        cwd=str(ROOT),
        env=dict(os.environ, MINIHNS_HOST_TOKEN=TOKEN),
        stdout=(EVID / "release-host.txt").open("w"),
        stderr=subprocess.STDOUT,
        text=True,
    )
    out: dict[str, object] = {}
    client = httpx.Client(trust_env=False, base_url=base, timeout=30.0)
    try:
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            try:
                if client.get("/health").status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.05)
        root = client.post(
            "/sessions",
            headers=HEADERS,
            json={"workspace": str(workspace), "provider": "mock", "fixture": str(fixture), "approval": "auto"},
        ).json()["session_id"]
        client.post(f"/sessions/{root}/messages", headers=HEADERS, json={"content": "任务"})
        child = None
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline and child is None:
            for item in client.get("/sessions", headers=HEADERS).json()["sessions"]:
                if item.get("parent_session_id") == root:
                    child = item["session_id"]
            time.sleep(0.05)
        out["child"] = child
        statuses = []
        for _ in range(5):
            with client.stream("GET", f"/sessions/{child}/events?from=0", headers=HEADERS) as r:
                statuses.append(r.status_code)
                for line in r.iter_lines():
                    if line == "":
                        break
            time.sleep(0.15)
        out["five_sequential_statuses"] = statuses
        out["child_status"] = client.get(f"/sessions/{child}", headers=HEADERS).json()["status"]
    finally:
        client.close()
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
    (EVID / "stream-release.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
