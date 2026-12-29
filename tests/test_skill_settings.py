"""seam ②③⑥：技能启用开关（`skills.json`）与「禁用不注入」。"""

from __future__ import annotations

import json
import os
import stat
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from cli_blackbox import _cli
from mini_harness.commands import execute_command
from mini_harness.events import read_events
from mini_harness.loop.turn_loop import _maybe_emit_catalog
from mini_harness.provider import FixtureProvider
from mini_harness.skill_providers import FilesystemProvider, FilesystemSkillCatalog, SkillRegistry
from mini_harness.skills import (
    SkillToggles,
    discover_skills,
    load_skill_toggles,
    save_skill_toggles,
    toggles_path,
)
from paths import HELLO_SCENARIO
from tool_harness import build_session_env


def _skill(root: Path, name: str, *, description: str = "描述") -> Path:
    directory = root / name
    directory.mkdir(parents=True)
    path = directory / "SKILL.md"
    path.write_text(f"---\nname: {name}\ndescription: {description}\n---\n正文\n", encoding="utf-8")
    return path


def _environ(home: Path) -> dict[str, str]:
    return {"MINIHNS_HOME": str(home)}


def _catalog(workspace: Path, environ: dict[str, str]) -> FilesystemSkillCatalog:
    """与 `assemble` 同一条接线：全局 provider + 开关过滤。"""
    return FilesystemSkillCatalog(
        SkillRegistry(FilesystemProvider.global_roots(workspace, environ)),
        disabled=load_skill_toggles(environ).disabled,
    )


def _catalog_messages(log_path: Path) -> list[dict[str, Any]]:
    return [
        record.payload
        for record in read_events(log_path)
        if record.type == "user/message" and record.payload.get("source") == "skill-catalog"
    ]


def test_a_missing_store_enables_everything(tmp_path: Path) -> None:
    toggles = load_skill_toggles(_environ(tmp_path / "home"))

    assert toggles.disabled == frozenset()
    assert toggles.enabled("tdd") is True


def test_a_bad_store_falls_back_to_enabled_with_a_warning(tmp_path: Path, caplog: object) -> None:
    home = tmp_path / "home"
    home.mkdir()
    (home / "skills.json").write_text("not json", encoding="utf-8")
    caplog.set_level("WARNING")  # type: ignore[attr-defined]

    toggles = load_skill_toggles(_environ(home))

    assert toggles.disabled == frozenset()
    assert any("skills.json" in record.getMessage() for record in caplog.records)  # type: ignore[attr-defined]


def test_a_store_that_is_not_an_object_is_ignored(tmp_path: Path, caplog: object) -> None:
    home = tmp_path / "home"
    home.mkdir()
    (home / "skills.json").write_text("[]", encoding="utf-8")
    caplog.set_level("WARNING")  # type: ignore[attr-defined]

    assert load_skill_toggles(_environ(home)).disabled == frozenset()
    assert any("不是 JSON 对象" in record.getMessage() for record in caplog.records)  # type: ignore[attr-defined]


def test_a_disabled_list_with_non_strings_is_ignored(tmp_path: Path, caplog: object) -> None:
    home = tmp_path / "home"
    home.mkdir()
    (home / "skills.json").write_text(json.dumps({"disabled": ["tdd", 3]}), encoding="utf-8")
    caplog.set_level("WARNING")  # type: ignore[attr-defined]

    assert load_skill_toggles(_environ(home)).disabled == frozenset()
    assert any("字符串数组" in record.getMessage() for record in caplog.records)  # type: ignore[attr-defined]


def test_disabled_names_are_written_sorted_and_deduplicated(tmp_path: Path) -> None:
    home = tmp_path / "home"
    environ = _environ(home)

    save_skill_toggles(SkillToggles(frozenset({"zeta", "alpha"})), environ)

    assert json.loads(toggles_path(environ).read_text(encoding="utf-8")) == {
        "version": 1,
        "disabled": ["alpha", "zeta"],
    }


@pytest.mark.skipif(os.name != "posix", reason="权限位只在 POSIX 上有意义")
def test_the_store_file_is_0600(tmp_path: Path) -> None:
    environ = _environ(tmp_path / "home")

    save_skill_toggles(SkillToggles(frozenset({"tdd"})), environ)

    assert stat.S_IMODE(toggles_path(environ).stat().st_mode) == 0o600


def test_turning_a_skill_off_then_on_round_trips(tmp_path: Path) -> None:
    environ = _environ(tmp_path / "home")

    save_skill_toggles(load_skill_toggles(environ).with_enabled("tdd", False), environ)
    assert load_skill_toggles(environ).disabled == frozenset({"tdd"})

    save_skill_toggles(load_skill_toggles(environ).with_enabled("tdd", True), environ)
    assert load_skill_toggles(environ).disabled == frozenset()


def test_a_disabled_skill_is_not_injected_into_the_catalog(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    environ = _environ(tmp_path / "home")
    _skill(workspace / ".mini-harness" / "skills", "tdd")
    _skill(workspace / ".mini-harness" / "skills", "review")
    save_skill_toggles(SkillToggles(frozenset({"tdd"})), environ)
    _, env = build_session_env(
        tmp_path, "s-disabled", FixtureProvider(entries=[]), workspace=workspace
    )
    env = replace(env, components=replace(env.components, skill=_catalog(workspace, environ)))

    _maybe_emit_catalog(env, "s1")

    messages = _catalog_messages(env.log.path)
    assert len(messages) == 1
    assert "review" in str(messages[0]["content"])
    assert "tdd" not in str(messages[0]["content"])


def test_a_disabled_skill_is_not_callable_through_the_catalog(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    environ = _environ(tmp_path / "home")
    _skill(workspace / ".mini-harness" / "skills", "tdd")
    save_skill_toggles(SkillToggles(frozenset({"tdd"})), environ)
    catalog = _catalog(workspace, environ)

    assert [skill.name for skill in catalog.snapshot().skills] == ["skill-creator"]
    assert catalog.get("tdd") is None
    listed = execute_command("skills", "", catalog)
    assert listed is not None and "tdd" not in listed.text


def test_a_disabled_name_does_not_revive_a_shadowed_layer(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    home = tmp_path / "home"
    environ = _environ(home)
    _skill(workspace / ".mini-harness" / "skills", "tdd", description="项目")
    _skill(home / "skills", "tdd", description="用户")
    save_skill_toggles(SkillToggles(frozenset({"tdd"})), environ)

    catalog = _catalog(workspace, environ)

    assert [skill.name for skill in catalog.snapshot().skills] == ["skill-creator"]
    visible = {
        skill.name: skill.description for skill in discover_skills(workspace, environ).skills
    }
    assert visible["tdd"] == "项目"


def test_the_builtin_skill_can_be_disabled_like_any_other(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    environ = _environ(tmp_path / "home")
    save_skill_toggles(SkillToggles(frozenset({"skill-creator"})), environ)
    catalog = _catalog(workspace, environ)

    assert catalog.snapshot().skills == ()
    assert catalog.get("skill-creator") is None


def test_the_cli_payload_omits_a_disabled_skill(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    _skill(workspace / ".mini-harness" / "skills", "tdd")
    _skill(workspace / ".mini-harness" / "skills", "review")
    home = workspace / ".minihns-home"
    home.mkdir()
    (home / "skills.json").write_text(
        json.dumps({"version": 1, "disabled": ["tdd"]}), encoding="utf-8"
    )

    _cli("run", "-p", "任务", "--provider", "mock", "--fixture", str(HELLO_SCENARIO), cwd=workspace)

    records = [
        json.loads(line)
        for line in sorted(workspace.glob("sessions/*.jsonl"))[0]
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    payload = next(record["payload"] for record in records if record["type"] == "session/start")
    assert [item["name"] for item in payload["skills"]] == ["review", "skill-creator"]
