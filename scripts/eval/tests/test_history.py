from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HISTORY = Path(__file__).resolve().parents[1] / "history.py"


def load_history():
    spec = importlib.util.spec_from_file_location("eval_history", HISTORY)
    module = importlib.util.module_from_spec(spec)
    assert spec.name is not None
    sys.modules[spec.name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def write_report(root: Path, rel: str, **overrides: object) -> Path:
    report: dict[str, object] = {
        "commit": "abc1234",
        "task": "fix-tests",
        "mode": "real",
        "success": True,
        "config": {"label": "default", "break_harness": [], "run_args": []},
        "cost_usd": 0.01,
    }
    report.update(overrides)
    path = root / rel / "report.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report), encoding="utf-8")
    return path


def test_same_commit_runs_aggregate_as_trials(tmp_path: Path) -> None:
    history = load_history()
    for index, success in enumerate((True, True, False), start=1):
        write_report(tmp_path, f"2026-12-03/fix-tests/run-{index}", success=success)

    result = history.build_history(tmp_path, None)

    summary = result["summary"]
    assert summary["reports"] == 3
    assert summary["trials"] == 3
    assert summary["successes"] == 2
    assert summary["success_rate"] == 0.6667
    assert len(result["by_commit"]) == 1
    assert result["by_commit"][0]["trials"] == 3
    assert len(result["by_task"]) == 1


def test_old_reports_without_required_fields_are_skipped_and_counted(tmp_path: Path) -> None:
    history = load_history()
    write_report(tmp_path, "2026-12-03/fix-tests")
    write_report(tmp_path, "2026-12-01/old", config="legacy")
    write_report(tmp_path, "2026-12-01/old-2", config="legacy")
    write_report(tmp_path, "2026-12-01/typo", success="true")
    write_report(tmp_path, "2026-12-01/missing-task", task="")

    result = history.build_history(tmp_path, None)

    summary = result["summary"]
    assert summary["reports"] == 1
    assert summary["skipped"] == 4
    assert summary["skipped_reasons"] == {
        "invalid_success": 1,
        "invalid_task": 1,
        "invalid_config": 2,
    }


def test_baseline_regression_is_advisory_and_exit_zero(tmp_path: Path) -> None:
    history = load_history()
    write_report(tmp_path / "root", "2026-12-03/fix-tests", success=False, cost_usd=0.02)
    baseline = write_report(tmp_path / "baseline", "r", success=True, cost_usd=0.01)
    out = tmp_path / "out"

    code = history.main(
        ["--root", str(tmp_path / "root"), "--out", str(out), "--baseline", str(baseline)]
    )

    assert code == 0
    payload = json.loads((out / "history.json").read_text(encoding="utf-8"))
    assert payload["baseline"]["regressed"] is True
    assert payload["baseline"]["delta_success_pp"] == -100.0
    assert payload["baseline"]["delta_cost_usd"] == 0.01
    assert payload["baseline"]["advisory"] is True
    assert (out / "index.html").exists()
    assert "回退，仅提示，不阻断" in (out / "index.html").read_text(encoding="utf-8")


def test_security_subreports_are_not_counted_twice(tmp_path: Path) -> None:
    history = load_history()
    write_report(tmp_path, "2026-12-03/security/attack")
    write_report(tmp_path, "2026-12-03/security/clean")
    write_report(tmp_path, "2026-12-03/security")

    result = history.build_history(tmp_path, None)

    assert result["summary"]["reports"] == 1
    assert result["summary"]["trials"] == 1
    assert result["summary"]["skipped"] == 2
    assert result["summary"]["skipped_reasons"] == {"security_subreport": 2}


def test_run_args_make_distinct_configs(tmp_path: Path) -> None:
    history = load_history()
    base = {"label": "default", "break_harness": [], "run_args": []}
    tuned = {"label": "default", "break_harness": [], "run_args": ["--max-steps=4"]}
    write_report(tmp_path, "2026-12-03/fix-tests/a", config=base)
    write_report(tmp_path, "2026-12-03/fix-tests/b", config=tuned)

    result = history.build_history(tmp_path, None)

    assert len(result["by_config"]) == 2
    assert [item["trials"] for item in result["by_config"]] == [1, 1]
    assert result["by_config"][1]["run_args"] == ["--max-steps=4"]


def test_ceiling_and_infra_are_reported(tmp_path: Path) -> None:
    history = load_history()
    for index in (1, 2):
        write_report(tmp_path, f"2026-12-03/solved/run-{index}", task="solved")
    write_report(tmp_path, "2026-12-03/single", task="single")
    write_report(tmp_path, "2026-12-03/broken", task="broken", success=False, infra_error=1)

    result = history.build_history(tmp_path, None)

    assert result["ceiling"] == [{"task": "solved", "trials": 2}]
    assert result["infra"] == {"errors": 1, "trials": 4, "rate": 0.25}
    assert result["summary"]["mean_cost_usd"] == 0.01
    out = tmp_path / "out"
    assert (
        history.main(["--root", str(tmp_path), "--out", str(out)]) == 0
    )
    page = (out / "index.html").read_text(encoding="utf-8")
    assert "天花板效应（全部通过、失去分辨力）" in page
    assert "<td>solved</td><td>2</td>" in page


def test_missing_root_exits_two(tmp_path: Path) -> None:
    history = load_history()
    assert history.main(["--root", str(tmp_path / "absent"), "--out", str(tmp_path / "out")]) == 2
