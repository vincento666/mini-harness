"""seam ⑤：思考强度的等级表与请求体注入（不跑网络）。"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx

from mini_harness.events.fold import Message
from mini_harness.loop.settings import REASONING_EFFORTS
from mini_harness.provider import effort
from mini_harness.provider.contract import ToolSpec
from mini_harness.provider.openai_compat import OpenAICompatProvider

_OK_BODY: dict[str, Any] = {
    "id": "chatcmpl-1",
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "done", "tool_calls": []},
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
}

_TOOL = ToolSpec(name="read", description="读一个文件", parameters={"type": "object"})


def test_the_vocabulary_matches_the_session_settings() -> None:
    """两处词表是同一份事实：改一处不改另一处，这条就红。"""
    assert effort.EFFORTS == REASONING_EFFORTS


def test_off_is_sent_as_none_only_where_the_endpoint_has_that_word() -> None:
    """`off` 在 DeepSeek / OpenRouter 上必须显式发 `none`；省略字段等于端点的默认档。"""
    assert effort.wire("deepseek", "deepseek-flash", "off") == {"reasoning_effort": "none"}
    assert effort.wire("openrouter", "qwen/qwen4-35b-a3b", "off") == {"reasoning_effort": "none"}
    assert effort.wire("openai", "gpt-5", "off") == {}  # 兼容端点没有关闭开关
    assert effort.wire("mock", None, "high") == {}


def test_a_level_the_model_does_not_offer_is_never_sent() -> None:
    """`qwen/qwen4-35b-a3b` 实测没有 `max`，`deepseek/deepseek-chat` 整个没有开关。"""
    assert effort.wire("openrouter", "qwen/qwen4-35b-a3b", "max") == {}
    assert effort.wire("openrouter", "deepseek/deepseek-chat", "high") == {}
    assert effort.support_for("openrouter", "deepseek/deepseek-chat").levels == ()


def test_resolve_degrades_and_reports_the_original_level() -> None:
    """不被支持就显式落到默认档，并把原档位带回来（不静默吞掉）；切模型同理。"""
    assert effort.resolve("openrouter", "qwen/qwen4-35b-a3b", "max", "high") == ("high", "max")
    assert effort.resolve("openrouter", "deepseek/deepseek-chat", "high", "high") == (None, "high")
    assert effort.resolve("deepseek", "deepseek-flash", "max", "high") == ("max", None)
    assert effort.resolve("openrouter", "deepseek/deepseek-v4.1-flash-1214", None, "low") == (
        "low",
        None,
    )
    assert effort.resolve("openrouter", "qwen/qwen4-35b-a3b", None, "max") == ("high", "max")
    assert effort.resolve("openai", "gpt-5", None, "max") == ("high", "max")


def _provider(
    *,
    handler: Callable[[httpx.Request], httpx.Response],
    provider_name: str,
    model: str = "test-model",
    level: str | None = "high",
) -> tuple[OpenAICompatProvider, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    provider = OpenAICompatProvider(
        base_url="http://127.0.0.1:9/v1",
        model=model,
        api_key="test-key",
        reasoning_effort=level,
        provider_name=provider_name,
        transport=httpx.MockTransport(record),
    )
    return provider, seen


def _body(request: httpx.Request) -> dict[str, Any]:
    return json.loads(request.content.decode("utf-8"))


async def test_the_request_body_carries_the_effort_and_omits_it_without_a_switch() -> None:
    """支持的档位写进请求体；模型没有开关时字段真的不发（不是静默忽略）。"""
    provider, seen = _provider(
        handler=lambda request: httpx.Response(200, json=_OK_BODY),
        provider_name="deepseek",
        level="max",
    )
    await provider.generate([Message(role="user", content="任务")], [_TOOL], asyncio.Event())
    assert _body(seen[0])["reasoning_effort"] == "max"

    silent, seen_silent = _provider(
        handler=lambda request: httpx.Response(200, json=_OK_BODY),
        provider_name="openrouter",
        model="deepseek/deepseek-chat",
        level="high",
    )
    await silent.generate([Message(role="user", content="任务")], [_TOOL], asyncio.Event())
    assert "reasoning_effort" not in _body(seen_silent[0])
