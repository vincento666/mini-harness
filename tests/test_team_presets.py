"""O1 / D1：成员 preset 的规范源是 `[team.presets.*]`，迁移窗口内双读 `[subagent.presets]`。

判据钉外部可观察值：装配期的失败码、子会话 `session/start` 的 `tools` / `preset` /
`preset_persona`、`team_spawn` 的结果词，以及进程级告警行。旧键的迁移口径（D1）：
没有新表时成员仍按 `[subagent].presets` + `allowed_presets` 派生（与 C-10 逐点相同）；
两表并存时**双读**——v2 优先、v1 只补 `allowed_presets` 白名单内的缺口，v1 每次装配告警一次
deprecated，同名 id 另告警一次 conflict。
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from mini_harness.components import DEFAULT_COMPONENTS, SubagentRequest
from mini_harness.config import (
    ConfigFailure,
    TeamPresetCatalog,
    build_subagent_policy,
    build_team_budget,
    build_team_presets,
    load_config,
)
from mini_harness.events import read_events
from mini_harness.loop.settings import TeamBudget
from mini_harness.provider import FixtureProvider
from mini_harness.tools.subagent import DefaultSubagentPolicy, TeamPresetTable
from tool_harness import build_session_env

DONE: dict[str, Any] = {"content": "算了", "finish_reason": "stop"}

#: 新旧两张表同时存在：`explorer` 同名两版，`legacy` 只在旧表里。
BOTH_TABLES = """
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
persona = "新表"

[subagent]
allowed_presets = ["explorer", "legacy"]

[subagent.presets.explorer]
tools = ["read", "glob", "grep"]
persona = "旧表"

[subagent.presets.legacy]
tools = ["read", "glob"]
"""


def _assemble(
    tmp_path: Path, config: str
) -> tuple[Path, DefaultSubagentPolicy, TeamPresetCatalog, list[dict[str, Any]], list[Any]]:
    """按生产装配的顺序编出成员策略与目录：配置 → 整表 → 目录 → 策略（不建会话）。

    第五项是那条 `build_team_presets` 的告警行：生产里出口是 stderr，这里收成列表。
    """
    path = tmp_path / "mini.config.toml"
    path.write_text(config, encoding="utf-8")
    values = load_config(path)
    assert not isinstance(values, ConfigFailure), values
    warnings: list[Any] = []
    table = build_team_presets(
        values.get("team"), legacy=values.get("subagent"), on_warning=warnings.append
    )
    assert isinstance(table, TeamPresetTable), table
    events: list[dict[str, Any]] = []
    catalog = TeamPresetCatalog(path, allowed=table.ids(), table=table, on_event=events.append)
    policy = build_subagent_policy(values.get("subagent"), team_presets=catalog)
    assert isinstance(policy, DefaultSubagentPolicy), policy
    return path, policy, catalog, events, warnings


def _lead(tmp_path: Path, policy: DefaultSubagentPolicy) -> Any:
    """一个父会话：委派策略换成刚从配置编出的那一份，其余用测试默认组合。"""
    _, parent = build_session_env(
        tmp_path,
        "s-lead",
        FixtureProvider(entries=[DONE]),
        components=replace(DEFAULT_COMPONENTS, subagent=policy),
    )
    return parent


def _spawn_member(parent: Any, preset: str) -> Any:
    """建一名成员：`spawn_member` 立刻返回，成员在后台跨轮存活（C-10）。"""
    return parent.components.subagent.spawn_member(
        SubagentRequest(task="读 AGENTS.md 首段", preset=preset, name="scout"),
        parent,
        parent_tool_call_id="c1",
    )


async def _stop_members(parent: Any) -> None:
    tasks = list(parent.delegation.member_tasks.values())
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


async def _child_start(tmp_path: Path) -> dict[str, Any]:
    """等成员的 `session/start` 落盘再读：后台起跑，不按固定次序等待整轮。"""
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        paths = [path for path in sorted(tmp_path.glob("*.jsonl")) if path.stem != "s-lead"]
        if len(paths) == 1:
            records = read_events(paths[0])
            if isinstance(records, list):
                start = next((record for record in records if record.type == "session/start"), None)
                if start is not None:
                    return dict(start.payload)
        await asyncio.sleep(0.01)
    raise AssertionError("成员没有写出 session/start")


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


def test_a_model_on_the_legacy_table_is_a_migration_hint() -> None:
    """`[subagent.presets.*].model` 是迁移提示：码与原文都钉死，`detail` 指向新表。"""
    result = build_subagent_policy(
        {"presets": {"explorer": {"tools": ["read"], "model": "deepseek-chat"}}}
    )

    assert isinstance(result, ConfigFailure)
    assert result.code == "CONFIG_INVALID_VALUE"
    assert result.detail == (
        "[subagent.presets.explorer] 不接受 model：成员模型写在 "
        "[team.presets.explorer].model，[subagent.presets] 只服务普通 subagent"
    )


# --- 2. 两表并存时的双读与优先级（seam ② / ⑦，D1） ------------------------


def test_the_legacy_table_warns_deprecated_with_its_ids(tmp_path: Path) -> None:
    """v1 仍可用但标 deprecated：装配期一行告警，列出它的全部 id 与去向。"""
    _, _, _, _, warnings = _assemble(tmp_path, BOTH_TABLES)

    deprecated = [warning for warning in warnings if warning["event"] == "config.preset_deprecated"]

    assert len(deprecated) == 1
    assert deprecated[0]["key"] == "[subagent.presets]"
    assert deprecated[0]["presets"] == ["explorer", "legacy"]
    assert deprecated[0]["replacement"] == "[team.presets]"


def test_a_preset_defined_in_both_tables_warns_and_the_new_table_wins(tmp_path: Path) -> None:
    """同名 id 两处都有：整表里是 v2 那一条，另有一行 conflict 告警。"""
    _, _, catalog, _, warnings = _assemble(tmp_path, BOTH_TABLES)

    entry = catalog.snapshot().entries["explorer"]

    assert entry.persona == "新表"
    assert entry.tools == ("read",)
    conflicts = [warning for warning in warnings if warning["event"] == "config.preset_conflict"]
    assert [warning["preset"] for warning in conflicts] == ["explorer"]
    assert conflicts[0]["winner"] == "[team.presets]"


@pytest.mark.asyncio
async def test_a_legacy_only_preset_still_derives_a_member(tmp_path: Path) -> None:
    """迁移窗口：v1 独有、且在 v1 白名单里的 id 仍能派生，工具面取自旧表那一条。"""
    _, policy, _, _, _ = _assemble(tmp_path, BOTH_TABLES)
    parent = _lead(tmp_path, policy)
    try:
        outcome = _spawn_member(parent, "legacy")

        assert outcome.status == "ok"
        start = await _child_start(tmp_path)
        assert start["preset"] == "legacy"
        assert start["tools"] == ["read", "glob"]
        assert "preset_persona" not in start
    finally:
        await _stop_members(parent)


@pytest.mark.asyncio
async def test_a_legacy_id_outside_allowed_presets_is_not_selectable(tmp_path: Path) -> None:
    """双读不扩大授权：v1 的 id 仍要过 `[subagent] allowed_presets` 这道白名单。"""
    _, policy, _, _, _ = _assemble(
        tmp_path,
        BOTH_TABLES.replace(
            'allowed_presets = ["explorer", "legacy"]', 'allowed_presets = ["explorer"]'
        ),
    )
    parent = _lead(tmp_path, policy)
    try:
        refused = _spawn_member(parent, "legacy")

        assert refused.status == "invalid_args"
        assert refused.detail == "未知的 preset：legacy"
        assert len([path for path in tmp_path.glob("*.jsonl") if path.stem != "s-lead"]) == 0
    finally:
        await _stop_members(parent)


def test_a_reload_keeps_the_legacy_fallback(tmp_path: Path) -> None:
    """热重载的候选也双读：改旧表里的 `legacy` 就换整表，v1 缺口不会在重载后消失。"""
    path, _, catalog, events, _ = _assemble(tmp_path, BOTH_TABLES)
    before = catalog.snapshot()

    path.write_text(
        BOTH_TABLES.replace('tools = ["read", "glob"]\n', 'tools = ["read", "grep"]\n'),
        encoding="utf-8",
    )
    after = catalog.snapshot()

    assert after.revision != before.revision
    assert after.entries["legacy"].tools == ("read", "grep")
    assert [event["outcome"] for event in events] == ["applied"]


def test_no_legacy_table_warns_nothing(tmp_path: Path) -> None:
    """只有 v2 时没有迁移告警：这套形状是规范名，不是弃用项。"""
    _, _, _, _, warnings = _assemble(tmp_path, '[team.presets.explorer]\ntools = ["read"]\n')

    assert warnings == []


def test_a_bad_legacy_entry_fails_the_same_way_with_or_without_the_new_table() -> None:
    """双读不引入第二套校验：同一张坏 v1 表在两个入口给同一个码与同一句话。"""
    legacy: dict[str, Any] = {
        "allowed_presets": ["legacy"],
        "presets": {"legacy": {"tools": ["nope"]}},
    }

    alone = build_subagent_policy(legacy)
    both = build_team_presets(
        {"presets": {"explorer": {"tools": ["read"]}}}, legacy=legacy, on_warning=None
    )

    assert isinstance(alone, ConfigFailure)
    assert isinstance(both, ConfigFailure)
    assert (both.code, both.detail) == (alone.code, alone.detail)


def test_a_legacy_only_config_still_warns_but_keeps_the_old_path() -> None:
    """没有 v2 表：不造合并表（C-10 的回落路径逐点不变），但 v1 照样标 deprecated。"""
    warnings: list[Any] = []
    table = build_team_presets(
        None,
        legacy={"presets": {"reader": {"tools": ["read"]}}, "allowed_presets": ["reader"]},
        on_warning=warnings.append,
    )

    assert table is None
    assert [warning["event"] for warning in warnings] == ["config.preset_deprecated"]


def test_a_non_dict_legacy_presets_is_dropped_without_a_second_failure() -> None:
    """v1 的 `presets` 不是表：双读只丢缺口，不抛错、不造第二套失败，合并表只剩 v2。"""
    warnings: list[Any] = []
    table = build_team_presets(
        {"presets": {"explorer": {"tools": ["read"]}}},
        legacy={"presets": ["not", "a", "table"], "allowed_presets": ["legacy"]},
        on_warning=warnings.append,
    )

    assert isinstance(table, TeamPresetTable), table
    assert list(table.entries) == ["explorer"]
    # 说不清 v1 有什么 id 就不发 deprecated：告警要能列出全部 id 才有用。
    assert warnings == []


def test_a_non_list_legacy_allowed_presets_is_dropped_and_warns_once() -> None:
    """v1 的 `allowed_presets` 不是数组：同样只剩 v2 条目，deprecated 仍只发一次。"""
    warnings: list[Any] = []
    table = build_team_presets(
        {"presets": {"explorer": {"tools": ["read"]}}},
        legacy={"presets": {"legacy": {"tools": ["read"]}}, "allowed_presets": "legacy"},
        on_warning=warnings.append,
    )

    assert isinstance(table, TeamPresetTable), table
    assert list(table.entries) == ["explorer"]
    assert [warning["event"] for warning in warnings] == ["config.preset_deprecated"]


@pytest.mark.asyncio
async def test_a_broken_new_table_keeps_the_last_good_table(tmp_path: Path) -> None:
    """新表写坏：按 `_candidate` 保持上一张表（MUST NOT 回落旧键表），并按版本记一行。"""
    path, policy, _, events, _ = _assemble(tmp_path, BOTH_TABLES)
    parent = _lead(tmp_path, policy)
    try:
        path.write_text(
            BOTH_TABLES.replace(
                'tools = ["read"]\npersona = "新表"', 'tools = ["nope"]\npersona = "新表"'
            ),
            encoding="utf-8",
        )
        outcome = _spawn_member(parent, "explorer")

        assert outcome.status == "ok"
        start = await _child_start(tmp_path)
        # 旧表 `explorer` 是 read/glob/grep；派生拿到的仍是上一张新表的 read。
        assert start["tools"] == ["read"]
        assert len(events) == 1
        assert events[0]["outcome"] == "rejected"
        assert "nope" in events[0]["detail"]
    finally:
        await _stop_members(parent)
