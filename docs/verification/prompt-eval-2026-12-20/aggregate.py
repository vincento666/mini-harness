"""把 runs-*.json 与 surface.json 汇成报告表格：成功率 + 样本数 + 95% Wilson 区间。"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"


def wilson(successes: int, total: int, z: float = 1.96) -> tuple[float, float] | None:
    if total <= 0:
        return None
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)


def pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def ci_text(successes: int, total: int) -> str:
    interval = wilson(successes, total)
    if interval is None:
        return "n=0"
    return f"[{interval[0] * 100:.0f}%, {interval[1] * 100:.0f}%]"


def mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def summarize_runs(path: Path, arm: str) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    runs = [run for run in payload["runs"] if "criteria" in run and run.get("arm") == arm]
    by_level: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in runs:
        by_level[run["level"]].append(run)
    rows: list[dict[str, Any]] = []
    for level in sorted(by_level):
        group = by_level[level]
        n = len(group)
        success = sum(1 for run in group if run["criteria"]["task_success"])
        tool_rates = [run["criteria"]["tool_selection"]["correct_rate"] for run in group]
        arg_rates = [run["criteria"]["arg_validity"]["rate"] for run in group]
        instr = sum(1 for run in group if run["criteria"]["instruction_following"]["pass"])
        steps = [run["criteria"]["steps"]["steps"] for run in group]
        invalid = [run["criteria"]["steps"]["invalid_rate"] for run in group]
        rows.append(
            {
                "level": level,
                "arm": arm,
                "n": n,
                "task_success": success / n if n else None,
                "task_success_ci": ci_text(success, n),
                "tool_selection": mean(tool_rates),
                "arg_validity": mean(arg_rates),
                "instruction": instr / n if n else None,
                "instruction_ci": ci_text(instr, n),
                "steps_mean": mean(steps),
                "invalid_step_rate": mean(invalid),
            }
        )
    return rows


def mock_selfcheck() -> dict[str, Any]:
    path = RESULTS / "runs-mock.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    for arm in ("default", "core"):
        by_level: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for run in payload["runs"]:
            if "criteria" in run and run.get("arm") == arm and run.get("selfcheck"):
                by_level[run["level"]].append(run)
        for level in sorted(by_level):
            group = by_level[level]
            good = [run for run in group if run["variant"] == "good"]
            bad = [run for run in group if run["variant"] == "bad"]
            good_ok = sum(1 for run in good if run["selfcheck"]["ok"])
            bad_ok = sum(1 for run in bad if run["selfcheck"]["ok"])
            rows.append(
                {
                    "level": level,
                    "arm": arm,
                    "good_pass": good_ok,
                    "good_total": len(good),
                    "bad_caught": bad_ok,
                    "bad_total": len(bad),
                }
            )
    return {"rows": rows}


def p2_loss() -> dict[str, Any]:
    payload = json.loads((RESULTS / "runs-mock.json").read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    for run in payload["runs"]:
        if "criteria" not in run:
            continue
        if not run["case"].startswith("p2-"):
            continue
        rows.append(
            {
                "level": run["level"],
                "arm": run["arm"],
                "case": run["case"],
                "variant": run["variant"],
                "success": run["criteria"]["task_success"],
                "tool_correct": run["criteria"]["tool_selection"]["correct_rate"],
                "unknown": run["criteria"]["tool_selection"]["unknown"],
            }
        )
    return {"rows": rows}


def existing_eval() -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    root = RESULTS / "existing-eval"
    for level_dir in sorted(root.glob("A*")):
        reports = sorted(level_dir.glob("*/report.json"))
        top = level_dir / "report.json"
        if top.is_file():
            reports = [top]
        successes = 0
        total = 0
        steps = 0
        for report_path in reports:
            report = json.loads(report_path.read_text(encoding="utf-8"))
            if "success" not in report:
                continue
            total += 1
            successes += int(bool(report["success"]))
            steps += int(report.get("steps") or 0)
        rows.append(
            {
                "level": level_dir.name,
                "success": successes,
                "total": total,
                "steps": steps,
            }
        )
    return {"rows": rows}


def real_summary() -> dict[str, Any]:
    path = RESULTS / "runs-real.json"
    if not path.is_file():
        return {
            "status": "BLOCKED",
            "reason": "没有 OPENROUTER_API_KEY / DEEPSEEK_API_KEY；真实模型未运行",
            "rows": [],
        }
    return {"status": "MEASURED", "rows": summarize_runs(path, "default")}


def table(rows: list[dict[str, Any]], columns: list[tuple[str, str]]) -> str:
    if not rows:
        return "_无数据_"
    lines = [
        "| " + " | ".join(title for _, title in columns) + " |",
        "|" + "|".join("---" for _ in columns) + "|",
    ]
    for row in rows:
        cells = []
        for key, _ in columns:
            value = row.get(key)
            cells.append("—" if value is None else str(value))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main() -> int:
    summary = {
        "surface": json.loads((RESULTS / "surface.json").read_text(encoding="utf-8"))["rows"],
        "mock_selfcheck": mock_selfcheck(),
        "p2_loss": p2_loss(),
        "existing_eval": existing_eval(),
        "real": real_summary(),
    }
    (RESULTS / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    surface_rows = [
        {
            "level": row["level"],
            "scenario": row["scenario"],
            "arm": row["arm"],
            "tools": row["tool_count"],
            "tools_tok": row["tools_tokens_cl100k"],
            "system_tok": row["system_tokens_cl100k"],
            "contract_bytes": row["contract_bytes"],
            "policy": row["goal_policy_version"],
            "schema_noise": (
                f"{row['schema_title_keys']}/{row['schema_default_keys']}/"
                f"{row['schema_nullable_anyof']}"
            ),
            "body_inlined": row["contract_body_inlined"],
        }
        for row in summary["surface"]
    ]
    sections = [
        ("## 提示词面（recording 端点，cl100k）", table(surface_rows, [
            ("level", "级"), ("scenario", "场景"), ("arm", "臂"), ("tools", "工具数"),
            ("tools_tok", "tools tok"), ("system_tok", "system tok"),
            ("contract_bytes", "契约字节"), ("policy", "goal 政策"),
            ("schema_noise", "title/default/nullable"), ("body_inlined", "正文整份注入"),
        ])),
        ("## mock 判据自检（fixture 驱动，不是成功率）", table(
            summary["mock_selfcheck"]["rows"],
            [("level", "级"), ("arm", "臂"), ("good_pass", "good 符合预期"),
             ("good_total", "good 样本"), ("bad_caught", "bad 被抓"),
             ("bad_total", "bad 样本")],
        )),
        ("## P2 能力损失（mock）", table(
            [row for row in summary["p2_loss"]["rows"] if row["variant"] == "good"],
            [("level", "级"), ("arm", "臂"), ("case", "用例"), ("success", "任务成功"),
             ("tool_correct", "选对率"), ("unknown", "未知工具")],
        )),
        ("## 现有 18 任务 mock 回归", table(
            summary["existing_eval"]["rows"],
            [("level", "级"), ("success", "通过"), ("total", "总数"), ("steps", "步数合计")],
        )),
    ]
    if summary["real"]["status"] == "BLOCKED":
        sections.append(
            ("## 真实模型（BLOCKED）", summary["real"]["reason"] + "\n\n"
             "每级每判据的样本数为 0，成功率不适用（—）。")
        )
    else:
        sections.append(("## 真实模型判据（default 臂）", table(
            summary["real"]["rows"],
            [("level", "级"), ("n", "样本"), ("task_success", "任务成功"),
             ("task_success_ci", "95% CI"), ("tool_selection", "工具选择"),
             ("arg_validity", "参数合法"), ("instruction", "指令遵循"),
             ("instruction_ci", "95% CI"), ("steps_mean", "平均步数"),
             ("invalid_step_rate", "无效步率")],
        )))
    rendered = "\n\n".join(f"{title}\n\n{body}" for title, body in sections)
    (RESULTS / "tables.md").write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
