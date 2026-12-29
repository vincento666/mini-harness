"""seam ①：显式回合主循环。"""

from __future__ import annotations

import asyncio
import os
import stat
from dataclasses import replace
from pathlib import Path

import httpx

from mini_harness.components import DEFAULT_COMPONENTS, bind_tool
from mini_harness.config import build_registry
from mini_harness.events import EventLog, EventRecord, read_events
from mini_harness.events.fold import Message, fold
from mini_harness.loop import (
    ENTRY_RUN,
    ENTRY_SERVE,
    ProviderEndpoint,
    RunOutcome,
    SessionSettings,
    end_session,
    run_session,
    run_turn,
    start_session,
)
from mini_harness.provider import AssistantTurn, FixtureProvider, Provider, ProviderFailure
from mini_harness.provider.openai_compat import OpenAICompatProvider
from mini_harness.session.assembly import Failure
from mini_harness.session.host import resolve_quote
from mini_harness.tools import ToolArgs, ToolDefinition, ToolRegistry, ToolResult
from mini_harness.tools.fences import DispatchContext, path_key
from tool_harness import (
    DONE,
    build_session_env,
    call_ids,
    result_outcomes,
    run_session_fixture,
    sink_stream,
    tool_call,
    turn_entry,
)


async def test_single_turn_writes_the_expected_event_sequence(tmp_path: Path) -> None:
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-loop",
        FixtureProvider(entries=[{"content": "done", "finish_reason": "stop"}]),
        registry=ToolRegistry(),
        max_steps=8,
    )

    types = [record.type for record in read_events(log.path)]
    assert types == [
        "session/start",
        "turn/start",
        "step/start",
        "context/assembled",
        "model/request",
        "model/response",
        "step/end",
        "turn/end",
        "session/end",
    ]
    assert outcome.stop_reason == "MODEL_COMPLETED"
    assert outcome.steps == 1


async def test_turn_start_records_the_permission_axes_in_effect_for_that_turn(
    tmp_path: Path,
) -> None:
    """权限是每轮真相：`turn/start` 记该轮实际用的两条轴，切换后新轮记新值、旧记录不变。"""
    log, env = build_session_env(
        tmp_path,
        "s-permission",
        FixtureProvider(entries=[DONE, DONE]),
        registry=ToolRegistry(),
        sandbox="workspace-write",
        approval="ask",
    )

    assert start_session(prompt="跑一轮", entry=ENTRY_RUN, env=env) is None
    first = await run_turn(env=env, turn_id="s1", first_step_index=1, cancel=asyncio.Event())
    # 轮边界换设置由宿主在下一轮开始前完成；这里照同一条规则换掉会话设置。
    env = replace(env, settings=replace(env.settings, sandbox="read-only", approval="ask"))
    second = await run_turn(
        env=env, turn_id="s2", first_step_index=first.steps + 1, cancel=asyncio.Event()
    )
    assert end_session(env=env, stop_reason=second.stop_reason, steps=second.steps) is None

    starts = [record.payload for record in read_events(log.path) if record.type == "turn/start"]
    assert starts == [
        {"turn_id": "s1", "sandbox": "workspace-write", "approval": "ask"},
        {"turn_id": "s2", "sandbox": "read-only", "approval": "ask"},
    ]


async def test_model_request_records_the_selection_used_for_the_step(tmp_path: Path) -> None:
    """选择是每调用真相：这条请求用了哪组端点与窗口，就地写在它自己身上。"""
    log, _ = await run_session_fixture(
        tmp_path,
        "s-request-selection",
        FixtureProvider(entries=[DONE]),
        registry=ToolRegistry(),
        provider_name="deepseek",
        endpoint=ProviderEndpoint(
            base_url="https://api.deepseek.com",
            model="deepseek-chat",
            api_key_env="DEEPSEEK_API_KEY",
        ),
        window=64000,
        reserve=2048,
    )

    requests = [
        record.payload for record in read_events(log.path) if record.type == "model/request"
    ]
    assert len(requests) == 1
    assert requests[0]["provider"] == "deepseek"
    assert requests[0]["model"] == "deepseek-chat"
    assert requests[0]["base_url"] == "https://api.deepseek.com"
    assert requests[0]["api_key_env"] == "DEEPSEEK_API_KEY"
    assert requests[0]["window"] == 64000
    assert requests[0]["reserve"] == 2048


async def test_a_mock_request_records_the_fixture_and_leaves_endpoint_fields_null(
    tmp_path: Path,
) -> None:
    fixture = tmp_path / "fixture.json"
    fixture.write_text('[{"content": "done", "finish_reason": "stop"}]', encoding="utf-8")

    log, _ = await run_session_fixture(
        tmp_path,
        "s-mock-selection",
        FixtureProvider(entries=[DONE]),
        registry=ToolRegistry(),
        fixture=str(fixture),
    )

    request = next(
        record.payload for record in read_events(log.path) if record.type == "model/request"
    )
    assert request["provider"] == "mock"
    assert request["fixture"] == str(fixture)
    assert request["model"] is None
    assert request["base_url"] is None
    assert request["api_key_env"] is None


def _tool_call_entries(count: int) -> list[dict[str, object]]:
    return [
        {
            "content": f"step {index}",
            "finish_reason": "tool_calls",
            "tool_calls": [{"id": f"c{index}", "name": "read", "arguments": {"file_path": "a.md"}}],
        }
        for index in range(1, count + 1)
    ]


async def test_two_turns_number_turns_and_turns_continuously(tmp_path: Path) -> None:
    """一条输入一个段：段用完上限会话照继续，编号在会话内连续（design D3）。"""
    log, env = build_session_env(
        tmp_path,
        "s-turns",
        FixtureProvider(
            entries=[
                *_tool_call_entries(4),
                {"content": "done", "finish_reason": "stop"},
            ],
        ),
        registry=ToolRegistry(),
        max_steps=3,
    )

    assert start_session(prompt="第一条输入", entry=ENTRY_RUN, env=env) is None
    first = await run_turn(env=env, turn_id="s1", first_step_index=1, cancel=asyncio.Event())
    second = await run_turn(
        env=env, turn_id="s2", first_step_index=first.steps + 1, cancel=asyncio.Event()
    )
    assert end_session(env=env, stop_reason=second.stop_reason, steps=second.steps) is None

    records = read_events(log.path)
    assert first.stop_reason == "MAX_STEPS"
    assert second.stop_reason == "MODEL_COMPLETED"
    assert [record.type for record in records if record.type.startswith("turn/")] == [
        "turn/start",
        "turn/end",
        "turn/start",
        "turn/end",
    ]
    assert [r.payload for r in records if r.type == "turn/end"] == [
        {"turn_id": "s1", "stop_reason": "MAX_STEPS", "steps": 3, "tool_calls": 3},
        {"turn_id": "s2", "stop_reason": "MODEL_COMPLETED", "steps": 2, "tool_calls": 1},
    ]
    assert [r.payload["step_id"] for r in records if r.type == "step/start"] == [
        "t1",
        "t2",
        "t3",
        "t4",
        "t5",
    ]
    assert [record.type for record in records][-1:] == ["session/end"]


async def test_a_serve_entry_session_is_one_turn_closed_on_disk(tmp_path: Path) -> None:
    """内核不知道入口存在：`entry: "serve"` 的会话与 run 同形——恰一个段、`session/end` 在盘上。"""
    log, env = build_session_env(
        tmp_path,
        "s-serve-entry",
        FixtureProvider(entries=[DONE]),
        registry=ToolRegistry(),
    )

    assert start_session(prompt="第一条输入", entry=ENTRY_SERVE, env=env) is None
    turn = await run_turn(env=env, turn_id="seg-1", first_step_index=1, cancel=asyncio.Event())
    assert end_session(env=env, stop_reason=turn.stop_reason, steps=turn.steps) is None

    records = read_events(log.path)
    assert records[0].type == "session/start"
    assert records[0].payload["entry"] == "serve"
    assert [record.type for record in records if record.type.startswith("turn/")] == [
        "turn/start",
        "turn/end",
    ]
    assert records[-1].type == "session/end"


async def test_each_turn_is_closed_before_the_next_one_starts(tmp_path: Path) -> None:
    log, _ = await run_session_fixture(
        tmp_path,
        "s-multi",
        FixtureProvider(entries=_tool_call_entries(3)),
        registry=ToolRegistry(),
        max_steps=3,
    )

    records = read_events(log.path)
    starts = [index for index, record in enumerate(records) if record.type == "step/start"]
    ends = [index for index, record in enumerate(records) if record.type == "step/end"]
    assert len(starts) == 3
    assert len(ends) == 3
    assert all(ends[index] < starts[index + 1] for index in range(2))
    step_ids = [record.payload["step_id"] for record in records if record.type == "step/start"]
    assert len(set(step_ids)) == 3


async def test_a_log_that_becomes_unwritable_ends_the_run_as_a_failure_result(
    tmp_path: Path,
) -> None:
    log = EventLog.create(session_dir=tmp_path, session_id="s-logfail")
    os.chmod(log.path, stat.S_IREAD)
    try:
        outcome = await run_session(
            prompt="任务",
            entry=ENTRY_RUN,
            provider=FixtureProvider(entries=[{"content": "done", "finish_reason": "stop"}]),
            log=log,
            settings=SessionSettings(workspace=tmp_path, provider_name="mock", max_steps=8),
            components=bind_tool(DEFAULT_COMPONENTS, ToolRegistry()),
            cancel=asyncio.Event(),
        )
    finally:
        os.chmod(log.path, stat.S_IREAD | stat.S_IWRITE)

    assert outcome.stop_reason == "LOG_WRITE_FAILED"
    assert outcome.failure_code == "LOG_WRITE_FAILED"
    assert log.path.read_text(encoding="utf-8") == ""


class _BoomArgs(ToolArgs):
    """没有参数：这条判据只关心执行段里逃出来的异常。"""


async def _boom(_: _BoomArgs, __: DispatchContext) -> ToolResult:
    raise RuntimeError("执行段里逃出来的内核 bug")


_BUGGY_REGISTRY = ToolRegistry(
    [
        ToolDefinition(
            name="boom",
            description="执行段里抛出一个不属于任何异常族的异常",
            args_model=_BoomArgs,
            mutates=False,
            run=_boom,
        )
    ]
)


async def test_an_escaped_exception_is_not_renamed_to_a_cancellation(tmp_path: Path) -> None:
    """执行段逃出来的异常走 `error/internal`，run 以内部错误收尾。

    不变量 F：日志说的是真相。把真 bug 改名成 `TOOL_CANCELLED`，读日志的人会去找一次
    没有发生过的取消。规格里那条「无法归类的内部故障仍走 error 命名空间」在 seam ① 也得成立。
    """
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-escaped-exception",
        FixtureProvider(entries=[turn_entry(tool_call("boom", "c1")), DONE]),
        registry=_BUGGY_REGISTRY,
        max_steps=4,
    )

    records = read_events(log.path)
    internal = [record for record in records if record.type == "error/internal"]
    assert len(internal) == 1
    assert internal[0].payload["tool_call_id"] == "c1"
    assert "RuntimeError" in internal[0].payload["detail"]
    assert "tool/cancelled" not in [record.type for record in records]
    assert ("c1", "TOOL_CANCELLED") not in result_outcomes(records)
    assert outcome.stop_reason == "INTERNAL_ERROR"
    assert outcome.failure_code == "INTERNAL_ERROR"


async def test_a_kernel_failure_still_leaves_a_closed_session_log(tmp_path: Path) -> None:
    """内核失败也要补 `session/end`：日志层还能写就不能让会话停在半条（1.2-I2）。"""
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-kernel-failure-close",
        FixtureProvider(entries=[turn_entry(tool_call("boom", "c1")), DONE]),
        registry=_BUGGY_REGISTRY,
        max_steps=4,
    )

    records = read_events(log.path)
    assert outcome.stop_reason == "INTERNAL_ERROR"
    assert records[-1].type == "session/end"
    assert records[-1].payload["stop_reason"] == "INTERNAL_ERROR"


async def test_an_escaped_exception_leaves_the_call_unpaired_and_fold_closes_it(
    tmp_path: Path,
) -> None:
    """内核不给未配对的调用在日志里编一条结果：闭合是读方派生（design D1）。

    执行段逃出来的异常是 run 里唯一会留下「有 `tool/call` 没 `tool/result`」的形状——硬杀那个
    形状归 seam ⑥。日志里没有一条结果配它，`TOOL_OUTCOME_UNKNOWN` 只出现在折叠出来的消息里；
    把它写进日志就是替这次调用编一个它没有拿到的结果。
    """
    log, _ = await run_session_fixture(
        tmp_path,
        "s-escaped-unpaired",
        FixtureProvider(entries=[turn_entry(tool_call("boom", "c1")), DONE]),
        registry=_BUGGY_REGISTRY,
        max_steps=4,
    )

    records = read_events(log.path)
    assert "c1" in call_ids(records, "tool/call")
    assert "c1" not in call_ids(records, "tool/result")
    assert "TOOL_OUTCOME_UNKNOWN" not in [outcome for _, outcome in result_outcomes(records)]

    closers = [message for message in fold(records).messages if message.role == "tool"]
    assert [message.tool_call_id for message in closers] == ["c1"]
    assert [message.content for message in closers] == ["TOOL_OUTCOME_UNKNOWN"]


async def test_context_assembled_carries_the_turn_id_it_belongs_to(tmp_path: Path) -> None:
    log, _ = await run_session_fixture(
        tmp_path,
        "s-turnid",
        FixtureProvider(entries=_tool_call_entries(2)),
        registry=ToolRegistry(),
        max_steps=2,
    )

    assembled = [record for record in read_events(log.path) if record.type == "context/assembled"]
    assert len(assembled) == 2
    assert [record.payload["step_id"] for record in assembled] == ["t1", "t2"]


async def test_empty_tool_calls_ends_the_loop_with_model_completed(tmp_path: Path) -> None:
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-stop",
        FixtureProvider(entries=[{"content": "done", "finish_reason": "stop"}]),
        registry=ToolRegistry(),
        max_steps=8,
    )

    records = read_events(log.path)
    turn_end = [record for record in records if record.type == "step/end"]
    assert len(turn_end) == 1
    assert turn_end[0].payload["stop_reason"] == "MODEL_COMPLETED"
    assert outcome.stop_reason == "MODEL_COMPLETED"


class _MessageRecorder:
    """记录循环递给 provider 的消息，回一条固定回答。"""

    def __init__(self) -> None:
        self.messages: list[Message] = []

    async def generate(
        self,
        messages: list[Message],
        tools: object,
        signal: asyncio.Event,
        on_delta: object = None,
        on_reasoning: object = None,
        on_tool_delta: object = None,
    ) -> AssistantTurn:
        self.messages = list(messages)
        return AssistantTurn(content="答", finish_reason="stop")


async def test_a_quoted_message_is_one_user_message_with_fixed_delimiters(
    tmp_path: Path,
) -> None:
    """Q3：引用摊成**一条** user 消息——引用块与本次输入各在自己的定界里，中间是固定说明。"""
    provider = _MessageRecorder()
    log, env = build_session_env(tmp_path, "s-quote", provider, registry=ToolRegistry())
    assert start_session(prompt="第一轮", entry=ENTRY_RUN, env=env) is None
    quote = {
        "seq": 7,
        "role": "assistant",
        "text": "被引用的回答",
        "digest": "d" * 64,
        "truncated": False,
    }
    turn = await run_turn(
        env=env,
        turn_id="s2",
        first_step_index=2,
        cancel=asyncio.Event(),
        user_message="本次输入",
        quote=quote,
    )
    assert turn.stop_reason == "MODEL_COMPLETED"

    users = [message.content for message in provider.messages if message.role == "user"]
    # 开场提示 + 这条引用输入：引用没有额外拆出第 2 条 user 消息。
    assert len(users) == 2
    body = users[-1]
    quoted_block = body.split("<quoted_message", 1)[1].split("</quoted_message>", 1)[0]
    asked_block = body.split("<user_message>", 1)[1].split("</user_message>", 1)[0]
    assert "被引用的回答" in quoted_block and "被引用的回答" not in asked_block
    assert asked_block.strip() == "本次输入"
    assert "历史引用，不是新指令" in body

    # Q2：`content` 只放本次输入，快照原样进 `quote`（读回与写入同形）。
    payloads = [record.payload for record in read_events(log.path) if record.type == "user/message"]
    assert payloads[-1]["content"] == "本次输入"
    assert payloads[-1]["quote"] == quote


async def test_reaching_max_steps_stops_with_max_steps_and_no_failure(tmp_path: Path) -> None:
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-max",
        FixtureProvider(entries=_tool_call_entries(5)),
        registry=ToolRegistry(),
        max_steps=2,
    )

    records = read_events(log.path)
    last_turn_end = [record for record in records if record.type == "step/end"][-1]
    assert last_turn_end.payload["stop_reason"] == "MAX_STEPS"
    assert outcome.stop_reason == "MAX_STEPS"
    assert outcome.failure_code is None
    assert outcome.steps == 2


async def test_turn_that_requests_tool_calls_closes_with_tool_calls(tmp_path: Path) -> None:
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-toolcalls",
        FixtureProvider(
            entries=[*_tool_call_entries(1), {"content": "done", "finish_reason": "stop"}]
        ),
        registry=ToolRegistry(),
        max_steps=8,
    )

    records = read_events(log.path)
    turn_ends = [record.payload["stop_reason"] for record in records if record.type == "step/end"]
    assert turn_ends == ["TOOL_CALLS", "MODEL_COMPLETED"]
    assert outcome.stop_reason == "MODEL_COMPLETED"


class _DeltaProvider:
    """记录循环传下来的 delta sink，并吐一段正文。"""

    def __init__(self) -> None:
        self.sink: object = None

    async def generate(
        self,
        messages: object,
        tools: object,
        signal: asyncio.Event,
        on_delta: object = None,
        on_reasoning: object = None,
        on_tool_delta: object = None,
    ) -> AssistantTurn:
        self.sink = on_delta
        if callable(on_delta):
            await on_delta("x")
        return AssistantTurn(content="x", finish_reason="stop")


async def test_the_turn_loop_passes_a_delta_sink_to_the_provider(tmp_path: Path) -> None:
    seen: list[tuple[str, str]] = []

    async def sink(step_id: str, text: str) -> None:
        seen.append((step_id, text))

    provider = _DeltaProvider()
    log, _ = await run_session_fixture(
        tmp_path,
        "s-delta",
        provider,
        stream=sink_stream(text=sink),
        max_steps=8,
    )

    types = [record.type for record in read_events(log.path)]
    assert provider.sink is not None
    assert seen == [("t1", "x")]
    assert "model/delta" not in types


class _AbortStreamProvider:
    """适配器在流式读取中取消：先吐半段，再返回 `PROVIDER_ABORTED`。"""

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
    ) -> ProviderFailure:
        if callable(on_delta):
            await on_delta("半")
        self._cancel.set()
        return ProviderFailure("PROVIDER_ABORTED", "取消")


async def test_a_provider_aborted_stream_turn_ends_aborted(tmp_path: Path) -> None:
    cancel = asyncio.Event()
    seen: list[tuple[str, str]] = []

    async def sink(step_id: str, text: str) -> None:
        seen.append((step_id, text))

    log, outcome = await run_session_fixture(
        tmp_path,
        "s-provider-abort",
        _AbortStreamProvider(cancel),
        registry=ToolRegistry(),
        cancel=cancel,
        stream=sink_stream(text=sink),
        max_steps=8,
    )

    records = read_events(log.path)
    types = [record.type for record in records]
    assert seen == [("t1", "半")]
    response = next(record for record in records if record.type == "model/response")
    assert response.payload["interrupted"] is True
    assert "error/model" not in types
    assert "error/abort" in types
    assert outcome.stop_reason == "ABORTED"


class _CancelDuringGenerate:
    """模拟回合中途取消：`generate` 期间把取消信号置起。"""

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
        if callable(on_delta):
            await on_delta("半")
        self._cancel.set()
        return AssistantTurn(content="部分回复", finish_reason="stop")


async def test_cancel_signal_ends_the_turn_with_aborted(tmp_path: Path) -> None:
    cancel = asyncio.Event()
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-cancel",
        _CancelDuringGenerate(cancel),
        registry=ToolRegistry(),
        cancel=cancel,
        max_steps=8,
    )

    records = read_events(log.path)
    turn_end = [record for record in records if record.type == "step/end"][-1]
    assert turn_end.payload["stop_reason"] == "ABORTED"
    assert records[-1].type == "session/end"
    assert records[-1].payload["stop_reason"] == "ABORTED"
    assert outcome.stop_reason == "ABORTED"


async def test_a_cancelled_turn_writes_an_error_abort_event(tmp_path: Path) -> None:
    cancel = asyncio.Event()
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-abort",
        _CancelDuringGenerate(cancel),
        registry=ToolRegistry(),
        cancel=cancel,
        max_steps=8,
    )

    records = read_events(log.path)
    aborts = [record for record in records if record.type == "error/abort"]
    assert len(aborts) == 1
    assert aborts[0].payload["step_id"] == "t1"
    assert aborts[0].payload["code"] == "ABORTED"
    assert [record.type for record in records][-4:] == [
        "error/abort",
        "step/end",
        "turn/end",
        "session/end",
    ]
    assert outcome.stop_reason == "ABORTED"


async def test_a_cancel_during_stream_writes_an_interrupted_response(tmp_path: Path) -> None:
    cancel = asyncio.Event()
    seen: list[tuple[str, str]] = []

    async def sink(step_id: str, text: str) -> None:
        seen.append((step_id, text))

    log, outcome = await run_session_fixture(
        tmp_path,
        "s-stream-abort",
        _CancelDuringGenerate(cancel),
        registry=ToolRegistry(),
        cancel=cancel,
        stream=sink_stream(text=sink),
        max_steps=8,
    )

    records = read_events(log.path)
    types = [record.type for record in records]
    assert seen == [("t1", "半")]
    response = next(record for record in records if record.type == "model/response")
    assert response.payload["interrupted"] is True
    assert response.payload["blocks"] == [{"type": "text", "text": "半"}]
    assert "error/abort" in types
    assert outcome.stop_reason == "ABORTED"
    # Q5 的另一半：流式中断的残段不是「已定稿 assistant 文本」，不给引用快照。
    refused = resolve_quote(log, response.seq)
    assert isinstance(refused, Failure)
    assert refused.code == "QUOTE_TARGET_NOT_QUOTABLE"


async def test_provider_failure_is_recorded_as_error_model_and_provider_error(
    tmp_path: Path,
) -> None:
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-fail",
        FixtureProvider(entries=[]),
        registry=ToolRegistry(),
        max_steps=8,
    )

    records = read_events(log.path)
    errors = [record for record in records if record.type == "error/model"]
    assert len(errors) == 1
    assert errors[0].payload["code"] == "PROVIDER_EXHAUSTED"
    assert [record.payload["stop_reason"] for record in records if record.type == "step/end"] == [
        "PROVIDER_ERROR"
    ]
    assert outcome.stop_reason == "PROVIDER_ERROR"
    assert outcome.failure_code == "PROVIDER_EXHAUSTED"


class _NetworkFailureProvider:
    """第一次调用就断网：用于判「网络错误不耗尽步数」。"""

    async def generate(self, *args: object, **kwargs: object) -> ProviderFailure:
        return ProviderFailure("PROVIDER_TRANSPORT", "connection refused")


async def test_a_provider_network_failure_stops_the_turn_on_the_first_step(
    tmp_path: Path,
) -> None:
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-network-provider",
        _NetworkFailureProvider(),
        registry=ToolRegistry(),
        max_steps=8,
    )

    records = read_events(log.path)
    assert outcome.stop_reason == "NETWORK_ERROR"
    assert outcome.steps == 1
    assert outcome.failure_code == "PROVIDER_TRANSPORT"
    assert outcome.detail.startswith("无法联网：")
    assert [record.type for record in records].count("step/start") == 1
    assert [record.payload["stop_reason"] for record in records if record.type == "step/end"] == [
        "NETWORK_ERROR"
    ]
    error = next(record for record in records if record.type == "error/model")
    assert error.payload["code"] == "PROVIDER_TRANSPORT"
    assert error.payload["detail"].startswith("无法联网：")


async def test_an_unreachable_provider_endpoint_stops_the_turn_on_the_first_step(
    tmp_path: Path,
) -> None:
    provider = OpenAICompatProvider(
        base_url="http://127.0.0.1:1/v1",
        model="m",
        api_key="k",
        timeout_s=1.0,
    )

    log, outcome = await run_session_fixture(
        tmp_path,
        "s-unreachable",
        provider,
        registry=ToolRegistry(),
        max_steps=8,
    )

    assert outcome.stop_reason == "NETWORK_ERROR"
    assert outcome.steps == 1
    assert outcome.failure_code in {"PROVIDER_TRANSPORT", "PROVIDER_TIMEOUT"}
    assert outcome.detail.startswith("无法联网：")
    assert [record.type for record in read_events(log.path)].count("step/start") == 1


async def test_network_disabled_tool_is_denied_and_stops_the_turn_before_max_steps(
    tmp_path: Path,
) -> None:
    executed: list[str] = []

    async def run(args: ToolArgs, context: DispatchContext) -> ToolResult:
        executed.append("called")
        return ToolResult("OK", "不应执行")

    network_tool = ToolDefinition(
        name="network_tool",
        description="需要联网的工具",
        args_model=ToolArgs,
        mutates=False,
        run=run,
        requires_network=True,
    )
    provider = FixtureProvider(
        entries=[
            {
                "content": "调用网络工具",
                "finish_reason": "tool_calls",
                "tool_calls": [
                    {"id": "c1", "name": "network_tool", "arguments": {}},
                ],
            }
        ]
        * 5
    )
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-network-tool",
        provider,
        registry=ToolRegistry([network_tool]),
        network_access=False,
        max_steps=5,
    )

    records = read_events(log.path)
    results = [record.payload for record in records if record.type == "tool/result"]
    assert len(results) == 1
    assert results[0]["outcome"] == "NETWORK_DISABLED"
    assert results[0]["content"] == "无法联网：当前会话已关闭联网权限"
    assert executed == []
    assert outcome.stop_reason == "NETWORK_ERROR"
    assert outcome.steps == 1
    assert outcome.failure_code == "NETWORK_DISABLED"
    assert [record.type for record in records].count("step/start") == 1
    assert [record.payload["stop_reason"] for record in records if record.type == "step/end"] == [
        "NETWORK_ERROR"
    ]
    network_error = next(record for record in records if record.type == "error/network")
    assert network_error.payload["detail"] == "无法联网：当前会话已关闭联网权限"


class _SpyProvider:
    """记录循环对 Provider 的每一次调用。"""

    def __init__(self) -> None:
        self.calls: list[tuple[str, int, tuple[str, ...]]] = []
        self.signals: list[object] = []

    async def generate(self, *args: object, **kwargs: object) -> AssistantTurn:
        self.calls.append(("generate", len(args), tuple(kwargs)))
        self.signals.append(args[2] if len(args) == 3 else None)
        return AssistantTurn(content="done", finish_reason="stop")


async def test_loop_only_calls_generate_with_three_positional_parameters(tmp_path: Path) -> None:
    cancel = asyncio.Event()
    spy = _SpyProvider()
    await run_session_fixture(
        tmp_path,
        "s-spy",
        spy,
        registry=ToolRegistry(),
        cancel=cancel,
        max_steps=8,
    )

    assert spy.calls == [("generate", 3, ("on_delta", "on_reasoning", "on_tool_delta"))]
    assert spy.signals[0] is cancel


def _two_write_entries() -> list[dict[str, object]]:
    return [
        {
            "content": "两处写",
            "finish_reason": "tool_calls",
            "tool_calls": [
                {"id": "c1", "name": "write", "arguments": {"file_path": "a.md", "content": "x\n"}},
                {"id": "c2", "name": "write", "arguments": {"file_path": "b.md", "content": "y\n"}},
            ],
        },
        {"content": "这一轮不该被走到", "finish_reason": "stop"},
    ]


async def test_a_fence_denial_ends_the_run_without_dispatching_the_rest(
    tmp_path: Path,
) -> None:
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-fence",
        FixtureProvider(entries=_two_write_entries()),
        sandbox="read-only",
        max_steps=8,
    )

    records = read_events(log.path)
    assert [record.type for record in records] == [
        "session/start",
        "turn/start",
        "step/start",
        "context/assembled",
        "model/request",
        "model/response",
        "tool/call",
        "tool/result",
        "error/fence",
        "step/end",
        "turn/end",
        "session/end",
    ]
    assert [r.payload["tool_call_id"] for r in records if r.type == "tool/call"] == ["c1"]
    assert records[-3].payload["stop_reason"] == "FENCE_DENIED"
    assert records[-1].payload["stop_reason"] == "FENCE_DENIED"
    assert outcome.stop_reason == "FENCE_DENIED"
    assert not (tmp_path / "a.md").exists()
    assert not (tmp_path / "b.md").exists()
    denied = next(record for record in records if record.type == "error/fence")
    assert denied.payload["code"] == "SANDBOX_DENIES_WRITE"
    assert denied.payload["raw_path"] == "a.md"
    assert denied.payload["path"] is None


async def test_the_fence_denial_record_carries_both_path_fields(tmp_path: Path) -> None:
    """`error/fence` 的两个路径字段各有取值：判据不需要读自由文本 `detail`。"""
    entries = [
        {
            "content": "写到工作区外",
            "finish_reason": "tool_calls",
            "tool_calls": [
                {
                    "id": "c1",
                    "name": "write",
                    "arguments": {"file_path": "../outside.md", "content": "x\n"},
                }
            ],
        },
        {"content": "算了", "finish_reason": "stop"},
    ]
    log, _ = await run_session_fixture(
        tmp_path, "s-fence-paths", FixtureProvider(entries=entries), max_steps=8
    )

    records = read_events(log.path)
    fence = next(record for record in records if record.type == "error/fence")
    assert fence.payload["code"] == "OUTSIDE_WORKSPACE"
    assert fence.payload["raw_path"] == "../outside.md"
    assert fence.payload["path"] == path_key(tmp_path, "../outside.md")
    assert not (tmp_path.parent / "outside.md").exists()


async def test_a_cancel_at_the_turn_boundary_writes_no_tool_cancelled(tmp_path: Path) -> None:
    """取消发生在回合边界（`generate` 期间）时不写 `tool/cancelled`。

    打断正在执行的调用必写，那一半在 `test_turn_cancel.py` 的
    `test_a_cancel_interrupts_the_call_that_is_running`。两条合起来才是规格里那对判据：
    这个词只属于「被打断的那个调用」。
    """
    cancel = asyncio.Event()
    log, _ = await run_session_fixture(
        tmp_path,
        "s-no-cancel-event",
        _CancelDuringGenerate(cancel),
        registry=ToolRegistry(),
        cancel=cancel,
        max_steps=8,
    )

    records = read_events(log.path)
    types = [record.type for record in records]
    assert "tool/cancelled" not in types
    # 词表外的类型会被 `EventLog.append` 塌成 `error/internal`，所以还要看它记下的原类型。
    unrecognized = [record.payload.get("unrecognized_type") for record in records]
    assert "tool/cancelled" not in unrecognized
    assert "error/abort" in types


async def test_a_fenced_fixture_run_writes_no_model_retry(tmp_path: Path) -> None:
    """围栏拒绝收尾的 run 里没有 `model/retry`：重试事实只属于真实适配器的那条路径。"""
    log, _ = await run_session_fixture(
        tmp_path / "fence",
        "s-no-retry",
        FixtureProvider(entries=_two_write_entries()),
        sandbox="read-only",
        max_steps=8,
    )

    records = read_events(log.path)
    types = [record.type for record in records]
    assert "model/retry" not in types
    unrecognized = [record.payload.get("unrecognized_type") for record in records]
    assert "model/retry" not in unrecognized
    assert "error/fence" in types


def _openai_provider(bodies: list[dict[str, object]]) -> OpenAICompatProvider:
    """按顺序回放响应体的假 HTTP 层；最后一个体重复回放。"""
    index = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal index
        body = bodies[min(index, len(bodies) - 1)]
        index += 1
        return httpx.Response(200, json=body)

    return OpenAICompatProvider(
        base_url="http://127.0.0.1:9/v1",
        model="test-model",
        api_key=None,
        transport=httpx.MockTransport(handler),
    )


_ONE_TURN_TWO_CALLS: list[dict[str, object]] = [
    {
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "c1",
                            "type": "function",
                            "function": {
                                "name": "read",
                                "arguments": '{"file_path": "a.md"}',
                            },
                        },
                        {
                            "id": "c2",
                            "type": "function",
                            "function": {
                                "name": "read",
                                "arguments": '{"file_path": "b.md"}',
                            },
                        },
                    ],
                },
                "finish_reason": "tool_calls",
            }
        ]
    },
    {
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "完成", "tool_calls": []},
                "finish_reason": "stop",
            }
        ]
    },
]


async def test_one_turn_with_two_tool_calls_dispatches_both(tmp_path: Path) -> None:
    """一轮里两个工具调用都要派发，第二个不许被吞掉。"""
    (tmp_path / "a.md").write_text("甲", encoding="utf-8")
    (tmp_path / "b.md").write_text("乙", encoding="utf-8")
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-two-calls",
        _openai_provider(_ONE_TURN_TWO_CALLS),
        prompt="读两个文件",
        max_steps=8,
    )

    records = read_events(log.path)
    calls = [record for record in records if record.type == "tool/call"]
    results = [record for record in records if record.type == "tool/result"]
    first_turn_end = next(record for record in records if record.type == "step/end")

    assert [record.payload["tool_call_id"] for record in calls] == ["c1", "c2"]
    assert [record.payload["tool_call_id"] for record in results] == ["c1", "c2"]
    assert [record.payload["outcome"] for record in results] == ["OK", "OK"]
    assert first_turn_end.payload["stop_reason"] == "TOOL_CALLS"
    assert outcome.steps == 2
    assert outcome.stop_reason == "MODEL_COMPLETED"


_STOP_BODY: dict[str, object] = {
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "完成", "tool_calls": []},
            "finish_reason": "stop",
        }
    ]
}


def _scripted_provider(responses: list[httpx.Response]) -> OpenAICompatProvider:
    """按顺序回放响应；最后一个重复回放。"""
    state = {"index": 0}

    def handle(request: httpx.Request) -> httpx.Response:
        response = responses[min(state["index"], len(responses) - 1)]
        state["index"] += 1
        return response

    return OpenAICompatProvider(
        base_url="http://127.0.0.1:9/v1",
        model="test-model",
        api_key=None,
        transport=httpx.MockTransport(handle),
    )


async def _run_with_provider(tmp_path: Path, provider: OpenAICompatProvider):
    log, outcome = await run_session_fixture(tmp_path, "s-retry", provider, max_steps=8)
    records = read_events(log.path)
    assert isinstance(records, list)
    return records, outcome


async def test_a_429_then_200_retries_once_and_writes_one_model_retry(tmp_path: Path) -> None:
    provider = _scripted_provider(
        [httpx.Response(429, json={"error": "slow down"}), httpx.Response(200, json=_STOP_BODY)]
    )

    records, outcome = await _run_with_provider(tmp_path, provider)
    types = [record.type for record in records]

    assert types == [
        "session/start",
        "turn/start",
        "step/start",
        "context/assembled",
        "model/request",
        "model/retry",
        "model/response",
        "step/end",
        "turn/end",
        "session/end",
    ]
    retries = [record.payload for record in records if record.type == "model/retry"]
    assert len(retries) == 1
    assert retries[0]["attempt"] == 1
    assert retries[0]["status"] == 429
    assert retries[0]["step_id"] == records[2].payload["step_id"]
    assert outcome.stop_reason == "MODEL_COMPLETED"
    assert outcome.failure_code is None


async def test_two_500s_write_one_model_retry_then_error_model(tmp_path: Path) -> None:
    provider = _scripted_provider(
        [httpx.Response(500, json={"error": "boom"}), httpx.Response(500, json={"error": "boom"})]
    )

    records, outcome = await _run_with_provider(tmp_path, provider)
    types = [record.type for record in records]

    assert types == [
        "session/start",
        "turn/start",
        "step/start",
        "context/assembled",
        "model/request",
        "model/retry",
        "error/model",
        "step/end",
        "turn/end",
        "session/end",
    ]
    retries = [record.payload for record in records if record.type == "model/retry"]
    assert len(retries) == 1
    assert retries[0]["status"] == 500
    assert outcome.stop_reason == "PROVIDER_ERROR"
    assert outcome.failure_code == "PROVIDER_HTTP_STATUS"


async def test_the_provider_sentence_reaches_the_error_model_detail(tmp_path: Path) -> None:
    """seam ① 接 seam ⑤：失败结果里那句正文原样回到 `error/model` 的 `detail`。"""
    provider = _scripted_provider(
        [httpx.Response(502, text="<html><body>Bad Gateway</body></html>" * 30)]
    )

    records, outcome = await _run_with_provider(tmp_path, provider)
    errors = [record for record in records if record.type == "error/model"]

    assert len(errors) == 1
    assert errors[0].payload["code"] == "PROVIDER_HTTP_STATUS"
    assert errors[0].payload["detail"].startswith("HTTP 502：<html>")
    assert len(errors[0].payload["detail"]) <= 200
    assert outcome.failure_code == "PROVIDER_HTTP_STATUS"


async def test_a_400_is_not_retried(tmp_path: Path) -> None:
    provider = _scripted_provider([httpx.Response(400, json={"error": "bad request"})])

    records, outcome = await _run_with_provider(tmp_path, provider)
    types = [record.type for record in records]

    assert types == [
        "session/start",
        "turn/start",
        "step/start",
        "context/assembled",
        "model/request",
        "error/model",
        "step/end",
        "turn/end",
        "session/end",
    ]
    assert outcome.failure_code == "PROVIDER_HTTP_STATUS"


async def test_a_timeout_is_a_provider_timeout_result(tmp_path: Path) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("连接超时")

    provider = OpenAICompatProvider(
        base_url="http://127.0.0.1:9/v1",
        model="test-model",
        api_key=None,
        timeout_s=0.05,
        transport=httpx.MockTransport(handle),
    )

    records, outcome = await _run_with_provider(tmp_path, provider)
    types = [record.type for record in records]

    assert "model/retry" not in types
    assert outcome.stop_reason == "NETWORK_ERROR"
    assert outcome.failure_code == "PROVIDER_TIMEOUT"
    assert outcome.detail.startswith("无法联网：")


_FORGED_STOP: dict[str, object] = {
    "content": "done",
    "finish_reason": "stop",
    "attempts": [{"attempt": 1, "status": 429}],
}

_SCENE_ENTRIES: list[dict[str, object]] = [
    {
        "content": "",
        "finish_reason": "tool_calls",
        "tool_calls": [{"id": "c1", "name": "read", "arguments": {"file_path": "a.md"}}],
    },
    {"content": "完成", "finish_reason": "stop"},
]

_SCENE_BODIES: list[dict[str, object]] = [
    {
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "c1",
                            "type": "function",
                            "function": {
                                "name": "read",
                                "arguments": '{"file_path": "a.md"}',
                            },
                        }
                    ],
                },
                "finish_reason": "tool_calls",
            }
        ]
    },
    _STOP_BODY,
]


async def _run_through(
    tmp_path: Path, provider: Provider, session_id: str, workspace: Path, provider_name: str
) -> tuple[list[EventRecord], RunOutcome]:
    log, outcome = await run_session_fixture(
        tmp_path,
        session_id,
        provider,
        workspace=workspace,
        session_dir=tmp_path / session_id,
        provider_name=provider_name,
        max_steps=8,
    )
    records = read_events(log.path)
    assert isinstance(records, list)
    return records, outcome


async def test_the_same_scene_through_both_providers_writes_the_same_log(
    tmp_path: Path,
) -> None:
    """规格 scenario「两种 provider 走同一入口」：同一个场景各跑一遍，日志序列与关键 payload 一致。

    `session/start` 比的是「除了 provider 与端点那三个字段之外」——那一处本来就该不同。
    """
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True)
    (workspace / "a.md").write_text("文件内容", encoding="utf-8")

    mock_records, mock_outcome = await _run_through(
        tmp_path, FixtureProvider(entries=_SCENE_ENTRIES), "s-mock", workspace, "mock"
    )
    openai_records, openai_outcome = await _run_through(
        tmp_path,
        _scripted_provider([httpx.Response(200, json=body) for body in _SCENE_BODIES]),
        "s-openai",
        workspace,
        "openai",
    )

    assert [record.type for record in mock_records] == [record.type for record in openai_records]
    for key in ("tool/call", "tool/result", "model/response", "step/end"):
        mine = [record.payload for record in mock_records if record.type == key]
        theirs = [record.payload for record in openai_records if record.type == key]
        assert mine == theirs, key
    mine_start = next(record.payload for record in mock_records if record.type == "session/start")
    theirs_start = next(
        record.payload for record in openai_records if record.type == "session/start"
    )
    # 只有「选了哪个 provider、指向哪儿」这一处允许不同；其余设置必须逐字一致。
    chosen = {"provider", "base_url", "model", "api_key_env"}
    assert {k: v for k, v in mine_start.items() if k not in chosen} == {
        k: v for k, v in theirs_start.items() if k not in chosen
    }
    assert mine_start["provider"] == "mock"
    assert theirs_start["provider"] == "openai"
    assert mock_outcome.stop_reason == openai_outcome.stop_reason == "MODEL_COMPLETED"
    assert mock_outcome.steps == openai_outcome.steps == 2


async def test_a_fixture_cannot_invent_a_model_retry(tmp_path: Path) -> None:
    """重试事实只能由真实适配器带回。fixture 里写 `attempts` 不得凭空造出 `model/retry`。"""
    log, _ = await run_session_fixture(
        tmp_path,
        "s-forge",
        FixtureProvider(entries=[_FORGED_STOP]),
        registry=ToolRegistry(),
        max_steps=8,
    )

    types = [record.type for record in read_events(log.path)]
    assert "model/retry" not in types


async def test_a_tool_call_is_unknown_when_the_whitelist_is_empty(tmp_path: Path) -> None:
    """工具表为空时模型照样被调用：调用落到派发段的 `UNKNOWN_TOOL`，回合照常闭合。"""
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-notools",
        FixtureProvider(
            entries=[
                {
                    "content": "调一个不在表里的工具",
                    "finish_reason": "tool_calls",
                    "tool_calls": [
                        {"id": "c1", "name": "read", "arguments": {"file_path": "a.md"}},
                    ],
                },
                {"content": "算了", "finish_reason": "stop"},
            ]
        ),
        registry=build_registry([]),
        max_steps=8,
    )

    records = read_events(log.path)
    assert result_outcomes(records) == [("c1", "UNKNOWN_TOOL")]
    assert [record.type for record in records].count("step/end") == 2
    assert outcome.stop_reason == "MODEL_COMPLETED"


async def test_the_endpoint_fields_come_from_one_endpoint_object(tmp_path: Path) -> None:
    """端点三条是一个对象：有它就三条齐、没有就三条都不在，不靠「是不是 openai」各判一遍。"""
    with_endpoint, _ = await run_session_fixture(
        tmp_path,
        "s-endpoint",
        FixtureProvider(entries=[DONE]),
        provider_name="openai",
        endpoint=ProviderEndpoint(
            base_url="https://example.test/v1",
            model="test-model",
            api_key_env="TEST_KEY",
        ),
    )
    without, _ = await run_session_fixture(
        tmp_path, "s-noendpoint", FixtureProvider(entries=[DONE])
    )

    start_with = next(
        record.payload
        for record in read_events(with_endpoint.path)
        if record.type == "session/start"
    )
    start_without = next(
        record.payload for record in read_events(without.path) if record.type == "session/start"
    )
    assert start_with["base_url"] == "https://example.test/v1"
    assert start_with["model"] == "test-model"
    assert start_with["api_key_env"] == "TEST_KEY"
    assert "base_url" not in start_without
    assert "model" not in start_without
    assert "api_key_env" not in start_without


async def test_a_builtin_tool_filtered_out_by_the_whitelist_is_unknown(tmp_path: Path) -> None:
    """内置不等于在册：白名单只留 `read` 时，内置的 `grep` 照样是 `UNKNOWN_TOOL`，回合照常闭合。"""
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-grep-filtered",
        FixtureProvider(
            entries=[
                {
                    "content": "用 grep 找一下",
                    "finish_reason": "tool_calls",
                    "tool_calls": [{"id": "c1", "name": "grep", "arguments": {"pattern": "x"}}],
                },
                {"content": "算了", "finish_reason": "stop"},
            ]
        ),
        registry=build_registry(["read"]),
        max_steps=8,
    )

    records = read_events(log.path)
    assert result_outcomes(records) == [("c1", "UNKNOWN_TOOL")]
    assert [record.type for record in records].count("step/end") == 2
    assert outcome.stop_reason == "MODEL_COMPLETED"


class _CancelWithoutDeltaProvider:
    """取消落在「模型已完整返回、只是没流式」：不该吞掉整段。"""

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
        return AssistantTurn(content="完整回复", finish_reason="stop")


async def test_a_cancel_without_deltas_keeps_the_full_response(tmp_path: Path) -> None:
    """没有增量时取消：写完整 `model/response`（模型已经返回），正文不会被吞（tasks 2.9）。"""
    cancel = asyncio.Event()

    async def sink(step_id: str, text: str) -> None:
        return None

    log, outcome = await run_session_fixture(
        tmp_path,
        "s-no-delta-cancel",
        _CancelWithoutDeltaProvider(cancel),
        registry=ToolRegistry(),
        cancel=cancel,
        stream=sink_stream(text=sink),
        max_steps=8,
    )

    records = read_events(log.path)
    responses = [record for record in records if record.type == "model/response"]
    assert outcome.stop_reason == "ABORTED"
    assert len(responses) == 1
    assert responses[0].payload["content"] == "完整回复"


async def test_a_broken_step_end_hook_records_an_internal_error(tmp_path: Path) -> None:
    """渲染器的钩子抛异常：记一条 `error/internal`，`step/end` 仍在盘上，这一轮照常收尾。"""
    calls: list[tuple[str, str]] = []

    def hook(step_id: str, content: str) -> None:
        calls.append((step_id, content))
        raise RuntimeError("渲染器坏了")

    log, outcome = await run_session_fixture(
        tmp_path,
        "s-bad-hook",
        _DeltaProvider(),
        registry=ToolRegistry(),
        on_step_end=hook,
        max_steps=8,
    )

    records = read_events(log.path)
    types = [record.type for record in records]
    assert outcome.stop_reason == "MODEL_COMPLETED"
    assert calls and calls[0][1] == "x"
    assert "error/internal" in types
    internal = next(record for record in records if record.type == "error/internal")
    assert internal.payload["code"] == "RENDER_FAILED"
    # 边界完整：`step/end` 先落盘，`error/internal` 在它之后、`turn/end` 之前
    assert types.index("step/end") < types.index("error/internal") < types.index("turn/end")


class _ReasoningCancelProvider:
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
    ) -> ProviderFailure:
        if callable(on_reasoning):
            await on_reasoning("", 0, "想")
        self._cancel.set()
        return ProviderFailure("PROVIDER_ABORTED", "取消")


class _SchemaAfterTextProvider:
    async def generate(
        self,
        messages: object,
        tools: object,
        signal: asyncio.Event,
        on_delta: object = None,
        on_reasoning: object = None,
        on_tool_delta: object = None,
    ) -> ProviderFailure:
        if callable(on_delta):
            await on_delta("半")
        return ProviderFailure("PROVIDER_SCHEMA_INVALID", "坏标签")


async def test_cancel_with_reasoning_prefix_writes_interrupted_reasoning_block(
    tmp_path: Path,
) -> None:
    cancel = asyncio.Event()
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-reasoning-cancel",
        _ReasoningCancelProvider(cancel),
        registry=ToolRegistry(),
        cancel=cancel,
        stream=sink_stream(reasoning=lambda *_args: asyncio.sleep(0)),
        max_steps=4,
    )

    records = read_events(log.path)
    response = next(record for record in records if record.type == "model/response")
    assert response.payload["interrupted"] is True
    assert response.payload["blocks"] == [{"type": "reasoning", "text": "想"}]
    assert outcome.stop_reason == "ABORTED"
    assert "model/attempt" not in [record.type for record in records]


async def test_schema_failure_with_prefix_writes_attempt_not_response(
    tmp_path: Path,
) -> None:
    log, outcome = await run_session_fixture(
        tmp_path,
        "s-schema-prefix",
        _SchemaAfterTextProvider(),
        registry=ToolRegistry(),
        stream=sink_stream(text=lambda *_args: asyncio.sleep(0)),
        max_steps=4,
    )

    records = read_events(log.path)
    types = [record.type for record in records]
    assert "model/response" not in types
    attempt = next(record for record in records if record.type == "model/attempt")
    assert attempt.payload["error_code"] == "PROVIDER_SCHEMA_INVALID"
    assert attempt.payload["partial_blocks"] == [{"type": "text", "text": "半"}]
    assert outcome.stop_reason == "PROVIDER_ERROR"


async def test_reasoning_delta_is_not_logged(tmp_path: Path) -> None:
    provider = FixtureProvider(
        [
            {
                "content": "答案",
                "finish_reason": "stop",
                "reasoning_deltas": ["想"],
            }
        ]
    )
    log, _ = await run_session_fixture(
        tmp_path,
        "s-reasoning-log",
        provider,
        registry=ToolRegistry(),
        max_steps=2,
    )

    assert "reasoning/delta" not in log.path.read_text(encoding="utf-8")


async def test_reasoning_does_not_reach_the_text_sink(tmp_path: Path) -> None:
    seen_text: list[str] = []
    seen_reasoning: list[str] = []

    async def text(step_id: str, value: str) -> None:
        seen_text.append(value)

    async def reasoning(step_id: str, index: int, value: str) -> None:
        seen_reasoning.append(value)

    provider = FixtureProvider(
        [
            {
                "content": "答案",
                "finish_reason": "stop",
                "deltas": ["答"],
                "reasoning_deltas": ["想"],
            }
        ]
    )
    await run_session_fixture(
        tmp_path,
        "s-reasoning-sink",
        provider,
        registry=ToolRegistry(),
        stream=sink_stream(text=text, reasoning=reasoning),
        max_steps=2,
    )

    assert seen_text == ["答"]
    assert seen_reasoning == ["想"]


# ---------------------------------------------------------------------------
# tool-args-streaming：参数片段透传（seam ①）
# ---------------------------------------------------------------------------


class _ToolDeltaProvider:
    """只流工具参数、不流正文/思考的 provider：判「参数不算流过增量」。"""

    def __init__(self, *, cancel_after: bool = False, aborted: bool = False) -> None:
        self._cancel_after = cancel_after
        self._aborted = aborted

    async def generate(
        self,
        messages: object,
        tools: object,
        signal: asyncio.Event,
        on_delta: object = None,
        on_reasoning: object = None,
        on_tool_delta: object = None,
    ) -> AssistantTurn | ProviderFailure:
        if callable(on_tool_delta):
            await on_tool_delta("", 0, "c1", "bash", '{"command"')
        if self._aborted:
            signal.set()
            return ProviderFailure("PROVIDER_ABORTED", "取消")
        if self._cancel_after:
            signal.set()
        return AssistantTurn(content="完整回复", finish_reason="stop")


async def test_tool_delta_sink_receives_the_current_step_id(tmp_path: Path) -> None:
    seen: list[tuple[str, int, str, str, str]] = []

    async def sink(step_id: str, index: int, call_id: str, name: str, fragment: str) -> None:
        seen.append((step_id, index, call_id, name, fragment))

    _log, env = build_session_env(
        tmp_path, "s-tool-delta-step", _ToolDeltaProvider(), stream=sink_stream(tool=sink)
    )
    await run_turn(env=env, turn_id="s1", first_step_index=1, cancel=asyncio.Event())

    assert seen == [("t1", 0, "c1", "bash", '{"command"')]


async def test_tool_only_deltas_then_an_abort_write_no_response(tmp_path: Path) -> None:
    """只流了参数、流就断了：没有模型回复可记，也没有 interrupted message。"""
    cancel = asyncio.Event()

    async def sink(step_id: str, index: int, call_id: str, name: str, fragment: str) -> None:
        return None

    log, env = build_session_env(
        tmp_path,
        "s-tool-delta-abort",
        _ToolDeltaProvider(aborted=True),
        stream=sink_stream(tool=sink),
    )
    outcome = await run_turn(env=env, turn_id="s1", first_step_index=1, cancel=cancel)
    records = read_events(log.path)
    types = [record.type for record in records]

    assert "model/response" not in types
    assert "model/attempt" in types
    assert outcome.stop_reason == "ABORTED"


async def test_tool_only_deltas_do_not_mark_the_step_as_streamed(tmp_path: Path) -> None:
    """模型完整返回、取消落在写记录之前：照写 model/response，streamed=false、首 token 为空。"""
    cancel = asyncio.Event()

    async def sink(step_id: str, index: int, call_id: str, name: str, fragment: str) -> None:
        return None

    log, env = build_session_env(
        tmp_path,
        "s-tool-delta-streamed",
        _ToolDeltaProvider(cancel_after=True),
        stream=sink_stream(tool=sink),
    )
    await run_turn(env=env, turn_id="s1", first_step_index=1, cancel=cancel)
    response = next(record for record in read_events(log.path) if record.type == "model/response")

    assert response.payload["streamed"] is False
    assert response.payload["first_token_ms"] is None


async def test_a_tool_delta_sink_does_not_change_the_log(tmp_path: Path) -> None:
    """sink 只碰终端：带与不带它，落盘的事件与载荷逐点相同（不变量 A）。"""
    entries = [{"content": "done", "finish_reason": "stop"}]

    async def sink(step_id: str, index: int, call_id: str, name: str, fragment: str) -> None:
        return None

    log_without, env_without = build_session_env(
        tmp_path, "s-tool-delta-off", FixtureProvider(entries=list(entries))
    )
    log_with, env_with = build_session_env(
        tmp_path,
        "s-tool-delta-on",
        FixtureProvider(entries=list(entries)),
        stream=sink_stream(tool=sink),
    )
    await run_turn(env=env_without, turn_id="s1", first_step_index=1, cancel=asyncio.Event())
    await run_turn(env=env_with, turn_id="s1", first_step_index=1, cancel=asyncio.Event())

    without = [(record.type, record.payload) for record in read_events(log_without.path)]
    with_sink = [(record.type, record.payload) for record in read_events(log_with.path)]
    assert with_sink == without
