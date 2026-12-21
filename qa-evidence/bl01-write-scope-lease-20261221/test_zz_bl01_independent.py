"""BL-01 独立验收用例（QA 独立重写，不改产品代码）。

判据来源：`openspec/changes/team-write-scope-lease/verification-contract.md` AC1–AC8 与
`specs/write-scope-lease/spec.md` 的场景；每个用例的 docstring 标明它钉的是哪条。
等待上限与持有上限都用 `monkeypatch` 钉小值（产品默认值另有用例断言不被改动）。
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import replace
from pathlib import Path

import pytest

from mini_harness.cli.main import exit_code_for
from mini_harness.events import read_events
from mini_harness.loop import ENTRY_RUN, SessionEnv, run_session_env
from mini_harness.provider import FixtureProvider
from mini_harness.provider.contract import ToolCall
from mini_harness.session import delegation as delegation_module
from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.delegation import DelegationState, WriteLeaseTable
from mini_harness.session.host import HostSession, HostState, create_session
from mini_harness.tools import ToolRegistry, file_tools
from mini_harness.tools.bash_tools import BashArgs, bash_tool_definitions
from mini_harness.tools.dispatch import DispatchOutcome, dispatch_tool_call
from mini_harness.tools.fences import UNAVAILABLE_APPROVAL_GATE, PriorRead, path_key
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.memory import MemoryArgs, WriteTopicArgs
from mini_harness.tools.registry import ToolDefinition
from mini_harness.tools.subagent import SubagentRequest
from tool_harness import DONE, build_session_env, dispatch_context, timed_registry, tool_call_entry

CONTENT = "内容\n"


def _session(
    tmp_path: Path, session_id: str, table: WriteLeaseTable, *, parent: str | None = None
) -> SessionEnv:
    _, env = build_session_env(tmp_path, session_id, FixtureProvider(entries=[]))
    return replace(
        env,
        settings=replace(env.settings, parent_session_id=parent),
        delegation=DelegationState(leases=table),
    )


async def _dispatch(
    env: SessionEnv,
    name: str,
    arguments: dict[str, object],
    *,
    workspace: Path,
    registry: ToolRegistry | None = None,
    call_id: str = "c1",
    reads: dict[str, PriorRead] | None = None,
) -> DispatchOutcome:
    context = dispatch_context(workspace, session=env)
    if reads is not None:
        context = replace(context, reads=reads)
    return await dispatch_tool_call(
        ToolCall(id=call_id, name=name, arguments=dict(arguments)),
        ToolRegistry(file_tool_definitions()) if registry is None else registry,
        context,
        UNAVAILABLE_APPROVAL_GATE,
    )


def _read_facts(workspace: Path, *paths: str) -> dict[str, PriorRead]:
    return {
        path_key(workspace, path): PriorRead(raw_path=path, offset=1, limit=None, content="")
        for path in paths
    }


async def _write(
    env: SessionEnv,
    workspace: Path,
    path: str,
    content: str = CONTENT,
    *,
    registry: ToolRegistry | None = None,
    call_id: str = "c1",
    reads: dict[str, PriorRead] | None = None,
) -> DispatchOutcome:
    return await _dispatch(
        env,
        "write",
        {"file_path": path, "content": content},
        workspace=workspace,
        registry=registry,
        call_id=call_id,
        reads=reads,
    )


# —— AC1 / AC2：同路径并发互斥 + 拒绝文案 ——


async def test_ac1_ac2_one_winner_and_the_denial_names_the_holder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC1/AC2：恰一次 OK、一次 DENIED_BY_FENCE；文案含持有者会话前 8 位；fence_code 为空。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    first = _session(tmp_path, "s-alpha-0001", table)
    second = _session(tmp_path, "s-beta-0002", table)
    registry = timed_registry([], {"a.md": 0.2})

    holder = asyncio.create_task(
        _write(first, tmp_path, "a.md", "甲的版本\n", registry=registry, call_id="c1")
    )
    await asyncio.sleep(0.02)
    loser = await _write(second, tmp_path, "a.md", "乙的版本\n", registry=registry, call_id="c2")
    winner = await holder

    outcomes = [winner.result.outcome, loser.result.outcome]
    assert outcomes.count("OK") == 1, outcomes
    assert outcomes.count("DENIED_BY_FENCE") == 1, outcomes
    assert winner.result.outcome == "OK"
    assert loser.fence_code is None
    assert "s-alpha-" in loser.result.content, loser.result.content
    assert (tmp_path / "a.md").read_text(encoding="utf-8") == "甲的版本\n"


# —— AC3：祖先抢占 / 后代只等待 / 兄弟只等待 ——


async def test_ac3a_ancestor_preempts_without_waiting(tmp_path: Path) -> None:
    """AC3（仲裁）：子持有租约时父立即抢占——父不等待、父 OK、子那次仍跑完。"""
    table = WriteLeaseTable()
    child = _session(tmp_path, "s-child-aaaa", table, parent="s-parent-bbbb")
    parent = _session(tmp_path, "s-parent-bbbb", table)
    child_registry = timed_registry([], {"a.md": 0.3})

    child_task = asyncio.create_task(
        _write(
            child,
            tmp_path,
            "a.md",
            "子\n",
            registry=child_registry,
            call_id="c1",
            reads=_read_facts(tmp_path, "a.md"),
        )
    )
    await asyncio.sleep(0.02)

    started = time.monotonic()
    parent_outcome = await _write(
        parent,
        tmp_path,
        "a.md",
        "父\n",
        registry=timed_registry([], {"a.md": 0.0}),
        call_id="c2",
        reads=_read_facts(tmp_path, "a.md"),
    )
    parent_elapsed = time.monotonic() - started
    child_outcome = await child_task

    assert parent_outcome.result.outcome == "OK"
    assert parent_elapsed < 0.2, parent_elapsed
    assert child_outcome.result.outcome == "OK", "抢占不得把已在执行的那次判成失败"


async def test_ac3b_descendant_only_waits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """AC3（不抢占）：父持有时子只做有界等待，超时被拒；父恒 OK。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    child = _session(tmp_path, "s-child-cccc", table, parent="s-parent-dddd")
    parent = _session(tmp_path, "s-parent-dddd", table)
    registry = timed_registry([], {"a.md": 0.3})

    parent_task = asyncio.create_task(
        _write(parent, tmp_path, "a.md", "父\n", registry=registry, call_id="c1")
    )
    await asyncio.sleep(0.02)
    child_outcome = await _write(child, tmp_path, "a.md", "子\n", registry=registry, call_id="c2")
    parent_outcome = await parent_task

    assert parent_outcome.result.outcome == "OK"
    assert child_outcome.result.outcome == "DENIED_BY_FENCE"


async def test_ac3c_siblings_only_wait(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """AC3（兄弟）：同一父下两个子会话无抢占，只有一次成功一次被拒。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    left = _session(tmp_path, "s-left-1111", table, parent="s-parent-2222")
    right = _session(tmp_path, "s-right-3333", table, parent="s-parent-2222")
    registry = timed_registry([], {"a.md": 0.2})

    task = asyncio.create_task(
        _write(left, tmp_path, "a.md", "左\n", registry=registry, call_id="c1")
    )
    await asyncio.sleep(0.02)
    other = await _write(right, tmp_path, "a.md", "右\n", registry=registry, call_id="c2")
    one = await task

    assert {one.result.outcome, other.result.outcome} == {"OK", "DENIED_BY_FENCE"}


# —— AC4：键复用 path_key；读不等写 ——


async def test_ac4_alias_spelling_and_independent_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC4：`a.md` 与 `./sub/../a.md` 互斥；`a.md` 与 `b.md` 并发都 OK 且执行区间重叠。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    (tmp_path / "sub").mkdir()
    table = WriteLeaseTable()
    first = _session(tmp_path, "s-first-9999", table)
    second = _session(tmp_path, "s-second-8888", table)
    third = _session(tmp_path, "s-third-7777", table)
    observed: list[tuple[str, float, float]] = []
    registry = timed_registry(observed, {"a.md": 0.2, "./sub/../a.md": 0.2, "b.md": 0.2})

    task = asyncio.create_task(
        _write(first, tmp_path, "a.md", "原名\n", registry=registry, call_id="c1")
    )
    await asyncio.sleep(0.02)
    alias = await _write(second, tmp_path, "./sub/../a.md", "别名\n", registry=registry, call_id="c2")
    one = await task

    assert one.result.outcome == "OK"
    assert alias.result.outcome == "DENIED_BY_FENCE"
    assert (tmp_path / "a.md").read_text(encoding="utf-8") == "原名\n"

    observed.clear()
    other, free = await asyncio.gather(
        _write(
            first,
            tmp_path,
            "a.md",
            "甲\n",
            registry=registry,
            call_id="c3",
            reads=_read_facts(tmp_path, "a.md"),
        ),
        _write(third, tmp_path, "b.md", "乙\n", registry=registry, call_id="c4"),
    )
    assert (other.result.outcome, free.result.outcome) == ("OK", "OK")
    intervals = {key: (start, end) for key, start, end in observed}
    assert max(intervals["a.md"][0], intervals["b.md"][0]) < min(
        intervals["a.md"][1], intervals["b.md"][1]
    ), intervals


async def test_ac4_read_does_not_wait(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """AC4 / 读不等写：`read` 与在飞的写重叠，结果 OK，且没有 DENIED_BY_FENCE。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    (tmp_path / "a.md").write_text("旧内容\n", encoding="utf-8")
    table = WriteLeaseTable()
    writer = _session(tmp_path, "s-writer-5555", table)
    reader = _session(tmp_path, "s-reader-6666", table)

    task = asyncio.create_task(
        _write(
            writer,
            tmp_path,
            "a.md",
            registry=timed_registry([], {"a.md": 0.3}),
            call_id="c1",
            reads=_read_facts(tmp_path, "a.md"),
        )
    )
    await asyncio.sleep(0.02)
    started = time.monotonic()
    read = await _dispatch(reader, "read", {"file_path": "a.md"}, workspace=tmp_path, call_id="c2")
    elapsed = time.monotonic() - started
    await task

    assert read.result.outcome == "OK"
    assert elapsed < 0.2, elapsed


# —— AC5：调用结束即释放（成功 / 抛错 / 取消） ——


async def test_ac5_release_on_success_error_and_cancel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC5：顺序两次写都 OK；抛 OSError 后同路径可写；取消后同路径可写。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    one = _session(tmp_path, "s-one-0001", table)
    two = _session(tmp_path, "s-two-0002", table)

    first = await _write(one, tmp_path, "a.md", "一\n", call_id="c1")
    second = await _write(two, tmp_path, "a.md", "二\n", call_id="c2", reads=_read_facts(tmp_path, "a.md"))
    assert (first.result.outcome, second.result.outcome) == ("OK", "OK")

    def broken(definition: ToolDefinition) -> ToolDefinition:
        if definition.name != "write":
            return definition

        async def run(args: object, context: object) -> object:
            raise OSError("磁盘不可写")

        return replace(definition, run=run)

    broken_registry = ToolRegistry([broken(item) for item in file_tool_definitions()])
    failed = await _write(one, tmp_path, "b.md", registry=broken_registry, call_id="c3")
    after_failure = await _write(two, tmp_path, "b.md", call_id="c4")
    assert failed.result.outcome == "TOOL_IO_FAILED"
    assert after_failure.result.outcome == "OK"

    task = asyncio.create_task(
        _write(
            one,
            tmp_path,
            "c.md",
            registry=timed_registry([], {"c.md": 0.3}),
            call_id="c5",
        )
    )
    await asyncio.sleep(0.02)
    task.cancel()
    cancelled = await task
    after_cancel = await _write(two, tmp_path, "c.md", call_id="c6")
    assert cancelled.result.outcome == "TOOL_CANCELLED"
    assert after_cancel.result.outcome == "OK"


# —— AC6：冲突是结果词，不终止回合、不改退出码 ——


async def test_ac6_conflict_is_a_result_word_with_exit_code_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC6：被拒后无 `error/fence`、同一步后续调用照发、stop_reason 非 FENCE_DENIED、退出码 0。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    env = _session(tmp_path, "s-run-1234", table)
    held = await table.acquire(
        path=path_key(tmp_path, "a.md"), owner="s-holder-abcd", parent=None, tool="write"
    )
    assert held is None
    env = replace(
        env,
        provider=FixtureProvider(
            entries=[
                tool_call_entry("write", "c1", file_path="a.md", content="冲突\n"),
                tool_call_entry("read", "c2", file_path="missing.md"),
                DONE,
            ]
        ),
    )

    outcome = await run_session_env(prompt="任务", entry=ENTRY_RUN, env=env, cancel=asyncio.Event())
    records = read_events(env.log.path)
    results = {
        str(record.payload["tool_call_id"]): record.payload
        for record in records
        if record.type == "tool/result"
    }

    assert outcome.stop_reason != "FENCE_DENIED"
    assert exit_code_for(outcome) == 0
    assert [record for record in records if record.type == "error/fence"] == []
    assert results["c1"]["outcome"] == "DENIED_BY_FENCE"
    assert results["c1"].get("fence_code") is None
    assert "s-holder" in str(results["c1"]["content"])
    assert "c2" in results, "同一步的后续调用必须照常派发"
    assert not (tmp_path / "a.md").exists()


async def test_ac8_event_type_set_is_unchanged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """AC8：冲突那次会话的事件类型集合与无冲突那次相同，且都不含 `error/fence`。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    plain_workspace = tmp_path / "plain"
    plain_workspace.mkdir()
    plain = _session(plain_workspace, "s-plain-0001", table)
    plain = replace(
        plain,
        provider=FixtureProvider(
            entries=[tool_call_entry("read", "c1", file_path="missing.md"), DONE]
        ),
    )
    await run_session_env(prompt="任务", entry=ENTRY_RUN, env=plain, cancel=asyncio.Event())

    conflict_workspace = tmp_path / "conflict"
    conflict_workspace.mkdir()
    conflict = _session(conflict_workspace, "s-conflict-0002", table)
    await table.acquire(
        path=path_key(conflict_workspace, "a.md"), owner="s-holder-efgh", parent=None, tool="write"
    )
    conflict = replace(
        conflict,
        provider=FixtureProvider(
            entries=[tool_call_entry("write", "c1", file_path="a.md", content="x\n"), DONE]
        ),
    )
    await run_session_env(prompt="任务", entry=ENTRY_RUN, env=conflict, cancel=asyncio.Event())

    plain_types = {record.type for record in read_events(plain.log.path)}
    conflict_types = {record.type for record in read_events(conflict.log.path)}
    assert "error/fence" not in conflict_types
    assert "error/fence" not in plain_types
    assert conflict_types - plain_types == set(), conflict_types - plain_types


# —— 点 4：默认值不被改动 + 过期可接管 ——


def test_defaults_are_untouched() -> None:
    """默认值仍是 5 s 等待上限与 60 s 持有上限（本用例不 monkeypatch）。"""
    assert delegation_module.LEASE_WAIT_SECONDS == 5.0
    assert delegation_module.LEASE_HOLD_SECONDS == 60.0


async def test_an_expired_lease_is_taken_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """超时接管：持有超过 `LEASE_HOLD_SECONDS` 且未释放时，下一个请求者获准。"""
    monkeypatch.setattr(delegation_module, "LEASE_HOLD_SECONDS", 0.3)
    key = path_key(tmp_path, "a.md")
    table = WriteLeaseTable()
    held = await table.acquire(path=key, owner="s-dead-0000", parent=None, tool="write")
    await asyncio.sleep(0.35)
    taken = await table.acquire(path=key, owner="s-live-0001", parent=None, tool="write")
    assert held is None
    assert taken is None


async def test_a_waiter_arriving_before_expiry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """观察项：持有者已过期但等待者先入队——等待者是否被唤醒（记录实测，不钉期望）。"""
    monkeypatch.setattr(delegation_module, "LEASE_HOLD_SECONDS", 0.05)
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.6)
    key = path_key(tmp_path, "a.md")
    table = WriteLeaseTable()
    await table.acquire(path=key, owner="s-dead-0002", parent=None, tool="write")
    started = time.monotonic()
    conflict = await table.acquire(path=key, owner="s-live-0003", parent=None, tool="write")
    elapsed = time.monotonic() - started
    print(f"\n[OBS] waiter-before-expiry elapsed={elapsed:.3f} conflict={conflict}")


# —— 点 6：只有 write / edit 取租 ——


async def _read_for_edit(
    env: SessionEnv, workspace: Path, path: str
) -> dict[str, PriorRead]:
    """跑一次真 `read`，用它给出的编号窗口做 edit 的「读过什么」（CAS 要比对正文）。"""
    outcome = await _dispatch(env, "read", {"file_path": path}, workspace=workspace, call_id="r0")
    assert outcome.result.outcome == "OK"
    return {
        path_key(workspace, path): PriorRead(
            raw_path=path, offset=1, limit=None, content=outcome.result.content
        )
    }


async def test_point6_edit_takes_the_lease(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """点 6：`edit` 也取租——两个会话同时 `edit` 同一文件，一次 OK 一次被拒。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    (tmp_path / "a.md").write_text("旧内容\n", encoding="utf-8")
    table = WriteLeaseTable()
    first = _session(tmp_path, "s-edit-0001", table)
    second = _session(tmp_path, "s-edit-0002", table)
    registry = timed_registry([], {"a.md": 0.2})
    facts = await _read_for_edit(first, tmp_path, "a.md")

    task = asyncio.create_task(
        _dispatch(
            first,
            "edit",
            {"file_path": "a.md", "old_string": "旧内容", "new_string": "甲的"},
            workspace=tmp_path,
            registry=registry,
            call_id="c1",
            reads=facts,
        )
    )
    await asyncio.sleep(0.02)
    other = await _dispatch(
        second,
        "edit",
        {"file_path": "a.md", "old_string": "旧内容", "new_string": "乙的"},
        workspace=tmp_path,
        registry=registry,
        call_id="c2",
        reads=facts,
    )
    one = await task

    assert {one.result.outcome, other.result.outcome} == {"OK", "DENIED_BY_FENCE"}


async def test_point6_write_and_edit_share_one_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """点 6：`write` 的租约挡住并发的 `edit`（同一把锁、跨工具）。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    (tmp_path / "a.md").write_text("旧内容\n", encoding="utf-8")
    table = WriteLeaseTable()
    writer = _session(tmp_path, "s-w-0001", table)
    editor = _session(tmp_path, "s-e-0002", table)
    registry = timed_registry([], {"a.md": 0.2})
    facts = await _read_for_edit(editor, tmp_path, "a.md")

    task = asyncio.create_task(
        _write(writer, tmp_path, "a.md", "覆盖\n", registry=registry, call_id="c1",
               reads=_read_facts(tmp_path, "a.md"))
    )
    await asyncio.sleep(0.02)
    other = await _dispatch(
        editor,
        "edit",
        {"file_path": "a.md", "old_string": "旧内容", "new_string": "乙的"},
        workspace=tmp_path,
        registry=registry,
        call_id="c2",
        reads=facts,
    )
    one = await task

    assert one.result.outcome == "OK"
    assert other.result.outcome == "DENIED_BY_FENCE"


async def test_point6_bash_and_memory_do_not_take_the_lease(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """点 6：`bash`（无目标路径）与记忆存储不取租——被他人持有的同路径租约不影响它们。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    assert BashArgs(command="echo hi > a.md").target_path() is None
    assert MemoryArgs(action="add", scope="project", content="x").target_path() is None
    assert (
        WriteTopicArgs(scope="project", topic="t", title="t", summary="s", content="c").target_path()
        is None
    )

    table = WriteLeaseTable()
    env = _session(tmp_path, "s-bash-0001", table)
    held = await table.acquire(
        path=path_key(tmp_path, "a.md"), owner="s-holder-zzzz", parent=None, tool="write"
    )
    assert held is None

    started = time.monotonic()
    outcome = await _dispatch(
        env,
        "bash",
        {"command": "echo hi > a.md"},
        workspace=tmp_path,
        registry=ToolRegistry(bash_tool_definitions()),
        call_id="c1",
    )
    elapsed = time.monotonic() - started

    assert elapsed < 0.05, elapsed
    lease_denial = outcome.result.outcome == "DENIED_BY_FENCE" and outcome.fence_code is None
    assert not lease_denial, outcome.result
    memory = await _dispatch(
        env,
        "memory",
        {"action": "add", "scope": "project", "content": "记一笔"},
        workspace=tmp_path,
        registry=ToolRegistry(file_tool_definitions()),
        call_id="c2",
    )
    assert memory.result.outcome != "DENIED_BY_FENCE" or memory.fence_code is not None


# —— AC7：宿主两个根会话共用一张表；子会话继承父的表 ——


def _host(tmp_path: Path, workspace: Path) -> HostState:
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


async def test_ac7_two_root_sessions_of_one_host_block_each_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC7：同一宿主的两个根会话共用一张表，同路径互斥；不同工作区互不牵连。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    workspace = tmp_path / "ws"
    workspace.mkdir()
    original = file_tools.write_file

    async def slow(args: object, context: object) -> object:
        await asyncio.sleep(0.2)
        return await original(args, context)  # type: ignore[arg-type]

    monkeypatch.setattr(file_tools, "write_file", slow)

    state = _host(tmp_path, workspace)
    first = create_session(state, state.defaults, {})
    second = create_session(state, state.defaults, {})
    assert isinstance(first, HostSession) and isinstance(second, HostSession)
    assert first.env.delegation.leases is second.env.delegation.leases

    task = asyncio.create_task(
        _write(first.env, workspace, "a.md", "一\n", call_id="c1")
    )
    await asyncio.sleep(0.02)
    other = await _write(second.env, workspace, "a.md", "二\n", call_id="c2")
    one = await task

    assert {one.result.outcome, other.result.outcome} == {"OK", "DENIED_BY_FENCE"}


async def test_ac7_child_session_uses_the_parents_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AC7 / seam ⑦：父持有同路径租约时，子会话的写被拒（不是各写各的）。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    entries = [tool_call_entry("write", "c-child", file_path="a.md", content="子\n"), DONE]
    _, parent = build_session_env(
        tmp_path,
        "s-parent-7777",
        FixtureProvider(entries=entries),
        registry=timed_registry([], {"a.md": 0.2}),
    )
    held = await parent.delegation.leases.acquire(
        path=path_key(tmp_path, "a.md"), owner="s-parent-7777", parent=None, tool="write"
    )
    assert held is None

    outcome = await parent.components.subagent.spawn(
        SubagentRequest(task="写 a.md"), parent, parent_tool_call_id="c1"
    )

    assert outcome.status == "ok"
    child_logs = [
        path for path in tmp_path.glob("*.jsonl") if path != parent.log.path
    ]
    assert len(child_logs) == 1, child_logs
    child_records = read_events(child_logs[0])
    outcomes = [
        record.payload["outcome"] for record in child_records if record.type == "tool/result"
    ]
    assert outcomes == ["DENIED_BY_FENCE"], outcomes


async def test_point3_two_real_children_writing_one_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """点 3：真派两个子会话同时写同一文件——一次 OK、一次 DENIED_BY_FENCE。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    entries = [
        tool_call_entry("write", "c1", file_path="a.md", content="甲\n"),
        tool_call_entry("write", "c2", file_path="a.md", content="乙\n"),
        DONE,
        DONE,
    ]
    _, parent = build_session_env(
        tmp_path,
        "s-parent-9000",
        FixtureProvider(entries=entries),
        registry=timed_registry([], {"a.md": 0.2}),
    )
    request = SubagentRequest(task="写 a.md")
    await asyncio.gather(
        parent.components.subagent.spawn(request, parent, parent_tool_call_id="c1"),
        parent.components.subagent.spawn(request, parent, parent_tool_call_id="c2"),
    )

    outcomes = [
        record.payload["outcome"]
        for path in tmp_path.glob("*.jsonl")
        if path != parent.log.path
        for record in read_events(path)
        if record.type == "tool/result"
    ]
    assert sorted(outcomes) == ["DENIED_BY_FENCE", "OK"], outcomes
