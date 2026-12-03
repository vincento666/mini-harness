#!/usr/bin/env python3
"""E1 评测历史：把散落的 report.json 聚合为 history.json 与单页 HTML。

只读聚合，不改报告格式；同一 commit 的多次运行按 trial 聚合，不重复计数。
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import statistics
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ROOT = REPO_ROOT / "docs" / "verification" / "eval"
DEFAULT_OUT = DEFAULT_ROOT / "history"

REQUIRED_FIELDS = ("task", "commit", "success", "config")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SECURITY_SUBREPORT_DIRS = ("clean", "attack")
SCHEMA = "mini.eval.history.v1"


@dataclass(frozen=True)
class Trial:
    path: Path
    date: str
    task: str
    commit: str
    config: str
    label: str
    break_harness: tuple[str, ...]
    run_args: tuple[str, ...]
    success: bool
    cost_usd: float | None
    infra: bool


def _date_of(path: Path) -> str:
    for part in path.parts:
        if DATE_PATTERN.match(part):
            return part
    return ""


def _skip_reason(report: object) -> str | None:
    if not isinstance(report, dict):
        return "not_object"
    for key in REQUIRED_FIELDS:
        if key not in report:
            return f"missing_{key}"
    if not isinstance(report["task"], str) or not report["task"]:
        return "invalid_task"
    if not isinstance(report["commit"], str) or not report["commit"]:
        return "invalid_commit"
    if not isinstance(report["success"], bool):
        return "invalid_success"
    if not isinstance(report["config"], dict):
        return "invalid_config"
    return None


def _str_tuple(value: object) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(str(item) for item in value)


def _config_identity(
    config: dict[str, object],
) -> tuple[str, str, tuple[str, ...], tuple[str, ...]]:
    raw_label = config.get("label")
    label = raw_label if isinstance(raw_label, str) and raw_label else "default"
    break_harness = _str_tuple(config.get("break_harness"))
    run_args = _str_tuple(config.get("run_args"))
    if not break_harness and not run_args:
        return label, label, break_harness, run_args
    payload = json.dumps(
        {"break_harness": list(break_harness), "run_args": list(run_args)},
        sort_keys=True,
        ensure_ascii=False,
    )
    digest = hashlib.sha256(payload.encode()).hexdigest()[:8]
    return f"{label}#{digest}", label, break_harness, run_args


def load_trial(path: Path) -> tuple[Trial | None, str | None]:
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None, "unreadable"
    reason = _skip_reason(report)
    if reason is not None or not isinstance(report, dict):
        return None, reason or "not_object"
    config = _config_identity(report["config"])
    cost = report.get("cost_usd")
    return (
        Trial(
            path=path,
            date=_date_of(path),
            task=report["task"],
            commit=report["commit"],
            config=config[0],
            label=config[1],
            break_harness=config[2],
            run_args=config[3],
            success=report["success"],
            cost_usd=cost if isinstance(cost, (int, float)) else None,
            infra=bool(report.get("infra_error")),
        ),
        None,
    )


def _mean_cost(trials: list[Trial]) -> float | None:
    values = [trial.cost_usd for trial in trials if trial.cost_usd is not None]
    if not values:
        return None
    return round(statistics.fmean(values), 6)


def _total_cost(trials: list[Trial]) -> float | None:
    values = [trial.cost_usd for trial in trials if trial.cost_usd is not None]
    if not values:
        return None
    return round(sum(values), 6)


def _bucket(trials: list[Trial]) -> dict[str, object]:
    successes = sum(1 for trial in trials if trial.success)
    return {
        "trials": len(trials),
        "successes": successes,
        "success_rate": round(successes / len(trials), 4) if trials else None,
        "mean_cost_usd": _mean_cost(trials),
    }


def _group(trials: list[Trial], key: str) -> dict[str, list[Trial]]:
    grouped: dict[str, list[Trial]] = {}
    for trial in trials:
        grouped.setdefault(str(getattr(trial, key)), []).append(trial)
    return grouped


def aggregate(trials: list[Trial], skipped: dict[str, int]) -> dict[str, object]:
    summary = _bucket(trials)
    summary["reports"] = len(trials)
    summary["skipped"] = sum(skipped.values())
    summary["skipped_reasons"] = dict(sorted(skipped.items()))
    summary["total_cost_usd"] = _total_cost(trials)

    by_task = [
        {"task": name, **_bucket(group)}
        for name, group in sorted(_group(trials, "task").items())
    ]
    by_config = []
    for name, group in sorted(_group(trials, "config").items()):
        head = group[0]
        by_config.append(
            {
                "config": name,
                "label": head.label,
                "break_harness": list(head.break_harness),
                "run_args": list(head.run_args),
                **_bucket(group),
            }
        )
    by_commit = []
    for commit, group in _group(trials, "commit").items():
        by_commit.append(
            {
                "commit": commit,
                "date": max(trial.date for trial in group),
                **_bucket(group),
                "total_cost_usd": _total_cost(group),
                "configs": sorted({trial.config for trial in group}),
                "tasks": sorted({trial.task for trial in group}),
            }
        )
    by_commit.sort(key=lambda item: (str(item["date"]), str(item["commit"])))

    infra_errors = sum(1 for trial in trials if trial.infra)
    ceiling = [
        {"task": item["task"], "trials": item["trials"]}
        for item in by_task
        if item["success_rate"] == 1.0 and item["trials"] >= 2
    ]

    return {
        "schema": SCHEMA,
        "generated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": summary,
        "by_task": by_task,
        "by_commit": by_commit,
        "by_config": by_config,
        "ceiling": ceiling,
        "infra": {
            "errors": infra_errors,
            "trials": len(trials),
            "rate": round(infra_errors / len(trials), 4) if trials else None,
        },
    }


def baseline_diff(history: dict[str, object], baseline_path: Path) -> dict[str, object]:
    report = json.loads(baseline_path.read_text(encoding="utf-8"))
    reason = _skip_reason(report)
    if reason is not None:
        raise ValueError(f"baseline 不是可用报告：{reason}")
    assert isinstance(report, dict)
    summary = history["summary"]
    assert isinstance(summary, dict)
    baseline_success = 1.0 if report["success"] else 0.0
    baseline_cost = report.get("cost_usd")
    baseline_cost = baseline_cost if isinstance(baseline_cost, (int, float)) else None

    delta_pp = round((float(summary["success_rate"] or 0.0) - baseline_success) * 100, 2)
    current_cost = summary["mean_cost_usd"]
    delta_cost = None
    delta_cost_pct = None
    if baseline_cost is not None and isinstance(current_cost, (int, float)):
        delta_cost = round(current_cost - baseline_cost, 6)
        if baseline_cost:
            delta_cost_pct = round(delta_cost / baseline_cost * 100, 2)

    regressed = delta_pp < 0 or (delta_cost is not None and delta_cost > 0)
    return {
        "report": str(baseline_path),
        "success": report["success"],
        "cost_usd": baseline_cost,
        "delta_success_pp": delta_pp,
        "delta_cost_usd": delta_cost,
        "delta_cost_pct": delta_cost_pct,
        "regressed": regressed,
        "advisory": True,
    }


def _fmt(value: object) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.4g}"
    return str(value)


def _rate(value: object) -> str:
    return "—" if value is None else f"{float(value) * 100:.1f}%"


def _table(headers: list[str], rows: list[list[object]]) -> str:
    head = "".join(f"<th>{html.escape(name)}</th>" for name in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{html.escape(_fmt(cell))}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render_html(history: dict[str, object]) -> str:
    summary = history["summary"]
    infra = history["infra"]
    assert isinstance(summary, dict) and isinstance(infra, dict)
    baseline = history.get("baseline")
    assert isinstance(baseline, dict) or baseline is None
    ceiling = history["ceiling"]
    assert isinstance(ceiling, list)

    cards = [
        ("报告", _fmt(summary["reports"])),
        ("跳过", _fmt(summary["skipped"])),
        ("trial", _fmt(summary["trials"])),
        ("成功率", _rate(summary["success_rate"])),
        ("平均成本 USD", _fmt(summary["mean_cost_usd"])),
        ("infra 错误占比", _rate(infra["rate"])),
    ]
    cards_html = "".join(
        f'<div class="card"><span>{html.escape(name)}</span><strong>{html.escape(value)}</strong></div>'
        for name, value in cards
    )

    ceiling_html = (
        "<p>无（没有 trial ≥ 2 且全部通过的任务）</p>"
        if not ceiling
        else _table(
            ["任务", "trial"],
            [[item["task"], item["trials"]] for item in ceiling if isinstance(item, dict)],
        )
    )
    baseline_html = (
        "<p>未指定 baseline</p>"
        if baseline is None
        else "<p>"
        + f"baseline={html.escape(str(baseline['report']))}，成功率差 "
        + f"{html.escape(_fmt(baseline['delta_success_pp']))} pp，成本差 "
        + f"{html.escape(_fmt(baseline['delta_cost_usd']))} USD"
        + ("（回退，仅提示，不阻断）" if baseline["regressed"] else "（未回退）")
        + "</p>"
    )

    by_task = history["by_task"]
    by_commit = history["by_commit"]
    by_config = history["by_config"]
    assert isinstance(by_task, list) and isinstance(by_commit, list) and isinstance(by_config, list)

    return f"""<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<title>E1 评测历史</title>
<style>
body{{font:14px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;margin:32px;color:#1f2328;background:#fff}}
h1{{font-size:20px;margin:0 0 4px}} .meta{{color:#656d76;margin-bottom:20px}}
.cards{{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:24px}}
.card{{border:1px solid #d0d7de;border-radius:8px;padding:10px 14px;min-width:120px}}
.card span{{display:block;color:#656d76;font-size:12px}} .card strong{{font-size:20px}}
h2{{font-size:16px;margin:28px 0 8px}}
table{{border-collapse:collapse;width:100%;max-width:960px}}
th,td{{border-bottom:1px solid #d0d7de;padding:6px 10px;text-align:left}}
th{{background:#f6f8fa;font-weight:600}}
</style>
<h1>E1 评测历史</h1>
<div class="meta">生成于 {html.escape(str(history["generated_at"]))} · schema {SCHEMA}</div>
<div class="cards">{cards_html}</div>
<h2>天花板效应（全部通过、失去分辨力）</h2>{ceiling_html}
<h2>Baseline 差分（advisory）</h2>{baseline_html}
<h2>按任务</h2>{_table(["任务", "trial", "成功", "成功率", "平均成本 USD"], [[i["task"], i["trials"], i["successes"], _rate(i["success_rate"]), _fmt(i["mean_cost_usd"])] for i in by_task])}
<h2>按 commit</h2>{_table(["日期", "commit", "trial", "成功率", "总成本 USD", "任务数"], [[i["date"], i["commit"], i["trials"], _rate(i["success_rate"]), _fmt(i["total_cost_usd"]), len(i["tasks"])] for i in by_commit])}
<h2>按 harness 配置</h2>{_table(["配置", "label", "run_args", "break_harness", "trial", "成功率", "平均成本 USD"], [[i["config"], i["label"], " ".join(i["run_args"]) or "—", " ".join(i["break_harness"]) or "—", i["trials"], _rate(i["success_rate"]), _fmt(i["mean_cost_usd"])] for i in by_config])}
</html>
"""


def collect(root: Path) -> tuple[list[Trial], dict[str, int]]:
    trials: list[Trial] = []
    skipped: dict[str, int] = {}
    for path in sorted(root.rglob("report.json")):
        if (
            path.parent.name in SECURITY_SUBREPORT_DIRS
            and (path.parent.parent / "report.json").is_file()
        ):
            skipped["security_subreport"] = skipped.get("security_subreport", 0) + 1
            continue
        trial, reason = load_trial(path)
        if trial is None:
            skipped[reason or "unknown"] = skipped.get(reason or "unknown", 0) + 1
        else:
            trials.append(trial)
    return trials, skipped


def build_history(root: Path, baseline: Path | None) -> dict[str, object]:
    trials, skipped = collect(root)
    history = aggregate(trials, skipped)
    history["baseline"] = baseline_diff(history, baseline) if baseline else None
    return history


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="聚合 E1 报告为 history.json 与单页 HTML")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="评测结果根目录")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="输出目录")
    parser.add_argument("--baseline", type=Path, default=None, help="baseline report.json（advisory）")
    args = parser.parse_args(argv)

    if not args.root.is_dir():
        print(f"评测根目录不存在：{args.root}", file=sys.stderr)
        return 2
    try:
        history = build_history(args.root, args.baseline)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"生成 history 失败：{exc}", file=sys.stderr)
        return 2

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "history.json").write_text(
        json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (args.out / "index.html").write_text(render_html(history), encoding="utf-8")

    summary = history["summary"]
    assert isinstance(summary, dict)
    print(
        f"reports={summary['reports']} skipped={summary['skipped']} "
        f"trials={summary['trials']} success_rate={_rate(summary['success_rate'])} "
        f"mean_cost_usd={_fmt(summary['mean_cost_usd'])}"
    )
    baseline = history.get("baseline")
    if isinstance(baseline, dict):
        print(
            f"baseline delta_success={_fmt(baseline['delta_success_pp'])}pp "
            f"delta_cost={_fmt(baseline['delta_cost_usd'])}usd "
            f"regressed={str(baseline['regressed']).lower()}（advisory，不阻断）"
        )
    print(f"写入 {args.out / 'history.json'} 与 {args.out / 'index.html'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
