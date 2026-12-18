"""技能包准入校验：导入端点与内置 `skill-creator` 共用同一套规则（seam ③）。"""

from __future__ import annotations

from pathlib import Path

from mini_harness.skill_package import (
    PackageIssue,
    check_meta_json,
    check_skill_directory,
    check_skill_text,
)

VALID = "---\nname: demo\ndescription: 演示技能\ndisable-model-invocation: true\n---\n\n正文\n"


def _codes(issues: list[PackageIssue]) -> list[str]:
    return [issue.code for issue in issues]


def test_a_valid_skill_text_has_no_issue() -> None:
    assert check_skill_text(VALID, "demo") == []


def test_frontmatter_must_begin_at_the_first_line() -> None:
    issues = check_skill_text("# 标题\n\n---\nname: demo\ndescription: x\n---\n", "demo")

    assert _codes(issues) == ["BAD_FRONTMATTER"]
    assert "第一行" in issues[0].message and "---" in issues[0].message


def test_frontmatter_must_be_closed() -> None:
    issues = check_skill_text("---\nname: demo\ndescription: x\n", "demo")

    assert _codes(issues) == ["BAD_FRONTMATTER"]


def test_name_must_be_kebab_case() -> None:
    issues = check_skill_text("---\nname: Bad Name\ndescription: x\n---\n", "Bad Name")

    assert _codes(issues) == ["BAD_NAME"]
    assert "小写" in issues[0].message and "连字符" in issues[0].message


def test_name_must_match_the_directory() -> None:
    issues = check_skill_text(VALID, "other")

    assert _codes(issues) == ["NAME_MISMATCH"]


def test_mini_policy_keys_are_accepted() -> None:
    text = (
        "---\nname: demo\ndescription: x\n"
        "user-invocable: false\ndisable-model-invocation: true\n---\n"
    )

    assert check_skill_text(text, "demo") == []


def test_policy_keys_still_need_a_boolean() -> None:
    text = "---\nname: demo\ndescription: x\ndisable-model-invocation: maybe\n---\n"

    issues = check_skill_text(text, "demo")

    assert _codes(issues) == ["BAD_POLICY"]
    assert "true/false" in issues[0].message


def test_unknown_frontmatter_key_is_rejected() -> None:
    issues = check_skill_text("---\nname: demo\ndescription: x\ncolors: blue\n---\n", "demo")

    assert _codes(issues) == ["UNKNOWN_KEY"]
    assert "colors" in issues[0].message
    assert "user-invocable" in issues[0].message


def test_description_cannot_be_empty_or_contain_angle_brackets() -> None:
    assert _codes(check_skill_text("---\nname: demo\n---\n", "demo")) == ["BAD_DESCRIPTION"]
    assert _codes(check_skill_text("---\nname: demo\ndescription: <x>\n---\n", "demo")) == [
        "BAD_DESCRIPTION"
    ]


def test_meta_is_optional() -> None:
    assert check_meta_json(None) == []


def test_bad_meta_is_reported() -> None:
    assert _codes(check_meta_json(b"not json")) == ["BAD_META"]
    assert _codes(check_meta_json(b'{"id":"x","version":"v1"}')) == ["BAD_META"]


def test_good_meta_passes() -> None:
    assert check_meta_json(b'{"id":"20261218-a1b2c3","version":"1.0.0"}') == []


def test_a_directory_without_skill_md_is_rejected(tmp_path: Path) -> None:
    root = tmp_path / "demo"
    root.mkdir()

    issues = check_skill_directory(root)

    assert _codes(issues) == ["MISSING_SKILL_MD"]
    assert "SKILL.md" in issues[0].message


def test_a_missing_directory_is_rejected(tmp_path: Path) -> None:
    assert _codes(check_skill_directory(tmp_path / "nope")) == ["MISSING_SKILL_MD"]


def test_a_directory_without_meta_and_with_policy_keys_passes(tmp_path: Path) -> None:
    root = tmp_path / "demo"
    root.mkdir()
    (root / "SKILL.md").write_text(VALID, encoding="utf-8")

    assert check_skill_directory(root) == []


def test_frontmatter_parser_handles_quotes_continuations_and_comments() -> None:
    text = '---\n# 注释\n\nname: "demo"\ndescription: 第一行\n  第二行\nuser-invocable: on\n---\n'

    assert check_skill_text(text, "demo") == []


def test_frontmatter_parser_rejects_malformed_lines() -> None:
    assert _codes(check_skill_text("---\n  odd: value\n---\n", None)) == ["BAD_FRONTMATTER"]
    assert _codes(check_skill_text("---\nname demo\n---\n", None)) == ["BAD_FRONTMATTER"]
    assert _codes(check_skill_text("---\n: value\n---\n", None)) == ["BAD_FRONTMATTER"]


def test_read_skill_name_handles_unreadable_frontmatter() -> None:
    from mini_harness.skill_package import read_skill_name

    assert read_skill_name(VALID) == "demo"
    assert read_skill_name("# 标题\n") is None
    assert read_skill_name("---\nname demo\n---\n") is None
    assert read_skill_name("---\ndescription: x\n---\n") is None


def test_empty_name_and_long_description_are_reported() -> None:
    assert _codes(check_skill_text("---\nname: ''\ndescription: x\n---\n", None)) == ["BAD_NAME"]
    long_description = "字" * 1025
    issues = check_skill_text(f"---\nname: demo\ndescription: {long_description}\n---\n", "demo")
    assert _codes(issues) == ["BAD_DESCRIPTION"]
    assert "1024" in issues[0].message


def test_meta_must_be_an_object_with_id() -> None:
    assert _codes(check_meta_json(b"[]")) == ["BAD_META"]
    assert _codes(check_meta_json(b'{"version":"1.0.0"}')) == ["BAD_META"]


def test_directory_with_bad_encoding_or_unreadable_meta(tmp_path: Path) -> None:
    root = tmp_path / "demo"
    root.mkdir()
    (root / "SKILL.md").write_bytes(b"\xff\xfe\x00")
    assert _codes(check_skill_directory(root)) == ["MISSING_SKILL_MD"]

    good = tmp_path / "good"
    good.mkdir()
    (good / "SKILL.md").write_text(VALID, encoding="utf-8")
    (good / "_meta.json").mkdir()
    assert _codes(check_skill_directory(good)) == ["BAD_META"]
