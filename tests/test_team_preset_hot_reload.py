"""热重载：成员派生门懒检查 `[team.presets.*]`，整表校验、整表交换、失败保持旧表。

判据钉外部可观察值：子会话 `session/start.tools` / `components[subagent].config_hash`、
`team_spawn` 的结果词、stderr 上的 `team.presets.reload` 行数与字段。seam ⑦（委派）为主，
日志两条（去重）借 ⑥ 的进程侧观察。运行中成员不回读：`model/request.tools` 在
`idle` 唤醒的新轮里仍是派生时的值。
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from pathlib import Path
from typing import Any

import pytest

from mini_harness.events import LogReadFailure, read_events
from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.host import (
    HostSession,
    HostState,
    create_session,
    roster_of,
    stop_members,
)
from mini_harness.tools import ToolRegistry
from mini_harness.tools.team_messaging import team_tool_definitions
from tool_harness import dispatch_call

DONE: dict[str, Any] = {"content": "算了", "finish_reason": "stop"}

#: 一条只读 preset：改 tool 面就是一次可观察的重载。
READ_ONLY = '[team]\nenabled = true\n\n[team.presets.explorer]\ntools = ["read"]\n'

#: 同一条 preset 加一个工具：合法的新表。
READ_GLOB = '[team]\nenabled = true\n\n[team.presets.explorer]\ntools = ["read", "glob"]\n'


def _config_path(tmp_path: Path) -> Path:
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    return workspace / "mini.config.toml"


def _write(tmp_path: Path, body: str) -> None:
    _config_path(tmp_path).write_text(body, encoding="utf-8")


def _lead(tmp_path: Path, body: str = READ_ONLY) -> tuple[HostState, HostSession]:
    _write(tmp_path, body)
    fixture = tmp_path / "turns.json"
    fixture.write_text(json.dumps([DONE] * 12), encoding="utf-8")
    state = HostState(
        defaults=AssemblyRequest(
            workspace=str(tmp_path / "workspace"),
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


async def _spawn_ok(lead: HostSession, name: str, preset: str | None) -> str:
    result = await _spawn(lead, name, preset)
    assert result.result.outcome == "OK", result.result
    return str(result.result.meta["member"]["session_id"])


def _records(session_id: str, tmp_path: Path) -> list[Any]:
    records = read_events(tmp_path / "sessions" / f"{session_id}.jsonl")
    assert not isinstance(records, LogReadFailure)
    return list(records)


async def _wait_start(session_id: str, tmp_path: Path, *, timeout: float = 5.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        records = read_events(tmp_path / "sessions" / f"{session_id}.jsonl")
        if not isinstance(records, LogReadFailure):
            start = next((record for record in records if record.type == "session/start"), None)
            if start is not None:
                return dict(start.payload)
        await asyncio.sleep(0.01)
    raise AssertionError(f"子会话 {session_id} 没有写出 session/start")


async def _wait_turns(session_id: str, tmp_path: Path, turns: int) -> None:
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        if (
            sum(1 for record in _records(session_id, tmp_path) if record.type == "turn/start")
            >= turns
        ):
            return
        await asyncio.sleep(0.01)
    raise AssertionError(f"子会话 {session_id} 没有跑到第 {turns} 轮")


def _reload_lines(capsys: pytest.CaptureFixture[str]) -> list[dict[str, Any]]:
    """stderr 上的 `team.presets.reload` 行（每行一条 JSON；别的输出忽略）。"""
    events: list[dict[str, Any]] = []
    for line in capsys.readouterr().err.splitlines():
        if not line.startswith("{"):
            continue
        payload = json.loads(line)
        if payload.get("event") == "team.presets.reload":
            events.append(payload)
    return events


def _tools_start(session_id: str, tmp_path: Path) -> list[str]:
    start = next(
        record.payload
        for record in _records(session_id, tmp_path)
        if record.type == "session/start"
    )
    tools = start["tools"]
    assert isinstance(tools, list)
    return list(tools)


# --- 1. 下一次派生用新表（seam ⑦） -----------------------------------------


async def test_a_legal_reload_only_affects_the_next_derivation(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """改一条 preset 的 tools：新成员拿到新表，老成员与子日志逐字不变。"""
    state, lead = _lead(tmp_path)
    first = await _spawn_ok(lead, "first", "explorer")
    await _wait_start(first, tmp_path)
    before = _tools_start(first, tmp_path)
    assert "glob" not in before
    capsys.readouterr()

    _write(tmp_path, READ_GLOB)
    second = await _spawn_ok(lead, "second", "explorer")
    await _wait_start(second, tmp_path)

    assert "glob" in _tools_start(second, tmp_path)
    assert _tools_start(first, tmp_path) == before
    applied = [event for event in _reload_lines(capsys) if event["outcome"] == "applied"]
    assert len(applied) == 1
    assert applied[0]["old_revision"] != applied[0]["new_revision"]
    assert applied[0]["presets"] == 1
    await stop_members(state, root_session_id=lead.log.session_id)


# --- 2. 非法候选保持旧表、只记一行（seam ⑦ / 进程日志） ---------------------


@pytest.mark.parametrize(
    ("body", "code"),
    [
        (
            '[team]\nenabled = true\n\n[team.presets.explorer]\ntools = ["read", "nope"]\n',
            "UNKNOWN_TOOL_NAME",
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


# --- 4. 运行中成员不回读（seam ⑦） -----------------------------------------


async def test_a_member_and_its_idle_wake_up_never_reload(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """成员派生后连改两次表：它的两轮 `model/request.tools` 都还是派生时的工具面。"""
    state, lead = _lead(tmp_path)
    member = await _spawn_ok(lead, "member", "explorer")
    await _wait_start(member, tmp_path)
    await _wait_turns(member, tmp_path, 1)
    before = _tools_start(member, tmp_path)

    _write(tmp_path, READ_GLOB)
    assert (await _spawn_ok(lead, "other", "explorer")) != member
    _write(
        tmp_path,
        '[team]\nenabled = true\n\n[team.presets.explorer]\ntools = ["read", "glob", "grep"]\n',
    )
    assert (await _spawn_ok(lead, "another", "explorer")) != member

    assert state.team.deliver(sender=lead.env, target="member", content="再来一轮").outcome == "OK"
    await _wait_turns(member, tmp_path, 2)

    requested = [
        list(record.payload["tools"])
        for record in _records(member, tmp_path)
        if record.type == "model/request"
    ]
    assert requested, "成员没有发出模型请求"
    for tools in requested:
        assert "glob" not in tools and "grep" not in tools
    assert set(before) <= set(requested[-1])
    await stop_members(state, root_session_id=lead.log.session_id)


# --- 5. 快照身份与原子交换（seam ⑦） ---------------------------------------


async def test_the_child_component_hash_follows_the_snapshot(tmp_path: Path) -> None:
    """子会话的 `components[subagent].config_hash` 就是这次派生的表 revision。"""
    state, lead = _lead(tmp_path)
    first = await _spawn_ok(lead, "first", "explorer")
    first_start = await _wait_start(first, tmp_path)
    _write(tmp_path, READ_GLOB)
    second = await _spawn_ok(lead, "second", "explorer")
    second_start = await _wait_start(second, tmp_path)

    def component_hash(payload: dict[str, Any]) -> str:
        components = payload["components"]
        assert isinstance(components, list)
        return str(
            next(item for item in components if item["id"] == "subagent/presets")["config_hash"]
        )

    assert component_hash(first_start) != component_hash(second_start)
    await stop_members(state, root_session_id=lead.log.session_id)


async def test_a_reload_publishes_a_whole_table_and_never_mutates_the_old_one(
    tmp_path: Path,
) -> None:
    """交换点是一整张新表：旧对象事后逐字不变，两张表的条目各自完整。"""
    state, lead = _lead(tmp_path)
    policy = lead.env.components.subagent
    catalog = policy.team_presets
    assert catalog is not None
    old = catalog.snapshot()
    old_tools = old.entries["explorer"].tools
    old_revision = old.revision

    _write(tmp_path, READ_GLOB)
    new = catalog.snapshot()

    assert new is not old
    assert set(new.entries["explorer"].tools) == {"read", "glob"}
    assert old.entries["explorer"].tools == old_tools
    assert old.revision == old_revision
    assert catalog.revision == new.revision
    assert roster_of(state, lead.log.session_id) == []
