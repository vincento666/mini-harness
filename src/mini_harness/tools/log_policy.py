"""日志写入前策略：一次工具调用的入参侧 / 结果侧 / 流式片段侧各自怎么收。

策略挂在 `ToolDefinition.log_policy` 上（模块在自己工具定义旁声明），内核只在写 durable
日志之前调用一次。缺省按 `mutates` 推导：未声明的写工具入参侧整体擦除（fail-closed，安全侧
失败）、结果侧原样；读工具原样。内核里不出现任何模块字段名。
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class LogWritePolicy:
    """一次工具调用的日志策略：三个侧面各自怎么收。

    `keep_arg_keys`：入参白名单，`None` = 全擦（空 dict）、`("*",)` = 原样、元组 = 只留这些键。
    `only_when_arg_keys`：条件，入参里出现任一键才收（空 = 无条件）。
    `arg_omit_keys`：永远删的键。
    `arg_summarize`：嵌套字段留子键，另加 `f"{field}_count"`（非 list 则该字段整段不落）。
    `result_json_item_keep`：结果侧 JSON 里的 `item` 只留这些键（`None` = 不碰结果侧）。
    `result_text_redact_prefix` / `result_text_redact_to`：纯文本侧只收敛以此前缀开头的
    （`{name}` 替换成工具名），其余（内核自产文案）原样。
    `approval_trace`：`approval/request` 的凭据留痕：`(来源, ((载荷键, 入参键), ...))`——
    入参里这些引用键都是字符串时才带 `source` 与拷贝（只带引用、不带正文）。
    """

    keep_arg_keys: tuple[str, ...] | None = None
    only_when_arg_keys: tuple[str, ...] = ()
    arg_omit_keys: tuple[str, ...] = ()
    arg_summarize: tuple[tuple[str, tuple[str, ...]], ...] = ()
    result_json_item_keep: tuple[str, ...] | None = None
    result_text_redact_prefix: str | None = None
    result_text_redact_to: str | None = None
    approval_trace: tuple[str, tuple[tuple[str, str], ...]] = ("", ())


PASSTHROUGH = LogWritePolicy(keep_arg_keys=("*",))
DEFAULT_WRITE = LogWritePolicy(keep_arg_keys=None)


def default_policy(mutates: bool) -> LogWritePolicy:
    """没声明的工具按 `mutates` 推导：写 → 入参侧全擦 / 结果侧原样；读 → 全原样。"""
    return DEFAULT_WRITE if mutates else PASSTHROUGH


def policy_for(definition: Any) -> LogWritePolicy:
    """一次调用的策略；未声明时按 `mutates` 推导缺省。"""
    if definition is None:
        return PASSTHROUGH
    return (
        definition.log_policy
        if definition.log_policy is not None
        else default_policy(definition.mutates)
    )


def _active(policy: LogWritePolicy, arguments: Any) -> dict[str, Any] | None:
    """这次调用的入参；条件不满足时返回 `None`（调用方按原样处理）。"""
    raw = arguments if isinstance(arguments, dict) else {}
    if policy.only_when_arg_keys and not any(key in raw for key in policy.only_when_arg_keys):
        return None
    return raw


def redact_arguments(policy: LogWritePolicy, arguments: Any) -> dict[str, Any]:
    """入参侧：`tool/call` / `approval/request` / `model/response.tool_calls` 的 `arguments`。"""
    raw = _active(policy, arguments)
    if raw is None:
        return dict(arguments) if isinstance(arguments, dict) else {}
    if policy.keep_arg_keys is None:
        out: dict[str, Any] = {}
    elif policy.keep_arg_keys == ("*",):
        out = dict(raw)
    else:
        out = {key: value for key, value in raw.items() if key in policy.keep_arg_keys}
    out = {key: value for key, value in out.items() if key not in policy.arg_omit_keys}
    for field_name, subkeys in policy.arg_summarize:
        out.pop(field_name, None)
        value = raw.get(field_name)
        if isinstance(value, list):
            out[f"{field_name}_count"] = len(value)
            out[field_name] = [
                {key: row[key] for key in subkeys if key in row}
                for row in value
                if isinstance(row, dict)
            ]
    return out


def redact_result(policy: LogWritePolicy, name: Any, arguments: Any, content: str) -> str:
    """结果侧：`tool/result.content`。非 JSON 只收敛指定前缀，JSON 只把 `item` 收成白名单键。"""
    if policy.result_json_item_keep is None and policy.result_text_redact_prefix is None:
        return content
    if _active(policy, arguments) is None or not content:
        return content
    try:
        payload = json.loads(content)
    except ValueError:
        prefix = policy.result_text_redact_prefix
        if prefix is None or not content.startswith(prefix.format(name=name)):
            return content
        return (policy.result_text_redact_to or content).format(name=name)
    if not isinstance(payload, dict):
        return content
    item = payload.get("item")
    if isinstance(item, dict) and policy.result_json_item_keep is not None:
        keep = policy.result_json_item_keep
        payload = {**payload, "item": {key: item[key] for key in keep if key in item}}
        return json.dumps(payload, ensure_ascii=False)
    return content


def redact_blocks(tool: Any, blocks: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """`model/response.blocks` / `model/attempt.partial_blocks` 里的工具调用同样过入参侧。"""
    out: list[dict[str, Any]] = []
    for block in blocks:
        if isinstance(block, dict) and block.get("type") == "tool-call":
            name = block.get("name")
            definition = (
                (tool.lookup(name) if tool is not None else None) if isinstance(name, str) else None
            )
            out.append(
                {
                    **block,
                    "arguments": redact_arguments(policy_for(definition), block.get("arguments")),
                }
            )
        else:
            out.append(block)
    return out


def approval_trace(policy: LogWritePolicy, arguments: Any) -> dict[str, Any]:
    """`approval/request` 的凭据留痕：声明的引用键都是字符串时，带上来源与这些引用。"""
    source, refs = policy.approval_trace
    raw = arguments if isinstance(arguments, dict) else {}
    values = [raw.get(arg_key) for _, arg_key in refs]
    if not refs or not all(isinstance(value, str) for value in values):
        return {}
    return {"source": source, **{key: value for (key, _), value in zip(refs, values, strict=True)}}


def redact_chunk(policy: LogWritePolicy, fragment: str) -> str:
    """流式片段侧：`tool-call-delta.fragment` 落 durable 之前过这里。

    片段是未解析的 JSON 文本，判不了键级白名单：原样档（`PASSTHROUGH`：读工具、内置写工具）
    照发，其余档位置空串。空片段照发（design D3：客户端据此知道该调用还活着），块边界仍
    原样落；参数正文只经 `model/response` 与 `tool/call` 的入参侧策略进入日志。
    """
    passthrough = (
        policy.keep_arg_keys == ("*",) and not policy.arg_omit_keys and not policy.arg_summarize
    )
    return fragment if passthrough else ""
