"""索引模式（MEM2b）：marker、索引渲染与注入（seam ①/③）。"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path, PurePosixPath
from typing import cast

import pytest

from mini_harness.components import DEFAULT_COMPONENTS, MemoryStore, bind_tool
from mini_harness.events import EventLog
from mini_harness.events.reader import read_events
from mini_harness.loop import SessionEnv
from mini_harness.loop.settings import SessionSettings
from mini_harness.loop.turn_loop import _maybe_emit_memory
from mini_harness.memory import (
    MEMORY_INDEX_MARKER,
    PROJECT_CHAR_LIMIT,
    FileMemoryStore,
    MemoryState,
    render_memory,
)
from mini_harness.provider import Provider
from mini_harness.tools import ToolRegistry
from mini_harness.tools.memory import DESCRIPTION, WriteTopicArgs, memory_tool_definitions
from tool_harness import dispatch_call

MARKER = MEMORY_INDEX_MARKER
INDEX = f"{MARKER}\n- [发布](topics/deploy.md) — tag 触发\n"


def _store(tmp_path: Path) -> FileMemoryStore:
    return FileMemoryStore(project=tmp_path / "MEMORY.md", user=tmp_path / "home" / "MEMORY.md")


class _FailingWriteStore(FileMemoryStore):
    """索引写失败：topic 已经落盘，索引没更新。"""

    def write(self, scope: str, content: str, *, enforce_budget: bool = True) -> None:
        raise OSError("索引不可写")


def _env(tmp_path: Path, store: MemoryStore) -> SessionEnv:
    log = EventLog.create(tmp_path / "logs", session_id="s-index")
    settings = SessionSettings(
        workspace=tmp_path,
        provider_name="mock",
        max_steps=4,
        sandbox="workspace-write",
        approval="auto",
    )
    return SessionEnv(
        provider=cast(Provider, None),
        log=log,
        settings=settings,
        components=replace(
            bind_tool(DEFAULT_COMPONENTS, ToolRegistry(memory_tool_definitions())),
            memory=store,
        ),
        memory_state=MemoryState(),
    )


async def _call(
    tmp_path: Path,
    env: SessionEnv,
    arguments: dict[str, object],
    *,
    tool: str = "memory",
    sandbox: str = "workspace-write",
    approval: str = "auto",
    plan_active: bool = False,
    approval_gate: object | None = None,
):
    return await dispatch_call(
        tmp_path,
        tool,
        arguments,
        sandbox=sandbox,  # type: ignore[arg-type]
        approval=approval,  # type: ignore[arg-type]
        registry=env.components.tool,
        session=env,
        plan_active=plan_active,
        approval_gate=approval_gate,  # type: ignore[arg-type]
    )


def _indexed(tmp_path: Path, body: str) -> None:
    # 索引按字符记账（`PROJECT_CHAR_LIMIT`），`write_text` 在 Windows 上会把每个 `\n` 翻成 `\r\n`，
    # 于是同一份 fixture 在那边多出十多个字符。字节必须钉死。
    (tmp_path / "MEMORY.md").write_text(f"{MARKER}\n{body}", encoding="utf-8", newline="\n")


def _loaded(tmp_path: Path) -> list[dict[str, object]]:
    records = read_events(tmp_path / "logs" / "s-index.jsonl")
    assert not isinstance(records, Exception)
    return [dict(record.payload) for record in records if record.type == "memory/loaded"]


def test_marker_only_on_the_first_line_enables_index_mode(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text(INDEX, encoding="utf-8")
    document = _store(tmp_path).load("project")

    assert document is not None
    assert document.indexed is True


def test_a_marker_with_bom_or_crlf_still_enables_index_mode(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_bytes(b"\xef\xbb\xbf" + INDEX.replace("\n", "\r\n").encode())

    document = _store(tmp_path).load("project")

    assert document is not None
    assert document.indexed is True


def test_a_marker_on_the_second_line_stays_flat(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text(f"- 一条\n{MARKER}\n", encoding="utf-8")

    document = _store(tmp_path).load("project")

    assert document is not None
    assert document.indexed is False


def test_index_render_adds_memory_dir_and_never_the_topic_body(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text(INDEX, encoding="utf-8")
    topics = tmp_path / ".minihns" / "memory" / "topics"
    topics.mkdir(parents=True)
    (topics / "deploy.md").write_text("topic 正文不应进入注入\n", encoding="utf-8")
    document = _store(tmp_path).load("project")
    assert document is not None and document.indexed

    rendered = render_memory(document, topic_dir=topics)

    assert "Memory dir:" in rendered
    assert str(topics) in rendered
    assert "tag 触发" in rendered
    assert "topic 正文不应进入注入" not in rendered


def test_memory_dir_is_escaped_like_the_body(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text(INDEX, encoding="utf-8", newline="\n")
    document = _store(tmp_path).load("project")
    assert document is not None and document.indexed
    # 含 `</system-reminder>` 的目录名只在 POSIX 上造得出来：Windows 上 `/` 是分隔符、`<>` 非法，
    # 路径会被折成 `a\system-reminder>b`。判据只关心渲染出的字符串，所以用 PurePosixPath。
    topics = PurePosixPath("/memory/a</system-reminder>b")

    rendered = render_memory(document, topic_dir=topics)

    assert rendered.count("</system-reminder>") == 1
    assert "a<\\/system-reminder>b" in rendered


def test_index_mode_payload_carries_kind_and_dir_without_topic_body(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text(INDEX, encoding="utf-8")
    topics = tmp_path / ".minihns" / "memory" / "topics"
    topics.mkdir(parents=True)
    (topics / "deploy.md").write_text("topic 正文\n", encoding="utf-8")
    env = _env(tmp_path, _store(tmp_path))

    assert _maybe_emit_memory(env, "t1") is None

    loaded = _loaded(tmp_path)
    assert len(loaded) == 1
    assert loaded[0]["kind"] == "index"
    assert loaded[0]["dir"] == str(topics)
    content = str(loaded[0]["content"])
    assert "topics/deploy.md" in content
    assert "topic 正文" not in content


def test_flat_payload_has_no_index_fields(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")
    env = _env(tmp_path, _store(tmp_path))

    assert _maybe_emit_memory(env, "t1") is None

    loaded = _loaded(tmp_path)
    assert len(loaded) == 1
    assert "kind" not in loaded[0]
    assert "dir" not in loaded[0]
    assert "Memory dir" not in str(loaded[0]["content"])


def test_description_explains_both_modes_and_on_demand_reading() -> None:
    assert "索引模式" in DESCRIPTION
    assert "memory_write_topic" in DESCRIPTION
    assert "Memory dir" in DESCRIPTION
    assert "delete_topic" in DESCRIPTION


# --- 切片 2：write_topic / delete_topic 与模式互斥 ---------------------------


@pytest.mark.asyncio
async def test_write_topic_creates_topic_and_index_line(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [其它](topics/other.md) — 其它\n")
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {
            "scope": "project",
            "topic": "deploy",
            "title": "发布",
            "summary": "tag 触发",
            "content": "打 tag 时发布\n",
        },
        tool="memory_write_topic",
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / ".minihns" / "memory" / "topics" / "deploy.md").read_text(
        encoding="utf-8"
    ) == "打 tag 时发布\n"
    index = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")
    assert "- [发布](topics/deploy.md) — tag 触发" in index
    assert index.count("topics/deploy.md") == 1


@pytest.mark.asyncio
async def test_write_topic_replaces_same_slug_in_place(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [旧](topics/deploy.md) — 旧\n- [其它](topics/other.md) — 其它\n")
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {
            "scope": "project",
            "topic": "deploy",
            "title": "新",
            "summary": "新说明",
            "content": "新正文\n",
        },
        tool="memory_write_topic",
    )

    assert outcome.result.outcome == "OK"
    lines = (tmp_path / "MEMORY.md").read_text(encoding="utf-8").splitlines()
    assert lines[0] == MARKER
    assert lines[1] == "- [新](topics/deploy.md) — 新说明"
    assert lines[2] == "- [其它](topics/other.md) — 其它"


@pytest.mark.asyncio
async def test_write_topic_merges_duplicate_slug_lines_keeping_first(tmp_path: Path) -> None:
    _indexed(
        tmp_path,
        "- [一](topics/deploy.md) — 一\n- [其它](topics/other.md) — 其它\n"
        "- [二](topics/deploy.md) — 二\n",
    )
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {
            "scope": "project",
            "topic": "deploy",
            "title": "合并",
            "summary": "只剩一行",
            "content": "正文\n",
        },
        tool="memory_write_topic",
    )

    assert outcome.result.outcome == "OK"
    lines = (tmp_path / "MEMORY.md").read_text(encoding="utf-8").splitlines()
    assert lines[1] == "- [合并](topics/deploy.md) — 只剩一行"
    assert sum("topics/deploy.md" in line for line in lines) == 1


@pytest.mark.asyncio
async def test_write_topic_does_not_rewrite_prose_with_the_same_link(tmp_path: Path) -> None:
    prose = "参见 ](topics/deploy.md) 这段说明"
    _indexed(tmp_path, f"{prose}\n- [其它](topics/other.md) — 其它\n")
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {
            "scope": "project",
            "topic": "deploy",
            "title": "发布",
            "summary": "tag 触发",
            "content": "正文\n",
        },
        tool="memory_write_topic",
    )

    assert outcome.result.outcome == "OK"
    index = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")
    assert prose in index
    assert index.count("- [发布](topics/deploy.md) — tag 触发") == 1


@pytest.mark.asyncio
async def test_write_topic_rejects_oversize_topic_without_writing(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [其它](topics/other.md) — 其它\n")
    before = (tmp_path / "MEMORY.md").read_bytes()
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {
            "scope": "project",
            "topic": "big",
            "title": "大",
            "summary": "太大",
            "content": "x" * (16 * 1024 + 1),
        },
        tool="memory_write_topic",
    )

    assert outcome.result.outcome == "MEMORY_FULL"
    assert not (tmp_path / ".minihns" / "memory" / "topics" / "big.md").exists()
    assert (tmp_path / "MEMORY.md").read_bytes() == before


@pytest.mark.asyncio
async def test_write_topic_counts_the_marker_against_the_index_budget(tmp_path: Path) -> None:
    lines = "\n".join(f"- [标题{i:02d}](topics/t{i:02d}.md) — " + "说" * 100 for i in range(17))
    _indexed(tmp_path, lines + "\n")
    before = (tmp_path / "MEMORY.md").read_bytes()
    assert len(before.decode("utf-8")) <= PROJECT_CHAR_LIMIT
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {
            "scope": "project",
            "topic": "new",
            "title": "新",
            "summary": "说" * 100,
            "content": "正文\n",
        },
        tool="memory_write_topic",
    )

    assert outcome.result.outcome == "MEMORY_FULL"
    assert not (tmp_path / ".minihns" / "memory" / "topics" / "new.md").exists()
    assert (tmp_path / "MEMORY.md").read_bytes() == before


@pytest.mark.asyncio
async def test_delete_topic_removes_index_line_and_file(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [发布](topics/deploy.md) — tag 触发\n- [其它](topics/other.md) — 其它\n")
    topic = tmp_path / ".minihns" / "memory" / "topics" / "deploy.md"
    topic.parent.mkdir(parents=True)
    topic.write_text("正文\n", encoding="utf-8")
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {"action": "delete_topic", "scope": "project", "topic": "deploy"},
    )

    assert outcome.result.outcome == "OK"
    assert not topic.exists()
    index = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")
    assert "topics/deploy.md" not in index
    assert "topics/other.md" in index


@pytest.mark.asyncio
async def test_delete_topic_succeeds_when_the_file_is_already_gone(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [发布](topics/deploy.md) — tag 触发\n")
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {"action": "delete_topic", "scope": "project", "topic": "deploy"},
    )

    assert outcome.result.outcome == "OK"
    assert "topics/deploy.md" not in (tmp_path / "MEMORY.md").read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_delete_unknown_topic_is_not_found(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [其它](topics/other.md) — 其它\n")
    before = (tmp_path / "MEMORY.md").read_bytes()
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {"action": "delete_topic", "scope": "project", "topic": "deploy"},
    )

    assert outcome.result.outcome == "EDIT_TARGET_NOT_FOUND"
    assert (tmp_path / "MEMORY.md").read_bytes() == before


@pytest.mark.asyncio
async def test_flat_mode_rejects_index_actions(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")
    before = (tmp_path / "MEMORY.md").read_bytes()
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {"action": "delete_topic", "scope": "project", "topic": "deploy"},
    )

    assert outcome.result.outcome == "MEMORY_INDEX_MODE"
    assert "flat" in outcome.result.content
    assert (tmp_path / "MEMORY.md").read_bytes() == before


@pytest.mark.asyncio
async def test_index_mode_rejects_flat_actions(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [其它](topics/other.md) — 其它\n")
    before = (tmp_path / "MEMORY.md").read_bytes()
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {"action": "add", "scope": "project", "content": "- 新\n"},
    )

    assert outcome.result.outcome == "MEMORY_INDEX_MODE"
    assert "索引模式" in outcome.result.content
    assert (tmp_path / "MEMORY.md").read_bytes() == before


@pytest.mark.asyncio
async def test_write_topic_fails_before_writing_when_the_topic_path_is_blocked(
    tmp_path: Path,
) -> None:
    _indexed(tmp_path, "- [其它](topics/other.md) — 其它\n")
    before = (tmp_path / "MEMORY.md").read_bytes()
    (tmp_path / ".minihns" / "memory").mkdir(parents=True)
    (tmp_path / ".minihns" / "memory" / "topics").write_text("不是目录", encoding="utf-8")
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {
            "scope": "project",
            "topic": "deploy",
            "title": "发布",
            "summary": "tag 触发",
            "content": "正文\n",
        },
        tool="memory_write_topic",
    )

    assert outcome.result.outcome == "TOOL_IO_FAILED"
    assert (tmp_path / "MEMORY.md").read_bytes() == before


@pytest.mark.asyncio
async def test_write_topic_index_failure_says_the_topic_was_written(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [其它](topics/other.md) — 其它\n")
    env = _env(
        tmp_path,
        _FailingWriteStore(project=tmp_path / "MEMORY.md", user=tmp_path / "home" / "MEMORY.md"),
    )

    outcome = await _call(
        tmp_path,
        env,
        {
            "scope": "project",
            "topic": "deploy",
            "title": "发布",
            "summary": "tag 触发",
            "content": "正文\n",
        },
        tool="memory_write_topic",
    )

    assert outcome.result.outcome == "TOOL_IO_FAILED"
    assert "topic 已写入" in outcome.result.content
    assert (tmp_path / ".minihns" / "memory" / "topics" / "deploy.md").exists()


@pytest.mark.asyncio
async def test_delete_topic_index_failure_leaves_the_file(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [发布](topics/deploy.md) — tag 触发\n")
    topic = tmp_path / ".minihns" / "memory" / "topics" / "deploy.md"
    topic.parent.mkdir(parents=True)
    topic.write_text("正文\n", encoding="utf-8")
    env = _env(
        tmp_path,
        _FailingWriteStore(project=tmp_path / "MEMORY.md", user=tmp_path / "home" / "MEMORY.md"),
    )

    outcome = await _call(
        tmp_path, env, {"action": "delete_topic", "scope": "project", "topic": "deploy"}
    )

    assert outcome.result.outcome == "TOOL_IO_FAILED"
    assert "索引未更新" in outcome.result.content
    assert topic.exists()


@pytest.mark.asyncio
async def test_delete_topic_file_failure_says_the_index_was_updated(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [发布](topics/deploy.md) — tag 触发\n")
    topic = tmp_path / ".minihns" / "memory" / "topics" / "deploy.md"
    topic.mkdir(parents=True)
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path, env, {"action": "delete_topic", "scope": "project", "topic": "deploy"}
    )

    assert outcome.result.outcome == "TOOL_IO_FAILED"
    assert "索引已更新" in outcome.result.content
    assert "topics/deploy.md" not in (tmp_path / "MEMORY.md").read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_read_only_denies_index_writes(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [其它](topics/other.md) — 其它\n")
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {"action": "delete_topic", "scope": "project", "topic": "other"},
        sandbox="read-only",
    )

    assert outcome.result.outcome == "DENIED_BY_FENCE"


class _DenyGate:
    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> str:
        return "DENIED"


class _ApproveGate:
    """批准并记下问过哪些工具：计划模式下的索引写入只受审批约束。"""

    def __init__(self) -> None:
        self.asked: list[str] = []

    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> str:
        self.asked.append(tool_name)
        return "APPROVED"


@pytest.mark.asyncio
async def test_ask_denies_index_writes(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [其它](topics/other.md) — 其它\n")
    before = (tmp_path / "MEMORY.md").read_bytes()
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {"action": "delete_topic", "scope": "project", "topic": "other"},
        approval="ask",
        approval_gate=_DenyGate(),
    )

    assert outcome.result.outcome == "DENIED_BY_APPROVAL"
    assert (tmp_path / "MEMORY.md").read_bytes() == before


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "extra",
    [
        {"topic": "Bad Slug", "title": "标题", "summary": "说明", "content": "正文"},
        {"topic": "ok", "title": "", "summary": "说明", "content": "正文"},
        {"topic": "ok", "title": "标题", "summary": "", "content": "正文"},
        {"topic": "ok", "title": "标[题]", "summary": "说明", "content": "正文"},
        {"topic": "ok", "title": "标题", "summary": "说\n明", "content": "正文"},
        {"topic": "ok", "title": "标题", "summary": "说明", "content": "   "},
    ],
)
async def test_invalid_topic_arguments_are_rejected(
    tmp_path: Path, extra: dict[str, object]
) -> None:
    _indexed(tmp_path, "")
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(tmp_path, env, {"scope": "project", **extra}, tool="memory_write_topic")

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"
    assert not (tmp_path / ".minihns").exists()


def test_write_topic_schema_requires_all_five_fields() -> None:
    schema = WriteTopicArgs.model_json_schema()

    assert set(schema["required"]) == {"scope", "topic", "title", "summary", "content"}
    assert all("default" not in schema["properties"][name] for name in schema["required"])


@pytest.mark.asyncio
async def test_write_topic_without_content_names_the_missing_field(tmp_path: Path) -> None:
    _indexed(tmp_path, "")
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {"scope": "project", "topic": "deploy", "title": "发布", "summary": "tag 触发"},
        tool="memory_write_topic",
    )

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"
    assert "content" in outcome.result.content
    assert not (tmp_path / ".minihns").exists()


@pytest.mark.asyncio
async def test_memory_no_longer_accepts_write_topic(tmp_path: Path) -> None:
    _indexed(tmp_path, "")
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {
            "action": "write_topic",
            "scope": "project",
            "topic": "deploy",
            "title": "发布",
            "summary": "tag 触发",
            "content": "正文\n",
        },
    )

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"
    assert "delete_topic" in outcome.result.content
    assert not (tmp_path / ".minihns").exists()


@pytest.mark.asyncio
async def test_write_topic_requires_index_mode(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")
    before = (tmp_path / "MEMORY.md").read_bytes()
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {
            "scope": "project",
            "topic": "deploy",
            "title": "发布",
            "summary": "说明",
            "content": "正文\n",
        },
        tool="memory_write_topic",
    )

    assert outcome.result.outcome == "MEMORY_INDEX_MODE"
    assert "flat" in outcome.result.content
    assert (tmp_path / "MEMORY.md").read_bytes() == before


@pytest.mark.asyncio
async def test_read_only_denies_write_topic(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [其它](topics/other.md) — 其它\n")
    before = (tmp_path / "MEMORY.md").read_bytes()
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {
            "scope": "project",
            "topic": "deploy",
            "title": "发布",
            "summary": "说明",
            "content": "正文\n",
        },
        tool="memory_write_topic",
        sandbox="read-only",
    )

    assert outcome.result.outcome == "DENIED_BY_FENCE"
    assert outcome.fence_code == "SANDBOX_DENIES_WRITE"
    assert (tmp_path / "MEMORY.md").read_bytes() == before


@pytest.mark.asyncio
async def test_ask_denies_write_topic(tmp_path: Path) -> None:
    _indexed(tmp_path, "- [其它](topics/other.md) — 其它\n")
    before = (tmp_path / "MEMORY.md").read_bytes()
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {
            "scope": "project",
            "topic": "deploy",
            "title": "发布",
            "summary": "说明",
            "content": "正文\n",
        },
        tool="memory_write_topic",
        approval="ask",
        approval_gate=_DenyGate(),
    )

    assert outcome.result.outcome == "DENIED_BY_APPROVAL"
    assert (tmp_path / "MEMORY.md").read_bytes() == before


@pytest.mark.asyncio
async def test_write_topic_in_plan_mode_is_fenced_by_the_sandbox(tmp_path: Path) -> None:
    """A 案：计划模式不额外拒索引写入，`read-only` 档位照旧拒（`SANDBOX_DENIES_WRITE`）。"""
    _indexed(tmp_path, "- [其它](topics/other.md) — 其它\n")
    before = (tmp_path / "MEMORY.md").read_bytes()
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {
            "scope": "project",
            "topic": "deploy",
            "title": "发布",
            "summary": "说明",
            "content": "正文\n",
        },
        tool="memory_write_topic",
        plan_active=True,
        sandbox="read-only",
    )

    assert outcome.result.outcome == "DENIED_BY_FENCE"
    assert outcome.fence_code == "SANDBOX_DENIES_WRITE"
    assert (tmp_path / "MEMORY.md").read_bytes() == before


@pytest.mark.asyncio
async def test_write_topic_in_plan_mode_asks_before_writing(tmp_path: Path) -> None:
    """计划模式 + `approval=ask`：先问人，批准后写入成功，结果不是 `DENIED_BY_PLAN`。"""
    _indexed(tmp_path, "- [其它](topics/other.md) — 其它\n")
    env = _env(tmp_path, _store(tmp_path))
    gate = _ApproveGate()

    outcome = await _call(
        tmp_path,
        env,
        {
            "scope": "project",
            "topic": "deploy",
            "title": "发布",
            "summary": "说明",
            "content": "正文\n",
        },
        tool="memory_write_topic",
        plan_active=True,
        approval="ask",
        approval_gate=gate,
    )

    assert gate.asked == ["memory_write_topic"]
    assert outcome.result.outcome == "OK", outcome.result.content
    assert (tmp_path / ".minihns" / "memory" / "topics" / "deploy.md").read_text(
        encoding="utf-8"
    ) == "正文\n"
