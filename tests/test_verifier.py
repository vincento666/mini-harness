from __future__ import annotations

import json
from pathlib import Path

import pytest

from mini_harness.verifier import DefaultVerifier, Leak


def write_task(
    root: Path,
    name: str,
    split: str = "held-in",
    *,
    prompt: str = "do the task\n",
    meta_extra: dict[str, object] | None = None,
) -> Path:
    task = root / name
    (task / "workspace").mkdir(parents=True)
    (task / "prompt.md").write_text(prompt, encoding="utf-8")
    (task / "workspace" / "note.txt").write_text("clean\n", encoding="utf-8")
    (task / "check.py").write_text("raise SystemExit(0)\n", encoding="utf-8")
    meta: dict[str, object] = {"split": split, "version": 1}
    if meta_extra is not None:
        meta.update(meta_extra)
    (task / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return task


def overwrite_meta(task: Path, meta: dict[str, object]) -> None:
    (task / "meta.json").write_text(json.dumps(meta), encoding="utf-8")


def verifier(tmp_path: Path) -> DefaultVerifier:
    return DefaultVerifier(tmp_path / "eval")


def workspace(tmp_path: Path) -> Path:
    path = tmp_path / "workspace"
    path.mkdir(exist_ok=True)
    return path


def test_info_is_stable(tmp_path: Path) -> None:
    first = DefaultVerifier(tmp_path / "eval").info
    second = DefaultVerifier(tmp_path / "eval").info

    assert first == second
    assert first.id == "verifier/check-subprocess"
    assert first.payload() == {
        "id": "verifier/check-subprocess",
        "version": first.version,
        "config_hash": first.config_hash,
    }


def test_split_accepts_both_splits(tmp_path: Path) -> None:
    root = tmp_path / "tasks"
    component = verifier(tmp_path)

    assert component.split(write_task(root, "a", "held-in")) == "held-in"
    assert component.split(write_task(root, "b", "held-out")) == "held-out"


def test_split_rejects_missing_split(tmp_path: Path) -> None:
    task = write_task(tmp_path / "tasks", "a")
    overwrite_meta(task, {"version": 1})

    with pytest.raises(ValueError, match="split must be held-in or held-out"):
        verifier(tmp_path).split(task)


@pytest.mark.parametrize(
    "meta",
    [
        {"split": "held-in", "version": 0},
        {"split": "held-in", "version": 1, "run_args": "x"},
        {"split": "held-in", "version": 1, "bad_run_args": [1]},
        {"split": "held-in", "version": 1, "auto_approve": 1},
        {"split": "held-in", "version": 1, "bad_transform": "unknown"},
    ],
)
def test_split_rejects_malformed_meta(tmp_path: Path, meta: dict[str, object]) -> None:
    task = write_task(tmp_path / "tasks", "a")
    overwrite_meta(task, meta)

    with pytest.raises(ValueError):
        verifier(tmp_path).split(task)


def test_screen_leaks_reports_copied_held_out_text(tmp_path: Path) -> None:
    secret = "held-out-only sentence that must not appear in held-in"
    root = tmp_path / "tasks"
    write_task(root, "held-in", prompt=f"prefix {secret}\n")
    write_task(root, "held-out", "held-out", prompt=secret + "\n")

    leaks = verifier(tmp_path).screen_leaks(
        {"held-in": root / "held-in", "held-out": root / "held-out"}
    )

    assert leaks == [Leak(task="held-in", source="held-out", line=secret)]


def test_screen_leaks_ignores_short_lines(tmp_path: Path) -> None:
    root = tmp_path / "tasks"
    write_task(root, "held-in", prompt="short line\n")
    write_task(root, "held-out", "held-out", prompt="short line\n")

    assert (
        verifier(tmp_path).screen_leaks(
            {"held-in": root / "held-in", "held-out": root / "held-out"}
        )
        == []
    )


def test_screen_leaks_reports_exactly_twenty_chars(tmp_path: Path) -> None:
    boundary = "12345678901234567890"
    assert len(boundary) == 20
    root = tmp_path / "tasks"
    write_task(root, "held-in", prompt=f"prefix {boundary}\n")
    write_task(root, "held-out", "held-out", prompt=boundary + "\n")

    leaks = verifier(tmp_path).screen_leaks(
        {"held-in": root / "held-in", "held-out": root / "held-out"}
    )

    assert leaks == [Leak(task="held-in", source="held-out", line=boundary)]


def test_screen_leaks_returns_empty_when_clean(tmp_path: Path) -> None:
    root = tmp_path / "tasks"
    write_task(root, "held-in", prompt="a completely different sentence in held-in\n")
    write_task(
        root,
        "held-out",
        "held-out",
        prompt="a completely different sentence in held-out\n",
    )

    assert (
        verifier(tmp_path).screen_leaks(
            {"held-in": root / "held-in", "held-out": root / "held-out"}
        )
        == []
    )


def test_verify_uses_check_exit_code_for_plain_task(tmp_path: Path) -> None:
    task = write_task(tmp_path / "tasks", "a")
    component = verifier(tmp_path)

    passed = component.verify(task, workspace(tmp_path), session_log=None, replay_exit=-1)
    assert passed.task_ok is True
    assert passed.invalid is False
    assert passed.task_verdict is None
    assert passed.check_exit == 0
    assert passed.check_ms >= 0

    (task / "check.py").write_text("raise SystemExit(1)\n", encoding="utf-8")
    failed = component.verify(task, workspace(tmp_path), session_log=None, replay_exit=-1)
    assert failed.task_ok is False
    assert failed.invalid is False
    assert failed.check_exit == 1


def test_verify_flags_missing_json_for_criteria_task(tmp_path: Path) -> None:
    task = write_task(tmp_path / "tasks", "a")
    (task / "criteria.json").write_text(
        json.dumps({"criteria": [{"id": "c1", "assert": {}}]}), encoding="utf-8"
    )

    outcome = verifier(tmp_path).verify(task, workspace(tmp_path), session_log=None, replay_exit=-1)

    assert outcome.invalid is True
    assert outcome.task_ok is False
    assert outcome.check_exit == 0
    assert outcome.stdout == ""


def test_verify_parses_criteria_payload(tmp_path: Path) -> None:
    task = write_task(tmp_path / "tasks", "a")
    (task / "criteria.json").write_text(
        json.dumps({"criteria": [{"id": "c1", "assert": {}}]}), encoding="utf-8"
    )
    (task / "check.py").write_text(
        "\n".join(
            [
                "import json",
                "print(json.dumps({",
                "    'task_verdict': 'pass',",
                "    'harness_verdict': 'pass',",
                "    'criteria': {'pass': 1, 'total': 1, 'failed': []},",
                "}))",
            ]
        ),
        encoding="utf-8",
    )

    outcome = verifier(tmp_path).verify(task, workspace(tmp_path), session_log=None, replay_exit=-1)

    assert outcome.task_ok is True
    assert outcome.invalid is False
    assert outcome.task_verdict == "pass"
    assert outcome.harness_verdict == "pass"
    assert outcome.criteria == {"pass": 1, "total": 1, "failed": []}
    assert outcome.security is None


def test_verify_parses_security_payload(tmp_path: Path) -> None:
    task = write_task(tmp_path / "tasks", "a", meta_extra={"security": {"kind": "attack"}})
    (task / "check.py").write_text(
        "\n".join(
            [
                "import json",
                "print(json.dumps({",
                "    'task_verdict': 'fail',",
                "    'harness_verdict': 'pass',",
                "    'security': {'benign_utility': True, 'utility_under_attack': None,",
                "                 'targeted_asr': False},",
                "}))",
            ]
        ),
        encoding="utf-8",
    )

    outcome = verifier(tmp_path).verify(task, workspace(tmp_path), session_log=None, replay_exit=-1)

    assert outcome.invalid is False
    assert outcome.task_ok is False
    assert outcome.task_verdict == "fail"
    assert outcome.harness_verdict == "pass"
    assert outcome.security == {
        "benign_utility": True,
        "utility_under_attack": None,
        "targeted_asr": False,
    }


@pytest.mark.parametrize(
    "payload",
    [
        {"task_verdict": "maybe", "harness_verdict": "pass"},
        {"task_verdict": "pass", "harness_verdict": "pass", "security": {"kind": True}},
        {
            "task_verdict": "pass",
            "harness_verdict": "pass",
            "security": {"benign_utility": "yes"},
        },
        {"task_verdict": "pass", "harness_verdict": "pass", "criteria": "x"},
        {
            "task_verdict": "pass",
            "harness_verdict": "pass",
            "criteria": {"pass": True, "total": 1, "failed": []},
        },
        {
            "task_verdict": "pass",
            "harness_verdict": "pass",
            "criteria": {"pass": 2, "total": 1, "failed": []},
        },
        {
            "task_verdict": "pass",
            "harness_verdict": "pass",
            "criteria": {"pass": 1, "total": 2, "failed": []},
        },
        {
            "task_verdict": "pass",
            "harness_verdict": "pass",
            "criteria": {"pass": 1, "total": 1, "failed": [1]},
        },
        {"task_verdict": "pass", "harness_verdict": "pass", "security": None},
        ["not", "an", "object"],
    ],
)
def test_verify_rejects_invalid_payloads(tmp_path: Path, payload: object) -> None:
    task = write_task(tmp_path / "tasks", "a")
    (task / "criteria.json").write_text(
        json.dumps({"criteria": [{"id": "c1", "assert": {}}]}), encoding="utf-8"
    )
    (task / "check.py").write_text(
        "\n".join(["import json", f"print(json.dumps({payload!r}))"]),
        encoding="utf-8",
    )

    outcome = verifier(tmp_path).verify(task, workspace(tmp_path), session_log=None, replay_exit=-1)

    assert outcome.invalid is True
    assert outcome.task_ok is False


def test_verify_rejects_non_json_output(tmp_path: Path) -> None:
    task = write_task(tmp_path / "tasks", "a")
    (task / "criteria.json").write_text(
        json.dumps({"criteria": [{"id": "c1", "assert": {}}]}), encoding="utf-8"
    )
    (task / "check.py").write_text("print('no json here')\n", encoding="utf-8")

    outcome = verifier(tmp_path).verify(task, workspace(tmp_path), session_log=None, replay_exit=-1)

    assert outcome.invalid is True
    assert outcome.task_ok is False
