"""1.3 structured-receipt 真实端点场次 R1–R3（CLI 黑盒）。

用法：<worktree>/.venv/bin/python receipt_scene.py --root <worktree> --out <dir>
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def parse_log(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def receipt_report(log_path: Path) -> dict[str, object]:
    records = parse_log(log_path)
    results = [
        record
        for record in records
        if record.get("type") == "tool/result"
        and record.get("payload", {}).get("name") == "subagent"
    ]
    return {
        "log": str(log_path),
        "records": len(records),
        "types": sorted({str(record.get("type")) for record in records}),
        "tool_results_subagent": [
            {
                "content": record["payload"].get("content"),
                "meta": record["payload"].get("meta"),
                "result": record["payload"].get("result"),
                "content_lines": str(record["payload"].get("content") or "").split("\n"),
            }
            for record in results
        ],
        "session_end": next(
            (
                record.get("payload")
                for record in reversed(records)
                if record.get("type") == "session/end"
            ),
            None,
        ),
    }


def child_report(session_dir: Path, parent_id: str) -> dict[str, object]:
    found = []
    for path in sorted(session_dir.glob("*.jsonl")):
        if path.stem == parent_id:
            continue
        records = parse_log(path)
        start = next(
            (record for record in records if record.get("type") == "session/start"), None
        )
        payload = start.get("payload", {}) if start else {}
        found.append(
            {
                "path": str(path),
                "session_id": path.stem,
                "parent_session_id": payload.get("parent_session_id"),
                "depth": payload.get("depth"),
                "turns": sum(1 for record in records if record.get("type") == "turn/start"),
                "steps": sum(1 for record in records if record.get("type") == "step/start"),
                "model_responses": [
                    record["payload"].get("content")
                    for record in records
                    if record.get("type") == "model/response"
                ],
                "tool_results": [
                    record["payload"].get("name")
                    for record in records
                    if record.get("type") == "tool/result"
                ],
                "end": next(
                    (
                        record.get("payload")
                        for record in reversed(records)
                        if record.get("type") == "session/end"
                    ),
                    None,
                ),
            }
        )
    return {"children": found}


def run_scene(
    *,
    name: str,
    root: Path,
    out_dir: Path,
    prompt: str,
    extra_env: dict[str, str],
    files: dict[str, str],
) -> dict[str, object]:
    run_dir = out_dir / name
    ws = run_dir / "ws"
    sessions = run_dir / "sessions"
    ws.mkdir(parents=True, exist_ok=True)
    sessions.mkdir(parents=True, exist_ok=True)
    for filename, content in files.items():
        (ws / filename).write_text(content)
    proxy = os.environ["HTTPS_PROXY"]
    command = [
        str(root / ".venv/bin/minihns"),
        "run",
        "--provider",
        "openrouter",
        "--proxy",
        "<proxy>",
        "--max-steps",
        "12",
        "--yes",
        "-p",
        prompt,
        "--workspace",
        str(ws),
        "--session-dir",
        str(sessions),
    ]
    real = [proxy if part == "<proxy>" else part for part in command]
    env = dict(os.environ)
    env.update(extra_env)
    started = time.time()
    done = subprocess.run(real, cwd=root, env=env, capture_output=True, text=True, timeout=900)
    elapsed = round(time.time() - started, 1)
    (run_dir / "stdout.txt").write_text(done.stdout)
    (run_dir / "stderr.txt").write_text(done.stderr)
    logs = sorted(sessions.glob("*.jsonl"))
    report: dict[str, object] = {
        "scene": name,
        "command": " ".join(command),
        "exit_code": done.returncode,
        "elapsed_s": elapsed,
        "stdout": done.stdout.strip().splitlines()[-3:],
        "stderr": done.stderr.strip().splitlines()[-6:],
        "logs": [str(log) for log in logs],
    }
    if logs:
        parent = logs[0]
        report["parent"] = receipt_report(parent)
        report["children"] = child_report(sessions, parent.stem)
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--scenes", default="R1,R2,R3")
    args = parser.parse_args()
    root = Path(args.root)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes = {
        "R1": {
            "prompt": (
                "请调用 subagent 工具（必须真的调用，不要自己读文件）：把任务"
                "「读取 inbox.md，并用一句话总结它的内容」交给子会话。拿到子会话结果后，"
                "用一句话告诉我它说了什么。"
            ),
            "files": {"inbox.md": "收件箱：三条待办——修 1.2 真实端点、补 1.1 归档证据、写周报。\n"},
            "env": {},
        },
        "R2": {
            "prompt": (
                "请调用 subagent 工具（必须真的调用），把任务"
                "「读取 missing-inbox.md（它不存在），读完之后不要再做别的事，直接结束」交给子会话，"
                "然后把子会话的结果告诉我。"
            ),
            "files": {},
            "env": {},
        },
        "R3": {
            "prompt": "不要派子代理，直接用一个词回答：ok",
            "files": {},
            "env": {},
        },
        "R2b": {
            "prompt": (
                "请调用 subagent 工具（必须真的调用，不要自己读文件），参数里把 sandbox 设为"
                " danger-full-access，task 设为「读取 inbox.md 并总结」。然后把工具返回的内容"
                "原样告诉我，不要改写。"
            ),
            "files": {"inbox.md": "收件箱：三条待办。\n"},
            "env": {},
        },
        "R2c": {
            "prompt": (
                "请调用 subagent 工具（必须真的调用），参数里把 max_steps 设为 1，task 设为"
                "「依次读取 a.txt、b.txt、c.txt 三个文件，每个文件都要单独读一次」。然后把工具"
                "返回的内容原样告诉我。"
            ),
            "files": {
                "a.txt": "a 的内容\n",
                "b.txt": "b 的内容\n",
                "c.txt": "c 的内容\n",
            },
            "env": {},
        },
    }
    results = []
    for name in args.scenes.split(","):
        spec = scenes[name]
        print(f"== {name} 开始", flush=True)
        report = run_scene(
            name=name,
            root=root,
            out_dir=out_dir,
            prompt=spec["prompt"],
            extra_env=spec["env"],
            files=spec["files"],
        )
        print(f"== {name} 退出码 {report['exit_code']}，{report['elapsed_s']}s", flush=True)
        results.append(report)
    (out_dir / "receipt-scenes.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
