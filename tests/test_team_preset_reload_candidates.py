"""热重载的候选与授权场次：非法表、缺失文件、授权冻结、新增 id。

派生与快照的场次在 `test_team_preset_hot_reload.py`；本文件只压「候选被拒绝之后
派生照旧、日志恰好一行」与授权边界，辅助函数与那一份共用。
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from mini_harness.session.host import stop_members
from test_team_preset_hot_reload import (
    _config_path,
    _lead,
    _reload_lines,
    _spawn,
    _spawn_ok,
    _tools_start,
    _wait_start,
    _write,
)

# --- 2. 非法候选保持旧表、只记一行（seam ⑦ / 进程日志） ---------------------


@pytest.mark.parametrize(
    ("body", "code"),
    [
        (
            '[team]\nenabled = true\n\n[team.presets.explorer]\ntools = ["read", "nope"]\n',
            "CONFIG_INVALID_VALUE",
        ),
        ("[team]\nenabled = true\n\n[team.presets.explorer]\ntools = [\n", "CONFIG_INVALID_TOML"),
        (
            "[team]\nenabled = true\n\n[team.presets.explorer]\ntools = []\nextra = 1\n",
            "CONFIG_UNKNOWN_KEY",
        ),
    ],
)
async def test_an_invalid_candidate_keeps_the_old_table_and_logs_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], body: str, code: str
) -> None:
    """整表拒绝：好条目也不生效，派生按旧表继续；同一内容版本只一行 rejected。"""
    state, lead = _lead(tmp_path)
    first = await _spawn_ok(lead, "first", "explorer")
    await _wait_start(first, tmp_path)
    before = _tools_start(first, tmp_path)
    capsys.readouterr()

    _write(tmp_path, body)
    second = await _spawn_ok(lead, "second", "explorer")
    third = await _spawn_ok(lead, "third", "explorer")
    await _wait_start(second, tmp_path)
    await _wait_start(third, tmp_path)

    assert _tools_start(second, tmp_path) == before
    assert _tools_start(third, tmp_path) == before
    rejected = [event for event in _reload_lines(capsys) if event["outcome"] == "rejected"]
    assert len(rejected) == 1
    assert rejected[0]["code"] == code
    assert rejected[0]["active_revision"]
    assert rejected[0]["candidate_hash"]
    await stop_members(state, root_session_id=lead.log.session_id)


async def test_a_touch_without_a_content_change_logs_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """同一份字节不重复记：只改 mtime 的重载是零行。"""
    state, lead = _lead(tmp_path)
    await _spawn_ok(lead, "first", "explorer")
    capsys.readouterr()

    path = _config_path(tmp_path)
    os.utime(path, (time.time() + 5, time.time() + 5))
    second = await _spawn_ok(lead, "second", "explorer")
    await _wait_start(second, tmp_path)

    assert _reload_lines(capsys) == []
    await stop_members(state, root_session_id=lead.log.session_id)


async def test_a_missing_config_file_keeps_the_old_table(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """运行中删掉配置文件：拒绝、旧表继续，该次派生照旧成功。"""
    state, lead = _lead(tmp_path)
    first = await _spawn_ok(lead, "first", "explorer")
    await _wait_start(first, tmp_path)
    before = _tools_start(first, tmp_path)
    capsys.readouterr()

    _config_path(tmp_path).unlink()
    second = await _spawn_ok(lead, "second", "explorer")
    await _wait_start(second, tmp_path)

    assert _tools_start(second, tmp_path) == before
    rejected = [event for event in _reload_lines(capsys) if event["outcome"] == "rejected"]
    assert len(rejected) == 1
    assert rejected[0]["code"] == "CONFIG_NOT_FOUND"
    await stop_members(state, root_session_id=lead.log.session_id)


async def test_a_mock_candidate_with_a_model_rejects_the_whole_table(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """重载候选与装配期同一把尺：mock 下写 `model` 整表拒绝，旧表与已派生成员都不动。

    `_lead` 以 `provider = mock` 装配，候选里的 `model` 没有可生效的端点。装配期的同一
    判据在 `test_team_presets.py`；这里钉的是**重载路径**——少了这条，候选会静默接受
    非法键（规范：`specs/config-layering/spec.md`「热重载候选 SHALL 用同一把尺」）。
    """
    state, lead = _lead(tmp_path)
    catalog = lead.env.components.subagent.team_presets
    assert catalog is not None
    old_revision = catalog.revision
    first = await _spawn_ok(lead, "first", "explorer")
    first_start = await _wait_start(first, tmp_path)
    before = _tools_start(first, tmp_path)
    capsys.readouterr()

    # 候选同时带一个合法改动（多一个 `glob`）与一个非法键（mock 下的 `model`）。
    _write(
        tmp_path,
        '[team]\nenabled = true\n\n[team.presets.explorer]\ntools = ["read", "glob"]\n'
        'model = "deepseek-chat"\n',
    )
    second = await _spawn_ok(lead, "second", "explorer")
    third = await _spawn_ok(lead, "third", "explorer")
    await _wait_start(second, tmp_path)
    await _wait_start(third, tmp_path)

    # 整表拒绝：合法的那半也不生效，旧表继续。
    assert catalog.revision == old_revision
    assert _tools_start(second, tmp_path) == before
    assert _tools_start(third, tmp_path) == before
    # 已派生成员不受影响：它的 `session/start` 事实逐字不变。
    assert await _wait_start(first, tmp_path) == first_start
    lines = _reload_lines(capsys)
    assert len(lines) == 1
    assert lines[0]["outcome"] == "rejected"
    assert lines[0]["code"] == "CONFIG_INVALID_VALUE"
    assert "mock" in lines[0]["detail"] and "explorer" in lines[0]["detail"]
    assert lines[0]["active_revision"] == old_revision
    await stop_members(state, root_session_id=lead.log.session_id)


# --- 3. 授权冻结（seam ⑦） -------------------------------------------------


async def test_a_deleted_authorized_preset_rejects_the_whole_table(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """删掉装配期已授权的 id：整表拒绝，派生仍按旧内容成功。"""
    state, lead = _lead(tmp_path)
    await _spawn_ok(lead, "first", "explorer")
    capsys.readouterr()

    _write(
        tmp_path,
        '[team]\nenabled = true\n\n[team.presets.writer]\ntools = ["write"]\n',
    )
    second = await _spawn_ok(lead, "second", "explorer")
    await _wait_start(second, tmp_path)

    assert "read" in _tools_start(second, tmp_path)
    rejected = [event for event in _reload_lines(capsys) if event["outcome"] == "rejected"]
    assert len(rejected) == 1
    assert "explorer" in rejected[0]["detail"]
    await stop_members(state, root_session_id=lead.log.session_id)


async def test_a_new_preset_is_selectable_only_by_a_new_lead(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """新增 id 当前 Lead 不可选；新 Lead 会话把它纳入装配期集合后可以选。"""
    state, lead = _lead(tmp_path)
    await _spawn_ok(lead, "first", "explorer")
    capsys.readouterr()

    _write(
        tmp_path,
        "[team]\nenabled = true\n\n"
        '[team.presets.explorer]\ntools = ["read"]\n\n'
        '[team.presets.reviewer]\ntools = ["read"]\n',
    )
    refused = await _spawn(lead, "second", "reviewer")

    assert refused.result.outcome == "TOOL_ARGS_INVALID"
    assert len(state.children) == 1

    # 新 Lead 会话：装配期 A0 含 reviewer，因此可以选中。
    state2, lead2 = _lead(
        tmp_path,
        "[team]\nenabled = true\n\n"
        '[team.presets.explorer]\ntools = ["read"]\n\n'
        '[team.presets.reviewer]\ntools = ["read"]\n',
    )
    session_id = await _spawn_ok(lead2, "reviewer-1", "reviewer")
    await _wait_start(session_id, tmp_path)
    await stop_members(state2, root_session_id=lead2.log.session_id)
    await stop_members(state, root_session_id=lead.log.session_id)


# --- 5. 快照身份与原子交换（seam ⑦） ---------------------------------------
