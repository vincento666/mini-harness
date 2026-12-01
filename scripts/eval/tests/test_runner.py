from __future__ import annotations

import argparse
import importlib.util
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
    "split",
    "mode",
    "human_review",
    "valid",
    "success",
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
    "replay",
    "cost_usd",
    "config",
]


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(RUN), *args],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )


def load_runner():
    spec = importlib.util.spec_from_file_location("eval_run", RUN)
    module = importlib.util.module_from_spec(spec)
    assert spec.name is not None
    sys.modules[spec.name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def write_task(
    root: Path,
    name: str,
    split: str,
    prompt: str,
    workspace: str = "clean\n",
) -> None:
    task = root / name
    (task / "workspace").mkdir(parents=True)
    (task / "prompt.md").write_text(prompt, encoding="utf-8")
    (task / "workspace" / "note.txt").write_text(workspace, encoding="utf-8")
    (task / "check.py").write_text("raise SystemExit(0)\n", encoding="utf-8")
    (task / "meta.json").write_text(json.dumps({"split": split}), encoding="utf-8")


def test_leak_screen_passes_clean_tasks(tmp_path: Path) -> None:
    root = tmp_path / "tasks"
    write_task(root, "held-in", "held-in", "fix the code\n")
    write_task(
        root,
        "held-out",
        "held-out",
        "a unique held-out sentence that is long enough\n",
    )

    runner = load_runner()
    assert runner.check_leaks(runner.discover_tasks(root)) == 0


def test_leak_screen_rejects_copied_held_out_text(tmp_path: Path) -> None:
    secret = "held-out-only sentence that must not appear in held-in"
    root = tmp_path / "tasks"
    write_task(root, "held-in", "held-in", f"prefix {secret}\n")
    write_task(root, "held-out", "held-out", secret + "\n")

    runner = load_runner()
    assert runner.check_leaks(runner.discover_tasks(root)) == 2


def test_mock_run_creates_report(tmp_path: Path) -> None:
    out = tmp_path / "out"
    proc = run("--task", "fix-tests", "--mode", "mock", "--out", str(out))

    assert proc.returncode == 0, proc.stderr
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["task"] == "fix-tests"
    assert report["split"] == "held-in"
    assert report["mode"] == "mock"
    assert report["provider"] == "mock"
    assert report["human_review"] is None
    assert report["valid"] is False
    assert report["success"] is True
    assert report["steps"] == 3
    assert report["tool_calls"] == 2
    assert report["input_tokens"] == 45
    assert report["cache_read_tokens"] == 0
    assert report["cache_write_tokens"] == 0
    assert report["output_tokens"] == 15
    assert report["replay"] == 0
    assert report["bytes_saved"] is None
    assert report["cost_usd"] is None
    assert report["first_token_ms"] is not None
    assert report["streamed"] is True
    assert report["model_latency_ms"] is not None
    assert report["peak_context"] > 0
    assert report["max_concurrency"] >= 1
    assert report["agent_ms"] > 0
    assert report["check_ms"] >= 0
    assert set(report) == set(FIELDS)
    report_md = (out / "report.md").read_text(encoding="utf-8")
    assert "replay exit: `0`" in report_md
    assert "- provider: `mock`" in report_md
    assert "- split: `held-in`" in report_md
    assert "- human_review: `None`" in report_md
    assert "- valid: `False`" in report_md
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
        if field in {
            "wall_clock",
            "agent_ms",
            "check_ms",
            "replay_ms",
            "first_token_ms",
            "model_latency_ms",
        }:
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
    assert report["split"] == "held-in"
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
    assert report["split"] == "held-out"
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
    splits = {
        "fix-tests": "held-in",
        "cross-file-answer": "held-in",
        "small-refactor": "held-out",
    }
    for task, split in splits.items():
        report = json.loads((out / task / "report.json").read_text(encoding="utf-8"))
        assert report["task"] == task
        assert report["split"] == split
        assert report["human_review"] is None
        assert report["valid"] is False
        assert report["success"] is True
        assert report["replay"] == 0


def test_failed_check_is_not_success(tmp_path: Path) -> None:
    root = tmp_path / "tasks"
    write_task(root, "fail", "held-in", "do nothing\n")
    task = root / "fail"
    (task / "check.py").write_text("raise SystemExit(1)\n", encoding="utf-8")
    (task / "mock.json").write_text(
        json.dumps(
            [
                {
                    "content": "done",
                    "finish_reason": "stop",
                    "usage": {"input_tokens": 1, "output_tokens": 1},
                }
            ]
        ),
        encoding="utf-8",
    )
    runner = load_runner()
    args = argparse.Namespace(
        mode="mock",
        provider=None,
        model=None,
        base_url=None,
        api_key_env=None,
        input_price_per_mtok=None,
        output_price_per_mtok=None,
    )
    out = tmp_path / "out"

    assert runner.run_task(args, "fail", task, out) == 0
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["success"] is False
    assert report["valid"] is False


def test_redaction_keeps_paths_and_redacts_keys() -> None:
    runner = load_runner()
    path = "/tmp/mini-eval-fail-task-jfopw3do/workspace"
    assert runner.redact(path) == path

    redacted = runner.redact("key sk-abcdefghij end")
    assert "sk-abcdefghij" not in redacted
    assert "[REDACTED]" in redacted


def test_review_rejects_incomplete_report(tmp_path: Path) -> None:
    report_path = tmp_path / "report.json"
    original = {"mode": "real"}
    report_path.write_text(json.dumps(original), encoding="utf-8")

    proc = run("--review-report", str(report_path), "--review-status", "pass")

    assert proc.returncode == 2
    assert json.loads(report_path.read_text(encoding="utf-8")) == original


def test_review_marks_real_report_valid(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    report_path = out / "report.json"
    report_path.write_text(
        json.dumps(
            {
                **dict.fromkeys(FIELDS),
                "mode": "real",
                "human_review": None,
                "valid": False,
            }
        ),
        encoding="utf-8",
    )
    (out / "report.md").write_text(
        "- human_review: `None`\n- valid: `False`\n",
        encoding="utf-8",
    )

    proc = run(
        "--review-report",
        str(report_path),
        "--review-status",
        "pass",
        "--review-note",
        "ok",
    )

    assert proc.returncode == 0, proc.stderr
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["human_review"] == {"status": "pass", "note": "ok"}
    assert report["valid"] is True
    assert "- valid: `True`" in (out / "report.md").read_text(encoding="utf-8")


def test_review_mock_stays_invalid(tmp_path: Path) -> None:
    report_path = tmp_path / "report.json"
    report_path.write_text(
        json.dumps(
            {
                **dict.fromkeys(FIELDS),
                "mode": "mock",
                "human_review": None,
                "valid": False,
            }
        ),
        encoding="utf-8",
    )

    proc = run("--review-report", str(report_path), "--review-status", "pass")

    assert proc.returncode == 0, proc.stderr
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["human_review"] == {"status": "pass", "note": ""}
    assert report["valid"] is False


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


def test_config_label_and_run_args_are_recorded(tmp_path: Path) -> None:
    out = tmp_path / "out"
    proc = run(
        "--task",
        "fix-tests",
        "--mode",
        "mock",
        "--config-label",
        "B",
        "--run-arg=--max-steps=4",
        "--out",
        str(out),
    )

    assert proc.returncode == 0, proc.stderr
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["config"] == {"label": "B", "run_args": ["--max-steps=4"]}


def test_compare_reports_attribution(tmp_path: Path) -> None:
    left = tmp_path / "left"
    right = tmp_path / "right"
    run("--task", "fix-tests", "--mode", "mock", "--config-label", "A", "--out", str(left))
    run(
        "--task",
        "fix-tests",
        "--mode",
        "mock",
        "--config-label",
        "B",
        "--run-arg=--max-steps=4",
        "--out",
        str(right),
    )

    compare_dir = tmp_path / "compare"
    proc = run(
        "--compare",
        str(left / "report.json"),
        str(right / "report.json"),
        "--out",
        str(compare_dir),
    )

    assert proc.returncode == 0, proc.stderr
    payload = json.loads((compare_dir / "compare.json").read_text(encoding="utf-8"))
    assert payload["task"] == "fix-tests"
    assert payload["a"]["config"]["label"] == "A"
    assert payload["b"]["config"]["label"] == "B"
    assert payload["samples_per_side"] == 1
    assert set(payload["attribution"]) >= {"faster", "cheaper", "stabler"}
    assert "model_latency_ms" in payload["metrics"]
    assert (compare_dir / "compare.md").is_file()


def test_compare_rejects_mismatched_reports(tmp_path: Path) -> None:
    left = tmp_path / "left"
    right = tmp_path / "right"
    run("--task", "fix-tests", "--mode", "mock", "--out", str(left))
    run("--task", "cross-file-answer", "--mode", "mock", "--out", str(right))

    compare_dir = tmp_path / "compare"
    proc = run(
        "--compare",
        str(left / "report.json"),
        str(right / "report.json"),
        "--out",
        str(compare_dir),
    )

    assert proc.returncode != 0
    assert "task" in proc.stderr
    assert not (compare_dir / "compare.json").exists()


def test_compare_attribution_direction(tmp_path: Path) -> None:
    def report(**overrides: object) -> dict[str, object]:
        return {
            **dict.fromkeys(FIELDS),
            "task": "fix-tests",
            "split": "held-in",
            "mode": "mock",
            "success": True,
            "input_tokens": 10,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "output_tokens": 5,
            "model_latency_ms": 100.0,
            "wall_clock": 2.0,
            **overrides,
        }

    left = tmp_path / "a.json"
    right = tmp_path / "b.json"
    left.write_text(json.dumps(report()), encoding="utf-8")
    right.write_text(
        json.dumps(report(model_latency_ms=50.0, output_tokens=20)),
        encoding="utf-8",
    )

    compare_dir = tmp_path / "compare"
    proc = run("--compare", str(left), str(right), "--out", str(compare_dir))

    assert proc.returncode == 0, proc.stderr
    payload = json.loads((compare_dir / "compare.json").read_text(encoding="utf-8"))
    assert payload["attribution"]["faster"]["winner"] == "b"
    assert payload["attribution"]["cheaper"]["winner"] == "a"
    assert payload["attribution"]["stabler"]["winner"] == "insufficient"
