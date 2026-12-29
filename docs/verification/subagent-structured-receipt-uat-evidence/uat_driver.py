"""独立 UAT 驱动：黑盒起 `minihns host`，逐场读 /history/events 与子日志。

不属于仓库代码，只作为本次 UAT 的执行器；证据全部来自子进程 + HTTP 读面 + 日志文件。
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

TOKEN = "uat-independent-" + "x" * 40
OUT = Path(os.environ.get("UAT_OUT", "/tmp/uat-evidence"))


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}


def start_host(cwd: Path, port: int, session_dir: Path) -> subprocess.Popen[str]:
    env = dict(os.environ)
    env["MINIHNS_HOST_TOKEN"] = TOKEN
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        env.pop(name, None)
    return subprocess.Popen(
        [
            sys.executable,
            "-m",
            "mini_harness.cli.main",
            "host",
            "--http",
            "--port",
            str(port),
            "--session-dir",
            str(session_dir),
            "--allow-auto-approval",
        ],
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def wait_health(port: int, timeout: float = 30.0) -> None:
    deadline = time.monotonic() + timeout
    with httpx.Client(trust_env=False, timeout=0.5) as client:
        while time.monotonic() < deadline:
            try:
                if client.get(f"http://127.0.0.1:{port}/health").status_code == 200:
                    return
            except httpx.HTTPError:
                time.sleep(0.05)
    raise RuntimeError("host 没有在超时内响应 /health")


def frames(response: httpx.Response) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    fields: dict[str, str] = {}
    for line in response.iter_lines():
        if line == "":
            if fields:
                out.append(fields)
                fields = {}
            continue
        name, _, value = line.partition(":")
        fields[name] = value.removeprefix(" ")
    if fields:
        out.append(fields)
    return out


def history(client: httpx.Client, session_id: str) -> list[dict[str, object]]:
    with client.stream(
        "GET", f"/sessions/{session_id}/history/events?from=0", headers=headers()
    ) as stream:
        all_frames = frames(stream)
    return [json.loads(frame["data"]) for frame in all_frames if "id" in frame]


def wait_idle(client: httpx.Client, session_id: str, timeout: float = 40.0) -> dict[str, object]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = client.get(f"/sessions/{session_id}", headers=headers()).json()
        if state["status"] == "idle":
            return dict(state)
        time.sleep(0.05)
    raise RuntimeError("会话没有回到 idle")


def child_view(
    root: str, sessions: list[dict[str, object]], session_dir: Path
) -> dict[str, object] | None:
    """从 `/sessions` 找父名下的子条目，再读子日志数轮/步（回执要与它对得上）。"""
    entry = next((item for item in sessions if item.get("parent_session_id") == root), None)
    if entry is None:
        return None
    child_id = str(entry.get("session_id"))
    path = session_dir / f"{child_id}.jsonl"
    if not path.is_file():
        return {
            "child_session_id": child_id,
            "listed": entry,
            "log": str(path),
            "readable": False,
        }
    child_records = [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    ends = [r for r in child_records if r["type"] == "turn/end"]
    starts = [r for r in child_records if r["type"] == "session/start"]
    return {
        "child_session_id": child_id,
        "listed": entry,
        "log": str(path),
        "readable": True,
        "log_record_session_id": child_records[0]["session_id"],
        "log_session_start": starts[0]["payload"] if starts else None,
        "turns": sum(1 for r in child_records if r["type"] == "turn/start"),
        "steps": sum(1 for r in child_records if r["type"] == "step/start"),
        "last_turn_end_stop_reason": ends[-1]["payload"].get("stop_reason") if ends else None,
        "types_tail": [r["type"] for r in child_records][-6:],
    }


def run_scenario(
    name: str,
    fixture_entries: list[dict[str, object]],
    *,
    sandbox: str | None = "workspace-write",
    message: str = "任务",
) -> dict[str, object]:
    root_dir = Path(f"/tmp/uat-runs/{name}")
    if root_dir.exists():
        subprocess.run(["rm", "-rf", str(root_dir)], check=True)
    root_dir.mkdir(parents=True)
    workspace = root_dir / "workspace"
    workspace.mkdir()
    session_dir = root_dir / "sessions"
    fixture = root_dir / "fixture.json"
    fixture.write_text(json.dumps(fixture_entries, ensure_ascii=False), encoding="utf-8")

    port = free_port()
    process = start_host(root_dir, port, session_dir)
    result: dict[str, object] = {"scenario": name, "port": port}
    try:
        wait_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=60.0
        ) as client:
            body: dict[str, object] = {
                "workspace": str(workspace),
                "provider": "mock",
                "fixture": str(fixture),
                "approval": "auto",
            }
            if sandbox is not None:
                body["sandbox"] = sandbox
            created = client.post("/sessions", headers=headers(), json=body)
            result["create_status"] = created.status_code
            if created.status_code != 201:
                result["create_body"] = created.text
                return result
            root = str(created.json()["session_id"])
            result["root_session_id"] = root
            sent = client.post(
                f"/sessions/{root}/messages", headers=headers(), json={"content": message}
            )
            result["message_status"] = sent.status_code
            result["root_state"] = wait_idle(client, root)
            result["sessions"] = client.get("/sessions", headers=headers()).json()["sessions"]
            first = history(client, root)
            second = history(client, root)
            result["history_first_equals_second"] = first == second
            result["record_types"] = [r["type"] for r in first]
            tool_results = [
                r for r in first if r["type"] == "tool/result" and "subagent" in r["payload"]
            ]
            result["subagent_tool_results"] = [r["payload"] for r in tool_results]
            result["tool_calls"] = [
                r["payload"].get("name")
                for r in first
                if r["type"] == "tool/call"
            ]
            result["child"] = child_view(root, result["sessions"], session_dir)
            result["workspace_files"] = sorted(
                str(path.relative_to(workspace)) for path in workspace.rglob("*") if path.is_file()
            )
            result["hashes"] = {
                "first": __import__("hashlib").sha256(
                    json.dumps(first, ensure_ascii=False, sort_keys=True).encode()
                ).hexdigest(),
                "second": __import__("hashlib").sha256(
                    json.dumps(second, ensure_ascii=False, sort_keys=True).encode()
                ).hexdigest(),
            }
            (OUT / f"{name}-history.json").write_text(
                json.dumps(first, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            (OUT / f"{name}-second-history.json").write_text(
                json.dumps(second, ensure_ascii=False, indent=2), encoding="utf-8"
            )
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
        result["host_exit"] = process.returncode
        log = process.stdout.read() if process.stdout else ""
        (OUT / f"{name}-host.log").write_text(log, encoding="utf-8")
    return result


SUCCESS_FIXTURE: list[dict[str, object]] = [
    {
        "content": "派一个子代理",
        "finish_reason": "tool_calls",
        "tool_calls": [
            {"id": "c1", "name": "subagent", "arguments": {"task": "写一个文件并回答"}}
        ],
    },
    {
        "content": "先写文件",
        "finish_reason": "tool_calls",
        "tool_calls": [
            {
                "id": "c2",
                "name": "write",
                "arguments": {"file_path": "child.md", "content": "子会话写入\n"},
            }
        ],
    },
    {"content": "子会话的答案", "finish_reason": "stop"},
    {"content": "父结束", "finish_reason": "stop"},
]

FAILURE_FIXTURE: list[dict[str, object]] = [
    {
        "content": "派一个子代理",
        "finish_reason": "tool_calls",
        "tool_calls": [{"id": "c1", "name": "subagent", "arguments": {"task": "会撞 provider"}}],
    }
]

PRE_SPAWN_FIXTURE: list[dict[str, object]] = [
    {
        "content": "派一个宽档位的子代理",
        "finish_reason": "tool_calls",
        "tool_calls": [
            {
                "id": "c1",
                "name": "subagent",
                "arguments": {"task": "越界档位", "sandbox": "danger-full-access"},
            }
        ],
    },
    {"content": "父结束", "finish_reason": "stop"},
]

EMPTY_CLOSING_FIXTURE: list[dict[str, object]] = [
    {
        "content": "派一个只调工具的子代理",
        "finish_reason": "tool_calls",
        "tool_calls": [{"id": "c1", "name": "subagent", "arguments": {"task": "只调工具"}}],
    },
    {
        "content": "只写文件",
        "finish_reason": "tool_calls",
        "tool_calls": [
            {
                "id": "c2",
                "name": "write",
                "arguments": {"file_path": "only-tool.md", "content": "只调工具\n"},
            }
        ],
    },
    {"content": "", "finish_reason": "stop"},
    {"content": "父结束", "finish_reason": "stop"},
]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    scenarios = {
        "U1": lambda: run_scenario("U1", SUCCESS_FIXTURE),
        "U2": lambda: run_scenario("U2", SUCCESS_FIXTURE),
        "U3": lambda: run_scenario("U3", FAILURE_FIXTURE),
        "U4": lambda: run_scenario("U4", PRE_SPAWN_FIXTURE),
        "U5": lambda: run_scenario("U5", EMPTY_CLOSING_FIXTURE),
        "U6": lambda: run_scenario("U6", SUCCESS_FIXTURE),
    }
    only = sys.argv[1:]
    summary: dict[str, object] = {}
    for name, run in scenarios.items():
        if only and name not in only:
            continue
        print(f"== {name} ==", flush=True)
        try:
            summary[name] = run()
        except Exception as exc:  # noqa: BLE001 - 证据脚本要把异常留在产物里
            summary[name] = {"scenario": name, "error": repr(exc)}
        (OUT / f"{name}.json").write_text(
            json.dumps(summary[name], ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(json.dumps(summary[name], ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
