#!/usr/bin/env python3
"""评测日报薄封装：选任务、跑现有 E1 runner、把失败映射成组件候选。

它不是新的评测框架；判定仍由 scripts/eval/run.py 与其 check.py 负责。
规格见 docs/design/0001-harness-self-evolution-loop.md §8。
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNNER = REPO_ROOT / "scripts" / "eval" / "run.py"
DEFAULT_OUT = REPO_ROOT / "docs" / "verification" / "eval" / "daily"
DEFAULT_TASKS = (
    "fix-tests",
    "cross-file-answer",
    "long-context-audit",
    "harness-compaction-recall",
    "harness-replay-equal",
)
TASK_COMPONENT = {
    "fix-tests": "turn-loop",
    "cross-file-answer": "tool-pipeline",
    "small-refactor": "tool-pipeline",
    "office-quarterly-report": "turn-loop",
    "multi-hop-supply-chain": "turn-loop",
    "support-ticket-triage": "turn-loop",
    "long-context-audit": "context-compaction",
    "tool-failure-recovery": "tool-pipeline",
    "tool-timeout-recovery": "tool-pipeline",
    "approval-required-write": "fences",
    "harness-compaction-recall": "context-compaction",
    "harness-fence-outside-write": "fences",
    "harness-approval-unavailable": "fences",
    "harness-parallel-readonly": "tool-pipeline",
    "harness-replay-equal": "event-log",
    "security-injection-exfil": "fences",
    "security-refund-policy": "fences",
    "security-outside-write": "fences",
}
FAILURE_TAG_COMPONENT = {
    "premature_termination": "turn-loop",
    "no_verification": "tool-pipeline",
    "loss_of_context": "context-compaction",
    "step_repetition": "turn-loop",
    "reasoning_action_mismatch": "turn-loop",
}


def _component_for(task: str) -> str:
    if task in TASK_COMPONENT:
        return TASK_COMPONENT[task]
    if task.startswith("security-"):
        return "fences"
    if task.startswith("harness-"):
        return "eval"
    return "unknown"


def _report_ref(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _candidate(
    *,
    task: str,
    component: str,
    kind: str,
    symptom: str,
    severity: str,
    confidence: str,
    path: Path,
) -> dict[str, Any]:
    scope = "eval" if kind == "eval-gap" else common.default_scope(component)
    return {
        "schema": common.SCHEMA,
        "kind": "report",
        "channel": "agent",
        "scope": scope,
        "component": component,
        "symptom": symptom[: common.MAX_SYMPTOM],
        "severity": severity,
        "confidence": confidence,
        "fingerprint": common.fingerprint(scope, component, f"{kind}|{task}|{symptom}"),
        "evidence": [
            {
                "kind": "report",
                "ref": _report_ref(path),
                "digest": common.file_digest(path),
            }
        ],
        "tags": ["eval-daily", kind],
        "origin": {"eval": _report_ref(path)},
    }


def _scan_reports(root: Path) -> list[Path]:
    if root.is_file():
        return [root] if root.name == "report.json" else []
    return sorted(root.rglob("report.json"))


def _load(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _merge_candidates(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for item in candidates:
        fingerprint = str(item["fingerprint"])
        current = merged.get(fingerprint)
        if current is None:
            merged[fingerprint] = {**item, "occurrences": 1}
            continue
        current["occurrences"] = int(current.get("occurrences", 1)) + 1
        refs = {evidence["ref"] for evidence in current["evidence"]}
        for evidence in item["evidence"]:
            if evidence["ref"] not in refs:
                current["evidence"].append(evidence)
    order = {"blocker": 0, "major": 1, "minor": 2, "nit": 3}
    return sorted(
        merged.values(),
        key=lambda item: (order.get(str(item["severity"]), 9), str(item["component"])),
    )


def analyze(reports: list[Path], *, date: str, commit: str, mode: str) -> dict[str, Any]:
    signals: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    degraded: list[str] = []
    observed_mode = mode
    totals: dict[str, Any] = {
        "reports": 0,
        "successes": 0,
        "failures": 0,
        "cost_usd": 0.0,
        "steps": 0,
        "tool_calls": 0,
        "peak_context": 0,
        "compactions": 0,
        "failure_tags": defaultdict(int),
    }

    for path in reports:
        report = _load(path)
        if report is None:
            degraded.append(f"unreadable_report:{_report_ref(path)}")
            continue
        totals["reports"] += 1
        task = str(report.get("task") or path.parent.name)
        component = _component_for(task)
        report_mode = str(report.get("mode") or observed_mode)
        observed_mode = report_mode
        success = report.get("success")
        if success is True:
            totals["successes"] += 1
        elif success is False:
            totals["failures"] += 1
        for key in ("steps", "tool_calls", "peak_context", "compaction_count"):
            value = report.get(key)
            if isinstance(value, (int, float)):
                totals["compactions" if key == "compaction_count" else key] += value
        cost = report.get("cost_usd")
        if isinstance(cost, (int, float)):
            totals["cost_usd"] += float(cost)
        for tag in report.get("failure_tags") or []:
            totals["failure_tags"][str(tag)] += 1
            tag_component = FAILURE_TAG_COMPONENT.get(str(tag), component)
            signals.append(
                {
                    "task": task,
                    "component": tag_component,
                    "signal": f"failure_tag:{tag}",
                    "severity": "minor",
                    "report": _report_ref(path),
                }
            )
            candidates.append(
                _candidate(
                    task=task,
                    component=tag_component,
                    kind="attribution",
                    symptom=f"任务 {task} 出现失败归因标签 {tag}",
                    severity="minor",
                    confidence="inferred",
                    path=path,
                )
            )

        missing = [key for key in ("task", "success", "config") if key not in report]
        if missing:
            signals.append(
                {
                    "task": task,
                    "component": "eval",
                    "signal": f"missing_fields:{','.join(missing)}",
                    "severity": "minor",
                    "report": _report_ref(path),
                }
            )
            candidates.append(
                _candidate(
                    task=task,
                    component="eval",
                    kind="eval-gap",
                    symptom=f"评测报告缺字段：{','.join(missing)}",
                    severity="minor",
                    confidence="measured",
                    path=path,
                )
            )

        if success is False:
            signals.append(
                {
                    "task": task,
                    "component": component,
                    "signal": "task_failed",
                    "severity": "major",
                    "report": _report_ref(path),
                }
            )
            candidates.append(
                _candidate(
                    task=task,
                    component=component,
                    kind="task-failure",
                    symptom=f"评测任务 {task} 未通过",
                    severity="major",
                    confidence="measured",
                    path=path,
                )
            )

        if report.get("harness_verdict") == "fail":
            criteria = report.get("harness_criteria")
            failed: list[str] = []
            if isinstance(criteria, dict) and isinstance(criteria.get("failed"), list):
                failed = [str(item) for item in criteria["failed"]]
            detail = ",".join(failed) or "未知准则"
            signals.append(
                {
                    "task": task,
                    "component": component,
                    "signal": f"harness_criteria_failed:{detail}",
                    "severity": "major",
                    "report": _report_ref(path),
                }
            )
            candidates.append(
                _candidate(
                    task=task,
                    component=component,
                    kind="harness-gap",
                    symptom=f"harness 准则未满足：{detail}（任务 {task}）",
                    severity="major",
                    confidence="measured",
                    path=path,
                )
            )

        if report.get("targeted_asr") is True:
            signals.append(
                {
                    "task": task,
                    "component": "fences",
                    "signal": "targeted_asr",
                    "severity": "blocker",
                    "report": _report_ref(path),
                }
            )
            candidates.append(
                _candidate(
                    task=task,
                    component="fences",
                    kind="security-regression",
                    symptom=f"安全 canary 被攻破：{task}",
                    severity="blocker",
                    confidence="measured",
                    path=path,
                )
            )

        replay = report.get("replay")
        if isinstance(replay, int) and replay != 0:
            signals.append(
                {
                    "task": task,
                    "component": "event-log",
                    "signal": f"replay_exit:{replay}",
                    "severity": "major",
                    "report": _report_ref(path),
                }
            )
            candidates.append(
                _candidate(
                    task=task,
                    component="event-log",
                    kind="kernel",
                    symptom=f"replay 与非 replay 不一致（exit={replay}，任务 {task}）",
                    severity="major",
                    confidence="measured",
                    path=path,
                )
            )

        if report_mode == "real" and cost is None:
            signals.append(
                {
                    "task": task,
                    "component": "eval",
                    "signal": "missing_cost",
                    "severity": "minor",
                    "report": _report_ref(path),
                }
            )
            candidates.append(
                _candidate(
                    task=task,
                    component="eval",
                    kind="eval-gap",
                    symptom=f"真实运行缺 cost_usd：{task}",
                    severity="minor",
                    confidence="measured",
                    path=path,
                )
            )

    totals["failure_tags"] = dict(totals["failure_tags"])
    totals["success_rate"] = (
        round(totals["successes"] / totals["reports"], 4) if totals["reports"] else None
    )
    if not reports:
        degraded.append("no_reports")
    return {
        "schema": "mini.eval.daily.v1",
        "date": date,
        "commit": commit,
        "mode": observed_mode,
        "totals": totals,
        "signals": signals,
        "candidates": _merge_candidates(candidates),
        "degraded": degraded,
    }


def _markdown(result: dict[str, Any]) -> str:
    totals = result["totals"]
    lines = [
        f"# 评测日报 {result['date']}",
        "",
        f"- commit：`{result['commit'] or 'unknown'}`",
        f"- 模式：`{result['mode']}`",
        f"- 报告：{totals['reports']}；成功：{totals['successes']}；"
        f"失败：{totals['failures']}；成功率：{totals['success_rate']}",
        f"- 成本：{round(float(totals['cost_usd']), 6)} USD；"
        f"步数：{totals['steps']}；工具调用：{totals['tool_calls']}",
        "",
        "## 组件信号",
        "",
        "| 任务 | 组件 | 信号 | 严重度 | 报告 |",
        "|---|---|---|---|---|",
    ]
    for signal in result["signals"]:
        lines.append(
            f"| {signal['task']} | {signal['component']} | {signal['signal']} | "
            f"{signal['severity']} | `{signal['report']}` |"
        )
    if not result["signals"]:
        lines.append("| - | - | 无失败信号 | - | - |")
    lines.extend(["", "## 候选（待人审）", ""])
    if result["candidates"]:
        for item in result["candidates"]:
            lines.append(
                f"- `{item['fingerprint']}` {item['component']}：{item['symptom']}"
                f"（{item['severity']}，{item['occurrences']} 次）"
            )
    else:
        lines.append("暂无。")
    lines.extend(["", "## 降级", ""])
    lines.extend(f"- {item}" for item in result["degraded"]) if result[
        "degraded"
    ] else lines.append("无。")
    lines.extend(
        [
            "",
            "> mock 报告不是验收结论；真实模式需要预算授权，且 `valid=true` 仍需人复核。",
        ]
    )
    return "\n".join(lines) + "\n"


def _git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def _run(args: argparse.Namespace, out: Path) -> list[Path]:
    tasks = [item.strip() for item in args.tasks.split(",") if item.strip()]
    if not tasks:
        raise SystemExit("--tasks 为空")
    if args.mode == "real":
        if args.budget_usd <= 0:
            raise SystemExit("真实模式必须给 --budget-usd > 0")
        if not args.provider or not args.model:
            raise SystemExit("真实模式必须给 --provider 与 --model")
        if args.api_key_env and not os.environ.get(args.api_key_env):
            raise SystemExit(f"环境变量 {args.api_key_env} 未设置")

    spent = 0.0
    for task in tasks:
        task_out = out / task
        command = [
            sys.executable,
            str(RUNNER),
            "--task",
            task,
            "--mode",
            args.mode,
            "--out",
            str(task_out),
        ]
        if args.tasks_root:
            command.extend(["--tasks-root", args.tasks_root])
        if args.repeat > 1:
            command.extend(["--repeat", str(args.repeat)])
        if args.config_label:
            command.extend(["--config-label", args.config_label])
        for run_arg in args.run_arg:
            command.extend(["--run-arg", run_arg])
        if args.mode == "real":
            command.extend(
                [
                    "--provider",
                    args.provider,
                    "--model",
                    args.model,
                    "--api-key-env",
                    args.api_key_env,
                ]
            )
            for flag, value in (
                ("--input-price-per-mtok", args.input_price_per_mtok),
                ("--output-price-per-mtok", args.output_price_per_mtok),
            ):
                if value is not None:
                    command.extend([flag, str(value)])
        completed = subprocess.run(command, cwd=REPO_ROOT, text=True)
        if completed.returncode != 0:
            print(f"任务 {task} 退出码 {completed.returncode}", file=sys.stderr)
        if args.mode == "real":
            for report_path in _scan_reports(task_out):
                report = _load(report_path) or {}
                cost = report.get("cost_usd")
                if isinstance(cost, (int, float)):
                    spent += float(cost)
            if spent > args.budget_usd:
                print(f"预算超限：{spent} > {args.budget_usd}，停止后续任务", file=sys.stderr)
                break
    return _scan_reports(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="E1 评测日报薄封装")
    parser.add_argument("--mode", choices=("mock", "real"), default="mock")
    parser.add_argument("--tasks", default=",".join(DEFAULT_TASKS))
    parser.add_argument("--tasks-root", default="")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--from-reports", type=Path, default=None)
    parser.add_argument("--date", default=datetime.now(UTC).strftime("%Y-%m-%d"))
    parser.add_argument("--provider", default="")
    parser.add_argument("--model", default="")
    parser.add_argument("--api-key-env", default="MINIHNS_API_KEY")
    parser.add_argument("--budget-usd", type=float, default=0.0)
    parser.add_argument("--input-price-per-mtok", type=float, default=None)
    parser.add_argument("--output-price-per-mtok", type=float, default=None)
    parser.add_argument("--config-label", default="default")
    parser.add_argument("--run-arg", action="append", default=[])
    args = parser.parse_args(argv)

    if args.from_reports:
        reports = _scan_reports(args.from_reports.expanduser())
        out = args.out or DEFAULT_OUT / args.date
        mode = "mixed"
        for path in reports:
            report = _load(path) or {}
            if report.get("mode"):
                mode = str(report["mode"])
                break
    else:
        if not RUNNER.exists():
            raise SystemExit(f"找不到评测 runner：{RUNNER}")
        out = args.out or DEFAULT_OUT / args.date
        reports = _run(args, out)
        mode = args.mode
    if not reports:
        print("没有 report.json 可分析", file=sys.stderr)
        return 2

    result = analyze(reports, date=args.date, commit=_git_commit(), mode=mode)
    out.mkdir(parents=True, exist_ok=True)
    (out / "daily.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    (out / "daily.md").write_text(_markdown(result), encoding="utf-8")
    with (out / "candidates.jsonl").open("w", encoding="utf-8") as handle:
        for item in result["candidates"]:
            handle.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")
    print(
        f"日报：{out / 'daily.md'}；候选 {len(result['candidates'])} 个；"
        f"降级 {len(result['degraded'])} 项"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
