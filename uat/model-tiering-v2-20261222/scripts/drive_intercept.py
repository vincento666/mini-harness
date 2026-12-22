"""UAT 驱动：起假端点 + 真 host，跑三轮，取派生事实。只读产品代码，不改仓库。"""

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
from typing import Any

REPO = Path("/tmp/uat-mt2")
WORK = Path("/tmp/uat-work/run-intercept")
BASE = "http://127.0.0.1:7831"
TOKEN = "uat-token-" + "0" * 30
PARENT_MODEL = "deepseek-reasoner"
BOUND_MODEL = "deepseek-chat"
BOUND_MODEL_V2 = "deepseek-chat-v2"
FAKE_PORT = 8791

CONFIG_V1 = f"""\
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = "{BOUND_MODEL}"

[team.presets.reviewer]
tools = ["read"]
"""

CONFIG_V2 = f"""\
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = "{BOUND_MODEL_V2}"

[team.presets.reviewer]
tools = ["read"]
"""


def read_log(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        parsed = json.loads(line)
        if isinstance(parsed, dict):
            records.append(parsed)
    return records


def session_logs(session_dir: Path) -> dict[str, list[dict[str, Any]]]:
    return {path.stem: read_log(path) for path in sorted(session_dir.glob("*.jsonl"))}


def payloads(records: list[dict[str, Any]], event_type: str) -> list[dict[str, Any]]:
    return [record["payload"] for record in records if record["type"] == event_type]


def wait_for(predicate, *, timeout: float, what: str) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.1)
    raise SystemExit(f"等待超时：{what}")


def http(method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "Host": "127.0.0.1:7831",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read().decode("utf-8")
            return response.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as error:  # type: ignore[attr-defined]
        return error.code, error.read().decode("utf-8")


def members(logs: dict[str, list[dict[str, Any]]], parent_id: str) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for session_id, records in logs.items():
        starts = payloads(records, "session/start")
        if not starts:
            continue
        start = starts[0]
        if start.get("parent_session_id") == parent_id:
            found[session_id] = start
    return found


def main() -> None:
    if WORK.exists():
        shutil.rmtree(WORK)
    (WORK / "sessions").mkdir(parents=True)
    (WORK / "ws").mkdir(parents=True)
    config = WORK / "mini.config.toml"
    config.write_text(CONFIG_V1, encoding="utf-8")

    env = dict(os.environ)
    env["MINIHNS_HOST_TOKEN"] = TOKEN
    # 拦截器跑：密钥用本地假值，证明「读的是同一个环境变量」，不碰真实密钥。
    env["DEEPSEEK_API_KEY"] = "uat-local-fake-key"

    fake = subprocess.Popen(
        [sys.executable, "/tmp/uat-work/fake_llm.py", str(FAKE_PORT), "/tmp/uat-work/fake-llm.jsonl"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    host_log = (WORK / "host.stderr.log").open("w", encoding="utf-8")
    host = subprocess.Popen(
        [
            str(REPO / ".venv/bin/python"),
            "-m",
            "mini_harness.cli.main",
            "host",
            "--http",
            "--host",
            "127.0.0.1",
            "--port",
            "7831",
            "--config",
            str(config),
            "--provider",
            "deepseek",
            "--base-url",
            f"http://127.0.0.1:{FAKE_PORT}/v1",
            "--model",
            PARENT_MODEL,
            "--session-dir",
            str(WORK / "sessions"),
            "--workspace",
            str(WORK / "ws"),
            "--yes",
            "--allow-auto-approval",
            "--approval-timeout",
            "30",
        ],
        cwd=str(REPO),
        env=env,
        stdout=host_log,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        wait_for(
            lambda: _healthy(),
            timeout=30,
            what="host /health",
        )
        status, created = http("POST", "/sessions", {})
        print("create session:", status, created)
        parent_id = created["session_id"]
        result: dict[str, Any] = {"parent_id": parent_id}

        # --- 轮 1：派生 explorer（绑定）与 reviewer（继承） ---
        print("turn1:", http("POST", f"/sessions/{parent_id}/messages", {"content": "PARENT-MARK 建两个成员"}))

        def turn1_done() -> bool:
            logs = session_logs(WORK / "sessions")
            found = members(logs, parent_id)
            if len(found) < 2:
                return False
            parent_records = logs.get(parent_id, [])
            if not payloads(parent_records, "turn/end"):
                return False
            return all(payloads(logs[session_id], "turn/end") for session_id in found)

        wait_for(turn1_done, timeout=120, what="轮1 两个成员跑完一轮")
        logs = session_logs(WORK / "sessions")
        result["turn1"] = _snapshot(logs, parent_id)

        # --- 改表：只换 explorer.model ---
        config.write_text(CONFIG_V2, encoding="utf-8")
        time.sleep(0.2)

        # --- 轮 2：唤醒已派生的 scout（idle 唤醒） ---
        print("turn2:", http("POST", f"/sessions/{parent_id}/messages", {"content": "PARENT-MARK 唤醒 scout"}))
        scout_id = result["turn1"]["by_preset"]["explorer"]["session_id"]

        def scout_woke() -> bool:
            logs = session_logs(WORK / "sessions")
            return len(payloads(logs[scout_id], "turn/end")) >= 2

        wait_for(scout_woke, timeout=120, what="scout 第二次 turn/end")
        result["turn2"] = {
            "scout_session_id": scout_id,
            "scout_model_requests": [
                payload["model"]
                for payload in payloads(session_logs(WORK / "sessions")[scout_id], "model/request")
            ],
        }

        # --- 轮 3：再派生一个 explorer（新模型） ---
        print("turn3:", http("POST", f"/sessions/{parent_id}/messages", {"content": "PARENT-MARK 再派一个"}))

        def turn3_done() -> bool:
            logs = session_logs(WORK / "sessions")
            found = members(logs, parent_id)
            if len(found) < 3:
                return False
            return all(payloads(logs[session_id], "turn/end") for session_id in found)

        wait_for(turn3_done, timeout=120, what="轮3 新成员跑完一轮")
        logs = session_logs(WORK / "sessions")
        result["turn3"] = _snapshot(logs, parent_id)
        result["config_v2"] = CONFIG_V2
        (WORK / "result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        host.send_signal(signal.SIGTERM)
        try:
            host.wait(timeout=15)
        except subprocess.TimeoutExpired:
            host.kill()
        fake.terminate()
        host_log.close()


def _healthy() -> bool:
    try:
        with urllib.request.urlopen(f"{BASE}/health", timeout=2) as response:
            return response.status == 200
    except Exception:
        return False


def _snapshot(logs: dict[str, list[dict[str, Any]]], parent_id: str) -> dict[str, Any]:
    found = members(logs, parent_id)
    by_preset: dict[str, Any] = {}
    for session_id, start in found.items():
        records = logs[session_id]
        entry = {
            "session_id": session_id,
            "preset": start.get("preset"),
            "start_model": start.get("model"),
            "base_url": start.get("base_url"),
            "api_key_env": start.get("api_key_env"),
            "provider": start.get("provider"),
            "tools": start.get("tools"),
            "components": start.get("components"),
            "model_requests": [payload["model"] for payload in payloads(records, "model/request")],
            "request_providers": sorted(
                {payload.get("provider") for payload in payloads(records, "model/request")}
            ),
            "turn_ends": [payload.get("stop_reason") for payload in payloads(records, "turn/end")],
        }
        key = start.get("preset") or session_id
        if key in by_preset:
            key = f"{key}#{session_id[:6]}"
        by_preset[key] = entry
    parent_records = logs.get(parent_id, [])
    parent_start = payloads(parent_records, "session/start")
    return {
        "by_preset": by_preset,
        "parent": {
            "model": parent_start[0].get("model") if parent_start else None,
            "base_url": parent_start[0].get("base_url") if parent_start else None,
            "api_key_env": parent_start[0].get("api_key_env") if parent_start else None,
            "provider": parent_start[0].get("provider") if parent_start else None,
            "model_requests": [payload["model"] for payload in payloads(parent_records, "model/request")],
        },
    }


if __name__ == "__main__":
    main()
