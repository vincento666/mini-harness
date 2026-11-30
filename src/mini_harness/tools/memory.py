"""`memory` 工具（MEM1 / MEM1b）：两个固定 scope 的读 / 检索 / 追加 / 替换。

边界不靠路径：`scope` 只映射项目与用户两个 `MEMORY.md`，工具不接受任意路径（ADR-0008 的同构）。
`read` 与 `search` 是只读；`append` / `replace` 是写：`read-only` 拒绝、`ask` 问人、计划模式拒绝。
"""

from __future__ import annotations

import hashlib
from typing import ClassVar, Literal

from pydantic import Field, model_validator

from mini_harness.memory import MEMORY_BUDGET, MEMORY_SEARCH_LIMIT, MemoryTooLarge
from mini_harness.tools.fences import DispatchContext
from mini_harness.tools.registry import ToolArgs, ToolDefinition, ToolResult

EMPTY_DIGEST = hashlib.sha256(b"").hexdigest()

DESCRIPTION = (
    "读写跨会话记忆（两个 MEMORY.md）。action=read 先读；search 按子串定位行（只读，不替代 read）；"
    "append 追加；replace 把唯一出现的 old_string 换成 new_string。scope=project 写项目根，"
    "scope=user 写 ~/.mini-harness。只记跨会话仍有用的隐性规则、决策与踩过的坑：一行一条，"
    "不记临时状态、能从代码或仓库直接读出的事实、密钥。更新旧事实用 replace，不要重复 append"
    "（完全相同的追加会被 MEMORY_DUPLICATE 拒绝）。写之前必须先 read（否则 WRITE_WITHOUT_READ），"
    "文件被外部改过会返回 STALE_EDIT、需要重新 read。"
    "每个文件上限 8192 字节，接近上限时先合并或删除旧条目。"
)

_SEARCH_HINT = "\n（结果已截断，缩小 query）"


class MemoryArgs(ToolArgs):
    per_call_mutates: ClassVar[bool] = True

    action: Literal["read", "search", "append", "replace"] = Field(
        description="read / search / append / replace"
    )
    scope: Literal["project", "user"] = Field(description="project 或 user")
    query: str | None = Field(default=None, description="search 的查询子串")
    content: str | None = Field(default=None, description="append 要追加的正文")
    old_string: str | None = Field(default=None, description="replace 的目标片段")
    new_string: str | None = Field(default=None, description="replace 的替换正文，可为空串")

    def approval_detail(self) -> str:
        return f"{self.scope} MEMORY.md"

    def mutates(self) -> bool:
        return self.action not in {"read", "search"}

    @model_validator(mode="after")
    def _check_arguments(self) -> MemoryArgs:
        if self.action == "search" and not (self.query and self.query.strip()):
            raise ValueError("search 需要非空 query")
        if self.action == "append" and not self.content:
            raise ValueError("append 需要非空 content")
        if self.action == "replace" and (self.old_string is None or self.new_string is None):
            raise ValueError("replace 需要 old_string 与 new_string")
        return self


def _clip_utf8(text: str, limit: int) -> str:
    """按 UTF-8 字节截断，不留下半个码点。"""
    encoded = text.encode("utf-8")
    if len(encoded) <= limit:
        return text
    return encoded[:limit].decode("utf-8", errors="ignore")


def _search_body(content: str, query: str) -> str:
    needle = query.strip().casefold()
    hits = [
        (number, line)
        for number, line in enumerate(content.splitlines(), 1)
        if needle in line.casefold()
    ]
    if not hits:
        return f"未找到匹配：{query.strip()}"
    # 先把提示的字节留出来，保证最终输出不超过 4096 字节。
    limit = MEMORY_SEARCH_LIMIT - len(_SEARCH_HINT.encode("utf-8"))
    chunks: list[str] = []
    used = 0
    truncated = False
    for number, line in hits:
        piece = f"{number}: {line}"
        size = len(piece.encode("utf-8")) + 1
        if used + size > limit:
            truncated = True
            break
        chunks.append(piece)
        used += size
    if not chunks:
        first = f"{hits[0][0]}: {hits[0][1]}"
        return _clip_utf8(first, limit) + _SEARCH_HINT
    body = "\n".join(chunks)
    return body + _SEARCH_HINT if truncated else body


async def _memory(args: MemoryArgs, context: DispatchContext) -> ToolResult:
    session = context.session
    if session is None or session.memory is None:
        return ToolResult("TOOL_IO_FAILED", "记忆存储不可用")
    store = session.memory
    state = session.memory_state
    scope = args.scope
    display = store.display(scope)

    if args.action in {"read", "search"}:
        try:
            current = store.read(scope)
        except MemoryTooLarge:
            return ToolResult(
                "MEMORY_FULL",
                f"{display} 超过 64 KiB，先手工清理再{'检索' if args.action == 'search' else '读'}",
            )
        content, digest = current if current is not None else ("", EMPTY_DIGEST)
        if args.action == "search":
            assert args.query is not None
            return ToolResult("OK", _search_body(content, args.query))
        state.last_read[scope] = digest
        body = content if content else "（空记忆）"
        size = len(content.encode("utf-8"))
        if size > MEMORY_BUDGET:
            body += (
                f"\n\n（提示：{size} 字节已超过每轮注入预算 {MEMORY_BUDGET} 字节；"
                f"注入只含前 {MEMORY_BUDGET} 字节，可用 search 定位。）"
            )
        return ToolResult("OK", body)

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
        needle = args.content.strip()
        if needle and f"\n{needle}\n" in f"\n{content}\n":
            return ToolResult(
                "MEMORY_DUPLICATE",
                f"{display} 已有相同内容，未重复写入；如需更新用 replace",
            )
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
    size = len(updated.encode("utf-8"))
    percent = min(100, size * 100 // MEMORY_BUDGET)
    message = f"已更新 {display}：{size}/{MEMORY_BUDGET} 字节（{percent}%）"
    if percent >= 80:
        message += "。接近上限，先用 replace 合并或删除旧条目再 append"
    return ToolResult("OK", message)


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
