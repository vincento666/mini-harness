#!/usr/bin/env python3
"""Minimal E1 eval runner: run a task in an isolated workspace and report from its JSONL log."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TASKS_ROOT = Path(__file__).resolve().parent / "tasks"
DEFAULT_OUT_ROOT = REPO_ROOT / "docs" / "verification" / "eval"
REQUIRED_TASK_FILES = ("prompt.md", "workspace", "check.py", "meta.json")
CLI_BOOTSTRAP = "from mini_harness.cli.main import main; raise SystemExit(main())"
SECRET_ENV_VARS = ("OPENROUTER_API_KEY", "MINIHNS_API_KEY", "DEEPSEEK_API_KEY")
SECRET_PATTERN = re.compile(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{8,}")
REPORT_FIELDS = (
    "commit",
    "provider",
    "task",
    "split",
    "mode",
    "human_review",
    "valid",
    "success",
    "steps",
    "tool_calls",
    "input_tokens",
    "output_tokens",
    "first_token_ms",
    "peak_context",
    "compaction_count",
    "bytes_saved",
    "wall_clock",
    "max_concurrency",
    "approvals",
    "denials",
    "replay",
)


def redact(text: str) -> str:
    for name in SECRET_ENV_VARS:
        value = os.environ.get(name)
        if value:
            text = text.replace(value, "[REDACTED]")
    return SECRET_PATTERN.sub("[REDACTED]", text)


def discover_tasks(tasks_root: Path) -> dict[str, Path]:
    tasks: dict[str, Path] = {}
    if not tasks_root.is_dir():
        return tasks
    for entry in sorted(tasks_root.iterdir()):
        if entry.is_dir() and all((entry / name).exists() for name in REQUIRED_TASK_FILES):
            tasks[entry.name] = entry
    return tasks


def task_split(task_dir: Path) -> str:
    meta = json.loads((task_dir / "meta.json").read_text(encoding="utf-8"))
    split = meta.get("split")
    if split not in {"held-in", "held-out"}:
        raise ValueError(f"{task_dir.name}: meta.json split must be held-in or held-out")
    return split


def task_text(task_dir: Path) -> str:
    parts = [(task_dir / "prompt.md").read_text(encoding="utf-8")]
    for path in sorted((task_dir / "workspace").rglob("*")):
        if path.is_file() and path.suffix.lower() in {
            ".md",
            ".txt",
            ".py",
            ".json",
            ".toml",
            ".yaml",
            ".yml",
        }:
            parts.append(path.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


def check_leaks(tasks: dict[str, Path]) -> int:
    held_out = {
        name: task_text(task_dir)
        for name, task_dir in tasks.items()
        if task_split(task_dir) == "held-out"
    }
    for name, task_dir in tasks.items():
        if task_split(task_dir) != "held-in":
            continue
        text = task_text(task_dir)
        for other, other_text in held_out.items():
            for line in other_text.splitlines():
                line = line.strip()
                if len(line) < 20 or line not in text:
                    continue
                print(
                    f"leak: {name} contains held-out text from {other}: {line[:80]}",
                    file=sys.stderr,
                )
                return 2
    return 0


def git_commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() or "unknown"


def read_metrics(session_dir: Path) -> tuple[int, int, int, int, Path | None]:
    logs = sorted(session_dir.glob("*.jsonl"), key=lambda path: path.stat().st_mtime)
    if not logs:
        return 0, 0, 0, 0, None
    log = logs[-1]
    steps = tool_calls = input_tokens = output_tokens = 0
    for line in log.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        event_type = record.get("type")
        payload = record.get("payload") or {}
        if event_type == "step/start":
            steps += 1
        elif event_type == "tool/call":
            tool_calls += 1
        elif event_type == "model/response":
            usage = payload.get("usage") or {}
            input_tokens += int(usage.get("input_tokens", 0))
            output_tokens += int(usage.get("output_tokens", 0))
    return steps, tool_calls, input_tokens, output_tokens, log


def run_command(
    args: argparse.Namespace,
    task_dir: Path,
    workspace: Path,
    session_dir: Path,
    prompt: str,
) -> list[str]:
    command = [
        sys.executable,
        "-c",
        CLI_BOOTSTRAP,
        "run",
        "-p",
        prompt,
        "--workspace",
        str(workspace),
        "--session-dir",
        str(session_dir),
        "--yes",
    ]
    if args.mode == "mock":
        command += ["--provider", "mock", "--fixture", str(task_dir / "mock.json")]
    else:
        command += ["--provider", args.provider, "--model", args.model]
        if args.base_url is not None:
            command += ["--base-url", args.base_url]
        if args.api_key_env is not None:
            command += ["--api-key-env", args.api_key_env]
    return command


def write_report(
    out_dir: Path,
    report: dict[str, object],
    check: subprocess.CompletedProcess[str],
    agent: subprocess.CompletedProcess[str],
    workspace: Path,
    session_log: Path | None,
    replay_exit: int,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    lines = [
        f"# Eval report: {report['task']} ({report['mode']})",
        "",
        f"- commit: `{report['commit']}`",
        f"- provider: `{report['provider']}`",
        f"- split: `{report['split']}`",
        f"- human_review: `{report['human_review']}`",
        f"- valid: `{report['valid']}`",
        f"- success: `{report['success']}`",
        f"- steps: `{report['steps']}`",
        f"- tool_calls: `{report['tool_calls']}`",
        f"- tokens: `{report['input_tokens']}` in / `{report['output_tokens']}` out",
        f"- wall_clock: `{report['wall_clock']}s`",
        f"- workspace: `{workspace}`",
        f"- session log: `{session_log}`",
        f"- agent exit: `{agent.returncode}`",
        f"- check exit: `{check.returncode}`",
        f"- replay exit: `{replay_exit}`",
        "",
        "## Agent output",
        "",
        "```text",
        redact((agent.stdout + agent.stderr).strip()) or "(no output)",
        "```",
        "",
        "## Check output",
        "",
        "```text",
        redact((check.stdout + check.stderr).strip()) or "(no output)",
        "```",
        "",
    ]
    (out_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")


def review_report(path: Path, status: str, note: str) -> int:
    if not path.is_file():
        print(f"report not found: {path}", file=sys.stderr)
        return 2
    report = json.loads(path.read_text(encoding="utf-8"))
    missing = [field for field in REPORT_FIELDS if field not in report]
    if missing:
        print(f"report missing fields: {', '.join(missing)}", file=sys.stderr)
        return 2
    report["human_review"] = {"status": status, "note": note}
    report["valid"] = status == "pass" and report.get("mode") == "real"
    path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    markdown = path.with_suffix(".md")
    if markdown.is_file():
        lines = markdown.read_text(encoding="utf-8").splitlines()
        updated = []
        for line in lines:
            if line.startswith("- human_review:"):
                updated.append(f"- human_review: `{report['human_review']}`")
            elif line.startswith("- valid:"):
                updated.append(f"- valid: `{report['valid']}`")
            else:
                updated.append(line)
        markdown.write_text("\n".join(updated) + "\n", encoding="utf-8")
    return 0


def run_task(
    args: argparse.Namespace,
    task_id: str,
    task_dir: Path,
    out_dir: Path,
) -> int:
    if args.mode == "mock" and not (task_dir / "mock.json").is_file():
        print(f"task {task_id} missing mock.json", file=sys.stderr)
        return 2

    run_dir = Path(tempfile.mkdtemp(prefix=f"mini-eval-{task_id}-"))
    workspace = run_dir / "workspace"
    shutil.copytree(task_dir / "workspace", workspace)
    session_dir = run_dir / "sessions"
    session_dir.mkdir()
    prompt = (task_dir / "prompt.md").read_text(encoding="utf-8")

    started = time.monotonic()
    agent = subprocess.run(
        run_command(args, task_dir, workspace, session_dir, prompt),
        cwd=workspace,
        capture_output=True,
        text=True,
        check=False,
    )
    steps, tool_calls, input_tokens, output_tokens, session_log = read_metrics(session_dir)
    check_env = os.environ.copy()
    if session_log is not None:
        check_env["EVAL_SESSION_LOG"] = str(session_log)
    check = subprocess.run(
        [sys.executable, str(task_dir / "check.py")],
        cwd=workspace,
        capture_output=True,
        text=True,
        check=False,
        env=check_env,
    )
    wall_clock = round(time.monotonic() - started, 3)
    replay_exit = -1
    if session_log is not None:
        replay = subprocess.run(
            [
                sys.executable,
                "-c",
                CLI_BOOTSTRAP,
                "replay",
                session_log.stem,
                "--session-dir",
                str(session_dir),
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        replay_exit = replay.returncode

    report: dict[str, object] = {
        "commit": git_commit(),
        "provider": "mock" if args.mode == "mock" else args.provider,
        "task": task_id,
        "split": task_split(task_dir),
        "mode": args.mode,
        "human_review": None,
        "valid": False,
        "success": check.returncode == 0,
        "steps": steps,
        "tool_calls": tool_calls,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "first_token_ms": None,
        "peak_context": 0,
        "compaction_count": 0,
        "bytes_saved": 0,
        "wall_clock": wall_clock,
        "max_concurrency": 0,
        "approvals": 0,
        "denials": 0,
        "replay": replay_exit,
    }
    write_report(
        out_dir,
        report,
        check,
        agent,
        workspace,
        session_log,
        replay_exit,
    )
    print(
        f"[{task_id}] report: {out_dir / 'report.json'} "
        f"split: {report['split']} "
        f"success: {report['success']} steps: {steps} "
        f"tool_calls: {tool_calls} tokens: {input_tokens}/{output_tokens} "
        f"replay: {replay_exit}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Minimal E1 eval runner")
    parser.add_argument("--task", default=None, help="task id under scripts/eval/tasks, or all")
    parser.add_argument("--mode", choices=("mock", "real"), default="mock")
    parser.add_argument("--out", type=Path, default=None, help="report directory")
    parser.add_argument("--provider", default=None, help="real mode provider preset")
    parser.add_argument("--model", default=None, help="real mode model")
    parser.add_argument("--base-url", default=None, help="real mode base URL")
    parser.add_argument("--api-key-env", default=None, help="real mode API key env name")
    parser.add_argument("--review-report", type=Path, default=None, help="report.json to review")
    parser.add_argument("--review-status", choices=("pass", "fail"), default=None)
    parser.add_argument("--review-note", default="")
    args = parser.parse_args(argv)

    if args.review_report is not None:
        if args.review_status is None:
            print("--review-report requires --review-status", file=sys.stderr)
            return 2
        return review_report(args.review_report, args.review_status, args.review_note)
    if args.task is None:
        print("--task is required unless --review-report is used", file=sys.stderr)
        return 2

    if args.mode == "real":
        if args.provider is None or args.provider == "mock":
            print("real mode requires --provider (not mock)", file=sys.stderr)
            return 2
        if args.model is None:
            print("real mode requires --model", file=sys.stderr)
            return 2

    tasks = discover_tasks(TASKS_ROOT)
    try:
        leak = check_leaks(tasks)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if leak != 0:
        return leak
    out_root = args.out or DEFAULT_OUT_ROOT / datetime.now().strftime("%Y-%m-%d")
    if args.task == "all":
        if not tasks:
            print("no tasks found", file=sys.stderr)
            return 2
        exit_code = 0
        for task_id, task_dir in tasks.items():
            exit_code = max(exit_code, run_task(args, task_id, task_dir, out_root / task_id))
        return exit_code

    task_dir = tasks.get(args.task)
    if task_dir is None:
        print(f"unknown task: {args.task}", file=sys.stderr)
        print("available tasks: " + (", ".join(tasks) or "(none)"), file=sys.stderr)
        return 2
    return run_task(args, args.task, task_dir, out_root)


if __name__ == "__main__":
    raise SystemExit(main())
