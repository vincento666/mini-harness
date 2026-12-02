#!/usr/bin/env python3
"""Run mini-harness on a local Terminal-Bench 2.0 task inside Docker.

The task directory must contain ``task.toml``, ``instruction.md`` and ``tests/``
(the layout produced by ``harbor download terminal-bench/terminal-bench-2``).
This runner only drives Docker locally; it does not use the Harbor orchestrator.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import time
import tomllib
import uuid
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT_ROOT = REPO_ROOT / "docs" / "verification" / "eval"
DEFAULT_AGENT_TIMEOUT = 900.0


def task_config(task_dir: Path) -> dict[str, object]:
    data = tomllib.loads((task_dir / "task.toml").read_text(encoding="utf-8"))
    task = data.get("task") or {}
    environment = data.get("environment") or {}
    agent = data.get("agent") or {}
    image = environment.get("docker_image")
    if not isinstance(image, str) or not image:
        raise ValueError(f"{task_dir}: task.toml missing environment.docker_image")
    name = task.get("name")
    task_id = name.rsplit("/", 1)[-1] if isinstance(name, str) else task_dir.name
    timeout = agent.get("timeout_sec", DEFAULT_AGENT_TIMEOUT)
    cpus = environment.get("cpus", 1)
    memory_mb = environment.get("memory_mb", 2048)
    return {
        "task": task_id,
        "image": image,
        "agent_timeout": float(timeout)
        if isinstance(timeout, (int, float))
        else DEFAULT_AGENT_TIMEOUT,
        "base_cpu": float(cpus) if isinstance(cpus, (int, float)) else 1.0,
        "base_memory_mb": int(memory_mb) if isinstance(memory_mb, (int, float)) else 2048,
    }


def resource_limits(config: dict[str, object], resources: str) -> tuple[float, str]:
    multiplier = 3 if resources == "3x" else 1
    cpu = float(config["base_cpu"]) * multiplier
    memory_mb = int(config["base_memory_mb"]) * multiplier
    return cpu, f"{memory_mb}m"


def container_run_args(
    container: str,
    task_dir: Path,
    workspace: str,
    image: str,
    cpu: float,
    mem_limit: str,
) -> list[str]:
    return [
        "run",
        "-d",
        "--name",
        container,
        "--cpus",
        str(cpu),
        "--memory",
        mem_limit,
        "-v",
        f"{(task_dir / 'tests').resolve()}:/tests:ro",
        "-w",
        workspace,
        image,
        "sleep",
        "infinity",
    ]


def build_wheel(out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(out_dir)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "uv build failed")
    wheels = sorted(out_dir.glob("mini_harness-*.whl"), key=lambda path: path.stat().st_mtime)
    if not wheels:
        raise RuntimeError(f"no mini_harness wheel under {out_dir}")
    return wheels[-1]


def run_args(args: argparse.Namespace) -> list[str]:
    flags = [
        "--workspace",
        args.workspace,
        "--session-dir",
        "/logs/agent",
        "--stream",
        "--yes",
        "--provider",
        args.provider,
        "--model",
        args.model,
        "--max-steps",
        str(args.max_steps),
        "--window",
        str(args.window),
    ]
    if args.base_url:
        flags += ["--base-url", args.base_url]
    if args.proxy:
        flags += ["--proxy", args.proxy]
    flags += ["--api-key-env", args.api_key_env]
    return flags


def summarize_log(path: Path) -> dict[str, object]:
    steps = tool_calls = input_tokens = cache_read = cache_write = output_tokens = 0
    peak_context = compaction_count = tokens_saved = approvals = denials = unavailable = 0
    provider_cost = 0.0
    provider_cost_responses = 0
    provider_cost_with_value = 0
    stop_reason: str | None = None
    final_answer: str | None = None
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            event = record.get("type")
            payload = record.get("payload") or {}
            if event == "step/start":
                steps += 1
            elif event == "tool/call":
                tool_calls += 1
            elif event == "step/end":
                stop_reason = payload.get("stop_reason")
            elif event == "model/response":
                usage = payload.get("usage") or {}
                provider_cost_responses += 1
                raw_cost = usage.get("cost_usd")
                if isinstance(raw_cost, (int, float)):
                    provider_cost += float(raw_cost)
                    provider_cost_with_value += 1
                if payload.get("purpose"):
                    continue
                uncached = int(usage.get("input_tokens", 0) or 0)
                cached = int(usage.get("cache_read_tokens", 0) or 0)
                written = int(usage.get("cache_write_tokens", 0) or 0)
                input_tokens += uncached
                cache_read += cached
                cache_write += written
                output_tokens += int(usage.get("output_tokens", 0) or 0)
                peak_context = max(peak_context, uncached + cached + written)
                content = payload.get("content")
                if isinstance(content, str) and content.strip() and not payload.get("tool_calls"):
                    final_answer = content.strip()
            elif event == "compaction/summary":
                compaction_count += 1
                before = int(payload.get("tokens_before", 0) or 0)
                after = int(payload.get("tokens_after", 0) or 0)
                tokens_saved += max(0, before - after)
            elif event == "approval/response":
                decision = payload.get("decision")
                if decision == "APPROVED":
                    approvals += 1
                elif decision == "DENIED":
                    denials += 1
                elif decision == "UNAVAILABLE":
                    unavailable += 1
    return {
        "steps": steps,
        "tool_calls": tool_calls,
        "input_tokens": input_tokens,
        "cache_read_tokens": cache_read,
        "cache_write_tokens": cache_write,
        "output_tokens": output_tokens,
        "peak_context": peak_context,
        "compaction_count": compaction_count,
        "tokens_saved": tokens_saved,
        "approvals": approvals,
        "denials": denials,
        "approval_unavailable": unavailable,
        "stop_reason": stop_reason,
        "final_answer": final_answer,
        "provider_cost_usd": (
            round(provider_cost, 6)
            if provider_cost_responses and provider_cost_with_value == provider_cost_responses
            else None
        ),
    }


def git_commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() or "unknown"


def proxy_env_args() -> list[str]:
    args: list[str] = []
    for name in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "no_proxy",
    ):
        value = os.environ.get(name)
        if value:
            value = value.replace("127.0.0.1", "host.docker.internal").replace(
                "localhost", "host.docker.internal"
            )
            args += ["-e", f"{name}={value}"]
    return args


def docker(
    binary: str, *args: str, timeout: float | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [binary, *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )


def docker_available(binary: str) -> bool:
    try:
        result = docker(binary, "version")
    except OSError:
        return False
    return result.returncode == 0


def write_report(
    out_dir: Path, report: dict[str, object], agent_output: str, verify_output: str
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    env = report["env"]
    lines = [
        f"# Terminal-Bench 2.0 report: {report['task']}",
        "",
        f"- image: `{report['image']}`",
        f"- commit: `{report['commit']}`",
        f"- provider / model: `{report['provider']}` / `{report['model']}`",
        f"- max_steps / window: `{report['max_steps']}` / `{report['window']}`",
        f"- env: backend=`{env['backend']}` cpu=`{env['cpu']}` "
        f"mem_limit=`{env['mem_limit']}` timeout_s=`{env['timeout_s']}`",
        f"- image_digest: `{env['image_digest']}`",
        f"- resources: `{report['resources']}`",
        f"- infra_error / infra_reason / infra_red: `{report['infra_error']}` / "
        f"`{report['infra_reason']}` / `{report['infra_red']}`",
        f"- success: `{report['success']}`",
        f"- agent exit: `{report['agent_exit']}` (timed out `{report['agent_timed_out']}`)",
        f"- verifier exit: `{report['verifier_exit']}` (reward `{report['reward']}`)",
        f"- stop_reason: `{report['stop_reason']}`",
        f"- steps / tool_calls: `{report['steps']}` / `{report['tool_calls']}`",
        f"- tokens: `{report['input_tokens']}` in / `{report['cache_read_tokens']}` cache read / "
        f"`{report['output_tokens']}` out",
        f"- peak_context: `{report['peak_context']}`",
        f"- compaction: `{report['compaction_count']}` (saved `{report['tokens_saved']}`)",
        f"- approvals / denials / unavailable: `{report['approvals']}` / "
        f"`{report['denials']}` / `{report['approval_unavailable']}`",
        f"- duration: `{report['duration_sec']}s`",
        f"- cost / source: `{report['cost_usd']}` / `{report['cost_source']}`",
        f"- session log: `{report['session_log']}`",
        "",
        "## Final answer",
        "",
        "```text",
        str(report["final_answer"] or "(no final answer)"),
        "```",
        "",
        "## Agent output",
        "",
        "```text",
        agent_output.strip() or "(no output)",
        "```",
        "",
        "## Verifier output",
        "",
        "```text",
        verify_output.strip() or "(no output)",
        "```",
        "",
    ]
    (out_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")


def _stats(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"mean": None, "std": None, "min": None, "max": None}
    mean = sum(values) / len(values)
    return {
        "mean": round(mean, 3),
        "std": round(statistics.pstdev(values), 3),
        "min": min(values),
        "max": max(values),
    }


def aggregate_reports(reports: list[dict[str, object]]) -> dict[str, object]:
    successes = sum(1 for report in reports if report.get("success") is True)
    steps = [float(report.get("steps", 0)) for report in reports]
    costs = [
        float(report["cost_usd"])
        for report in reports
        if isinstance(report.get("cost_usd"), (int, float))
    ]
    stop_reasons: dict[str, int] = {}
    for report in reports:
        reason = str(report.get("stop_reason"))
        stop_reasons[reason] = stop_reasons.get(reason, 0) + 1
    infra_errors = sum(1 for report in reports if int(report.get("infra_error") or 0) > 0)
    return {
        "task": reports[0].get("task") if reports else None,
        "commit": reports[0].get("commit") if reports else None,
        "model": reports[0].get("model") if reports else None,
        "trials": len(reports),
        "successes": successes,
        "success_rate": round(successes / len(reports), 3) if reports else 0.0,
        "pass_all": bool(reports) and successes == len(reports),
        "trial_success": [report.get("success") is True for report in reports],
        "resources": reports[0].get("resources") if reports else None,
        "infra_errors": infra_errors,
        "infra_red": infra_errors > 0,
        "steps": _stats(steps),
        "cost_usd": {
            **_stats(costs),
            "sum": round(sum(costs), 6) if costs else None,
        },
        "stop_reasons": stop_reasons,
    }


def write_summary(out_dir: Path, summary: dict[str, object]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    step_stats = summary["steps"]
    cost_stats = summary["cost_usd"]
    lines = [
        f"# Terminal-Bench 2.0 summary: {summary['task']}",
        "",
        f"- commit: `{summary['commit']}`",
        f"- model: `{summary['model']}`",
        f"- trials: `{summary['trials']}`",
        f"- success: `{summary['successes']}/{summary['trials']}` "
        f"(`{summary['success_rate']}`, pass^k `{summary['pass_all']}`)",
        f"- trial_success: `{summary['trial_success']}`",
        f"- resources: `{summary['resources']}`",
        f"- infra_errors / infra_red: `{summary['infra_errors']}` / `{summary['infra_red']}`",
        f"- steps mean/std/min/max: `{step_stats['mean']}` / `{step_stats['std']}` / "
        f"`{step_stats['min']}` / `{step_stats['max']}`",
        f"- cost_usd mean/std/min/max/sum: `{cost_stats['mean']}` / `{cost_stats['std']}` / "
        f"`{cost_stats['min']}` / `{cost_stats['max']}` / `{cost_stats['sum']}`",
        f"- stop_reasons: `{summary['stop_reasons']}`",
        "",
    ]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def write_infra_report(
    out_dir: Path,
    args: argparse.Namespace,
    *,
    image: str,
    task_id: str,
    env: dict[str, object],
    reason: str,
    started: float,
    session_log: Path,
) -> int:
    metrics = summarize_log(out_dir / "infra-no-session.jsonl")
    report: dict[str, object] = {
        "task": task_id,
        "image": image,
        "commit": git_commit(),
        "provider": args.provider,
        "model": args.model,
        "max_steps": args.max_steps,
        "window": args.window,
        "resources": args.resources,
        "env": env,
        "agent_exit": -1,
        "agent_timed_out": False,
        "agent_sec": 0.0,
        "verifier_exit": -1,
        "reward": None,
        "success": False,
        **metrics,
        "duration_sec": round(time.monotonic() - started, 1),
        "session_log": str(session_log),
        "cost_usd": None,
        "cost_source": "tokens_only",
        "infra_error": 1,
        "infra_reason": reason,
        "infra_red": True,
    }
    write_report(out_dir, report, "", "")
    print(f"[{task_id}] infra error ({reason}): {out_dir / 'report.json'}", file=sys.stderr)
    return 3


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run mini-harness on a local TB2 task in Docker")
    parser.add_argument("--task-dir", type=Path, required=True)
    parser.add_argument(
        "--workspace",
        default="/app",
        help="任务文件所在目录（TB2 有的镜像用 /workspace，不是 /app）",
    )
    parser.add_argument("--image", default=None, help="override task.toml docker_image")
    parser.add_argument("--provider", default="openrouter")
    parser.add_argument("--model", default="qwen/qwen3.8-27b")
    parser.add_argument("--api-key-env", default="OPENROUTER_API_KEY")
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--proxy", default=None, help="显式 HTTP 代理，容器内需可访问")
    parser.add_argument("--max-steps", type=int, default=40)
    parser.add_argument("--window", type=int, default=128000)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--wheel", type=Path, default=None)
    parser.add_argument("--keep-container", action="store_true")
    parser.add_argument("--skip-verify", action="store_true")
    parser.add_argument("--input-price-per-mtok", type=float, default=None)
    parser.add_argument("--cache-read-price-per-mtok", type=float, default=None)
    parser.add_argument("--output-price-per-mtok", type=float, default=None)
    parser.add_argument("--repeat", type=int, default=1, help="同题重复 trial 数")
    parser.add_argument(
        "--resources",
        choices=["1x", "3x"],
        default="1x",
        help="资源倍率，按 task.toml 的 cpus / memory_mb 相乘",
    )
    parser.add_argument("--docker-binary", default="docker", help="docker 可执行文件")
    args = parser.parse_args(argv)
    if args.proxy:
        args.proxy = args.proxy.replace("127.0.0.1", "host.docker.internal").replace(
            "localhost", "host.docker.internal"
        )

    config = task_config(args.task_dir)
    image = args.image or str(config["image"])
    task_id = str(config["task"])
    out_dir = args.out or DEFAULT_OUT_ROOT / datetime.now().strftime("%Y-%m-%d") / "tb2" / task_id
    out_dir.mkdir(parents=True, exist_ok=True)
    api_key = os.environ.get(args.api_key_env)
    if not api_key:
        print(f"missing {args.api_key_env}", file=sys.stderr)
        return 2

    if args.repeat > 1:
        wheel = args.wheel or build_wheel(out_dir / "dist")
        reports: list[dict[str, object]] = []
        for index in range(1, args.repeat + 1):
            command = [
                sys.executable,
                str(Path(__file__).resolve()),
                "--task-dir",
                str(args.task_dir),
                "--out",
                str(out_dir / f"trial-{index}"),
                "--wheel",
                str(wheel),
                "--workspace",
                args.workspace,
                "--provider",
                args.provider,
                "--model",
                args.model,
                "--api-key-env",
                args.api_key_env,
                "--max-steps",
                str(args.max_steps),
                "--window",
                str(args.window),
                "--resources",
                args.resources,
                "--docker-binary",
                args.docker_binary,
            ]
            if image != config["image"]:
                command += ["--image", image]
            if args.base_url:
                command += ["--base-url", args.base_url]
            if args.proxy:
                command += ["--proxy", args.proxy]
            if args.keep_container:
                command.append("--keep-container")
            if args.skip_verify:
                command.append("--skip-verify")
            if args.input_price_per_mtok is not None:
                command += ["--input-price-per-mtok", str(args.input_price_per_mtok)]
            if args.cache_read_price_per_mtok is not None:
                command += ["--cache-read-price-per-mtok", str(args.cache_read_price_per_mtok)]
            if args.output_price_per_mtok is not None:
                command += ["--output-price-per-mtok", str(args.output_price_per_mtok)]
            result = subprocess.run(command, capture_output=True, text=True, check=False)
            if result.returncode != 0:
                print(result.stdout + result.stderr, file=sys.stderr)
                return result.returncode
            reports.append(
                json.loads((out_dir / f"trial-{index}" / "report.json").read_text(encoding="utf-8"))
            )
        summary = aggregate_reports(reports)
        write_summary(out_dir, summary)
        print(
            f"[{task_id}] trials: {summary['trials']} success: "
            f"{summary['successes']}/{summary['trials']} "
            f"pass^k: {summary['pass_all']} summary: {out_dir / 'summary.json'}"
        )
        return 0

    container = f"tb2-{task_id}-{uuid.uuid4().hex[:8]}"
    started = time.monotonic()
    agent_exit = -1
    verifier_exit = -1
    agent_timed_out = False
    agent_output = ""
    verify_output = ""
    session_log = out_dir / "session.jsonl"
    cpu, mem_limit = resource_limits(config, args.resources)
    env: dict[str, object] = {
        "backend": "docker",
        "cpu": cpu,
        "mem_limit": mem_limit,
        "timeout_s": float(config["agent_timeout"]),
        "image_digest": None,
    }

    if not docker_available(args.docker_binary):
        return write_infra_report(
            out_dir,
            args,
            image=image,
            task_id=task_id,
            env=env,
            reason="docker_unavailable",
            started=started,
            session_log=session_log,
        )

    wheel = args.wheel or build_wheel(out_dir / "dist")
    try:
        created = docker(
            args.docker_binary,
            *container_run_args(container, args.task_dir, args.workspace, image, cpu, mem_limit),
        )
        if created.returncode != 0:
            print(created.stdout + created.stderr, file=sys.stderr)
            return write_infra_report(
                out_dir,
                args,
                image=image,
                task_id=task_id,
                env=env,
                reason="image_unavailable",
                started=started,
                session_log=session_log,
            )
        digest_result = docker(
            args.docker_binary,
            "image",
            "inspect",
            "--format",
            "{{.Id}}",
            image,
        )
        digest = digest_result.stdout.strip() if digest_result.returncode == 0 else ""
        if not digest:
            return write_infra_report(
                out_dir,
                args,
                image=image,
                task_id=task_id,
                env=env,
                reason="digest_unavailable",
                started=started,
                session_log=session_log,
            )
        env["image_digest"] = digest
        remote_wheel = f"/tmp/{wheel.name}"
        for source, target in (
            (wheel, remote_wheel),
            (args.task_dir / "instruction.md", "/tmp/instruction.md"),
        ):
            copied = docker(args.docker_binary, "cp", str(source), f"{container}:{target}")
            if copied.returncode != 0:
                print(copied.stderr.strip(), file=sys.stderr)
                return 1
        probe = docker(
            args.docker_binary, "exec", container, "sh", "-c", "python3 -m pip --version"
        )
        if probe.returncode != 0:
            apt = docker(
                args.docker_binary,
                "exec",
                *proxy_env_args(),
                container,
                "sh",
                "-c",
                "apt-get update -qq && apt-get install -y -qq python3 python3-pip",
                timeout=600,
            )
            if apt.returncode != 0:
                print(apt.stdout + apt.stderr, file=sys.stderr)
                return 1
        installed = docker(
            args.docker_binary,
            "exec",
            container,
            "python3",
            "-m",
            "pip",
            "install",
            "--quiet",
            "--break-system-packages",
            "-i",
            "https://pypi.tuna.tsinghua.edu.cn/simple",
            remote_wheel,
            timeout=600,
        )
        if installed.returncode != 0:
            print(installed.stderr.strip(), file=sys.stderr)
            return 1
        docker(args.docker_binary, "exec", container, "mkdir", "-p", "/logs/agent")
        instruction = (args.task_dir / "instruction.md").read_text(encoding="utf-8")
        agent_started = time.monotonic()
        try:
            agent = docker(
                args.docker_binary,
                "exec",
                "-e",
                f"{args.api_key_env}={api_key}",
                "-w",
                args.workspace,
                container,
                "minihns",
                "run",
                "-p",
                instruction,
                *run_args(args),
                timeout=float(config["agent_timeout"]),
            )
            agent_exit = agent.returncode
            agent_output = agent.stdout + agent.stderr
        except subprocess.TimeoutExpired as exc:
            agent_timed_out = True
            agent_output = (exc.stdout or "") + (exc.stderr or "")
            if isinstance(agent_output, bytes):
                agent_output = agent_output.decode("utf-8", errors="replace")
        agent_sec = round(time.monotonic() - agent_started, 1)

        copied = docker(
            args.docker_binary,
            "exec",
            container,
            "sh",
            "-c",
            "cat /logs/agent/*.jsonl",
        )
        if copied.returncode == 0 and copied.stdout.strip():
            session_log.write_text(copied.stdout, encoding="utf-8")
        else:
            print("warning: session log not found in container", file=sys.stderr)
        metrics = summarize_log(session_log)

        reward: str | None = None
        if not args.skip_verify:
            try:
                verify = docker(
                    args.docker_binary,
                    "exec",
                    "-w",
                    args.workspace,
                    container,
                    "bash",
                    "/tests/test.sh",
                    timeout=float(config["agent_timeout"]),
                )
                verifier_exit = verify.returncode
                verify_output = verify.stdout + verify.stderr
            except subprocess.TimeoutExpired as exc:
                verifier_exit = 124
                verify_output = str(exc)
            reward_result = docker(
                args.docker_binary, "exec", container, "cat", "/logs/verifier/reward.txt"
            )
            if reward_result.returncode == 0:
                reward = reward_result.stdout.strip()

        cost = None
        cost_source = "tokens_only"
        if metrics.get("provider_cost_usd") is not None:
            cost = float(metrics["provider_cost_usd"])
            cost_source = "provider_bill"
        elif args.input_price_per_mtok is not None and args.output_price_per_mtok is not None:
            cache_price = (
                args.cache_read_price_per_mtok
                if args.cache_read_price_per_mtok is not None
                else args.input_price_per_mtok
            )
            cost = round(
                (
                    (int(metrics["input_tokens"]) + int(metrics["cache_write_tokens"]))
                    * args.input_price_per_mtok
                    + int(metrics["cache_read_tokens"]) * cache_price
                    + int(metrics["output_tokens"]) * args.output_price_per_mtok
                )
                / 1_000_000,
                6,
            )
            cost_source = "estimated"

        report: dict[str, object] = {
            "task": task_id,
            "image": image,
            "commit": git_commit(),
            "provider": args.provider,
            "model": args.model,
            "max_steps": args.max_steps,
            "window": args.window,
            "resources": args.resources,
            "env": env,
            "agent_exit": agent_exit,
            "agent_timed_out": agent_timed_out,
            "agent_sec": agent_sec,
            "verifier_exit": verifier_exit,
            "reward": reward,
            "success": (reward == "1") if reward is not None else verifier_exit == 0,
            **metrics,
            "duration_sec": round(time.monotonic() - started, 1),
            "session_log": str(session_log),
            "cost_usd": cost,
            "cost_source": cost_source,
            "infra_error": 0,
            "infra_reason": None,
            "infra_red": False,
        }
        write_report(out_dir, report, agent_output, verify_output)
        print(
            f"[{task_id}] report: {out_dir / 'report.json'} success: {report['success']} "
            f"steps: {metrics['steps']} tool_calls: {metrics['tool_calls']} "
            f"stop: {metrics['stop_reason']}"
        )
        return 0
    finally:
        if not args.keep_container:
            docker(args.docker_binary, "rm", "-f", container)


if __name__ == "__main__":
    raise SystemExit(main())
