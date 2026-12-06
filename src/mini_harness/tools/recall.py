"""`recall` 工具：当前项目历史会话的只读字面检索。

默认关闭（`[memory] recall = true` 才注册）；只回 `session_id#seq` 与 200 码点片段，
不把整段流水注入上下文。项目锚取发现根，不取会话 workspace。
"""

from __future__ import annotations

from typing import ClassVar

from pydantic import Field, field_validator

from mini_harness.recall import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    MAX_QUERY_CHARS,
    MAX_QUERY_TOKENS,
    RecallIOError,
    RecallResult,
    search,
)
from mini_harness.tools.fences import DispatchContext
from mini_harness.tools.registry import ToolArgs, ToolDefinition, ToolResult

DESCRIPTION = (
    "在当前项目的历史会话日志里做字面检索，返回 session_id#seq 与最多 200 码点的片段。"
    "只搜同一启动目录（发现根）的会话，不搜当前会话，不跨项目；默认关闭。"
    "用于「上次怎么做的」「上次那条命令」这类回忆；需要细节时再读对应文件或 resume。"
    "片段会尽量移除已知形状的密钥与令牌，但不保证完整，不要把它当密钥来源。"
)


class RecallArgs(ToolArgs):
    """`query` 与 `limit`；两者都在入口处判掉，不合法就是 `TOOL_ARGS_INVALID`。"""

    per_call_mutates: ClassVar[bool] = False

    query: str = Field(description="要找回的原话或关键词；去首尾空白后 1-200 码点")
    limit: int = Field(default=DEFAULT_LIMIT, description=f"最多返回几条；1-{MAX_LIMIT}")

    @field_validator("query")
    @classmethod
    def _check_query(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("query 不能为空")
        if len(stripped) > MAX_QUERY_CHARS:
            raise ValueError(f"query 不能超过 {MAX_QUERY_CHARS} 个码点")
        if "\x00" in stripped:
            raise ValueError("query 不能包含 NUL")
        if len(stripped.split()) > MAX_QUERY_TOKENS:
            raise ValueError(f"query 的空白分隔片段不能超过 {MAX_QUERY_TOKENS} 个")
        return stripped

    @field_validator("limit")
    @classmethod
    def _check_limit(cls, value: int) -> int:
        if not 1 <= value <= MAX_LIMIT:
            raise ValueError(f"limit 必须在 1-{MAX_LIMIT} 之间")
        return value

    def mutates(self) -> bool:
        return False


def _render(result: RecallResult) -> str:
    counts = [f"扫描 {result.searched} 份会话"]
    if result.skipped_other_project:
        counts.append(f"跳过 {result.skipped_other_project} 份其它项目")
    if result.skipped_no_anchor:
        counts.append(f"跳过 {result.skipped_no_anchor} 份无项目锚")
    if result.skipped_unreadable:
        counts.append(f"跳过 {result.skipped_unreadable} 份不可读")
    if result.skipped_current:
        counts.append(f"跳过 {result.skipped_current} 份当前会话")
    if result.skipped_over_cap:
        counts.append(f"跳过 {result.skipped_over_cap} 份超出扫描上限")
    suffix = f"（{'；'.join(counts)}）"
    if not result.hits:
        return f"OK 没有命中{suffix}"
    lines = [f"OK {len(result.hits)} 条{suffix}"]
    for index, hit in enumerate(result.hits, 1):
        lines.append(
            f"{index}. {hit.session_id}#{hit.seq} [{hit.record_type}] "
            f"{hit.ts.isoformat()} — {hit.snippet}"
        )
    return "\n".join(lines)


async def _run(args: RecallArgs, context: DispatchContext) -> ToolResult:
    session = context.session
    if session is None:
        return ToolResult("TOOL_IO_FAILED", "召回需要会话上下文")
    project_root = session.settings.discovery_workspace
    if project_root is None:
        return ToolResult("OK", "OK 没有命中（扫描 0 份会话）")
    try:
        result = search(
            session_dir=session.log.path.parent,
            project_root=str(project_root),
            current_session_id=session.log.session_id,
            query=args.query,
            limit=args.limit,
        )
    except RecallIOError as error:
        return ToolResult("TOOL_IO_FAILED", f"会话目录读不动：{error}")
    return ToolResult("OK", _render(result))


def recall_tool_definitions() -> list[ToolDefinition]:
    return [
        ToolDefinition(
            name="recall",
            description=DESCRIPTION,
            args_model=RecallArgs,
            mutates=False,
            run=_run,
        )
    ]
