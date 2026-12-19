"""边界：运行中子会话的在连流上限（MAX_SESSION_STREAMS=4）与释放后不泄漏。"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx

ROOT = Path("/tmp/uat-run")
EVID = ROOT / "evidence"
CLI = Path("/tmp/uat-vis/.venv/bin/minihns")
TOKEN = "uat-limit-token-" + "q" * 24
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
SLEEP = 120


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> int:
    state = ROOT / "limit-state"
    subprocess.run(["rm", "-rf", str(state)], check=False)
    sessions = state / "sessions"
    workspace = state / "ws"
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
                            "arguments": {"command": f"sleep {SLEEP}", "timeout_seconds": 60},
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
    env = dict(os.environ, MINIHNS_HOST_TOKEN=TOKEN)
    proc = subprocess.Popen(
        [
            str(CLI),
            "host",
            "--http",
            "--port",
            str(port),
            "--session-dir",
            str(sessions),
            "--workspace",
            str(workspace),
            "--provider",
            "mock",
            "--fixture",
            str(fixture),
            "--allow-auto-approval",
        ],
        cwd=str(ROOT),
        env=env,
        stdout=(EVID / "limit-host.txt").open("w"),
        stderr=subprocess.STDOUT,
        text=True,
    )
    out: dict[str, object] = {"port": port}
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
            json={
                "workspace": str(workspace),
                "provider": "mock",
                "fixture": str(fixture),
                "approval": "auto",
            },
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

        held: list[dict] = []
        opened: list[httpx.Response] = []
        stop = threading.Event()

        def hold(slot: int) -> None:
            c = httpx.Client(trust_env=False, base_url=base, timeout=120.0)
            try:
                with c.stream(
                    "GET", f"/sessions/{child}/events?from=0", headers=HEADERS
                ) as response:
                    held.append({"slot": slot, "status": response.status_code})
                    opened.append(response)
                    for _ in response.iter_lines():
                        if stop.is_set():
                            return
            except Exception as error:  # noqa: BLE001 - 主动关流会抛
                held.append({"slot": slot, "error": repr(error)})
            finally:
                c.close()

        threads = [threading.Thread(target=hold, args=(i,), daemon=True) for i in range(5)]
        for t in threads:
            t.start()
            time.sleep(0.4)
        time.sleep(1.0)
        out["concurrent_statuses"] = sorted(x["status"] for x in held)
        stop.set()
        for response in opened:
            try:
                response.close()
            except Exception:  # noqa: BLE001
                pass
        for t in threads:
            t.join(timeout=1)
        released_at = time.monotonic()
        code = None
        while time.monotonic() - released_at < 10:
            with client.stream(
                "GET", f"/sessions/{child}/events?from=0", headers=HEADERS
            ) as probe:
                code = probe.status_code
            if code == 200:
                break
            time.sleep(0.2)
        out["status_after_release"] = code
        out["release_recovery_seconds"] = round(time.monotonic() - released_at, 2)
        out["child_running"] = client.get(f"/sessions/{child}", headers=HEADERS).json()["status"]
        out["protocol"] = client.get("/health").json()["protocol"]
    finally:
        client.close()
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
    (EVID / "stream-limit.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
