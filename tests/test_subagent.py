"""seam ⑦：委派。子会话的日志与父会话的那一对 tool 记录是这一缝的中心。"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import pytest

from mini_harness.components import (
    ComponentInfo,
    DefaultToolPolicy,
    SubagentOutcome,
    SubagentRequest,
    SubagentStatus,
)
from mini_harness.config import build_registry, build_subagent_policy
from mini_harness.events import EventLog, read_events
from mini_harness.events.fold import Message
from mini_harness.loop import ENTRY_RUN, ENTRY_SUBAGENT, RunOutcome, SessionEnv, run_session_env
from mini_harness.memory import MemoryDocument
from mini_harness.provider import FixtureProvider, Provider, ProviderFailure
from mini_harness.provider.contract import AssistantTurn, DeltaSink, ToolCall, ToolSpec
from mini_harness.session import delegation as delegation_module
from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.delegation import MAX_ACTIVE_SUBAGENTS, MAX_DEPTH, MAX_MEMBERS
from mini_harness.session.host import (
    HostState,
    child_finished,
    derive_member_status,
    register_child_started,
    roster_of,
)
from mini_harness.tools import ToolRegistry
from mini_harness.tools.bash_tools import bash_tool_definitions
from mini_harness.tools.fences import ApprovalDecision, path_key
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.subagent import (
    DefaultSubagentPolicy,
    MemberApprovalGate,
    subagent_tool_definitions,
)
from tool_harness import (
    DEFAULT_TEST_COMPONENTS,
    DONE,
    build_session_env,
    cancel_after,
    dispatch_call,
    run_fixture_session,
    run_session_fixture,
    timed_registry,
    tool_call_entry,
)


@dataclass(frozen=True)
class _HideBashPolicy:
    registry: ToolRegistry | None = None
    info: ComponentInfo = field(
        default_factory=lambda: ComponentInfo("tool/hide-bash", "test", "deadbeef0000")
    )

    def bind(self, registry: ToolRegistry) -> _HideBashPolicy:
        return replace(self, registry=registry)

    def filtered(self, capabilities: frozenset[str]) -> _HideBashPolicy:
        assert self.registry is not None
        return replace(self, registry=self.registry.filtered(capabilities))

    def specs(self) -> list[ToolSpec]:
        assert self.registry is not None
        return [spec for spec in self.registry.specs() if spec.name != "bash"]

    def lookup(self, name: str) -> Any:
        assert self.registry is not None
        return None if name == "bash" else self.registry.lookup(name)

    def concurrency(self, definition: Any) -> Any:
        return definition.concurrency or ("exclusive" if definition.mutates else "parallel")

    @property
    def max_parallel(self) -> int:
        return 8


@dataclass(frozen=True)
class _SentinelMemoryStore:
    """fake store：子会话若真的继承父组件，就会看到这条哨兵正文。"""

    info: ComponentInfo = field(
        default_factory=lambda: ComponentInfo("memory/sentinel", "test", "deadbeef0000")
    )

    def load(self, scope: str) -> MemoryDocument | None:
        if scope != "project":
            return None
        return MemoryDocument(
            scope=scope,
            path="MEMORY.md",
            content="子会话记忆",
            digest="sha256:0",
            bytes=15,
            truncated=False,
        )

    def read(self, scope: str) -> str | None:
        return "子会话记忆" if scope == "project" else None

    def write(self, scope: str, content: str, *, enforce_budget: bool = True) -> None:
        raise AssertionError("本用例不写记忆")

    def display(self, scope: str) -> str:
        return scope


def delegation_registry() -> ToolRegistry:
    """父会话的工具表：五个文件工具、`bash` 与 `subagent`。"""
    return ToolRegistry(
        [*file_tool_definitions(), *bash_tool_definitions(), *subagent_tool_definitions()]
    )


async def _run(tmp_path: Path, entries: list[dict[str, object]]) -> tuple[Path, RunOutcome]:
    log, outcome = await run_fixture_session(
        tmp_path, "s-parent", entries, registry=delegation_registry(), prompt="父任务"
    )
    return log.path, outcome


def _child_paths(tmp_path: Path) -> list[Path]:
    return [path for path in sorted(tmp_path.glob("*.jsonl")) if path.stem != "s-parent"]


async def _run_with_child_callbacks(
    tmp_path: Path,
    provider: Provider,
    *,
    on_started: Callable[[SessionEnv, str | None, str, asyncio.Event], None] | None = None,
    on_finished: Callable[[SessionEnv], None] | None = None,
    cancel: asyncio.Event | None = None,
) -> tuple[EventLog, RunOutcome]:
    """seam ⑦：在父 `SessionEnv` 上装宿主侧的两个通知，再跑完一整段。"""
    log, env = build_session_env(tmp_path, "s-parent", provider, registry=delegation_registry())
    if on_started is not None:
        env.delegation.on_child_started = on_started
    if on_finished is not None:
        env.delegation.on_child_finished = on_finished
    # 直接走 `run_session_env`：`run_session` 会另建一个 `SessionEnv`，把回调丢掉。
    outcome = await run_session_env(
        prompt="父任务",
        entry=ENTRY_RUN,
        env=env,
        cancel=asyncio.Event() if cancel is None else cancel,
    )
    return log, outcome


class _CallbackLog:
    """按发生顺序记 started / finished：成对判据只看顺序、次数与 id。"""

    def __init__(self) -> None:
        self.events: list[tuple[str, str]] = []

    def started(
        self, child_env: SessionEnv, tool_call_id: str | None, task: str, cancel: asyncio.Event
    ) -> None:
        self.events.append(("started", child_env.log.session_id))

    def finished(self, child_env: SessionEnv) -> None:
        self.events.append(("finished", child_env.log.session_id))

    def kinds(self) -> list[str]:
        return [kind for kind, _ in self.events]

    def session_ids(self) -> set[str]:
        return {session_id for _, session_id in self.events}


async def test_a_successful_delegation_carries_a_structured_receipt(tmp_path: Path) -> None:
    """1.3 S1：`tool/result.subagent` 是八键回执，每个值都能对回子日志。"""
    (tmp_path / "a.md").write_text("内容\n", encoding="utf-8")
    entries = [
        tool_call_entry("subagent", "c1", task="读 a.md 并总结"),
        tool_call_entry("read", "c2", file_path="a.md"),
        {"content": "子会话的最终答案", "finish_reason": "stop"},
        DONE,
    ]

    parent_path, outcome = await _run(tmp_path, entries)

    assert outcome.stop_reason == "MODEL_COMPLETED"
    child = read_events(_child_paths(tmp_path)[0])
    receipt = next(
        record.payload["subagent"]
        for record in read_events(parent_path)
        if record.type == "tool/result"
    )
    assert set(receipt) == {
        "receipt",
        "child_session_id",
        "status",
        "stop_reason",
        "turns",
        "steps",
        "duration_ms",
        "failure_code",
    }
    assert receipt["receipt"] == 1
    assert receipt["child_session_id"] == _child_paths(tmp_path)[0].stem
    assert receipt["status"] == "ok"
    # 停止原因取子会话自己的收尾，不另造词：与子日志最后一条 `turn/end` 同值。
    last_end = next(record for record in reversed(child) if record.type == "turn/end")
    assert receipt["stop_reason"] == last_end.payload["stop_reason"]
    assert receipt["turns"] == sum(1 for record in child if record.type == "turn/start")
    assert receipt["steps"] == sum(1 for record in child if record.type == "step/start")
    # 钉值：一次委派是「一轮两步」，两个计数互换就会被这两行逮到。
    assert receipt["turns"] == 1
    assert receipt["steps"] == 2
    assert isinstance(receipt["duration_ms"], int)
    assert receipt["duration_ms"] >= 0
    assert receipt["failure_code"] is None


async def test_a_failed_delegation_still_carries_a_receipt_with_its_reason(
    tmp_path: Path,
) -> None:
    """1.3 S2：子会话跑挂时回执仍在，`stop_reason` 取子会话的收尾原因而不是 `null`。"""
    entries = [tool_call_entry("subagent", "c1", task="子任务")]

    parent_path, outcome = await _run(tmp_path, entries)

    assert outcome.stop_reason != "MODEL_COMPLETED"
    child = read_events(_child_paths(tmp_path)[0])
    last_end = next(record for record in reversed(child) if record.type == "turn/end")
    receipt = next(
        record.payload["subagent"]
        for record in read_events(parent_path)
        if record.type == "tool/result"
    )
    assert receipt["status"] == "io_failed"
    assert receipt["stop_reason"] == last_end.payload["stop_reason"]
    assert receipt["stop_reason"] is not None
    assert receipt["failure_code"] == "PROVIDER_EXHAUSTED"
    assert receipt["child_session_id"] == _child_paths(tmp_path)[0].stem


async def test_a_dispatch_rejected_before_spawn_carries_an_empty_receipt(tmp_path: Path) -> None:
    """1.3 S3：派发前失败也有回执——空子 id、无停止原因、计数 -1（区别于「派出去了但失败」）。"""
    _, env = build_session_env(tmp_path, "s-parent-deep", FixtureProvider(entries=[]))
    too_deep = await dispatch_call(
        tmp_path,
        "subagent",
        {"task": "再派一个"},
        registry=delegation_registry(),
        session=replace(env, settings=replace(env.settings, depth=MAX_DEPTH)),
    )

    _, busy = build_session_env(tmp_path, "s-parent-busy", FixtureProvider(entries=[]))
    busy.delegation.active = MAX_ACTIVE_SUBAGENTS
    over_capacity = await dispatch_call(
        tmp_path, "subagent", {"task": "再来一个"}, registry=delegation_registry(), session=busy
    )

    ghost = DefaultSubagentPolicy(allowed=("ghost",), registries={})
    ghost_registry = ToolRegistry(
        [*file_tool_definitions(), *bash_tool_definitions(), *subagent_tool_definitions(ghost)]
    )
    _, ghost_env = build_session_env(
        tmp_path,
        "s-parent-ghost",
        FixtureProvider(entries=[]),
        registry=ghost_registry,
        components=replace(DEFAULT_TEST_COMPONENTS, subagent=ghost),
    )
    unknown_preset = await dispatch_call(
        tmp_path,
        "subagent",
        {"task": "干点活", "agent_preset": "ghost"},
        registry=ghost_registry,
        session=ghost_env,
    )

    cases = [
        (too_deep, "DEPTH_EXCEEDED", "depth_exceeded"),
        (over_capacity, "ACTIVATION_LIMIT_REACHED", "activation_limit"),
        (unknown_preset, "TOOL_ARGS_INVALID", "invalid_args"),
    ]
    for dispatched, word, status in cases:
        assert dispatched.result.outcome == word
        meta = dispatched.result.meta
        assert meta is not None
        receipt = meta["subagent"]
        assert receipt["status"] == status
        assert receipt["child_session_id"] == ""
        assert receipt["stop_reason"] is None
        assert (receipt["turns"], receipt["steps"]) == (-1, -1)
    # 三次被拒都没有建出子日志：回执不靠「先建日志再失败」。
    assert sorted(path.stem for path in tmp_path.glob("*.jsonl")) == [
        "s-parent-busy",
        "s-parent-deep",
        "s-parent-ghost",
    ]


async def test_a_broken_child_log_does_not_fail_the_delegation(tmp_path: Path) -> None:
    """1.4 S4：子日志坏掉前后各取一次 `tool/result`——形状不变，只有计数退成 -1，且不抛。"""
    entries = [
        tool_call_entry("subagent", "c1", task="子任务"),
        {"content": "子会话说完就收尾", "finish_reason": "stop"},
        DONE,
    ]
    healthy_dir = tmp_path / "healthy"
    healthy_dir.mkdir()
    healthy_log, _ = await _run_with_child_callbacks(healthy_dir, FixtureProvider(entries=entries))
    healthy = next(
        record.payload for record in read_events(healthy_log.path) if record.type == "tool/result"
    )

    broken_dir = tmp_path / "broken"
    broken_dir.mkdir()

    def on_finished(child_env: SessionEnv) -> None:
        child_env.log.path.write_text("不是 JSON 的坏行\n", encoding="utf-8")

    log, outcome = await _run_with_child_callbacks(
        broken_dir, FixtureProvider(entries=entries), on_finished=on_finished
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    broken = next(
        record.payload for record in read_events(log.path) if record.type == "tool/result"
    )
    assert "Traceback" not in broken["content"]
    # 前后两次同形：回执存在、状态相同，只有计数退化。
    assert set(broken["subagent"]) == set(healthy["subagent"])
    assert broken["outcome"] == healthy["outcome"] == "OK"
    assert broken["subagent"]["status"] == healthy["subagent"]["status"] == "ok"
    assert healthy["subagent"]["turns"] > 0
    # -1 不是 0：0 会被读成「一轮都没跑」。
    assert (broken["subagent"]["turns"], broken["subagent"]["steps"]) == (-1, -1)


async def test_a_successful_delegation_speaks_in_fixed_segments(tmp_path: Path) -> None:
    """2.1 S5：成功时 `content` 第一行是摘要、第二段是最终文本，且没有诊断段。"""
    entries = [
        tool_call_entry("subagent", "c1", task="读 a.md 并总结"),
        {"content": "子会话的最终答案", "finish_reason": "stop"},
        DONE,
    ]

    log, _ = await _run(tmp_path, entries)

    content = next(
        record.payload["content"] for record in read_events(log) if record.type == "tool/result"
    )
    child_id = _child_paths(tmp_path)[0].stem
    assert str(content).splitlines() == [
        f"子会话 {child_id} 结束（MODEL_COMPLETED）",
        "子会话最后的文本：",
        "子会话的最终答案",
    ]


async def test_a_failed_delegation_puts_its_diagnosis_on_its_own_line(tmp_path: Path) -> None:
    """2.2 S5：失败时摘要 / 最终文本段 / 诊断段各占独立行，诊断不与正文混排。"""
    entries = [tool_call_entry("subagent", "c1", task="干点活")]

    log, _ = await _run(tmp_path, entries)

    content = next(
        record.payload["content"] for record in read_events(log) if record.type == "tool/result"
    )
    child_id = _child_paths(tmp_path)[0].stem
    lines = str(content).splitlines()
    assert lines[:2] == [
        f"子会话 {child_id} 失败（PROVIDER_EXHAUSTED）",
        "它没有留下收尾文本。",
    ]
    assert lines[2].startswith(f"子会话 {child_id} 的模型调用失败（PROVIDER_EXHAUSTED）：")
    assert len(lines) == 3


async def test_child_started_fires_before_the_child_writes_anything(tmp_path: Path) -> None:
    """派发成功即通知宿主：回调时子日志还是空的，父子字段与档位边界都取自子 settings。"""
    observed: list[dict[str, object]] = []

    def on_started(
        child_env: SessionEnv, tool_call_id: str | None, task: str, cancel: asyncio.Event
    ) -> None:
        observed.append(
            {
                "session_id": child_env.log.session_id,
                "tool_call_id": tool_call_id,
                "task": task,
                "last_seq": child_env.log.last_seq,
                "parent_session_id": child_env.settings.parent_session_id,
                "parent_tool_call_id": child_env.settings.parent_tool_call_id,
                "depth": child_env.settings.depth,
                "sandbox": child_env.settings.sandbox,
                "capabilities": child_env.settings.capabilities,
            }
        )

    entries = [
        tool_call_entry("subagent", "c1", task="子任务"),
        {"content": "子完成", "finish_reason": "stop"},
        DONE,
    ]

    log, outcome = await _run_with_child_callbacks(
        tmp_path, FixtureProvider(entries=entries), on_started=on_started
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    # 父轮结果不变：登记只是通知（ADR-0071）。
    result = next(record for record in read_events(log.path) if record.type == "tool/result")
    assert result.payload["outcome"] == "OK"
    assert str(result.payload["content"]).endswith("子完成")
    assert len(observed) == 1
    started = observed[0]
    assert started["session_id"] == _child_paths(tmp_path)[0].stem
    assert started["tool_call_id"] == "c1"
    assert started["task"] == "子任务"
    # 登记不要求子会话先写出 `session/start`：回调时日志一条记录都没有。
    assert started["last_seq"] == -1
    # 父子字段与档位都从子 settings 取，与收尾登记同源。
    assert started["parent_session_id"] == "s-parent"
    assert started["parent_tool_call_id"] == "c1"
    assert started["depth"] == 1
    assert started["sandbox"] == "workspace-write"
    assert started["capabilities"] == frozenset()


def test_the_finished_entry_keeps_the_spawn_title(tmp_path: Path) -> None:
    """seam ⑦：收尾登记的标题取自 spawn 入参，MUST NOT 从子日志重算（C-03）。

    子日志里另写一份提示与首条人类消息，派生会得到别的标题；收尾后仍必须是
    派发那一刻定下的标题，且 `parent_tool_call_id` 一并保留。
    """
    log, env = build_session_env(tmp_path, "s-child", FixtureProvider(entries=[]))
    env = replace(
        env,
        settings=replace(
            env.settings, parent_session_id="s-parent", parent_tool_call_id="c1", depth=1
        ),
    )
    state = HostState(defaults=AssemblyRequest(workspace=str(tmp_path), session_dir=str(tmp_path)))
    register_child_started(state, env, "c1", "spawn 传的任务", asyncio.Event())
    log.append("session/start", {"prompt": "日志里另写的提示", "entry": "subagent"})
    log.append("user/message", {"content": "日志里另写的任务"})

    child_finished(state, env)

    entry = state.index["s-child"]
    assert entry["title"] == "spawn 传的任务"
    assert entry["parent_tool_call_id"] == "c1"
    assert entry["parent_session_id"] == "s-parent"
    assert "s-child" not in state.children


async def test_a_raising_child_started_callback_does_not_block_spawn(tmp_path: Path) -> None:
    """宿主登记抛异常被吞：派发照常，父轮结果与子日志都不受影响。"""
    called: list[str] = []

    def on_started(
        child_env: SessionEnv, tool_call_id: str | None, task: str, cancel: asyncio.Event
    ) -> None:
        called.append(child_env.log.session_id)
        raise RuntimeError("宿主登记坏了")

    entries = [
        tool_call_entry("subagent", "c1", task="子任务"),
        {"content": "子完成", "finish_reason": "stop"},
        DONE,
    ]

    log, outcome = await _run_with_child_callbacks(
        tmp_path, FixtureProvider(entries=entries), on_started=on_started
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    assert called == [_child_paths(tmp_path)[0].stem]
    result = next(record for record in read_events(log.path) if record.type == "tool/result")
    assert result.payload["outcome"] == "OK"
    assert str(result.payload["content"]).endswith("子完成")
    assert len(_child_paths(tmp_path)) == 1


async def test_started_and_finished_pair_on_a_normal_end(tmp_path: Path) -> None:
    """正常收尾：一次 started、一次 finished，指向同一个子会话。"""
    calls = _CallbackLog()
    entries = [
        tool_call_entry("subagent", "c1", task="子任务"),
        {"content": "子完成", "finish_reason": "stop"},
        DONE,
    ]

    _, outcome = await _run_with_child_callbacks(
        tmp_path,
        FixtureProvider(entries=entries),
        on_started=calls.started,
        on_finished=calls.finished,
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    assert calls.kinds() == ["started", "finished"]
    assert calls.session_ids() == {_child_paths(tmp_path)[0].stem}


async def test_started_and_finished_pair_when_the_child_fails(tmp_path: Path) -> None:
    """子会话起跑后第一次模型调用就没有回复：失败收尾也走同一个 finally。"""
    calls = _CallbackLog()
    # fixture 只有父那条声明：子会话的第一次生成就没有条目可用。
    entries = [tool_call_entry("subagent", "c1", task="子任务")]

    _, outcome = await _run_with_child_callbacks(
        tmp_path,
        FixtureProvider(entries=entries),
        on_started=calls.started,
        on_finished=calls.finished,
    )

    assert outcome.stop_reason != "MODEL_COMPLETED"
    assert calls.kinds() == ["started", "finished"]
    assert read_events(_child_paths(tmp_path)[0])[-1].type == "session/end"


async def test_started_and_finished_pair_when_the_parent_cancels(tmp_path: Path) -> None:
    """父轮取消：子会话按 ABORTED 收尾，两个回调仍然各一次。"""
    calls = _CallbackLog()

    async def respond(index: int, messages: Sequence[Message]) -> AssistantTurn:
        if index == 1:
            return _turn(
                "派一个",
                calls=[ToolCall(id="c1", name="subagent", arguments={"task": "长任务"})],
            )
        if index == 2:
            return _turn(
                "先跑一条慢命令",
                calls=[
                    ToolCall(
                        id="c2",
                        name="bash",
                        arguments={"command": "sleep 5", "timeout_seconds": 5},
                    )
                ],
            )
        return _turn("不该走到这里")

    cancel = asyncio.Event()
    watcher = asyncio.create_task(cancel_after(cancel, 0.2))

    _, outcome = await _run_with_child_callbacks(
        tmp_path,
        _ScriptedProvider(respond),
        on_started=calls.started,
        on_finished=calls.finished,
        cancel=cancel,
    )
    await watcher

    assert outcome.stop_reason == "ABORTED"
    assert calls.kinds() == ["started", "finished"]
    child = read_events(_child_paths(tmp_path)[0])
    end = next(record for record in child if record.type == "session/end")
    assert end.payload["stop_reason"] == "ABORTED"


async def test_the_started_callback_hands_over_the_handle_the_child_waits_on(
    tmp_path: Path,
) -> None:
    """C-02 S1：起跑回调第四参就是子会话在等的那个 `asyncio.Event`。

    在回调里立刻 `set()` 一次（子会话还没写出任何记录）：它仍按自己的取消收尾路径
    闭合（`session/start` … `error/abort` → `step/end` → `turn/end` → `session/end`），
    两个回调仍各一次——「派发后立刻取消」也不留半截日志。
    """
    calls = _CallbackLog()
    handled: list[asyncio.Event] = []

    def on_started(
        child_env: SessionEnv, tool_call_id: str | None, task: str, cancel: asyncio.Event
    ) -> None:
        calls.started(child_env, tool_call_id, task, cancel)
        handled.append(cancel)
        cancel.set()

    # 取消在子会话第一次模型调用前后都可能落地：多垫两条收尾条目，父轮总有话可说。
    entries = [tool_call_entry("subagent", "c1", task="子任务"), DONE, DONE, DONE]

    _, outcome = await _run_with_child_callbacks(
        tmp_path,
        FixtureProvider(entries=entries),
        on_started=on_started,
        on_finished=calls.finished,
    )

    # 取消只作用于子会话：父轮照常收尾。
    assert outcome.stop_reason == "MODEL_COMPLETED"
    assert len(handled) == 1
    assert isinstance(handled[0], asyncio.Event)
    assert calls.kinds() == ["started", "finished"]
    child = read_events(_child_paths(tmp_path)[0])
    assert child[0].type == "session/start"
    assert [record.type for record in child[-4:]] == [
        "error/abort",
        "step/end",
        "turn/end",
        "session/end",
    ]
    assert child[-1].payload["stop_reason"] == "ABORTED"


async def test_a_cancelled_child_leaves_the_parent_result_without_a_receipt(
    tmp_path: Path,
) -> None:
    """C-02 S2：子会话被取消后父结果**不带**结构化回执。

    取消只让子会话在自己的边界收尾：父那条 `tool/result` 没有 `subagent` 键，
    摘要句里带 `（ABORTED）`，父轮继续跑完。结果词是 `TOOL_IO_FAILED`——BL-08 把
    「取消不是完成」收进唯一一张 `stop_reason → status` 表（`components.subagent_status_of`），
    回执面的 `status` 因此从 `ok` 变成 `io_failed`；回执本身仍然不产出，结果词仍取既有映射。
    """
    handles: list[asyncio.Event] = []
    watchers: list[asyncio.Task[None]] = []

    def on_started(
        child_env: SessionEnv, tool_call_id: str | None, task: str, cancel: asyncio.Event
    ) -> None:
        handles.append(cancel)
        watchers.append(asyncio.create_task(cancel_after(cancel, 0.3)))

    async def respond(index: int, messages: Sequence[Message]) -> AssistantTurn:
        if index == 1:
            return _turn(
                "派一个",
                calls=[ToolCall(id="c1", name="subagent", arguments={"task": "长任务"})],
            )
        if index == 2:
            return _turn(
                "先跑一条慢命令",
                calls=[
                    ToolCall(
                        id="c2",
                        name="bash",
                        arguments={"command": "sleep 5", "timeout_seconds": 5},
                    )
                ],
            )
        return _turn("父结束")

    log, outcome = await _run_with_child_callbacks(
        tmp_path, _ScriptedProvider(respond), on_started=on_started
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    assert len(handles) == 1
    await asyncio.gather(*watchers)
    child_id = _child_paths(tmp_path)[0].stem
    child = read_events(_child_paths(tmp_path)[0])
    assert child[-1].payload["stop_reason"] == "ABORTED"
    result = next(record for record in read_events(log.path) if record.type == "tool/result")
    # BL-08：取消落失败侧（同一张表），但回执仍然不产出。
    assert result.payload["outcome"] == "TOOL_IO_FAILED"
    assert "subagent" not in result.payload
    assert f"子会话 {child_id} 失败（ABORTED）" in str(result.payload["content"])
    # 父日志里没有 `error/abort`：取消没有波及父轮。
    assert [record.type for record in read_events(log.path)].count("error/abort") == 0


class _ParentRunner:
    """只在子会话清单里露身份的父 runner；子会话不应真的执行命令。"""

    platform = "sentinel-parent"

    @property
    def info(self) -> ComponentInfo:
        return ComponentInfo("runner/sentinel-parent", "1.0.0", "000000000000")

    async def run(
        self,
        command: str,
        *,
        cwd: Path,
        timeout_seconds: int,
        sandbox: str,
        os_write_deny: bool = False,
    ) -> Any:
        raise AssertionError(f"子会话不应真的执行命令：{command}")


async def test_child_inherits_the_parent_command_runner(tmp_path: Path) -> None:
    """子会话由父组合 `replace` 派生：`runner` 随父继承，清单末项与父相同。"""
    entries = [
        tool_call_entry("subagent", "c1", task="随便"),
        {"content": "子完成", "finish_reason": "stop"},
        DONE,
    ]

    _, outcome = await run_fixture_session(
        tmp_path,
        "s-parent",
        entries,
        registry=delegation_registry(),
        prompt="父任务",
        components=replace(DEFAULT_TEST_COMPONENTS, runner=_ParentRunner()),
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    child = read_events(_child_paths(tmp_path)[0])
    assert child[0].payload["components"][-1]["id"] == "runner/sentinel-parent"


async def test_subagent_writes_its_own_log(tmp_path: Path) -> None:
    """子会话从空对话起步：自己的 `session/start` 带 entry / parent_session_id / depth。"""
    entries = [
        tool_call_entry("subagent", "c1", task="读 a.md 并总结"),
        {"content": "子会话的最终答案", "finish_reason": "stop"},
        DONE,
    ]

    parent_path, outcome = await _run(tmp_path, entries)

    assert outcome.stop_reason == "MODEL_COMPLETED"
    children = _child_paths(tmp_path)
    assert len(children) == 1
    start = read_events(children[0])[0]
    assert start.type == "session/start"
    assert start.payload["entry"] == "subagent"
    assert start.payload["parent_session_id"] == "s-parent"
    assert start.payload["parent_tool_call_id"] == "c1"
    assert start.payload["depth"] == 1
    # 项目锚随父会话继承（recall 只在本项目内检索）。
    assert start.payload["project_root"] == read_events(parent_path)[0].payload["project_root"]
    # spawn 不 fork：子会话的第一条内容就是它的任务，没有父会话的历史。
    messages = read_events(children[0])
    assert [record.type for record in messages[:3]] == [
        "session/start",
        "turn/start",
        "step/start",
    ]


async def test_parent_log_has_only_the_tool_pair(tmp_path: Path) -> None:
    """子会话内部调了工具、调了两次模型，父日志里仍只有一对 subagent 记录。"""
    (tmp_path / "a.md").write_text("内容\n", encoding="utf-8")
    entries = [
        tool_call_entry("subagent", "c1", task="读 a.md 并总结"),
        tool_call_entry("read", "c2", file_path="a.md"),
        {"content": "子会话读完了 a.md", "finish_reason": "stop"},
        DONE,
    ]

    log_path, outcome = await _run(tmp_path, entries)

    assert outcome.stop_reason == "MODEL_COMPLETED"
    records = read_events(log_path)
    assert [record.payload["name"] for record in records if record.type == "tool/call"] == [
        "subagent"
    ]
    assert len([record for record in records if record.type == "tool/result"]) == 1
    assert not any(record.type == "session/start" for record in records[1:])
    # 子会话的模型回复与工具过程都在它自己的日志里。
    child = read_events(_child_paths(tmp_path)[0])
    assert [record.payload["name"] for record in child if record.type == "tool/call"] == ["read"]


async def test_subagent_result_is_the_final_text_not_the_child_log(tmp_path: Path) -> None:
    """父上下文只装子会话的最终文本：不是 JSONL、不是子会话的完整过程。"""
    (tmp_path / "a.md").write_text("内容\n", encoding="utf-8")
    entries = [
        tool_call_entry("subagent", "c1", task="读 a.md 并总结"),
        tool_call_entry("read", "c2", file_path="a.md"),
        {"content": "子会话的结论：内容两个字", "finish_reason": "stop"},
        DONE,
    ]

    log_path, _ = await _run(tmp_path, entries)

    result = next(record for record in read_events(log_path) if record.type == "tool/result")
    assert result.payload["content"].endswith("子会话最后的文本：\n子会话的结论：内容两个字")
    assert "session/start" not in str(result.payload["content"])
    assert "tool_call_id" not in str(result.payload["content"])


async def test_child_session_context_is_empty_but_for_the_task(tmp_path: Path) -> None:
    """子会话的上下文只有受保护头部加任务本身：父会话的历史一个字都不进去。"""
    entries = [
        tool_call_entry("subagent", "c1", task="只做这一件事"),
        {"content": "收到", "finish_reason": "stop"},
        DONE,
    ]

    await _run(tmp_path, entries)

    child = read_events(_child_paths(tmp_path)[0])
    assembled = next(record for record in child if record.type == "context/assembled")
    assert "被委派的子代理" in assembled.payload["messages"][0]["content"]
    roles = [message["role"] for message in assembled.payload["messages"]]
    assert roles == ["system", "user"]
    assert "父任务" not in str(assembled.payload["messages"])
    assert assembled.payload["messages"][-1]["content"] == "只做这一件事"


async def test_depth_exceeded_is_a_result(tmp_path: Path) -> None:
    """`maxDepth = 1`：子代理（depth 1）再派子代理得到结果词，父回合继续（design D3）。"""
    entries = [
        tool_call_entry("subagent", "c1", task="先派一个子代理"),
        tool_call_entry("subagent", "c2", task="子代理又想派子代理"),
        {"content": "我不该派子代理", "finish_reason": "stop"},
        DONE,
    ]

    _, outcome = await _run(tmp_path, entries)

    assert outcome.stop_reason == "MODEL_COMPLETED"
    child = read_events(_child_paths(tmp_path)[0])
    results = [record.payload for record in child if record.type == "tool/result"]
    assert [result["outcome"] for result in results] == ["DEPTH_EXCEEDED"]
    # 被拒的那次没有建出孙会话：目录里只有父子两份日志。
    assert len(_child_paths(tmp_path)) == 1


async def test_activation_limit_is_a_result(tmp_path: Path) -> None:
    """每父会话 8 个活跃子代理：额度用完时是结果词，不是异常（design D3）。"""
    _, env = build_session_env(tmp_path, "s-parent", FixtureProvider(entries=[]))
    env.delegation.active = MAX_ACTIVE_SUBAGENTS

    outcome = await dispatch_call(
        tmp_path,
        "subagent",
        {"task": "再来一个"},
        registry=delegation_registry(),
        session=env,
    )

    assert outcome.result.outcome == "ACTIVATION_LIMIT_REACHED"
    assert str(MAX_ACTIVE_SUBAGENTS) in outcome.result.content
    # 被拒的调用既不动额度，也不建子日志。
    assert env.delegation.active == MAX_ACTIVE_SUBAGENTS
    assert [path.name for path in tmp_path.glob("*.jsonl")] == ["s-parent.jsonl"]


class _RecordingGate:
    """父会话的问人门：一律批准，并记下被问过哪些工具。"""

    def __init__(self) -> None:
        self.asked: list[str] = []

    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> ApprovalDecision:
        self.asked.append(tool_name)
        return "APPROVED"


async def test_a_plain_child_approval_is_unavailable(tmp_path: Path) -> None:
    """普通子会话（没有名字）问人仍是 UNAVAILABLE：不继承父的放行，也不等父代答（D4）。

    S3-A 只把**成员**的审批门换成可被宿主应答的那个；没有宿主的普通 `subagent` 一行不变。
    """
    entries = [
        tool_call_entry("subagent", "c1", task="改一个文件"),
        tool_call_entry("write", "c2", file_path="out.md", content="写进去\n"),
        DONE,
    ]

    gate = _RecordingGate()
    log, outcome = await run_fixture_session(
        tmp_path,
        "s-parent",
        entries,
        registry=delegation_registry(),
        prompt="父任务",
        approval="ask",
        approval_gate=gate,
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    child = read_events(_child_paths(tmp_path)[0])
    assert [record.payload["outcome"] for record in child if record.type == "tool/result"] == [
        "DENIED_BY_APPROVAL"
    ]
    fence = next(record for record in child if record.type == "error/fence")
    assert fence.payload["code"] == "APPROVAL_UNAVAILABLE"
    assert not (tmp_path / "out.md").exists()
    # 子会话的提问没有转给父会话的问人门：父一次都没被问过。
    assert gate.asked == []
    # 子会话被拒，父拿到的也是拒绝结果词：父回合继续，但「没写成」不能被读成成功。
    parent_result = next(record for record in read_events(log.path) if record.type == "tool/result")
    assert parent_result.payload["outcome"] == "DENIED_BY_APPROVAL"
    assert "APPROVAL_UNAVAILABLE" in parent_result.payload["content"]
    # 失败路径的回执与成功路径同形：状态、停止原因、失败码都取子会话自己的收尾。
    receipt = parent_result.payload["subagent"]
    assert receipt["status"] == "denied_by_approval"
    assert receipt["stop_reason"] == "FENCE_DENIED"
    assert receipt["failure_code"] == "APPROVAL_UNAVAILABLE"
    assert receipt["child_session_id"] == _child_paths(tmp_path)[0].stem
    # 失败时三段分行：摘要、子会话的收尾文本、诊断各占一行（2.2）。
    child_id = _child_paths(tmp_path)[0].stem
    lines = str(parent_result.payload["content"]).splitlines()
    assert lines[:3] == [
        f"子会话 {child_id} 失败（APPROVAL_UNAVAILABLE）",
        "子会话最后的文本：",
        "调用 write",
    ]
    assert lines[3].startswith(f"子会话 {child_id} 被围栏拒绝（APPROVAL_UNAVAILABLE）：")
    assert len(lines) == 4


Respond = Callable[[int, Sequence[Message]], Awaitable[AssistantTurn]]


class _MemberSink:
    """成员审批门要的那块登记面（S3-A）：`approvals` 是字典，另记被问过的 id 与登记信号。"""

    def __init__(self) -> None:
        self.stopping = False
        self.asked: list[str] = []
        self.registered = asyncio.Event()
        self.approvals: dict[str, asyncio.Future[bool | None]] = _RegisteredDict(self)


class _RegisteredDict(dict[str, asyncio.Future[bool | None]]):
    """登记即置位：`registered` 于是是「门已经在等」的事实，不是猜出来的时序。"""

    def __init__(self, sink: _MemberSink) -> None:
        super().__init__()
        self._sink = sink

    def __setitem__(self, key: str, value: asyncio.Future[bool | None]) -> None:
        super().__setitem__(key, value)
        self._sink.registered.set()


async def test_a_member_approval_asks_the_host_once(tmp_path: Path) -> None:
    """S3-A A1：成员写文件时审批门被问恰好 1 次，id 就是那次 `tool/call` 的 id。"""
    sink = _MemberSink()
    gate = MemberApprovalGate()
    gate.bind(sink, timeout=None)
    entries = [tool_call_entry("write", "c2", file_path="out.md", content="写进去\n"), DONE]

    async def answer() -> None:
        await sink.registered.wait()
        for call_id in list(sink.approvals):
            sink.asked.append(call_id)
            sink.approvals[call_id].set_result(True)

    answering = asyncio.create_task(answer())
    try:
        log, outcome = await run_fixture_session(
            tmp_path,
            "s-member",
            entries,
            approval="ask",
            approval_gate=gate,
            entry=ENTRY_SUBAGENT,
        )
    finally:
        answering.cancel()

    records = read_events(log.path)
    assert outcome.stop_reason == "MODEL_COMPLETED"
    assert sink.asked == ["c2"]
    assert [record.payload["tool_call_id"] for record in records if record.type == "tool/call"] == [
        "c2"
    ]
    assert [record.payload["outcome"] for record in records if record.type == "tool/result"] == [
        "OK"
    ]
    # 批准之后写真的落了盘：结论不是「问过了但没放行」。
    assert (tmp_path / "out.md").read_text(encoding="utf-8") == "写进去\n"


async def test_a_member_gate_fails_closed_without_an_answer() -> None:
    """没有登记面 / 超时都塌成 `UNAVAILABLE`（不默认批准），且不留未决 future。"""
    unbound = MemberApprovalGate()
    assert (
        await unbound.request(tool_call_id="c2", tool_name="write", detail="o.md") == "UNAVAILABLE"
    )

    silent = _MemberSink()
    timing_out = MemberApprovalGate()
    timing_out.bind(silent, timeout=0.05)
    assert (
        await timing_out.request(tool_call_id="c2", tool_name="write", detail="o.md")
        == "UNAVAILABLE"
    )
    assert silent.approvals == {}


class _ScriptedProvider:
    """按调用序号回放的桩：第 n 次 `generate` 交给 `respond` 决定（并发下序号由锁分配）。"""

    def __init__(self, respond: Respond) -> None:
        self._respond = respond
        self._calls = 0
        self._lock = asyncio.Lock()

    async def generate(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        signal: asyncio.Event,
        on_delta: DeltaSink | None = None,
        on_reasoning: object = None,
        on_tool_delta: object = None,
    ) -> AssistantTurn:
        async with self._lock:
            self._calls += 1
            index = self._calls
        return await self._respond(index, messages)


def _turn(content: str = "", *, calls: Sequence[ToolCall] = ()) -> AssistantTurn:
    return AssistantTurn(
        content=content,
        finish_reason="tool_calls" if calls else "stop",
        tool_calls=list(calls),
    )


async def _run_with(
    tmp_path: Path, provider: _ScriptedProvider, *, cancel: asyncio.Event | None = None
) -> tuple[Path, RunOutcome]:
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-parent",
        provider,
        prompt="父任务",
        registry=delegation_registry(),
        cancel=cancel,
    )
    return log.path, outcome


async def test_two_subagents_run_in_parallel(tmp_path: Path) -> None:
    """同一批两个 `subagent` 真并发：wall-clock 小于串行基线，结果按完成顺序落盘。"""

    starts: dict[str, float] = {}

    async def respond(index: int, messages: Sequence[Message]) -> AssistantTurn:
        if index == 1:
            return _turn(
                "派两个",
                calls=[
                    ToolCall(id="c1", name="subagent", arguments={"task": "子任务甲"}),
                    ToolCall(id="c2", name="subagent", arguments={"task": "子任务乙"}),
                ],
            )
        if index in (2, 3):
            task = messages[-1].content or ""
            starts[task] = time.monotonic()
            await asyncio.sleep(0.2 if "甲" in task else 0.4)
            return _turn(f"{task}做完了")
        return _turn("父结束")

    started = time.monotonic()
    log_path, outcome = await _run_with(tmp_path, _ScriptedProvider(respond))
    elapsed = time.monotonic() - started

    assert outcome.stop_reason == "MODEL_COMPLETED"
    # 串行基线是 0.2 + 0.4；真并发的判据是「两个子任务几乎同时开始」，
    # 不拿绝对耗时卡机器速度（Windows CI 抖动会让 0.55 误红）。
    assert abs(starts["子任务甲"] - starts["子任务乙"]) < 0.1
    assert elapsed < 1.0
    results = [record.payload for record in read_events(log_path) if record.type == "tool/result"]
    assert [result["tool_call_id"] for result in results] == ["c1", "c2"]
    assert [str(result["content"]).splitlines()[-1] for result in results] == [
        "子任务甲做完了",
        "子任务乙做完了",
    ]


async def test_parent_cancel_cancels_the_child(tmp_path: Path) -> None:
    """父段取消传播到子会话：子按 ABORTED 收尾，父那一条是 TOOL_CANCELLED。"""

    async def respond(index: int, messages: Sequence[Message]) -> AssistantTurn:
        if index == 1:
            return _turn(
                "派一个",
                calls=[ToolCall(id="c1", name="subagent", arguments={"task": "长任务"})],
            )
        if index == 2:
            return _turn(
                "先跑一条慢命令",
                calls=[
                    ToolCall(
                        id="c2",
                        name="bash",
                        arguments={"command": "sleep 5", "timeout_seconds": 5},
                    )
                ],
            )
        return _turn("不该走到这里")

    cancel = asyncio.Event()
    watcher = asyncio.create_task(cancel_after(cancel, 0.2))

    log_path, outcome = await _run_with(tmp_path, _ScriptedProvider(respond), cancel=cancel)
    await watcher

    assert outcome.stop_reason == "ABORTED"
    parent_result = next(record for record in read_events(log_path) if record.type == "tool/result")
    assert parent_result.payload["outcome"] == "TOOL_CANCELLED"
    # 取消的父结果由 `dispatch.py` 兜底构造，没有回执落点（人裁 A，2026-12-20）。
    assert "subagent" not in parent_result.payload
    child = read_events(_child_paths(tmp_path)[0])
    end = next(record for record in child if record.type == "session/end")
    assert end.payload["stop_reason"] == "ABORTED"


async def test_a_completed_child_result_survives_parent_cancel(tmp_path: Path) -> None:
    """取消只带走还在跑的子会话；已经完成的那条结果留在父日志里。"""

    async def respond(index: int, messages: Sequence[Message]) -> AssistantTurn:
        if index == 1:
            return _turn(
                "派两个",
                calls=[
                    ToolCall(id="c1", name="subagent", arguments={"task": "快任务"}),
                    ToolCall(id="c2", name="subagent", arguments={"task": "慢任务"}),
                ],
            )
        task = messages[-1].content or ""
        if "快" in task:
            return _turn("快任务完成")
        return _turn(
            "先跑一条慢命令",
            calls=[
                ToolCall(
                    id="c3",
                    name="bash",
                    arguments={"command": "sleep 5", "timeout_seconds": 5},
                )
            ],
        )

    cancel = asyncio.Event()
    watcher = asyncio.create_task(cancel_after(cancel, 0.3))

    log_path, outcome = await _run_with(tmp_path, _ScriptedProvider(respond), cancel=cancel)
    await watcher

    assert outcome.stop_reason == "ABORTED"
    results = {
        record.payload["tool_call_id"]: record.payload
        for record in read_events(log_path)
        if record.type == "tool/result"
    }
    assert results["c1"]["outcome"] == "OK"
    assert str(results["c1"]["content"]).endswith("快任务完成")
    assert results["c2"]["outcome"] == "TOOL_CANCELLED"


async def test_a_blank_task_is_an_argument_error(tmp_path: Path) -> None:
    """`task` 必须自足且有内容：空白是入参错误，不是一次空委派。"""
    _, env = build_session_env(tmp_path, "s-parent", FixtureProvider(entries=[]))

    outcome = await dispatch_call(
        tmp_path, "subagent", {"task": "   "}, registry=delegation_registry(), session=env
    )

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"


async def test_a_child_without_final_text_still_returns_a_result(tmp_path: Path) -> None:
    """子会话用完了回合数、最后一条回复没有正文时，父拿到的是一句说明，不是空串。"""
    (tmp_path / "a.md").write_text("内容\n", encoding="utf-8")
    entries = [
        tool_call_entry("subagent", "c1", task="一直读", max_steps=1),
        {
            "content": "",
            "finish_reason": "tool_calls",
            "tool_calls": [{"id": "c2", "name": "read", "arguments": {"file_path": "a.md"}}],
        },
        DONE,
    ]

    log, outcome = await run_fixture_session(
        tmp_path, "s-parent", entries, registry=delegation_registry(), prompt="父任务"
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    result = next(record for record in read_events(log.path) if record.type == "tool/result")
    assert result.payload["content"].splitlines()[1:] == ["它没有留下收尾文本。"]
    assert "MAX_STEPS" in str(result.payload["content"])


async def test_the_tool_needs_a_session_runtime(tmp_path: Path) -> None:
    """没有会话运行时的派发（例如将来的宿主内复用）是结果，不是异常。"""
    outcome = await dispatch_call(
        tmp_path, "subagent", {"task": "看文件"}, registry=delegation_registry()
    )

    assert outcome.result.outcome == "TOOL_IO_FAILED"
    assert "会话运行时" in outcome.result.content


async def test_the_child_sandbox_cannot_be_wider_than_the_parent(tmp_path: Path) -> None:
    """`sandbox` 只能收窄：宽于父会话的请求是入参错误，不能绕过服务器级许可（ADR-0036）。"""
    _, env = build_session_env(tmp_path, "s-parent", FixtureProvider(entries=[]))

    outcome = await dispatch_call(
        tmp_path,
        "subagent",
        {"task": "写文件", "sandbox": "danger-full-access"},
        registry=delegation_registry(),
        session=env,
    )

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"
    assert "不能比父会话宽" in outcome.result.content
    assert [path.name for path in tmp_path.glob("*.jsonl")] == ["s-parent.jsonl"]


async def test_the_child_sandbox_can_be_narrowed(tmp_path: Path) -> None:
    """收窄是许可的：子会话在 read-only 下改文件，拒绝来自它自己的围栏。"""
    entries = [
        tool_call_entry("subagent", "c1", task="试着写", sandbox="read-only"),
        tool_call_entry("write", "c2", file_path="out.md", content="写进去\n"),
        {"content": "写不了", "finish_reason": "stop"},
        DONE,
    ]

    log, outcome = await run_fixture_session(
        tmp_path, "s-parent", entries, registry=delegation_registry(), prompt="父任务"
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    child = read_events(_child_paths(tmp_path)[0])
    assert [record.payload["outcome"] for record in child if record.type == "tool/result"] == [
        "DENIED_BY_FENCE"
    ]
    fence = next(record for record in child if record.type == "error/fence")
    assert fence.payload["code"] == "SANDBOX_DENIES_WRITE"
    assert not (tmp_path / "out.md").exists()
    # 档位拒绝也回到父：它拿到的是围栏拒绝词，不是一句「写不了」的成功文本。
    parent_result = next(record for record in read_events(log.path) if record.type == "tool/result")
    assert parent_result.payload["outcome"] == "DENIED_BY_FENCE"
    assert "SANDBOX_DENIES_WRITE" in parent_result.payload["content"]


async def test_a_child_model_failure_is_a_failure(tmp_path: Path) -> None:
    """子会话的模型失败不能读成「成功了但没说话」：父拿到的是失败结果（不变量 B）。"""
    entries = [tool_call_entry("subagent", "c1", task="干点活")]

    log, outcome = await _run(tmp_path, entries)

    assert outcome.stop_reason == "PROVIDER_ERROR"
    result = next(record for record in read_events(log) if record.type == "tool/result")
    assert result.payload["outcome"] == "TOOL_IO_FAILED"
    assert "模型调用失败" in result.payload["content"]
    assert "PROVIDER_EXHAUSTED" in result.payload["content"]


async def test_subagent_is_denied_before_spawn_when_network_access_is_off(
    tmp_path: Path,
) -> None:
    entries = [tool_call_entry("subagent", "c1", task="干点活"), DONE]

    log, outcome = await run_fixture_session(
        tmp_path,
        "s-parent",
        entries,
        registry=delegation_registry(),
        prompt="父任务",
        network_access=False,
    )

    assert outcome.stop_reason == "NETWORK_ERROR"
    assert outcome.steps == 1
    assert _child_paths(tmp_path) == []
    result = next(record for record in read_events(log.path) if record.type == "tool/result")
    assert result.payload["outcome"] == "NETWORK_DISABLED"
    assert result.payload["content"] == "无法联网：当前会话已关闭联网权限"


class _ChildNetworkFailureProvider:
    """父的第一步照常派发 subagent，子会话的模型调用立刻断网。"""

    def __init__(self) -> None:
        self.calls = 0

    async def generate(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec], signal: Any, **kwargs: Any
    ) -> AssistantTurn | ProviderFailure:
        self.calls += 1
        if self.calls == 1:
            return AssistantTurn(
                content="",
                finish_reason="tool_calls",
                tool_calls=[ToolCall(id="c1", name="subagent", arguments={"task": "干点活"})],
            )
        return ProviderFailure("PROVIDER_TRANSPORT", "connection refused")


async def test_a_child_network_failure_stops_the_parent_turn(tmp_path: Path) -> None:
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-parent",
        _ChildNetworkFailureProvider(),
        registry=delegation_registry(),
        prompt="父任务",
        max_steps=4,
    )

    assert outcome.stop_reason == "NETWORK_ERROR"
    assert outcome.steps == 1
    result = next(record for record in read_events(log.path) if record.type == "tool/result")
    assert result.payload["outcome"] == "NETWORK_ERROR"
    assert result.payload["content"].startswith("无法联网：")
    child = read_events(_child_paths(tmp_path)[0])
    assert [record.payload["stop_reason"] for record in child if record.type == "turn/end"] == [
        "NETWORK_ERROR"
    ]


async def test_no_preset_inherits_the_parent_tools(tmp_path: Path) -> None:
    """没有 `[subagent]` 配置：子会话继承父的整张表，派发照常（DSH 的缺省）。"""
    entries = [
        tool_call_entry("subagent", "c1", task="做个小事"),
        {"content": "好", "finish_reason": "stop"},
        DONE,
    ]

    log, outcome = await run_fixture_session(
        tmp_path, "s-parent", entries, registry=delegation_registry(), prompt="父任务"
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    parent = read_events(log.path)[0]
    child = read_events(_child_paths(tmp_path)[0])[0]
    assert child.payload["tools"] == parent.payload["tools"]
    assert "preset" not in child.payload


async def test_a_child_inherits_the_parent_tool_policy(tmp_path: Path) -> None:
    """fake 策略遮蔽 `bash`：子会话继承同一策略，子里的 `bash` 调用也是 `UNKNOWN_TOOL`。"""
    entries: list[dict[str, object]] = [
        tool_call_entry("subagent", "c1", task="试一下 bash"),
        tool_call_entry("bash", "c2", command="echo hi"),
        {"content": "子完成", "finish_reason": "stop"},
        DONE,
    ]

    _, outcome = await run_fixture_session(
        tmp_path,
        "s-parent",
        entries,
        registry=delegation_registry(),
        prompt="父任务",
        components=replace(DEFAULT_TEST_COMPONENTS, tool=_HideBashPolicy()),
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    child = read_events(_child_paths(tmp_path)[0])
    assert child[0].payload["tools"] == ["read", "write", "edit", "glob", "grep", "subagent"]
    assert [r.payload["outcome"] for r in child if r.type == "tool/result"] == ["UNKNOWN_TOOL"]


async def test_a_child_without_a_preset_does_not_inherit_host_tools(tmp_path: Path) -> None:
    """没有 preset 的子代理继承父工具表，但宿主能力必须重新裁成空集。"""
    entries: list[dict[str, object]] = [
        tool_call_entry("subagent", "c1", task="看 a.md"),
        {"content": "子完成", "finish_reason": "stop"},
        DONE,
    ]

    _, outcome = await run_fixture_session(
        tmp_path,
        "s-parent",
        entries,
        registry=build_registry(None),
        prompt="父任务",
        components=replace(DEFAULT_TEST_COMPONENTS, tool=DefaultToolPolicy()),
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    child = read_events(_child_paths(tmp_path)[0])
    tools = set(child[0].payload["tools"])  # type: ignore[arg-type]
    assert tools.isdisjoint({"present", "ask_user"})
    assert child[0].payload["capabilities"] == []


async def test_a_child_inherits_the_parent_memory_store(tmp_path: Path) -> None:
    entries: list[dict[str, object]] = [
        tool_call_entry("subagent", "c1", task="记一下"),
        {"content": "子完成", "finish_reason": "stop"},
        DONE,
    ]

    _, outcome = await run_fixture_session(
        tmp_path,
        "s-parent",
        entries,
        registry=delegation_registry(),
        prompt="父任务",
        components=replace(DEFAULT_TEST_COMPONENTS, memory=_SentinelMemoryStore()),
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    child = read_events(_child_paths(tmp_path)[0])
    loaded = [event for event in child if event.type == "memory/loaded"]
    assert len(loaded) == 1
    assert "子会话记忆" in loaded[0].payload["content"]


async def test_a_preset_decides_the_child_tools(tmp_path: Path) -> None:
    """预设生效：子工具表是 preset 的那几个，preset 之外的在子会话里是 UNKNOWN_TOOL。"""
    reader = ToolRegistry([d for d in file_tool_definitions() if d.name in {"read", "glob"}])
    policy = DefaultSubagentPolicy(default="reader", allowed=(), registries={"reader": reader})
    registry = ToolRegistry(
        [*file_tool_definitions(), *bash_tool_definitions(), *subagent_tool_definitions(policy)]
    )
    (tmp_path / "a.md").write_text("内容\n", encoding="utf-8")
    entries = [
        tool_call_entry("subagent", "c1", task="只看文件"),
        tool_call_entry("write", "c2", file_path="out.md", content="x\n"),
        {"content": "写不了", "finish_reason": "stop"},
        DONE,
    ]

    _, outcome = await run_fixture_session(
        tmp_path,
        "s-parent",
        entries,
        registry=registry,
        prompt="父任务",
        components=replace(DEFAULT_TEST_COMPONENTS, subagent=policy),
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    child_log = read_events(_child_paths(tmp_path)[0])
    assert child_log[0].payload["preset"] == "reader"
    assert child_log[0].payload["tools"] == ["read", "glob"]
    assert [r.payload["outcome"] for r in child_log if r.type == "tool/result"] == ["UNKNOWN_TOOL"]


async def test_an_explicit_agent_preset_selects_the_child_tools(tmp_path: Path) -> None:
    """白名单里的显式 agent_preset 决定子工具表：默认 reader，显式 writer 就用 writer。"""
    raw = {
        "preset": "reader",
        "allowed_presets": ["reader", "writer"],
        "presets": {
            "reader": {"tools": ["read"]},
            "writer": {"tools": ["write"]},
        },
    }
    policy = build_subagent_policy(raw)
    assert isinstance(policy, DefaultSubagentPolicy)
    registry = build_registry(None, skills=(), subagent_policy=policy)
    assert isinstance(registry, ToolRegistry)
    entries = [
        tool_call_entry("subagent", "c1", task="写个文件", agent_preset="writer"),
        {"content": "子完成", "finish_reason": "stop"},
        DONE,
    ]

    _, outcome = await run_fixture_session(
        tmp_path,
        "s-parent",
        entries,
        registry=registry,
        prompt="父任务",
        components=replace(DEFAULT_TEST_COMPONENTS, subagent=policy),
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    child = read_events(_child_paths(tmp_path)[0])
    assert child[0].payload["preset"] == "writer"
    assert child[0].payload["tools"] == ["write"]


async def test_a_preset_can_give_a_tool_the_parent_lacks(tmp_path: Path) -> None:
    """preset 从内置目录组合，不导入父的局部工具表：父只有 read/glob，子仍可有 bash。"""
    raw = {"preset": "runner", "presets": {"runner": {"tools": ["bash"]}}}
    policy = build_subagent_policy(raw)
    assert isinstance(policy, DefaultSubagentPolicy)
    registry = build_registry(["read", "glob", "subagent"], skills=(), subagent_policy=policy)
    assert isinstance(registry, ToolRegistry)
    entries = [
        tool_call_entry("subagent", "c1", task="跑一条命令"),
        tool_call_entry("bash", "c2", command="echo hi"),
        {"content": "跑完了", "finish_reason": "stop"},
        DONE,
    ]

    _, outcome = await run_fixture_session(
        tmp_path,
        "s-parent",
        entries,
        registry=registry,
        prompt="父任务",
        components=replace(DEFAULT_TEST_COMPONENTS, subagent=policy),
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    child_log = read_events(_child_paths(tmp_path)[0])
    assert child_log[0].payload["tools"] == ["bash"]
    assert [r.payload["outcome"] for r in child_log if r.type == "tool/result"] == ["OK"]


async def test_an_unknown_preset_is_a_result(tmp_path: Path) -> None:
    """运行期解析不到的 preset 是结果词，不建子会话（真理源是装配期的快照）。"""
    policy = DefaultSubagentPolicy(default="ghost", allowed=(), registries={})
    registry = ToolRegistry([*file_tool_definitions(), *subagent_tool_definitions(policy)])
    _, env = build_session_env(
        tmp_path,
        "s-parent",
        FixtureProvider(entries=[]),
        components=replace(DEFAULT_TEST_COMPONENTS, subagent=policy),
    )

    outcome = await dispatch_call(
        tmp_path, "subagent", {"task": "做个小事"}, registry=registry, session=env
    )

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"
    assert "ghost" in outcome.result.content
    assert [path.name for path in tmp_path.glob("*.jsonl")] == ["s-parent.jsonl"]


async def test_the_tools_argument_is_gone(tmp_path: Path) -> None:
    """`subagent.tools` 已删除：schema 里没有它，传了是入参错误。"""
    registry = build_registry(None)
    assert isinstance(registry, ToolRegistry)
    definition = registry.lookup("subagent")
    assert definition is not None
    schema = definition.args_model.model_json_schema()
    assert "tools" not in schema["properties"]

    outcome = await dispatch_call(
        tmp_path, "subagent", {"task": "做个小事", "tools": ["read"]}, registry=registry
    )
    assert outcome.result.outcome == "TOOL_ARGS_INVALID"


async def test_the_child_header_carries_the_preset_persona(tmp_path: Path) -> None:
    """preset 的 persona 进子 session/start.payload 与受保护头部（M14）。"""
    reviewer = ToolRegistry([d for d in file_tool_definitions() if d.name == "read"])
    policy = DefaultSubagentPolicy(
        default="reviewer",
        allowed=(),
        registries={"reviewer": reviewer},
        personas={"reviewer": "你是一位严格的评审者，回答必须先指出风险。"},
    )
    registry = ToolRegistry([*file_tool_definitions(), *subagent_tool_definitions(policy)])
    entries = [
        tool_call_entry("subagent", "c1", task="看 a.md"),
        {"content": "看完了", "finish_reason": "stop"},
        DONE,
    ]

    _, outcome = await run_fixture_session(
        tmp_path,
        "s-parent",
        entries,
        registry=registry,
        prompt="父任务",
        components=replace(DEFAULT_TEST_COMPONENTS, subagent=policy),
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    child = read_events(_child_paths(tmp_path)[0])
    assert child[0].payload["preset_persona"] == "你是一位严格的评审者，回答必须先指出风险。"
    assembled = next(record for record in child if record.type == "context/assembled")
    assert "严格的评审者" in assembled.payload["messages"][0]["content"]


async def test_the_child_session_gets_its_own_contract_message(
    tmp_path: Path, monkeypatch: object
) -> None:
    """子会话各自注入一份工作区契约（M14a）；父会话那份不受影响。"""

    monkeypatch.setenv("MINIHNS_HOME", str(tmp_path / "home"))  # type: ignore[attr-defined]
    (tmp_path / "home").mkdir()
    (tmp_path / "home" / "AGENTS.md").write_text("全局约定\n", encoding="utf-8")
    (tmp_path / "AGENTS.md").write_text("父工作区约定\n", encoding="utf-8")
    entries = [
        tool_call_entry("subagent", "c1", task="看 a.md"),
        {"content": "完", "finish_reason": "stop"},
        DONE,
    ]

    _, outcome = await run_fixture_session(
        tmp_path, "s-parent", entries, prompt="父任务", registry=build_registry(None)
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    child_log = read_events(_child_paths(tmp_path)[0])
    messages = [
        record
        for record in child_log
        if record.type == "user/message"
        and record.payload.get("source") == "workspace-instructions"
    ]
    assert len(messages) == 1
    assert "父工作区约定" in messages[0].payload["content"]


@dataclass(frozen=True)
class _FixedPolicy:
    """按给定 status 返回的假策略：证明工具只做结果词映射，不自己建子会话。"""

    status: SubagentStatus
    final_text: str = ""
    stop_reason: str | None = None
    detail: str = ""
    info: ComponentInfo = field(
        default_factory=lambda: ComponentInfo("subagent/fixed", "test", "deadbeef0000")
    )

    def allowed_presets(self) -> tuple[str, ...]:
        return ()

    async def spawn(
        self, request: SubagentRequest, parent: Any, *, parent_tool_call_id: str | None
    ) -> SubagentOutcome:
        return SubagentOutcome(
            status=self.status,
            session_id="s-fake",
            final_text=self.final_text,
            stop_reason=self.stop_reason,
            detail=self.detail,
        )


async def _run_with_policy(tmp_path: Path, policy: _FixedPolicy) -> tuple[Path, RunOutcome]:
    entries = [tool_call_entry("subagent", "c1", task="任意任务"), DONE]
    log, outcome = await run_fixture_session(
        tmp_path,
        "s-parent",
        entries,
        registry=delegation_registry(),
        prompt="父任务",
        components=replace(DEFAULT_TEST_COMPONENTS, subagent=policy),
    )
    return log.path, outcome


async def test_a_fake_policy_changes_the_delegation_result(tmp_path: Path) -> None:
    """registry 用默认定义构建、组合期换 fake 策略：仍观察到 fake 的结果（工具不闭包捕获策略）。"""
    log_path, outcome = await _run_with_policy(
        tmp_path, _FixedPolicy(status="ok", final_text="哨兵结论")
    )

    assert outcome.stop_reason == "MODEL_COMPLETED"
    result = next(record for record in read_events(log_path) if record.type == "tool/result")
    assert result.payload["outcome"] == "OK"
    assert result.payload["content"].endswith("子会话最后的文本：\n哨兵结论")
    assert _child_paths(tmp_path) == []


@pytest.mark.parametrize(
    ("status", "word"),
    [
        ("ok", "OK"),
        ("invalid_args", "TOOL_ARGS_INVALID"),
        ("denied_by_approval", "DENIED_BY_APPROVAL"),
        ("denied_by_fence", "DENIED_BY_FENCE"),
        ("io_failed", "TOOL_IO_FAILED"),
        ("depth_exceeded", "DEPTH_EXCEEDED"),
        ("activation_limit", "ACTIVATION_LIMIT_REACHED"),
    ],
)
async def test_outcome_status_maps_to_existing_result_words(
    tmp_path: Path, status: SubagentStatus, word: str
) -> None:
    """2.3 S5：`status → 结果词` 的表逐项判；网络失败那条由网络用例钉 `NETWORK_ERROR`。"""
    log_path, _ = await _run_with_policy(tmp_path, _FixedPolicy(status=status, detail="说明"))

    result = next(record for record in read_events(log_path) if record.type == "tool/result")
    assert result.payload["outcome"] == word
    assert "说明" in result.payload["content"]
    assert _child_paths(tmp_path) == []


async def test_a_fake_ok_without_text_keeps_the_stop_reason(tmp_path: Path) -> None:
    log_path, _ = await _run_with_policy(
        tmp_path, _FixedPolicy(status="ok", stop_reason="MAX_STEPS")
    )

    result = next(record for record in read_events(log_path) if record.type == "tool/result")
    assert result.payload["outcome"] == "OK"
    assert "MAX_STEPS" in str(result.payload["content"])
    assert "它没有留下收尾文本。" in str(result.payload["content"])


# —— C-06 team-member-surface：成员条目（seam ⑦ 委派 / ④ 日志） ——

_ENTRY_KEYS = {
    "session_id",
    "title",
    "status",
    "workspace",
    "created_at",
    "last_seq",
    "turns",
    "parent_session_id",
    "depth",
    "parent_tool_call_id",
}


def _host_state(tmp_path: Path) -> HostState:
    return HostState(defaults=AssemblyRequest(workspace=str(tmp_path), session_dir=str(tmp_path)))


def _member_env(
    tmp_path: Path, session_id: str, *, parent: str = "s-parent", depth: int = 1
) -> tuple[EventLog, SessionEnv]:
    """一个子会话的冻结环境：父子字段与深度按委派口径填（子日志还没写出任何记录）。"""
    log, env = build_session_env(tmp_path, session_id, FixtureProvider(entries=[]))
    return log, replace(
        env,
        settings=replace(env.settings, parent_session_id=parent, depth=depth),
    )


def test_a_member_entry_keeps_its_name_preset_and_roster_root(tmp_path: Path) -> None:
    """C-06 1.1：成员身份三样只在活条目里，读面仍是十键（名字不进 `view()`）。"""
    _, env = _member_env(tmp_path, "s-child")
    state = _host_state(tmp_path)

    registered = register_child_started(
        state, env, "c1", "任务", asyncio.Event(), name="builder", preset="reviewer"
    )

    assert registered is True
    entry = state.children["s-child"]
    assert (entry.name, entry.preset, entry.roster_root) == ("builder", "reviewer", "s-parent")
    assert set(entry.view()) == _ENTRY_KEYS
    # 不取名就是普通 subagent：三样都不成立，登记照旧成功。
    _, plain = _member_env(tmp_path, "s-plain")
    assert register_child_started(state, plain, "c2", "任务", asyncio.Event()) is True
    other = state.children["s-plain"]
    assert (other.name, other.preset, other.roster_root) == (None, None, None)


def test_member_status_reads_the_child_log_tail(tmp_path: Path) -> None:
    """C-06 1.2：末条 `turn/end` → `idle`，其它 → `running`；是纯读，同一前缀重算结果相同。"""
    log, env = _member_env(tmp_path, "s-child")
    state = _host_state(tmp_path)
    register_child_started(state, env, "c1", "任务", asyncio.Event(), name="builder")
    entry = state.children["s-child"]

    # 登记发生在子会话写出任何记录之前：空日志按 running 读。
    assert derive_member_status(entry) == "running"
    log.append("session/start", {"prompt": "", "entry": "subagent"})
    log.append("turn/start", {"turn_id": "s1"})
    assert derive_member_status(entry) == "running"
    log.append("turn/end", {"turn_id": "s1", "stop_reason": "MODEL_COMPLETED", "steps": 0})
    before = log.path.read_bytes()

    assert derive_member_status(entry) == "idle"
    assert derive_member_status(entry) == "idle"
    # 派生不追加记录、不改 last_seq：日志逐字节不变。
    assert log.path.read_bytes() == before


def test_an_unreadable_child_log_reads_as_running(tmp_path: Path) -> None:
    """C-06 1.2：子日志读不出时按 `running` 读并保留条目，不把父进程拖垮。"""
    log, env = _member_env(tmp_path, "s-child")
    state = _host_state(tmp_path)
    register_child_started(state, env, "c1", "任务", asyncio.Event(), name="builder")

    log.path.write_text("不是 JSON 的坏行\n", encoding="utf-8")

    assert derive_member_status(state.children["s-child"]) == "running"
    assert "s-child" in state.children


def test_a_member_view_reports_running_then_idle_then_ended(tmp_path: Path) -> None:
    """C-06 1.3：`view().status` 取派生值；收尾后活条目消失、索引里那条是 `ended`。"""
    log, env = _member_env(tmp_path, "s-child")
    state = _host_state(tmp_path)
    register_child_started(state, env, "c1", "任务", asyncio.Event(), name="builder")
    entry = state.children["s-child"]
    log.append("session/start", {"prompt": "", "entry": "subagent"})
    log.append("turn/start", {"turn_id": "s1"})
    assert entry.view()["status"] == "running"

    log.append("turn/end", {"turn_id": "s1", "stop_reason": "MODEL_COMPLETED", "steps": 0})
    assert entry.view()["status"] == "idle"

    log.append("session/end", {"stop_reason": "MODEL_COMPLETED", "steps": 0})
    # 收尾竞态：条目还在、末条却是 `session/end` 时读 `running`，不承诺这一瞬（design §4）。
    assert entry.view()["status"] == "running"

    child_finished(state, env)

    assert "s-child" not in state.children
    # 读面合并与 `_list_sessions` 同序（索引 → 活句柄 → 活子会话）：只剩一条 `ended`。
    merged = {**state.index, **{key: item.view() for key, item in state.children.items()}}
    assert [item["status"] for item in merged.values()] == ["ended"]


def test_a_roster_projects_only_that_roots_live_members(tmp_path: Path) -> None:
    """C-06 2.1/2.4：roster 是宿主投影，只含该根名下活着的成员；成员自己不能当根。"""
    state = _host_state(tmp_path)
    _, builder_env = _member_env(tmp_path, "s-builder")
    _, reviewer_env = _member_env(tmp_path, "s-reviewer")
    _, other_env = _member_env(tmp_path, "s-other", parent="s-other-root")
    register_child_started(
        state, builder_env, "c1", "建", asyncio.Event(), name="builder", preset="dev"
    )
    register_child_started(state, reviewer_env, "c2", "审", asyncio.Event(), name="reviewer")
    register_child_started(state, other_env, "c3", "别根", asyncio.Event(), name="builder")
    logs = [builder_env.log.path, reviewer_env.log.path, other_env.log.path]
    logs_before = [path.read_bytes() for path in logs]

    roster = roster_of(state, "s-parent")

    assert [member.name for member in roster] == ["builder", "reviewer"]
    assert [member.session_id for member in roster] == ["s-builder", "s-reviewer"]
    assert [member.status for member in roster] == ["running", "running"]
    assert (roster[0].preset, roster[1].preset) == ("dev", None)
    assert [member.last_seq for member in roster] == [-1, -1]
    assert roster[0].started_at == state.children["s-builder"].created_at
    # 投影是只读的：三份子日志逐字节不变。
    roots = (builder_env.log, reviewer_env.log, other_env.log)
    assert [root.path.read_bytes() for root in roots] == logs_before
    # 扁平：成员不是 roster 根（返回空集合而不是报错），未知 id 同。
    assert roster_of(state, "s-builder") == []
    assert roster_of(state, "s-nobody") == []


def test_a_duplicate_member_name_is_refused_within_one_roster(tmp_path: Path) -> None:
    """C-06 2.2：同 roster 重名不登记、不影响第一个；跨根同名互不影响。"""
    state = _host_state(tmp_path)
    _, first = _member_env(tmp_path, "s-first")
    _, second = _member_env(tmp_path, "s-second")
    assert register_child_started(state, first, "c1", "建", asyncio.Event(), name="builder") is True
    first_entry = state.children["s-first"]

    refused = register_child_started(state, second, "c2", "建", asyncio.Event(), name="builder")

    assert refused is False
    # 不产生条目，也不碰第一个：状态、日志水位、对象本身都不变。
    assert list(state.children) == ["s-first"]
    assert state.children["s-first"] is first_entry
    assert first_entry.view()["status"] == "running"
    assert first_entry.log.last_seq == -1
    # 跨根同名是两份独立的 roster，互不影响。
    _, other = _member_env(tmp_path, "s-other", parent="s-other-root")
    assert register_child_started(state, other, "c3", "建", asyncio.Event(), name="builder") is True
    assert [member.session_id for member in roster_of(state, "s-other-root")] == ["s-other"]


def test_a_member_name_is_reusable_after_it_ends(tmp_path: Path) -> None:
    """C-06 2.3：成员 `ended` 之后同名可再登记，新旧 `session_id` 不同。"""
    state = _host_state(tmp_path)
    old_log, old_env = _member_env(tmp_path, "s-old")
    register_child_started(state, old_env, "c1", "建", asyncio.Event(), name="builder")
    old_log.append("session/start", {"prompt": "", "entry": "subagent"})
    old_log.append("session/end", {"stop_reason": "MODEL_COMPLETED", "steps": 0})
    child_finished(state, old_env)
    assert state.index["s-old"]["status"] == "ended"

    _, new_env = _member_env(tmp_path, "s-new")
    reused = register_child_started(state, new_env, "c2", "建", asyncio.Event(), name="builder")

    assert reused is True
    roster = roster_of(state, "s-parent")
    assert [member.session_id for member in roster] == ["s-new"]
    assert [member.name for member in roster] == ["builder"]


def test_max_members_is_the_delegation_limit(tmp_path: Path) -> None:
    """C-06 3.1：`maxMembers` 引用 `MAX_ACTIVE_SUBAGENTS`，不另抄一份常量。"""
    assert MAX_MEMBERS == MAX_ACTIVE_SUBAGENTS == 8
    # 委派策略的默认额度就是它：成员与普通子代理共用一份账，没有第二个计数器。
    assert DefaultSubagentPolicy().max_active == MAX_MEMBERS


async def test_the_ninth_member_is_refused_without_an_entry(tmp_path: Path) -> None:
    """C-06 3.2：额度用满时第 9 个派发吃 `ACTIVATION_LIMIT_REACHED`，不产生条目。"""
    _, env = build_session_env(tmp_path, "s-parent", FixtureProvider(entries=[]))
    state = _host_state(tmp_path)
    for index in range(MAX_MEMBERS):
        _, member = _member_env(tmp_path, f"s-m{index}")
        assert (
            register_child_started(
                state, member, f"c{index}", "任务", asyncio.Event(), name=f"m{index}"
            )
            is True
        )
    # 这 8 个成员占的就是委派那一份额度（成员没有独立计数器）。
    env.delegation.active = MAX_MEMBERS

    refused = await dispatch_call(
        tmp_path, "subagent", {"task": "再来一个"}, registry=delegation_registry(), session=env
    )

    assert refused.result.outcome == "ACTIVATION_LIMIT_REACHED"
    assert str(MAX_MEMBERS) in refused.result.content
    # 额度没被多扣，roster 仍是 8 个，目录里没有第 9 份子日志。
    assert env.delegation.active == MAX_MEMBERS
    assert len(roster_of(state, "s-parent")) == MAX_MEMBERS
    assert len(list(tmp_path.glob("*.jsonl"))) == MAX_MEMBERS + 1


# —— BL-01 team-write-scope-lease：会话树共用一张租约表（seam ⑦） ——


async def test_a_child_write_sees_the_parents_lease_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """2.1：父持有同路径的租约时，子的写得到 `DENIED_BY_FENCE`（不是各写各的）。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    entries = [tool_call_entry("write", "c-child", file_path="a.md", content="子\n"), DONE]
    _, parent = build_session_env(
        tmp_path,
        "s-parent",
        FixtureProvider(entries=entries),
        registry=timed_registry([], {"a.md": 0.2}),
    )
    held = await parent.delegation.leases.acquire(
        path=path_key(tmp_path, "a.md"), owner="s-parent", parent=None, tool="write"
    )
    assert held is None

    outcome = await parent.components.subagent.spawn(
        SubagentRequest(task="写 a.md"), parent, parent_tool_call_id="c1"
    )

    assert outcome.status == "ok"
    child = read_events(_child_paths(tmp_path)[0])
    assert [record.payload["outcome"] for record in child if record.type == "tool/result"] == [
        "DENIED_BY_FENCE"
    ]


async def test_two_children_of_one_parent_share_one_lease_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """2.2：同一父下两个子会话并发写同一路径——一次 OK、一次 `DENIED_BY_FENCE`。"""
    monkeypatch.setattr(delegation_module, "LEASE_WAIT_SECONDS", 0.05)
    entries = [
        tool_call_entry("write", "c1", file_path="a.md", content="甲\n"),
        tool_call_entry("write", "c2", file_path="a.md", content="乙\n"),
        DONE,
        DONE,
    ]
    _, parent = build_session_env(
        tmp_path,
        "s-parent",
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
        for path in _child_paths(tmp_path)
        for record in read_events(path)
        if record.type == "tool/result"
    ]
    assert sorted(outcomes) == ["DENIED_BY_FENCE", "OK"]
