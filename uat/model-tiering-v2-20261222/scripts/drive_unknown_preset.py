"""点 2 补充：派发期兜底检查——未知 preset 必须是 TOOL_ARGS_INVALID 且不建子日志。"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path("/tmp/uat-mt2")
WORK = Path("/tmp/uat-work/run-unknown-preset")
BASE = "http://127.0.0.1:7834"
TOKEN = "uat-unknown-" + "0" * 28
PORT = "8794"

CONFIG = """\
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = "deepseek-chat"
"""


def http(method: str, path: str, body: dict | None = None) -> tuple[int, object]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "Host": "127.0.0.1:7834",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        raw = response.read().decode()
        return response.status, json.loads(raw) if raw else None


def main() -> None:
    if WORK.exists():
        shutil.rmtree(WORK)
    (WORK / "sessions").mkdir(parents=True)
    (WORK / "ws").mkdir(parents=True)
    config = WORK / "mini.config.toml"
    config.write_text(CONFIG, encoding="utf-8")

    env = dict(os.environ)
    env["MINIHNS_HOST_TOKEN"] = TOKEN
    env["UAT_MODE"] = "unknown-preset"
    env["DEEPSEEK_API_KEY"] = "uat-local-fake-key"
    fake = subprocess.Popen(
        [sys.executable, "/tmp/uat-work/fake_llm.py", PORT, "/tmp/uat-work/fake-unknown.jsonl"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    host_log = (WORK / "host.stderr.log").open("w")
    host = subprocess.Popen(
        [
            str(REPO / ".venv/bin/python"), "-m", "mini_harness.cli.main", "host", "--http",
            "--host", "127.0.0.1", "--port", "7834", "--config", str(config),
            "--provider", "deepseek", "--base-url", f"http://127.0.0.1:{PORT}/v1",
            "--model", "deepseek-reasoner", "--session-dir", str(WORK / "sessions"),
            "--workspace", str(WORK / "ws"), "--yes", "--allow-auto-approval",
        ],
        cwd=str(REPO), env=env, stdout=host_log, stderr=subprocess.STDOUT, text=True,
    )
    try:
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            try:
                urllib.request.urlopen(f"{BASE}/health", timeout=2)
                break
            except Exception:
                time.sleep(0.2)
        _, created = http("POST", "/sessions", {})
        parent_id = created["session_id"]
        http("POST", f"/sessions/{parent_id}/messages", {"content": "PARENT-MARK 派一个幽灵档"})
        deadline = time.monotonic() + 120
        records: list[dict] = []
        while time.monotonic() < deadline:
            path = WORK / "sessions" / f"{parent_id}.jsonl"
            records = [
                json.loads(line)
                for line in path.read_text().splitlines()
                if line.strip()
            ]
            if any(record["type"] == "turn/end" for record in records):
                break
            time.sleep(0.3)
        results = [record["payload"] for record in records if record["type"] == "tool/result"]
        files = sorted(p.name for p in (WORK / "sessions").glob("*.jsonl"))
        summary = {
            "tool_results": [
                {k: payload.get(k) for k in ("outcome", "content", "meta")} for payload in results
            ],
            "session_files": files,
            "child_sessions": len(files) - 1,
            "stop_reasons": [
                record["payload"].get("stop_reason")
                for record in records
                if record["type"] == "turn/end"
            ],
        }
        (WORK / "result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    finally:
        host.send_signal(signal.SIGTERM)
        try:
            host.wait(timeout=15)
        except subprocess.TimeoutExpired:
            host.kill()
        fake.terminate()
        host_log.close()


if __name__ == "__main__":
    main()
