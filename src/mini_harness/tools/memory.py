"""`memory` 工具（薄化）：两个固定 scope 的 add / replace / remove / consolidate。

边界不靠路径：`scope` 只映射项目与用户两个 `MEMORY.md`，工具不接受任意路径。
四个动作都是写：`read-only` 拒绝、`ask` 问人、计划模式拒绝。
`consolidate` 额外要求每条操作引用当前会话日志里真实出现过且唯一的原文摘录。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, Literal

from pydantic import BaseModel, Field, model_validator

from mini_harness.components import MemoryStore
from mini_harness.events import EventRecord, LogReadFailure, read_events
from mini_harness.goals import message_source_of
from mini_harness.memory import (
    CHAR_LIMITS,
    TOPIC_BYTE_LIMIT,
    MemoryTooLarge,
    atomic_write_text,
    is_index_mode,
)
from mini_harness.tools.fences import DispatchContext
from mini_harness.tools.log_policy import PASSTHROUGH
from mini_harness.tools.registry import ToolArgs, ToolDefinition, ToolResult

if TYPE_CHECKING:
    from mini_harness.loop.turn_loop import SessionEnv

DESCRIPTION = (
    "跨会话记忆：add 追加一条；replace 换唯一出现的 old_string；remove 删唯一出现的 old_string；"
    "consolidate 一次提交 1-32 项整理，整批原子。"
    "consolidate 的每一项都要带 evidence（当前会话里用户消息或工具结果的原文摘录，"
    "至少 12 个码点且只出现一次）与 reason；摘录不成立时整批拒绝。"
    "scope=project 写项目根 MEMORY.md，user 写 ~/.mini-harness/MEMORY.md。"
    "首行是 <!-- mini-memory-index v1 --> 时进入索引模式：用 memory_write_topic 写 topic、用 "
    "delete_topic 维护索引，按注入的 Memory dir: 用文件工具读 topic，topic 正文不进上下文；此时 "
    "add / replace / remove / consolidate 不可用。"
    "只记跨会话仍有用的一行事实，不记临时状态与密钥。仅在用户明确要求记住，或确定是跨会话仍需的"
    "事实且当下没有更合适落点时写；一次会话只写必要的条目，不要每轮追加。用户说「记住…」时立即写入。"
    "上限 project 2200 / user 1375 字符。"
)

WRITE_TOPIC_DESCRIPTION = (
    "向索引模式记忆写一个 topic 文件并维护索引行：scope / topic / title / summary / content "
    "五个参数全必填。要求 MEMORY.md 首行是 <!-- mini-memory-index v1 -->，否则返回 "
    "MEMORY_INDEX_MODE。同 slug 原位替换索引行；topic 上限 16 KiB。"
)

#: 证据摘录的最短长度（去掉首尾空白后的 Unicode 码点数）。
MIN_EVIDENCE_CHARS = 12
#: 一次巩固最多提交的操作数。
MAX_OPERATIONS = 32

#: 索引行：整行匹配，避免把散文里的链接当成索引。
INDEX_LINE = re.compile(
    r"^- \[[^\[\]\(\)\n]{1,60}\]\(topics/([a-z0-9][a-z0-9-]{0,47})\.md\) — [^\n]{1,120}$"
)
TOPIC_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")

FLAT_MODE_DETAIL = (
    "当前是 flat 模式；先加 <!-- mini-memory-index v1 --> 首行，再用 memory_write_topic / "
    "delete_topic"
)
INDEX_MODE_DETAIL = "当前是索引模式；用 memory_write_topic / delete_topic 改索引与 topic"


class ConsolidationOperation(BaseModel):
    """巩固批次里的一项：动作、正文与依据。"""

    action: Literal["add", "replace", "remove"]
    content: str | None = None
    old_string: str | None = None
    new_string: str | None = None
    evidence: str
    reason: str

    @model_validator(mode="after")
    def _check_fields(self) -> ConsolidationOperation:
        if not self.reason.strip():
            raise ValueError("每项巩固都需要非空 reason")
        if self.action == "add" and not (self.content and self.content.strip()):
            raise ValueError("add 需要非空 content")
        if self.action == "replace" and (self.old_string is None or self.new_string is None):
            raise ValueError("replace 需要 old_string 与 new_string")
        if self.action == "remove" and not self.old_string:
            raise ValueError("remove 需要非空 old_string")
        return self


class MemoryArgs(ToolArgs):
    per_call_mutates: ClassVar[bool] = True

    action: Literal["add", "replace", "remove", "consolidate", "delete_topic"] = Field(
        description="add / replace / remove / consolidate / delete_topic"
    )
    scope: Literal["project", "user"] = Field(description="project 或 user")
    content: str | None = Field(default=None, description="add 的正文")
    old_string: str | None = Field(
        default=None, description="replace / remove 的目标片段，必须恰好出现一次"
    )
    new_string: str | None = Field(default=None, description="replace 的替换正文，可为空串")
    operations: list[ConsolidationOperation] | None = Field(
        default=None, description="consolidate 的 1-32 项操作"
    )
    topic: str | None = Field(default=None, description="delete_topic 的 slug")

    def approval_detail(self) -> str:
        if self.action == "consolidate":
            return f"consolidate {self.scope} MEMORY.md（{len(self.operations or [])} 项）"
        if self.action == "delete_topic":
            return f"{self.action} {self.scope} topics/{self.topic}.md"
        return f"{self.scope} MEMORY.md"

    def mutates(self) -> bool:
        return True

    @model_validator(mode="after")
    def _check_arguments(self) -> MemoryArgs:
        if self.action == "delete_topic":
            if self.topic is None or TOPIC_SLUG.fullmatch(self.topic) is None:
                raise ValueError("topic 必须是 ^[a-z0-9][a-z0-9-]{0,47}$")
            if any(
                value is not None
                for value in (self.content, self.old_string, self.new_string, self.operations)
            ):
                raise ValueError("delete_topic 只接受 topic")
            return self
        if self.topic is not None:
            raise ValueError("逐条动作不能给 topic")
        if self.action == "consolidate":
            if self.operations is None or not 1 <= len(self.operations) <= MAX_OPERATIONS:
                raise ValueError(f"consolidate 需要 1-{MAX_OPERATIONS} 项 operations")
            if (
                self.content is not None
                or self.old_string is not None
                or self.new_string is not None
            ):
                raise ValueError("consolidate 不能同时给 content / old_string / new_string")
            return self
        if self.operations is not None:
            raise ValueError("逐条动作不能给 operations")
        if self.action == "add" and not (self.content and self.content.strip()):
            raise ValueError("add 需要非空 content")
        if self.action == "replace" and (self.old_string is None or self.new_string is None):
            raise ValueError("replace 需要 old_string 与 new_string")
        if self.action == "remove" and not self.old_string:
            raise ValueError("remove 需要非空 old_string")
        return self


class WriteTopicArgs(ToolArgs):
    """topic 写入的窄契约：五个字段全必填，schema 的 `required` 会显式列出它们。"""

    scope: Literal["project", "user"] = Field(description="project 或 user")
    topic: str = Field(description="topic 的 slug，^[a-z0-9][a-z0-9-]{0,47}$")
    title: str = Field(description="索引标题：非空、单行、≤60 字符、不含 []()")
    summary: str = Field(description="索引一句话：非空、单行、≤120 字符")
    content: str = Field(description="topic 正文：非空、≤16 KiB")

    def approval_detail(self) -> str:
        return f"write_topic {self.scope} topics/{self.topic}.md"

    @model_validator(mode="after")
    def _check_arguments(self) -> WriteTopicArgs:
        if TOPIC_SLUG.fullmatch(self.topic) is None:
            raise ValueError("topic 必须是 ^[a-z0-9][a-z0-9-]{0,47}$")
        if not self._valid_title(self.title):
            raise ValueError("title 必须非空、单行、≤60 字符且不含 []()")
        if not self._valid_summary(self.summary):
            raise ValueError("summary 必须非空、单行且 ≤120 字符")
        if not self.content.strip():
            raise ValueError("content 必须非空")
        return self

    @staticmethod
    def _valid_title(value: str) -> bool:
        return (
            bool(value.strip())
            and "\n" not in value
            and len(value) <= 60
            and not any(char in value for char in "[]()")
        )

    @staticmethod
    def _valid_summary(value: str) -> bool:
        return bool(value.strip()) and "\n" not in value and len(value) <= 120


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


def _remove_once(
    content: str, old_string: str, display: str
) -> tuple[str | None, ToolResult | None]:
    """唯一子串删除；0 次与多次都返回失败结果，整行时顺带清掉行尾换行。"""
    occurrences = content.count(old_string)
    if occurrences == 0:
        return None, ToolResult("EDIT_TARGET_NOT_FOUND", f"{display} 里找不到 old_string")
    if occurrences > 1:
        return None, ToolResult(
            "EDIT_TARGET_AMBIGUOUS", f"old_string 在 {display} 里出现 {occurrences} 次"
        )
    return _removed(content, old_string), None


def _removed(content: str, old_string: str) -> str:
    """删除唯一子串；目标是整行时连同行尾换行一起删，避免留下空行。"""
    index = content.find(old_string)
    end = index + len(old_string)
    whole_line = (index == 0 or content[index - 1] == "\n") and (
        end == len(content) or content[end] == "\n"
    )
    if whole_line and end < len(content):
        end += 1
    return content[:index] + content[end:]


def _appended(content: str, addition: str) -> str:
    """逐条 add 与批量 add 共用的追加语义：保证首尾各一个换行。"""
    base = content
    if base and not base.endswith("\n"):
        base += "\n"
    updated = base + addition
    if not updated.endswith("\n"):
        updated += "\n"
    return updated


def _is_duplicate(content: str, needle: str) -> bool:
    """与逐条 add 相同的重复判据：已作为完整行或完整块存在。"""
    return bool(needle) and f"\n{needle}\n" in f"\n{content}\n"


def _evidence_texts(records: list[EventRecord]) -> list[str]:
    """证据池只含人类消息与工具结果的正文；模型自己的回复不能自证。

    `source.kind` 不是 `user` 的 `user/message` 也不算证据（C-07）：`agent`（队友消息）
    与 `goal`（目标轮次注入）都不是「人说过的话」。缺 `source` 的旧日志仍按人读。
    """
    texts: list[str] = []
    for record in records:
        if record.type == "user/message":
            if str(message_source_of(record.payload)["kind"]) != "user":
                continue
        elif record.type != "tool/result":
            continue
        content = record.payload.get("content")
        if isinstance(content, str):
            texts.append(content)
    return texts


def _evidence_failure(index: int, evidence: str, texts: list[str]) -> str | None:
    """一条证据的确定性校验；通过返回 None，失败返回带 1-based 序号的详情。"""
    needle = evidence.strip()
    if len(needle) < MIN_EVIDENCE_CHARS:
        return f"第 {index} 项：evidence 去掉首尾空白后不足 {MIN_EVIDENCE_CHARS} 个码点"
    occurrences = sum(text.count(needle) for text in texts)
    if occurrences == 0:
        return f"第 {index} 项：evidence 在当前会话日志里出现 0 次"
    if occurrences > 1:
        return f"第 {index} 项：evidence 在当前会话日志里出现 {occurrences} 次，需唯一"
    return None


def _apply_operations(
    content: str, operations: list[ConsolidationOperation]
) -> tuple[str | None, str | None]:
    """在内存副本上按顺序套用；任一失败返回带序号的详情，不碰磁盘。"""
    current = content
    for index, operation in enumerate(operations, start=1):
        if operation.action == "add":
            assert operation.content is not None
            needle = operation.content.strip()
            if _is_duplicate(current, needle):
                return None, f"第 {index} 项：记忆里已有相同内容"
            current = _appended(current, operation.content)
            continue
        assert operation.old_string is not None
        occurrences = current.count(operation.old_string)
        if occurrences == 0:
            return None, f"第 {index} 项：old_string 在记忆里找不到"
        if occurrences > 1:
            return None, f"第 {index} 项：old_string 在记忆里出现 {occurrences} 次"
        if operation.action == "remove":
            current = _removed(current, operation.old_string)
        else:
            current = current.replace(operation.old_string, operation.new_string or "", 1)
    return current, None


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _append_audit(path: Path, record: dict[str, Any]) -> None:
    """O_APPEND + fsync：审计只追加、不轮转；失败由调用方映射成 `TOOL_IO_FAILED`。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False) + "\n"
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.write(descriptor, line.encode("utf-8"))
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _write_result(scope: str, display: str, updated: str, verb: str) -> ToolResult:
    limit = CHAR_LIMITS[scope]
    size = len(updated)
    percent = min(100, size * 100 // limit)
    message = f"{verb} {display}：{size}/{limit} 字符（{percent}%）"
    if percent >= 80:
        message += "。接近上限，先 consolidate 或 remove 旧条目"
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


def _index_slug(line: str) -> str | None:
    match = INDEX_LINE.fullmatch(line.rstrip("\r"))
    return match.group(1) if match is not None else None


def _upsert_index(content: str, slug: str, line: str) -> str:
    """同 slug 整行原位替换；多行合并到首个位置；没有则追加。"""
    out: list[str] = []
    placed = False
    for raw in content.split("\n"):
        if _index_slug(raw) == slug:
            if not placed:
                out.append(line)
                placed = True
            continue
        out.append(raw)
    if not placed:
        if out and out[-1] == "":
            out.insert(len(out) - 1, line)
        else:
            out.append(line)
    return "\n".join(out)


def _remove_index(content: str, slug: str) -> tuple[str | None, int]:
    out: list[str] = []
    removed = 0
    for raw in content.split("\n"):
        if _index_slug(raw) == slug:
            removed += 1
            continue
        out.append(raw)
    if removed == 0:
        return None, 0
    return "\n".join(out), removed


def _write_topic(args: WriteTopicArgs, store: MemoryStore) -> ToolResult:
    scope = args.scope
    slug = args.topic
    current = store.read(scope) or ""
    if not is_index_mode(current):
        return ToolResult("MEMORY_INDEX_MODE", FLAT_MODE_DETAIL)
    size = len(args.content.encode("utf-8"))
    if size > TOPIC_BYTE_LIMIT:
        return ToolResult("MEMORY_FULL", f"topic 超过 {TOPIC_BYTE_LIMIT} 字节上限，未写入")
    line = f"- [{args.title}](topics/{slug}.md) — {args.summary}"
    updated = _upsert_index(current, slug, line)
    limit = CHAR_LIMITS[scope]
    if len(updated) > limit:
        return ToolResult("MEMORY_FULL", f"索引会超过 {limit} 字符，先 delete_topic 或收缩索引")
    try:
        atomic_write_text(store.topic_path(scope, slug), args.content)
    except OSError as error:
        return ToolResult("TOOL_IO_FAILED", f"写 topic 失败：{error}")
    try:
        store.write(scope, updated, enforce_budget=False)
    except OSError as error:
        return ToolResult("TOOL_IO_FAILED", f"topic 已写入，索引未更新：{error}")
    percent = min(100, len(updated) * 100 // limit)
    message = (
        f"已写入 {scope} topics/{slug}.md（{size} 字节）；"
        f"索引 {len(updated)}/{limit} 字符（{percent}%）"
    )
    if percent >= 80:
        message += "。接近上限，先 delete_topic 或收缩索引"
    return ToolResult("OK", message)


def _delete_topic(args: MemoryArgs, store: MemoryStore) -> ToolResult:
    scope = args.scope
    assert args.topic is not None
    slug = args.topic
    current = store.read(scope) or ""
    if not is_index_mode(current):
        return ToolResult("MEMORY_INDEX_MODE", FLAT_MODE_DETAIL)
    updated, _ = _remove_index(current, slug)
    if updated is None:
        return ToolResult("EDIT_TARGET_NOT_FOUND", f"{scope} 索引里没有 topics/{slug}.md")
    try:
        store.write(scope, updated, enforce_budget=False)
    except OSError as error:
        return ToolResult("TOOL_IO_FAILED", f"索引未更新：{error}")
    try:
        store.topic_path(scope, slug).unlink()
    except FileNotFoundError:
        pass
    except OSError as error:
        return ToolResult("TOOL_IO_FAILED", f"索引已更新，topic 删除失败：{error}")
    return ToolResult("OK", f"已删除 {scope} topics/{slug}.md")


def _consolidate(args: MemoryArgs, session: SessionEnv, store: MemoryStore) -> ToolResult:
    """证据 → 批量 → 预算三道校验都在写盘前；成功才有一个写入点。"""
    scope = args.scope
    display = store.display(scope)
    content = store.read(scope) or ""
    if not session.log.path.is_file():
        return ToolResult("TOOL_IO_FAILED", f"读不到当前会话日志：{session.log.path}")
    records = read_events(session.log.path)
    if isinstance(records, LogReadFailure):
        return ToolResult("TOOL_IO_FAILED", f"读不到当前会话日志：{records.detail}")

    operations = args.operations
    assert operations is not None
    texts = _evidence_texts(records)
    for index, operation in enumerate(operations, start=1):
        failure = _evidence_failure(index, operation.evidence, texts)
        if failure is not None:
            return ToolResult("MEMORY_CONSOLIDATION_REJECTED", failure)

    updated, failure = _apply_operations(content, operations)
    if failure is not None:
        return ToolResult("MEMORY_CONSOLIDATION_REJECTED", failure)
    assert updated is not None
    if updated == content:
        return ToolResult("OK", f"{display}：未产生变化，未写盘")

    limit = CHAR_LIMITS[scope]
    shrinking_oversize = len(content) > limit and len(updated) < len(content)
    if len(updated) > limit and not shrinking_oversize:
        return ToolResult(
            "MEMORY_FULL",
            f"巩固会让 {display} 超过 {limit} 字符，先 remove 旧条目再写",
        )
    try:
        store.write(scope, updated, enforce_budget=len(updated) <= limit)
    except MemoryTooLarge:
        return ToolResult(
            "MEMORY_FULL",
            f"巩固会让 {display} 超过 {limit} 字符，先 remove 旧条目再写",
        )
    except OSError as error:
        return ToolResult("TOOL_IO_FAILED", f"写 {display} 失败：{error}")

    audit: dict[str, Any] = {
        "schema_version": 1,
        "ts": datetime.now(UTC).isoformat(),
        "session_id": session.log.session_id,
        "scope": scope,
        "before_digest": _digest(content),
        "after_digest": _digest(updated),
        "sources": sorted({operation.evidence.strip() for operation in operations}),
        "operations": [operation.model_dump() for operation in operations],
    }
    audit_path = session.contracts_home / "consolidations" / f"{session.log.session_id}.jsonl"
    try:
        _append_audit(audit_path, audit)
    except OSError as error:
        return ToolResult(
            "TOOL_IO_FAILED",
            f"记忆已写入 {display}，但审计写入失败：{error}",
        )
    return _write_result(scope, display, updated, "已巩固")


async def _memory(args: MemoryArgs, context: DispatchContext) -> ToolResult:
    session = context.session
    if session is None:
        return ToolResult("TOOL_IO_FAILED", "记忆存储不可用")
    store = session.components.memory
    scope = args.scope
    display = store.display(scope)
    content = store.read(scope) or ""
    indexed = is_index_mode(content)

    if args.action == "delete_topic":
        if not indexed:
            return ToolResult("MEMORY_INDEX_MODE", FLAT_MODE_DETAIL)
        return _delete_topic(args, store)

    if indexed:
        return ToolResult("MEMORY_INDEX_MODE", INDEX_MODE_DETAIL)

    if args.action == "consolidate":
        return _consolidate(args, session, store)

    if args.action == "add":
        assert args.content is not None
        if _is_duplicate(content, args.content.strip()):
            return ToolResult(
                "MEMORY_DUPLICATE", f"{display} 已有相同内容，未重复写入；如需更新用 replace"
            )
        return _write(store, scope, _appended(content, args.content), "已写入")

    assert args.old_string is not None
    if args.action == "remove":
        removed, failure = _remove_once(content, args.old_string, display)
        if failure is not None:
            return failure
        assert removed is not None
        return _write(store, scope, removed, "已删除", enforce_budget=False)
    replaced, failure = _replace_once(content, args.old_string, args.new_string or "", display)
    if failure is not None:
        return failure
    assert replaced is not None
    return _write(store, scope, replaced, "已更新")


async def _memory_write_topic(args: WriteTopicArgs, context: DispatchContext) -> ToolResult:
    session = context.session
    if session is None:
        return ToolResult("TOOL_IO_FAILED", "记忆存储不可用")
    return _write_topic(args, session.components.memory)


def memory_tool_definitions() -> list[ToolDefinition]:
    return [
        ToolDefinition(
            name="memory",
            description=DESCRIPTION,
            args_model=MemoryArgs,
            mutates=True,
            run=_memory,
            log_policy=PASSTHROUGH,
        ),
        ToolDefinition(
            name="memory_write_topic",
            description=WRITE_TOPIC_DESCRIPTION,
            args_model=WriteTopicArgs,
            mutates=True,
            run=_memory_write_topic,
            log_policy=PASSTHROUGH,
        ),
    ]
