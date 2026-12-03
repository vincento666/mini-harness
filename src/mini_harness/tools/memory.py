"""`memory` 工具（薄化）：两个固定 scope 的 add / replace / remove。

边界不靠路径：`scope` 只映射项目与用户两个 `MEMORY.md`，工具不接受任意路径。
三个动作都是写：`read-only` 拒绝、`ask` 问人、计划模式拒绝。
"""

from __future__ import annotations

from typing import ClassVar, Literal

from pydantic import Field, model_validator

from mini_harness.components import MemoryStore
from mini_harness.memory import CHAR_LIMITS, MemoryTooLarge
from mini_harness.tools.fences import DispatchContext
from mini_harness.tools.registry import ToolArgs, ToolDefinition, ToolResult

DESCRIPTION = (
    "跨会话记忆：add 追加一条；replace 换唯一出现的 old_string；remove 删唯一出现的 old_string。"
    "scope=project 写项目根 MEMORY.md，user 写 ~/.mini-harness/MEMORY.md。"
    "只记跨会话仍有用的一行事实，不记临时状态与密钥。上限 project 2200 / user 1375 字符。"
)


class MemoryArgs(ToolArgs):
    per_call_mutates: ClassVar[bool] = True

    action: Literal["add", "replace", "remove"] = Field(description="add / replace / remove")
    scope: Literal["project", "user"] = Field(description="project 或 user")
    content: str | None = Field(default=None, description="add 的正文")
    old_string: str | None = Field(
        default=None, description="replace / remove 的目标片段，必须恰好出现一次"
    )
    new_string: str | None = Field(default=None, description="replace 的替换正文，可为空串")

    def approval_detail(self) -> str:
        return f"{self.scope} MEMORY.md"

    def mutates(self) -> bool:
        return True

    @model_validator(mode="after")
    def _check_arguments(self) -> MemoryArgs:
        if self.action == "add" and not (self.content and self.content.strip()):
            raise ValueError("add 需要非空 content")
        if self.action == "replace" and (self.old_string is None or self.new_string is None):
            raise ValueError("replace 需要 old_string 与 new_string")
        if self.action == "remove" and not self.old_string:
            raise ValueError("remove 需要非空 old_string")
        return self


def _replace_once(
    content: str, old_string: str, new_string: str, display: str
) -> tuple[str | None, ToolResult | None]:
    """唯一子串替换；0 次与多次都返回失败结果，不写盘。"""
    occurrences = content.count(old_string)
    if occurrences == 0:
        return None, ToolResult("EDIT_TARGET_NOT_FOUND", f"{display} 里找不到 old_string")
    if occurrences > 1:
        return None, ToolResult(
            "EDIT_TARGET_AMBIGUOUS", f"old_string 在 {display} 里出现 {occurrences} 次"
        )
    return content.replace(old_string, new_string, 1), None


def _write_result(scope: str, display: str, updated: str, verb: str) -> ToolResult:
    limit = CHAR_LIMITS[scope]
    size = len(updated)
    percent = min(100, size * 100 // limit)
    message = f"{verb} {display}：{size}/{limit} 字符（{percent}%）"
    if percent >= 80:
        message += "。接近上限，先 remove 旧条目"
    return ToolResult("OK", message)


def _write(
    store: MemoryStore, scope: str, updated: str, verb: str, *, enforce_budget: bool = True
) -> ToolResult:
    display = store.display(scope)
    try:
        store.write(scope, updated, enforce_budget=enforce_budget)
    except MemoryTooLarge:
        return ToolResult(
            "MEMORY_FULL",
            f"写入会让 {display} 超过 {CHAR_LIMITS[scope]} 字符，先 remove 旧条目再写",
        )
    except OSError as error:
        return ToolResult("TOOL_IO_FAILED", f"写 {display} 失败：{error}")
    return _write_result(scope, display, updated, verb)


async def _memory(args: MemoryArgs, context: DispatchContext) -> ToolResult:
    session = context.session
    if session is None:
        return ToolResult("TOOL_IO_FAILED", "记忆存储不可用")
    store = session.components.memory
    scope = args.scope
    display = store.display(scope)
    content = store.read(scope) or ""

    if args.action == "add":
        assert args.content is not None
        needle = args.content.strip()
        if needle and f"\n{needle}\n" in f"\n{content}\n":
            return ToolResult(
                "MEMORY_DUPLICATE", f"{display} 已有相同内容，未重复写入；如需更新用 replace"
            )
        base = content
        if base and not base.endswith("\n"):
            base += "\n"
        updated = base + args.content
        if not updated.endswith("\n"):
            updated += "\n"
        return _write(store, scope, updated, "已写入")

    assert args.old_string is not None
    replacement = "" if args.action == "remove" else (args.new_string or "")
    replaced, failure = _replace_once(content, args.old_string, replacement, display)
    if failure is not None:
        return failure
    assert replaced is not None
    return _write(
        store,
        scope,
        replaced,
        "已删除" if args.action == "remove" else "已更新",
        enforce_budget=args.action != "remove",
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
