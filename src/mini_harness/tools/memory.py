"""`memory` 工具（MEM1）：两个固定 scope 的读 / 追加 / 替换。

边界不靠路径：`scope` 只映射项目与用户两个 `MEMORY.md`，工具不接受任意路径（ADR-0008 的同构）。
写是 `mutates=True`：`read-only` 拒绝、`ask` 问人、计划模式拒绝。
"""

from __future__ import annotations

import hashlib
from typing import ClassVar, Literal

from pydantic import Field, model_validator

from mini_harness.memory import MEMORY_BUDGET, MemoryTooLarge
from mini_harness.tools.fences import DispatchContext
from mini_harness.tools.registry import ToolArgs, ToolDefinition, ToolResult

EMPTY_DIGEST = hashlib.sha256(b"").hexdigest()

DESCRIPTION = (
    "读写跨会话记忆（两个 MEMORY.md）。action=read 先读；append 追加一段；"
    "replace 把唯一出现的 old_string 换成 new_string。scope=project 写项目根，"
    "scope=user 写 ~/.mini-harness。写之前必须先 read（否则 WRITE_WITHOUT_READ），"
    "文件被外部改过会返回 STALE_EDIT、需要重新 read。每个文件上限 8192 字节，"
    "超了返回 MEMORY_FULL，先删旧条目再写。"
)


class MemoryArgs(ToolArgs):
    per_call_mutates: ClassVar[bool] = True

    action: Literal["read", "append", "replace"] = Field(description="read / append / replace")
    scope: Literal["project", "user"] = Field(description="project 或 user")
    content: str | None = Field(default=None, description="append 要追加的正文")
    old_string: str | None = Field(default=None, description="replace 的目标片段")
    new_string: str | None = Field(default=None, description="replace 的替换正文，可为空串")

    def approval_detail(self) -> str:
        return f"{self.scope} MEMORY.md"

    def mutates(self) -> bool:
        return self.action != "read"

    @model_validator(mode="after")
    def _check_arguments(self) -> MemoryArgs:
        if self.action == "append" and not self.content:
            raise ValueError("append 需要非空 content")
        if self.action == "replace" and (self.old_string is None or self.new_string is None):
            raise ValueError("replace 需要 old_string 与 new_string")
        return self


async def _memory(args: MemoryArgs, context: DispatchContext) -> ToolResult:
    session = context.session
    if session is None or session.memory is None:
        return ToolResult("TOOL_IO_FAILED", "记忆存储不可用")
    store = session.memory
    state = session.memory_state
    scope = args.scope
    display = store.display(scope)

    if args.action == "read":
        try:
            current = store.read(scope)
        except MemoryTooLarge:
            return ToolResult("MEMORY_FULL", f"{display} 超过 64 KiB，先手工清理再读")
        content, digest = current if current is not None else ("", EMPTY_DIGEST)
        state.last_read[scope] = digest
        return ToolResult("OK", content if content else "（空记忆）")

    expected = state.last_read.get(scope)
    if expected is None:
        return ToolResult("WRITE_WITHOUT_READ", f'写 {display} 之前先调用 memory(action="read")')
    try:
        current = store.read(scope)
    except MemoryTooLarge:
        return ToolResult("MEMORY_FULL", f"{display} 超过 64 KiB，先手工清理再写")
    content, digest = current if current is not None else ("", EMPTY_DIGEST)
    if digest != expected:
        return ToolResult("STALE_EDIT", f"{display} 已被外部改动，请重新 read 再写")

    if args.action == "append":
        assert args.content is not None
        base = content
        if base and not base.endswith("\n"):
            base += "\n"
        updated = base + args.content
        if not updated.endswith("\n"):
            updated += "\n"
    else:
        assert args.old_string is not None and args.new_string is not None
        occurrences = content.count(args.old_string)
        if occurrences == 0:
            return ToolResult("EDIT_TARGET_NOT_FOUND", f"{display} 里找不到 old_string")
        if occurrences > 1:
            return ToolResult(
                "EDIT_TARGET_AMBIGUOUS", f"old_string 在 {display} 里出现 {occurrences} 次"
            )
        updated = content.replace(args.old_string, args.new_string, 1)

    try:
        new_digest = store.write(scope, updated)
    except MemoryTooLarge:
        return ToolResult(
            "MEMORY_FULL",
            f"写入会让 {display} 超过 {MEMORY_BUDGET} 字节，先删旧条目再写",
        )
    except OSError as error:
        return ToolResult("TOOL_IO_FAILED", f"写 {display} 失败：{error}")
    state.last_read[scope] = new_digest
    return ToolResult(
        "OK",
        f"已更新 {display}：{len(updated.encode('utf-8'))}/{MEMORY_BUDGET} 字节",
    )


def memory_tool_definitions() -> list[ToolDefinition]:
    return [
        ToolDefinition(
            name="memory",
            description=DESCRIPTION,
            args_model=MemoryArgs,
            mutates=True,
            run=_memory,
        )
    ]
