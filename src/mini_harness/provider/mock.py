"""mock Provider：由 JSON fixture 序列驱动。"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from mini_harness.events.fold import Message
from mini_harness.provider.contract import (
    AssistantTurn,
    DeltaSink,
    ProviderFailure,
    ReasoningSink,
    ToolDeltaSink,
    ToolSpec,
)


def _deltas_of(entry: dict[str, Any]) -> list[str] | None:
    """fixture 条目的可选 `deltas`：缺席是空列表；形状不对是 `None`（调用方塌成 schema 失败）。"""
    raw = entry.get("deltas", [])
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        return None
    return list(raw)


def _reasoning_deltas_of(entry: dict[str, Any]) -> list[str] | None:
    """fixture 条目的可选 `reasoning_deltas`；形状不对是 `None`。"""
    raw = entry.get("reasoning_deltas", [])
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        return None
    return list(raw)


def _tool_deltas_of(entry: dict[str, Any]) -> list[dict[str, Any]] | None:
    """fixture 条目的可选 `tool_deltas`：每项 `{index, arguments, id?, name?}`。

    `index` 必须落在该条 `tool_calls` 的范围内；`arguments` 必须是字符串（允许空串）。
    形状不对返回 `None`，调用方塌成 `PROVIDER_SCHEMA_INVALID` / `FIXTURE_INVALID`。
    """
    raw = entry.get("tool_deltas", [])
    if not isinstance(raw, list):
        return None
    calls = entry.get("tool_calls", [])
    if not isinstance(calls, list):
        return None
    parsed: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            return None
        index = item.get("index")
        if isinstance(index, bool) or not isinstance(index, int):
            return None
        if index < 0 or index >= len(calls):
            return None
        if not isinstance(item.get("arguments"), str):
            return None
        if "id" in item and not isinstance(item["id"], str):
            return None
        if "name" in item and not isinstance(item["name"], str):
            return None
        parsed.append(item)
    return parsed


class FixtureLoadFailure:
    """fixture 文件本身不合法：CLI 层映射成退出码 2。"""

    def __init__(self, path: Path, detail: str, code: str = "FIXTURE_INVALID") -> None:
        self.path = path
        self.detail = detail
        self.code = code


class FixtureProvider:
    """第 i 次 `generate` 返回 fixture 的第 i 条条目。"""

    def __init__(self, entries: list[dict[str, Any]]) -> None:
        self._entries = entries
        self._index = 0

    async def generate(
        self,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
        signal: asyncio.Event,
        on_delta: DeltaSink | None = None,
        on_reasoning: ReasoningSink | None = None,
        on_tool_delta: ToolDeltaSink | None = None,
    ) -> AssistantTurn | ProviderFailure:
        if self._index >= len(self._entries):
            return ProviderFailure(
                "PROVIDER_EXHAUSTED",
                f"fixture 只有 {len(self._entries)} 条条目，"
                f"第 {self._index + 1} 次调用没有回复可用",
            )
        raw = self._entries[self._index]
        self._index += 1
        deltas = _deltas_of(raw)
        reasoning_deltas = _reasoning_deltas_of(raw)
        tool_deltas = _tool_deltas_of(raw)
        if deltas is None or reasoning_deltas is None or tool_deltas is None:
            return ProviderFailure(
                "PROVIDER_SCHEMA_INVALID",
                "fixture 的 deltas / reasoning_deltas / tool_deltas 形状不合法",
            )
        try:
            turn = AssistantTurn.model_validate(raw)
        except ValidationError as exc:
            return ProviderFailure("PROVIDER_SCHEMA_INVALID", str(exc))
        if on_reasoning is not None:
            for index, text in enumerate(reasoning_deltas):
                if text:
                    await on_reasoning("", index, text)
        if on_tool_delta is not None:
            for item in tool_deltas:
                index = int(item["index"])
                call = turn.tool_calls[index]
                call_id = item.get("id", call.id)
                name = item.get("name", call.name)
                await on_tool_delta("", index, call_id, name, str(item["arguments"]))
        if on_delta is not None:
            for text in deltas:
                await on_delta(text)
        # 重试事实只能由真实适配器带回：fixture 是外部输入，它写 `attempts`
        # 不得凭空造出 `model/retry`（event-log delta：没有 429 与 5xx 的 run 不得有该记录）。
        return turn.model_copy(update={"attempts": []})


def load_fixture_provider(path: Path) -> FixtureProvider | FixtureLoadFailure:
    """读 fixture 文件：必须是 JSON 数组，且每条都符合 `AssistantTurn` 形状。"""
    try:
        parsed = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        return FixtureLoadFailure(path, f"{path}: {exc}")
    if not isinstance(parsed, list) or not all(isinstance(entry, dict) for entry in parsed):
        return FixtureLoadFailure(path, f"{path}: fixture 必须是 JSON 对象数组")
    entries = [dict(entry) for entry in parsed]
    for index, entry in enumerate(entries):
        try:
            AssistantTurn.model_validate(entry)
        except ValidationError as exc:
            return FixtureLoadFailure(
                path, f"{path}: 第 {index + 1} 条不符合 AssistantTurn 形状：{exc}"
            )
        if _deltas_of(entry) is None:
            return FixtureLoadFailure(path, f"{path}: 第 {index + 1} 条的 deltas 必须是字符串数组")
        if _reasoning_deltas_of(entry) is None:
            return FixtureLoadFailure(
                path, f"{path}: 第 {index + 1} 条的 reasoning_deltas 必须是字符串数组"
            )
        if _tool_deltas_of(entry) is None:
            return FixtureLoadFailure(
                path,
                f"{path}: 第 {index + 1} 条的 tool_deltas 形状不合法"
                "（每项须为对象，index 落在 tool_calls 范围内，arguments 为字符串）",
            )
    return FixtureProvider(entries)
