from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

FEEDBACK_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FEEDBACK_DIR))

import common  # noqa: E402
import feedback  # noqa: E402


def _agent_command(ledger: Path, *, ref: str, symptom: str = "eval daily 缺字段") -> list[str]:
    return [
        "agent",
        "--ledger",
        str(ledger),
        "--scope",
        "scaffold",
        "--component",
        "eval",
        "--symptom",
        symptom,
        "--severity",
        "minor",
        "--confidence",
        "measured",
        "--evidence",
        f"cmd:pytest -q {ref}",
    ]


def test_duplicate_evidence_is_not_appended_twice(tmp_path: Path) -> None:
    ledger = tmp_path / "ledger.jsonl"
    command = _agent_command(ledger, ref="a")
    assert feedback.main(command) == 0
    assert feedback.main(command) == 0

    records, corrupt = common.read_records(ledger)
    assert corrupt == 0
    assert len(records) == 1


def test_recurrence_across_channels_becomes_candidate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ledger = tmp_path / "ledger.jsonl"
    assert feedback.main(_agent_command(ledger, ref="s1")) == 0
    assert feedback.main(_agent_command(ledger, ref="s2")) == 0
    assert (
        feedback.main(
            [
                "user",
                "--ledger",
                str(ledger),
                "--scope",
                "scaffold",
                "--component",
                "eval",
                "--symptom",
                "eval daily 缺字段",
                "--evidence",
                "issue=https://github.com/vincento666/mini-harness/issues/1",
            ]
        )
        == 0
    )

    capsys.readouterr()
    assert feedback.main(["stats", "--ledger", str(ledger), "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["total_reports"] == 3
    item = payload["items"][0]
    assert item["state"] == "candidate"
    assert item["channels"] == ["agent", "user"]
    assert "双渠道复现" in item["reasons"]


def test_fixed_can_reopen_with_new_evidence(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ledger = tmp_path / "ledger.jsonl"
    assert feedback.main(_agent_command(ledger, ref="s1")) == 0
    records, _ = common.read_records(ledger)
    fingerprint = records[0]["fingerprint"]

    assert (
        feedback.main(
            [
                "status",
                "--ledger",
                str(ledger),
                "--fingerprint",
                fingerprint,
                "--status",
                "fixed",
                "--by",
                "human",
                "--reason",
                "已合并",
            ]
        )
        == 0
    )
    assert feedback.main(_agent_command(ledger, ref="s2")) == 0

    capsys.readouterr()
    assert feedback.main(["stats", "--ledger", str(ledger), "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["items"][0]["state"] == "reopened"


def test_agent_cannot_accept_candidate(tmp_path: Path) -> None:
    ledger = tmp_path / "ledger.jsonl"
    assert feedback.main(_agent_command(ledger, ref="s1")) == 0
    records, _ = common.read_records(ledger)
    fingerprint = records[0]["fingerprint"]
    with pytest.raises(SystemExit):
        feedback.main(
            [
                "status",
                "--ledger",
                str(ledger),
                "--fingerprint",
                fingerprint,
                "--status",
                "accepted",
                "--by",
                "agent",
                "--reason",
                "自己接受",
            ]
        )


def test_normalization_merges_numbers_but_keeps_component() -> None:
    left = common.fingerprint("scaffold", "context-compaction", "timeout after 30s")
    right = common.fingerprint("scaffold", "context-compaction", "timeout after 90s")
    other = common.fingerprint("scaffold", "provider", "timeout after 30s")
    assert left == right
    assert left != other


def test_import_issue_form(tmp_path: Path) -> None:
    ledger = tmp_path / "ledger.jsonl"
    event = tmp_path / "event.json"
    event.write_text(
        json.dumps(
            {
                "issue": {
                    "number": 7,
                    "title": "[feedback] 技能发现",
                    "html_url": "https://github.com/vincento666/mini-harness/issues/7",
                    "user": {"login": "alice"},
                    "body": (
                        "### 组件\nskills（技能）\n### 症状\n同名技能没有覆盖\n"
                        "### 证据\nsessions/a.jsonl#3"
                    ),
                }
            }
        ),
        encoding="utf-8",
    )
    assert feedback.main(["import-issue", "--ledger", str(ledger), "--event", str(event)]) == 0
    records, _ = common.read_records(ledger)
    assert len(records) == 1
    assert records[0]["channel"] == "user"
    assert records[0]["component"] == "skills"
    assert records[0]["symptom"] == "同名技能没有覆盖"
    assert records[0]["evidence"][0]["kind"] == "issue"


def test_skill_is_discoverable() -> None:
    from mini_harness.skills import discover_skills

    repo = Path(__file__).resolve().parents[3]
    result = discover_skills(repo, {})
    assert any(skill.name == "harness-feedback" for skill in result.skills)
