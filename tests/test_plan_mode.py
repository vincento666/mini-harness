"""seam ④：`plan/mode` 事件与折叠（M14c 切片 1）。"""

from __future__ import annotations

from mini_harness.commands import execute_command
from mini_harness.components import DEFAULT_COMPONENTS, DefaultToolPolicy, NullSkillCatalog
from mini_harness.events.fold import fold_plan_mode, fold_questions
from mini_harness.events.record import EventRecord


def _rec(seq: int, event_type: str, payload: dict[str, object]) -> EventRecord:
    return EventRecord(
        schema_version=1,
        session_id="s-plan",
        seq=seq,
        ts=f"2026-11-16T00:00:{seq:02d}+00:00",
        type=event_type,
        payload=payload,
    )


def test_plan_mode_defaults_to_false() -> None:
    records = [_rec(0, "session/start", {"prompt": "任务"})]

    assert fold_plan_mode(records) is False


def test_plan_mode_takes_the_last_value() -> None:
    records = [
        _rec(1, "plan/mode", {"active": True}),
        _rec(2, "plan/mode", {"active": False}),
        _rec(3, "plan/mode", {"active": True}),
    ]

    assert fold_plan_mode(records) is True


def test_plan_command_enters_and_exits() -> None:
    entered = execute_command("plan", "", NullSkillCatalog())
    assert entered is not None
    assert entered.ok is True
    assert entered.plan_active is True

    left = execute_command("plan", "off", NullSkillCatalog())
    assert left is not None
    assert left.ok is True
    assert left.plan_active is False

    invalid = execute_command("plan", "别的参数", NullSkillCatalog())
    assert invalid is not None
    assert invalid.ok is False
    assert invalid.plan_active is None


class _AskingGate:
    """记下问过哪些工具；答复由构造时给。"""

    def __init__(self, decision: str = "APPROVED") -> None:
        self.decision = decision
        self.asked: list[str] = []

    async def request(self, *, tool_call_id, tool_name, detail):
        self.asked.append(tool_name)
        return self.decision


def _plan_context(tmp_path, *, sandbox: str = "workspace-write", reads=None):
    from mini_harness.tools.fences import DispatchContext

    return DispatchContext(
        workspace=tmp_path,
        sandbox=sandbox,  # type: ignore[arg-type]
        approval="ask",
        plan_active=True,
        reads={} if reads is None else reads,
    )


async def test_plan_mode_sends_write_to_approval(tmp_path) -> None:
    """A 案：计划模式下 `write` 走审批，批准后落盘，不再是 `DENIED_BY_PLAN`。"""
    from mini_harness.config import build_registry
    from mini_harness.provider.contract import ToolCall
    from mini_harness.tools.dispatch import dispatch_tool_call

    gate = _AskingGate()
    outcome = await dispatch_tool_call(
        ToolCall(id="c1", name="write", arguments={"file_path": "a.txt", "content": "x"}),
        build_registry(None),
        _plan_context(tmp_path),
        gate,
    )

    assert gate.asked == ["write"]
    assert outcome.result.outcome == "OK", outcome.result.content
    assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "x"


async def test_plan_mode_sends_edit_and_bash_to_approval(tmp_path) -> None:
    """`edit`（受写前必读 + CAS）与 `bash`（只有档位轴）在计划模式下同样只受审批约束。"""
    from mini_harness.config import build_registry
    from mini_harness.provider.contract import ToolCall
    from mini_harness.tools.dispatch import dispatch_tool_call
    from mini_harness.tools.fences import PriorRead, path_key
    from tool_harness import dispatch_call

    (tmp_path / "a.txt").write_text("a\n", encoding="utf-8")
    read = await dispatch_call(tmp_path, "read", {"file_path": "a.txt"})
    assert read.result.outcome == "OK"
    reads = {
        path_key(tmp_path, "a.txt"): PriorRead(
            raw_path="a.txt", offset=1, limit=None, content=read.result.content
        )
    }
    gate = _AskingGate()

    edited = await dispatch_tool_call(
        ToolCall(
            id="c1",
            name="edit",
            arguments={"file_path": "a.txt", "old_string": "a", "new_string": "b"},
        ),
        build_registry(None),
        _plan_context(tmp_path, reads=reads),
        gate,
    )
    assert edited.result.outcome == "OK", edited.result.content
    assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "b\n"

    shelled = await dispatch_tool_call(
        ToolCall(id="c2", name="bash", arguments={"command": "echo hi > b.txt"}),
        build_registry(None),
        _plan_context(tmp_path),
        gate,
    )
    assert gate.asked == ["edit", "bash"]
    assert shelled.result.outcome == "OK", shelled.result.content
    assert (tmp_path / "b.txt").read_text(encoding="utf-8").strip() == "hi"


async def test_plan_mode_read_only_still_fences_the_write(tmp_path) -> None:
    """计划模式不取消档位轴：`--sandbox read-only` 下写仍是 `SANDBOX_DENIES_WRITE`。"""
    from mini_harness.config import build_registry
    from mini_harness.provider.contract import ToolCall
    from mini_harness.tools.dispatch import dispatch_tool_call

    gate = _AskingGate()
    outcome = await dispatch_tool_call(
        ToolCall(id="c1", name="write", arguments={"file_path": "a.txt", "content": "x"}),
        build_registry(None),
        _plan_context(tmp_path, sandbox="read-only"),
        gate,
    )

    assert outcome.result.outcome == "DENIED_BY_FENCE"
    assert outcome.fence_code == "SANDBOX_DENIES_WRITE"
    assert gate.asked == []
    assert not (tmp_path / "a.txt").exists()


async def test_plan_mode_denies_subagent_without_asking(tmp_path) -> None:
    """三条硬拦之一：`subagent` 在计划模式下被拒、审批零次询问、不留子会话日志。"""
    from mini_harness.provider import FixtureProvider
    from mini_harness.provider.contract import ToolCall
    from mini_harness.tools import ToolRegistry
    from mini_harness.tools.dispatch import dispatch_tool_call
    from mini_harness.tools.file_tools import file_tool_definitions
    from mini_harness.tools.subagent import subagent_tool_definitions
    from tool_harness import build_session_env

    _, env = build_session_env(tmp_path, "s-plan-subagent", FixtureProvider(entries=[]))
    registry = ToolRegistry([*file_tool_definitions(), *subagent_tool_definitions()])
    gate = _AskingGate()
    before_logs = sorted(path.name for path in tmp_path.rglob("*.jsonl"))

    outcome = await dispatch_tool_call(
        ToolCall(id="c1", name="subagent", arguments={"task": "写 a.txt"}),
        registry,
        _plan_context(tmp_path),
        gate,
    )
    assert outcome.result.outcome == "DENIED_BY_PLAN"
    assert outcome.result.content == "计划模式：先提交计划并获批准，再派生或终止执行体。"
    assert gate.asked == []
    assert sorted(path.name for path in tmp_path.rglob("*.jsonl")) == before_logs
    assert env.log.session_id == "s-plan-subagent"


async def test_plan_blocks_by_name_regardless_of_per_call_mutates(tmp_path) -> None:
    """按名拦截不看 `per_call_mutates`：集合里出现 `True` 的成员也不豁免（bl06 I-2）。

    现在三条都是 `False`，`not args_model.per_call_mutates` 那个合取项恒真、删掉不改变现网行为；
    这条判据钉的是「将来往 `PLAN_BLOCKED_TOOLS` 加成员也不会静默绕过」。
    """
    from typing import ClassVar

    from mini_harness.provider.contract import ToolCall
    from mini_harness.tools import ToolRegistry
    from mini_harness.tools.dispatch import dispatch_tool_call
    from mini_harness.tools.fences import DispatchContext
    from mini_harness.tools.registry import ToolArgs, ToolDefinition, ToolResult

    class _PerCallArgs(ToolArgs):
        per_call_mutates: ClassVar[bool] = True

    async def _run(args, context):
        return ToolResult(outcome="OK", content="不该跑到执行")

    registry = ToolRegistry(
        [
            ToolDefinition(
                name="subagent",
                description="假工具：只用来钉按名拦截",
                args_model=_PerCallArgs,
                mutates=False,
                run=_run,
            )
        ]
    )
    gate = _AskingGate()

    outcome = await dispatch_tool_call(
        ToolCall(id="c1", name="subagent", arguments={}),
        registry,
        DispatchContext(
            workspace=tmp_path, sandbox="workspace-write", approval="auto", plan_active=True
        ),
        gate,
    )

    assert outcome.result.outcome == "DENIED_BY_PLAN"
    assert outcome.result.content == "计划模式：先提交计划并获批准，再派生或终止执行体。"
    assert gate.asked == []


class _Gate:
    def __init__(self, decision: str) -> None:
        self.decision = decision
        self.asked = 0

    async def request(self, *, tool_call_id, tool_name, detail):
        self.asked += 1
        return self.decision


async def _dispatch_exit(tmp_path, *, active: bool, decision: str):
    from mini_harness.config import build_registry
    from mini_harness.provider.contract import ToolCall
    from mini_harness.tools.dispatch import dispatch_tool_call
    from mini_harness.tools.fences import DispatchContext

    context = DispatchContext(
        workspace=tmp_path, sandbox="workspace-write", approval="ask", plan_active=active
    )
    gate = _Gate(decision)
    asked = []
    outcome = await dispatch_tool_call(
        ToolCall(id="c1", name="exit_plan_mode", arguments={"plan": "第一步：改 a"}),
        build_registry(None),
        context,
        gate,
        on_approval_request=lambda call, brief: asked.append(call.id) or True,
    )
    return outcome, gate, asked


async def test_exit_plan_mode_requires_active_plan(tmp_path) -> None:
    outcome, gate, asked = await _dispatch_exit(tmp_path, active=False, decision="APPROVED")

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"
    assert outcome.plan_exit is False
    assert gate.asked == 0
    assert asked == []


async def test_exit_plan_mode_approved_flips_plan(tmp_path) -> None:
    outcome, _gate, asked = await _dispatch_exit(tmp_path, active=True, decision="APPROVED")

    assert outcome.result.outcome == "OK"
    assert outcome.plan_exit is True
    assert outcome.approval == "APPROVED"
    assert asked == ["c1"]


async def test_exit_plan_mode_denied_keeps_plan(tmp_path) -> None:
    outcome, _, _ = await _dispatch_exit(tmp_path, active=True, decision="DENIED")

    assert outcome.result.outcome == "DENIED_BY_APPROVAL"
    assert outcome.plan_exit is False
    assert outcome.fence_code == "APPROVAL_DENIED"


def test_approval_payload_carries_plan_review() -> None:
    from mini_harness.loop.turn_loop import _approval_request_payload
    from mini_harness.provider.contract import ToolCall
    from mini_harness.tools.log_policy import policy_for

    payload = _approval_request_payload(
        "t1",
        ToolCall(id="c1", name="exit_plan_mode", arguments={"plan": "第一步"}),
        policy_for(None),
    )
    assert payload["purpose"] == "plan-review"
    assert payload["plan"] == "第一步"

    plain = _approval_request_payload(
        "t1", ToolCall(id="c2", name="write", arguments={"file_path": "a"}), policy_for(None)
    )
    assert "purpose" not in plain


async def test_exit_plan_mode_unavailable_keeps_plan(tmp_path) -> None:
    outcome, _, _ = await _dispatch_exit(tmp_path, active=True, decision="UNAVAILABLE")

    assert outcome.result.outcome == "DENIED_BY_APPROVAL"
    assert outcome.plan_exit is False
    assert outcome.fence_code == "APPROVAL_UNAVAILABLE"


def test_todo_projection_clears_on_turn_start() -> None:
    from mini_harness.events.projection import project

    records = [
        _rec(0, "turn/start", {"turn_id": "s1"}),
        _rec(1, "todo/updated", {"items": [{"id": "t1", "text": "写判据", "status": "pending"}]}),
        _rec(2, "todo/updated", {"items": [{"id": "t1", "text": "写判据", "status": "completed"}]}),
        _rec(3, "turn/end", {}),
    ]

    value = project(records, "todos")["value"]
    assert value == [{"id": "t1", "text": "写判据", "status": "completed"}]

    cleared = project([*records, _rec(4, "turn/start", {"turn_id": "s2"})], "todos")["value"]
    assert cleared == []


async def test_todo_tool_reports_counts(tmp_path) -> None:
    from mini_harness.config import build_registry
    from mini_harness.provider.contract import ToolCall
    from mini_harness.tools.dispatch import dispatch_tool_call
    from mini_harness.tools.fences import DispatchContext

    async def never(call, detail):
        raise AssertionError("todo 不该触发审批")

    outcome = await dispatch_tool_call(
        ToolCall(
            id="c1",
            name="todo",
            arguments={
                "items": [
                    {"id": "t1", "text": "写判据", "status": "completed"},
                    {"id": "t2", "text": "实现", "status": "in_progress"},
                ]
            },
        ),
        build_registry(None),
        DispatchContext(workspace=tmp_path, sandbox="workspace-write", approval="auto"),
        never,
    )

    assert outcome.result.outcome == "OK"
    assert "0 待办" in outcome.result.content
    assert "1 进行中" in outcome.result.content
    assert "1 完成" in outcome.result.content


def test_todo_event_payload_only_for_successful_todo() -> None:
    from mini_harness.loop.turn_loop import _todo_event_payload
    from mini_harness.provider.contract import ToolCall

    call = ToolCall(id="c1", name="todo", arguments={"items": [{"id": "t1", "text": "x"}]})
    assert _todo_event_payload(call, "OK") == {
        "items": [{"id": "t1", "text": "x", "status": "pending"}]
    }
    assert _todo_event_payload(call, "TOOL_ARGS_INVALID") is None
    assert (
        _todo_event_payload(ToolCall(id="c2", name="write", arguments={"items": []}), "OK") is None
    )


def test_todo_command_prints_the_latest_table() -> None:
    records = [
        _rec(0, "turn/start", {"turn_id": "s1"}),
        _rec(
            1,
            "todo/updated",
            {"items": [{"id": "t1", "text": "写判据", "status": "completed"}]},
        ),
    ]

    outcome = execute_command("todo", "", NullSkillCatalog(), records)

    assert outcome is not None
    assert outcome.ok is True
    assert "[completed] t1 写判据" in outcome.text
    assert execute_command("todo", "多余参数", NullSkillCatalog(), records).ok is False


def test_todo_command_is_empty_without_events() -> None:
    outcome = execute_command("todo", "", NullSkillCatalog())

    assert outcome is not None
    assert outcome.text == "（没有待办）"


def test_question_pairs_fold() -> None:
    records = [
        _rec(
            0,
            "question/asked",
            {"question_id": "q1", "question": "用 A 还是 B", "options": ["A", "B"]},
        ),
        _rec(1, "question/asked", {"question_id": "q2", "question": "继续吗", "options": []}),
        _rec(2, "question/answered", {"question_id": "q1", "answer": "A"}),
    ]

    folded = fold_questions(records)
    assert folded[0]["answer"] == "A"
    assert folded[1]["answer"] is None


class _QGate:
    def __init__(self, answer: str | None) -> None:
        self.answer = answer

    async def request(self, *, question_id, question, options):
        return self.answer


async def _dispatch_ask(tmp_path, gate):
    from types import SimpleNamespace

    from mini_harness.config import build_registry
    from mini_harness.events import EventLog, read_events
    from mini_harness.loop.turn_loop import QuestionRuntime
    from mini_harness.provider.contract import ToolCall
    from mini_harness.tools.dispatch import dispatch_tool_call
    from mini_harness.tools.fences import DispatchContext

    log = EventLog.create(tmp_path, session_id="s-ask")
    context = DispatchContext(
        workspace=tmp_path,
        sandbox="workspace-write",
        approval="auto",
        session=SimpleNamespace(log=log, questions=QuestionRuntime()),
    )
    if gate is not None:
        object.__setattr__(context, "question_gate", gate)
    outcome = await dispatch_tool_call(
        ToolCall(
            id="c1",
            name="ask_user",
            arguments={"question": "用 A 还是 B", "options": ["A", "B"]},
        ),
        build_registry(None),
        context,
        _QGate(None),
    )
    return outcome, read_events(log.path)


async def test_ask_user_records_pair(tmp_path) -> None:
    outcome, records = await _dispatch_ask(tmp_path, _QGate("A"))

    assert outcome.result.outcome == "OK"
    assert outcome.result.content == "A"
    assert [r.type for r in records] == ["question/asked", "question/answered"]
    assert fold_questions(records)[0]["answer"] == "A"


async def test_ask_user_unavailable_leaves_question_open(tmp_path) -> None:
    outcome, records = await _dispatch_ask(tmp_path, None)

    assert outcome.result.outcome == "QUESTION_UNAVAILABLE"
    assert [r.type for r in records] == ["question/asked"]
    assert fold_questions(records)[0]["answer"] is None


def test_stdin_question_gate_returns_none_off_tty() -> None:
    import asyncio
    import io

    from mini_harness.tools.fences import StdinQuestionGate

    gate = StdinQuestionGate(stream=io.StringIO("A\n"))
    answer = asyncio.run(gate.request(question_id="q1", question="用 A 吗", options=["A"]))
    assert answer is None


def test_stdin_question_gate_reads_answer_on_tty() -> None:
    import asyncio
    import io

    from mini_harness.tools.fences import StdinQuestionGate

    class _Tty(io.StringIO):
        def isatty(self) -> bool:
            return True

    gate = StdinQuestionGate(stream=_Tty("A\n"), prompt_stream=io.StringIO())
    answer = asyncio.run(gate.request(question_id="q1", question="用 A 吗", options=["A"]))
    assert answer == "A"


async def test_host_question_gate_resolves() -> None:
    import asyncio

    from mini_harness.session.host import HostQuestionGate, resolve_question

    class _Handle:
        def __init__(self) -> None:
            self.questions = {}
            self.stopping = False

    handle = _Handle()
    gate = HostQuestionGate(handle, timeout=1.0)  # type: ignore[arg-type]
    task = asyncio.create_task(gate.request(question_id="q1", question="用 A 吗", options=["A"]))
    await asyncio.sleep(0)
    assert resolve_question(handle, "q1", answer="A") is True  # type: ignore[arg-type]
    assert await task == "A"


async def test_host_question_gate_times_out() -> None:
    from mini_harness.session.host import HostQuestionGate

    class _Handle:
        def __init__(self) -> None:
            self.questions = {}
            self.stopping = False

    gate = HostQuestionGate(_Handle(), timeout=0.01)  # type: ignore[arg-type]
    assert await gate.request(question_id="q1", question="用 A 吗", options=[]) is None


async def _dispatch_present(tmp_path, path: str, title: str = "报告"):
    from mini_harness.config import build_registry
    from mini_harness.provider.contract import ToolCall
    from mini_harness.tools.dispatch import dispatch_tool_call
    from mini_harness.tools.fences import DispatchContext

    async def never(call, detail):
        raise AssertionError("present 不该触发审批")

    return await dispatch_tool_call(
        ToolCall(id="c1", name="present", arguments={"path": path, "title": title}),
        build_registry(None),
        DispatchContext(workspace=tmp_path, sandbox="workspace-write", approval="auto"),
        never,
    )


async def test_present_accepts_workspace_file(tmp_path) -> None:
    (tmp_path / "report.md").write_text("x", encoding="utf-8")

    outcome = await _dispatch_present(tmp_path, "report.md")

    assert outcome.result.outcome == "OK"
    assert outcome.result.content == "产物：report.md"
    from mini_harness.loop.turn_loop import _present_payload
    from mini_harness.provider.contract import ToolCall

    payload = _present_payload(
        ToolCall(id="c1", name="present", arguments={"path": "report.md", "title": "报告"}),
        outcome.result,
    )
    assert payload == {"path": "report.md", "title": "报告"}


async def test_present_rejects_outside_or_missing(tmp_path) -> None:
    outside = await _dispatch_present(tmp_path, "../escape.txt")
    assert outside.result.outcome == "PRESENT_INVALID_PATH"

    missing = await _dispatch_present(tmp_path, "nope.md")
    assert missing.result.outcome == "PRESENT_INVALID_PATH"


def test_command_usage_errors_cover_edges() -> None:
    assert execute_command("skills", "多余", NullSkillCatalog()).ok is False
    assert execute_command("skill", "", NullSkillCatalog()).ok is False
    assert execute_command("skill", "不存在", NullSkillCatalog()).ok is False


async def test_present_rejects_existing_file_outside(tmp_path) -> None:
    outside = tmp_path.parent / "escape-present.md"
    outside.write_text("x", encoding="utf-8")

    outcome = await _dispatch_present(tmp_path, "../escape-present.md")

    assert outcome.result.outcome == "PRESENT_INVALID_PATH"


async def test_write_is_allowed_when_plan_is_inactive(tmp_path) -> None:
    from mini_harness.config import build_registry
    from mini_harness.provider.contract import ToolCall
    from mini_harness.tools.dispatch import dispatch_tool_call
    from mini_harness.tools.fences import DispatchContext

    async def never(call, detail):
        raise AssertionError("写新文件不该触发审批")

    outcome = await dispatch_tool_call(
        ToolCall(id="c1", name="write", arguments={"file_path": "a.txt", "content": "x"}),
        build_registry(None),
        DispatchContext(workspace=tmp_path, sandbox="workspace-write", approval="auto"),
        never,
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "a.txt").read_text(encoding="utf-8") == "x"


def test_host_plan_command_writes_the_policy_bit(tmp_path) -> None:
    """host 的命令面与 chat 同形：进入带版本位，退出只写 `active`（bl06 2.3）。"""
    from mini_harness.events import read_events
    from mini_harness.events.fold import PLAN_POLICY_VERSION
    from mini_harness.session.host import run_command
    from test_host_goal_driver import _handle

    handle = _handle(tmp_path, [{"content": "好", "finish_reason": "stop"}])

    entered = run_command(handle, "plan", "")
    assert not hasattr(entered, "code"), entered
    left = run_command(handle, "plan", "off")
    assert not hasattr(left, "code"), left

    payloads = [
        record.payload for record in read_events(handle.log.path) if record.type == "plan/mode"
    ]
    assert payloads == [{"active": True, "policy": PLAN_POLICY_VERSION}, {"active": False}]
    assert fold_plan_mode(read_events(handle.log.path)) is False


def test_cli_plan_command_writes_event(tmp_path) -> None:
    from types import SimpleNamespace

    from mini_harness.cli.main import _run_chat_command
    from mini_harness.events import EventLog, read_events

    log = EventLog.create(tmp_path, session_id="s-cli-plan")
    prepared = SimpleNamespace(
        log=log,
        components=DEFAULT_COMPONENTS,
        settings=SimpleNamespace(skills={}),
    )
    _run_chat_command(prepared, "/plan")
    assert fold_plan_mode(read_events(log.path)) is True

    _run_chat_command(prepared, "/plan off")
    assert fold_plan_mode(read_events(log.path)) is False


async def test_dispatch_batch_reads_plan_state_from_log(tmp_path) -> None:
    """步循环按日志前缀折出计划状态：批准退出后写 `plan/mode {active: false}`，再调就反向闸拒。"""
    import asyncio

    from mini_harness.config import build_registry
    from mini_harness.events import EventLog, read_events
    from mini_harness.loop.settings import SessionSettings
    from mini_harness.loop.turn_loop import _dispatch_batch
    from mini_harness.provider.contract import ToolCall

    log = EventLog.create(tmp_path, session_id="s-batch")
    log.append("plan/mode", {"active": True, "policy": "v1"})
    settings = SessionSettings(
        workspace=tmp_path,
        provider_name="mock",
        max_steps=8,
        sandbox="workspace-write",
        approval="ask",
    )
    gate = _Gate("APPROVED")
    call = ToolCall(id="c1", name="exit_plan_mode", arguments={"plan": "# 计划\n第一步"})

    first = await _dispatch_batch(
        log=log,
        step_id="t1",
        calls=[call],
        tool=DefaultToolPolicy(build_registry(None)),
        settings=settings,
        approval_gate=gate,
        cancel=asyncio.Event(),
    )
    assert first.failure is None
    results = [r.payload for r in read_events(log.path) if r.type == "tool/result"]
    assert results[-1]["outcome"] == "OK"
    assert [r.payload for r in read_events(log.path) if r.type == "plan/mode"][-1] == {
        "active": False
    }
    assert fold_plan_mode(read_events(log.path)) is False

    second = await _dispatch_batch(
        log=log,
        step_id="t2",
        calls=[ToolCall(id="c2", name="exit_plan_mode", arguments={"plan": "# 再交一次"})],
        tool=DefaultToolPolicy(build_registry(None)),
        settings=settings,
        approval_gate=gate,
        cancel=asyncio.Event(),
    )
    assert second.failure is None
    results = [r.payload for r in read_events(log.path) if r.type == "tool/result"]
    assert results[-1]["outcome"] == "TOOL_ARGS_INVALID"
    assert gate.asked == 1


def test_stdin_question_gate_treats_a_blank_line_as_no_answer() -> None:
    import asyncio
    import io

    from mini_harness.tools.fences import StdinQuestionGate

    class _Tty(io.StringIO):
        def isatty(self) -> bool:
            return True

    gate = StdinQuestionGate(stream=_Tty("\n"), prompt_stream=io.StringIO())
    answer = asyncio.run(gate.request(question_id="q1", question="用 A 吗", options=["A"]))
    assert answer is None
