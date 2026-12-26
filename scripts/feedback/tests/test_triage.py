from __future__ import annotations

import sys
from pathlib import Path

FEEDBACK_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FEEDBACK_DIR))

import triage_issue  # noqa: E402


def test_security_issue_never_becomes_candidate() -> None:
    plan = triage_issue.classify("密钥出现在日志里", "approval token 被回显", [])
    assert plan["dimensions"]["route"] == "needs-human"
    assert "route/needs-human" in plan["labels"]
    assert "route/candidate" not in plan["labels"]
    assert "triage/accepted" not in plan["labels"]
    assert all(label.startswith(("component/", "route/")) for label in plan["labels"])


def test_eval_issue_maps_to_eval_component() -> None:
    plan = triage_issue.classify("评测 runner 缺字段", "report 没有 valid 字段", [])
    assert plan["dimensions"]["component"] == "eval"
    assert plan["dimensions"]["route"] == "candidate"
    assert "component/eval" in plan["labels"]
    assert "route/candidate" in plan["labels"]


def test_paper_issue_needs_reproduction_first() -> None:
    plan = triage_issue.classify("论文 arxiv 2601.00001 的方法", "建议复现", [])
    assert plan["dimensions"]["route"] == "needs-repro"
    assert "route/needs-repro" in plan["labels"]


def test_user_work_content_is_out_of_scope() -> None:
    plan = triage_issue.classify("业务代码 bug", "我的项目里的函数报错", [])
    assert plan["dimensions"]["route"] == "out-of-scope"
    assert "route/out-of-scope" in plan["labels"]


def test_all_auto_labels_are_component_or_route() -> None:
    samples = [
        ("密钥出现在日志里", "approval token 被回显"),
        ("评测 runner 缺字段", "report 没有 valid 字段"),
        ("论文 arxiv 2601.00001 的方法", "建议复现"),
        ("业务代码 bug", "我的项目里的函数报错"),
        ("工具并发不对", "两个只读调用没有并行"),
    ]
    for title, body in samples:
        plan = triage_issue.classify(title, body, [])
        assert plan["labels"]
        assert all(label.startswith(("component/", "route/")) for label in plan["labels"])


def test_comment_is_marked_and_states_human_merge() -> None:
    plan = triage_issue.classify("工具并发不对", "两个只读调用没有并行", [])
    assert triage_issue.COMMENT_MARKER in plan["comment"]
    assert "合并权只在人" in plan["comment"]


def test_workflow_only_requests_issue_permissions() -> None:
    workflow = (
        Path(__file__).resolve().parents[3] / ".github" / "workflows" / "issue-triage.yml"
    ).read_text(encoding="utf-8")
    assert "issues: write" in workflow
    assert "contents: read" in workflow
    assert "\n      contents: write" not in workflow
    assert "\n      pull-requests: write" not in workflow
    assert "--apply" in workflow
