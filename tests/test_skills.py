"""seam ②④⑥：技能发现、清单注入、`skill` 工具（M14）。"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from cli_blackbox import _cli
from mini_harness.cli.main import _run_chat_command
from mini_harness.commands import command_catalog, direct_skill, execute_command
from mini_harness.config import build_registry
from mini_harness.events import EventRecord, read_events
from mini_harness.events.fold import fold
from mini_harness.loop import ENTRY_RUN, start_session
from mini_harness.provider import FixtureProvider
from mini_harness.session.assembly import AssemblyRequest, Prepared, assemble
from mini_harness.skill_providers import FilesystemProvider, FilesystemSkillCatalog, SkillRegistry
from mini_harness.skills import (
    BODY_LIMIT,
    DESCRIPTION_MAX,
    Skill,
    SkillDiscovery,
    catalog_text,
    merge_skill_layer,
    read_skill_body,
    render_catalog_message,
    skill_content,
)
from mini_harness.skills import (
    discover_skills as _discover_skills,
)
from paths import HELLO_SCENARIO
from tool_harness import build_session_env, dispatch_call


def _catalog(skills: Sequence[Skill]) -> FilesystemSkillCatalog:
    """命令面判据用：把一份已发现的清单包成组件目录。"""
    return FilesystemSkillCatalog(
        SkillRegistry(FilesystemProvider("filesystem", lambda: SkillDiscovery(skills, True)))
    )


def _skill(root: Path, name: str, *, description: str = "描述", body: str = "正文") -> Path:
    """在 root 下放一个技能；返回 SKILL.md 的路径。"""
    directory = root / name
    directory.mkdir(parents=True)
    path = directory / "SKILL.md"
    path.write_text(
        f"---\nname: {name}\ndescription: {description}\n---\n\n{body}\n", encoding="utf-8"
    )
    return path


def _names(skills: tuple[Skill, ...]) -> list[str]:
    return [skill.name for skill in skills]


def discover_skills(workspace: Path, environ: dict[str, str]) -> SkillDiscovery:
    """本模块的判据只看项目/用户层：内置层随包发布，与这些用例无关，屏掉再看。

    内置层有自己的判据（`test_the_builtin_layer_ships_skill_creator`），不让每个根
    顺序用例都被「包里多了一个技能」牵动。
    """
    found = _discover_skills(workspace, environ)
    return SkillDiscovery(
        tuple(skill for skill in found.skills if skill.source != "bundled"), found.complete
    )


def _logs(caplog: object) -> list[str]:
    """这一轮捕获到的 warning 文本；判据只认「路径 + 原因」两条值。"""
    return [record.getMessage() for record in caplog.records if record.levelname == "WARNING"]  # type: ignore[attr-defined]


def test_four_roots_are_discovered_in_rank_order(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    home = tmp_path / "home"
    _skill(workspace / ".minihns" / "skills", "zeta")
    _skill(workspace / ".agents" / "skills", "mid")
    _skill(home / "skills", "alpha")

    skills = discover_skills(workspace, {"MINIHNS_HOME": str(home)}).skills

    assert _names(skills) == ["alpha", "mid", "zeta"]
    assert [skill.rank for skill in skills] == [400, 200, 100]


def test_same_name_prefers_the_lower_rank(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    home = tmp_path / "home"
    _skill(workspace / ".minihns" / "skills", "tdd", body="项目内")
    _skill(home / "skills", "tdd", body="用户级")

    skills = discover_skills(workspace, {"MINIHNS_HOME": str(home)}).skills

    assert _names(skills) == ["tdd"]
    assert skills[0].rank == 100
    assert read_skill_body(skills[0]).strip() == "项目内"


def test_project_skills_are_discovered_upwards_from_the_discovery_root(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    root = repo / "pkg" / "app"
    _skill(root / ".mini-harness" / "skills", "near")
    _skill(repo / ".minihns" / "skills", "far")

    skills = {skill.name: skill for skill in discover_skills(root, {}).skills}

    assert sorted(skills) == ["far", "near"]
    assert skills["near"].rank < skills["far"].rank


def test_a_nearer_project_directory_wins_on_the_same_name(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    root = repo / "pkg" / "app"
    _skill(root.parent / ".mini-harness" / "skills", "deploy", body="更近")
    _skill(repo / ".mini-harness" / "skills", "deploy", body="更远")

    skills = discover_skills(root, {}).skills

    assert _names(skills) == ["deploy"]
    assert read_skill_body(skills[0]).strip() == "更近"
    assert skills[0].path == root.parent / ".mini-harness" / "skills" / "deploy" / "SKILL.md"


def test_the_new_project_root_beats_the_legacy_one_in_the_same_directory(tmp_path: Path) -> None:
    root = tmp_path / "ws"
    _skill(root / ".mini-harness" / "skills", "tdd", body="新根")
    _skill(root / ".minihns" / "skills", "tdd", body="旧根")

    skills = discover_skills(root, {}).skills

    assert _names(skills) == ["tdd"]
    assert skills[0].path == root / ".mini-harness" / "skills" / "tdd" / "SKILL.md"


def test_the_skill_path_is_the_absolute_source_file(tmp_path: Path) -> None:
    home = tmp_path / "home"
    root = tmp_path / "ws"
    root.mkdir()
    written = _skill(home / "skills", "review")

    skills = discover_skills(root, {"MINIHNS_HOME": str(home)}).skills

    assert skills[0].path == written
    assert skills[0].path.is_absolute()
    assert skills[0].source == "user"


def test_an_unclosed_frontmatter_is_skipped_with_a_warning(tmp_path: Path, caplog: object) -> None:
    root = tmp_path / "ws" / ".mini-harness" / "skills"
    broken = root / "unclosed"
    broken.mkdir(parents=True)
    path = broken / "SKILL.md"
    path.write_text("---\nname: unclosed\ndescription: d\n正文里的 name: 不算\n", encoding="utf-8")
    caplog.set_level("WARNING")  # type: ignore[attr-defined]

    skills = discover_skills(tmp_path / "ws", {}).skills

    assert skills == ()
    assert any(str(path) in text and "未闭合" in text for text in _logs(caplog))


def test_a_broken_entry_does_not_hide_a_good_one(tmp_path: Path, caplog: object) -> None:
    root = tmp_path / "ws" / ".mini-harness" / "skills"
    (root / "Broken_Name").mkdir(parents=True)
    bad = root / "Broken_Name" / "SKILL.md"
    bad.write_text("---\nname: Broken_Name\ndescription: d\n---\n", encoding="utf-8")
    _skill(root, "good")
    caplog.set_level("WARNING")  # type: ignore[attr-defined]

    skills = discover_skills(tmp_path / "ws", {}).skills

    assert _names(skills) == ["good"]
    assert any(str(bad) in text for text in _logs(caplog))


def test_a_non_utf8_skill_file_is_skipped_with_a_warning(tmp_path: Path, caplog: object) -> None:
    root = tmp_path / "ws" / ".mini-harness" / "skills"
    broken = root / "binary"
    broken.mkdir(parents=True)
    path = broken / "SKILL.md"
    path.write_bytes(b"---\nname: binary\ndescription: \xff\xfe\n---\n")
    caplog.set_level("WARNING")  # type: ignore[attr-defined]

    assert discover_skills(tmp_path / "ws", {}).skills == ()
    assert any(str(path) in text for text in _logs(caplog))


def test_a_missing_name_is_skipped_with_a_warning(tmp_path: Path, caplog: object) -> None:
    root = tmp_path / "ws" / ".mini-harness" / "skills"
    no_name = root / "nameless"
    no_name.mkdir(parents=True)
    path = no_name / "SKILL.md"
    path.write_text("---\ndescription: 只有描述\n---\n正文\n", encoding="utf-8")
    caplog.set_level("WARNING")  # type: ignore[attr-defined]

    assert discover_skills(tmp_path / "ws", {}).skills == ()
    assert any("缺 name" in text for text in _logs(caplog))


def test_an_invalid_user_invocable_value_drops_the_skill(tmp_path: Path) -> None:
    root = tmp_path / "ws" / ".mini-harness" / "skills"
    _raw_skill(root, "bad", "name: bad\ndescription: d\nuser-invocable: maybe")

    assert discover_skills(tmp_path / "ws", {}).skills == ()


def test_invalid_names_and_nested_directories_are_skipped(tmp_path: Path) -> None:
    root = tmp_path / "workspace" / ".minihns" / "skills"
    (root / "Bad_Name").mkdir(parents=True)
    (root / "Bad_Name" / "SKILL.md").write_text("---\nname: Bad_Name\n---\n", encoding="utf-8")
    _skill(root, "good")
    nested = root / "outer" / "inner"
    nested.mkdir(parents=True)
    (nested / "SKILL.md").write_text("---\nname: inner\n---\n", encoding="utf-8")

    skills = discover_skills(tmp_path / "workspace", {"MINIHNS_HOME": str(tmp_path)}).skills

    assert _names(skills) == ["good"]


def test_flat_markdown_is_a_skill(tmp_path: Path) -> None:
    root = tmp_path / "workspace" / ".minihns" / "skills"
    root.mkdir(parents=True)
    (root / "flat.md").write_text(
        "---\nname: flat\ndescription: 扁平\n---\n正文\n", encoding="utf-8"
    )

    skills = discover_skills(tmp_path / "workspace", {"MINIHNS_HOME": str(tmp_path)}).skills

    assert _names(skills) == ["flat"]
    assert read_skill_body(skills[0]).strip() == "正文"


def test_description_is_capped(tmp_path: Path) -> None:
    root = tmp_path / "workspace" / ".minihns" / "skills"
    _skill(root, "long", description="x" * (DESCRIPTION_MAX + 100))

    skills = discover_skills(tmp_path / "workspace", {"MINIHNS_HOME": str(tmp_path)}).skills

    assert len(skills[0].description) == DESCRIPTION_MAX


def test_catalog_budget_truncates_with_a_marker() -> None:
    entries = [(f"skill-{index}", "描述" * 50) for index in range(20)]

    text = catalog_text(entries, budget=200)

    assert "（还有" in text
    assert text.endswith("个技能未列出）")


def test_body_is_capped(tmp_path: Path) -> None:
    skill = Skill(name="big", description="", rank=100, path=tmp_path / "big.md")
    skill.path.write_text("x" * (BODY_LIMIT + 10), encoding="utf-8")

    body = read_skill_body(skill)

    assert "已截断" in body
    assert len(body) < BODY_LIMIT + 200


class _BodyProvider:
    """正文与文件不同：证明 `skill` 工具读的是 provider，不是就地读文件。"""

    def __init__(self, skill: Skill, body: str) -> None:
        self.name = "memory"
        self._skill = skill
        self._body = body

    def list(self) -> SkillDiscovery:
        return SkillDiscovery((self._skill,), True)

    def get(self, skill: Skill) -> str:
        return self._body


async def test_the_skill_tool_reads_the_body_through_the_registry(tmp_path: Path) -> None:
    root = tmp_path / "ws" / ".minihns" / "skills"
    path = _skill(root, "tdd", body="文件里的正文")
    skill = Skill(name="tdd", description="描述", rank=50, path=path)
    _, env = build_session_env(
        tmp_path, "s-skill-tool", FixtureProvider(entries=[]), workspace=tmp_path
    )
    env = replace(
        env,
        components=replace(
            env.components,
            skill=FilesystemSkillCatalog(SkillRegistry(_BodyProvider(skill, "注册表的正文"))),
        ),
    )
    registry = build_registry(None, skills=(skill,))

    outcome = await dispatch_call(
        tmp_path, "skill", {"name": "tdd"}, registry=registry, session=env
    )

    assert outcome.result.outcome == "OK"
    assert "注册表的正文" in outcome.result.content
    assert "文件里的正文" not in outcome.result.content


class _MissingBodyCatalog:
    """清单里有名字，但正文取不到：命令面与工具都应按未知技能失败。"""

    def __init__(self, skill: Skill) -> None:
        self._skill = skill

    def snapshot(self) -> SkillDiscovery:
        return SkillDiscovery((self._skill,), True)

    def get(self, name: str) -> str | None:
        return None

    def scoped(self, directories: object, source: str) -> _MissingBodyCatalog:
        return self


async def test_a_catalog_name_without_a_body_is_an_argument_error(tmp_path: Path) -> None:
    skill = Skill(name="tdd", description="描述", rank=50, path=tmp_path / "tdd.md")
    _, env = build_session_env(tmp_path, "s-skill-missing-body", FixtureProvider(entries=[]))
    env = replace(env, components=replace(env.components, skill=_MissingBodyCatalog(skill)))
    registry = build_registry(None, skills=(skill,))

    outcome = await dispatch_call(
        tmp_path, "skill", {"name": "tdd"}, registry=registry, session=env
    )

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"


async def test_the_skill_tool_falls_back_to_the_tuple_without_a_registry(tmp_path: Path) -> None:
    root = tmp_path / "ws" / ".minihns" / "skills"
    path = _skill(root, "tdd", description="先写判据", body="第一步：写红判据")
    registry = build_registry(None, skills=discover_skills(root.parent.parent, {}).skills)

    outcome = await dispatch_call(tmp_path, "skill", {"name": "tdd"}, registry=registry)

    assert outcome.result.outcome == "OK"
    assert "<skill_content" in outcome.result.content
    assert "<skill_instructions>" in outcome.result.content
    assert "第一步：写红判据" in outcome.result.content
    assert str(path) in outcome.result.content
    assert str(path) in outcome.result.content


async def test_an_unknown_skill_is_an_argument_error(tmp_path: Path) -> None:
    registry = build_registry(None, skills=())

    outcome = await dispatch_call(tmp_path, "skill", {"name": "nope"}, registry=registry)

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"
    assert "nope" in outcome.result.content


def _rec(seq: int, event_type: str, payload: dict[str, Any]) -> EventRecord:
    return EventRecord(
        schema_version=1,
        type=event_type,
        session_id="s-skills",
        seq=seq,
        ts=f"2026-11-11T00:00:{seq:02d}+00:00",
        payload=payload,
    )


def test_a_skill_records_which_root_it_came_from(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    _skill(workspace / ".minihns" / "skills", "tdd")

    discovery = discover_skills(workspace, {"MINIHNS_HOME": str(tmp_path / "home")})

    assert [(skill.name, skill.source) for skill in discovery.skills] == [("tdd", "project")]


def test_the_catalog_message_carries_the_manifest_but_not_the_body() -> None:
    catalog = render_catalog_message(
        [Skill(name="tdd", description="先写判据", rank=100, path=Path("/ws/tdd"))], True
    )
    events = [
        _rec(0, "session/start", {"prompt": "任务", "tools": ["skill"]}),
        _rec(
            1,
            "user/message",
            {"turn_id": "s1", "content": catalog, "source": "skill-catalog"},
        ),
        _rec(2, "step/start", {"step_id": "t1"}),
        _rec(3, "model/response", {"step_id": "t1", "content": "好", "tool_calls": []}),
        _rec(4, "step/end", {"step_id": "t1", "stop_reason": "MODEL_COMPLETED"}),
    ]

    folded = fold(events).messages

    assert "可用技能" not in folded[0].content
    assert any("tdd" in message.content and "先写判据" in message.content for message in folded)
    assert all("第一步" not in message.content for message in folded)


def test_session_start_records_the_catalog(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    _skill(workspace / ".minihns" / "skills", "tdd", description="先写判据")

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        cwd=workspace,
    )

    assert result.returncode == 0, result.stderr
    logs = sorted(workspace.glob("sessions/*.jsonl"))
    records = [json.loads(line) for line in logs[0].read_text(encoding="utf-8").splitlines()]
    start = next(record["payload"] for record in records if record["type"] == "session/start")
    assert {item["name"]: item["rank"] for item in start["skills"]} == {
        "skill-creator": 600,
        "tdd": 100,
    }
    assert "正文" not in json.dumps(start["skills"])


def _chat_log(workspace: Path) -> list[dict[str, Any]]:
    log = sorted(workspace.glob("sessions/*.jsonl"))[0]
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def test_chat_lists_skills_without_a_turn(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    _skill(workspace / ".minihns" / "skills", "tdd", description="先写判据")

    result = _cli(
        "chat",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        cwd=workspace,
        stdin_text="/skills\n",
    )

    assert result.returncode == 0, result.stderr
    assert "tdd" in result.stdout
    records = _chat_log(workspace)
    types = [record["type"] for record in records]
    assert types.count("command/run") == 1
    assert types.count("command/done") == 1
    assert "turn/start" not in types


def test_chat_loads_a_skill_without_a_turn(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    _skill(workspace / ".minihns" / "skills", "tdd", body="第一步：写红判据")

    result = _cli(
        "chat",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        cwd=workspace,
        stdin_text="/skill tdd\n",
    )

    assert result.returncode == 0, result.stderr
    assert "第一步：写红判据" in result.stdout
    records = _chat_log(workspace)
    done = next(record["payload"] for record in records if record["type"] == "command/done")
    assert done["ok"] is True
    assert "第一步：写红判据" in done["text"]
    assert "user/message" not in [record["type"] for record in records]


def test_chat_rejects_an_unknown_command_without_logging(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()

    result = _cli(
        "chat",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        cwd=workspace,
        stdin_text="/nope\n",
    )

    assert result.returncode == 0, result.stderr
    assert "未知命令" in result.stderr
    records = _chat_log(workspace)
    assert [record["type"] for record in records if record["type"].startswith("command/")] == []


def test_direct_skill_only_returns_user_invocable(tmp_path: Path) -> None:
    root = tmp_path / "ws" / ".minihns" / "skills"
    _skill(root, "tdd")
    _raw_skill(root, "model-only", "name: model-only\ndescription: d\nuser-invocable: false")
    skills = discover_skills(tmp_path / "ws", {}).skills

    assert direct_skill("tdd", skills) is not None
    assert direct_skill("model-only", skills) is None
    assert execute_command("tdd", "", _catalog(skills)) is None


def test_a_builtin_name_wins_over_a_skill(tmp_path: Path) -> None:
    root = tmp_path / "ws" / ".minihns" / "skills"
    _skill(root, "skills", body="这条是技能正文")
    skills = discover_skills(tmp_path / "ws", {}).skills

    listed = execute_command("skills", "", _catalog(skills))

    assert listed is not None and listed.ok
    assert "技能正文" not in listed.text
    assert execute_command("help", "", _catalog(skills)) is None


def test_chat_runs_a_skill_directly(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    _skill(workspace / ".minihns" / "skills", "tdd", body="第一步：写红判据")

    result = _cli(
        "chat",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        cwd=workspace,
        stdin_text="/tdd\n",
    )

    assert result.returncode == 0, result.stderr
    records = _chat_log(workspace)
    types = [record["type"] for record in records]
    assert types.count("command/run") == 1
    assert "turn/start" in types
    user = next(record["payload"] for record in records if record["type"] == "user/message")
    assert "第一步：写红判据" in user["content"]
    assert "请按技能执行" in user["content"]


def test_chat_skill_without_a_body_does_not_open_a_turn(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "ws").mkdir()
    prepared = assemble(
        AssemblyRequest(
            workspace=str(tmp_path / "ws"),
            provider="mock",
            fixture=str(HELLO_SCENARIO),
            session_dir=str(tmp_path / "sessions"),
        ),
        {"MINIHNS_HOME": str(tmp_path / "home")},
    )
    assert isinstance(prepared, Prepared)
    missing = _MissingBodyCatalog(
        Skill(name="tdd", description="描述", rank=1, path=tmp_path / "tdd.md")
    )
    prepared = replace(prepared, components=replace(prepared.components, skill=missing))

    assert _run_chat_command(prepared, "/tdd") is None

    assert "读不出技能正文" in capsys.readouterr().err
    assert not [
        record for record in read_events(prepared.log.path) if record.type.startswith("command/")
    ]
    assert execute_command("skill", "tdd", missing).ok is False


def test_the_chat_command_face_reads_the_live_registry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """命令面读注册表快照：会话开始之后新增的技能，下一条命令就能看见。"""
    workspace = tmp_path / "ws"
    _skill(workspace / ".minihns" / "skills", "tdd", description="先写判据")
    prepared = assemble(
        AssemblyRequest(
            workspace=str(workspace),
            provider="mock",
            fixture=str(HELLO_SCENARIO),
            session_dir=str(tmp_path / "sessions"),
        ),
        {"MINIHNS_HOME": str(tmp_path / "home")},
    )
    assert isinstance(prepared, Prepared)
    _skill(workspace / ".minihns" / "skills", "review", description="复核")

    assert _run_chat_command(prepared, "/skills") is None

    assert "review" in capsys.readouterr().out


def test_chat_help_lists_skill_commands(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    _skill(workspace / ".minihns" / "skills", "tdd", description="先写判据")

    result = _cli(
        "chat",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        cwd=workspace,
        stdin_text="/help\n",
    )

    assert result.returncode == 0, result.stderr
    assert "/tdd" in result.stdout


def test_progressive_disclosure_end_to_end(tmp_path: Path) -> None:
    """第一轮上下文没有正文；`skill` 调用之后正文才作为工具结果进来。"""
    workspace = tmp_path / "ws"
    _skill(workspace / ".minihns" / "skills", "tdd", body="只在加载后才出现的正文")
    fixture = tmp_path / "turns.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "",
                    "finish_reason": "tool_calls",
                    "tool_calls": [{"id": "c1", "name": "skill", "arguments": {"name": "tdd"}}],
                },
                {"content": "按技能做完了", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(fixture),
        cwd=workspace,
    )

    assert result.returncode == 0, result.stderr
    records = _chat_log(workspace)
    start = next(record["payload"] for record in records if record["type"] == "session/start")
    assert "只在加载后才出现的正文" not in json.dumps(start, ensure_ascii=False)
    assembled = [
        json.dumps(record["payload"], ensure_ascii=False)
        for record in records
        if record["type"] == "context/assembled"
    ]
    assert assembled
    assert "只在加载后才出现的正文" not in assembled[0]
    assert any("只在加载后才出现的正文" in later for later in assembled[1:])
    replies = [
        str(record["payload"].get("content"))
        for record in records
        if record["type"] == "model/response" and record["payload"].get("purpose") is None
    ]
    assert "按技能做完了" in replies[-1]


def test_skill_content_renders_the_instruction(tmp_path: Path) -> None:
    skill = Skill(name="tdd", description="", rank=100, path=tmp_path / "tdd.md")
    skill.path.write_text("---\nname: tdd\n---\n\n正文\n", encoding="utf-8")

    rendered = skill_content(skill, "帮我改个函数")

    assert "<skill_content" in rendered
    assert "正文" in rendered
    assert rendered.endswith("帮我改个函数")


def test_chat_skill_command_with_an_instruction_opens_a_turn(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    _skill(workspace / ".minihns" / "skills", "tdd", body="第一步：写红判据")

    result = _cli(
        "chat",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        cwd=workspace,
        stdin_text="/tdd 帮我改个函数\n",
    )

    assert result.returncode == 0, result.stderr
    records = _chat_log(workspace)
    types = [record["type"] for record in records]
    assert types.count("command/run") == 1
    assert types.count("command/done") == 1
    assert "turn/start" in types
    user = next(record["payload"] for record in records if record["type"] == "user/message")
    assert "第一步：写红判据" in user["content"]
    assert "帮我改个函数" in user["content"]


def _raw_skill(root: Path, name: str, frontmatter: str) -> Path:
    directory = root / name
    directory.mkdir(parents=True)
    path = directory / "SKILL.md"
    path.write_text(f"---\n{frontmatter}\n---\n正文\n", encoding="utf-8")
    return path


def test_default_policy_is_both_true(tmp_path: Path) -> None:
    root = tmp_path / "ws" / ".minihns" / "skills"
    _skill(root, "both")

    skill = discover_skills(tmp_path / "ws", {}).skills[0]

    assert skill.model_invocable is True
    assert skill.user_invocable is True


def test_policy_values_accept_the_dsh_boolean_forms(tmp_path: Path) -> None:
    root = tmp_path / "ws" / ".minihns" / "skills"
    _raw_skill(root, "a", "name: a\ndescription: d\ndisable-model-invocation: no")
    _raw_skill(root, "b", "name: b\ndescription: d\nuser-invocable: OFF")
    _raw_skill(root, "c", "name: c\ndescription: d\ndisable-model-invocation: 1")

    skills = {skill.name: skill for skill in discover_skills(tmp_path / "ws", {}).skills}

    assert skills["a"].model_invocable is True
    assert skills["a"].user_invocable is True
    assert skills["b"].user_invocable is False
    assert skills["c"].model_invocable is False


def test_an_invalid_policy_value_drops_the_skill(tmp_path: Path) -> None:
    root = tmp_path / "ws" / ".minihns" / "skills"
    _raw_skill(root, "bad", "name: bad\ndescription: d\ndisable-model-invocation: maybe")

    assert discover_skills(tmp_path / "ws", {}).skills == ()


def test_the_builtin_layer_ships_skill_creator(tmp_path: Path) -> None:
    home = tmp_path / "home"
    root = tmp_path / "ws"
    root.mkdir()

    skills = _discover_skills(root, {"MINIHNS_HOME": str(home)}).skills

    bundled = {skill.name: skill for skill in skills if skill.source == "bundled"}
    assert list(bundled) == ["skill-creator"]
    skill = bundled["skill-creator"]
    assert skill.rank == 600
    assert skill.path.name == "SKILL.md"
    assert skill.path.parent.name == "skill-creator"
    assert skill.path.parent.parent.name == "builtin_skills"
    # 内置技能的描述是对模型可见的触发面，不能是空壳。
    assert "技能" in skill.description


def test_a_project_skill_still_beats_the_builtin_one(tmp_path: Path) -> None:
    home = tmp_path / "home"
    root = tmp_path / "ws"
    _skill(root / ".mini-harness" / "skills", "skill-creator", description="项目版")

    skills = _discover_skills(root, {"MINIHNS_HOME": str(home)}).skills

    winner = next(skill for skill in skills if skill.name == "skill-creator")
    assert winner.rank == 100
    assert winner.source == "project"
    assert winner.description == "项目版"


def test_a_skill_is_only_discovered_once_across_layers(tmp_path: Path) -> None:
    home = tmp_path / "home"
    root = tmp_path / "ws"
    _skill(root / ".mini-harness" / "skills", "skill-creator")

    skills = _discover_skills(root, {"MINIHNS_HOME": str(home)}).skills

    assert _names(skills).count("skill-creator") == 1


def test_a_missing_description_drops_the_skill(tmp_path: Path) -> None:
    root = tmp_path / "ws" / ".minihns" / "skills"
    _raw_skill(root, "nodesc", "name: nodesc")
    (root / "plain.md").write_text("没有 frontmatter\n", encoding="utf-8")

    assert discover_skills(tmp_path / "ws", {}).skills == ()


def test_payload_lists_only_model_invocable(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    root = workspace / ".minihns" / "skills"
    _raw_skill(root, "both", "name: both\ndescription: d")
    _raw_skill(root, "user-only", "name: user-only\ndescription: d\ndisable-model-invocation: on")
    _raw_skill(root, "model-only", "name: model-only\ndescription: d\nuser-invocable: false")

    _cli("run", "-p", "任务", "--provider", "mock", "--fixture", str(HELLO_SCENARIO), cwd=workspace)

    payload = next(
        record["payload"] for record in _chat_log(workspace) if record["type"] == "session/start"
    )
    assert [item["name"] for item in payload["skills"]] == [
        "both",
        "model-only",
        "skill-creator",
    ]


async def test_the_skill_tool_rejects_a_model_disabled_skill(tmp_path: Path) -> None:
    root = tmp_path / "ws" / ".minihns" / "skills"
    _raw_skill(root, "user-only", "name: user-only\ndescription: d\ndisable-model-invocation: on")
    registry = build_registry(None, skills=discover_skills(tmp_path / "ws", {}).skills)

    outcome = await dispatch_call(tmp_path, "skill", {"name": "user-only"}, registry=registry)

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"
    assert "不可由模型调用" in outcome.result.content


def test_commands_only_see_user_invocable(tmp_path: Path) -> None:
    root = tmp_path / "ws" / ".minihns" / "skills"
    _raw_skill(root, "both", "name: both\ndescription: d")
    _raw_skill(root, "user-only", "name: user-only\ndescription: d\ndisable-model-invocation: on")
    _raw_skill(root, "model-only", "name: model-only\ndescription: d\nuser-invocable: false")
    skills = discover_skills(tmp_path / "ws", {}).skills

    assert [command.name for command in command_catalog(skills)] == [
        "skills",
        "skill",
        "plan",
        "todo",
        "goal",
        "both",
        "user-only",
    ]
    assert execute_command("skill", "model-only", _catalog(skills)).ok is False
    listed = execute_command("skills", "", _catalog(skills))
    assert listed is not None and "model-only" not in listed.text


def test_a_root_iterdir_failure_marks_the_discovery_incomplete(
    tmp_path: Path, monkeypatch: object
) -> None:
    workspace = tmp_path / "ws"
    home = tmp_path / "home"
    _skill(workspace / ".minihns" / "skills", "project")
    broken = workspace / ".agents" / "skills"
    broken.mkdir(parents=True)
    _skill(home / "skills", "user")
    original = Path.iterdir

    def fake_iterdir(self: Path):  # type: ignore[no-untyped-def]
        if self == broken:
            raise OSError("permission denied")
        return original(self)

    monkeypatch.setattr(Path, "iterdir", fake_iterdir)  # type: ignore[attr-defined]

    discovery = discover_skills(workspace, {"MINIHNS_HOME": str(home)})

    assert discovery.complete is False
    assert [skill.name for skill in discovery.skills] == ["project", "user"]


def test_incomplete_discovery_reaches_the_payload(tmp_path: Path) -> None:
    _, env = build_session_env(tmp_path, "s-incomplete", FixtureProvider(entries=[]))
    env = replace(env, settings=replace(env.settings, skills_complete=False))

    assert start_session(prompt="任务", entry=ENTRY_RUN, env=env) is None

    payload = read_events(env.log.path)[0].payload
    assert payload["skills_incomplete"] is True


def test_the_catalog_message_warns_about_incomplete_discovery() -> None:
    content = render_catalog_message([], False)

    assert "一个技能都没确认到" in content


def test_merge_skill_layer_overrides_and_adds(tmp_path: Path) -> None:
    base_root = tmp_path / "ws" / ".minihns" / "skills"
    layer_root = tmp_path / "ws" / "preset-skills"
    _skill(base_root, "tdd", description="全局")
    _skill(layer_root, "tdd", description="preset")
    _skill(layer_root, "extra", description="新增")
    base = discover_skills(tmp_path / "ws", {}).skills

    merged, complete = merge_skill_layer(base, [layer_root])

    assert complete is True
    assert {skill.name: skill.description for skill in merged} == {"extra": "新增", "tdd": "preset"}


def test_a_missing_layer_dir_is_an_empty_layer(tmp_path: Path) -> None:
    base = (Skill(name="tdd", description="d", rank=100, path=tmp_path / "tdd.md"),)

    merged, complete = merge_skill_layer(base, [tmp_path / "nope"])

    assert complete is True
    assert [skill.name for skill in merged] == ["tdd"]


def test_an_unreadable_layer_dir_is_incomplete(tmp_path: Path, monkeypatch: object) -> None:
    layer = tmp_path / "layer"
    layer.mkdir()
    original = Path.iterdir

    def fake_iterdir(self: Path):  # type: ignore[no-untyped-def]
        if self == layer:
            raise OSError("permission denied")
        return original(self)

    monkeypatch.setattr(Path, "iterdir", fake_iterdir)  # type: ignore[attr-defined]

    _, complete = merge_skill_layer((), [layer])

    assert complete is False


def test_a_preset_skill_layer_reaches_the_child_only(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    _skill(workspace / ".minihns" / "skills", "tdd", description="全局", body="全局正文")
    layer = workspace / ".minihns" / "preset-skills"
    _skill(layer, "tdd", description="preset", body="preset 正文")
    _skill(layer, "extra", description="子会话独有")
    (workspace / "mini.config.toml").write_text(
        '[subagent]\npreset = "reader"\n\n'
        '[subagent.presets.reader]\ntools = ["read", "glob"]\n'
        '[subagent.presets.reader.skills]\nkind = "filesystem"\n'
        'dirs = [".minihns/preset-skills"]\n',
        encoding="utf-8",
    )
    fixture = workspace / "turns.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "",
                    "finish_reason": "tool_calls",
                    "tool_calls": [{"id": "c1", "name": "subagent", "arguments": {"task": "看"}}],
                },
                {"content": "好", "finish_reason": "stop"},
                {"content": "完", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(fixture),
        cwd=workspace,
    )

    logs: dict[str, Path] = {}
    starts: dict[str, dict[str, Any]] = {}
    for path in workspace.glob("sessions/*.jsonl"):
        records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        payload = next(record["payload"] for record in records if record["type"] == "session/start")
        logs[payload["entry"]] = path
        starts[payload["entry"]] = payload

    def local(payload: dict[str, Any]) -> list[dict[str, Any]]:
        """内置层随包发布，与 preset 分层无关。"""
        return [item for item in payload["skills"] if item["source"] != "bundled"]

    assert {item["name"]: item["description"] for item in local(starts["run"])} == {"tdd": "全局"}
    assert {item["name"]: item["description"] for item in local(starts["subagent"])} == {
        "extra": "子会话独有",
        "tdd": "preset",
    }
    # 摘要带层名：父是 project 根，子是 preset provider 的名字。
    assert {item["name"]: item["source"] for item in local(starts["run"])} == {"tdd": "project"}
    assert {item["name"]: item["source"] for item in local(starts["subagent"])} == {
        "extra": "preset:reader",
        "tdd": "preset:reader",
    }

    def catalog(path: Path) -> list[dict[str, Any]]:
        return [
            record["payload"]
            for record in map(json.loads, path.read_text(encoding="utf-8").splitlines())
            if record["type"] == "user/message"
            and record["payload"].get("source") == "skill-catalog"
        ]

    child_catalog = catalog(logs["subagent"])
    assert child_catalog and "extra" in child_catalog[0]["content"]
    assert "preset" in child_catalog[0]["content"]
    # 子会话结束后父会话回到自己那一层：目录不因 spawn 多出 preset 技能。
    parent_catalog = catalog(logs["run"])
    assert len(parent_catalog) == 1
    assert "extra" not in parent_catalog[0]["content"]


def test_a_missing_preset_skill_directory_starts_the_child_anyway(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    _skill(workspace / ".minihns" / "skills", "tdd", description="全局")
    (workspace / "mini.config.toml").write_text(
        '[subagent]\npreset = "reader"\n\n'
        '[subagent.presets.reader]\ntools = ["read"]\n'
        '[subagent.presets.reader.skills]\nkind = "filesystem"\n'
        'dirs = [".minihns/nope"]\n',
        encoding="utf-8",
    )
    fixture = workspace / "turns.json"
    fixture.write_text(
        json.dumps(
            [
                {
                    "content": "",
                    "finish_reason": "tool_calls",
                    "tool_calls": [{"id": "c1", "name": "subagent", "arguments": {"task": "看"}}],
                },
                {"content": "好", "finish_reason": "stop"},
                {"content": "完", "finish_reason": "stop"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(fixture),
        cwd=workspace,
    )

    child = next(
        record["payload"]
        for path in workspace.glob("sessions/*.jsonl")
        for record in map(json.loads, path.read_text(encoding="utf-8").splitlines())
        if record["type"] == "session/start" and record["payload"].get("entry") == "subagent"
    )
    assert [item["name"] for item in child["skills"]] == ["skill-creator", "tdd"]
    assert "skills_incomplete" not in child
