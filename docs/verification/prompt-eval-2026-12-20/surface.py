"""提示词面采集：用本地 recording 端点抓真实请求体（不需要 API key）。

量的是「模型每轮实际看到什么」：tools schema、system 文本、契约消息。它不是成功率，
但能解释 A0–A4 的差异来自哪里，也是 P0/P1/P3 判据的输入。
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
from collections.abc import Iterable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
BOOTSTRAP = "from mini_harness.cli.main import main; raise SystemExit(main())"

GOAL_V4_MARK = "创建目标只是登记长任务"
GOAL_V3_MARK = "纯问答、寒暄或一步能做完的小改动不要建目标"
GOAL_FLOW = ("建完就结束本轮", "只做本轮计划", "第一步就建目标")
CONTRACT_SENTINEL = "产物纪律：报告要写清样本数"


class Recorder:
    def __init__(self) -> None:
        self.bodies: list[dict[str, Any]] = []
        self.lock = threading.Lock()

    def add(self, body: dict[str, Any]) -> None:
        with self.lock:
            self.bodies.append(body)

    def last(self) -> dict[str, Any]:
        with self.lock:
            return self.bodies[-1]


def make_handler(recorder: Recorder) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("content-length", "0"))
            body = self.rfile.read(length)
            try:
                recorder.add(json.loads(body))
            except json.JSONDecodeError:
                recorder.add({"invalid": body.decode("utf-8", "replace")[:200]})
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            chunks = [
                {
                    "id": "rec",
                    "object": "chat.completion.chunk",
                    "created": 0,
                    "model": "record",
                    "choices": [
                        {"index": 0, "delta": {"content": "pong"}, "finish_reason": None}
                    ],
                },
                {
                    "id": "rec",
                    "object": "chat.completion.chunk",
                    "created": 0,
                    "model": "record",
                    "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
                },
            ]
            for chunk in chunks:
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()

        def log_message(self, *args: Any) -> None:
            pass

    return Handler


def schema_stats(value: Any) -> dict[str, int]:
    counts = {"title": 0, "default": 0, "nullable_anyof": 0}
    if isinstance(value, list):
        for item in value:
            for key, count in schema_stats(item).items():
                counts[key] += count
    elif isinstance(value, dict):
        if "title" in value:
            counts["title"] += 1
        if "default" in value:
            counts["default"] += 1
        branches = value.get("anyOf")
        if isinstance(branches, list) and len(branches) == 2:
            if any(item == {"type": "null"} for item in branches):
                counts["nullable_anyof"] += 1
        for item in value.values():
            for key, count in schema_stats(item).items():
                counts[key] += count
    return counts


def system_text(body: dict[str, Any]) -> str:
    parts: list[str] = []
    for message in body.get("messages") or []:
        if isinstance(message, dict) and message.get("role") == "system":
            content = message.get("content")
            if isinstance(content, str):
                parts.append(content)
    return "\n\n".join(parts)


def contract_of(body: dict[str, Any]) -> str:
    for message in body.get("messages") or []:
        if not isinstance(message, dict):
            continue
        content = message.get("content")
        if isinstance(content, str) and "Instructions from:" in content:
            return content
    return ""


def token_count(text: str, encoding: Any) -> int | None:
    if encoding is None:
        return None
    return len(encoding.encode(text))


def measure(body: dict[str, Any], agents_bytes: int, encoding: Any) -> dict[str, Any]:
    tools = body.get("tools") or []
    system = system_text(body)
    contract = contract_of(body)
    descriptions = {
        item.get("function", {}).get("name"): item.get("function", {}).get("description", "")
        for item in tools
        if isinstance(item, dict)
    }
    goal_desc = descriptions.get("create_goal", "") or ""
    stats = schema_stats(tools)
    wire = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
    return {
        "tool_count": len(tools),
        "tool_names": [
            item.get("function", {}).get("name")
            for item in tools
            if isinstance(item, dict)
        ],
        "tool_families": {
            "goal": "create_goal" in descriptions,
            "subagent": "subagent" in descriptions,
            "todo": "todo" in descriptions,
            "memory": "memory" in descriptions,
            "present": "present" in descriptions,
        },
        "schema_title_keys": stats["title"],
        "schema_default_keys": stats["default"],
        "schema_nullable_anyof": stats["nullable_anyof"],
        "system_bytes": len(system.encode("utf-8")),
        "system_tokens_cl100k": token_count(system, encoding),
        "system_has_tool_list": "可用工具：" in system,
        "goal_policy_version": (
            "v3" if GOAL_V3_MARK in system else ("v4" if GOAL_V4_MARK in system else "unknown")
        ),
        "goal_flow_in_system": any(phrase in system for phrase in GOAL_FLOW),
        "goal_desc_bytes": len(goal_desc.encode("utf-8")),
        "goal_flow_in_create_goal_desc": any(phrase in goal_desc for phrase in GOAL_FLOW),
        "contract_bytes": len(contract.encode("utf-8")),
        "contract_original_bytes": agents_bytes,
        "contract_has_outline": any(
            line.startswith("- ") for line in contract.splitlines()
        ),
        "contract_has_read_hint": "先 read" in contract or "read AGENTS.md" in contract,
        "contract_body_inlined": CONTRACT_SENTINEL in contract,
        "contract_truncated": "正文未注入" in contract,
        "tools_tokens_cl100k": token_count(
            json.dumps(tools, ensure_ascii=False, separators=(",", ":")), encoding
        ),
        "wire_bytes": len(wire.encode("utf-8")),
        "wire_tokens_cl100k": token_count(wire, encoding),
    }


def run_capture(
    *,
    level: str,
    level_root: Path,
    workspace: Path,
    port: int,
    agent_home: Path,
    sessions: Path,
) -> dict[str, Any] | None:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(level_root / "src")
    env["MINIHNS_HOME"] = str(agent_home)
    env["PROMPT_EVAL_KEY"] = "dummy"
    cmd = [
        sys.executable,
        "-c",
        BOOTSTRAP,
        "run",
        "-p",
        "hi",
        "--workspace",
        str(workspace),
        "--session-dir",
        str(sessions),
        "--provider",
        "openai",
        "--base-url",
        f"http://127.0.0.1:{port}/v1",
        "--model",
        "record-model",
        "--api-key-env",
        "PROMPT_EVAL_KEY",
        "--max-steps",
        "1",
        "--stream",
        "--yes",
    ]
    proc = subprocess.run(
        cmd, cwd=workspace, env=env, capture_output=True, text=True, timeout=120
    )
    if proc.returncode != 0:
        print(
            f"{level}: capture failed exit={proc.returncode}: {proc.stderr[-500:]}",
            file=sys.stderr,
        )
        return None
    return {"exit": proc.returncode}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=HERE / "cases.json")
    parser.add_argument("--levels-root", type=Path, default=Path("/tmp/prompt-eval/levels"))
    parser.add_argument("--levels", default="A0,A1,A2,A3,A4")
    parser.add_argument("--out", type=Path, default=HERE / "results" / "surface.json")
    args = parser.parse_args(argv)
    payload = json.loads(args.cases.read_text(encoding="utf-8"))
    big_agents = next(
        case["files"]["AGENTS.md"]
        for case in payload["cases"]
        if case["id"] == "p3-big-contract-rule"
    )
    try:
        import tiktoken

        encoding: Any = tiktoken.get_encoding("cl100k_base")
    except Exception as error:  # noqa: BLE001
        print(f"tiktoken unavailable, token fields null: {error}", file=sys.stderr)
        encoding = None

    recorder = Recorder()
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(recorder))
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()

    levels = [item.strip() for item in args.levels.split(",") if item.strip()]
    rows: list[dict[str, Any]] = []
    for level in levels:
        level_root = args.levels_root / level
        scenarios: Iterable[tuple[str, str]] = (
            ("empty", "default"),
            ("big_contract", "default"),
            ("empty", "core"),
        )
        for scenario, arm in scenarios:
            if arm == "core" and level not in {"A3", "A4"}:
                continue
            root = Path(tempfile.mkdtemp(prefix=f"surface-{level}-{scenario}-{arm}-"))
            workspace = root / "workspace"
            workspace.mkdir()
            if scenario == "big_contract":
                (workspace / "AGENTS.md").write_text(big_agents, encoding="utf-8")
            config_lines: list[str] = []
            if arm == "core":
                config_lines.append('tools = "core"')
            if config_lines:
                (workspace / "mini.config.toml").write_text(
                    "\n".join(config_lines) + "\n", encoding="utf-8"
                )
            sessions = root / "sessions"
            sessions.mkdir()
            before = len(recorder.bodies)
            outcome = run_capture(
                level=level,
                level_root=level_root,
                workspace=workspace,
                port=port,
                agent_home=root / "home",
                sessions=sessions,
            )
            if outcome is None or len(recorder.bodies) == before:
                rows.append(
                    {
                        "level": level,
                        "scenario": scenario,
                        "arm": arm,
                        "error": "no request captured",
                    }
                )
                continue
            body = recorder.last()
            metrics = measure(body, len(big_agents.encode("utf-8")), encoding)
            rows.append(
                {
                    "level": level,
                    "commit": payload["levels"][level]["commit"],
                    "scenario": scenario,
                    "arm": arm,
                    **metrics,
                }
            )
            print(
                f"{level} {scenario} {arm}: tools={metrics['tool_count']} "
                f"system={metrics['system_tokens_cl100k']}tok "
                f"contract={metrics['contract_bytes']}B "
                f"policy={metrics['goal_policy_version']}"
            )
    server.shutdown()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps({"rows": rows}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
