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

from mini_harness.config import (
    ConfigFailure,
    build_team_budget,
)
from mini_harness.config.assembly import build_team_presets
from mini_harness.events import LogReadFailure, read_events
from mini_harness.loop.settings import TeamBudget
from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.host import HostSession, HostState, create_session
from mini_harness.tools import ToolRegistry
from mini_harness.tools.subagent import TeamPresetTable
from mini_harness.tools.team_messaging import team_tool_definitions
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
