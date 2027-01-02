"""词表可达性：五份词表的每个取值都真的被跑出来一次（Active Lesson 1）。

断言的是「跑出来的取值集合 == 词表」：词表加了新取值而没人能跑到它，这条就红。
"""

from __future__ import annotations

import asyncio
import io
import json
from collections.abc import Collection
from dataclasses import replace
from pathlib import Path
from typing import Any, get_args

import httpx

from mini_harness.components import with_team
from mini_harness.events import EventLog, EventRecord, read_events
from mini_harness.events.fold import Message, fold
from mini_harness.goals import GoalPolicy
from mini_harness.loop import STOP_REASONS
from mini_harness.loop.settings import TeamBudget
from mini_harness.memory import PROJECT_CHAR_LIMIT, FileMemoryStore, MemoryState
from mini_harness.provider import (
    AssistantTurn,
    FixtureProvider,
    ProviderFailure,
    load_fixture_provider,
)
from mini_harness.provider.openai_compat import (
    CONTEXT_OVERFLOW_PHRASES,
    ContextOverflowPhrase,
    OpenAICompatProvider,
)
from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.delegation import MAX_ACTIVE_SUBAGENTS
from mini_harness.session.host import HostSession, HostState, register_child_started
from mini_harness.tools import DispatchOutcome, ToolRegistry
from mini_harness.tools.assistant import assistant_tool_definitions
from mini_harness.tools.bash_tools import bash_tool_definitions
from mini_harness.tools.command_runner import CommandResult, SandboxUnavailable
from mini_harness.tools.fences import (
    ApprovalDecision,
    DispatchContext,
    FenceCode,
    StdinApprovalGate,
)
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.goal import goal_tool_definitions
from mini_harness.tools.memory import memory_tool_definitions
from mini_harness.tools.registry import (
    ToolArgs,
    ToolDefinition,
    ToolExecutor,
    ToolOutcome,
    ToolResult,
)
from mini_harness.tools.subagent import subagent_tool_definitions
from mini_harness.tools.team_messaging import (
    AGENT_INBOX_DEPTH,
    AgentMessage,
    team_tool_definitions,
)
from paths import COMPACTION_SCENARIO
from tool_harness import (
    DONE,
    build_session_env,
    dispatch_call,
    file_registry,
    result_outcomes,
    run_fixture_session,
    run_session_fixture,
    tool_call_entry,
)


def _goal_record(phase: str) -> EventRecord:
    """一条已存在的目标快照：给 `create_goal` 造「已有未完成目标」的那条路径。"""
    return EventRecord(
        schema_version=1,
        type="goal/updated",
        session_id="s-goal",
        seq=0,
        ts="2026-11-18T00:00:00+00:00",
        payload={
            "goal": {
                "id": "g-old",
                "revision": 1,
                "objective": "旧目标",
                "phase": phase,
                "max_rounds": 8,
                "rounds_started": 0,
            }
        },
    )


class _Gate:
    def __init__(self, decision: ApprovalDecision) -> None:
        self._decision = decision

    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> ApprovalDecision:
        return self._decision


class _CancelDuringGenerate:
    def __init__(self, cancel: asyncio.Event) -> None:
        self._cancel = cancel

    async def generate(
        self,
        messages: object,
        tools: object,
        signal: asyncio.Event,
        on_delta: object = None,
        on_reasoning: object = None,
        on_tool_delta: object = None,
    ) -> AssistantTurn:
        self._cancel.set()
        return AssistantTurn(content="部分回复", finish_reason="stop")


class _NetworkFailureProvider:
    """provider 第一次调用就断网：用来把 `NETWORK_ERROR` 收尾跑出来。"""

    async def generate(self, *args: object, **kwargs: object) -> ProviderFailure:
        return ProviderFailure("PROVIDER_TRANSPORT", "connection refused")


class _Tty(io.StringIO):
    """能回答的流：`isatty()` 为真，`readline()` 取构造时给的内容。"""

    def isatty(self) -> bool:
        return True


async def _dispatch_with_gate(
    workspace: Path,
    decision: ApprovalDecision,
    *,
    name: str = "write",
    **arguments: object,
) -> DispatchOutcome:
    return await dispatch_call(
        workspace, name, dict(arguments), approval="ask", approval_gate=_Gate(decision)
    )


def _workspace(tmp_path: Path) -> Path:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "read.md").write_text("alpha\nbeta\nalpha\n", encoding="utf-8")
    (workspace / "stale.md").write_text("目标\n", encoding="utf-8")
    (workspace / "unread.md").write_text("原内容\n", encoding="utf-8")
    (workspace / "bin.dat").write_bytes(b"\xff\xfe\x00\x01")
    (workspace / "sub").mkdir()
    return workspace


def _stop_reasons(log: EventLog) -> set[str]:
    """`turn/end` 与 `session/end` 里出现过的停止原因。"""
    return {
        str(record.payload["stop_reason"])
        for record in read_events(log.path)
        if record.type in {"step/end", "session/end"}
    }


class _NoArgs(ToolArgs):
    """桩工具没有入参。"""


async def _run_team_message_words(run: object, tmp_path: Path, workspace: Path) -> None:
    """Team 的五个结果词：目标不可达、队列满、成员重名、已回答、问题不存在。"""
    state = HostState(
        defaults=AssemblyRequest(
            workspace=str(workspace), session_dir=str(tmp_path / "s-reach-team-sessions")
        )
    )
    _, sender = build_session_env(tmp_path, "s-reach-team", FixtureProvider(entries=[]))
    sender = replace(sender, components=with_team(sender.components, state.team))
    state.sessions["s-reach-team"] = HostSession(
        settings=sender.settings, log=sender.log, env=sender, provider_env={}
    )
    registry = ToolRegistry(team_tool_definitions())
    await run(
        "send_message", {"to": "nobody", "content": "有人吗"}, registry=registry, session=sender
    )  # type: ignore[operator]

    _, member = build_session_env(tmp_path, "s-reach-member", FixtureProvider(entries=[]))
    member = replace(
        member, settings=replace(member.settings, parent_session_id="s-reach-team", depth=1)
    )
    register_child_started(state, member, "c1", "任务", asyncio.Event(), name="builder")
    inbox = state.inbox("s-reach-member")
    for index in range(AGENT_INBOX_DEPTH):
        inbox.append(AgentMessage(content=f"占位 {index}", from_session_id="s-reach-team"))
    await run(
        "send_message", {"to": "builder", "content": "第 65 条"}, registry=registry, session=sender
    )  # type: ignore[operator]

    # seam ⑦：成员重名——`TEAM_NAME_TAKEN` 只在登记函数返回假时产出（C-10）。
    def on_child_started(
        child_env: Any, tool_call_id: str | None, task: str, cancel: asyncio.Event
    ) -> bool:
        return register_child_started(
            state,
            child_env,
            tool_call_id,
            task,
            cancel,
            name=child_env.settings.team_member_name,
            preset=child_env.settings.subagent_preset,
        )

    sender.delegation.on_child_started = on_child_started  # type: ignore[assignment]
    await run("team_spawn", {"name": "builder", "task": "重名"}, registry=registry, session=sender)  # type: ignore[operator]

    # seam ②：成员问 Lead（S3-B）——`ANSWERED` 与 `QUESTION_NOT_FOUND`。
    asking_member = replace(
        member, components=with_team(member.components, state.team, member=True)
    )
    asking = asyncio.create_task(
        run("ask_lead", {"question": "用 A 吗"}, registry=registry, session=asking_member)  # type: ignore[operator]
    )
    while not state.member_questions:
        await asyncio.sleep(0.01)
    await run(
        "answer_question",
        {"question_id": next(iter(state.member_questions)), "answer": "用 A"},
        registry=registry,
        session=sender,
    )  # type: ignore[operator]
    await asking
    await run(
        "answer_question", {"question_id": "nope", "answer": "x"}, registry=registry, session=sender
    )  # type: ignore[operator]

    # seam ②：等不到回答（`TIMED_OUT`）与被重派作废（`INVALIDATED`）。
    # Lead 标成 running：问题只入它的收件箱，这条判据不额外起一轮。
    state.sessions["s-reach-team"].status = "running"
    state.approval_timeout_seconds = 0.05
    await run("ask_lead", {"question": "有人吗"}, registry=registry, session=asking_member)  # type: ignore[operator]
    stale = asyncio.create_task(
        run(
            "ask_lead",
            {"question": "先问", "task_id": "t-out"},
            registry=registry,
            session=asking_member,
        )  # type: ignore[operator]
    )
    while not any(entry.task_id == "t-out" for entry in state.member_questions.values()):
        await asyncio.sleep(0.01)
    await run(
        "ask_lead",
        {"question": "重派后再问", "task_id": "t-out"},
        registry=registry,
        session=asking_member,
    )  # type: ignore[operator]
    await stale


async def _raise_timeout(args: ToolArgs, context: DispatchContext) -> ToolResult:
    raise TimeoutError("执行段超时")


async def _raise_cancelled(args: ToolArgs, context: DispatchContext) -> ToolResult:
    raise asyncio.CancelledError("执行段被打断")


def _raising_registry(name: str, run: ToolExecutor) -> ToolRegistry:
    """执行段抛异常的桩工具：判「异常塌成结果词、不逃逸出派发段」。"""
    return ToolRegistry(
        [
            ToolDefinition(
                name=name,
                description="执行段抛异常的桩工具",
                args_model=_NoArgs,
                mutates=False,
                run=run,
            )
        ]
    )


async def test_every_tool_outcome_is_reachable(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    log, _ = await run_fixture_session(
        workspace,
        "s-reach",
        [
            tool_call_entry("read", "c1", file_path="read.md"),
            tool_call_entry("read", "c2", file_path="stale.md"),
            DONE,
        ],
    )
    records = read_events(log.path)
    (workspace / "stale.md").write_text("别人改过了\n", encoding="utf-8")

    observed: set[str] = set()

    async def run(name: str, arguments: dict[str, object], **kwargs: object) -> None:
        outcome = await dispatch_call(workspace, name, arguments, **kwargs)
        observed.add(outcome.result.outcome)

    await run("read", {"file_path": "read.md"})
    await run("read", {"file_path": "missing.md"})
    await run("read", {"file_path": "sub"})
    await run("read", {"file_path": "bin.dat"})
    await run("read", {"file_path": 7})
    await run("write", {"file_path": "read.md/child.md", "content": "x\n"})
    await run("glob", {"pattern": "*", "path": "read.md"})
    await run("nosuch_tool", {})
    await run("write", {"file_path": "unread.md", "content": "改写\n"})
    await run(
        "edit",
        {"file_path": "read.md", "old_string": "alpha", "new_string": "x"},
        records=records,
    )
    await run(
        "edit",
        {"file_path": "read.md", "old_string": "不存在", "new_string": "x"},
        records=records,
    )
    await run(
        "edit",
        {"file_path": "stale.md", "old_string": "目标", "new_string": "x"},
        records=records,
    )
    await run("write", {"file_path": "unread.md", "content": "改写\n"}, sandbox="read-only")
    await run("write", {"file_path": "../outside.md", "content": "改写\n"})
    denied = await _dispatch_with_gate(workspace, "DENIED", file_path="new.md", content="x\n")
    observed.add(denied.result.outcome)
    await run("stub", {}, registry=_raising_registry("stub", _raise_timeout))
    await run("stub", {}, registry=_raising_registry("stub", _raise_cancelled))

    async def _network_ok(args: ToolArgs, context: DispatchContext) -> ToolResult:
        return ToolResult("OK", "不应执行")

    async def _network_fail(args: ToolArgs, context: DispatchContext) -> ToolResult:
        return ToolResult("NETWORK_ERROR", "无法联网：测试故障")

    network_registry = ToolRegistry(
        [
            ToolDefinition(
                name="network_probe",
                description="需要联网",
                args_model=ToolArgs,
                mutates=False,
                run=_network_ok,
                requires_network=True,
            ),
            ToolDefinition(
                name="network_fail",
                description="执行期断网",
                args_model=ToolArgs,
                mutates=False,
                run=_network_fail,
            ),
        ]
    )
    disabled = await dispatch_call(
        workspace, "network_probe", {}, registry=network_registry, network_access=False
    )
    observed.add(disabled.result.outcome)
    failed = await dispatch_call(workspace, "network_fail", {}, registry=network_registry)
    observed.add(failed.result.outcome)
    assistant_registry = ToolRegistry(
        [*file_tool_definitions(), *assistant_tool_definitions(), *goal_tool_definitions()]
    )
    await run(
        "present",
        {"path": "missing.md", "title": "x"},
        registry=assistant_registry,
    )
    # seam ②：计划模式的硬拦只剩编排三条，`DENIED_BY_PLAN` 由 `subagent` 触达（A 案）。
    await run(
        "subagent",
        {"task": "计划期派生"},
        registry=ToolRegistry([*file_tool_definitions(), *subagent_tool_definitions()]),
        plan_active=True,
    )
    await run("ask_user", {"question": "用 A 吗"}, registry=assistant_registry)
    await run(
        "todo",
        {
            "items": [
                {"id": "t1", "text": "甲", "status": "in_progress"},
                {"id": "t2", "text": "乙", "status": "in_progress"},
            ]
        },
        registry=assistant_registry,
        goal=GoalPolicy(allow_parallel_in_progress=False),
    )
    active_goal = _goal_record("active")
    await run(
        "create_goal",
        {"objective": "第二个人目标"},
        registry=assistant_registry,
        records=[active_goal],
    )
    await run(
        "create_goal",
        {"objective": "子会话里开目标"},
        registry=assistant_registry,
        entry="subagent",
    )
    await run(
        "update_goal",
        {"goal_id": "g1", "revision": 1, "action": "pause"},
        registry=assistant_registry,
    )
    await run(
        "update_goal",
        {"goal_id": "g-old", "revision": 1, "action": "resume"},
        registry=assistant_registry,
        records=[_goal_record("paused")],
    )
    await run(
        "update_goal",
        {"goal_id": "g-old", "revision": 1, "action": "pause"},
        registry=assistant_registry,
        records=[_goal_record("paused")],
    )
    await run(
        "update_goal",
        {
            "goal_id": "g-old",
            "revision": 1,
            "action": "blocked",
            "blocked_reason": "接口一直 502",
        },
        registry=assistant_registry,
        records=[_goal_record("active")],
    )

    # seam ①：取消在派发之前置位，声明了的调用没开始——那个取值只在回合循环里产出。
    cancel = asyncio.Event()
    cancel.set()
    cancelled, _ = await run_fixture_session(
        tmp_path,
        "s-reach-cancel",
        [tool_call_entry("write", "r1", file_path="one.md", content="一\n"), DONE],
        cancel=cancel,
    )
    cancelled_records = read_events(cancelled.path)
    assert isinstance(cancelled_records, list)
    observed.update(outcome for _, outcome in result_outcomes(cancelled_records))

    # seam ④：把上面那份日志里唯一一条结果抹掉，闭合由折叠派生——那个取值只在这里产出。
    last_result = max(
        index for index, record in enumerate(cancelled_records) if record.type == "tool/result"
    )
    half = [*cancelled_records[:last_result], *cancelled_records[last_result + 1 :]]
    vocabulary = set(get_args(ToolOutcome))
    observed.update(
        message.content
        for message in fold(half).messages
        if message.role == "tool" and message.content in vocabulary
    )

    # seam ②：memory 的预算拒绝——MEMORY_FULL 只在写超预算时产出。
    memory_registry = ToolRegistry(memory_tool_definitions())
    _, memory_env = build_session_env(tmp_path, "s-reach-memory", FixtureProvider(entries=[]))
    memory_store = FileMemoryStore(
        project=workspace / "MEMORY.md", user=tmp_path / "home" / "MEMORY.md"
    )
    (workspace / "MEMORY.md").write_text("x" * PROJECT_CHAR_LIMIT, encoding="utf-8")
    memory_env = replace(
        memory_env,
        components=replace(memory_env.components, memory=memory_store),
        memory_state=MemoryState(),
    )
    await run(
        "memory",
        {"action": "add", "scope": "project", "content": "- 长记忆\n"},
        registry=memory_registry,
        session=memory_env,
    )

    # seam ②：memory 的重复拒绝——MEMORY_DUPLICATE 只在完全相同的 add 时产出。
    duplicate_store = FileMemoryStore(
        project=tmp_path / "duplicate" / "MEMORY.md",
        user=tmp_path / "duplicate-home" / "MEMORY.md",
    )
    duplicate_store.write("project", "- 重复一条\n")
    duplicate_env = replace(
        memory_env,
        components=replace(memory_env.components, memory=duplicate_store),
        memory_state=MemoryState(),
    )
    await run(
        "memory",
        {"action": "add", "scope": "project", "content": "- 重复一条\n"},
        registry=memory_registry,
        session=duplicate_env,
    )

    # seam ②：记忆巩固的证据拒绝——MEMORY_CONSOLIDATION_REJECTED 只在证据不成立时产出。
    consolidation_env = replace(memory_env, contracts_home=tmp_path / "reach-home")
    await run(
        "memory",
        {
            "action": "consolidate",
            "scope": "project",
            "operations": [
                {
                    "action": "add",
                    "content": "- 不该写入\n",
                    "evidence": "这段摘录根本不在会话日志里",
                    "reason": "整理",
                }
            ],
        },
        registry=memory_registry,
        session=consolidation_env,
    )

    # seam ②：模式互斥——MEMORY_INDEX_MODE 在 flat 下调用索引动作时产出。
    await run(
        "memory",
        {"action": "delete_topic", "scope": "project", "topic": "deploy"},
        registry=memory_registry,
        session=memory_env,
    )

    # seam ⑦：委派的两个额度结果词——深度超限与容量耗尽。
    _, delegation_env = build_session_env(
        tmp_path, "s-reach-delegation", FixtureProvider(entries=[])
    )
    deep_env = replace(delegation_env, settings=replace(delegation_env.settings, depth=1))
    delegating = ToolRegistry([*file_tool_definitions(), *subagent_tool_definitions()])
    await run("subagent", {"task": "孙代理"}, registry=delegating, session=deep_env)
    delegation_env.delegation.active = MAX_ACTIVE_SUBAGENTS
    await run("subagent", {"task": "再来一个"}, registry=delegating, session=delegation_env)

    # seam ②⑦：Team 消息的两个结果词——目标不可达与队列已满（C-07）。
    await _run_team_message_words(run, tmp_path, workspace)

    # seam ②：确认卡轮次上限——PLAN_ROUND_LIMIT 只在连续整批否决到上限时产出。
    from mini_harness.tools import schedule_tools as st

    class _RejectGate:
        async def request(self, *, plan_id: str, question: str) -> str | None:
            return json.dumps({"rows": [], "reject_all": True, "opinion": ""})

    _, plan_env = build_session_env(tmp_path, "s-reach-plan", FixtureProvider(entries=[]))
    for _ in range(2):
        plan_env.log.append(
            "question/answered",
            {"question_id": "old", "answer": "{}", "kind": "schedule-plan", "reject_all": True},
        )
    plan_env = replace(plan_env, plan_gate=_RejectGate())
    plan_registry = ToolRegistry(
        st.schedule_tool_definitions(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"items": []})),
            base_url="http://127.0.0.1:9",
            token="t",
        )
    )
    await run(
        "schedule_confirm_write_plan",
        {
            "rows": [
                {
                    "rowId": "r1",
                    "op": "create",
                    "write": {"title": "x", "projectId": "p1", "kind": "task"},
                    "reason": "r",
                }
            ]
        },
        registry=plan_registry,
        session=plan_env,
    )

    vocabulary = set(get_args(ToolOutcome))
    assert observed == vocabulary, f"missing={vocabulary - observed} extra={observed - vocabulary}"


async def test_a_timeout_in_the_execution_turn_is_a_result(tmp_path: Path) -> None:
    """不变量 B：执行段超时塌成 `TOOL_TIMEOUT`，不抛异常打断回合。"""
    outcome = await dispatch_call(
        tmp_path, "stub", {}, registry=_raising_registry("stub", _raise_timeout)
    )
    assert outcome.result.outcome == "TOOL_TIMEOUT"


async def test_an_interrupted_execution_turn_is_a_result(tmp_path: Path) -> None:
    """不变量 B：执行段被打断塌成 `TOOL_CANCELLED`，不抛异常打断回合。"""
    outcome = await dispatch_call(
        tmp_path, "stub", {}, registry=_raising_registry("stub", _raise_cancelled)
    )
    assert outcome.result.outcome == "TOOL_CANCELLED"


async def test_every_fence_code_is_reachable(tmp_path: Path) -> None:
    workspace = _workspace(tmp_path)
    codes: set[str] = set()
    outcomes: set[str] = set()

    async def run(name: str, arguments: dict[str, object], **kwargs: object) -> None:
        outcome = await dispatch_call(workspace, name, arguments, **kwargs)
        outcomes.add(outcome.result.outcome)
        if outcome.fence_code is not None:
            codes.add(outcome.fence_code)

    await run("write", {"file_path": "../outside.md", "content": "x\n"})
    await run("write", {"file_path": "unread.md", "content": "x\n"}, sandbox="read-only")

    class _Unavailable:
        platform = "test"

        async def run(
            self,
            command: str,
            *,
            cwd: Path,
            timeout_seconds: int,
            sandbox: str,
            os_write_deny: bool = False,
            secret_names: Collection[str] = (),
        ) -> CommandResult:
            raise SandboxUnavailable("no runner")

    await run(
        "bash",
        {"command": "ignored"},
        registry=ToolRegistry(bash_tool_definitions(runner=_Unavailable())),
    )
    for decision in ("DENIED", "UNAVAILABLE"):
        outcome = await _dispatch_with_gate(workspace, decision, file_path="new.md", content="x\n")
        outcomes.add(outcome.result.outcome)
        if outcome.fence_code is not None:
            codes.add(outcome.fence_code)

    assert codes == set(get_args(FenceCode))
    assert outcomes == {"DENIED_BY_FENCE", "DENIED_BY_APPROVAL"}


async def test_every_approval_decision_is_reachable() -> None:
    observed: set[str] = set()
    for answer in ("y\n", "n\n"):
        gate = StdinApprovalGate(stream=_Tty(answer), prompt_stream=io.StringIO())
        observed.add(await gate.request(tool_call_id="c1", tool_name="write", detail="a.md"))
    silent = StdinApprovalGate(stream=io.StringIO("y\n"), prompt_stream=io.StringIO())
    observed.add(await silent.request(tool_call_id="c1", tool_name="write", detail="a.md"))

    assert observed == set(get_args(ApprovalDecision))


async def test_every_stop_reason_is_reachable(tmp_path: Path) -> None:
    observed: set[str] = set()
    for index, entries in enumerate(
        (
            [DONE],
            [tool_call_entry("read", "c1", file_path="a.md"), DONE],
            [tool_call_entry("read", f"c{index}", file_path="a.md") for index in range(1, 5)],
            [],
        ),
        start=1,
    ):
        directory = tmp_path / f"case{index}"
        directory.mkdir()
        log, _ = await run_fixture_session(directory, f"s-case{index}", entries)
        observed |= _stop_reasons(log)

    cancelled = tmp_path / "cancelled"
    cancelled.mkdir()
    cancel = asyncio.Event()
    log, _ = await run_session_fixture(
        cancelled, "s-cancel", _CancelDuringGenerate(cancel), cancel=cancel, max_steps=8
    )
    observed |= _stop_reasons(log)

    denied = tmp_path / "denied"
    denied.mkdir()
    log, _ = await run_fixture_session(
        denied,
        "s-fence",
        [tool_call_entry("write", "c1", file_path="x.md", content="x\n")],
        approval="ask",
        approval_gate=_Gate("DENIED"),
        max_steps=8,
    )
    observed |= _stop_reasons(log)

    overflow = tmp_path / "overflow"
    overflow.mkdir()
    log, _ = await run_fixture_session(
        overflow,
        "s-overflow",
        [],
        prompt="x" * 300000,
        registry=ToolRegistry(),
        window=70000,
        reserve=100,
        max_steps=1,
    )
    observed |= _stop_reasons(log)

    network = tmp_path / "network"
    network.mkdir()
    log, _ = await run_session_fixture(
        network, "s-network", _NetworkFailureProvider(), registry=ToolRegistry(), max_steps=8
    )
    observed |= _stop_reasons(log)

    budget = tmp_path / "budget"
    budget.mkdir()
    log, _ = await run_fixture_session(
        budget,
        "s-budget",
        [{"content": "算完", "finish_reason": "stop", "usage": {"input_tokens": 10}}],
        registry=ToolRegistry(),
        team_budget=TeamBudget(max_tokens=1),
    )
    observed |= _stop_reasons(log)

    assert observed == set(STOP_REASONS)


async def test_the_new_event_types_are_reached_by_a_real_run(tmp_path: Path) -> None:
    """M5 加进词表的两个事件类型各被跑出来一次：`compaction/summary` 与 `error/context`。

    同一份 fixture 场景、两个窗口：窗口 70000（触发线 4364、保留预算 11200）时装得下但需要压缩，
    窗口 4000（触发线 0、压力预算 3500）时 prompt 本身就装不下。
    """
    compacted = tmp_path / "compacted"
    compacted.mkdir()
    (compacted / "long.md").write_text(("x" * 100 + "\n") * 500, encoding="utf-8")
    compacted_log, _ = await run_session_fixture(
        compacted,
        "s-compaction",
        load_fixture_provider(COMPACTION_SCENARIO),
        registry=file_registry(),
        window=70000,
        reserve=100,
        max_steps=4,
    )

    overflow = tmp_path / "overflow"
    overflow.mkdir()
    overflow_log, _ = await run_session_fixture(
        overflow,
        "s-overflow",
        load_fixture_provider(COMPACTION_SCENARIO),
        prompt="x" * 20000,
        registry=file_registry(),
        window=4000,
        reserve=500,
        max_steps=4,
    )

    assert "compaction/summary" in {r.type for r in read_events(compacted_log.path)}
    assert "error/context" in {r.type for r in read_events(overflow_log.path)}


def _overflow_provider(message: str) -> OpenAICompatProvider:
    """400 加一句没有 `error.code` 的 `message`：真端点报超限的那种形状。"""
    return OpenAICompatProvider(
        base_url="http://127.0.0.1:9/v1",
        model="test-model",
        api_key=None,
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                400, json={"error": {"type": "invalid_request_error", "message": message}}
            )
        ),
    )


async def test_every_context_overflow_phrase_is_reachable() -> None:
    """短语表四条各被跑到一次，且是大写形式——大小写不敏感这条也一起判掉。"""
    reached: set[str] = set()
    for phrase in get_args(ContextOverflowPhrase):
        outcome = await _overflow_provider(f"Your request failed: {phrase.upper()}").generate(
            [Message(role="user", content="任务")], [], asyncio.Event()
        )
        if isinstance(outcome, ProviderFailure) and outcome.code == "PROVIDER_CONTEXT_OVERFLOW":
            reached.add(phrase)

    assert reached == CONTEXT_OVERFLOW_PHRASES, "有短语没被跑到，或词表里多了跑不到的短语"
