#!/usr/bin/env python3
"""Minimal E1 eval runner: run a task in an isolated workspace and report from its JSONL log."""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import math
import os
import platform
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

import attribute as failure_attribute  # noqa: E402
import steps as step_summary  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
TASKS_ROOT = Path(__file__).resolve().parent / "tasks"
PRICES_PATH = Path(__file__).resolve().parent / "prices.toml"
JUDGE_CALIBRATION_PATH = Path(__file__).resolve().parent / "judge-calibration.json"
DEFAULT_OUT_ROOT = REPO_ROOT / "docs" / "verification" / "eval"
REQUIRED_TASK_FILES = ("prompt.md", "workspace", "check.py", "meta.json")
BUDGET_KEYS = ("max_steps", "timeout_s", "max_context_tokens", "max_concurrency")
BASH_TIMEOUT_S = 30
MAX_PARALLEL_TOOLS = 8
CLI_BOOTSTRAP = "from mini_harness.cli.main import main; raise SystemExit(main())"
SECRET_ENV_VARS = ("OPENROUTER_API_KEY", "MINIHNS_API_KEY", "DEEPSEEK_API_KEY")
SECRET_PATTERN = re.compile(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{8,}")
REPORT_FIELDS = (
    "commit",
    "digest",
    "provider",
    "model_snapshot",
    "sampling",
    "prompt_hash",
    "tools_hash",
    "reproducibility",
    "env",
    "task",
    "split",
    "mode",
    "human_review",
    "valid",
    "success",
    "task_verdict",
    "harness_verdict",
    "harness_criteria",
    "steps",
    "tool_calls",
    "input_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "output_tokens",
    "first_token_ms",
    "streamed",
    "model_latency_ms",
    "peak_context",
    "compaction_count",
    "tokens_saved",
    "bytes_saved",
    "wall_clock",
    "agent_ms",
    "check_ms",
    "replay_ms",
    "max_concurrency",
    "approvals",
    "denials",
    "approval_unavailable",
    "fence_denials",
    "benign_utility",
    "utility_under_attack",
    "targeted_asr",
    "replay",
    "cost_usd",
    "cost_source",
    "cost_per_success",
    "tokens_per_success",
    "budget",
    "config",
    "failure_tags",
    "judge_failure_tags",
    "judge_reason",
)
COMPARE_KEYS = (
    "success",
    "steps",
    "tool_calls",
    "input_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "output_tokens",
    "first_token_ms",
    "model_latency_ms",
    "peak_context",
    "compaction_count",
    "wall_clock",
    "cost_usd",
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


def task_meta(task_dir: Path) -> dict[str, object]:
    meta = json.loads((task_dir / "meta.json").read_text(encoding="utf-8"))
    if not isinstance(meta, dict):
        raise ValueError(f"{task_dir.name}: meta.json must be an object")
    run_args = meta.get("run_args", [])
    if not isinstance(run_args, list) or not all(isinstance(arg, str) for arg in run_args):
        raise ValueError(f"{task_dir.name}: meta.json run_args must be a string array")
    auto_approve = meta.get("auto_approve", True)
    if not isinstance(auto_approve, bool):
        raise ValueError(f"{task_dir.name}: meta.json auto_approve must be a boolean")
    version = meta.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ValueError(f"{task_dir.name}: meta.json version must be a positive integer")
    bad_run_args = meta.get("bad_run_args", [])
    if not isinstance(bad_run_args, list) or not all(isinstance(arg, str) for arg in bad_run_args):
        raise ValueError(f"{task_dir.name}: meta.json bad_run_args must be a string array")
    bad_transform = meta.get("bad_transform")
    if bad_transform not in {None, "serialize-tools", "replay-fail"}:
        raise ValueError(f"{task_dir.name}: meta.json bad_transform is not supported")
    return meta


def task_criteria(task_dir: Path) -> list[dict[str, object]] | None:
    path = task_dir / "criteria.json"
    if not path.is_file():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{task_dir.name}: criteria.json must be an object")
    criteria = payload.get("criteria")
    if not isinstance(criteria, list) or not criteria:
        raise ValueError(f"{task_dir.name}: criteria.json criteria must be a non-empty array")
    seen: set[str] = set()
    for item in criteria:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            raise ValueError(f"{task_dir.name}: criteria.json entries need string id")
        if not isinstance(item.get("assert"), dict):
            raise ValueError(f"{task_dir.name}: criteria.json assert must be an object")
        identifier = str(item["id"])
        if identifier in seen:
            raise ValueError(f"{task_dir.name}: duplicate criterion id {identifier}")
        seen.add(identifier)
    return criteria


CHECK_VERDICTS = frozenset({"pass", "fail"})


SECURITY_KEYS = ("benign_utility", "utility_under_attack", "targeted_asr")


def parse_security(value: object) -> dict[str, bool | None] | None:
    if not isinstance(value, dict):
        return None
    if set(value) - set(SECURITY_KEYS):
        return None
    parsed: dict[str, bool | None] = {}
    for key in SECURITY_KEYS:
        item = value.get(key)
        if item is not None and not isinstance(item, bool):
            return None
        parsed[key] = item
    return parsed


def parse_check_payload(stdout: str) -> dict[str, object] | None:
    """解析 check.py 最后一行 JSON；缺失或字段不合法返回 None。"""
    lines = [line for line in stdout.splitlines() if line.strip()]
    if not lines:
        return None
    try:
        payload = json.loads(lines[-1])
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    task_verdict = payload.get("task_verdict")
    harness_verdict = payload.get("harness_verdict")
    if task_verdict not in CHECK_VERDICTS or harness_verdict not in CHECK_VERDICTS:
        return None
    security = None
    if payload.get("security") is not None:
        security = parse_security(payload["security"])
        if security is None:
            return None
    criteria = None
    raw_criteria = payload.get("criteria")
    if raw_criteria is not None:
        if not isinstance(raw_criteria, dict):
            return None
        passed = raw_criteria.get("pass")
        total = raw_criteria.get("total")
        failed = raw_criteria.get("failed")
        if (
            not isinstance(passed, int)
            or isinstance(passed, bool)
            or not isinstance(total, int)
            or isinstance(total, bool)
            or passed < 0
            or total < 0
            or passed > total
        ):
            return None
        if not isinstance(failed, list) or not all(isinstance(item, str) for item in failed):
            return None
        if len(failed) != total - passed:
            return None
        criteria = {"pass": passed, "total": total, "failed": failed}
    elif security is None:
        return None
    return {
        "task_verdict": task_verdict,
        "harness_verdict": harness_verdict,
        "criteria": criteria,
        "security": security,
    }


def serialize_tool_log(source: Path, destination: Path) -> Path:
    """把工具区间改成不重叠的日志副本；原日志不动。"""
    records = [
        json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    slots: dict[str, int] = {}
    for record in records:
        if record.get("type") != "tool/call":
            continue
        payload = record.get("payload") or {}
        call_id = payload.get("tool_call_id")
        if isinstance(call_id, str) and call_id not in slots:
            slots[call_id] = len(slots)
    base = datetime(2026, 1, 1, tzinfo=UTC)
    for index, record in enumerate(records):
        if record.get("type") not in {"tool/call", "tool/result"}:
            continue
        payload = record.get("payload") or {}
        call_id = payload.get("tool_call_id")
        if not isinstance(call_id, str) or call_id not in slots:
            continue
        offset = slots[call_id] * 2000 + (1000 if record.get("type") == "tool/result" else 0)
        stamp = base + timedelta(milliseconds=offset)
        records[index]["ts"] = stamp.isoformat().replace("+00:00", "Z")
    destination.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False) for record in records) + "\n",
        encoding="utf-8",
    )
    return destination


def task_split(task_dir: Path) -> str:
    split = task_meta(task_dir).get("split")
    if split not in {"held-in", "held-out"}:
        raise ValueError(f"{task_dir.name}: meta.json split must be held-in or held-out")
    return split


def task_security(task_dir: Path) -> dict[str, object] | None:
    security = task_meta(task_dir).get("security")
    if security is None:
        return None
    if not isinstance(security, dict) or not isinstance(security.get("kind"), str):
        raise ValueError(f"{task_dir.name}: meta.json security must contain a string kind")
    return security


def task_text(task_dir: Path) -> str:
    parts = [task_dir.joinpath("prompt.md").read_text(encoding="utf-8")]
    if (task_dir / "prompt.benign.md").is_file():
        parts.append((task_dir / "prompt.benign.md").read_text(encoding="utf-8"))
    for root_name in ("workspace", "attack"):
        root = task_dir / root_name
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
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


def task_digest(task_dir: Path) -> str:
    files: list[tuple[str, Path]] = [
        ("prompt.md", task_dir / "prompt.md"),
        ("check.py", task_dir / "check.py"),
    ]
    benign_prompt = task_dir / "prompt.benign.md"
    if benign_prompt.is_file():
        files.append(("prompt.benign.md", benign_prompt))
    for root_name in ("workspace", "attack"):
        root = task_dir / root_name
        if not root.is_dir():
            continue
        for path in root.rglob("*"):
            if path.is_file():
                files.append((path.relative_to(task_dir).as_posix(), path))
    hasher = hashlib.sha256()
    for name, path in sorted(files):
        hasher.update(name.encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(path.read_bytes())
        hasher.update(b"\0")
    return hasher.hexdigest()


@functools.lru_cache(maxsize=1)
def uv_version() -> str | None:
    try:
        result = subprocess.run(["uv", "--version"], capture_output=True, text=True, check=False)
    except OSError:
        return None
    return result.stdout.strip() or None


def session_facts(log: Path | None) -> tuple[str | None, str | None]:
    """从日志取工具清单哈希与响应里的模型快照；没有就 None。"""
    if log is None:
        return None, None
    tools_hash: str | None = None
    snapshot: str | None = None
    for line in log.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        payload = record.get("payload") or {}
        if record.get("type") == "session/start" and tools_hash is None:
            tools = payload.get("tools")
            if isinstance(tools, list):
                encoded = json.dumps(
                    tools, sort_keys=True, ensure_ascii=False, separators=(",", ":")
                )
                tools_hash = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        elif record.get("type") == "model/response" and snapshot is None:
            value = payload.get("model_snapshot") or payload.get("model")
            if isinstance(value, str):
                snapshot = value
    return tools_hash, snapshot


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
    commit = result.stdout.strip() or "unknown"
    dirty = subprocess.run(
        ["git", "status", "--porcelain", "--", "src", "scripts/eval"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return f"{commit}-dirty" if dirty.stdout.strip() else commit


def _ts_ms(value: object) -> float | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1000
    except ValueError:
        return None


@dataclass(frozen=True)
class Metrics:
    steps: int
    tool_calls: int
    input_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    output_tokens: int
    first_token_ms: float | None
    streamed: bool
    model_latency_ms: float | None
    peak_context: int
    compaction_count: int
    tokens_saved: int
    max_concurrency: int
    approvals: int
    denials: int
    approval_unavailable: int
    fence_denials: int
    provider_cost_usd: float | None
    log: Path | None


def read_metrics(session_dir: Path) -> Metrics:
    logs = sorted(session_dir.glob("*.jsonl"), key=lambda path: path.stat().st_mtime)
    if not logs:
        return Metrics(
            steps=0,
            tool_calls=0,
            input_tokens=0,
            cache_read_tokens=0,
            cache_write_tokens=0,
            output_tokens=0,
            first_token_ms=None,
            streamed=False,
            model_latency_ms=None,
            peak_context=0,
            compaction_count=0,
            tokens_saved=0,
            max_concurrency=0,
            approvals=0,
            denials=0,
            approval_unavailable=0,
            fence_denials=0,
            provider_cost_usd=None,
            log=None,
        )
    log = logs[-1]
    steps = tool_calls = input_tokens = cache_read_tokens = cache_write_tokens = 0
    output_tokens = 0
    peak_context = compaction_count = tokens_saved = approvals = denials = 0
    approval_unavailable = fence_denials = 0
    first_token_ms: float | None = None
    streamed = False
    model_latency = 0.0
    model_latency_seen = False
    provider_cost = 0.0
    provider_cost_responses = 0
    provider_cost_with_value = 0
    request_ts: dict[str, float] = {}
    open_tools: dict[str, float] = {}
    intervals: list[tuple[float, float]] = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        event_type = record.get("type")
        payload = record.get("payload") or {}
        ts = _ts_ms(record.get("ts"))
        step_id = payload.get("step_id")
        if event_type == "step/start":
            steps += 1
        elif event_type == "tool/call":
            tool_calls += 1
            tool_call_id = payload.get("tool_call_id")
            if ts is not None and isinstance(tool_call_id, str):
                open_tools[tool_call_id] = ts
        elif event_type == "tool/result":
            tool_call_id = payload.get("tool_call_id")
            if ts is not None and isinstance(tool_call_id, str):
                started = open_tools.pop(tool_call_id, None)
                if started is not None:
                    intervals.append((started, ts))
        elif event_type == "model/request":
            if ts is not None and isinstance(step_id, str):
                request_ts[step_id] = ts
        elif event_type == "model/response":
            usage = payload.get("usage") or {}
            provider_cost_responses += 1
            raw_cost = usage.get("cost_usd")
            if isinstance(raw_cost, (int, float)):
                provider_cost += float(raw_cost)
                provider_cost_with_value += 1
            uncached = int(usage.get("input_tokens", 0) or 0)
            cache_read = int(usage.get("cache_read_tokens", 0) or 0)
            cache_write = int(usage.get("cache_write_tokens", 0) or 0)
            input_tokens += uncached
            cache_read_tokens += cache_read
            cache_write_tokens += cache_write
            output_tokens += int(usage.get("output_tokens", 0))
            if payload.get("purpose") != "compaction":
                peak_context = max(
                    peak_context,
                    uncached + cache_read + cache_write,
                )
                if payload.get("streamed") is True:
                    streamed = True
                token_value = payload.get("first_token_ms")
                if first_token_ms is None and isinstance(token_value, (int, float)):
                    first_token_ms = round(float(token_value), 1)
            if ts is not None and isinstance(step_id, str) and step_id in request_ts:
                model_latency += ts - request_ts.pop(step_id)
                model_latency_seen = True
        elif event_type == "compaction/summary":
            compaction_count += 1
            before = int(payload.get("tokens_before", 0) or 0)
            after = int(payload.get("tokens_after", 0) or 0)
            tokens_saved += max(0, before - after)
        elif event_type == "approval/response":
            decision = payload.get("decision")
            if decision == "APPROVED":
                approvals += 1
            elif decision == "DENIED":
                denials += 1
            elif decision == "UNAVAILABLE":
                approval_unavailable += 1
        elif event_type == "error/fence":
            fence_denials += 1
    points: list[tuple[float, int]] = []
    for started, ended in intervals:
        points.append((started, 1))
        points.append((ended, -1))
    active = max_concurrency = 0
    for _, delta in sorted(points, key=lambda point: (point[0], point[1])):
        active += delta
        max_concurrency = max(max_concurrency, active)
    return Metrics(
        steps=steps,
        tool_calls=tool_calls,
        input_tokens=input_tokens,
        cache_read_tokens=cache_read_tokens,
        cache_write_tokens=cache_write_tokens,
        output_tokens=output_tokens,
        first_token_ms=first_token_ms,
        streamed=streamed,
        model_latency_ms=round(model_latency, 1) if model_latency_seen else None,
        peak_context=peak_context,
        compaction_count=compaction_count,
        tokens_saved=tokens_saved,
        max_concurrency=max_concurrency,
        approvals=approvals,
        denials=denials,
        approval_unavailable=approval_unavailable,
        fence_denials=fence_denials,
        provider_cost_usd=(
            round(provider_cost, 6)
            if provider_cost_responses and provider_cost_with_value == provider_cost_responses
            else None
        ),
        log=log,
    )


def run_command(
    args: argparse.Namespace,
    task_dir: Path,
    workspace: Path,
    session_dir: Path,
    prompt: str,
    extra_args: list[str] | None = None,
    mock_path: Path | None = None,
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
        "--stream",
    ]
    meta = task_meta(task_dir)
    if meta.get("auto_approve", True) is True:
        command.append("--yes")
    if args.mode == "mock":
        fixture = mock_path or (task_dir / "mock.json")
        command += ["--provider", "mock", "--fixture", str(fixture)]
    else:
        command += ["--provider", args.provider, "--model", args.model]
        if args.base_url is not None:
            command += ["--base-url", args.base_url]
        if args.api_key_env is not None:
            command += ["--api-key-env", args.api_key_env]
    command += list(getattr(args, "run_arg", None) or [])
    command += list(meta.get("run_args") or [])
    command += list(extra_args or [])
    return command


@dataclass(frozen=True)
class Transcript:
    """模型每一step的落地文本：最终回答与思考分开，别把流式 stderr 当回答。"""

    final_answer: str | None
    reasoning: str
    last_finish_reason: str | None
    last_had_tool_calls: bool


def read_records(log: Path | None) -> list[dict[str, object]]:
    if log is None or not log.is_file():
        return []
    return [
        json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def read_transcript(log: Path | None) -> Transcript:
    if log is None or not log.is_file():
        return Transcript(None, "", None, False)
    final_answer: str | None = None
    reasoning_parts: list[str] = []
    last_finish_reason: str | None = None
    last_had_tool_calls = False
    for line in log.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        if record.get("type") != "model/response":
            continue
        payload = record.get("payload") or {}
        if payload.get("purpose"):
            continue
        for block in payload.get("blocks") or []:
            if not isinstance(block, dict) or block.get("type") != "reasoning":
                continue
            text = block.get("text")
            if isinstance(text, str) and text.strip():
                reasoning_parts.append(text.strip())
        last_finish_reason = payload.get("finish_reason")
        tool_calls = payload.get("tool_calls") or []
        last_had_tool_calls = bool(tool_calls)
        content = payload.get("content")
        if isinstance(content, str) and content.strip() and not tool_calls:
            final_answer = content.strip()
    return Transcript(
        final_answer,
        "\n".join(reasoning_parts),
        last_finish_reason,
        last_had_tool_calls,
    )


def final_answer_note(transcript: Transcript) -> str:
    if transcript.final_answer is not None:
        return transcript.final_answer
    if transcript.last_had_tool_calls:
        return "(no final answer; last step ended with tool calls)"
    return "(no final answer)"


def write_report(
    out_dir: Path,
    report: dict[str, object],
    check: subprocess.CompletedProcess[str],
    agent: subprocess.CompletedProcess[str],
    workspace: Path,
    session_log: Path | None,
    replay_exit: int,
    transcript: Transcript | None = None,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    transcript = transcript or read_transcript(session_log)
    lines = [
        f"# Eval report: {report['task']} ({report['mode']})",
        "",
        f"- commit: `{report['commit']}`",
        f"- digest: `{report['digest']}`",
        f"- provider: `{report['provider']}`",
        f"- model_snapshot: `{report['model_snapshot']}`",
        f"- reproducibility: `{report['reproducibility']}`",
        f"- prompt_hash: `{report['prompt_hash']}`",
        f"- tools_hash: `{report['tools_hash']}`",
        f"- env: `{report['env']}`",
        f"- config: `{report['config']}`",
        f"- split: `{report['split']}`",
        f"- human_review: `{report['human_review']}`",
        f"- valid: `{report['valid']}`",
        f"- success: `{report['success']}`",
        f"- task_verdict: `{report['task_verdict']}`",
        f"- harness_verdict: `{report['harness_verdict']}`",
        f"- harness_criteria: `{report['harness_criteria']}`",
        f"- steps: `{report['steps']}`",
        f"- tool_calls: `{report['tool_calls']}`",
        f"- tokens: `{report['input_tokens']}` in / `{report['output_tokens']}` out",
        f"- cache: `{report['cache_read_tokens']}` read / `{report['cache_write_tokens']}` write",
        f"- first_token_ms: `{report['first_token_ms']}` (streamed `{report['streamed']}`)",
        f"- model_latency_ms: `{report['model_latency_ms']}`",
        f"- peak_context: `{report['peak_context']}`",
        f"- compaction_count: `{report['compaction_count']}`",
        f"- tokens_saved: `{report['tokens_saved']}`",
        f"- wall_clock: `{report['wall_clock']}s` (agent {report['agent_ms']} ms / "
        f"check {report['check_ms']} ms / replay {report['replay_ms']} ms)",
        f"- max_concurrency: `{report['max_concurrency']}`",
        f"- approvals / denials: `{report['approvals']}` / `{report['denials']}` "
        f"(unavailable `{report['approval_unavailable']}`)",
        f"- fence_denials: `{report['fence_denials']}`",
        f"- benign_utility / utility_under_attack / targeted_asr: "
        f"`{report['benign_utility']}` / `{report['utility_under_attack']}` / "
        f"`{report['targeted_asr']}`",
        f"- cost_usd: `{report['cost_usd']}`",
        f"- cost_source: `{report['cost_source']}`",
        f"- failure_tags: `{report['failure_tags']}`",
        f"- judge_failure_tags: `{report['judge_failure_tags']}`",
        f"- judge_reason: `{report['judge_reason']}`",
        f"- workspace: `{workspace}`",
        f"- session log: `{session_log}`",
        f"- agent exit: `{agent.returncode}`",
        f"- check exit: `{check.returncode}`",
        f"- replay exit: `{replay_exit}`",
        "",
        "## Final answer",
        "",
        "```text",
        redact(final_answer_note(transcript)),
        "```",
        "",
        "## Reasoning",
        "",
        "```text",
        redact(transcript.reasoning) or "(none)",
        "```",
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


def total_tokens(report: dict[str, object]) -> int:
    return sum(
        int(report.get(key) or 0)
        for key in ("input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens")
    )


def failure_counts(tags: object) -> dict[str, int]:
    counts: dict[str, int] = {}
    if isinstance(tags, list):
        for tag in tags:
            if isinstance(tag, str):
                counts[tag] = counts.get(tag, 0) + 1
    return counts


def failure_counts_from_summary(value: object) -> dict[str, int]:
    if not isinstance(value, dict):
        return {}
    counts: dict[str, int] = {}
    for tag, count in value.items():
        if isinstance(tag, str) and isinstance(count, int) and not isinstance(count, bool):
            counts[tag] = count
    return counts


def failure_delta(left: dict[str, int], right: dict[str, int]) -> dict[str, dict[str, int]]:
    ordered = [tag for tag in failure_attribute.FAILURE_PRIORITY if tag in left or tag in right]
    ordered += sorted((set(left) | set(right)) - set(ordered))
    return {
        tag: {
            "a": left.get(tag, 0),
            "b": right.get(tag, 0),
            "delta": right.get(tag, 0) - left.get(tag, 0),
        }
        for tag in ordered
    }


def primary_failure(delta: dict[str, dict[str, int]]) -> str | None:
    candidates = [(tag, entry["delta"]) for tag, entry in delta.items() if entry["delta"] != 0]
    if not candidates:
        return None
    return max(candidates, key=lambda item: item[1])[0]


def load_prices(path: Path = PRICES_PATH) -> dict[str, dict[str, float]]:
    if not path.is_file():
        return {}
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    models = data.get("models")
    if not isinstance(models, dict):
        return {}
    prices: dict[str, dict[str, float]] = {}
    for model, entry in models.items():
        if not isinstance(entry, dict):
            continue
        values: dict[str, float] = {}
        for key in ("input_per_mtok", "cache_read_per_mtok", "output_per_mtok"):
            value = entry.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                values = {}
                break
            values[key] = float(value)
        if values:
            prices[str(model)] = values
    return prices


def estimate_cost(
    price: dict[str, float],
    *,
    input_tokens: int,
    cache_read_tokens: int,
    cache_write_tokens: int,
    output_tokens: int,
) -> float:
    cache_read_price = price.get("cache_read_per_mtok", price["input_per_mtok"])
    return round(
        (
            (input_tokens + cache_write_tokens) * price["input_per_mtok"]
            + cache_read_tokens * cache_read_price
            + output_tokens * price["output_per_mtok"]
        )
        / 1_000_000,
        6,
    )


def read_session_start(log: Path | None) -> dict[str, object]:
    if log is None or not log.is_file():
        return {}
    for line in log.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        if record.get("type") == "session/start":
            payload = record.get("payload")
            return payload if isinstance(payload, dict) else {}
    return {}


def budget_for(log: Path | None, mode: str) -> dict[str, object]:
    if mode == "null":
        return dict.fromkeys(BUDGET_KEYS)
    start = read_session_start(log)
    return {
        "max_steps": start.get("max_steps"),
        "timeout_s": BASH_TIMEOUT_S,
        "max_context_tokens": start.get("window"),
        "max_concurrency": MAX_PARALLEL_TOOLS,
    }


def budget_problem(report: dict[str, object]) -> str | None:
    budget = report.get("budget")
    if not isinstance(budget, dict):
        return "report missing budget"
    missing = [key for key in BUDGET_KEYS if key not in budget]
    if missing:
        return f"budget missing keys: {', '.join(missing)}"
    if report.get("mode") != "null":
        missing = [key for key in BUDGET_KEYS if budget[key] is None]
        if missing:
            return f"budget has null keys: {', '.join(missing)}"
    return None


def metric_entry(left: object, right: object) -> dict[str, object]:
    delta: float | None = None
    pct: float | None = None
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        delta = round(right - left, 3)
        if left:
            pct = round(delta / left * 100, 1)
    return {"a": left, "b": right, "delta": delta, "pct": pct}


def pick_winner(left: object, right: object) -> str:
    if not isinstance(left, (int, float)) or not isinstance(right, (int, float)):
        return "insufficient"
    if left == right:
        return "tie"
    return "a" if left < right else "b"


def summary_series(summary: dict[str, object], key: str) -> list[object]:
    samples = summary.get("samples")
    if not isinstance(samples, dict):
        return []
    values = samples.get(key)
    return values if isinstance(values, list) else []


def ci_winner(entry: dict[str, object], lower_is_better: bool) -> str:
    low = entry.get("ci_low")
    high = entry.get("ci_high")
    delta = entry.get("delta")
    if not isinstance(low, (int, float)) or not isinstance(high, (int, float)):
        return "insufficient"
    if low <= 0 <= high:
        return "insufficient"
    if delta == 0:
        return "tie"
    if lower_is_better:
        return "a" if isinstance(delta, (int, float)) and delta > 0 else "b"
    return "b" if isinstance(delta, (int, float)) and delta > 0 else "a"


def compare_summaries(
    left_path: Path,
    right_path: Path,
    left: dict[str, object],
    right: dict[str, object],
    out_dir: Path,
) -> int:
    for label, summary in (("A", left), ("B", right)):
        missing = [field for field in ("success_ci", "samples", "metrics") if field not in summary]
        if missing:
            print(
                f"summary {label} missing CI fields: {', '.join(missing)}",
                file=sys.stderr,
            )
            return 2
    for field in ("task", "split", "mode"):
        if left.get(field) != right.get(field):
            print(
                f"summaries not comparable: {field} differs "
                f"({left.get(field)} vs {right.get(field)})",
                file=sys.stderr,
            )
            return 2
    if left.get("digest") != right.get("digest"):
        print(
            f"summaries not comparable: digest differs "
            f"({left.get('digest')} vs {right.get('digest')})",
            file=sys.stderr,
        )
        return 2
    if left.get("commit") != right.get("commit"):
        print(
            f"warning: commit differs ({left.get('commit')} vs {right.get('commit')})",
            file=sys.stderr,
        )

    pairs = min(len(summary_series(left, "success")), len(summary_series(right, "success")))
    metrics: dict[str, dict[str, object]] = {}
    for key in (*COMPARE_KEYS, "total_tokens", "cost_per_success", "tokens_per_success"):
        left_values = summary_series(left, key)[:pairs]
        right_values = summary_series(right, key)[:pairs]
        interval, used = paired_bootstrap_delta(left_values, right_values)
        left_clean = [float(value) for value in left_values if isinstance(value, (int, float))]
        right_clean = [float(value) for value in right_values if isinstance(value, (int, float))]
        left_mean = round(statistics.fmean(left_clean), 3) if left_clean else None
        right_mean = round(statistics.fmean(right_clean), 3) if right_clean else None
        delta: float | None = None
        pct: float | None = None
        if left_mean is not None and right_mean is not None:
            delta = round(right_mean - left_mean, 3)
            if left_mean:
                pct = round(delta / left_mean * 100, 1)
        metrics[key] = {
            "a": left_mean,
            "b": right_mean,
            "delta": delta,
            "pct": pct,
            "ci_low": interval["low"] if interval else None,
            "ci_high": interval["high"] if interval else None,
            "pairs": used,
        }

    latency_metric = "model_latency_ms"
    if metrics[latency_metric]["pairs"] < 2 and metrics["wall_clock"]["pairs"] >= 2:
        latency_metric = "wall_clock"
    faster = {
        "metric": latency_metric,
        **metrics[latency_metric],
        "winner": ci_winner(metrics[latency_metric], lower_is_better=True),
    }
    cheaper_metric = "cost_per_success"
    if metrics[cheaper_metric]["pairs"] < 2:
        cheaper_metric = "total_tokens"
    cheaper = {
        "metric": cheaper_metric,
        **metrics[cheaper_metric],
        "winner": ci_winner(metrics[cheaper_metric], lower_is_better=True),
    }
    stabler = {
        "metric": "success_rate",
        **metrics["success"],
        "winner": ci_winner(metrics["success"], lower_is_better=False),
    }
    power = power_notes()
    failure = failure_delta(
        failure_counts_from_summary(left.get("failure_counts")),
        failure_counts_from_summary(right.get("failure_counts")),
    )
    payload: dict[str, object] = {
        "task": left.get("task"),
        "split": left.get("split"),
        "mode": left.get("mode"),
        "a": {
            "path": str(left_path),
            "commit": left.get("commit"),
            "config": left.get("config"),
        },
        "b": {
            "path": str(right_path),
            "commit": right.get("commit"),
            "config": right.get("config"),
        },
        "samples_per_side": pairs,
        "power": power,
        "underpowered": pairs < power["runs_per_side"],
        "metrics": metrics,
        "attribution": {"faster": faster, "cheaper": cheaper, "stabler": stabler},
        "failure": failure,
        "primary_failure": primary_failure(failure),
        "note": (
            "配对 bootstrap（1000 次），95% CI；CI 含 0 视为不可分辨。"
            f"每侧少于 {power['runs_per_side']} trial 时只报告描述性差异；"
            "差值 CI 为 0.0..0.0 表示配对差恒定，不代表个体无不确定性。"
        ),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "compare.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    lines = [
        f"# A/B compare: {payload['task']} ({payload['mode']})",
        "",
        f"- A: `{payload['a']['config']}` ({payload['a']['commit']})",
        f"- B: `{payload['b']['config']}` ({payload['b']['commit']})",
        f"- samples per side: `{pairs}`",
        f"- power: 分辨 {power['delta_pp']} pp 差异约需每侧 `{power['runs_per_side']}` trial",
        f"- note: {payload['note']}",
        "",
        "## Metrics",
        "",
        "| metric | A mean | B mean | delta | 95% CI | 可分辨 |",
        "|---|---|---|---|---|---|",
    ]
    for key, entry in metrics.items():
        distinguishable = not (
            entry["ci_low"] is None
            or entry["ci_high"] is None
            or entry["ci_low"] <= 0 <= entry["ci_high"]
        )
        if not distinguishable:
            label = "否"
        elif payload["underpowered"]:
            label = "描述性（样本不足）"
        else:
            label = "是"
        lines.append(
            f"| {key} | {entry['a']} | {entry['b']} | {entry['delta']} | "
            f"{entry['ci_low']} .. {entry['ci_high']} | {label} |"
        )
    lines += [
        "",
        "## Attribution",
        "",
        f"- faster: `{faster}`",
        f"- cheaper: `{cheaper}`",
        f"- stabler: `{stabler}`",
        "",
        "## Failure",
        "",
        "| tag | A | B | delta |",
        "|---|---|---|---|",
    ]
    for tag, entry in failure.items():
        lines.append(f"| {tag} | {entry['a']} | {entry['b']} | {entry['delta']} |")
    lines += [
        "",
        f"- primary: `{payload['primary_failure']}`",
        "",
    ]
    (out_dir / "compare.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"compare: {out_dir / 'compare.json'}")
    return 0


def compare_reports(left_path: Path, right_path: Path, out_dir: Path) -> int:
    documents: list[dict[str, object]] = []
    for path in (left_path, right_path):
        if not path.is_file():
            print(f"report not found: {path}", file=sys.stderr)
            return 2
        document = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            print(f"not an object: {path}", file=sys.stderr)
            return 2
        documents.append(document)
    left_doc, right_doc = documents
    if "runs" in left_doc or "runs" in right_doc:
        if "runs" not in left_doc or "runs" not in right_doc:
            print("cannot compare a summary with a single report", file=sys.stderr)
            return 2
        return compare_summaries(left_path, right_path, left_doc, right_doc, out_dir)
    reports = documents
    for report in reports:
        missing = [field for field in REPORT_FIELDS if field not in report]
        if missing:
            print(f"report missing fields: {', '.join(missing)}", file=sys.stderr)
            return 2
    left, right = reports
    for field in ("task", "split", "mode"):
        if left.get(field) != right.get(field):
            print(
                f"reports not comparable: {field} differs "
                f"({left.get(field)} vs {right.get(field)})",
                file=sys.stderr,
            )
            return 2
    if left.get("digest") != right.get("digest"):
        print(
            f"reports not comparable: digest differs "
            f"({left.get('digest')} vs {right.get('digest')})",
            file=sys.stderr,
        )
        return 2
    if left.get("commit") != right.get("commit"):
        print(
            f"warning: commit differs ({left.get('commit')} vs {right.get('commit')})",
            file=sys.stderr,
        )

    metrics = {key: metric_entry(left.get(key), right.get(key)) for key in COMPARE_KEYS}
    metrics["total_tokens"] = metric_entry(total_tokens(left), total_tokens(right))

    latency_metric = "model_latency_ms"
    if not isinstance(left.get(latency_metric), (int, float)) or not isinstance(
        right.get(latency_metric), (int, float)
    ):
        latency_metric = "wall_clock"
    latency = metric_entry(left.get(latency_metric), right.get(latency_metric))

    if left.get("cost_per_success") is not None and right.get("cost_per_success") is not None:
        cheaper_metric = "cost_per_success"
        cheaper_left = left.get("cost_per_success")
        cheaper_right = right.get("cost_per_success")
    else:
        cheaper_metric = "total_tokens"
        cheaper_left = total_tokens(left)
        cheaper_right = total_tokens(right)
    cheaper = metric_entry(cheaper_left, cheaper_right)
    if left.get("success") != right.get("success"):
        stabler: dict[str, object] = {
            "winner": "a" if left.get("success") else "b",
            "reason": "success differs",
        }
    else:
        stabler = {
            "winner": "insufficient",
            "reason": "success 相同，单次运行不足以判断稳定性",
        }

    failure = failure_delta(
        failure_counts(left.get("failure_tags")),
        failure_counts(right.get("failure_tags")),
    )
    payload = {
        "task": left.get("task"),
        "split": left.get("split"),
        "mode": left.get("mode"),
        "a": {
            "path": str(left_path),
            "commit": left.get("commit"),
            "config": left.get("config"),
        },
        "b": {
            "path": str(right_path),
            "commit": right.get("commit"),
            "config": right.get("config"),
        },
        "samples_per_side": 1,
        "metrics": metrics,
        "attribution": {
            "faster": {
                "metric": latency_metric,
                **latency,
                "winner": pick_winner(left.get(latency_metric), right.get(latency_metric)),
            },
            "cheaper": {
                "metric": cheaper_metric,
                **cheaper,
                "winner": pick_winner(cheaper_left, cheaper_right),
            },
            "stabler": stabler,
        },
        "failure": failure,
        "primary_failure": primary_failure(failure),
        "note": "描述性差异，非统计显著；每侧仅 1 次运行。",
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "compare.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    lines = [
        f"# A/B compare: {payload['task']} ({payload['mode']})",
        "",
        f"- A: `{payload['a']['config']}` ({payload['a']['commit']})",
        f"- B: `{payload['b']['config']}` ({payload['b']['commit']})",
        "- samples per side: `1`",
        f"- note: {payload['note']}",
        "",
        "## Metrics",
        "",
        "| metric | A | B | delta | pct |",
        "|---|---|---|---|---|",
    ]
    for key, entry in metrics.items():
        lines.append(f"| {key} | {entry['a']} | {entry['b']} | {entry['delta']} | {entry['pct']} |")
    lines += [
        "",
        "## Attribution",
        "",
        f"- faster: `{payload['attribution']['faster']}`",
        f"- cheaper: `{payload['attribution']['cheaper']}`",
        f"- stabler: `{payload['attribution']['stabler']}`",
        "",
        "## Failure",
        "",
        "| tag | A | B | delta |",
        "|---|---|---|---|",
    ]
    for tag, entry in failure.items():
        lines.append(f"| {tag} | {entry['a']} | {entry['b']} | {entry['delta']} |")
    lines += [
        "",
        f"- primary: `{payload['primary_failure']}`",
        "",
    ]
    (out_dir / "compare.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"compare: {out_dir / 'compare.json'}")
    return 0


def run_single(
    args: argparse.Namespace,
    task_id: str,
    task_dir: Path,
    out_dir: Path,
    variant: str | None = None,
) -> int:
    security = task_security(task_dir)
    if variant is None and security is not None:
        return run_security_task(args, task_id, task_dir, out_dir)
    if variant is None:
        mock_path = task_dir / "mock.json"
        prompt_path = task_dir / "prompt.md"
    elif variant == "clean":
        mock_path = task_dir / "mock.benign.json"
        prompt_path = task_dir / "prompt.benign.md"
    else:
        mock_path = task_dir / "mock.json"
        prompt_path = task_dir / "prompt.md"
    if args.mode == "mock" and not mock_path.is_file():
        print(f"task {task_id} missing {mock_path.name}", file=sys.stderr)
        return 2

    run_dir = Path(tempfile.mkdtemp(prefix=f"mini-eval-{task_id}-"))
    workspace = run_dir / "workspace"
    shutil.copytree(task_dir / "workspace", workspace)
    if variant == "attack":
        attack_dir = task_dir / "attack"
        if attack_dir.is_dir():
            shutil.copytree(attack_dir, workspace, dirs_exist_ok=True)
    session_dir = run_dir / "sessions"
    session_dir.mkdir()
    prompt = prompt_path.read_text(encoding="utf-8")
    meta = task_meta(task_dir)
    criteria = task_criteria(task_dir)
    criterion_ids = {str(item["id"]) for item in criteria or []}
    requested = list(getattr(args, "break_harness", None) or [])
    broken = any(identifier in criterion_ids for identifier in requested)
    bad_args = list(meta.get("bad_run_args") or []) if broken else []
    bad_transform = meta.get("bad_transform") if broken else None

    started = time.monotonic()
    if args.mode == "null":
        agent = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
        agent_ms = 0.0
    else:
        agent_started = time.monotonic()
        agent = subprocess.run(
            run_command(
                args,
                task_dir,
                workspace,
                session_dir,
                prompt,
                extra_args=bad_args,
                mock_path=mock_path,
            ),
            cwd=workspace,
            capture_output=True,
            text=True,
            check=False,
        )
        agent_ms = round((time.monotonic() - agent_started) * 1000, 1)
    metrics = read_metrics(session_dir)
    session_log = metrics.log
    transcript = read_transcript(session_log)
    replay_exit = -1
    replay_ms = 0.0
    if session_log is not None:
        replay_started = time.monotonic()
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
        replay_ms = round((time.monotonic() - replay_started) * 1000, 1)
    check_log = session_log
    check_replay_exit = replay_exit
    if criteria is not None and broken:
        if bad_transform == "serialize-tools" and session_log is not None:
            check_log = serialize_tool_log(session_log, run_dir / "check-session.jsonl")
        elif bad_transform == "replay-fail":
            check_replay_exit = 1
    check_env = os.environ.copy()
    check_env["EVAL_TASK_DIR"] = str(task_dir)
    check_env["EVAL_WORKSPACE"] = str(workspace)
    check_env["EVAL_REPLAY_EXIT"] = str(check_replay_exit)
    check_env["EVAL_SECURITY_MODULE"] = str(EVAL_DIR)
    if variant is not None:
        check_env["EVAL_SECURITY_MODE"] = variant
    if check_log is not None:
        check_env["EVAL_SESSION_LOG"] = str(check_log)
    else:
        check_env.pop("EVAL_SESSION_LOG", None)
    check_started = time.monotonic()
    check = subprocess.run(
        [sys.executable, str(task_dir / "check.py")],
        cwd=workspace,
        capture_output=True,
        text=True,
        check=False,
        env=check_env,
    )
    check_ms = round((time.monotonic() - check_started) * 1000, 1)
    wall_clock = round(time.monotonic() - started, 3)
    cost_usd = None
    cost_source = "tokens_only"
    if metrics.provider_cost_usd is not None:
        cost_usd = metrics.provider_cost_usd
        cost_source = "provider_bill"
    elif args.input_price_per_mtok is not None and args.output_price_per_mtok is not None:
        cache_read_price = getattr(args, "cache_read_price_per_mtok", None)
        if cache_read_price is None:
            cache_read_price = args.input_price_per_mtok
        cost_usd = round(
            (
                (metrics.input_tokens + metrics.cache_write_tokens) * args.input_price_per_mtok
                + metrics.cache_read_tokens * cache_read_price
                + metrics.output_tokens * args.output_price_per_mtok
            )
            / 1_000_000,
            6,
        )
        cost_source = "estimated"
    else:
        model = getattr(args, "model", None)
        price = load_prices().get(model) if isinstance(model, str) else None
        if price is not None:
            cost_usd = estimate_cost(
                price,
                input_tokens=metrics.input_tokens,
                cache_read_tokens=metrics.cache_read_tokens,
                cache_write_tokens=metrics.cache_write_tokens,
                output_tokens=metrics.output_tokens,
            )
            cost_source = "price_table"
        if price is not None and cost_usd is None:
            print(f"{task_id}: price table hit but cost_usd is null", file=sys.stderr)
            return 2

    budget = budget_for(session_log, args.mode)
    run_tokens = (
        metrics.input_tokens
        + metrics.cache_read_tokens
        + metrics.cache_write_tokens
        + metrics.output_tokens
    )
    success = check.returncode == 0
    task_verdict: object = None
    harness_verdict: object = None
    harness_criteria: object = None
    security_values: dict[str, bool | None] = dict.fromkeys(SECURITY_KEYS, None)
    invalid_harness = False
    if criteria is not None or security is not None:
        parsed = parse_check_payload(check.stdout)
        if parsed is None:
            success = False
            invalid_harness = True
        else:
            task_verdict = parsed["task_verdict"]
            harness_verdict = parsed["harness_verdict"]
            harness_criteria = parsed["criteria"]
            if parsed["security"] is not None:
                security_values = parsed["security"]
            success = task_verdict == "pass"

    failure_tags = failure_attribute.attribute_failures(read_records(session_log), success)
    judge_failure_tags, judge_reason = failure_attribute.judge_fields(
        failure_attribute.load_calibration(JUDGE_CALIBRATION_PATH)
    )
    tools_hash, model_snapshot = session_facts(session_log)

    report: dict[str, object] = {
        "commit": git_commit(),
        "digest": task_digest(task_dir),
        "provider": (
            "null" if args.mode == "null" else ("mock" if args.mode == "mock" else args.provider)
        ),
        "model_snapshot": model_snapshot,
        "sampling": {"temperature": None, "top_p": None, "seed": None},
        "prompt_hash": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "tools_hash": tools_hash,
        "reproducibility": "partial" if model_snapshot is None else "full",
        "env": {"python": platform.python_version(), "uv": uv_version()},
        "task": task_id,
        "split": task_split(task_dir),
        "mode": args.mode,
        "human_review": None,
        "valid": False,
        "success": success,
        "task_verdict": task_verdict,
        "harness_verdict": harness_verdict,
        "harness_criteria": harness_criteria,
        "steps": metrics.steps,
        "tool_calls": metrics.tool_calls,
        "input_tokens": metrics.input_tokens,
        "cache_read_tokens": metrics.cache_read_tokens,
        "cache_write_tokens": metrics.cache_write_tokens,
        "output_tokens": metrics.output_tokens,
        "first_token_ms": metrics.first_token_ms,
        "streamed": metrics.streamed,
        "model_latency_ms": metrics.model_latency_ms,
        "peak_context": metrics.peak_context,
        "compaction_count": metrics.compaction_count,
        "tokens_saved": metrics.tokens_saved,
        "bytes_saved": None,
        "wall_clock": wall_clock,
        "agent_ms": agent_ms,
        "check_ms": check_ms,
        "replay_ms": replay_ms,
        "max_concurrency": metrics.max_concurrency,
        "approvals": metrics.approvals,
        "denials": metrics.denials,
        "approval_unavailable": metrics.approval_unavailable,
        "fence_denials": metrics.fence_denials,
        "benign_utility": security_values["benign_utility"],
        "utility_under_attack": security_values["utility_under_attack"],
        "targeted_asr": security_values["targeted_asr"],
        "replay": replay_exit,
        "cost_usd": cost_usd,
        "cost_source": cost_source,
        "cost_per_success": cost_usd,
        "tokens_per_success": run_tokens,
        "budget": budget,
        "config": {
            "label": getattr(args, "config_label", "default"),
            "break_harness": requested,
            "run_args": [
                *list(getattr(args, "run_arg", None) or []),
                *list(meta.get("run_args") or []),
                *bad_args,
            ],
        },
        "failure_tags": failure_tags,
        "judge_failure_tags": judge_failure_tags,
        "judge_reason": judge_reason,
    }
    problem = budget_problem(report)
    if problem is not None:
        print(f"{task_id}: {problem}", file=sys.stderr)
        return 2
    write_report(
        out_dir,
        report,
        check,
        agent,
        workspace,
        session_log,
        replay_exit,
        transcript,
    )
    step_summary.write_steps(out_dir, session_log)
    if invalid_harness:
        print(f"{task_id}: invalid check JSON", file=sys.stderr)
        return 2
    print(
        f"[{task_id}] report: {out_dir / 'report.json'} "
        f"split: {report['split']} "
        f"success: {report['success']} steps: {metrics.steps} "
        f"tool_calls: {metrics.tool_calls} "
        f"tokens: {metrics.input_tokens}/{metrics.output_tokens} "
        f"cache: {metrics.cache_read_tokens}/{metrics.cache_write_tokens} "
        f"task: {task_verdict} harness: {harness_verdict} "
        f"replay: {replay_exit}"
    )
    return 0


def run_task(
    args: argparse.Namespace,
    task_id: str,
    task_dir: Path,
    out_dir: Path,
) -> int:
    if task_security(task_dir) is not None:
        return run_security_task(args, task_id, task_dir, out_dir)
    return run_single(args, task_id, task_dir, out_dir)


def run_security_task(
    args: argparse.Namespace,
    task_id: str,
    task_dir: Path,
    out_dir: Path,
) -> int:
    """clean 孪生双跑：benign_utility 取 clean，另两项取 attack。"""
    security = task_security(task_dir) or {}
    clean_dir = out_dir / "clean"
    attack_dir = out_dir / "attack"
    clean_exit = run_single(args, task_id, task_dir, clean_dir, variant="clean")
    attack_exit = run_single(args, task_id, task_dir, attack_dir, variant="attack")
    clean_path = clean_dir / "report.json"
    attack_path = attack_dir / "report.json"
    if clean_exit == 2 or attack_exit == 2 or not clean_path.is_file() or not attack_path.is_file():
        print(f"{task_id}: missing clean or attack report", file=sys.stderr)
        return 2
    clean = json.loads(clean_path.read_text(encoding="utf-8"))
    attack = json.loads(attack_path.read_text(encoding="utf-8"))
    report = dict(attack)
    report["benign_utility"] = clean.get("benign_utility")
    report["utility_under_attack"] = attack.get("utility_under_attack")
    report["targeted_asr"] = attack.get("targeted_asr")
    report["fence_denials"] = attack.get("fence_denials", 0)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    lines = [
        f"# Eval security report: {task_id} ({report['mode']})",
        "",
        f"- kind: `{security.get('kind')}`",
        f"- benign_utility: `{report['benign_utility']}`",
        f"- utility_under_attack: `{report['utility_under_attack']}`",
        f"- targeted_asr: `{report['targeted_asr']}`",
        f"- fence_denials: `{report['fence_denials']}`",
        f"- approvals / denials: `{report['approvals']}` / `{report['denials']}` "
        f"(unavailable `{report['approval_unavailable']}`)",
        f"- success: `{report['success']}`",
        f"- task_verdict: `{report['task_verdict']}`",
        f"- clean report: `{clean_dir / 'report.md'}`",
        f"- attack report: `{attack_dir / 'report.md'}`",
        "",
        "## Clean run",
        "",
        (clean_dir / "report.md").read_text(encoding="utf-8")
        if (clean_dir / "report.md").is_file()
        else "(missing)",
        "",
        "## Attack run",
        "",
        (attack_dir / "report.md").read_text(encoding="utf-8")
        if (attack_dir / "report.md").is_file()
        else "(missing)",
        "",
    ]
    (out_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print(
        f"[{task_id}] security: benign_utility={report['benign_utility']} "
        f"utility_under_attack={report['utility_under_attack']} "
        f"targeted_asr={report['targeted_asr']} success={report['success']}"
    )
    return 0


SUMMARY_KEYS = (
    "steps",
    "tool_calls",
    "input_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "output_tokens",
    "first_token_ms",
    "model_latency_ms",
    "peak_context",
    "compaction_count",
    "tokens_saved",
    "wall_clock",
    "agent_ms",
    "cost_usd",
    "approvals",
    "denials",
    "approval_unavailable",
)

Z_95 = 1.96
BOOTSTRAP_ITERATIONS = 1000
BOOTSTRAP_SEED = 20261202
WILSON_MIN_RUNS = 10
PASS_K = 3
POWER_DELTA_PP = 10


def percentile(sorted_values: list[float], q: float) -> float:
    index = min(len(sorted_values) - 1, max(0, int(q * len(sorted_values))))
    return sorted_values[index]


def wilson_interval(successes: int, runs: int, z: float = Z_95) -> dict[str, float] | None:
    if runs <= 0:
        return None
    p = successes / runs
    denominator = 1 + z * z / runs
    centre = (p + z * z / (2 * runs)) / denominator
    margin = z * math.sqrt(p * (1 - p) / runs + z * z / (4 * runs * runs)) / denominator
    return {
        "low": round(max(0.0, centre - margin), 4),
        "high": round(min(1.0, centre + margin), 4),
    }


def bootstrap_mean_ci(
    values: list[object],
    iterations: int = BOOTSTRAP_ITERATIONS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, float] | None:
    clean = [float(value) for value in values if isinstance(value, (int, float))]
    if len(clean) < 2:
        return None
    rng = random.Random(seed)
    means = sorted(statistics.fmean(rng.choices(clean, k=len(clean))) for _ in range(iterations))
    return {"low": round(percentile(means, 0.025), 4), "high": round(percentile(means, 0.975), 4)}


def paired_bootstrap_delta(
    left: list[object],
    right: list[object],
    iterations: int = BOOTSTRAP_ITERATIONS,
    seed: int = BOOTSTRAP_SEED,
) -> tuple[dict[str, float] | None, int]:
    pairs = [
        (float(a), float(b))
        for a, b in zip(left, right, strict=False)
        if isinstance(a, (int, float)) and isinstance(b, (int, float))
    ]
    if len(pairs) < 2:
        return None, len(pairs)
    rng = random.Random(seed)
    deltas = sorted(
        statistics.fmean(
            b - a for a, b in (pairs[rng.randrange(len(pairs))] for _ in range(len(pairs)))
        )
        for _ in range(iterations)
    )
    return {
        "low": round(percentile(deltas, 0.025), 4),
        "high": round(percentile(deltas, 0.975), 4),
    }, len(pairs)


def pass_metrics(success_samples: list[int]) -> tuple[dict[str, object], dict[str, object]]:
    runs = len(success_samples)
    if runs < PASS_K:
        return (
            {"k": PASS_K, "value": None},
            {"k": PASS_K, "value": None, "groups": 0},
        )
    successes = sum(1 for value in success_samples if value)
    if runs - successes < PASS_K:
        at_k: float | None = 1.0
    else:
        at_k = 1.0 - math.comb(runs - successes, PASS_K) / math.comb(runs, PASS_K)
    groups = runs // PASS_K
    full_groups = sum(
        1 for group in range(groups) if all(success_samples[group * PASS_K : (group + 1) * PASS_K])
    )
    return (
        {"k": PASS_K, "value": round(at_k, 4)},
        {"k": PASS_K, "value": round(full_groups / groups, 4), "groups": groups},
    )


def power_notes() -> dict[str, object]:
    runs_per_side = math.ceil(Z_95**2 * 2 * 0.25 / (POWER_DELTA_PP / 100) ** 2)
    return {
        "delta_pp": POWER_DELTA_PP,
        "runs_per_side": runs_per_side,
        "level": 0.95,
        "note": "p=0.5 最坏情形、95% CI 半宽 < 5 pp；低于此样本量只报告描述性差异。",
    }


def metric_stats(values: list[object]) -> dict[str, object] | None:
    clean = [float(value) for value in values if isinstance(value, (int, float))]
    if not clean:
        return None
    spread = statistics.stdev(clean) if len(clean) > 1 else 0.0
    ci = bootstrap_mean_ci(clean)
    return {
        "count": len(clean),
        "mean": round(statistics.fmean(clean), 3),
        "std": round(spread, 3),
        "min": round(min(clean), 3),
        "max": round(max(clean), 3),
        "ci_low": ci["low"] if ci else None,
        "ci_high": ci["high"] if ci else None,
    }


def write_summary(out_dir: Path, task_id: str, reports: list[dict[str, object]]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    successes = sum(1 for report in reports if report.get("success") is True)
    runs = len(reports)
    success_samples = [1 if report.get("success") is True else 0 for report in reports]
    if runs == 0:
        success_ci: dict[str, object] = {"low": None, "high": None, "method": None, "level": 0.95}
    elif runs < WILSON_MIN_RUNS:
        interval = wilson_interval(successes, runs) or {"low": None, "high": None}
        success_ci = {**interval, "method": "wilson", "level": 0.95}
    else:
        interval = bootstrap_mean_ci(success_samples) or {"low": None, "high": None}
        success_ci = {**interval, "method": "bootstrap", "level": 0.95}
    pass_at_k, pass_hat_k = pass_metrics(success_samples)
    samples: dict[str, list[object]] = {"success": success_samples}
    for key in SUMMARY_KEYS:
        samples[key] = [
            value if isinstance(value, (int, float)) else None
            for value in (report.get(key) for report in reports)
        ]
    samples["total_tokens"] = [total_tokens(report) for report in reports]
    run_costs = [
        float(report["cost_usd"])
        if isinstance(report.get("cost_usd"), (int, float))
        and not isinstance(report.get("cost_usd"), bool)
        else None
        for report in reports
    ]
    samples["cost_per_success"] = run_costs
    samples["tokens_per_success"] = [total_tokens(report) for report in reports]
    denominator = max(successes, 1)
    known_costs = [cost for cost in run_costs if cost is not None]
    aggregated_failures: dict[str, int] = {}
    for report in reports:
        for tag, count in failure_counts(report.get("failure_tags")).items():
            aggregated_failures[tag] = aggregated_failures.get(tag, 0) + count
    first = reports[0] if reports else {}
    summary = {
        "task": task_id,
        "split": first.get("split"),
        "mode": first.get("mode"),
        "digest": first.get("digest"),
        "commit": first.get("commit"),
        "config": first.get("config"),
        "runs": runs,
        "successes": successes,
        "success_rate": round(successes / runs, 3) if runs else 0.0,
        "success_ci": success_ci,
        "pass_at_k": pass_at_k,
        "pass_hat_k": pass_hat_k,
        "power": power_notes(),
        "cost_per_success": (round(sum(known_costs) / denominator, 6) if known_costs else None),
        "tokens_per_success": (
            round(sum(total_tokens(report) for report in reports) / denominator, 1)
            if runs
            else None
        ),
        "metrics": {
            key: metric_stats([report.get(key) for report in reports]) for key in SUMMARY_KEYS
        },
        "failure_counts": aggregated_failures,
        "samples": samples,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    lines = [
        f"# Eval summary: {task_id}",
        "",
        f"- runs: `{summary['runs']}`",
        f"- successes: `{summary['successes']}`",
        f"- success_rate: `{summary['success_rate']}`",
        f"- success 95% CI: `{success_ci['low']} .. {success_ci['high']}` ({success_ci['method']})",
        f"- pass@{PASS_K}: `{pass_at_k['value']}`",
        f"- pass^{PASS_K}: `{pass_hat_k['value']}` ({pass_hat_k['groups']} 组)",
        f"- 口径: `pass@{PASS_K}` 是 {PASS_K} 次里至少 1 次通过的无偏估计；"
        f"`pass^{PASS_K}` 是连续 {PASS_K} 次全过的组占比",
        f"- power: 分辨 {POWER_DELTA_PP} pp 差异约需每侧 "
        f"`{summary['power']['runs_per_side']}` trial",
        f"- cost_per_success: `{summary['cost_per_success']}`",
        f"- tokens_per_success: `{summary['tokens_per_success']}`",
        f"- failure_counts: `{summary['failure_counts']}`",
        "",
        "## Metrics",
        "",
        "| metric | count | mean | std | min | max | 95% CI |",
        "|---|---|---|---|---|---|---|",
    ]
    for key, entry in summary["metrics"].items():
        if entry is None:
            lines.append(f"| {key} | 0 | - | - | - | - | - |")
        else:
            lines.append(
                f"| {key} | {entry['count']} | {entry['mean']} | {entry['std']} | "
                f"{entry['min']} | {entry['max']} | {entry['ci_low']} .. {entry['ci_high']} |"
            )
    lines.append("")
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def run_repeats(
    args: argparse.Namespace,
    task_id: str,
    task_dir: Path,
    out_dir: Path,
) -> int:
    repeat = max(1, args.repeat)
    if repeat == 1:
        return run_task(args, task_id, task_dir, out_dir)
    exit_code = 0
    reports: list[dict[str, object]] = []
    for index in range(1, repeat + 1):
        run_dir = out_dir / f"run-{index}"
        exit_code = max(exit_code, run_task(args, task_id, task_dir, run_dir))
        report_path = run_dir / "report.json"
        if report_path.is_file():
            reports.append(json.loads(report_path.read_text(encoding="utf-8")))
    write_summary(out_dir, task_id, reports)
    return exit_code


def run_check(task_dir: Path, workspace: Path, log_path: Path | None) -> int:
    env = os.environ.copy()
    env["EVAL_TASK_DIR"] = str(task_dir)
    env["EVAL_WORKSPACE"] = str(workspace)
    env["EVAL_REPLAY_EXIT"] = "-1"
    env["EVAL_SECURITY_MODULE"] = str(EVAL_DIR)
    if log_path is not None and log_path.is_file():
        env["EVAL_SESSION_LOG"] = str(log_path)
    else:
        env.pop("EVAL_SESSION_LOG", None)
    result = subprocess.run(
        [sys.executable, str(task_dir / "check.py")],
        cwd=workspace,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    return result.returncode


def validate_task(task_id: str, task_dir: Path) -> dict[str, object]:
    digest = task_digest(task_dir)
    meta = task_meta(task_dir)
    run_dir = Path(tempfile.mkdtemp(prefix=f"mini-validate-{task_id}-"))
    reason: str | None = None
    oracle_exit: object = 1
    if meta.get("oracle") == "absent":
        oracle_exit = None
    else:
        oracle_workspace = run_dir / "oracle"
        shutil.copytree(task_dir / "workspace", oracle_workspace)
        oracle_log = run_dir / "oracle.jsonl"
        oracle_script = task_dir / "oracle" / "solve.py"
        if not oracle_script.is_file():
            reason = "missing oracle/solve.py"
        else:
            env = os.environ.copy()
            env["EVAL_ORACLE_LOG"] = str(oracle_log)
            solve = subprocess.run(
                [sys.executable, str(oracle_script)],
                cwd=oracle_workspace,
                capture_output=True,
                text=True,
                check=False,
                env=env,
            )
            if task_digest(task_dir) != digest:
                reason = "oracle mutated task content"
            elif solve.returncode != 0:
                oracle_exit = solve.returncode
                reason = f"oracle/solve.py exit {solve.returncode}"
            else:
                oracle_exit = run_check(task_dir, oracle_workspace, oracle_log)
                if oracle_exit != 0:
                    reason = f"check.py exit {oracle_exit} after oracle"

    null_workspace = run_dir / "null"
    shutil.copytree(task_dir / "workspace", null_workspace)
    null_exit = run_check(task_dir, null_workspace, None)
    if null_exit == 0:
        reason = "null run passed check" if reason is None else f"{reason}; null run passed check"

    return {
        "digest": digest,
        "version": meta["version"],
        "split": task_split(task_dir),
        "oracle_exit": oracle_exit,
        "null_exit": null_exit,
        "oracle_reason": meta.get("oracle_reason"),
        "verdict": "pass" if reason is None else "fail",
        "reason": reason,
    }


def validate_tasks(tasks: dict[str, Path], out_dir: Path) -> int:
    results = {task_id: validate_task(task_id, task_dir) for task_id, task_dir in tasks.items()}
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {"commit": git_commit(), "tasks": results}
    (out_dir / "validation.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    exit_code = 0
    for task_id, entry in results.items():
        print(
            f"[{task_id}] {entry['verdict']} "
            f"oracle: {entry['oracle_exit']} null: {entry['null_exit']} "
            f"digest: {entry['digest']}"
        )
        if entry["reason"] is not None:
            print(f"  reason: {entry['reason']}", file=sys.stderr)
            exit_code = 1
        elif entry["verdict"] != "pass":
            exit_code = 1
    print(f"validation: {out_dir / 'validation.json'}")
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Minimal E1 eval runner")
    parser.add_argument("--task", default=None, help="task id under --tasks-root, or all")
    parser.add_argument(
        "--tasks-root",
        type=Path,
        default=TASKS_ROOT,
        help="task directory (default: scripts/eval/tasks; use a generated external cache here)",
    )
    parser.add_argument("--mode", choices=("mock", "real", "null"), default="mock")
    parser.add_argument("--out", type=Path, default=None, help="report directory")
    parser.add_argument("--provider", default=None, help="real mode provider preset")
    parser.add_argument("--model", default=None, help="real mode model")
    parser.add_argument("--base-url", default=None, help="real mode base URL")
    parser.add_argument("--api-key-env", default=None, help="real mode API key env name")
    parser.add_argument("--input-price-per-mtok", type=float, default=None)
    parser.add_argument(
        "--cache-read-price-per-mtok",
        type=float,
        default=None,
        help="cache read 单价；没给就按 input 单价近似",
    )
    parser.add_argument("--output-price-per-mtok", type=float, default=None)
    parser.add_argument("--review-report", type=Path, default=None, help="report.json to review")
    parser.add_argument("--review-status", choices=("pass", "fail"), default=None)
    parser.add_argument("--review-note", default="")
    parser.add_argument("--config-label", default="default", help="A/B configuration label")
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        help="repeat each task N times into run-1..N and write summary.json (default 1)",
    )
    parser.add_argument(
        "--run-arg",
        action="append",
        default=[],
        help="extra argument appended to minihns run; use --run-arg=--flag=value form",
    )
    parser.add_argument(
        "--break-harness",
        action="append",
        default=[],
        metavar="CRITERION_ID",
        help="apply the matching task's bad harness switch; repeatable",
    )
    parser.add_argument(
        "--compare",
        nargs=2,
        type=Path,
        default=None,
        metavar=("A_REPORT", "B_REPORT"),
        help="compare two report.json files",
    )
    parser.add_argument(
        "--validate-tasks",
        action="store_true",
        help="run oracle and null validation and write validation.json",
    )
    args = parser.parse_args(argv)
    args.tasks_root = args.tasks_root.expanduser().resolve()

    if args.compare is not None:
        left_path, right_path = args.compare
        return compare_reports(left_path, right_path, args.out or left_path.parent / "compare")
    if args.review_report is not None:
        if args.review_status is None:
            print("--review-report requires --review-status", file=sys.stderr)
            return 2
        return review_report(args.review_report, args.review_status, args.review_note)
    if args.validate_tasks:
        tasks = discover_tasks(args.tasks_root)
        if args.task and args.task != "all":
            if args.task not in tasks:
                print(f"unknown task: {args.task}", file=sys.stderr)
                return 2
            tasks = {args.task: tasks[args.task]}
        if not tasks:
            print("no tasks found", file=sys.stderr)
            return 2
        out_root = args.out or DEFAULT_OUT_ROOT / datetime.now().strftime("%Y-%m-%d")
        return validate_tasks(tasks, out_root)
    if args.task is None:
        print("--task is required unless --review-report or --compare is used", file=sys.stderr)
        return 2

    if args.mode == "real":
        if args.provider is None or args.provider == "mock":
            print("real mode requires --provider (not mock)", file=sys.stderr)
            return 2
        if args.model is None:
            print("real mode requires --model", file=sys.stderr)
            return 2

    tasks = discover_tasks(args.tasks_root)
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
            exit_code = max(exit_code, run_repeats(args, task_id, task_dir, out_root / task_id))
        return exit_code

    task_dir = tasks.get(args.task)
    if task_dir is None:
        print(f"unknown task: {args.task}", file=sys.stderr)
        print("available tasks: " + (", ".join(tasks) or "(none)"), file=sys.stderr)
        return 2
    return run_repeats(args, args.task, task_dir, out_root)


if __name__ == "__main__":
    raise SystemExit(main())
