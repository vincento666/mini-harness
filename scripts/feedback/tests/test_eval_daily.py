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


def test_real_mode_requires_budget_and_weekly_slot() -> None:
    with pytest.raises(SystemExit):
        eval_daily.main(
            ["--mode", "real", "--provider", "openrouter", "--model", "qwen/qwen3.8-27b"]
        )
    with pytest.raises(SystemExit, match="weekly-slot"):
        eval_daily.main(
            [
                "--mode",
                "real",
                "--provider",
                "openrouter",
                "--model",
                "qwen/qwen3.8-27b",
                "--budget-usd",
                "1",
            ]
        )


def test_budget_ledger_tracks_week_and_daily_trials(tmp_path: Path) -> None:
    from datetime import UTC, datetime

    path = tmp_path / "budget.json"
    day = datetime(2026, 12, 16, tzinfo=UTC)
    assert eval_daily._budget_snapshot(path, day, 10.0) == (10.0, 0)
    eval_daily._record_budget(path, day, 4.5, 3)
    assert eval_daily._budget_snapshot(path, day, 10.0) == (5.5, 3)


def test_policy_values_are_pinned() -> None:
    policy = eval_daily.POLICY
    assert policy["budget"]["weekly_usd"] == 10.0
    assert policy["budget"]["hard_stop"] is True
    assert policy["quota"]["daily_real_trials"] == 30
    assert policy["quota"]["max_repeat"] == 3
    assert policy["frequency"]["mock"] == "daily"
    assert policy["frequency"]["real"] == "weekly"
    assert policy["issue_triage"]["auto_labels"] == ["component/*", "route/*"]
    assert policy["sources"]["hf"] == "mirror"
    assert policy["ledger"]["path"] == "docs/feedback/ledger.jsonl"


def test_quality_metrics_and_ledger_append(tmp_path: Path) -> None:
    reports = tmp_path / "reports"
    _write_report(
        reports,
        "run-1",
        {
            "task": "harness-replay-equal",
            "success": True,
            "config": {"label": "default"},
            "mode": "mock",
        },
    )
    _write_report(
        reports,
        "run-2",
        {
            "task": "harness-replay-equal",
            "success": False,
            "config": {"label": "default"},
            "mode": "mock",
        },
    )
    (reports / "validation.json").write_text(
        json.dumps(
            {
                "tasks": {
                    "harness-replay-equal": {
                        "oracle_exit": 1,
                        "null_exit": 0,
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    ledger = tmp_path / "ledger.jsonl"
    out = tmp_path / "out"
    args = [
        "--from-reports",
        str(reports),
        "--out",
        str(out),
        "--append-ledger",
        "--ledger",
        str(ledger),
    ]
    assert eval_daily.main(args) == 0
    result = json.loads((out / "daily.json").read_text(encoding="utf-8"))
    assert result["quality"]["flaky_rate"]["value"] == 1.0
    assert result["quality"]["discriminative_power"]["value"] == 0.0
    assert result["quality"]["coverage_gap"]["value"] is not None
    quality_candidates = [
        item for item in result["candidates"] if item["candidate_kind"] == "eval-quality"
    ]
    assert quality_candidates
    records = [
        json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    assert records
    assert all(record["kind"] == "report" for record in records)
    assert all(record["tags"] and "eval-quality" in record["tags"] for record in records)

    before = len(records)
    assert eval_daily.main(args) == 0
    after = len(ledger.read_text(encoding="utf-8").splitlines())
    assert after == before


def test_no_reports_exits_nonzero(tmp_path: Path) -> None:
    assert eval_daily.main(["--from-reports", str(tmp_path), "--out", str(tmp_path / "out")]) == 2
