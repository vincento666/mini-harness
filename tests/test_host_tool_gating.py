"""host-tool-gating：宿主能力裁剪与 `session/start` 审计面。

判据钉「值」：哪些入口拿到哪些工具、`capabilities` 写什么、被裁掉的工具调用得到什么词。
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from pathlib import Path

import pytest

from mini_harness.components import DefaultToolPolicy
from mini_harness.config import build_registry, build_subagent_policy
from mini_harness.events import read_events
from mini_harness.loop import (
    ENTRY_CHAT,
    ENTRY_HOST,
    ENTRY_RUN,
    ENTRY_SERVE,
    ENTRY_SUBAGENT,
    SessionEntry,
    SessionEnv,
    capabilities_for_entry,
    start_session,
)
from mini_harness.provider import FixtureProvider
from mini_harness.session import delegation as delegation_module
from mini_harness.session.assembly import AssemblyRequest, Prepared, assemble
from mini_harness.session.host import HostSession, HostState, create_session
from mini_harness.tools import ToolRegistry, file_tools
from mini_harness.tools.assistant import assistant_tool_definitions
from mini_harness.tools.subagent import DefaultSubagentPolicy
from tool_harness import build_session_env, dispatch_call

NO_HOST_TOOLS = {"present", "ask_user"}


@pytest.mark.parametrize(
    ("entry", "expected"),
    [
        (ENTRY_CHAT, {"ask_user", "present"}),
        (ENTRY_HOST, {"ask_user", "present"}),
        (ENTRY_RUN, set()),
        (ENTRY_SERVE, set()),
        (ENTRY_SUBAGENT, set()),
    ],
)
def test_capabilities_follow_the_entry(entry: SessionEntry, expected: set[str]) -> None:
    assert capabilities_for_entry(entry) == frozenset(expected)


def test_assistant_definitions_can_be_gated_by_capability() -> None:
    names = {definition.name for definition in assistant_tool_definitions(frozenset())}
    assert names.isdisjoint(NO_HOST_TOOLS)

    kept = {definition.name for definition in assistant_tool_definitions(frozenset(NO_HOST_TOOLS))}
    assert kept >= NO_HOST_TOOLS


def test_a_gated_registry_omits_host_tools_but_keeps_the_rest() -> None:
    registry = build_registry(None, capabilities=frozenset())

    assert isinstance(registry, ToolRegistry)
    names = {spec.name for spec in registry.specs()}
    assert names.isdisjoint(NO_HOST_TOOLS)
    assert {"read", "bash", "todo", "memory"} <= names


def test_an_ungated_registry_keeps_host_tools() -> None:
    registry = build_registry(None)

    assert isinstance(registry, ToolRegistry)
    names = {spec.name for spec in registry.specs()}
    assert names >= NO_HOST_TOOLS


def test_a_whitelist_with_a_gated_tool_is_not_a_config_error() -> None:
    registry = build_registry(["read", "present"], capabilities=frozenset())

    assert isinstance(registry, ToolRegistry)
    assert [spec.name for spec in registry.specs()] == ["read"]


def test_default_tool_policy_filtered_prunes_the_registry() -> None:
    registry = build_registry(None)
    assert isinstance(registry, ToolRegistry)
    gated = DefaultToolPolicy(registry).filtered(frozenset())

    names = {spec.name for spec in gated.specs()}
    assert names.isdisjoint(NO_HOST_TOOLS)
    assert gated.lookup("present") is None


def test_preset_registries_are_compiled_without_host_capabilities() -> None:
    policy = build_subagent_policy({"presets": {"reviewer": {"tools": ["read", "present"]}}})

    assert isinstance(policy, DefaultSubagentPolicy)
    assert [spec.name for spec in policy.registries["reviewer"].specs()] == ["read"]


def _prepare(tmp_path: Path, *, entry: SessionEntry) -> Prepared:
    fixture = tmp_path / "turns.json"
    fixture.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    prepared = assemble(
        AssemblyRequest(
            provider="mock",
            fixture=str(fixture),
            session_dir=str(tmp_path / "sessions"),
        ),
        {"MINIHNS_HOME": str(tmp_path / "home")},
        entry=entry,
    )
    assert isinstance(prepared, Prepared)
    return prepared


def test_a_run_session_has_no_host_tools(tmp_path: Path) -> None:
    prepared = _prepare(tmp_path, entry=ENTRY_RUN)

    names = {spec.name for spec in prepared.components.tool.specs()}
    assert names.isdisjoint(NO_HOST_TOOLS)
    assert prepared.settings.capabilities == frozenset()


def test_a_chat_session_keeps_host_tools(tmp_path: Path) -> None:
    prepared = _prepare(tmp_path, entry=ENTRY_CHAT)

    names = {spec.name for spec in prepared.components.tool.specs()}
    assert names >= NO_HOST_TOOLS
    assert prepared.settings.capabilities == frozenset(NO_HOST_TOOLS)


def test_session_start_records_the_declared_capabilities(tmp_path: Path) -> None:
    log, env = build_session_env(tmp_path, "s-run", FixtureProvider(entries=[]))
    env = SessionEnv(
        provider=env.provider,
        log=env.log,
        settings=replace(env.settings, capabilities=frozenset()),
        components=env.components,
    )

    assert start_session(prompt="x", entry=ENTRY_RUN, env=env) is None
    records = read_events(log.path)
    start = next(record for record in records if record.type == "session/start")

    assert start.payload["capabilities"] == []
    tools = start.payload["tools"]
    assert isinstance(tools, list)
    assert set(tools).isdisjoint(NO_HOST_TOOLS)


# —— BL-01 team-write-scope-lease：宿主给根会话注入同一张租约表 ——


def _host_state(tmp_path: Path, *, workspace: Path) -> HostState:
    fixture = tmp_path / "turns.json"
    fixture.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    return HostState(
        defaults=AssemblyRequest(
            provider="mock",
            fixture=str(fixture),
            workspace=str(workspace),
            session_dir=str(tmp_path / "sessions"),
        )
    )


def _slow_write(monkeypatch: pytest.MonkeyPatch) -> None:
    """把 `write` 的执行段拉长：让两个根会话的写真正重叠。"""
    original = file_tools.write_file

    async def slow(args: object, context: object) -> object:
        await asyncio.sleep(0.2)
        return await original(args, context)  # type: ignore[arg-type]

    monkeypatch.setattr(file_tools, "write_file", slow)


async def test_two_root_sessions_of_one_host_share_one_lease_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """3.1：宿主两个根会话对同一路径各写一次——互斥（一次 OK、一次被租约拒绝）。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    _slow_write(monkeypatch)
    state = _host_state(tmp_path, workspace=tmp_path)
    first = create_session(state, state.defaults, {})
    second = create_session(state, state.defaults, {})
    assert isinstance(first, HostSession)
    assert isinstance(second, HostSession)
    assert first.env.delegation.leases is second.env.delegation.leases

    task = asyncio.create_task(
        dispatch_call(
            tmp_path, "write", {"file_path": "a.md", "content": "一\n"}, session=first.env
        )
    )
    await asyncio.sleep(0.02)
    other = await dispatch_call(
        tmp_path, "write", {"file_path": "a.md", "content": "二\n"}, session=second.env
    )
    one = await task

    assert {one.result.outcome, other.result.outcome} == {"OK", "DENIED_BY_FENCE"}


async def test_host_sessions_in_different_workspaces_do_not_block_each_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """3.1：同一张表不牵连不同工作区——各自路径都 OK。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    _slow_write(monkeypatch)
    first_workspace = tmp_path / "ws1"
    second_workspace = tmp_path / "ws2"
    first_workspace.mkdir()
    second_workspace.mkdir()
    state = _host_state(tmp_path, workspace=first_workspace)
    first = create_session(state, state.defaults, {})
    second = create_session(state, replace(state.defaults, workspace=str(second_workspace)), {})
    assert isinstance(first, HostSession)
    assert isinstance(second, HostSession)

    one, other = await asyncio.gather(
        dispatch_call(
            first_workspace, "write", {"file_path": "a.md", "content": "一\n"}, session=first.env
        ),
        dispatch_call(
            second_workspace, "write", {"file_path": "a.md", "content": "二\n"}, session=second.env
        ),
    )

    assert (one.result.outcome, other.result.outcome) == ("OK", "OK")
