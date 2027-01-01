"""seam ⑤：OpenAI 兼容适配器。HTTP 层由测试注入，判据不跑网络。"""

from __future__ import annotations

import asyncio
import base64
import inspect
import json
import os
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any

import httpx

from mini_harness.attachments import AttachmentStore, read_from_root
from mini_harness.events.fold import Attachment, Message
from mini_harness.loop.settings import ProviderEndpoint
from mini_harness.provider.contract import AssistantTurn, ProviderFailure, ToolSpec
from mini_harness.provider.openai_compat import OpenAICompatProvider

_BASE_URL = "http://127.0.0.1:9/v1"

# 真端点回来的东西：判据读 fixture，不读手编的桩数据（ADR-0022）。
_FIXTURE_DIR = Path(__file__).parent / "fixtures" / "real_endpoint"

_OK_BODY: dict[str, Any] = {
    "id": "chatcmpl-1",
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "done", "tool_calls": []},
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 11, "completion_tokens": 5, "total_tokens": 16},
}


def _reader(root: Path) -> Callable[[str], bytes | None]:
    """provider 只拿到「按附件 id 读字节」的能力（它不依赖 attachments）；判据仍读真实存储。"""
    return partial(read_from_root, root)


_READ_TOOL = ToolSpec(
    name="read",
    description="读一个文件",
    parameters={
        "type": "object",
        "properties": {"file_path": {"type": "string", "description": "目标文件"}},
        "required": ["file_path"],
    },
)


def _provider(
    *,
    handler: Callable[[httpx.Request], httpx.Response],
    api_key: str | Callable[[], str | None] | None = None,
    base_url: str = _BASE_URL,
) -> tuple[OpenAICompatProvider, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    provider = OpenAICompatProvider(
        base_url=base_url,
        model="test-model",
        api_key=api_key,
        transport=httpx.MockTransport(record),
    )
    return provider, seen


async def _generate(provider: OpenAICompatProvider) -> Any:
    return await provider.generate(
        [Message(role="user", content="任务")], [_READ_TOOL], asyncio.Event()
    )


def _body(request: httpx.Request) -> dict[str, Any]:
    return json.loads(request.content.decode("utf-8"))


async def test_the_api_key_is_resolved_for_every_request() -> None:
    keys = iter(["sk-first", "sk-second"])
    provider, seen = _provider(
        handler=lambda _request: httpx.Response(200, json=_OK_BODY),
        api_key=lambda: next(keys),
    )

    await _generate(provider)
    await _generate(provider)

    assert [request.headers["authorization"] for request in seen] == [
        "Bearer sk-first",
        "Bearer sk-second",
    ]


async def test_a_key_that_disappears_sends_no_authorization_header() -> None:
    provider, seen = _provider(
        handler=lambda _request: httpx.Response(200, json=_OK_BODY),
        api_key=lambda: None,
    )

    await _generate(provider)

    assert "authorization" not in seen[0].headers


async def test_openai_stream_content_deltas() -> None:
    seen_text: list[str] = []

    async def sink(text: str) -> None:
        seen_text.append(text)

    stream = (
        'data: {"choices":[{"delta":{"content":"你"},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{"content":"好"},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        "data: [DONE]\n\n"
    )
    provider, seen = _provider(
        handler=lambda request: httpx.Response(
            200, text=stream, headers={"content-type": "text/event-stream"}
        )
    )

    turn = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert seen_text == ["你", "好"]
    assert turn.content == "你好"
    assert turn.finish_reason == "stop"
    assert _body(seen[0])["stream"] is True


async def test_openai_stream_reasoning_is_separate_from_content() -> None:
    seen_text: list[str] = []
    seen_reasoning: list[tuple[int, str]] = []

    async def sink(text: str) -> None:
        seen_text.append(text)

    async def reasoning(_turn_id: str, index: int, text: str) -> None:
        seen_reasoning.append((index, text))

    stream = (
        'data: {"choices":[{"delta":{"reasoning_content":"想"},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{"content":"答"},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        "data: [DONE]\n\n"
    )
    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text=stream, headers={"content-type": "text/event-stream"}
        )
    )

    turn = await provider.generate([], [], asyncio.Event(), on_delta=sink, on_reasoning=reasoning)

    assert seen_text == ["答"]
    assert seen_reasoning == [(0, "想")]
    assert isinstance(turn, AssistantTurn)
    assert [block.type for block in turn.blocks] == ["reasoning", "text"]


async def test_openrouter_stream_reasoning_key_is_also_understood() -> None:
    """OpenRouter 归一的字段是 `delta.reasoning`，不是 `reasoning_content`。"""

    seen_text: list[str] = []
    seen_reasoning: list[tuple[int, str]] = []

    async def sink(text: str) -> None:
        seen_text.append(text)

    async def reasoning(_step_id: str, index: int, text: str) -> None:
        seen_reasoning.append((index, text))

    stream = (
        'data: {"choices":[{"delta":{"reasoning":"先","reasoning_details":'
        '[{"type":"reasoning.text","text":"先","index":0}]},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{"reasoning":"想"},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{"content":"答"},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        "data: [DONE]\n\n"
    )
    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text=stream, headers={"content-type": "text/event-stream"}
        )
    )

    turn = await provider.generate([], [], asyncio.Event(), on_delta=sink, on_reasoning=reasoning)

    assert seen_text == ["答"]
    assert seen_reasoning == [(0, "先"), (1, "想")]
    assert isinstance(turn, AssistantTurn)
    assert [block.type for block in turn.blocks] == ["reasoning", "text"]
    assert turn.blocks[0].text == "先想"
    assert turn.content == "答"


async def test_a_stream_http_error_is_a_provider_failure() -> None:
    async def sink(text: str) -> None:
        raise AssertionError("不会走到这里")

    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            400,
            json={"error": {"message": "bad request"}},
            headers={"content-type": "application/json"},
        )
    )

    outcome = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_HTTP_STATUS"


async def test_a_stream_with_invalid_json_is_a_schema_failure() -> None:
    async def sink(text: str) -> None:
        raise AssertionError("不会走到这里")

    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text="data: not-json\n\n", headers={"content-type": "text/event-stream"}
        )
    )

    outcome = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_SCHEMA_INVALID"


async def test_a_stream_with_a_non_object_data_is_a_schema_failure() -> None:
    async def sink(text: str) -> None:
        raise AssertionError("不会走到这里")

    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text="data: []\n\n", headers={"content-type": "text/event-stream"}
        )
    )

    outcome = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_SCHEMA_INVALID"


async def test_a_stream_without_finish_reason_is_a_schema_failure() -> None:
    async def sink(text: str) -> None:
        return None

    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200,
            text='data: {"choices":[{"delta":{"content":"你"}}]}\n\ndata: [DONE]\n\n',
            headers={"content-type": "text/event-stream"},
        )
    )

    outcome = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_SCHEMA_INVALID"


async def test_a_stream_usage_chunk_with_empty_choices_is_accepted() -> None:
    async def sink(text: str) -> None:
        return None

    stream = (
        'data: {"choices":[{"delta":{"content":"好"},"finish_reason":null}]}\n\n'
        'data: {"choices":[],"usage":{"prompt_tokens":7,"completion_tokens":2}}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        "data: [DONE]\n\n"
    )
    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text=stream, headers={"content-type": "text/event-stream"}
        )
    )

    turn = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert turn.usage.input_tokens == 7
    assert turn.usage.output_tokens == 2


async def test_a_stream_with_a_non_object_choice_is_a_schema_failure() -> None:
    async def sink(text: str) -> None:
        return None

    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200,
            text='data: {"choices":[1]}\n\n',
            headers={"content-type": "text/event-stream"},
        )
    )

    outcome = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_SCHEMA_INVALID"


async def test_a_cancel_during_stream_is_provider_aborted() -> None:
    signal = asyncio.Event()

    async def sink(text: str) -> None:
        signal.set()

    stream = (
        'data: {"choices":[{"delta":{"content":"你"},"finish_reason":null}]}\n\ndata: [DONE]\n\n'
    )
    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text=stream, headers={"content-type": "text/event-stream"}
        )
    )

    outcome = await provider.generate([], [], signal, on_delta=sink)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_ABORTED"


async def test_a_stream_transport_error_is_a_failure() -> None:
    async def sink(text: str) -> None:
        return None

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    provider, _ = _provider(handler=handler)

    outcome = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_TRANSPORT"


async def test_a_stream_timeout_is_a_failure() -> None:
    async def sink(text: str) -> None:
        return None

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    provider, _ = _provider(handler=handler)

    outcome = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_TIMEOUT"


async def test_openai_stream_tool_calls_are_assembled_by_index() -> None:
    seen_text: list[str] = []

    async def sink(text: str) -> None:
        seen_text.append(text)

    stream = (
        'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"c1",'
        '"function":{"name":"read","arguments":"{\\"file_path\\":"}}]},'
        '"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{"tool_calls":[{"index":0,'
        '"function":{"arguments":"\\"a.md\\"}"}}]},'
        '"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{"tool_calls":[{"index":1,"id":"c2",'
        '"function":{"name":"bash","arguments":"{\\"command\\":\\"echo hi\\"}"}}]},'
        '"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"tool_calls"}]}\n\n'
        "data: [DONE]\n\n"
    )
    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text=stream, headers={"content-type": "text/event-stream"}
        )
    )

    turn = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert [(call.id, call.name, call.arguments) for call in turn.tool_calls] == [
        ("c1", "read", {"file_path": "a.md"}),
        ("c2", "bash", {"command": "echo hi"}),
    ]
    assert seen_text == []
    assert turn.finish_reason == "tool_calls"


def _sse(payload: dict[str, Any]) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _tool_delta_stream() -> str:
    """两段 index 0 的参数、一段 index 1 的空参数：判「每个 wire 条目回调一次」。

    片段带前后空白与非排序键，回调必须逐字符等于原文（不 strip、不重序列化）。
    """
    chunks: list[dict[str, Any]] = [
        {
            "choices": [
                {
                    "delta": {
                        "tool_calls": [
                            {
                                "index": 0,
                                "id": "call_1",
                                "function": {"name": "bash", "arguments": '{ "command":'},
                            }
                        ]
                    },
                    "finish_reason": None,
                }
            ]
        },
        {
            "choices": [
                {
                    "delta": {"tool_calls": [{"index": 0, "function": {"arguments": '  "ls" }'}}]},
                    "finish_reason": None,
                }
            ]
        },
        {
            "choices": [
                {
                    "delta": {
                        "tool_calls": [{"index": 1, "id": "call_2", "function": {"name": "read"}}]
                    },
                    "finish_reason": None,
                }
            ]
        },
        {"choices": [{"delta": {}, "finish_reason": "tool_calls"}]},
    ]
    return "".join(_sse(chunk) for chunk in chunks) + "data: [DONE]\n\n"


async def test_openai_stream_tool_argument_fragments_reach_the_tool_sink_verbatim() -> None:
    seen: list[tuple[str, int, str, str, str]] = []

    async def sink(step_id: str, index: int, call_id: str, name: str, fragment: str) -> None:
        seen.append((step_id, index, call_id, name, fragment))

    provider, requests = _provider(
        handler=lambda request: httpx.Response(
            200, text=_tool_delta_stream(), headers={"content-type": "text/event-stream"}
        )
    )

    turn = await provider.generate([], [], asyncio.Event(), on_tool_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert seen == [
        ("", 0, "call_1", "bash", '{ "command":'),
        ("", 0, "call_1", "bash", '  "ls" }'),
        ("", 1, "call_2", "read", ""),
    ]
    assert [(call.id, call.name, call.arguments) for call in turn.tool_calls] == [
        ("call_1", "bash", {"command": "ls"}),
        ("call_2", "read", {}),
    ]
    assert _body(requests[0])["stream"] is True


async def test_a_text_sink_does_not_emit_tool_argument_fragments() -> None:
    seen_text: list[str] = []

    async def sink(text: str) -> None:
        seen_text.append(text)

    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text=_tool_delta_stream(), headers={"content-type": "text/event-stream"}
        )
    )

    turn = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert seen_text == []
    assert [call.id for call in turn.tool_calls] == ["call_1", "call_2"]


async def test_tool_argument_fragments_never_masquerade_as_reasoning() -> None:
    seen_reasoning: list[tuple[int, str]] = []
    seen_tool: list[str] = []

    async def reasoning(_step_id: str, index: int, text: str) -> None:
        seen_reasoning.append((index, text))

    async def tool(_step_id: str, _index: int, _call_id: str, _name: str, fragment: str) -> None:
        seen_tool.append(fragment)

    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text=_tool_delta_stream(), headers={"content-type": "text/event-stream"}
        )
    )

    turn = await provider.generate(
        [], [], asyncio.Event(), on_reasoning=reasoning, on_tool_delta=tool
    )

    assert isinstance(turn, AssistantTurn)
    assert seen_reasoning == []
    assert seen_tool == ['{ "command":', '  "ls" }', ""]


async def test_non_streaming_tool_calls_do_not_involve_a_tool_sink() -> None:
    body: dict[str, Any] = {
        "id": "chatcmpl-tools",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {"name": "bash", "arguments": '{"command": "ls"}'},
                        }
                    ],
                },
                "finish_reason": "tool_calls",
            }
        ],
    }
    provider, requests = _provider(handler=lambda request: httpx.Response(200, json=body))

    turn = await _generate(provider)

    assert isinstance(turn, AssistantTurn)
    assert [call.name for call in turn.tool_calls] == ["bash"]
    assert "stream" not in _body(requests[0])


async def test_openai_stream_usage_may_be_missing() -> None:
    async def sink(text: str) -> None:
        return None

    stream = (
        'data: {"choices":[{"delta":{"content":"好"},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        "data: [DONE]\n\n"
    )
    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text=stream, headers={"content-type": "text/event-stream"}
        )
    )

    turn = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert turn.usage.input_tokens == 0
    assert turn.usage.output_tokens == 0


async def test_stream_options_falls_back_when_rejected() -> None:
    seen_bodies: list[dict[str, Any]] = []
    stream = (
        'data: {"choices":[{"delta":{"content":"好"},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        "data: [DONE]\n\n"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        body = _body(request)
        seen_bodies.append(body)
        if len(seen_bodies) == 1:
            return httpx.Response(
                400,
                json={"error": {"message": "unknown field: stream_options"}},
            )
        return httpx.Response(200, text=stream, headers={"content-type": "text/event-stream"})

    async def sink(text: str) -> None:
        return None

    provider, _ = _provider(handler=handler)

    turn = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert turn.content == "好"
    assert "stream_options" in seen_bodies[0]
    assert "stream_options" not in seen_bodies[1]
    assert len(seen_bodies) == 2


async def test_a_stream_that_breaks_before_done_is_a_result() -> None:
    async def sink(text: str) -> None:
        return None

    stream = (
        'data: {"choices":[{"delta":{"content":"你"},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
    )
    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text=stream, headers={"content-type": "text/event-stream"}
        )
    )

    outcome = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_TRANSPORT"
    assert "[DONE]" in outcome.detail


async def test_stream_retries_429_before_first_delta() -> None:
    seen: list[int] = []
    stream = (
        'data: {"choices":[{"delta":{"content":"好"},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        "data: [DONE]\n\n"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(1)
        if len(seen) == 1:
            return httpx.Response(429, json={"error": "slow down"})
        return httpx.Response(200, text=stream, headers={"content-type": "text/event-stream"})

    async def sink(text: str) -> None:
        return None

    provider, _ = _provider(handler=handler)

    turn = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert len(seen) == 2
    assert [(item.attempt, item.status) for item in turn.attempts] == [(1, 429)]


async def test_stream_does_not_retry_after_a_delta() -> None:
    seen: list[int] = []
    stream = 'data: {"choices":[{"delta":{"content":"你"},"finish_reason":null}]}\n\n'

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(1)
        return httpx.Response(200, text=stream, headers={"content-type": "text/event-stream"})

    async def sink(text: str) -> None:
        return None

    provider, _ = _provider(handler=handler)

    outcome = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_TRANSPORT"
    assert outcome.attempts == []
    assert len(seen) == 1


async def test_the_request_posts_to_the_chat_completions_url() -> None:
    provider, seen = _provider(handler=lambda request: httpx.Response(200, json=_OK_BODY))

    await _generate(provider)

    assert len(seen) == 1
    assert seen[0].method == "POST"
    assert str(seen[0].url) == "http://127.0.0.1:9/v1/chat/completions"


async def test_the_request_body_carries_model_messages_and_tools_with_schemas() -> None:
    provider, seen = _provider(handler=lambda request: httpx.Response(200, json=_OK_BODY))

    await _generate(provider)

    body = _body(seen[0])
    assert body["model"] == "test-model"
    assert [message["role"] for message in body["messages"]] == ["user"]
    assert body["tools"] == [
        {
            "type": "function",
            "function": {
                "name": "read",
                "description": "读一个文件",
                "parameters": _READ_TOOL.parameters,
            },
        }
    ]


async def test_the_authorization_header_is_present_only_when_a_key_is_given() -> None:
    anonymous, seen_anonymous = _provider(
        handler=lambda request: httpx.Response(200, json=_OK_BODY)
    )
    keyed, seen_keyed = _provider(
        handler=lambda request: httpx.Response(200, json=_OK_BODY), api_key="sk-test"
    )

    await _generate(anonymous)
    await _generate(keyed)

    assert "authorization" not in seen_anonymous[0].headers
    assert seen_keyed[0].headers["authorization"] == "Bearer sk-test"


async def test_assistant_tool_calls_and_tool_results_are_mapped_to_the_wire_shape() -> None:
    provider, seen = _provider(handler=lambda request: httpx.Response(200, json=_OK_BODY))
    messages = [
        Message(role="system", content="受保护头部"),
        Message(role="user", content="读一下"),
        Message(
            role="assistant",
            content="",
            tool_calls=[{"id": "c1", "name": "read", "arguments": {"file_path": "a.md"}}],
        ),
        Message(role="tool", content="文件内容", tool_call_id="c1"),
    ]

    await provider.generate(messages, [_READ_TOOL], asyncio.Event())

    wire = _body(seen[0])["messages"]
    assert wire[0] == {"role": "system", "content": "受保护头部"}
    assert wire[1] == {"role": "user", "content": "读一下"}
    assert wire[2]["role"] == "assistant"
    assert wire[2]["tool_calls"] == [
        {
            "id": "c1",
            "type": "function",
            "function": {"name": "read", "arguments": '{"file_path": "a.md"}'},
        }
    ]
    assert json.loads(wire[2]["tool_calls"][0]["function"]["arguments"]) == {"file_path": "a.md"}
    assert wire[3] == {"role": "tool", "content": "文件内容", "tool_call_id": "c1"}


async def test_a_valid_response_becomes_an_assistant_turn() -> None:
    provider, _ = _provider(handler=lambda request: httpx.Response(200, json=_OK_BODY))

    turn = await _generate(provider)

    assert isinstance(turn, AssistantTurn)
    assert turn.content == "done"
    assert turn.finish_reason == "stop"
    assert turn.tool_calls == []
    assert turn.usage.input_tokens == 11
    assert turn.usage.output_tokens == 5


async def test_tool_calls_in_the_response_are_parsed_into_calls() -> None:
    body: dict[str, Any] = {
        "id": "chatcmpl-2",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {"name": "read", "arguments": '{"file_path": "a.md"}'},
                        },
                        {
                            "id": "call_2",
                            "type": "function",
                            "function": {"name": "grep", "arguments": '{"pattern": "x"}'},
                        },
                    ],
                },
                "finish_reason": "tool_calls",
            }
        ],
    }
    provider, _ = _provider(handler=lambda request: httpx.Response(200, json=body))

    turn = await _generate(provider)

    assert isinstance(turn, AssistantTurn)
    assert turn.finish_reason == "tool_calls"
    assert turn.content == ""
    assert [(call.id, call.name, call.arguments) for call in turn.tool_calls] == [
        ("call_1", "read", {"file_path": "a.md"}),
        ("call_2", "grep", {"pattern": "x"}),
    ]


async def test_a_200_response_without_choices_is_a_schema_failure() -> None:
    provider, _ = _provider(handler=lambda request: httpx.Response(200, json={"id": "chatcmpl-3"}))

    outcome = await _generate(provider)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_SCHEMA_INVALID"
    assert "choices" in outcome.detail


async def test_a_200_response_that_is_not_json_is_a_schema_failure() -> None:
    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text="not json at all", headers={"content-type": "text/plain"}
        )
    )

    outcome = await _generate(provider)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_SCHEMA_INVALID"


async def test_a_set_cancel_signal_sends_no_request() -> None:
    provider, seen = _provider(handler=lambda request: httpx.Response(200, json=_OK_BODY))
    signal = asyncio.Event()
    signal.set()

    outcome = await provider.generate([Message(role="user", content="任务")], [_READ_TOOL], signal)

    assert seen == []
    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_ABORTED"


async def test_a_dead_endpoint_is_a_transport_result() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("端点没在监听", request=request)

    provider, _ = _provider(handler=handler)

    outcome = await _generate(provider)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_TRANSPORT"


async def test_a_transport_failure_that_is_not_a_connect_error_is_still_a_result() -> None:
    """捕获的是传输层失败这一整类：把它收窄成 `ConnectError` 就该被这条判据打死。"""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadError("连接被对方掐断", request=request)

    provider, _ = _provider(handler=handler)

    outcome = await _generate(provider)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_TRANSPORT"


async def test_a_malformed_base_url_is_a_transport_result_not_a_crash() -> None:
    """形状不合法的 URL 在 httpx 构造请求时抛 `ValueError` / `httpx.InvalidURL`，
    它们不是 `httpx.HTTPError` 的子类——必须塌成结果，不得打断进程（不变量 B）。"""
    provider = OpenAICompatProvider(base_url="http://[::1", model="test-model", api_key=None)

    outcome = await _generate(provider)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_TRANSPORT"


async def test_the_request_body_asks_for_parallel_tool_calls() -> None:
    """决策 23：显式 `parallel_tool_calls = true`。一轮多个调用不该指望模型的心情。"""
    provider, seen = _provider(handler=lambda request: httpx.Response(200, json=_OK_BODY))

    await _generate(provider)

    assert _body(seen[0])["parallel_tool_calls"] is True


async def test_a_cancel_during_a_retry_stops_the_second_request() -> None:
    """规格写「取消信号已置位时 MUST NOT 再发出新的请求」——重试也是一次新的请求。"""
    signal = asyncio.Event()

    def handler(request: httpx.Request) -> httpx.Response:
        signal.set()
        return httpx.Response(429, json={"error": "slow down"})

    provider, seen = _provider(handler=handler)

    outcome = await provider.generate([Message(role="user", content="任务")], [_READ_TOOL], signal)

    assert len(seen) == 1, "重试不得在取消之后发出"
    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_ABORTED"
    assert [(attempt.attempt, attempt.status) for attempt in outcome.attempts] == [(1, 429)]


async def test_the_model_request_carries_a_120_second_timeout() -> None:
    """决策 15：模型请求的超时是 120 秒。判据看请求本身带走的超时，不看实现里的常量名。"""
    provider, seen = _provider(handler=lambda request: httpx.Response(200, json=_OK_BODY))

    await _generate(provider)

    assert seen[0].extensions["timeout"] == {
        "connect": 120.0,
        "read": 120.0,
        "write": 120.0,
        "pool": 120.0,
    }


async def test_a_400_saying_context_length_exceeded_is_a_context_overflow() -> None:
    """design D8：`error.code == "context_length_exceeded"` 命中。
    400 不是重试的理由，所以这里一次请求、零次重试。"""
    provider, seen = _provider(
        handler=lambda request: httpx.Response(
            400,
            json={"error": {"code": "context_length_exceeded", "message": "too many tokens"}},
        )
    )

    outcome = await _generate(provider)

    assert len(seen) == 1
    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_CONTEXT_OVERFLOW"
    assert outcome.attempts == []


async def test_a_413_saying_context_length_exceeded_collapses_to_the_same_overflow() -> None:
    """超限的线上事实是那个 `error.code`，不是状态码：413 带同一个码也塌成溢出，
    而不是落到 `PROVIDER_HTTP_STATUS` 让退出码变成 1。"""
    provider, seen = _provider(
        handler=lambda request: httpx.Response(
            413,
            json={"error": {"code": "context_length_exceeded", "message": "payload too large"}},
        )
    )

    outcome = await _generate(provider)

    assert len(seen) == 1
    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_CONTEXT_OVERFLOW"
    assert outcome.attempts == []


async def test_a_400_whose_message_says_it_leaves_no_room_is_a_context_overflow() -> None:
    """design D3：错误对象没有 `code`、只有 `message` 时也要认得出溢出。

    正文取自真端点实际回过的那次（`tests/fixtures/real_endpoint/README.md` 写明来源 session）。
    """
    provider, seen = _provider(
        handler=lambda request: httpx.Response(
            400, text=(_FIXTURE_DIR / "context_overflow_400.json").read_text(encoding="utf-8")
        )
    )

    outcome = await _generate(provider)

    assert len(seen) == 1
    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_CONTEXT_OVERFLOW"
    assert outcome.attempts == []


async def test_a_500_saying_context_length_exceeded_is_not_an_overflow() -> None:
    """2026-10-23 人裁决：塌成溢出只发生在 4xx（429 除外）——5xx 说的是服务端那一刻接不住。"""
    provider, seen = _provider(
        handler=lambda request: httpx.Response(
            500,
            json={"error": {"type": "server_error", "message": "context length exceeded upstream"}},
        )
    )

    outcome = await _generate(provider)

    assert len(seen) == 2, "500 可重试一次"
    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_HTTP_STATUS"


async def test_a_429_saying_prompt_is_too_long_is_not_an_overflow() -> None:
    """429 走既有的重试：它的正文里恰好出现短语表里的话也不塌成溢出。"""
    provider, seen = _provider(
        handler=lambda request: httpx.Response(
            429,
            json={"error": {"type": "rate_limit_error", "message": "prompt is too long right now"}},
        )
    )

    outcome = await _generate(provider)

    assert len(seen) == 2, "429 可重试一次"
    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_HTTP_STATUS"


async def test_the_provider_sentence_goes_into_the_failure_detail() -> None:
    """design D4：失败结果不只带状态码，还带提供方说的那句话。"""
    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            400,
            json={
                "error": {
                    "type": "invalid_request_error",
                    "message": "prompt leaves no room to answer",
                }
            },
        )
    )

    outcome = await _generate(provider)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.detail.startswith("HTTP 400：")
    assert "prompt leaves no room to answer" in outcome.detail


async def test_a_non_json_body_goes_into_the_detail_as_itself() -> None:
    """正文不是 JSON 时取正文本身；整条 `detail` 不超过 200 字符。"""
    html = "<html><body>Bad Gateway</body></html>" * 30
    provider, _ = _provider(handler=lambda request: httpx.Response(502, text=html))

    outcome = await _generate(provider)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_HTTP_STATUS"
    assert outcome.detail.startswith("HTTP 502：<html>")
    assert len(outcome.detail) <= 200


async def test_an_empty_body_does_not_make_an_empty_sentence() -> None:
    """正文为空时只有状态码，不制造「HTTP 400：」这种空话。"""
    provider, _ = _provider(handler=lambda request: httpx.Response(400, text=""))

    outcome = await _generate(provider)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.detail == "HTTP 400"


async def test_a_400_with_any_other_error_code_is_still_an_http_status_result() -> None:
    """`error.code` 不是那个值、`message` 也不含短语表里的任何一条：沿用既有分类。"""
    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            400, json={"error": {"code": "invalid_request_error", "message": "bad tools"}}
        )
    )

    outcome = await _generate(provider)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_HTTP_STATUS"


async def test_a_400_with_an_unreadable_body_is_still_an_http_status_result() -> None:
    """读不出 JSON 不是「超限」，也不是崩溃：分类要落在既有那个码上。"""
    provider, _ = _provider(handler=lambda request: httpx.Response(400, text="not json"))

    outcome = await _generate(provider)

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_HTTP_STATUS"


async def test_the_provider_still_accepts_no_key_and_sends_no_header() -> None:
    """端点对象进设置之后 provider 契约没动：没有密钥照样发请求，`generate` 签名不变。"""
    endpoint = ProviderEndpoint(
        base_url=_BASE_URL,
        model="test-model",
        api_key_env="MINIHNS_UNSET_TEST_KEY",
    )
    provider, seen = _provider(
        handler=lambda request: httpx.Response(200, json=_OK_BODY),
        api_key=os.environ.get(endpoint.api_key_env),
    )

    outcome = await _generate(provider)

    assert os.environ.get(endpoint.api_key_env) is None
    assert len(seen) == 1
    assert seen[0].headers.get("authorization") is None
    assert not isinstance(outcome, ProviderFailure)
    assert list(inspect.signature(provider.generate).parameters) == [
        "messages",
        "tools",
        "signal",
        "on_delta",
        "on_reasoning",
        "on_tool_delta",
    ]


async def test_stream_usage_carries_deepseek_cache_buckets() -> None:
    """DeepSeek 报 hit/miss 两个数：未缓存输入取 miss，命中进 cache_read。"""

    async def sink(text: str) -> None:
        return None

    stream = (
        'data: {"choices":[{"delta":{"content":"好"},"finish_reason":null}]}\n\n'
        'data: {"choices":[],"usage":{"prompt_tokens":100,"completion_tokens":40,'
        '"prompt_cache_hit_tokens":60,"prompt_cache_miss_tokens":40}}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        "data: [DONE]\n\n"
    )
    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text=stream, headers={"content-type": "text/event-stream"}
        )
    )

    turn = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert turn.usage.input_tokens == 40
    assert turn.usage.cache_read_tokens == 60


async def test_stream_usage_reads_openai_cached_tokens_details() -> None:
    """OpenAI 把缓存命中放在 prompt_tokens_details.cached_tokens。"""

    async def sink(text: str) -> None:
        return None

    stream = (
        'data: {"choices":[{"delta":{"content":"好"},"finish_reason":null}]}\n\n'
        'data: {"choices":[],"usage":{"prompt_tokens":100,"completion_tokens":10,'
        '"prompt_tokens_details":{"cached_tokens":30}}}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        "data: [DONE]\n\n"
    )
    provider, _ = _provider(
        handler=lambda request: httpx.Response(
            200, text=stream, headers={"content-type": "text/event-stream"}
        )
    )

    turn = await provider.generate([], [], asyncio.Event(), on_delta=sink)

    assert isinstance(turn, AssistantTurn)
    assert turn.usage.input_tokens == 70
    assert turn.usage.cache_read_tokens == 30


async def test_openrouter_requests_the_provider_bill_and_reads_it_back() -> None:
    """OpenRouter 只在 body 里要 `usage.include` 时才回 `usage.cost`；那是可对账的账单口径。"""

    body: dict[str, Any] = {
        "id": "gen-1",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "done", "tool_calls": []},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 11,
            "completion_tokens": 5,
            "cost": 1.31e-05,
        },
    }
    provider, seen = _provider(
        handler=lambda request: httpx.Response(200, json=body),
        base_url="https://openrouter.ai/api/v1",
    )

    turn = await _generate(provider)

    assert _body(seen[0])["usage"] == {"include": True}
    assert isinstance(turn, AssistantTurn)
    assert turn.usage.cost_usd == 1.31e-05


async def test_non_openrouter_requests_do_not_ask_for_usage_cost() -> None:
    provider, seen = _provider(handler=lambda request: httpx.Response(200, json=_OK_BODY))

    await _generate(provider)

    assert "usage" not in _body(seen[0])


async def test_a_response_without_cost_leaves_cost_usd_empty() -> None:
    """老端点不回 cost：降级由上层判断，这里不得编造一个 0。"""

    provider, _ = _provider(handler=lambda request: httpx.Response(200, json=_OK_BODY))

    turn = await _generate(provider)

    assert isinstance(turn, AssistantTurn)
    assert turn.usage.cost_usd is None


async def test_the_proxy_url_becomes_the_transport(monkeypatch: Any) -> None:
    """显式代理只从参数来：它落在 transport 上，不经过环境解析（design D1）。"""
    captured: list[object] = []

    def fake_transport(*, proxy: object = None, **_: object) -> httpx.MockTransport:
        captured.append(proxy)
        return httpx.MockTransport(lambda request: httpx.Response(200, json=_OK_BODY))

    monkeypatch.setattr(httpx, "AsyncHTTPTransport", fake_transport)
    provider = OpenAICompatProvider(
        base_url=_BASE_URL,
        model="test-model",
        api_key="k",
        proxy="http://127.0.0.1:7897",
    )

    turn = await _generate(provider)

    assert captured == ["http://127.0.0.1:7897"]
    assert turn.content == "done"


async def test_an_injected_transport_beats_the_proxy(monkeypatch: Any) -> None:
    """注入的 transport 优先：测试不该被真实 transport 顶掉。"""
    monkeypatch.setattr(
        httpx,
        "AsyncHTTPTransport",
        lambda **_: (_ for _ in ()).throw(AssertionError("注入 transport 时不该再构造代理")),
    )
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_OK_BODY)

    provider = OpenAICompatProvider(
        base_url=_BASE_URL,
        model="test-model",
        api_key="k",
        transport=httpx.MockTransport(record),
        proxy="http://127.0.0.1:7897",
    )

    await _generate(provider)

    assert len(seen) == 1


# --- composer-attachments-vision：视觉开关决定图片进请求还是占位行（seam ⑤）---

_PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def _attachment_provider(
    tmp_path: Path, *, vision: bool, root: Path | None = None
) -> tuple[OpenAICompatProvider, list[httpx.Request], Path, Attachment]:
    """一个把字节放进临时根目录的 provider：判据读请求体，不读手编的桩数据。"""
    store = AttachmentStore(tmp_path / "attachments")
    stored = store.save(_PNG_BYTES, name="shot.png", mime="image/png")
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_OK_BODY)

    provider = OpenAICompatProvider(
        base_url=_BASE_URL,
        model="test-model",
        api_key=None,
        transport=httpx.MockTransport(record),
        vision=vision,
        read_attachment=_reader(store.root if root is None else root),
    )
    attachment = Attachment(id=stored.id, name=stored.name, mime=stored.mime, bytes=stored.bytes)
    return provider, seen, store.root, attachment


async def test_vision_on_sends_images_as_content_parts(tmp_path: Path) -> None:
    provider, seen, _, attachment = _attachment_provider(tmp_path, vision=True)

    await provider.generate(
        [Message(role="user", content="这是什么", attachments=[attachment])],
        [],
        asyncio.Event(),
    )

    content = _body(seen[0])["messages"][0]["content"]
    assert content[0] == {"type": "text", "text": "这是什么"}
    assert content[1]["type"] == "image_url"
    assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")


async def test_vision_off_sends_a_stable_placeholder(tmp_path: Path) -> None:
    provider, seen, _, attachment = _attachment_provider(tmp_path, vision=False)

    await provider.generate(
        [Message(role="user", content="这是什么", attachments=[attachment])],
        [],
        asyncio.Event(),
    )

    content = _body(seen[0])["messages"][0]["content"]
    assert isinstance(content, str)
    assert "[附件 shot.png（image/png, 24 字节）：当前模型未开启视觉，未发送]" in content
    assert "base64" not in content and "image_url" not in content


async def test_missing_bytes_only_changes_the_reason(tmp_path: Path) -> None:
    missing_root = tmp_path / "elsewhere"
    missing_root.mkdir()
    provider, seen, _, attachment = _attachment_provider(tmp_path, vision=True, root=missing_root)

    turn = await provider.generate(
        [Message(role="user", content="看图", attachments=[attachment])],
        [],
        asyncio.Event(),
    )

    assert isinstance(turn, AssistantTurn)
    content = _body(seen[0])["messages"][0]["content"]
    assert content == "看图\n\n[附件 shot.png（image/png, 24 字节）：附件字节不可读，未发送]"


async def test_without_a_reader_the_bytes_are_simply_unreadable(tmp_path: Path) -> None:
    """没有注入读取能力 = 读不到：出占位行，回合不失败（provider 不依赖附件存储）。"""
    store = AttachmentStore(tmp_path / "attachments")
    stored = store.save(_PNG_BYTES, name="shot.png", mime="image/png")
    attachment = Attachment(id=stored.id, name=stored.name, mime=stored.mime, bytes=stored.bytes)
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_OK_BODY)

    provider = OpenAICompatProvider(
        base_url=_BASE_URL,
        model="test-model",
        api_key=None,
        transport=httpx.MockTransport(record),
        vision=True,
    )

    turn = await provider.generate(
        [Message(role="user", content="看图", attachments=[attachment])], [], asyncio.Event()
    )

    assert isinstance(turn, AssistantTurn)
    content = _body(seen[0])["messages"][0]["content"]
    assert content == "看图\n\n[附件 shot.png（image/png, 24 字节）：附件字节不可读，未发送]"


async def test_text_attachments_are_inlined_until_the_cap(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments")
    small = store.save(b"a" * 1024, name="small.txt", mime="text/plain; charset=utf-8")
    huge = store.save(b"b" * (100 * 1024), name="huge.txt", mime="text/plain; charset=utf-8")
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_OK_BODY)

    provider = OpenAICompatProvider(
        base_url=_BASE_URL,
        model="test-model",
        api_key=None,
        transport=httpx.MockTransport(record),
        read_attachment=_reader(store.root),
    )
    attachments = [
        Attachment(id=item.id, name=item.name, mime=item.mime, bytes=item.bytes)
        for item in (small, huge)
    ]

    await provider.generate(
        [Message(role="user", content="看附件", attachments=attachments)],
        [],
        asyncio.Event(),
    )

    content = _body(seen[0])["messages"][0]["content"]
    assert isinstance(content, str)
    assert "--- 附件 small.txt ---" in content
    assert "[附件 huge.txt：文本过大，未内联]" in content
    assert "b" * 100 not in content


async def test_messages_without_attachments_keep_the_string_shape(tmp_path: Path) -> None:
    provider, seen, _, _ = _attachment_provider(tmp_path, vision=True)

    await provider.generate([Message(role="user", content="任务")], [], asyncio.Event())

    assert _body(seen[0])["messages"][0]["content"] == "任务"


# --- image-attachment-alignment：一次编码 + 拒绝时一次降级（seam ⑤）---

_REJECTION = {"error": {"message": "unsupported image format: image/webp"}}


def _image_setup(tmp_path: Path, *, with_fallback: bool = True) -> tuple[Path, Attachment]:
    """主附件是 WebP、降级副本是 PNG：两种格式的 data URL 前缀不同，判据才分得清。"""
    store = AttachmentStore(tmp_path / "attachments")
    stored = store.save(b"RIFF\x00\x00\x00\x00WEBPmain", name="shot.webp", mime="image/webp")
    fallback_id: str | None = None
    if with_fallback:
        copy = store.save(b"\x89PNG\r\n\x1a\ncopy", name="shot.png", mime="image/png")
        fallback_id = copy.id
    attachment = Attachment(
        id=stored.id,
        name=stored.name,
        mime=stored.mime,
        bytes=stored.bytes,
        width=640,
        height=480,
        fallback_id=fallback_id,
        fallback_mime="image/png" if fallback_id is not None else None,
    )
    return store.root, attachment


def _vision_provider(
    root: Path,
    handler: Callable[[httpx.Request], httpx.Response],
) -> tuple[OpenAICompatProvider, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    provider = OpenAICompatProvider(
        base_url=_BASE_URL,
        model="test-model",
        api_key=None,
        transport=httpx.MockTransport(record),
        vision=True,
        read_attachment=_reader(root),
    )
    return provider, seen


def _image_url(request: httpx.Request) -> str:
    content = _body(request)["messages"][0]["content"]
    return content[1]["image_url"]["url"]


async def test_the_same_attachment_is_encoded_once(tmp_path: Path, monkeypatch: Any) -> None:
    """同一附件两轮重发只做一次 base64：第二次请求体的 data URL 与第一次相同。"""
    calls: list[int] = []
    real = base64.b64encode

    def counting(data: Any) -> bytes:
        calls.append(len(data))
        return real(data)

    monkeypatch.setattr(base64, "b64encode", counting)
    root, attachment = _image_setup(tmp_path)
    provider, seen = _vision_provider(root, lambda request: httpx.Response(200, json=_OK_BODY))
    messages = [Message(role="user", content="看图", attachments=[attachment])]

    await provider.generate(messages, [], asyncio.Event())
    await provider.generate(messages, [], asyncio.Event())

    assert len(calls) == 1
    assert _image_url(seen[0]) == _image_url(seen[1])
    assert _image_url(seen[0]).startswith("data:image/webp;base64,")


async def test_different_attachments_are_encoded_separately(
    tmp_path: Path, monkeypatch: Any
) -> None:
    calls: list[int] = []
    real = base64.b64encode

    def counting(data: Any) -> bytes:
        calls.append(len(data))
        return real(data)

    monkeypatch.setattr(base64, "b64encode", counting)
    store = AttachmentStore(tmp_path / "attachments")
    first = store.save(b"\x89PNG\r\n\x1a\none", name="a.png", mime="image/png")
    second = store.save(b"\x89PNG\r\n\x1a\ntwo", name="b.png", mime="image/png")
    attachments = [
        Attachment(id=item.id, name=item.name, mime=item.mime, bytes=item.bytes)
        for item in (first, second)
    ]
    provider, seen = _vision_provider(
        store.root, lambda request: httpx.Response(200, json=_OK_BODY)
    )

    await provider.generate(
        [Message(role="user", content="看图", attachments=attachments)],
        [],
        asyncio.Event(),
    )

    content = _body(seen[0])["messages"][0]["content"]
    assert len(calls) == 2
    assert content[1]["image_url"]["url"] != content[2]["image_url"]["url"]


async def test_image_rejection_retries_once_with_the_fallback_copy(tmp_path: Path) -> None:
    """415 之后同一次调用内换副本重发：第二次请求里是 `data:image/png`。"""
    root, attachment = _image_setup(tmp_path)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if len(seen) == 1:
            return httpx.Response(415, json=_REJECTION)
        return httpx.Response(200, json=_OK_BODY)

    provider = OpenAICompatProvider(
        base_url=_BASE_URL,
        model="test-model",
        api_key=None,
        transport=httpx.MockTransport(handler),
        vision=True,
        read_attachment=_reader(root),
    )

    turn = await provider.generate(
        [Message(role="user", content="看图", attachments=[attachment])], [], asyncio.Event()
    )

    assert isinstance(turn, AssistantTurn)
    assert len(seen) == 2
    assert _image_url(seen[0]).startswith("data:image/webp;base64,")
    assert _image_url(seen[1]).startswith("data:image/png;base64,")


async def test_two_rejections_are_a_visible_failure(tmp_path: Path) -> None:
    """降级后仍被拒：失败详情同时说明「模型不支持该图片格式」与「已自动降级一次」，最多两次请求。"""
    root, attachment = _image_setup(tmp_path)
    provider, seen = _vision_provider(root, lambda request: httpx.Response(415, json=_REJECTION))

    outcome = await provider.generate(
        [Message(role="user", content="看图", attachments=[attachment])], [], asyncio.Event()
    )

    assert isinstance(outcome, ProviderFailure)
    assert "模型不支持该图片格式" in outcome.detail
    assert "已自动降级一次" in outcome.detail
    assert len(seen) == 2


async def test_later_turns_start_from_the_fallback_copy(tmp_path: Path) -> None:
    """上一轮降级成功后，下一轮第一次请求就用副本，不再先发原 WebP。"""
    root, attachment = _image_setup(tmp_path)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        # 原格式一律 415；副本一律 200。
        if b"image/webp" in request.content:
            return httpx.Response(415, json=_REJECTION)
        return httpx.Response(200, json=_OK_BODY)

    provider = OpenAICompatProvider(
        base_url=_BASE_URL,
        model="test-model",
        api_key=None,
        transport=httpx.MockTransport(handler),
        vision=True,
        read_attachment=_reader(root),
    )
    messages = [Message(role="user", content="看图", attachments=[attachment])]

    first = await provider.generate(messages, [], asyncio.Event())
    second = await provider.generate(messages, [], asyncio.Event())

    assert isinstance(first, AssistantTurn) and isinstance(second, AssistantTurn)
    assert len(seen) == 3
    assert _image_url(seen[2]).startswith("data:image/png;base64,")


async def test_without_a_fallback_copy_the_failure_is_immediate(tmp_path: Path) -> None:
    """没有副本时不发第二次请求，失败详情说明没有可用的降级副本。"""
    root, attachment = _image_setup(tmp_path, with_fallback=False)
    provider, seen = _vision_provider(root, lambda request: httpx.Response(415, json=_REJECTION))

    outcome = await provider.generate(
        [Message(role="user", content="看图", attachments=[attachment])], [], asyncio.Event()
    )

    assert isinstance(outcome, ProviderFailure)
    assert "模型不支持该图片格式" in outcome.detail
    assert "没有可用的降级副本" in outcome.detail
    assert len(seen) == 1


async def test_stream_rejects_the_image_then_retries_with_the_fallback_copy(
    tmp_path: Path,
) -> None:
    """流式路径同样先降级、再考虑 `stream_options` 回退。"""
    root, attachment = _image_setup(tmp_path)
    stream = (
        'data: {"choices":[{"delta":{"content":"好"},"finish_reason":null}]}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        "data: [DONE]\n\n"
    )
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if len(seen) == 1:
            return httpx.Response(415, json=_REJECTION)
        return httpx.Response(200, text=stream, headers={"content-type": "text/event-stream"})

    provider = OpenAICompatProvider(
        base_url=_BASE_URL,
        model="test-model",
        api_key=None,
        transport=httpx.MockTransport(handler),
        vision=True,
        read_attachment=_reader(root),
    )

    turn = await provider.generate(
        [Message(role="user", content="看图", attachments=[attachment])],
        [],
        asyncio.Event(),
        on_delta=lambda text: asyncio.sleep(0),
    )

    assert isinstance(turn, AssistantTurn)
    assert len(seen) == 2
    assert _image_url(seen[1]).startswith("data:image/png;base64,")
    assert _body(seen[1])["stream_options"] == {"include_usage": True}


async def test_cancelling_before_the_downgrade_sends_nothing_more(tmp_path: Path) -> None:
    """第一次请求被拒时若取消信号已置位，降级请求不能再发出（规格：取消后不再发新请求）。"""
    root, attachment = _image_setup(tmp_path)
    signal = asyncio.Event()
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        signal.set()
        return httpx.Response(415, json=_REJECTION)

    provider = OpenAICompatProvider(
        base_url=_BASE_URL,
        model="test-model",
        api_key=None,
        transport=httpx.MockTransport(handler),
        vision=True,
        read_attachment=_reader(root),
    )

    outcome = await provider.generate(
        [Message(role="user", content="看图", attachments=[attachment])], [], signal
    )

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_ABORTED"
    assert len(seen) == 1


async def test_a_transport_error_during_the_downgrade_is_a_result(tmp_path: Path) -> None:
    """降级请求本身传输失败时把失败交回调用方，不抛、不无限重试。"""
    root, attachment = _image_setup(tmp_path)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if len(seen) == 1:
            return httpx.Response(415, json=_REJECTION)
        raise httpx.ConnectError("boom", request=request)

    provider = OpenAICompatProvider(
        base_url=_BASE_URL,
        model="test-model",
        api_key=None,
        transport=httpx.MockTransport(handler),
        vision=True,
        read_attachment=_reader(root),
    )

    outcome = await provider.generate(
        [Message(role="user", content="看图", attachments=[attachment])], [], asyncio.Event()
    )

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_TRANSPORT"
    assert len(seen) == 2


async def test_stream_without_a_fallback_fails_visibly(tmp_path: Path) -> None:
    """流式路径没有副本时也把「模型不支持该图片格式」交回调用方。"""
    root, attachment = _image_setup(tmp_path, with_fallback=False)
    provider, seen = _vision_provider(root, lambda request: httpx.Response(415, json=_REJECTION))

    outcome = await provider.generate(
        [Message(role="user", content="看图", attachments=[attachment])],
        [],
        asyncio.Event(),
        on_delta=lambda text: asyncio.sleep(0),
    )

    assert isinstance(outcome, ProviderFailure)
    assert "模型不支持该图片格式" in outcome.detail
    assert "没有可用的降级副本" in outcome.detail
    assert len(seen) == 1


async def test_cancelling_before_a_stream_downgrade_sends_nothing_more(tmp_path: Path) -> None:
    root, attachment = _image_setup(tmp_path)
    signal = asyncio.Event()
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        signal.set()
        return httpx.Response(415, json=_REJECTION)

    provider = OpenAICompatProvider(
        base_url=_BASE_URL,
        model="test-model",
        api_key=None,
        transport=httpx.MockTransport(handler),
        vision=True,
        read_attachment=_reader(root),
    )

    outcome = await provider.generate(
        [Message(role="user", content="看图", attachments=[attachment])],
        [],
        signal,
        on_delta=lambda text: asyncio.sleep(0),
    )

    assert isinstance(outcome, ProviderFailure)
    assert outcome.code == "PROVIDER_ABORTED"
    assert len(seen) == 1
