"""`memory` 工具（MEM1 / MEM1b）：两个固定 scope 的读 / 检索 / 追加 / 替换。

边界不靠路径：`scope` 只映射项目与用户两个 `MEMORY.md`，工具不接受任意路径（ADR-0008 的同构）。
`read` 与 `search` 是只读；`append` / `replace` 是写：`read-only` 拒绝、`ask` 问人、计划模式拒绝。
"""

from __future__ import annotations

import hashlib
from typing import ClassVar, Literal

from pydantic import Field, model_validator

from mini_harness.memory import (
    INDEX_BUDGET,
    MEMORY_BUDGET,
    MEMORY_SEARCH_LIMIT,
    TOPIC_BUDGET,
    IndexDocument,
    MemoryDuplicate,
    MemoryIndexWriteFailed,
    MemoryNotIndexed,
    MemoryState,
    MemoryStore,
    MemoryTooLarge,
    MemoryTopicDeleteFailed,
)
from mini_harness.tools.fences import DispatchContext
from mini_harness.tools.registry import ToolArgs, ToolDefinition, ToolResult

EMPTY_DIGEST = hashlib.sha256(b"").hexdigest()
_TOPIC_PATTERN = r"^[a-z0-9][a-z0-9-]{0,47}$"

DESCRIPTION = (
    "读写跨会话记忆（两个 MEMORY.md；索引模式下另有 topics/）。action=read 先读；索引模式下 "
    "read(topic) 读单个 topic；search 按子串定位行（索引模式覆盖索引与该 scope 的全部 topic，"
    "结果以 index:行号 / topic:<slug>:行号 标注；只读，不替代 read）；append 追加；replace 把唯一"
    "出现的 old_string 换成 new_string。scope=project 写项目根，"
    "scope=user 写 ~/.mini-harness。只记跨会话仍有用的隐性规则、决策与踩过的坑：一行一条，"
    "不记临时状态、能从代码或仓库直接读出的事实、密钥。"
    "索引模式下注入块的 Memory dir 是 topic 目录，索引里的 topics/<slug>.md 相对它解析，"
    "可以用文件工具（read / bash）直接读；但文件工具的读不算先读——写 topic 前仍必须调用 "
    'memory(action="read", topic=…)。'
    "更新旧事实用 replace，不要重复 append（完全相同的追加会被 MEMORY_DUPLICATE 拒绝）。写之前必须 "
    "先 read（否则 WRITE_WITHOUT_READ），目标被外部改过会返回 STALE_EDIT、需要重新 read。"
    "索引模式下用 write(topic, title, summary, content) 新建或整体替换 topic，索引行会自动维护；"
    "替换已存在的 topic 前必须先 read(topic)。delete(topic) 删除 topic，同样要先 read(topic)。"
    "索引模式下不带 topic 的 append 会返回 MEMORY_NOT_INDEXED：新建用 write(topic)，修索引行用 "
    "replace(scope)。扁平模式每个文件上限 8192 字节；索引模式索引 4096 字节、单 topic 16384 字节，"
    "接近上限时先合并或拆分。"
)

_SEARCH_HINT = "\n（结果已截断，缩小 query）"


class MemoryArgs(ToolArgs):
    per_call_mutates: ClassVar[bool] = True

    action: Literal["read", "search", "append", "replace", "write", "delete"] = Field(
        description="read / search / append / replace / write / delete"
    )
    scope: Literal["project", "user"] = Field(description="project 或 user")
    topic: str | None = Field(
        default=None,
        pattern=_TOPIC_PATTERN,
        description="read / write / delete 的目标 topic 名（索引模式）；只接受小写 slug",
    )
    query: str | None = Field(default=None, description="search 的查询子串")
    content: str | None = Field(default=None, description="append 追加或 write 的 topic 正文")
    title: str | None = Field(default=None, description="write 的索引标题：非空单行")
    summary: str | None = Field(default=None, description="write 的索引摘要：单行，可省略")
    old_string: str | None = Field(default=None, description="replace 的目标片段")
    new_string: str | None = Field(default=None, description="replace 的替换正文，可为空串")

    def approval_detail(self) -> str:
        return f"{self.scope} MEMORY.md"

    def mutates(self) -> bool:
        return self.action not in {"read", "search"}

    @model_validator(mode="after")
    def _check_arguments(self) -> MemoryArgs:
        if self.topic is not None and self.action not in {
            "read",
            "write",
            "delete",
            "append",
            "replace",
        }:
            raise ValueError("topic 只用于 read / write / delete / append / replace")
        if self.action == "delete" and self.topic is None:
            raise ValueError("delete 需要 topic")
        if self.action == "search" and not (self.query and self.query.strip()):
            raise ValueError("search 需要非空 query")
        if self.action == "append" and not self.content:
            raise ValueError("append 需要非空 content")
        if self.action == "replace" and (self.old_string is None or self.new_string is None):
            raise ValueError("replace 需要 old_string 与 new_string")
        if self.action == "write":
            if self.title is None or not self.title.strip():
                raise ValueError("write 需要非空 title")
            if "\n" in self.title or "\r" in self.title:
                raise ValueError("title 必须是单行")
            if self.summary is not None and ("\n" in self.summary or "\r" in self.summary):
                raise ValueError("summary 必须是单行")
            if self.content is None:
                raise ValueError("write 需要 content")
        return self


def _clip_utf8(text: str, limit: int) -> str:
    """按 UTF-8 字节截断，不留下半个码点。"""
    encoded = text.encode("utf-8")
    if len(encoded) <= limit:
        return text
    return encoded[:limit].decode("utf-8", errors="ignore")


def _render_hits(hits: list[str], query: str) -> str:
    """把命中行拼成不超过 4096 字节的结果；放不下的部分截断并提示。"""
    if not hits:
        return f"未找到匹配：{query.strip()}"
    # 先把提示的字节留出来，保证最终输出不超过 4096 字节。
    limit = MEMORY_SEARCH_LIMIT - len(_SEARCH_HINT.encode("utf-8"))
    chunks: list[str] = []
    used = 0
    truncated = False
    for hit in hits:
        size = len(hit.encode("utf-8")) + 1
        if used + size > limit:
            truncated = True
            break
        chunks.append(hit)
        used += size
    if not chunks:
        return _clip_utf8(hits[0], limit) + _SEARCH_HINT
    body = "\n".join(chunks)
    return body + _SEARCH_HINT if truncated else body


def _search_body(content: str, query: str) -> str:
    needle = query.strip().casefold()
    return _render_hits(
        [
            f"{number}: {line}"
            for number, line in enumerate(content.splitlines(), 1)
            if needle in line.casefold()
        ],
        query,
    )


def _search_index(store: MemoryStore, scope: str, index: IndexDocument, query: str) -> str:
    """索引模式：先搜索引，再按 slug 顺序搜该 scope 的全部 topic（含未进索引的孤儿）。"""
    needle = query.strip().casefold()
    hits = [
        f"index:{number}: {line}"
        for number, line in enumerate(index.body.splitlines(), 1)
        if needle in line.casefold()
    ]
    for topic in store.list_topics(scope):
        current = store.read_topic(scope, topic.name)
        if current is None:
            continue
        content, _ = current
        hits.extend(
            f"topic:{topic.name}:{number}: {line}"
            for number, line in enumerate(content.splitlines(), 1)
            if needle in line.casefold()
        )
    return _render_hits(hits, query)


def _edit_body(
    content: str, args: MemoryArgs, display: str
) -> tuple[str | None, ToolResult | None]:
    """`append` / `replace` 的正文计算；scope 与 topic 共用同一套语义。"""
    if args.action == "append":
        assert args.content is not None
        needle = args.content.strip()
        if needle and f"\n{needle}\n" in f"\n{content}\n":
            return None, ToolResult(
                "MEMORY_DUPLICATE",
                f"{display} 已有相同内容，未重复写入；如需更新用 replace",
            )
        base = content
        if base and not base.endswith("\n"):
            base += "\n"
        updated = base + args.content
        if not updated.endswith("\n"):
            updated += "\n"
        return updated, None
    assert args.old_string is not None and args.new_string is not None
    occurrences = content.count(args.old_string)
    if occurrences == 0:
        return None, ToolResult("EDIT_TARGET_NOT_FOUND", f"{display} 里找不到 old_string")
    if occurrences > 1:
        return None, ToolResult(
            "EDIT_TARGET_AMBIGUOUS", f"old_string 在 {display} 里出现 {occurrences} 次"
        )
    return content.replace(args.old_string, args.new_string, 1), None


def _not_indexed(display: str, scope: str) -> ToolResult:
    return ToolResult(
        "MEMORY_NOT_INDEXED",
        f"{display} 还不是索引模式（缺 marker）；先运行 "
        f"minihns memory split --scope {scope} --dry-run 查看拆分计划",
    )


def _read_topic(store: MemoryStore, state: MemoryState, scope: str, topic: str) -> ToolResult:
    """按 topic 名读正文；键是 `scope:topic`，与索引的 `scope` 键互不干扰。"""
    display = store.display(scope)
    if store.index_document(scope) is None:
        return _not_indexed(display, scope)
    try:
        current = store.read_topic(scope, topic)
    except MemoryTooLarge:
        return ToolResult(
            "MEMORY_FULL", f"{display} 的 topic {topic!r} 超过 64 KiB，先手工清理再读"
        )
    if current is None:
        names = [item.name for item in store.list_topics(scope)]
        available = "、".join(names) if names else "（无）"
        return ToolResult("MEMORY_NOT_FOUND", f"{display} 没有 topic {topic!r}；可用：{available}")
    content, digest = current
    state.last_read[f"{scope}:{topic}"] = digest
    return ToolResult("OK", content if content else "（空 topic）")


def _write_topic(
    store: MemoryStore, state: MemoryState, scope: str, args: MemoryArgs
) -> ToolResult:
    """新建不要求先读；整体替换按 `<scope>:<topic>` 做 CAS。"""
    assert args.topic is not None and args.title is not None and args.content is not None
    display = store.display(scope)
    if store.index_document(scope) is None:
        return _not_indexed(display, scope)
    topic = args.topic
    key = f"{scope}:{topic}"
    try:
        current = store.read_topic(scope, topic)
    except MemoryTooLarge:
        return ToolResult(
            "MEMORY_FULL", f"{display} 的 topic {topic!r} 超过 64 KiB，先手工清理再写"
        )
    if current is not None:
        expected = state.last_read.get(key)
        if expected is None:
            return ToolResult(
                "WRITE_WITHOUT_READ",
                f'写 topic {topic} 之前先调用 memory(action="read", scope="{scope}", '
                f'topic="{topic}")',
            )
        if current[1] != expected:
            return ToolResult("STALE_EDIT", f"topic {topic} 已被外部改动，请重新 read 再写")
    try:
        written = store.write_topic(
            scope, name=topic, title=args.title, summary=args.summary, content=args.content
        )
    except MemoryNotIndexed:
        return _not_indexed(display, scope)
    except MemoryDuplicate as error:
        return ToolResult(
            "MEMORY_DUPLICATE",
            f"索引里已有同标题的条目：{error}；换一个标题，或先 read 再替换原 topic",
        )
    except MemoryTooLarge as error:
        return ToolResult("MEMORY_FULL", str(error))
    except MemoryIndexWriteFailed as error:
        return ToolResult(
            "TOOL_IO_FAILED",
            f"topic {topic} 已写，索引未更新（lint 会报孤儿）：{error}；"
            "可用 replace(scope) 修补索引行",
        )
    except OSError as error:
        return ToolResult("TOOL_IO_FAILED", f"写 topic {topic} 失败：{error}")
    state.last_read[key] = written.digest
    percent = min(100, written.topic_bytes * 100 // TOPIC_BUDGET)
    message = (
        f"已写入 topic {topic}：{written.topic_bytes}/{TOPIC_BUDGET} 字节（{percent}%）；"
        f"索引 {written.index_bytes}/{INDEX_BUDGET} 字节"
    )
    if percent >= 80:
        message += "。topic 接近上限，先拆分或删减条目"
    return ToolResult("OK", message)


def _delete_topic(
    store: MemoryStore, state: MemoryState, scope: str, args: MemoryArgs
) -> ToolResult:
    """删除同样按 `<scope>:<topic>` 做 CAS；失败顺序由 store 保证（索引 → 文件）。"""
    assert args.topic is not None
    display = store.display(scope)
    if store.index_document(scope) is None:
        return _not_indexed(display, scope)
    topic = args.topic
    key = f"{scope}:{topic}"
    try:
        current = store.read_topic(scope, topic)
    except MemoryTooLarge:
        return ToolResult(
            "MEMORY_FULL", f"{display} 的 topic {topic!r} 超过 64 KiB，先手工清理再删"
        )
    if current is None:
        names = [item.name for item in store.list_topics(scope)]
        available = "、".join(names) if names else "（无）"
        return ToolResult("MEMORY_NOT_FOUND", f"{display} 没有 topic {topic!r}；可用：{available}")
    expected = state.last_read.get(key)
    if expected is None:
        return ToolResult(
            "WRITE_WITHOUT_READ",
            f'删 topic {topic} 之前先调用 memory(action="read", scope="{scope}", topic="{topic}")',
        )
    if current[1] != expected:
        return ToolResult("STALE_EDIT", f"topic {topic} 已被外部改动，请重新 read 再删")
    try:
        store.delete_topic(scope, topic)
    except MemoryNotIndexed:
        return _not_indexed(display, scope)
    except MemoryTopicDeleteFailed as error:
        return ToolResult(
            "TOOL_IO_FAILED",
            f"索引已删，topic {topic} 未删（孤儿，可重试）：{error}",
        )
    except OSError as error:
        return ToolResult("TOOL_IO_FAILED", f"删索引行失败，topic {topic} 未动：{error}")
    state.last_read.pop(key, None)
    return ToolResult("OK", f"已删除 topic {topic}：索引行与文件都已移除")


def _edit_topic(store: MemoryStore, state: MemoryState, scope: str, args: MemoryArgs) -> ToolResult:
    """`append` / `replace` 的目标是 topic：键为 `<scope>:<topic>`，索引行不动。"""
    assert args.topic is not None
    display = store.display(scope)
    if store.index_document(scope) is None:
        return _not_indexed(display, scope)
    topic = args.topic
    key = f"{scope}:{topic}"
    expected = state.last_read.get(key)
    if expected is None:
        return ToolResult(
            "WRITE_WITHOUT_READ",
            f'写 topic {topic} 之前先调用 memory(action="read", scope="{scope}", topic="{topic}")',
        )
    try:
        current = store.read_topic(scope, topic)
    except MemoryTooLarge:
        return ToolResult(
            "MEMORY_FULL", f"{display} 的 topic {topic!r} 超过 64 KiB，先手工清理再写"
        )
    if current is None:
        names = [item.name for item in store.list_topics(scope)]
        available = "、".join(names) if names else "（无）"
        return ToolResult("MEMORY_NOT_FOUND", f"{display} 没有 topic {topic!r}；可用：{available}")
    content, digest = current
    if digest != expected:
        return ToolResult("STALE_EDIT", f"topic {topic} 已被外部改动，请重新 read 再写")
    updated, failure = _edit_body(content, args, f"{display} 的 topic {topic}")
    if failure is not None:
        return failure
    assert updated is not None
    try:
        new_digest = store.write_topic_body(scope, topic, updated)
    except MemoryTooLarge as error:
        return ToolResult("MEMORY_FULL", str(error))
    except OSError as error:
        return ToolResult("TOOL_IO_FAILED", f"写 topic {topic} 失败：{error}")
    state.last_read[key] = new_digest
    size = len(updated.encode("utf-8"))
    percent = min(100, size * 100 // TOPIC_BUDGET)
    message = f"已更新 topic {topic}：{size}/{TOPIC_BUDGET} 字节（{percent}%）"
    if percent >= 80:
        message += "。topic 接近上限，先拆分或删减条目"
    return ToolResult("OK", message)


async def _memory(args: MemoryArgs, context: DispatchContext) -> ToolResult:
    session = context.session
    if session is None or session.memory is None:
        return ToolResult("TOOL_IO_FAILED", "记忆存储不可用")
    store = session.memory
    state = session.memory_state
    scope = args.scope
    display = store.display(scope)

    if args.action == "read" and args.topic is not None:
        return _read_topic(store, state, scope, args.topic)

    if args.action == "search" and args.query is not None:
        index = store.index_document(scope)
        if index is not None:
            return ToolResult("OK", _search_index(store, scope, index, args.query))

    if args.action == "write":
        return _write_topic(store, state, scope, args)

    if args.action == "delete":
        return _delete_topic(store, state, scope, args)

    if args.action in {"append", "replace"} and args.topic is not None:
        return _edit_topic(store, state, scope, args)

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

    if args.action == "append" and args.topic is None and store.index_document(scope) is not None:
        return ToolResult(
            "MEMORY_NOT_INDEXED",
            f"{display} 是索引模式：不带 topic 的 append 会破坏索引；用 write(topic=…) "
            "新建 topic，或用 replace(scope=…) 修索引行",
        )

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

    updated, failure = _edit_body(content, args, display)
    if failure is not None:
        return failure
    assert updated is not None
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
