#!/usr/bin/env python3
"""Harbor agent adapter: hand one instruction to minihns and land logs under --logs-dir."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

TIMEOUT_EXIT = 124
SECRET_ENV_VARS = ("OPENROUTER_API_KEY", "MINIHNS_API_KEY", "DEEPSEEK_API_KEY")
SECRET_PATTERN = re.compile(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{8,}")


def redact(text: str) -> str:
    for name in SECRET_ENV_VARS:
        value = os.environ.get(name)
        if value:
            text = text.replace(value, "[REDACTED]")
    return SECRET_PATTERN.sub("[REDACTED]", text)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run minihns inside a Harbor task container")
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--instruction-file", type=Path, required=True)
    parser.add_argument("--logs-dir", type=Path, required=True)
    parser.add_argument("--timeout-sec", type=float, default=600.0)
    parser.add_argument("--provider", default="mock")
    parser.add_argument("--model", default=None)
    parser.add_argument("--api-key-env", default=None)
    parser.add_argument("--fixture", type=Path, default=None)
    parser.add_argument("--proxy", default=None, help="显式代理，容器内需可访问")
    parser.add_argument("--minihns-command", default="minihns")
    return parser.parse_args(argv)


def build_command(args: argparse.Namespace, instruction: str, session_dir: Path) -> list[str]:
    command = [
        *shlex.split(args.minihns_command),
        "run",
        "-p",
        instruction,
        "--workspace",
        str(args.workspace),
        "--session-dir",
        str(session_dir),
        "--yes",
        "--stream",
        "--provider",
        args.provider,
    ]
    if args.fixture is not None:
        command += ["--fixture", str(args.fixture.resolve())]
    if args.model:
        command += ["--model", args.model]
    if args.proxy:
        command += ["--proxy", args.proxy]
    if args.api_key_env:
        command += ["--api-key-env", args.api_key_env]
    return command


def as_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.instruction_file.is_file():
        print(f"instruction 文件不存在: {args.instruction_file}", file=sys.stderr)
        return 2
    instruction = args.instruction_file.read_text(encoding="utf-8")

    logs_dir = args.logs_dir
    session_dir = logs_dir / "sessions"
    session_dir.mkdir(parents=True, exist_ok=True)
    home = logs_dir / "minihns-home"
    home.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["MINIHNS_HOME"] = str(home)
    command = build_command(args, instruction, session_dir)

    started = time.monotonic()
    timed_out = False
    exit_code: int | None = None
    stdout = stderr = ""
    try:
        completed = subprocess.run(
            command,
            cwd=args.workspace,
            capture_output=True,
            text=True,
            timeout=args.timeout_sec,
            env=env,
            check=False,
        )
        exit_code = completed.returncode
        stdout, stderr = completed.stdout, completed.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout, stderr = as_text(exc.stdout), as_text(exc.stderr)
    duration_ms = round((time.monotonic() - started) * 1000, 1)

    copied: list[str] = []
    for log in sorted(session_dir.glob("*.jsonl")):
        shutil.copy2(log, logs_dir / log.name)
        copied.append(log.name)
    (logs_dir / "agent.stdout.log").write_text(redact(stdout), encoding="utf-8")
    (logs_dir / "agent.stderr.log").write_text(redact(stderr), encoding="utf-8")

    result = {
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_ms": duration_ms,
        "provider": args.provider,
        "model": args.model,
        "session_logs": copied,
    }
    (logs_dir / "agent_result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    if timed_out:
        print(
            f"agent 超时（{args.timeout_sec}s），会话日志: {', '.join(copied) or '(none)'}",
            file=sys.stderr,
        )
        return TIMEOUT_EXIT
    return exit_code if exit_code is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
