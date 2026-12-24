#!/usr/bin/env python3
"""C-02 4.1 真实端点 spot-check：真实 OpenRouter 端点 + 真实宿主 + 宿主取消活子会话。

与 mock 场的差别：子会话的「慢」来自真实模型与真实 bash，取消落在哪个边界不可控；
判据只看 U1/U2 的四条硬事实（202 先回、子 ABORTED 闭合、父轮 MODEL_COMPLETED、父结果无回执）。
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
import traceback
from pathlib import Path
from typing import Any

import httpx

REPO = Path("/workspace/mini-harness-jvxoojg1")
WORK = Path("/tmp/c02-real")
OUT = WORK / "out"
MODEL = os.environ.get("UAT_REAL_MODEL", "qwen/qwen3.8-27b")
PROXY = os.environ.get("UAT_REAL_PROXY", "http://127.0.0.1:18080")
TOKEN = "uat-real-" + secrets.token_hex(16)
PROMPT = (
    "请用 subagent 工具派一个子会话，task 参数原文照抄这一句："
    "用 bash 工具运行命令 sleep 60（timeout_seconds 填 90），命令返回后只回答 done。"
    "等子会话返回后，只回答：父结束。"
)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> int:
    if WORK.exists():
        shutil.rmtree(WORK)
    sessions = WORK / "sessions"
    workspace = WORK / "ws"
    sessions.mkdir(parents=True)
    workspace.mkdir(parents=True)
    OUT.mkdir(parents=True, exist_ok=True)
    port = free_port()
    log_path = WORK / "host.log"
    log = log_path.open("w", encoding="utf-8")
    env = dict(os.environ)
    env["MINIHNS_HOST_TOKEN"] = TOKEN
    env["UV_LINK_MODE"] = "copy"
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        env.pop(name, None)
    process = subprocess.Popen(
        [
            "uv", "run", "--frozen", "minihns", "host", "--http",
            "--host", "127.0.0.1", "--port", str(port),
            "--provider", "openrouter", "--model", MODEL,
            "--api-key-env", "OPENROUTER_API_KEY", "--proxy", PROXY,
            "--allow-auto-approval", "--max-steps", "8",
            "--session-dir", str(sessions), "--workspace", str(workspace),
        ],
        cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT,
    )  # fmt: skip
    client = httpx.Client(trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=60.0)
    headers = {"Authorization": f"Bearer {TOKEN}"}
    facts: dict[str, Any] = {"model": MODEL, "proxy": PROXY, "port": port}
    checks: list[dict[str, Any]] = []

    def check(item: str, expected: str, actual: Any, ok: bool) -> None:
        checks.append({"item": item, "expected": expected, "actual": actual, "ok": bool(ok)})
        print(f"{'OK ' if ok else 'RED'} {item}: {actual}")

    def records(session_id: str) -> list[dict[str, Any]]:
        path = sessions / f"{session_id}.jsonl"
        if not path.is_file():
            return []
        return [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def wait(predicate: Any, timeout: float, what: str) -> Any:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            value = predicate()
            if value:
                return value
            time.sleep(0.2)
        raise TimeoutError(what)

    try:
        def health_probe() -> dict[str, Any] | None:
            try:
                response = client.get("/health")
            except httpx.HTTPError:
                return None
            if response.status_code != 200:
                return None
            return dict(response.json())

        health = wait(health_probe, 60.0, "host /health")
        facts["health"] = health
        check(
            "冻结面 /health",
            "protocol=1、features=['delta','chunks']、capabilities 五键",
            f"{health.get('protocol')} {health.get('features')} {sorted(health.get('capabilities') or {})}",
            health.get("protocol") == 1
            and health.get("features") == ["delta", "chunks"]
            and len(health.get("capabilities") or {}) == 5,
        )

        created = client.post(
            "/sessions", headers=headers, json={"workspace": str(workspace), "approval": "auto"}
        )
        check("建会话", "201", str(created.status_code), created.status_code == 201)
        root = str(created.json()["session_id"])
        facts["parent"] = root

        posted = client.post(
            f"/sessions/{root}/messages", headers=headers, json={"content": PROMPT}
        )
        check("父 POST /messages", "202", str(posted.status_code), posted.status_code == 202)

        child = wait(
            lambda: next(
                (
                    item
                    for item in client.get("/sessions", headers=headers).json()["sessions"]
                    if item.get("parent_session_id") == root and item.get("status") == "running"
                ),
                None,
            ),
            300.0,
            "真实端点上出现运行中的子会话",
        )
        child_id = str(child["session_id"])
        facts["child"] = child_id
        facts["child_entry"] = child
        child_log = sessions / f"{child_id}.jsonl"

        cancelled = client.post(f"/sessions/{child_id}/cancel", headers=headers)
        facts["cancel"] = {"status": cancelled.status_code, "body": cancelled.json()}
        check(
            "真实端点 cancel 响应",
            "202 + {'cancelled': true}",
            f"{cancelled.status_code} {cancelled.text}",
            cancelled.status_code == 202 and cancelled.json() == {"cancelled": True},
        )
        facts["child_log_at_202"] = [
            record["type"] for record in records(child_id)
        ]
        check(
            "接受即返回",
            "202 到手时子日志尚未闭合",
            facts["child_log_at_202"][-3:],
            bool(facts["child_log_at_202"])
            and records(child_id)[-1].get("type") != "session/end",
        )

        closed = wait(
            lambda: records(child_id)
            if records(child_id) and records(child_id)[-1].get("type") == "session/end"
            else None,
            300.0,
            "子日志以 session/end 闭合",
        )
        kinds = [record["type"] for record in closed]
        facts["child_types"] = kinds
        facts["child_tail"] = [
            {"type": record["type"], "payload": record.get("payload")} for record in closed[-5:]
        ]
        check(
            "子会话收尾",
            "session/end 且 stop_reason=ABORTED",
            closed[-1]["payload"].get("stop_reason"),
            closed[-1]["payload"].get("stop_reason") == "ABORTED",
        )

        parent = wait(
            lambda: records(root)
            if any(record["type"] == "turn/end" for record in records(root))
            else None,
            300.0,
            "父轮 turn/end",
        )
        turn_ends = [record for record in parent if record["type"] == "turn/end"]
        facts["parent_turn_ends"] = [record["payload"] for record in turn_ends]
        facts["parent_types"] = [record["type"] for record in parent]
        check(
            "父轮不取消",
            "MODEL_COMPLETED 且父日志无 error/abort",
            f"{turn_ends[-1]['payload'].get('stop_reason')} abort={facts['parent_types'].count('error/abort')}",
            turn_ends[-1]["payload"].get("stop_reason") == "MODEL_COMPLETED"
            and "error/abort" not in facts["parent_types"],
        )

        calls = {
            record["payload"].get("tool_call_id"): record["payload"].get("name")
            for record in parent
            if record["type"] == "tool/call"
        }
        results = [
            record["payload"]
            for record in parent
            if record["type"] == "tool/result"
            and calls.get(record["payload"].get("tool_call_id")) == "subagent"
        ]
        facts["parent_tool_results"] = results
        ok_result = (
            bool(results)
            and results[-1].get("outcome") == "OK"
            and "subagent" not in results[-1]
            and child_id in str(results[-1].get("content", ""))
            and "（ABORTED）" in str(results[-1].get("content", ""))
        )
        check(
            "父结果无回执",
            "OK、无 subagent 键、content 含子 id 与（ABORTED）",
            results[-1] if results else None,
            ok_result,
        )

        listed = [
            item
            for item in client.get("/sessions", headers=headers).json()["sessions"]
            if item["session_id"] == child_id
        ]
        facts["child_listed"] = listed
        check(
            "列表收敛",
            "一条 ended、parent/depth 不变",
            [(item["status"], item["parent_session_id"] == root, item["depth"]) for item in listed],
            len(listed) == 1 and listed[0]["status"] == "ended" and listed[0]["depth"] == 1,
        )

        again = client.post(
            f"/sessions/{root}/messages", headers=headers, json={"content": "只回答一个词：ok"}
        )
        second = wait(
            lambda: records(root)
            if len([r for r in records(root) if r["type"] == "turn/end"]) >= 2
            else None,
            300.0,
            "父会话第二轮 turn/end",
        )
        facts["turn_ends_after_continue"] = [
            record["payload"].get("stop_reason")
            for record in second
            if record["type"] == "turn/end"
        ]
        check(
            "父会话可继续",
            "第二轮 MODEL_COMPLETED",
            f"{again.status_code} {facts['turn_ends_after_continue']}",
            again.status_code == 202
            and facts["turn_ends_after_continue"][-1] == "MODEL_COMPLETED",
        )
    except Exception as exc:  # noqa: BLE001
        facts["exception"] = f"{type(exc).__name__}: {exc}"
        facts["traceback"] = traceback.format_exc()
        check("真实端点 spot-check 执行", "无异常", f"{type(exc).__name__}: {exc}", False)
    finally:
        facts["checks"] = checks
        facts["verdict"] = "PASS" if all(c["ok"] for c in checks) else "ISSUES"
        (OUT / "real-endpoint.json").write_text(
            json.dumps(facts, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        client.close()
        if process.poll() is None:
            process.terminate()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()
        log.close()
        (OUT / "host.log").write_text(log_path.read_text(encoding="utf-8"), encoding="utf-8")
        for path in sessions.glob("*.jsonl"):
            shutil.copy(path, OUT / path.name)
        print("VERDICT", facts["verdict"])
    return 0 if facts.get("verdict") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
