"""点 7：真实端点跑一次派生，取成员实际模型证据与首 chunk TTFT。"""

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
WORK = Path(os.environ.get("UAT_WORK", "/tmp/uat-work/run-real"))
BASE = os.environ.get("UAT_BASE", "http://127.0.0.1:7832")
TOKEN = "uat-real-" + "0" * 31
PARENT_MODEL = os.environ.get("UAT_PARENT_MODEL", "deepseek-reasoner")
BOUND_MODEL = os.environ.get("UAT_BOUND_MODEL", "deepseek-chat")
PROXY = os.environ["HTTPS_PROXY"]

CONFIG = f"""\
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
model = "{BOUND_MODEL}"
"""

PROMPT = (
    "只做一件事：调用 team_spawn(name=\"scout\", preset=\"explorer\", "
    'task="只回答两个字：收到")，拿到结果后用一句话总结本轮，然后结束。不要创建目标。'
)


def read_log(path: Path) -> list[dict[str, Any]]:
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            parsed = json.loads(line)
            if isinstance(parsed, dict):
                records.append(parsed)
    return records


def logs() -> dict[str, list[dict[str, Any]]]:
    return {path.stem: read_log(path) for path in sorted((WORK / "sessions").glob("*.jsonl"))}


def payloads(records: list[dict[str, Any]], event_type: str) -> list[dict[str, Any]]:
    return [record["payload"] for record in records if record["type"] == event_type]


def http(method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "Host": os.environ.get("UAT_HOST_HEADER", "127.0.0.1:7832"),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read().decode("utf-8")
            return response.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8")


def main() -> None:
    if WORK.exists():
        shutil.rmtree(WORK)
    (WORK / "sessions").mkdir(parents=True)
    (WORK / "ws").mkdir(parents=True)
    config = WORK / "mini.config.toml"
    config.write_text(CONFIG, encoding="utf-8")

    env = dict(os.environ)
    env["MINIHNS_HOST_TOKEN"] = TOKEN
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
            os.environ.get("UAT_PORT", "7832"),
            "--config",
            str(config),
            "--provider",
            "deepseek",
            "--model",
            PARENT_MODEL,
            "--proxy",
            PROXY,
            "--session-dir",
            str(WORK / "sessions"),
            "--workspace",
            str(WORK / "ws"),
            "--yes",
            "--allow-auto-approval",
            "--approval-timeout",
            "60",
        ],
        cwd=str(REPO),
        env=env,
        stdout=host_log,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"{BASE}/health", timeout=2) as response:
                    if response.status == 200:
                        break
            except Exception:
                time.sleep(0.2)
        status, created = http("POST", "/sessions", {})
        print("create:", status, created, flush=True)
        parent_id = created["session_id"]
        result: dict[str, Any] = {"parent_id": parent_id, "prompt": PROMPT}

        member_id = None
        for attempt in range(1, 4):
            print(f"message #{attempt}:", http("POST", f"/sessions/{parent_id}/messages", {"content": PROMPT}), flush=True)
            spawn_deadline = time.monotonic() + 180
            while time.monotonic() < spawn_deadline:
                current = logs()
                found = [
                    session_id
                    for session_id, records in current.items()
                    if session_id != parent_id
                    and payloads(records, "session/start")
                ]
                if found:
                    member_id = found[0]
                    break
                if payloads(current.get(parent_id, []), "turn/end"):
                    break
                time.sleep(0.5)
            if member_id is not None:
                break

        if member_id is None:
            result["error"] = "父会话没有派生成员"
        else:
            member_deadline = time.monotonic() + 180
            while time.monotonic() < member_deadline:
                if payloads(logs()[member_id], "turn/end"):
                    break
                time.sleep(0.5)
            current = logs()
            result["member"] = _summary(member_id, current[member_id])
            result["parent"] = _summary(parent_id, current[parent_id])
        result["config"] = CONFIG
        (WORK / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    finally:
        host.send_signal(signal.SIGTERM)
        try:
            host.wait(timeout=20)
        except subprocess.TimeoutExpired:
            host.kill()
        host_log.close()


def _summary(session_id: str, records: list[dict[str, Any]]) -> dict[str, Any]:
    start = payloads(records, "session/start")
    request_events = [record for record in records if record["type"] == "model/request"]
    chunk_events = [record for record in records if record["type"] == "assistant/chunk"]
    responses = payloads(records, "model/response")
    first_request = request_events[0] if request_events else None
    first_chunk = chunk_events[0] if chunk_events else None
    ttft_ms: float | None = None
    if first_request is not None and first_chunk is not None:
        ttft_ms = round((_ts(first_chunk) - _ts(first_request)) * 1000, 1)
    return {
        "session_id": session_id,
        "entry": start[0].get("entry") if start else None,
        "preset": start[0].get("preset") if start else None,
        "start_model": start[0].get("model") if start else None,
        "base_url": start[0].get("base_url") if start else None,
        "api_key_env": start[0].get("api_key_env") if start else None,
        "model_requests": [payload.get("model") for payload in payloads(records, "model/request")],
        "first_token_ms_logged": [payload.get("first_token_ms") for payload in responses],
        "first_chunk_wall_ms": ttft_ms,
        "first_chunk_ts": first_chunk["ts"] if first_chunk else None,
        "first_request_ts": first_request["ts"] if first_request else None,
        "response_block_types": [
            sorted({block.get("type") for block in (payload.get("blocks") or [])})
            for payload in responses
        ],
        "response_has_reasoning": any(
            "reasoning" in json.dumps(payload.get("blocks") or [])
            for payload in responses
        ),
        "reasoning_content_present": any(
            json.dumps(record["payload"]).find("reasoning") >= 0 for record in chunk_events
        ),
        "usage": [payload.get("usage") for payload in responses],
        "stop_reasons": [payload.get("stop_reason") for payload in payloads(records, "turn/end")],
        "turn_ends": len(payloads(records, "turn/end")),
    }


def _ts(record: dict[str, Any]) -> float:
    from datetime import datetime

    return datetime.fromisoformat(record["ts"]).timestamp()


if __name__ == "__main__":
    main()
