from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
RUN = REPO / "scripts" / "eval" / "run.py"
TASKS = REPO / "scripts" / "eval" / "tasks"

FIELDS = [
    "commit",
    "provider",
    "task",
    "mode",
    "success",
    "steps",
    "tool_calls",
    "input_tokens",
    "output_tokens",
    "first_token_ms",
    "peak_context",
    "compaction_count",
    "bytes_saved",
    "wall_clock",
    "max_concurrency",
    "approvals",
    "denials",
    "replay",
]


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(RUN), *args],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )


def test_mock_run_creates_report(tmp_path: Path) -> None:
    out = tmp_path / "out"
    proc = run("--task", "fix-tests", "--mode", "mock", "--out", str(out))

    assert proc.returncode == 0, proc.stderr
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["task"] == "fix-tests"
    assert report["mode"] == "mock"
    assert report["provider"] == "mock"
    assert report["success"] is True
    assert report["steps"] == 3
    assert report["tool_calls"] == 2
    assert report["input_tokens"] == 45
    assert report["output_tokens"] == 15
    assert report["replay"] == 0
    assert set(report) == set(FIELDS)
    report_md = (out / "report.md").read_text(encoding="utf-8")
    assert "replay exit: `0`" in report_md
    assert "sk-" not in report_md
    assert not (TASKS / "fix-tests" / "workspace" / ".check-ran").exists()


def test_repeated_mock_runs_are_stable(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    run("--task", "fix-tests", "--mode", "mock", "--out", str(first))
    run("--task", "fix-tests", "--mode", "mock", "--out", str(second))

    one = json.loads((first / "report.json").read_text(encoding="utf-8"))
    two = json.loads((second / "report.json").read_text(encoding="utf-8"))
    for field in FIELDS:
        if field == "wall_clock":
            continue
        assert one[field] == two[field], field


def test_report_has_no_secrets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test-secret-1234567890")
    out = tmp_path / "out"
    run("--task", "fix-tests", "--mode", "mock", "--out", str(out))

    for name in ("report.json", "report.md"):
        text = (out / name).read_text(encoding="utf-8")
        assert "sk-test-secret-1234567890" not in text
        assert "sk-" not in text


def test_cross_file_answer_task(tmp_path: Path) -> None:
    out = tmp_path / "out"
    proc = run("--task", "cross-file-answer", "--mode", "mock", "--out", str(out))

    assert proc.returncode == 0, proc.stderr
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["success"] is True
    assert report["steps"] == 4
    assert report["tool_calls"] == 3
    assert report["input_tokens"] == 50
    assert report["output_tokens"] == 22
    assert report["replay"] == 0


def test_small_refactor_task(tmp_path: Path) -> None:
    out = tmp_path / "out"
    proc = run("--task", "small-refactor", "--mode", "mock", "--out", str(out))

    assert proc.returncode == 0, proc.stderr
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["success"] is True
    assert report["steps"] == 6
    assert report["tool_calls"] == 5
    assert report["input_tokens"] == 80
    assert report["output_tokens"] == 31
    assert report["replay"] == 0


def test_all_tasks_mock(tmp_path: Path) -> None:
    out = tmp_path / "all"
    proc = run("--task", "all", "--mode", "mock", "--out", str(out))

    assert proc.returncode == 0, proc.stderr
    for task in ("fix-tests", "cross-file-answer", "small-refactor"):
        report = json.loads((out / task / "report.json").read_text(encoding="utf-8"))
        assert report["task"] == task
        assert report["success"] is True
        assert report["replay"] == 0


def test_unknown_task_lists_available(tmp_path: Path) -> None:
    proc = run("--task", "no-such-task", "--mode", "mock", "--out", str(tmp_path))

    assert proc.returncode != 0
    assert "fix-tests" in (proc.stdout + proc.stderr)


def test_real_mode_requires_provider_and_model(tmp_path: Path) -> None:
    proc = run("--task", "fix-tests", "--mode", "real", "--out", str(tmp_path))
    assert proc.returncode == 2
    assert "requires --provider" in proc.stderr

    proc = run(
        "--task",
        "fix-tests",
        "--mode",
        "real",
        "--provider",
        "openrouter",
        "--out",
        str(tmp_path),
    )
    assert proc.returncode == 2
    assert "requires --model" in proc.stderr


def test_repo_worktree_not_polluted(tmp_path: Path) -> None:
    paths = ["src", "tests", "scripts/eval/tasks"]
    before = subprocess.run(
        ["git", "status", "--porcelain", "--", *paths],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    run("--task", "fix-tests", "--mode", "mock", "--out", str(tmp_path / "out"))
    after = subprocess.run(
        ["git", "status", "--porcelain", "--", *paths],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    assert before == after
