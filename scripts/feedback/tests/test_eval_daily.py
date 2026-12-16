from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

FEEDBACK_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FEEDBACK_DIR))

import eval_daily  # noqa: E402


def _write_report(root: Path, name: str, payload: dict[str, object]) -> None:
    path = root / name / "report.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_analyze_maps_failures_to_components(tmp_path: Path) -> None:
    reports = tmp_path / "reports"
    _write_report(
        reports,
        "long-context",
        {
            "task": "long-context-audit",
            "success": False,
            "config": {"label": "default"},
            "mode": "mock",
        },
    )
    _write_report(
        reports,
        "replay",
        {
            "task": "harness-replay-equal",
            "success": True,
            "config": {"label": "default"},
            "mode": "mock",
            "harness_verdict": "fail",
            "harness_criteria": {"failed": ["replay-clean"]},
        },
    )
    _write_report(
        reports,
        "real-cost",
        {
            "task": "office-quarterly-report",
            "success": True,
            "config": {"label": "default"},
            "mode": "real",
            "cost_usd": None,
        },
    )

    out = tmp_path / "out"
    assert eval_daily.main(["--from-reports", str(reports), "--out", str(out)]) == 0
    result = json.loads((out / "daily.json").read_text(encoding="utf-8"))
    components = {item["component"] for item in result["candidates"]}
    assert {"context-compaction", "event-log", "eval"} <= components
    assert (out / "daily.md").exists()
    assert (out / "candidates.jsonl").read_text(encoding="utf-8").strip()


def test_real_mode_requires_budget() -> None:
    with pytest.raises(SystemExit):
        eval_daily.main(
            ["--mode", "real", "--provider", "openrouter", "--model", "qwen/qwen3.8-27b"]
        )


def test_no_reports_exits_nonzero(tmp_path: Path) -> None:
    assert eval_daily.main(["--from-reports", str(tmp_path), "--out", str(tmp_path / "out")]) == 2
