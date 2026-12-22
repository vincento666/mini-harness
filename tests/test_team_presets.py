"""O1：成员 preset 的配置源是 `[team.presets.*]`（seam ② / ⑦）。

判据钉外部可观察值：装配期的失败码、子会话 `session/start` 的 `tools` / `preset` /
`preset_persona`、`team_spawn` 的结果词。旧键的迁移口径也在这里判：没有新表时成员仍按
`[subagent].presets` + `allowed_presets` 派生（与 C-10 逐点相同），一旦写了新表就只认它。
"""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

import pytest

from cli_blackbox import _cli
from mini_harness.config import (
    ConfigFailure,
    build_subagent_policy,
    build_team_budget,
    build_team_presets,
)
from mini_harness.events import LogReadFailure, read_events
from mini_harness.loop.settings import TeamBudget
from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.host import HostSession, HostState, create_session, stop_members
from mini_harness.tools import ToolRegistry
from mini_harness.tools.subagent import TeamPresetTable
from mini_harness.tools.team_messaging import team_tool_definitions
from paths import HELLO_SCENARIO
from tool_harness import dispatch_call

DONE: dict[str, Any] = {"content": "算了", "finish_reason": "stop"}

#: 成员 preset 的规范源：一张 Team 自己的部署表。
TEAM_TABLE = """
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
persona = "只读"
"""


def _lead(tmp_path: Path, config: str) -> tuple[HostState, HostSession]:
    """把配置写进 Lead 的工作区根，再按生产装配路径建一个已接 Team 的宿主会话。"""
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "mini.config.toml").write_text(config, encoding="utf-8")
    fixture = tmp_path / "turns.json"
    fixture.write_text(json.dumps([DONE, DONE, DONE, DONE]), encoding="utf-8")
    state = HostState(
        defaults=AssemblyRequest(
            workspace=str(workspace),
            provider="mock",
            fixture=str(fixture),
            session_dir=str(tmp_path / "sessions"),
            approval="auto",
            team_enabled=True,
        ),
        allow_auto_approval=True,
    )
    handle = create_session(state, state.defaults, {})
    assert isinstance(handle, HostSession)
    return state, handle


def _spawn(lead: HostSession, name: str, preset: str | None) -> Any:
    arguments: dict[str, Any] = {"name": name, "task": "读 AGENTS.md 首段"}
    if preset is not None:
        arguments["preset"] = preset
    return dispatch_call(
        Path(lead.env.settings.workspace),
        "team_spawn",
        arguments,
        registry=ToolRegistry(team_tool_definitions()),
        session=lead.env,
    )


async def _wait_start(path: Path, *, timeout: float = 5.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        records = read_events(path)
        if not isinstance(records, LogReadFailure):
            start = next((record for record in records if record.type == "session/start"), None)
            if start is not None:
                return dict(start.payload)
        await asyncio.sleep(0.01)
    raise AssertionError("子会话没有写出 session/start")


# --- 1. 配置源（seam ②） ---------------------------------------------------


def test_the_team_presets_table_is_accepted_and_compiled() -> None:
    """`[team.presets.*]` 不再是未知键；条目按 tools/persona 编译成一张表。"""
    table = build_team_presets({"presets": {"explorer": {"tools": ["read"], "persona": "只读"}}})

    assert isinstance(table, TeamPresetTable)
    assert table.ids() == ("explorer",)
    assert table.entries["explorer"].persona == "只读"
    assert table.entries["explorer"].registry.lookup("read") is not None
    # `[team]` 段的未知键校验也要认 `presets`（C-10 落地时它是 CONFIG_UNKNOWN_KEY）。
    assert build_team_budget({"presets": {"explorer": {"tools": ["read"]}}}) == TeamBudget()


@pytest.mark.parametrize(
    ("presets", "code", "key"),
    [
        ({"explorer": {"tools": ["nope"]}}, "CONFIG_INVALID_VALUE", "nope"),
        ({"explorer": {"tools": ["read"], "extra": 1}}, "CONFIG_UNKNOWN_KEY", "extra"),
        ({"explorer": {"tools": "read"}}, "CONFIG_INVALID_VALUE", "tools"),
        ({"": {"tools": ["read"]}}, "CONFIG_INVALID_VALUE", "id"),
        ("explorer", "CONFIG_INVALID_VALUE", "presets"),
    ],
)
def test_bad_team_presets_are_config_failures(presets: Any, code: str, key: str) -> None:
    """整张表一把尺：未知键、坏工具名、坏形状都在装配期拒绝，且给出键路径。"""
    result = build_team_presets({"presets": presets})

    assert isinstance(result, ConfigFailure), presets
    assert result.code == code, (presets, result.code)
    assert key in result.detail, (presets, result.detail)


def test_no_team_presets_table_keeps_the_feature_off() -> None:
    """没有这张表就是特性关闭：装配不需要造一张空表。"""
    assert build_team_presets(None) is None
    assert build_team_presets({"enabled": True}) is None


def test_a_model_field_is_compiled_into_the_team_table() -> None:
    """D4：成员表的 `model` 是静态绑定；只改它也换 revision（快照事实变了）。"""
    table = build_team_presets(
        {"presets": {"explorer": {"tools": ["read"], "model": "deepseek-chat"}}}
    )

    assert isinstance(table, TeamPresetTable)
    assert table.entries["explorer"].model == "deepseek-chat"
    assert table.facts()["explorer"]["model"] == "deepseek-chat"
    other = build_team_presets(
        {"presets": {"explorer": {"tools": ["read"], "model": "deepseek-reasoner"}}}
    )
    assert isinstance(other, TeamPresetTable)
    assert other.revision != table.revision


def test_a_model_field_under_subagent_presets_is_a_migration_hint() -> None:
    """旧键不静默丢弃：模型位只属于成员表，写在 `[subagent.presets]` 是迁移提示。"""
    result = build_subagent_policy(
        {"presets": {"explorer": {"tools": ["read"], "model": "deepseek-chat"}}}
    )

    assert isinstance(result, ConfigFailure)
    assert result.code == "CONFIG_INVALID_VALUE"
    assert "[team.presets.explorer]" in result.detail


def test_a_team_model_must_be_a_non_blank_string() -> None:
    """空串、纯空白、非字符串都是 `CONFIG_INVALID_VALUE`，`detail` 点名那一档 preset。"""
    for bad in ("", "   ", 3, ["deepseek-chat"]):
        failure = build_team_presets(
            {"presets": {"explorer": {"tools": ["read"], "model": bad}}}, provider="deepseek"
        )

        assert isinstance(failure, ConfigFailure), bad
        assert failure.code == "CONFIG_INVALID_VALUE", bad
        assert "explorer" in failure.detail, bad


def test_a_team_model_binding_under_mock_is_a_config_failure() -> None:
    """mock 没有端点，模型名在那里没有意义：直接失败，MUST NOT 静默忽略。"""
    config = {"presets": {"explorer": {"tools": ["read"], "model": "deepseek-chat"}}}

    failure = build_team_presets(config, provider="mock")

    assert isinstance(failure, ConfigFailure)
    assert failure.code == "CONFIG_INVALID_VALUE"
    assert "explorer" in failure.detail
    # 同一份配置换个真 provider 就合法：这条判据钉的是「mock 才失败」。
    assert isinstance(build_team_presets(config, provider="deepseek"), TeamPresetTable)


def test_the_cli_refuses_a_team_model_under_mock(tmp_path: Path) -> None:
    """装配期失败：退出码 2、`INVALID_ARGUMENT` 面上、`sessions/` 里没有新日志。"""
    (tmp_path / "mini.config.toml").write_text(
        '[team]\nenabled = true\n\n[team.presets.explorer]\ntools = ["read"]\n'
        'model = "deepseek-chat"\n',
        encoding="utf-8",
    )

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2, result.stderr
    assert "INVALID_ARGUMENT" in result.stderr
    assert "mock" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


def test_the_cli_points_a_subagent_model_at_the_team_table(tmp_path: Path) -> None:
    """旧键不是未知键：`[subagent.presets].model` 的失败理由必须是迁移提示。"""
    (tmp_path / "mini.config.toml").write_text(
        '[subagent.presets.explorer]\ntools = ["read"]\nmodel = "deepseek-chat"\n',
        encoding="utf-8",
    )

    result = _cli(
        "run",
        "-p",
        "任务",
        "--provider",
        "mock",
        "--fixture",
        str(HELLO_SCENARIO),
        "--yes",
        cwd=tmp_path,
    )

    assert result.returncode == 2, result.stderr
    assert "[team.presets.explorer]" in result.stderr
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []


# --- 2. 成员派生（seam ⑦） -------------------------------------------------


async def test_a_member_uses_the_team_presets_table(tmp_path: Path) -> None:
    """成员的工具面、persona 与 `preset` 都来自 `[team.presets.*]`，不再看 `[subagent]`。"""
    state, lead = _lead(tmp_path, TEAM_TABLE)

    result = await _spawn(lead, "scout", "explorer")

    assert result.result.outcome == "OK"
    session_id = result.result.meta["member"]["session_id"]
    start = await _wait_start(tmp_path / "sessions" / f"{session_id}.jsonl")
    assert start["tools"] == ["read"]
    assert start["preset"] == "explorer"
    assert start["preset_persona"] == "只读"
    await stop_members(state, root_session_id=lead.log.session_id)


async def test_the_team_table_wins_over_the_subagent_table(tmp_path: Path) -> None:
    """两张表并存时，成员只认 Team 表；`[subagent]` 表继续服务普通 subagent。"""
    state, lead = _lead(
        tmp_path,
        """
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]

[subagent]
allowed_presets = ["explorer"]

[subagent.presets.explorer]
tools = ["read", "glob"]
""",
    )

    result = await _spawn(lead, "scout", "explorer")

    assert result.result.outcome == "OK"
    session_id = result.result.meta["member"]["session_id"]
    start = await _wait_start(tmp_path / "sessions" / f"{session_id}.jsonl")
    assert start["tools"] == ["read"]
    await stop_members(state, root_session_id=lead.log.session_id)


async def test_a_member_without_a_team_table_maps_the_subagent_table(tmp_path: Path) -> None:
    """旧键不静默丢弃：没有 `[team.presets.*]` 时成员仍按 C-10 的 `[subagent]` 白名单派生。"""
    state, lead = _lead(
        tmp_path,
        """
[team]
enabled = true

[subagent]
allowed_presets = ["explorer"]

[subagent.presets.explorer]
tools = ["read", "glob"]
""",
    )

    result = await _spawn(lead, "scout", "explorer")

    assert result.result.outcome == "OK"
    session_id = result.result.meta["member"]["session_id"]
    start = await _wait_start(tmp_path / "sessions" / f"{session_id}.jsonl")
    assert {"read", "glob"} <= set(start["tools"])
    assert start["preset"] == "explorer"
    await stop_members(state, root_session_id=lead.log.session_id)


async def test_a_preset_outside_the_team_table_is_refused(tmp_path: Path) -> None:
    """Team 表存在时，`[subagent]` 里的 id 不再能选：结果是 `TOOL_ARGS_INVALID`，不是配置失败。"""
    state, lead = _lead(
        tmp_path,
        """
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]

[subagent]
allowed_presets = ["writer"]

[subagent.presets.writer]
tools = ["write"]
""",
    )

    result = await _spawn(lead, "scout", "writer")

    assert result.result.outcome == "TOOL_ARGS_INVALID"
    assert "writer" in result.result.content
    assert state.children == {}
    # 只有 Lead 自己那份日志：被拒的派生不建子日志。
    assert len(list((tmp_path / "sessions").glob("*.jsonl"))) == 1
