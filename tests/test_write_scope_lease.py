"""seam ②：写作用域租约——同路径互斥、调用结束释放、冲突是结果词而不是围栏。

判据只钉 `tool/result.outcome`、文件最终内容、`error/fence` 有无、`stop_reason` 与执行区间，
不钉 `WriteLeaseTable` 的私有返回值。等待上限按 design §3.4 用 `monkeypatch` 钉小值。
"""

from __future__ import annotations

import asyncio
import os
import time
from dataclasses import replace
from pathlib import Path

import pytest

from mini_harness.events import read_events
from mini_harness.loop import ENTRY_RUN, SessionEnv, run_session_env
from mini_harness.provider import FixtureProvider
from mini_harness.provider.contract import ToolCall
from mini_harness.session import delegation as delegation_module
from mini_harness.session.delegation import DelegationState, WriteLeaseTable
from mini_harness.tools import ToolRegistry
from mini_harness.tools.bash_tools import bash_tool_definitions
from mini_harness.tools.dispatch import DispatchOutcome, dispatch_tool_call
from mini_harness.tools.fences import (
    UNAVAILABLE_APPROVAL_GATE,
    ApprovalDecision,
    PriorRead,
    path_key,
)
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.registry import ToolDefinition, ToolResult
from paths import case_sensitive
from tool_harness import (
    DONE,
    build_session_env,
    dispatch_context,
    timed_registry,
    tool_call_entry,
)

CONTENT = "内容\n"


def _env(
    tmp_path: Path, session_id: str, table: WriteLeaseTable, *, parent: str | None = None
) -> SessionEnv:
    """一个会话的冻结环境：账本换成共享的那张表，父子字段按委派口径填。"""
    _, env = build_session_env(tmp_path, session_id, FixtureProvider(entries=[]))
    return replace(
        env,
        settings=replace(env.settings, parent_session_id=parent),
        delegation=DelegationState(leases=table),
    )


async def _dispatch(
    env: SessionEnv,
    call: ToolCall,
    *,
    registry: ToolRegistry | None = None,
    reads: dict[str, PriorRead] | None = None,
) -> DispatchOutcome:
    context = dispatch_context(env.settings.workspace, session=env)
    if reads is not None:
        context = replace(context, reads=reads)
    return await dispatch_tool_call(
        call,
        ToolRegistry(file_tool_definitions()) if registry is None else registry,
        context,
        UNAVAILABLE_APPROVAL_GATE,
    )


def _prior_reads(workspace: Path, *paths: str) -> dict[str, PriorRead]:
    """写前必读的既有事实：覆盖已存在的文件之前要先读过它。"""
    return {
        path_key(workspace, path): PriorRead(raw_path=path, offset=1, limit=None, content="")
        for path in paths
    }


async def _write(
    env: SessionEnv,
    file_path: str,
    content: str = CONTENT,
    *,
    registry: ToolRegistry | None = None,
    call_id: str = "c1",
    reads: dict[str, PriorRead] | None = None,
) -> DispatchOutcome:
    call = ToolCall(
        id=call_id, name="write", arguments={"file_path": file_path, "content": content}
    )
    return await _dispatch(env, call, registry=registry, reads=reads)


async def test_two_members_writing_one_file_yield_one_ok_and_one_denial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """1.1：共享一张表的两个会话同一时刻写同一路径——恰一次 OK，文件是成功那次的内容。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    first = _env(tmp_path, "s-first", table)
    second = _env(tmp_path, "s-second", table)
    registry = timed_registry([], {"a.md": 0.2})

    first_task = asyncio.create_task(_write(first, "a.md", "第一个\n", registry=registry))
    await asyncio.sleep(0.02)
    second_outcome = await _write(second, "a.md", "第二个\n", registry=registry)
    first_outcome = await first_task

    assert {first_outcome.result.outcome, second_outcome.result.outcome} == {
        "OK",
        "DENIED_BY_FENCE",
    }
    assert (tmp_path / "a.md").read_text(encoding="utf-8") == "第一个\n"
    assert second_outcome.fence_code is None


async def test_the_same_session_writes_the_same_file_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """1.2：释放写在 finally 里——同一会话顺序两次写同一文件都 OK。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    env = _env(tmp_path, "s-one", WriteLeaseTable())

    first = await _write(env, "a.md", "第一版\n")
    second = await _write(
        env, "a.md", "第二版\n", call_id="c2", reads=_prior_reads(tmp_path, "a.md")
    )

    assert (first.result.outcome, second.result.outcome) == ("OK", "OK")
    assert (tmp_path / "a.md").read_text(encoding="utf-8") == "第二版\n"


async def test_an_execution_error_still_releases_the_lease(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """1.2：执行段抛 `OSError` 后，另一会话立刻写同路径不被残留租约挡住。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    first = _env(tmp_path, "s-broken", table)
    second = _env(tmp_path, "s-next", table)

    broken = await _write(first, "a.md", registry=_raising_registry())
    after = await _write(second, "a.md", call_id="c2")

    assert broken.result.outcome == "TOOL_IO_FAILED"
    assert after.result.outcome == "OK"


async def test_a_cancelled_write_still_releases_the_lease(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """1.2：取消一次在飞的写之后，同路径可被另一会话写。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    first = _env(tmp_path, "s-cancelled", table)
    second = _env(tmp_path, "s-after", table)
    registry = timed_registry([], {"a.md": 0.3})

    task = asyncio.create_task(_write(first, "a.md", registry=registry))
    await asyncio.sleep(0.02)
    task.cancel()
    cancelled = await task
    after = await _write(second, "a.md", call_id="c2")

    assert cancelled.result.outcome == "TOOL_CANCELLED"
    assert after.result.outcome == "OK"


async def test_two_spellings_of_one_file_share_one_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """1.3：`a.md` 与 `./sub/../a.md` 是同一把锁（键走 realpath）。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    (tmp_path / "sub").mkdir()
    table = WriteLeaseTable()
    first = _env(tmp_path, "s-first", table)
    second = _env(tmp_path, "s-second", table)
    registry = timed_registry([], {"a.md": 0.2, "./sub/../a.md": 0.2})

    task = asyncio.create_task(_write(first, "a.md", "原名\n", registry=registry))
    await asyncio.sleep(0.02)
    other = await _write(second, "./sub/../a.md", "别名\n", registry=registry)
    one = await task

    assert one.result.outcome == "OK"
    assert other.result.outcome == "DENIED_BY_FENCE"
    assert (tmp_path / "a.md").read_text(encoding="utf-8") == "原名\n"


async def test_different_files_do_not_block_each_other(tmp_path: Path) -> None:
    """1.3：`a.md` 与 `b.md` 并发都 OK，且两次执行区间重叠。"""
    table = WriteLeaseTable()
    first = _env(tmp_path, "s-first", table)
    second = _env(tmp_path, "s-second", table)
    observed: list[tuple[str, float, float]] = []
    registry = timed_registry(observed)

    one, other = await asyncio.gather(
        _write(first, "a.md", "甲\n", registry=registry),
        _write(second, "b.md", "乙\n", registry=registry, call_id="c2"),
    )

    assert (one.result.outcome, other.result.outcome) == ("OK", "OK")
    intervals = {key: (start, end) for key, start, end in observed}
    assert max(intervals["a.md"][0], intervals["b.md"][0]) < min(
        intervals["a.md"][1], intervals["b.md"][1]
    )


async def test_two_real_case_variants_take_two_locks(tmp_path: Path) -> None:
    """1.3（F-B）：`a.md` 与 `A.MD` 是两份真实文件，各一把锁——并发写都 `OK`、区间重叠。"""
    if not case_sensitive(tmp_path):
        pytest.skip("这份文件系统折叠大小写：两份仅大小写不同的文件无法共存")
    (tmp_path / "a.md").write_text("甲\n", encoding="utf-8")
    (tmp_path / "A.MD").write_text("乙\n", encoding="utf-8")
    table = WriteLeaseTable()
    first = _env(tmp_path, "s-lower", table)
    second = _env(tmp_path, "s-upper", table)
    observed: list[tuple[str, float, float]] = []
    registry = timed_registry(observed)

    one, other = await asyncio.gather(
        _write(first, "a.md", "甲改\n", registry=registry, reads=_prior_reads(tmp_path, "a.md")),
        _write(
            second,
            "A.MD",
            "乙改\n",
            registry=registry,
            reads=_prior_reads(tmp_path, "A.MD"),
            call_id="c2",
        ),
    )

    assert (one.result.outcome, other.result.outcome) == ("OK", "OK")
    intervals = {key: (start, end) for key, start, end in observed}
    assert max(intervals["a.md"][0], intervals["A.MD"][0]) < min(
        intervals["a.md"][1], intervals["A.MD"][1]
    )
    assert (tmp_path / "a.md").read_text(encoding="utf-8") == "甲改\n"
    assert (tmp_path / "A.MD").read_text(encoding="utf-8") == "乙改\n"


@pytest.mark.skipif(os.name != "nt", reason="默认 NTFS 的折叠侧只在 Windows 上成立")
async def test_two_members_creating_new_case_variants_still_share_one_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """1.3：不存在的尾部仍由 `normcase` 折叠——并发创建 `NewFile.txt`/`newfile.txt` 互斥。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    first = _env(tmp_path, "s-first", table)
    second = _env(tmp_path, "s-second", table)
    registry = timed_registry([], {"NewFile.txt": 0.2})

    task = asyncio.create_task(_write(first, "NewFile.txt", "甲\n", registry=registry))
    await asyncio.sleep(0.02)
    other = await _write(second, "newfile.txt", "乙\n", registry=registry, call_id="c2")
    one = await task

    assert one.result.outcome == "OK"
    assert other.result.outcome == "DENIED_BY_FENCE"


async def test_a_read_does_not_wait_for_a_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """1.3：同路径一读一写时，`read` 不等待、不失败。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    (tmp_path / "a.md").write_text("已有内容\n", encoding="utf-8")
    table = WriteLeaseTable()
    writer = _env(tmp_path, "s-writer", table)
    reader = _env(tmp_path, "s-reader", table)
    registry = timed_registry([], {"a.md": 0.3})

    task = asyncio.create_task(
        _write(writer, "a.md", registry=registry, reads=_prior_reads(tmp_path, "a.md"))
    )
    await asyncio.sleep(0.02)
    started = time.monotonic()
    read = await _dispatch(reader, ToolCall(id="c2", name="read", arguments={"file_path": "a.md"}))
    elapsed = time.monotonic() - started
    await task

    assert read.result.outcome == "OK"
    assert elapsed < 0.3, "read 必须与在飞的写重叠，而不是等它释放"


async def test_a_conflict_is_a_result_word_and_the_turn_continues(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """1.4：超时是 `DENIED_BY_FENCE` 结果词——不写 `error/fence`、不终止回合、后续调用照发。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    env = _env(tmp_path, "s-run", table)
    held = await table.acquire(
        path=path_key(tmp_path, "a.md"), owner="s-holder-xyz", parent=None, tool="write"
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
    assert outcome.stop_reason == "MODEL_COMPLETED"
    assert [record for record in records if record.type == "error/fence"] == []
    results = {
        str(record.payload["tool_call_id"]): record.payload
        for record in records
        if record.type == "tool/result"
    }
    assert results["c1"]["outcome"] == "DENIED_BY_FENCE"
    assert "s-holder" in str(results["c1"]["content"])
    assert "c2" in results, "冲突之后同一步的调用照常派发"
    assert not (tmp_path / "a.md").exists()


async def test_a_waiting_write_runs_after_the_holder_releases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """3.3：等待期间持有者释放 → 直接获准执行，不先产出一个被拒结果。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 1.0)
    table = WriteLeaseTable()
    first = _env(tmp_path, "s-first", table)
    second = _env(tmp_path, "s-second", table)
    registry = timed_registry([], {"a.md": 0.2})

    first_task = asyncio.create_task(_write(first, "a.md", "先\n", registry=registry))
    await asyncio.sleep(0.02)
    second_outcome = await _write(
        second, "a.md", "后\n", registry=registry, reads=_prior_reads(tmp_path, "a.md")
    )
    first_outcome = await first_task

    assert (first_outcome.result.outcome, second_outcome.result.outcome) == ("OK", "OK")
    assert (tmp_path / "a.md").read_text(encoding="utf-8") == "后\n"


async def test_an_ancestor_preempts_a_descendant_without_waiting(tmp_path: Path) -> None:
    """1.5：父抢占子——父 OK 且不等待，子的那次写照常跑完。"""
    table = WriteLeaseTable()
    child = _env(tmp_path, "s-child", table, parent="s-parent")
    parent = _env(tmp_path, "s-parent", table)
    child_task = asyncio.create_task(
        _write(
            child,
            "a.md",
            "子的内容\n",
            registry=timed_registry([], {"a.md": 0.3}),
            reads=_prior_reads(tmp_path, "a.md"),
        )
    )
    await asyncio.sleep(0.02)

    started = time.monotonic()
    parent_outcome = await _write(
        parent,
        "a.md",
        "父的内容\n",
        registry=timed_registry([], {"a.md": 0.0}),
        reads=_prior_reads(tmp_path, "a.md"),
    )
    elapsed = time.monotonic() - started
    child_outcome = await child_task

    assert parent_outcome.result.outcome == "OK"
    assert elapsed < 0.2, "祖先抢占不该等后代释放"
    assert child_outcome.result.outcome == "OK"


async def test_a_descendant_does_not_preempt_an_ancestor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """1.5：子不抢占父——子被拒或等到释放，父恒 OK。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    child = _env(tmp_path, "s-child", table, parent="s-parent")
    parent = _env(tmp_path, "s-parent", table)
    registry = timed_registry([], {"a.md": 0.3})

    parent_task = asyncio.create_task(_write(parent, "a.md", "父\n", registry=registry))
    await asyncio.sleep(0.02)
    child_outcome = await _write(child, "a.md", "子\n", registry=registry)
    parent_outcome = await parent_task

    assert parent_outcome.result.outcome == "OK"
    assert child_outcome.result.outcome == "DENIED_BY_FENCE"


async def test_siblings_only_wait_for_each_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """1.5：同一父下的两个子会话没有抢占，只有等待。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    first = _env(tmp_path, "s-builder", table, parent="s-parent")
    second = _env(tmp_path, "s-reviewer", table, parent="s-parent")
    registry = timed_registry([], {"a.md": 0.2})

    task = asyncio.create_task(_write(first, "a.md", "甲\n", registry=registry))
    await asyncio.sleep(0.02)
    other = await _write(second, "a.md", "乙\n", registry=registry)
    one = await task

    assert (one.result.outcome, other.result.outcome) == ("OK", "DENIED_BY_FENCE")


async def test_releasing_someone_elses_lease_does_not_release_it(tmp_path: Path) -> None:
    """3.5：释放只作用于自己那条——误放别人的租约必须无效。"""
    table = WriteLeaseTable()
    held = await table.acquire(
        path=path_key(tmp_path, "a.md"), owner="s-holder", parent=None, tool="write"
    )
    table.release(path=path_key(tmp_path, "a.md"), owner="s-other")
    conflict = await table.acquire(
        path=path_key(tmp_path, "a.md"), owner="s-other", parent=None, tool="write"
    )

    assert held is None
    assert conflict is not None
    assert conflict.holder == "s-holder"


async def test_an_expired_lease_can_be_taken_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """3.5：`LEASE_HOLD_SECONDS` 到期即视为不存在，下一个请求者接管；同会话重入刷新。"""
    monkeypatch.setattr(delegation_module, "LEASE_HOLD_SECONDS", 0.01)
    key = path_key(tmp_path, "a.md")
    table = WriteLeaseTable()

    held = await table.acquire(path=key, owner="s-dead", parent=None, tool="write")
    await asyncio.sleep(0.02)
    taken = await table.acquire(path=key, owner="s-live", parent=None, tool="write")
    renewed = await table.acquire(path=key, owner="s-live", parent=None, tool="write")

    assert held is None
    assert taken is None
    assert renewed is None


async def test_a_zero_wait_limit_conflicts_without_waiting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """等待上限为 0 时直接冲突；`wait_for` 兜住「无界等待」这类改坏（1 s 内必须出结果词）。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.0)
    key = path_key(tmp_path, "a.md")
    table = WriteLeaseTable()
    await table.acquire(path=key, owner="s-holder", parent=None, tool="write")

    conflict = await asyncio.wait_for(
        table.acquire(path=key, owner="s-other", parent=None, tool="write"), timeout=1.0
    )

    assert conflict is not None
    assert conflict.holder == "s-holder"
    assert conflict.waited == 0.0


async def test_a_queued_waiter_takes_over_an_expired_lease_immediately(tmp_path: Path) -> None:
    """已入队的等待者不会睡满上限：租约一过期就接管（`LEASE_WAIT_SECONDS` 保持默认 5 s）。"""
    key = path_key(tmp_path, "a.md")
    table = WriteLeaseTable()
    assert await table.acquire(path=key, owner="s-holder", parent=None, tool="write") is None
    waiter = asyncio.create_task(table.acquire(path=key, owner="s-next", parent=None, tool="write"))
    await asyncio.sleep(0.02)  # 让它真正入队等待
    # 只把这一条租约的到期时刻拨到过去；`LEASE_HOLD_SECONDS` / `LEASE_WAIT_SECONDS` 保持默认。
    table._leases[key].expires_at = time.monotonic() - 1.0

    conflict = await asyncio.wait_for(waiter, timeout=1.0)

    assert conflict is None, "等待者在租约过期后应立刻接管，而不是睡满 5 s 才被拒"


def _raising_registry() -> ToolRegistry:
    """只有 `write` 会在执行段抛 `OSError`；其余工具原样。"""

    def wrap(definition: ToolDefinition) -> ToolDefinition:
        if definition.name != "write":
            return definition

        async def run(args: object, context: object) -> object:
            raise OSError("磁盘不可写")

        return replace(definition, run=run)

    return ToolRegistry([wrap(definition) for definition in file_tool_definitions()])


class _Approve:
    """假 approval 门：记录被问过谁，固定返回批准。"""

    def __init__(self) -> None:
        self.asked: list[str] = []

    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> ApprovalDecision:
        self.asked.append(tool_name)
        return "APPROVED"


async def test_an_approved_write_blocked_by_a_lease_still_gets_its_response(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W1：批准过的写撞上租约冲突——`approval/request` 必须有配对的 `approval/response`。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    env = _env(tmp_path, "s-run", table)
    holder = await table.acquire(
        path=path_key(tmp_path, "a.md"), owner="s-holder", parent=None, tool="write"
    )
    assert holder is None
    gate = _Approve()
    env = replace(
        env,
        provider=FixtureProvider(
            entries=[
                tool_call_entry("write", "c1", file_path="a.md", content="冲突\n"),
                DONE,
            ]
        ),
        settings=replace(env.settings, approval="ask"),
        approval_gate=gate,
    )

    outcome = await run_session_env(prompt="任务", entry=ENTRY_RUN, env=env, cancel=asyncio.Event())

    records = read_events(env.log.path)
    requests = [record for record in records if record.type == "approval/request"]
    responses = [record for record in records if record.type == "approval/response"]
    results = {
        str(record.payload["tool_call_id"]): record.payload
        for record in records
        if record.type == "tool/result"
    }
    assert gate.asked == ["write"]
    assert len(requests) == 1
    assert len(responses) == 1
    assert responses[0].payload["tool_call_id"] == requests[0].payload["tool_call_id"]
    assert responses[0].payload["decision"] == "APPROVED"
    assert results["c1"]["outcome"] == "DENIED_BY_FENCE"
    assert outcome.stop_reason == "MODEL_COMPLETED"
    assert [record for record in records if record.type == "error/fence"] == []


async def test_a_raising_stage_observer_still_releases_the_lease(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """W3：`stages("execute")` 在 `try` 内——观测钩子抛异常时租约仍被释放。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    first = _env(tmp_path, "s-first", table)
    second = _env(tmp_path, "s-second", table)

    def boom(stage: str) -> None:
        if stage == "execute":
            raise RuntimeError("观测钩子坏了")

    with pytest.raises(RuntimeError):
        await dispatch_tool_call(
            ToolCall(id="c1", name="write", arguments={"file_path": "a.md", "content": "x\n"}),
            ToolRegistry(file_tool_definitions()),
            dispatch_context(first.settings.workspace, session=first),
            UNAVAILABLE_APPROVAL_GATE,
            on_stage=boom,
        )

    after = await _write(second, "a.md", call_id="c2")

    assert after.result.outcome == "OK"


async def test_dispatch_without_a_session_takes_no_lease(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """无 `SessionEnv` 的派发不取租：即使上下文里带着一张有主的表，也不取租。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    await table.acquire(
        path=path_key(tmp_path, "a.md"), owner="s-holder", parent=None, tool="write"
    )
    context = replace(dispatch_context(tmp_path), leases=table)

    outcome = await dispatch_tool_call(
        ToolCall(id="c1", name="write", arguments={"file_path": "a.md", "content": "无会话\n"}),
        ToolRegistry(file_tool_definitions()),
        context,
        UNAVAILABLE_APPROVAL_GATE,
    )

    assert outcome.result.outcome == "OK"


async def test_bash_does_not_take_a_lease(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """两路 `bash` 并发：都不取租，因此互不等待（只看结果词，不钉表内结构）。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    table = WriteLeaseTable()
    first = _env(tmp_path, "s-bash-1", table)
    second = _env(tmp_path, "s-bash-2", table)
    started = asyncio.Event()
    release = asyncio.Event()

    async def slow_run(args: object, context: object) -> ToolResult:
        started.set()
        await release.wait()
        return ToolResult(outcome="OK", content="慢 bash")

    async def fast_run(args: object, context: object) -> ToolResult:
        return ToolResult(outcome="OK", content="快 bash")

    first_task = asyncio.create_task(
        dispatch_tool_call(
            ToolCall(id="c1", name="bash", arguments={"command": "sleep 0.3"}),
            ToolRegistry([replace(bash_tool_definitions()[0], run=slow_run)]),
            dispatch_context(tmp_path, session=first),
            UNAVAILABLE_APPROVAL_GATE,
        )
    )
    await started.wait()
    second_outcome = await dispatch_tool_call(
        ToolCall(id="c2", name="bash", arguments={"command": "true"}),
        ToolRegistry([replace(bash_tool_definitions()[0], run=fast_run)]),
        dispatch_context(tmp_path, session=second),
        UNAVAILABLE_APPROVAL_GATE,
    )
    release.set()
    first_outcome = await first_task

    assert (first_outcome.result.outcome, second_outcome.result.outcome) == ("OK", "OK")
