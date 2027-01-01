"""OpenAI 兼容 provider：把 `generate` 契约翻译成一次非流式 chat completions 请求。

**httpx 只允许出现在这个模块**（design D1）：其它模块 import httpx 就是把外部依赖漏进内核。
HTTP 层由构造入参注入，seam ⑤ 的判据因此不跑网络、不需要密钥。
重试事实（429 / 5xx）随结果回到步循环——provider 不写日志（不变量 A）。
"""

from __future__ import annotations

import asyncio
import base64
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, get_args
from urllib.parse import urlsplit

import httpx

from mini_harness.events.fold import Attachment, Message
from mini_harness.provider.contract import (
    AssistantTurn,
    Block,
    DeltaSink,
    ProviderAttempt,
    ProviderFailure,
    ReasoningBlock,
    ReasoningSink,
    TextBlock,
    ToolCall,
    ToolCallBlock,
    ToolDeltaSink,
    ToolSpec,
    Usage,
)
from mini_harness.provider.effort import EffortLevel
from mini_harness.provider.effort import wire as effort_wire

# 决策 15：模型请求的超时是实现常量 120 秒，`minihns run` 没有改变它的开关。
_TIMEOUT_S = 120.0

# 文本附件内联的两个上限（provider 规格）：单文件与单消息合计。
TEXT_INLINE_MAX_BYTES = 32 * 1024
TEXT_INLINE_TOTAL_MAX_BYTES = 64 * 1024

# 附件字节由调用方注入：provider 只认「按附件 id 读字节」的能力，不认存储布局
# （依赖方向上 provider 只允许 events 与 contracts）。返回 `None` = 读不到。
AttachmentReader = Callable[[str], bytes | None]

# 上下文超限在 OpenAI 兼容协议里的错误码；它加下面那张短语表塌成 `PROVIDER_CONTEXT_OVERFLOW`。
CONTEXT_OVERFLOW_ERROR_CODE = "context_length_exceeded"

# 各家兼容端点报「提示词装不进上下文」的措辞不一样：本机真端点给的是 `type:
# invalid_request_error` 加一句 `leaves no room to answer in the context`，没有 `error.code`
# （ADR-0022）。短语表由适配层维护——照 DSH「分类由适配器维护」的口径，猜正文的代价记在那里。
ContextOverflowPhrase = Literal[
    "leaves no room to answer",
    "maximum context length",
    "context length exceeded",
    "prompt is too long",
]

CONTEXT_OVERFLOW_PHRASES: frozenset[str] = frozenset(get_args(ContextOverflowPhrase))

# 失败结果里那句正文摘要的长度上限（design D4）：一次 502 的 HTML 不该把日志撑爆。
_DETAIL_MAX_CHARS = 200


# 未开视觉时的稳定占位行：同一附件在重放、换模型与 resume 后都得到同一行（provider 规格）。
VISION_OFF_TEMPLATE = "[附件 {name}（{mime}, {bytes} 字节）：当前模型未开启视觉，未发送]"
UNREADABLE_TEMPLATE = "[附件 {name}（{mime}, {bytes} 字节）：附件字节不可读，未发送]"
TEXT_TOO_LARGE_TEMPLATE = "[附件 {name}：文本过大，未内联]"
TEXT_BLOCK_TEMPLATE = "--- 附件 {name} ---\n{text}\n---"


def _placeholder(template: str, attachment: Attachment) -> str:
    return template.format(name=attachment.name, mime=attachment.mime, bytes=attachment.bytes)


def _is_image(mime: str) -> bool:
    return mime.startswith("image/")


def _read_bytes(read_attachment: AttachmentReader | None, attachment_id: str) -> bytes | None:
    """没有注入读取能力与读不到是同一件事：都按「附件字节不可读」出占位行。"""
    return None if read_attachment is None else read_attachment(attachment_id)


def _image_source(attachment: Attachment, fallback_ids: frozenset[str]) -> tuple[str, str]:
    """这一轮该发哪个字节：在降级集合里且带副本时用副本，否则用原图。"""
    if (
        attachment.id in fallback_ids
        and attachment.fallback_id is not None
        and attachment.fallback_mime is not None
    ):
        return attachment.fallback_id, attachment.fallback_mime
    return attachment.id, attachment.mime


def _data_url(
    attachment_id: str,
    mime: str,
    *,
    read_attachment: AttachmentReader | None,
    cache: dict[tuple[str, str], str],
) -> str | None:
    """data URL 只构造一次：缓存键是内容寻址的附件 id 加 mime，历史重发直接复用。

    字节仍每轮按内容寻址读一次（读不到只换占位原因，不让整轮失败）；日志里永远只有定位符。
    """
    key = (attachment_id, mime)
    cached = cache.get(key)
    if cached is not None:
        return cached
    data = _read_bytes(read_attachment, attachment_id)
    if data is None:
        return None
    encoded = base64.b64encode(data).decode("ascii")
    url = f"data:{mime};base64,{encoded}"
    cache[key] = url
    return url


def _user_content(
    message: Message,
    *,
    vision: bool,
    read_attachment: AttachmentReader | None,
    fallback_ids: frozenset[str],
    cache: dict[tuple[str, str], str],
) -> str | list[dict[str, Any]]:
    """一条带附件的 user 消息的 `content`：开启视觉且是图片时是 parts 数组，否则是字符串。"""
    text_parts: list[str] = []
    if message.content:
        text_parts.append(message.content)
    images: list[dict[str, Any]] = []
    inline_budget = TEXT_INLINE_TOTAL_MAX_BYTES
    for attachment in message.attachments:
        if _is_image(attachment.mime):
            if not vision:
                text_parts.append(_placeholder(VISION_OFF_TEMPLATE, attachment))
                continue
            attachment_id, mime = _image_source(attachment, fallback_ids)
            url = _data_url(attachment_id, mime, read_attachment=read_attachment, cache=cache)
            if url is None:
                text_parts.append(_placeholder(UNREADABLE_TEMPLATE, attachment))
                continue
            images.append({"type": "image_url", "image_url": {"url": url}})
            continue
        data = _read_bytes(read_attachment, attachment.id)
        if data is None:
            text_parts.append(_placeholder(UNREADABLE_TEMPLATE, attachment))
            continue
        if attachment.bytes > TEXT_INLINE_MAX_BYTES or attachment.bytes > inline_budget:
            text_parts.append(_placeholder(TEXT_TOO_LARGE_TEMPLATE, attachment))
            continue
        try:
            decoded = data.decode("utf-8")
        except UnicodeDecodeError:
            text_parts.append(_placeholder(UNREADABLE_TEMPLATE, attachment))
            continue
        inline_budget -= len(data)
        text_parts.append(TEXT_BLOCK_TEMPLATE.format(name=attachment.name, text=decoded))
    text = "\n\n".join(text_parts)
    if not images:
        return text
    parts: list[dict[str, Any]] = []
    if text:
        parts.append({"type": "text", "text": text})
    parts.extend(images)
    return parts


def _wire_messages(
    messages: Sequence[Message],
    *,
    vision: bool = False,
    read_attachment: AttachmentReader | None = None,
    fallback_ids: frozenset[str] = frozenset(),
    cache: dict[tuple[str, str], str] | None = None,
) -> list[dict[str, Any]]:
    """内核的消息形状 → chat completions 的消息形状（`arguments` 在协议里是 JSON 字符串）。

    assistant 有 blocks 时按块回传：reasoning 进 `reasoning_content`，text 进 content，
    tool-call 仍走 OpenAI 的 tool_calls 形状；旧消息没有 blocks 时保持原行为。
    带附件的 user 消息由 `_user_content` 决定是字符串还是 content parts。
    """
    urls: dict[tuple[str, str], str] = {} if cache is None else cache
    wire: list[dict[str, Any]] = []
    for message in messages:
        reasoning = ""
        tool_calls = message.tool_calls
        content: str | list[dict[str, Any]] = message.content
        if message.blocks:
            reasoning = "".join(
                str(block.get("text", ""))
                for block in message.blocks
                if block.get("type") == "reasoning"
            )
            content = "\n".join(
                str(block.get("text", ""))
                for block in message.blocks
                if block.get("type") == "text"
            )
            tool_calls = [
                {
                    "id": block.get("id", ""),
                    "name": block.get("name", ""),
                    "arguments": block.get("arguments", {}),
                }
                for block in message.blocks
                if block.get("type") == "tool-call"
            ]
        if message.attachments and message.role == "user" and not message.blocks:
            content = _user_content(
                message,
                vision=vision,
                read_attachment=read_attachment,
                fallback_ids=fallback_ids,
                cache=urls,
            )
        entry: dict[str, Any] = {"role": message.role, "content": content}
        if reasoning:
            entry["reasoning_content"] = reasoning
        if message.tool_call_id is not None:
            entry["tool_call_id"] = message.tool_call_id
        if tool_calls:
            entry["tool_calls"] = [
                {
                    "id": str(call.get("id", "")),
                    "type": "function",
                    "function": {
                        "name": str(call.get("name", "")),
                        "arguments": json.dumps(call.get("arguments", {}), ensure_ascii=False),
                    },
                }
                for call in tool_calls
            ]
        wire.append(entry)
    return wire


def _wire_tools(tools: Sequence[ToolSpec]) -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            },
        }
        for tool in tools
    ]


def _retryable(status: int) -> bool:
    """429 与 5xx 可重试一次；其余 4xx（含 401）不是重试的理由。"""
    return status == 429 or status >= 500


def validate_base_url(value: str) -> str | None:
    """`--base-url` 的形状检查：返回 `None` 表示可用，否则返回一句说明哪里不对。

    放在本模块而不是 CLI 里：httpx 只允许出现在这里（design D1）。形状不合法的 URL
    在 httpx 构造请求时抛 `ValueError` / `httpx.InvalidURL`，后者不是 `httpx.HTTPError`
    的子类——先在这里挡住，CLI 才能把它当参数错误（退出码 2）处理。
    """
    try:
        parts = urlsplit(value)
    except ValueError as error:
        return f"--base-url {value!r} 不是合法 URL：{error}"
    if parts.scheme not in ("http", "https"):
        return f"--base-url {value!r} 必须以 http:// 或 https:// 开头"
    if parts.hostname is None:
        return f"--base-url {value!r} 没有主机名"
    return None


MODELS_TIMEOUT_SECONDS = 5.0


@dataclass(frozen=True)
class ModelList:
    """端点 `/models` 回的真实模型名（去重、保序）。"""

    models: tuple[str, ...]


@dataclass(frozen=True)
class ModelListFailure:
    """拉列表失败：`detail` 只写原因，MUST NOT 带密钥或完整响应体。"""

    detail: str


async def fetch_models(
    *, base_url: str, api_key: str, proxy: str | None
) -> ModelList | ModelListFailure:
    """用端点自己的 `/models` 拉可用模型；失败是结果不是异常（不变量 B）。

    `trust_env=False`：环境变量里的 `HTTP_PROXY` 对 harness 始终无效，出口只认显式代理。
    """
    headers = {"Authorization": f"Bearer {api_key}"}
    try:
        async with httpx.AsyncClient(
            timeout=MODELS_TIMEOUT_SECONDS, proxy=proxy, trust_env=False
        ) as client:
            response = await client.get(f"{base_url}/models", headers=headers)
    except httpx.HTTPError as error:
        return ModelListFailure(f"模型列表拉取失败：{type(error).__name__}")
    if response.status_code != 200:
        return ModelListFailure(f"模型列表拉取失败：HTTP {response.status_code}")
    try:
        payload: Any = response.json()
    except ValueError:
        return ModelListFailure("模型列表拉取失败：响应不是 JSON")
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list):
        return ModelListFailure("模型列表拉取失败：响应缺少 data 数组")
    names = tuple(
        dict.fromkeys(
            item["id"]
            for item in data
            if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"] != ""
        )
    )
    if not names:
        return ModelListFailure("模型列表拉取失败：端点没有返回任何模型")
    return ModelList(names)


def validate_proxy(value: str) -> str | None:
    """`--proxy` 的形状检查：返回 `None` 表示可用，否则返回一句说明哪里不对。

    两段：先用 `urlsplit` 给出人能读的原因（`socks5://` 这类要指名道姓），再真的构造一次
    transport 把 httpx 自己的判据跑一遍——`AsyncHTTPTransport` 是惰性的，不会连任何东西，
    但构造时就会把坏 URL 抛出来。在这里挡住，CLI 才能把它当参数错误（退出码 2）处理。
    """
    try:
        parts = urlsplit(value)
    except ValueError as error:
        return f"--proxy {value!r} 不是合法 URL：{error}"
    if parts.scheme not in ("http", "https"):
        return f"--proxy {value!r} 必须以 http:// 或 https:// 开头（不支持 socks）"
    if parts.hostname is None:
        return f"--proxy {value!r} 没有主机名"
    try:
        httpx.AsyncHTTPTransport(proxy=value)
    except (ValueError, TypeError, httpx.InvalidURL) as error:
        return f"--proxy {value!r} 不是可用的代理地址：{error}"
    return None


async def _post(
    client: httpx.AsyncClient,
    base_url: str,
    body: dict[str, Any],
    headers: dict[str, str],
    attempts: Sequence[ProviderAttempt],
) -> httpx.Response | ProviderFailure:
    try:
        return await client.post(f"{base_url}/chat/completions", json=body, headers=headers)
    except httpx.TimeoutException:
        return ProviderFailure(
            code="PROVIDER_TIMEOUT", detail=f"{base_url} 超时", attempts=attempts
        )
    except httpx.HTTPError as error:
        return ProviderFailure(code="PROVIDER_TRANSPORT", detail=str(error), attempts=attempts)
    except (httpx.InvalidURL, ValueError) as error:
        # URL 构造阶段的失败：不在 httpx.HTTPError 那一族里，不捕就是未捕获异常（不变量 B）。
        return ProviderFailure(code="PROVIDER_TRANSPORT", detail=str(error), attempts=attempts)


def _schema_failure(detail: str, attempts: Sequence[ProviderAttempt]) -> ProviderFailure:
    return ProviderFailure(code="PROVIDER_SCHEMA_INVALID", detail=detail, attempts=attempts)


def _error_sentence(payload: Any) -> str:
    """响应 JSON 里错误对象的那句话：`error.message`，或 `error` 本身就是字符串。"""
    if not isinstance(payload, dict):
        return ""
    error = payload.get("error")
    if isinstance(error, dict):
        message = error.get("message")
        return message if isinstance(message, str) else ""
    return error if isinstance(error, str) else ""


def _failure_detail(response: httpx.Response) -> str:
    """design D4：`HTTP <状态码>：<有界摘要>`。单行（换行压成空格）、整条至多 200 字符；
    取不到错误对象那句话就取正文本身，正文为空时只有状态码。"""
    try:
        payload: Any = response.json()
    except ValueError:
        payload = None
    prefix = f"HTTP {response.status_code}"
    summary = " ".join((_error_sentence(payload) or response.text).split())
    if not summary:
        return prefix
    return f"{prefix}：{summary[: _DETAIL_MAX_CHARS - len(prefix) - 1]}"


# provider 明确拒绝图片时的措辞：415 一律算，400 还要正文里有这些线索之一。
# `stream_options` 的 400 回退在流式路径里排在降级之后，所以这里把它排除掉，别把
# 「不认这个参数」误判成「不认这个图片格式」。
_IMAGE_REJECTION_PHRASES = (
    "unsupported image",
    "invalid image",
    "image too large",
    "image format",
    "image type",
    "image_url",
)

UNSUPPORTED_IMAGE_DETAIL = "模型不支持该图片格式"


def _rejection_sentence(response: httpx.Response) -> str:
    try:
        payload: Any = response.json()
    except ValueError:
        payload = None
    return " ".join((_error_sentence(payload) or response.text).split()).lower()


def _rejects_image(response: httpx.Response) -> bool:
    """这次失败是不是「模型不接受这个图片 mime」：415，或带图片线索的 400。"""
    if response.status_code == 415:
        return True
    if response.status_code != 400:
        return False
    sentence = _rejection_sentence(response)
    if "stream" in sentence and "option" in sentence:
        return False
    return "unsupported" in sentence or any(
        phrase in sentence for phrase in _IMAGE_REJECTION_PHRASES
    )


def _unsupported_image_failure(
    response: httpx.Response,
    *,
    degraded: bool,
    attempts: Sequence[ProviderAttempt],
) -> ProviderFailure:
    """模型始终不接受图片：说得出来、看得出来，不静默删图。

    有副本时 `degraded` 为真（已经换过副本仍被拒）；没有副本时明说没有兜底。
    """
    suffix = "（已自动降级一次仍失败）" if degraded else "（没有可用的降级副本）"
    return ProviderFailure(
        code="PROVIDER_HTTP_STATUS",
        detail=f"{UNSUPPORTED_IMAGE_DETAIL}{suffix}：{_failure_detail(response)}",
        attempts=attempts,
    )


def _reports_context_overflow(response: httpx.Response) -> bool:
    """design D8 与 D3：错误对象的 `code` 命中，或 `message` 命中短语表里的某一条。

    短语表大小写不敏感、整句里找子串；不解析消息里的 token 数、也不按状态码猜。
    读不出 body、错误对象不是对象、`message` 不是字符串，都当不是。
    """
    try:
        payload = response.json()
    except ValueError:
        return False
    if not isinstance(payload, dict):
        return False
    error = payload.get("error")
    if not isinstance(error, dict):
        return False
    if error.get("code") == CONTEXT_OVERFLOW_ERROR_CODE:
        return True
    message = error.get("message")
    if not isinstance(message, str):
        return False
    lowered = message.lower()
    return any(phrase in lowered for phrase in CONTEXT_OVERFLOW_PHRASES)


def _parse_response(
    response: httpx.Response, attempts: Sequence[ProviderAttempt]
) -> AssistantTurn | ProviderFailure:
    try:
        payload = response.json()
    except ValueError:
        return _schema_failure("响应体不是合法 JSON", attempts)
    if not isinstance(payload, dict):
        return _schema_failure("响应体不是对象", attempts)

    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        return _schema_failure("响应缺少 choices", attempts)
    first = choices[0]
    message = first.get("message")
    if not isinstance(message, dict):
        return _schema_failure("choices[0] 缺少 message", attempts)
    finish_reason = first.get("finish_reason")
    if not isinstance(finish_reason, str):
        return _schema_failure("响应缺少 finish_reason", attempts)

    raw_calls = message.get("tool_calls") or []
    if not isinstance(raw_calls, list):
        return _schema_failure("message.tool_calls 不是数组", attempts)
    tool_calls: list[ToolCall] = []
    for raw in raw_calls:
        if not isinstance(raw, dict):
            return _schema_failure("tool_calls 里有一条不是对象", attempts)
        function = raw.get("function")
        if not isinstance(function, dict):
            return _schema_failure("tool_calls 里有一条缺少 function", attempts)
        arguments = function.get("arguments", "{}")
        if isinstance(arguments, str):
            try:
                parsed = json.loads(arguments)
            except json.JSONDecodeError:
                return _schema_failure("tool_calls 的 arguments 不是合法 JSON", attempts)
        else:
            parsed = arguments
        if not isinstance(parsed, dict):
            return _schema_failure("tool_calls 的 arguments 不是对象", attempts)
        tool_calls.append(
            ToolCall(
                id=str(raw.get("id", "")),
                name=str(function.get("name", "")),
                arguments=parsed,
            )
        )

    usage = payload.get("usage")
    usage = usage if isinstance(usage, dict) else {}
    content = str(message.get("content") or "")
    reasoning = message.get("reasoning_content") or message.get("reasoning")
    blocks: list[Block] = []
    if isinstance(reasoning, str) and reasoning:
        blocks.append(ReasoningBlock(text=reasoning))
    if content:
        blocks.append(TextBlock(text=content))
    blocks.extend(
        ToolCallBlock(id=call.id, name=call.name, arguments=call.arguments) for call in tool_calls
    )
    return AssistantTurn(
        finish_reason=finish_reason,
        content=content,
        tool_calls=tool_calls,
        blocks=blocks,
        usage=_usage_from(usage),
        attempts=list(attempts),
    )


def _usage_from(raw: object) -> Usage:
    """把 provider 的 usage 摊成「未缓存输入 / 缓存读 / 缓存写 / 输出 / 思考」。

    DeepSeek 报 `prompt_cache_hit_tokens` + `prompt_cache_miss_tokens`；
    OpenAI 把命中放在 `prompt_tokens_details.cached_tokens`；两者都没有时按未缓存处理。
    `reasoning_tokens` 是 output 的子集（`completion_tokens_details` 或顶层），缺失按 0。
    """
    usage = raw if isinstance(raw, dict) else {}
    prompt = int(usage.get("prompt_tokens", 0) or 0)
    output = int(usage.get("completion_tokens", 0) or 0)
    details = usage.get("prompt_tokens_details")
    cached = 0
    if isinstance(details, dict):
        cached = int(details.get("cached_tokens", 0) or 0)
    hit = int(usage.get("prompt_cache_hit_tokens", 0) or 0)
    miss = int(usage.get("prompt_cache_miss_tokens", 0) or 0)
    cache_read = hit or cached
    input_tokens = miss if miss else max(prompt - cache_read, 0)
    out_details = usage.get("completion_tokens_details")
    out_details = out_details if isinstance(out_details, dict) else {}
    reasoning = usage.get("reasoning_tokens", out_details.get("reasoning_tokens", 0))
    raw_cost = usage.get("cost")
    cost_usd = float(raw_cost) if isinstance(raw_cost, (int, float)) else None
    return Usage(
        input_tokens=input_tokens,
        cache_read_tokens=cache_read,
        output_tokens=output,
        reasoning_tokens=int(reasoning or 0),
        cost_usd=cost_usd,
    )


def _status_failure(
    response: httpx.Response, attempts: Sequence[ProviderAttempt]
) -> ProviderFailure | None:
    """HTTP 错误状态 → 失败结果；2xx 返回 `None`。"""
    if response.status_code < 400:
        return None
    # 塌成溢出只发生在不可重试的 4xx：429 与 5xx 说的是服务端那一刻接不住，
    # 它们的正文里恰好出现短语表里的话时仍走 `PROVIDER_HTTP_STATUS`（ADR-0023）。
    if not _retryable(response.status_code) and _reports_context_overflow(response):
        return ProviderFailure(
            code="PROVIDER_CONTEXT_OVERFLOW",
            detail=_failure_detail(response),
            attempts=attempts,
        )
    return ProviderFailure(
        code="PROVIDER_HTTP_STATUS",
        detail=_failure_detail(response),
        attempts=attempts,
    )


def _stream_tool_calls(
    parts: dict[int, dict[str, str]], attempts: Sequence[ProviderAttempt]
) -> list[ToolCall] | ProviderFailure:
    """把按 index 聚合的流式片段拼成完整调用；参数片段只拼装，不交给正文 sink。"""
    calls: list[ToolCall] = []
    for index in sorted(parts):
        part = parts[index]
        arguments = part["arguments"] or "{}"
        try:
            parsed = json.loads(arguments)
        except json.JSONDecodeError:
            return _schema_failure("流式 tool_calls 的 arguments 不是合法 JSON", attempts)
        if not isinstance(parsed, dict):
            return _schema_failure("流式 tool_calls 的 arguments 不是对象", attempts)
        calls.append(ToolCall(id=part["id"], name=part["name"], arguments=parsed))
    return calls


# 密钥来源：固定值（启动期解析一次），或一个每次请求都调用的解析函数（F4 热换 key）。
ApiKeySource = Callable[[], str | None]


class OpenAICompatProvider:
    """模型层的第二个实现：与 mock 同一个 `generate` 契约，步循环不得因 provider 而改变。"""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str | ApiKeySource | None,
        reasoning_effort: EffortLevel | None = "high",
        provider_name: str = "openai",
        transport: httpx.AsyncBaseTransport | None = None,
        proxy: str | None = None,
        timeout_s: float = _TIMEOUT_S,
        vision: bool = False,
        read_attachment: AttachmentReader | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._api_key = api_key
        self._reasoning_effort = reasoning_effort
        self._provider_name = provider_name
        # 强度按 provider 形态落到请求体：不支持的档位在这里就是空字典（一个字段都不发）。
        self._effort_body = effort_wire(provider_name, model, reasoning_effort)
        self._transport = transport
        # 显式代理只吃一个 URL（design D1）：不做环境解析，所以 `NO_PROXY=[::1]` 那个坑不会回来。
        # 给了 `transport`（测试注入）就以它为准，代理不参与。
        self._proxy = proxy
        self._timeout_s = timeout_s
        # 该轮的视觉能力与「按 id 读附件字节」的能力：决定图片进 parts 还是占位行（provider 规格）。
        self._vision = vision
        self._read_attachment = read_attachment
        # data URL 会话内只编码一次：键是内容寻址的 (附件 id, mime)。
        self._data_urls: dict[tuple[str, str], str] = {}
        # 已经被模型拒绝过原格式的附件 id：后续轮次第一次请求就用降级副本。
        self._degraded: set[str] = set()

    def _body(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        fallback_ids: frozenset[str],
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self._model,
            "messages": _wire_messages(
                messages,
                vision=self._vision,
                read_attachment=self._read_attachment,
                fallback_ids=fallback_ids,
                cache=self._data_urls,
            ),
            "tools": _wire_tools(tools),
            # 决策 23：显式要求允许一轮多个调用，不指望模型的心情。
            "parallel_tool_calls": True,
        }
        if self._effort_body:
            body.update(self._effort_body)
        if "openrouter.ai" in self._base_url:
            # OpenRouter 只在显式请求时回 `usage.cost`；这是可对账的 provider 账单口径。
            body["usage"] = {"include": True}
        return body

    def _bodies(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> tuple[dict[str, Any], Callable[[], dict[str, Any]] | None, frozenset[str], bool]:
        """本次调用的请求体：初始体、降级体的惰性构造器、降级涉及哪些 id、有没有图片。

        初始体已经对「上一轮被拒过的附件」用副本；降级体把所有带副本的附件都换成副本，
        供同一次调用内在 415 / 400-unsupported 之后重发一次。降级体只在真被拒时才构造：
        没被拒时连副本的 base64 都不该做。
        """
        images = [
            attachment
            for message in messages
            if message.role == "user"
            for attachment in message.attachments
            if _is_image(attachment.mime)
        ]
        available = frozenset(
            attachment.id
            for attachment in images
            if attachment.fallback_id is not None and attachment.fallback_mime is not None
        )
        if not self._vision:
            return self._body(messages, tools, frozenset()), None, available, bool(images)
        initial = available & self._degraded
        remaining = available - initial
        body = self._body(messages, tools, initial)
        fallback = (lambda: self._body(messages, tools, available)) if remaining else None
        return body, fallback, available, bool(images)

    def _authorization(self) -> str | None:
        """每次请求现取密钥（F4）：已建会话也热换 key，解析结果不在实例里缓存。

        传进来的是 `str` 时就是启动期的固定值；传 `ApiKeySource` 时每条请求重新解析，
        解析不到就不带 `Authorization`（端点会回 401，而不是拿旧值冒充新值）。
        """
        key = self._api_key
        if callable(key):
            key = key()
        return f"Bearer {key}" if key else None

    def with_model(self, model: str) -> OpenAICompatProvider:
        """同一个端点的另一个模型名：地址、密钥、代理与超时都随父，只换请求体里的 `model`。

        模型在构造期固定（`_model` 只在这里与 `__init__` 赋值），所以「换模型」必须换实例：
        原地改 `_model` 会串父会话与兄弟成员。密钥值、`proxy`、`transport` 逐个透传，
        **不重读环境变量**——克隆的是活着的那个实例，不是装配期的那份配置。
        """
        return OpenAICompatProvider(
            base_url=self._base_url,
            model=model,
            api_key=self._api_key,
            reasoning_effort=self._reasoning_effort,
            provider_name=self._provider_name,
            transport=self._transport,
            proxy=self._proxy,
            timeout_s=self._timeout_s,
            vision=self._vision,
            read_attachment=self._read_attachment,
        )

    async def generate(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        signal: asyncio.Event,
        on_delta: DeltaSink | None = None,
        on_reasoning: ReasoningSink | None = None,
        on_tool_delta: ToolDeltaSink | None = None,
    ) -> AssistantTurn | ProviderFailure:
        if signal.is_set():
            return ProviderFailure(code="PROVIDER_ABORTED", detail="取消信号已置位，未发出请求")

        headers: dict[str, str] = {}
        authorization = self._authorization()
        if authorization is not None:
            headers["authorization"] = authorization
        body, fallback_factory, image_ids, has_images = self._bodies(messages, tools)
        already_degraded = fallback_factory is None and bool(image_ids & self._degraded)
        attempts: list[ProviderAttempt] = []

        # trust_env=False：不继承 HTTP_PROXY / NO_PROXY / netrc。
        # 本机实测 `NO_PROXY=localhost,127.0.0.1,::1,[::1]` 会让 httpx 在构造客户端时抛
        # `InvalidURL: Invalid port: ':1]'`——它不是 `httpx.HTTPError` 的子类，会绕过下面
        # 的失败捕获、直接打断进程（违反不变量 B）。见 ADR-0006 的简化清单。
        # 代理只从显式参数来；transport 每次现建——`AsyncClient.aclose()` 会把它一起关掉，
        # 复用会撞「transport is closed」（design D2）。
        transport = self._transport
        if transport is None and self._proxy is not None:
            transport = httpx.AsyncHTTPTransport(proxy=self._proxy)
        async with httpx.AsyncClient(
            transport=transport, timeout=self._timeout_s, trust_env=False
        ) as client:
            if on_delta is not None or on_reasoning is not None or on_tool_delta is not None:
                return await self._stream_generate(
                    client,
                    body,
                    headers,
                    attempts,
                    signal,
                    on_delta,
                    on_reasoning,
                    on_tool_delta,
                    fallback_body=fallback_factory,
                    degrade_ids=image_ids,
                    already_degraded=already_degraded,
                    image_present=has_images,
                )
            first = await _post(client, self._base_url, body, headers, attempts)
            if isinstance(first, ProviderFailure):
                return first
            response = first
            active = body
            if has_images and fallback_factory is not None and _rejects_image(response):
                # 模型不认这个图片格式：同一次调用内换副本重发一次，不占重试额度。
                if signal.is_set():
                    return ProviderFailure(
                        code="PROVIDER_ABORTED",
                        detail="取消信号已置位，降级请求未发出",
                        attempts=attempts,
                    )
                self._degraded.update(image_ids)
                active = fallback_factory()
                downgraded = await _post(client, self._base_url, active, headers, attempts)
                if isinstance(downgraded, ProviderFailure):
                    return downgraded
                if _rejects_image(downgraded):
                    return _unsupported_image_failure(downgraded, degraded=True, attempts=attempts)
                response = downgraded
                already_degraded = True
            elif has_images and _rejects_image(response):
                return _unsupported_image_failure(
                    response, degraded=already_degraded, attempts=attempts
                )
            if _retryable(response.status_code):
                attempts.append(ProviderAttempt(attempt=1, status=response.status_code))
                if signal.is_set():
                    # 规格：取消信号已置位时不得再发出新的请求——重试也是一次新的请求。
                    return ProviderFailure(
                        code="PROVIDER_ABORTED",
                        detail="取消信号已置位，重试未发出",
                        attempts=attempts,
                    )
                second = await _post(client, self._base_url, active, headers, attempts)
                if isinstance(second, ProviderFailure):
                    return second
                response = second
                if _retryable(response.status_code):
                    return ProviderFailure(
                        code="PROVIDER_HTTP_STATUS",
                        detail=_failure_detail(response),
                        attempts=attempts,
                    )

        if response.status_code >= 400:
            failure = _status_failure(response, attempts)
            assert failure is not None
            return failure
        return _parse_response(response, attempts)

    async def _stream_generate(
        self,
        client: httpx.AsyncClient,
        body: dict[str, Any],
        headers: dict[str, str],
        attempts: list[ProviderAttempt],
        signal: asyncio.Event,
        on_delta: DeltaSink | None,
        on_reasoning: ReasoningSink | None = None,
        on_tool_delta: ToolDeltaSink | None = None,
        *,
        include_usage: bool = True,
        fallback_body: Callable[[], dict[str, Any]] | None = None,
        degrade_ids: frozenset[str] = frozenset(),
        already_degraded: bool = False,
        image_present: bool = False,
    ) -> AssistantTurn | ProviderFailure:
        """流式正文：增量只交给 sink；最终 `AssistantTurn.content` 是拼接结果。

        图片被拒（415 / 400-unsupported）时先换降级副本重发一次，再考虑 `stream_options`
        的回退——两者的 400 措辞可能撞车，顺序写死在这里（`_rejects_image` 也会排除
        `stream_options` 那一类）。
        """
        stream_body = {**body, "stream": True}
        if include_usage:
            stream_body["stream_options"] = {"include_usage": True}
        try:
            async with client.stream(
                "POST", f"{self._base_url}/chat/completions", json=stream_body, headers=headers
            ) as response:
                if response.status_code >= 400:
                    await response.aread()
                    if image_present and _rejects_image(response):
                        if fallback_body is None:
                            return _unsupported_image_failure(
                                response, degraded=already_degraded, attempts=attempts
                            )
                        if signal.is_set():
                            return ProviderFailure(
                                code="PROVIDER_ABORTED",
                                detail="取消信号已置位，降级请求未发出",
                                attempts=attempts,
                            )
                        self._degraded.update(degrade_ids)
                        return await self._stream_generate(
                            client,
                            fallback_body(),
                            headers,
                            attempts,
                            signal,
                            on_delta,
                            on_reasoning,
                            on_tool_delta,
                            include_usage=include_usage,
                            already_degraded=True,
                            image_present=image_present,
                        )
                if response.status_code == 400 and include_usage:
                    # 兼容端点可能不认 `stream_options`：丢掉它再试一次；这不是 provider 重试，
                    # 不写 `model/retry`，也不改变 usage 可缺的语义。
                    if signal.is_set():
                        return ProviderFailure(
                            code="PROVIDER_ABORTED",
                            detail="流式回退前取消信号已置位",
                            attempts=attempts,
                        )
                    return await self._stream_generate(
                        client,
                        body,
                        headers,
                        attempts,
                        signal,
                        on_delta,
                        on_reasoning,
                        on_tool_delta,
                        include_usage=False,
                        fallback_body=fallback_body,
                        degrade_ids=degrade_ids,
                        already_degraded=already_degraded,
                        image_present=image_present,
                    )
                if response.status_code >= 400:
                    if _retryable(response.status_code) and not attempts:
                        if signal.is_set():
                            return ProviderFailure(
                                code="PROVIDER_ABORTED",
                                detail="取消信号已置位，重试未发出",
                                attempts=attempts,
                            )
                        return await self._stream_generate(
                            client,
                            body,
                            headers,
                            [*attempts, ProviderAttempt(attempt=1, status=response.status_code)],
                            signal,
                            on_delta,
                            on_reasoning,
                            on_tool_delta,
                            include_usage=include_usage,
                            fallback_body=fallback_body,
                            degrade_ids=degrade_ids,
                            already_degraded=already_degraded,
                            image_present=image_present,
                        )
                    failure = _status_failure(response, attempts)
                    assert failure is not None
                    return failure

                content: list[str] = []
                reasoning_parts: list[str] = []
                reasoning_index = 0
                finish_reason: str | None = None
                usage = Usage()
                tool_call_parts: dict[int, dict[str, str]] = {}
                saw_done = False
                async for line in response.aiter_lines():
                    if signal.is_set():
                        return ProviderFailure(
                            code="PROVIDER_ABORTED",
                            detail="流式读取期间取消",
                            attempts=attempts,
                        )
                    if not line.startswith("data:"):
                        continue
                    data = line[len("data:") :].strip()
                    if data == "[DONE]":
                        saw_done = True
                        break
                    try:
                        payload = json.loads(data)
                    except json.JSONDecodeError:
                        return _schema_failure("流式 data 不是合法 JSON", attempts)
                    if not isinstance(payload, dict):
                        return _schema_failure("流式 data 不是对象", attempts)
                    raw_usage = payload.get("usage")
                    if isinstance(raw_usage, dict):
                        usage = _usage_from(raw_usage)
                    choices = payload.get("choices")
                    if not isinstance(choices, list) or not choices:
                        continue
                    first = choices[0]
                    if not isinstance(first, dict):
                        return _schema_failure("流式 choices[0] 不是对象", attempts)
                    delta = first.get("delta")
                    if isinstance(delta, dict):
                        # DeepSeek 系发 `reasoning_content`，OpenRouter 归一发 `reasoning`；
                        # 非流式路径两种都收，流式按同一口径取，免得换个端点就丢思考。
                        reasoning = delta.get("reasoning_content") or delta.get("reasoning")
                        if isinstance(reasoning, str) and reasoning:
                            reasoning_parts.append(reasoning)
                            if on_reasoning is not None:
                                await on_reasoning("", reasoning_index, reasoning)
                                reasoning_index += 1
                        text = delta.get("content")
                        if isinstance(text, str) and text:
                            content.append(text)
                            if on_delta is not None:
                                await on_delta(text)
                        raw_calls = delta.get("tool_calls")
                        if isinstance(raw_calls, list):
                            for raw_call in raw_calls:
                                if not isinstance(raw_call, dict):
                                    return _schema_failure(
                                        "流式 tool_calls 里有一条不是对象", attempts
                                    )
                                index = raw_call.get("index")
                                if not isinstance(index, int):
                                    return _schema_failure("流式 tool_calls 缺少 index", attempts)
                                part = tool_call_parts.setdefault(
                                    index, {"id": "", "name": "", "arguments": ""}
                                )
                                fragment = ""
                                raw_id = raw_call.get("id")
                                if isinstance(raw_id, str):
                                    part["id"] = raw_id
                                function = raw_call.get("function")
                                if isinstance(function, dict):
                                    name = function.get("name")
                                    if isinstance(name, str):
                                        part["name"] = name
                                    arguments = function.get("arguments")
                                    if isinstance(arguments, str):
                                        part["arguments"] += arguments
                                        fragment = arguments
                                if on_tool_delta is not None:
                                    # 每个 wire 条目回调一次：空参数、缺参数也发。
                                    await on_tool_delta(
                                        "", index, part["id"], part["name"], fragment
                                    )
                    raw_finish = first.get("finish_reason")
                    if isinstance(raw_finish, str):
                        finish_reason = raw_finish
        except httpx.TimeoutException:
            return ProviderFailure(
                code="PROVIDER_TIMEOUT", detail=f"{self._base_url} 超时", attempts=attempts
            )
        except httpx.HTTPError as error:
            return ProviderFailure(code="PROVIDER_TRANSPORT", detail=str(error), attempts=attempts)
        if not saw_done:
            return ProviderFailure(
                code="PROVIDER_TRANSPORT",
                detail="流在 [DONE] 之前结束",
                attempts=attempts,
            )
        if finish_reason is None:
            return _schema_failure("流式响应没有 finish_reason", attempts)
        tool_calls = _stream_tool_calls(tool_call_parts, attempts)
        if isinstance(tool_calls, ProviderFailure):
            return tool_calls
        blocks: list[Block] = []
        if reasoning_parts:
            blocks.append(ReasoningBlock(text="".join(reasoning_parts)))
        if content:
            blocks.append(TextBlock(text="".join(content)))
        blocks.extend(
            ToolCallBlock(id=call.id, name=call.name, arguments=call.arguments)
            for call in tool_calls
        )
        return AssistantTurn(
            finish_reason=finish_reason,
            blocks=blocks,
            usage=usage,
            attempts=list(attempts),
        )
