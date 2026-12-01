#!/usr/bin/env python3
"""Minimal E1 eval runner: discover a task, copy its workspace, run check.py, write a report."""

from __future__ import annotations

import argparse
import json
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
REQUIRED_TASK_FILES = ("prompt.md", "workspace", "check.py")


def discover_tasks(tasks_root: Path) -> dict[str, Path]:
    tasks: dict[str, Path] = {}
    if not tasks_root.is_dir():
        return tasks
    for entry in sorted(tasks_root.iterdir()):
        if entry.is_dir() and all((entry / name).exists() for name in REQUIRED_TASK_FILES):
            tasks[entry.name] = entry
    return tasks


def git_commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() or "unknown"


def write_report(
    out_dir: Path,
    report: dict[str, object],
    check: subprocess.CompletedProcess[str],
    workspace: Path,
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
        f"- success: `{report['success']}`",
        f"- wall_clock: `{report['wall_clock']}s`",
        f"- workspace: `{workspace}`",
        f"- check exit: `{check.returncode}`",
        "",
        "```text",
        (check.stdout + check.stderr).strip() or "(no output)",
        "```",
        "",
    ]
    (out_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Minimal E1 eval runner")
    parser.add_argument("--task", required=True, help="task id under scripts/eval/tasks")
    parser.add_argument("--mode", choices=("mock", "real"), default="mock")
    parser.add_argument("--out", type=Path, default=None, help="report directory")
    args = parser.parse_args(argv)

    if args.mode == "real":
        print("real mode is not implemented in slice 1.1/1.2", file=sys.stderr)
        return 2

    tasks = discover_tasks(TASKS_ROOT)
    task_dir = tasks.get(args.task)
    if task_dir is None:
        print(f"unknown task: {args.task}", file=sys.stderr)
        print("available tasks: " + (", ".join(tasks) or "(none)"), file=sys.stderr)
        return 2

    workspace = Path(tempfile.mkdtemp(prefix=f"mini-eval-{args.task}-"))
    shutil.copytree(task_dir / "workspace", workspace, dirs_exist_ok=True)

    started = time.monotonic()
    check = subprocess.run(
        [sys.executable, str(task_dir / "check.py")],
        cwd=workspace,
        capture_output=True,
        text=True,
        check=False,
    )
    wall_clock = round(time.monotonic() - started, 3)

    report: dict[str, object] = {
        "commit": git_commit(),
        "provider": "mock",
        "task": args.task,
        "mode": args.mode,
        "success": check.returncode == 0,
        "steps": 0,
        "tool_calls": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "first_token_ms": None,
        "peak_context": 0,
        "compaction_count": 0,
        "bytes_saved": 0,
        "wall_clock": wall_clock,
        "max_concurrency": 0,
        "approvals": 0,
        "denials": 0,
        "replay": "not_run",
    }
    out_dir = args.out or DEFAULT_OUT_ROOT / datetime.now().strftime("%Y-%m-%d")
    write_report(out_dir, report, check, workspace)
    print(f"report: {out_dir / 'report.json'}")
    print(f"success: {report['success']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
