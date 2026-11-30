"""`memory` 工具（MEM1 / MEM2）：固定 scope、CAS、预算与档位/计划约束（seam ②）。"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import cast

import pytest

from mini_harness.events import EventLog
from mini_harness.loop import SessionEnv
from mini_harness.loop.settings import SessionSettings
from mini_harness.memory import (
    INDEX_MARKER,
    MEMORY_BUDGET,
    MEMORY_READ_LIMIT,
    MEMORY_SEARCH_LIMIT,
    TOPIC_BUDGET,
    FileMemoryStore,
    MemoryState,
)
from mini_harness.provider import Provider
from mini_harness.tools import ToolRegistry
from mini_harness.tools.fences import ApprovalDecision
from mini_harness.tools.file_tools import file_tool_definitions
from mini_harness.tools.memory import memory_tool_definitions
from tool_harness import dispatch_call


class _DenyGate:
    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> ApprovalDecision:
        return "DENIED"


def _store(tmp_path: Path) -> FileMemoryStore:
    return FileMemoryStore(project=tmp_path / "MEMORY.md", user=tmp_path / "home" / "MEMORY.md")


def _indexed_store(
    tmp_path: Path, entries: str = "", topics: dict[str, str] | None = None
) -> FileMemoryStore:
    """索引模式的项目 store：`entries` 是 marker 之后的索引行，topics 按 slug → 正文落盘。"""
    store = _store(tmp_path)
    store.write("project", f"{INDEX_MARKER}\n{entries}")
    topics_dir = store.topics_dir("project")
    topics_dir.mkdir(parents=True, exist_ok=True)
    for name, body in (topics or {}).items():
        (topics_dir / f"{name}.md").write_text(body, encoding="utf-8")
    return store


def _env(
    tmp_path: Path, store: FileMemoryStore, *, registry: ToolRegistry | None = None
) -> SessionEnv:
    log = EventLog.create(tmp_path / "logs", session_id="s-mem")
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
        registry=registry if registry is not None else ToolRegistry(memory_tool_definitions()),
        settings=settings,
        memory=store,
        memory_state=MemoryState(),
    )


async def _call(
    tmp_path: Path,
    env: SessionEnv,
    arguments: dict[str, object],
    *,
    sandbox: str = "workspace-write",
    approval: str = "auto",
    plan_active: bool = False,
    approval_gate: object | None = None,
):
    return await dispatch_call(
        tmp_path,
        "memory",
        arguments,
        sandbox=sandbox,  # type: ignore[arg-type]
        approval=approval,  # type: ignore[arg-type]
        registry=env.registry,
        session=env,
        plan_active=plan_active,
        approval_gate=approval_gate,  # type: ignore[arg-type]
    )


@pytest.mark.asyncio
async def test_read_returns_content_and_missing_is_empty(tmp_path: Path) -> None:
    store = _store(tmp_path)
    env = _env(tmp_path, store)

    missing = await _call(tmp_path, env, {"action": "read", "scope": "project"})
    assert missing.result.outcome == "OK"
    assert missing.result.content == "（空记忆）"

    (tmp_path / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")
    read = await _call(tmp_path, env, {"action": "read", "scope": "project"})
    assert read.result.outcome == "OK"
    assert read.result.content == "- 一条\n"


@pytest.mark.asyncio
async def test_append_without_read_is_rejected(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 旧\n", encoding="utf-8")

    outcome = await _call(
        tmp_path, env, {"action": "append", "scope": "project", "content": "- 新\n"}
    )

    assert outcome.result.outcome == "WRITE_WITHOUT_READ"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 旧\n"


@pytest.mark.asyncio
async def test_read_then_append_writes_the_file(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 旧\n", encoding="utf-8")

    await _call(tmp_path, env, {"action": "read", "scope": "project"})
    outcome = await _call(
        tmp_path, env, {"action": "append", "scope": "project", "content": "- 新"}
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 旧\n- 新\n"


@pytest.mark.asyncio
async def test_external_change_after_read_is_stale(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 旧\n", encoding="utf-8")
    await _call(tmp_path, env, {"action": "read", "scope": "project"})

    (tmp_path / "MEMORY.md").write_text("- 别人改的\n", encoding="utf-8")
    outcome = await _call(
        tmp_path, env, {"action": "append", "scope": "project", "content": "- 新\n"}
    )

    assert outcome.result.outcome == "STALE_EDIT"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 别人改的\n"


@pytest.mark.asyncio
async def test_replace_requires_a_unique_target(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("甲\n乙\n", encoding="utf-8")
    await _call(tmp_path, env, {"action": "read", "scope": "project"})

    missing = await _call(
        tmp_path,
        env,
        {"action": "replace", "scope": "project", "old_string": "丙", "new_string": "丁"},
    )
    assert missing.result.outcome == "EDIT_TARGET_NOT_FOUND"

    (tmp_path / "MEMORY.md").write_text("甲\n甲\n", encoding="utf-8")
    await _call(tmp_path, env, {"action": "read", "scope": "project"})
    ambiguous = await _call(
        tmp_path,
        env,
        {"action": "replace", "scope": "project", "old_string": "甲", "new_string": "乙"},
    )
    assert ambiguous.result.outcome == "EDIT_TARGET_AMBIGUOUS"


@pytest.mark.asyncio
async def test_replace_swaps_one_occurrence(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("甲\n乙\n", encoding="utf-8")
    await _call(tmp_path, env, {"action": "read", "scope": "project"})

    outcome = await _call(
        tmp_path,
        env,
        {"action": "replace", "scope": "project", "old_string": "乙", "new_string": "丙"},
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "甲\n丙\n"


@pytest.mark.asyncio
async def test_append_over_budget_is_memory_full(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("x" * (MEMORY_BUDGET - 2) + "\n", encoding="utf-8")
    await _call(tmp_path, env, {"action": "read", "scope": "project"})

    outcome = await _call(
        tmp_path, env, {"action": "append", "scope": "project", "content": "- 一条很长的记忆\n"}
    )

    assert outcome.result.outcome == "MEMORY_FULL"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8").endswith("\n")


@pytest.mark.asyncio
async def test_read_over_the_limit_is_memory_full(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("x" * (MEMORY_READ_LIMIT + 1), encoding="utf-8")

    outcome = await _call(tmp_path, env, {"action": "read", "scope": "project"})

    assert outcome.result.outcome == "MEMORY_FULL"


@pytest.mark.asyncio
async def test_plan_mode_allows_reading_memory(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(tmp_path, env, {"action": "read", "scope": "project"}, plan_active=True)

    assert outcome.result.outcome == "OK"


@pytest.mark.asyncio
async def test_read_only_sandbox_denies_the_write(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    await _call(tmp_path, env, {"action": "read", "scope": "project"})

    outcome = await _call(
        tmp_path,
        env,
        {"action": "append", "scope": "project", "content": "- 新\n"},
        sandbox="read-only",
    )

    assert outcome.result.outcome == "DENIED_BY_FENCE"
    assert outcome.fence_code == "SANDBOX_DENIES_WRITE"


@pytest.mark.asyncio
async def test_ask_mode_and_denied_gate_rejects_the_write(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    await _call(tmp_path, env, {"action": "read", "scope": "project"})

    outcome = await _call(
        tmp_path,
        env,
        {"action": "append", "scope": "project", "content": "- 新\n"},
        approval="ask",
        approval_gate=_DenyGate(),
    )

    assert outcome.result.outcome == "DENIED_BY_APPROVAL"


@pytest.mark.asyncio
async def test_plan_mode_blocks_memory_writes(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    await _call(tmp_path, env, {"action": "read", "scope": "project"})

    outcome = await _call(
        tmp_path,
        env,
        {"action": "append", "scope": "project", "content": "- 新\n"},
        plan_active=True,
    )

    assert outcome.result.outcome == "DENIED_BY_PLAN"


@pytest.mark.asyncio
async def test_read_does_not_need_approval(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {"action": "read", "scope": "user"},
        approval="ask",
        approval_gate=_DenyGate(),
    )

    assert outcome.result.outcome == "OK"


@pytest.mark.asyncio
async def test_search_returns_matching_lines_with_numbers(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text(
        "- 包管理器：pnpm\n- 构建：pnpm build\n- 其他\n", encoding="utf-8"
    )

    outcome = await _call(tmp_path, env, {"action": "search", "scope": "project", "query": "pnpm"})

    assert outcome.result.outcome == "OK"
    assert "1: - 包管理器：pnpm" in outcome.result.content
    assert "2: - 构建：pnpm build" in outcome.result.content
    assert "其他" not in outcome.result.content


@pytest.mark.asyncio
async def test_search_is_case_insensitive(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- PNPM 的锁文件\n", encoding="utf-8")

    outcome = await _call(tmp_path, env, {"action": "search", "scope": "project", "query": "pnpm"})

    assert outcome.result.outcome == "OK"
    assert "PNPM" in outcome.result.content


@pytest.mark.asyncio
async def test_search_is_capped_at_4096_bytes(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    body = "".join(f"- pnpm 事实 {i} " + "x" * 40 + "\n" for i in range(200))
    (tmp_path / "MEMORY.md").write_text(body, encoding="utf-8")

    outcome = await _call(tmp_path, env, {"action": "search", "scope": "project", "query": "pnpm"})

    assert outcome.result.outcome == "OK"
    assert len(outcome.result.content.encode("utf-8")) <= MEMORY_SEARCH_LIMIT
    assert "结果已截断" in outcome.result.content


@pytest.mark.asyncio
async def test_search_does_not_satisfy_read_before_write(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 旧\n", encoding="utf-8")

    await _call(tmp_path, env, {"action": "search", "scope": "project", "query": "旧"})
    outcome = await _call(
        tmp_path, env, {"action": "append", "scope": "project", "content": "- 新\n"}
    )

    assert outcome.result.outcome == "WRITE_WITHOUT_READ"


@pytest.mark.asyncio
async def test_search_is_allowed_in_read_only_and_plan(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")

    read_only = await _call(
        tmp_path,
        env,
        {"action": "search", "scope": "project", "query": "一条"},
        sandbox="read-only",
    )
    planned = await _call(
        tmp_path,
        env,
        {"action": "search", "scope": "project", "query": "一条"},
        plan_active=True,
    )

    assert read_only.result.outcome == "OK"
    assert planned.result.outcome == "OK"


@pytest.mark.asyncio
async def test_search_requires_a_non_empty_query(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(tmp_path, env, {"action": "search", "scope": "project", "query": "  "})

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"


# --- 索引模式：read(topic) 与跨 topic 检索（MEM2 2A） -----------------------


@pytest.mark.asyncio
async def test_read_topic_returns_the_body_and_records_the_digest(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- pytest 细节\n"}
    )
    env = _env(tmp_path, store)

    outcome = await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})

    assert outcome.result.outcome == "OK"
    assert outcome.result.content == "- pytest 细节\n"
    assert (
        env.memory_state.last_read["project:testing"]
        == hashlib.sha256("- pytest 细节\n".encode()).hexdigest()
    )


@pytest.mark.asyncio
async def test_read_missing_topic_lists_available_topics(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path,
        "- [测试](topics/testing.md) — pytest\n",
        {"testing": "x\n", "orphan": "y\n"},
    )
    env = _env(tmp_path, store)

    outcome = await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "missing"})

    assert outcome.result.outcome == "MEMORY_NOT_FOUND"
    assert "testing" in outcome.result.content
    assert "orphan" in outcome.result.content
    assert env.memory_state.last_read == {}


@pytest.mark.asyncio
async def test_read_topic_in_flat_mode_is_not_indexed(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")

    outcome = await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})

    assert outcome.result.outcome == "MEMORY_NOT_INDEXED"
    assert "split" in outcome.result.content
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 一条\n"


@pytest.mark.asyncio
async def test_read_orphan_topic_is_allowed(tmp_path: Path) -> None:
    store = _indexed_store(tmp_path, "", {"orphan": "- 孤儿一条\n"})
    env = _env(tmp_path, store)

    outcome = await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "orphan"})

    assert outcome.result.outcome == "OK"
    assert outcome.result.content == "- 孤儿一条\n"


@pytest.mark.asyncio
async def test_read_topic_rejects_an_invalid_slug(tmp_path: Path) -> None:
    env = _env(tmp_path, _indexed_store(tmp_path))

    outcome = await _call(
        tmp_path, env, {"action": "read", "scope": "project", "topic": "../secrets"}
    )

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"


@pytest.mark.asyncio
async def test_read_topic_over_the_limit_is_memory_full(tmp_path: Path) -> None:
    store = _indexed_store(tmp_path, "", {"big": "x" * (MEMORY_READ_LIMIT + 1)})
    env = _env(tmp_path, store)

    outcome = await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "big"})

    assert outcome.result.outcome == "MEMORY_FULL"


@pytest.mark.asyncio
async def test_search_covers_the_index_and_every_topic(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path,
        "- [测试](topics/testing.md) — pnpm 四道门禁\n",
        {"orphan": "- pnpm 版本 9\n", "testing": "- pnpm-lock.yaml\n"},
    )
    env = _env(tmp_path, store)

    outcome = await _call(tmp_path, env, {"action": "search", "scope": "project", "query": "PNPM"})

    assert outcome.result.outcome == "OK"
    content = outcome.result.content
    assert "index:2: - [测试](topics/testing.md) — pnpm 四道门禁" in content
    assert "topic:orphan:1: - pnpm 版本 9" in content
    assert "topic:testing:1: - pnpm-lock.yaml" in content
    assert content.index("index:2") < content.index("topic:orphan:1")
    assert content.index("topic:orphan:1") < content.index("topic:testing:1")


@pytest.mark.asyncio
async def test_search_does_not_take_a_topic(tmp_path: Path) -> None:
    env = _env(tmp_path, _indexed_store(tmp_path, "", {"testing": "- pnpm\n"}))

    outcome = await _call(
        tmp_path, env, {"action": "search", "scope": "project", "query": "pnpm", "topic": "testing"}
    )

    assert outcome.result.outcome == "TOOL_ARGS_INVALID"


@pytest.mark.asyncio
async def test_index_search_does_not_update_last_read(tmp_path: Path) -> None:
    store = _indexed_store(tmp_path, "", {"testing": "- pnpm\n"})
    env = _env(tmp_path, store)

    await _call(tmp_path, env, {"action": "search", "scope": "project", "query": "pnpm"})

    assert env.memory_state.last_read == {}


@pytest.mark.asyncio
async def test_index_search_is_capped_at_4096_bytes(tmp_path: Path) -> None:
    body = "".join(f"- pnpm 事实 {i} " + "x" * 40 + "\n" for i in range(200))
    env = _env(tmp_path, _indexed_store(tmp_path, "", {"testing": body}))

    outcome = await _call(tmp_path, env, {"action": "search", "scope": "project", "query": "pnpm"})

    assert outcome.result.outcome == "OK"
    assert len(outcome.result.content.encode("utf-8")) <= MEMORY_SEARCH_LIMIT
    assert "结果已截断" in outcome.result.content


# --- 索引模式：write(topic) 写路径（MEM2 2B） --------------------------------


def _write_call(
    topic: str,
    *,
    title: str = "测试",
    summary: str | None = "pytest",
    content: str = "- pytest 细节\n",
) -> dict[str, object]:
    return {
        "action": "write",
        "scope": "project",
        "topic": topic,
        "title": title,
        "summary": summary,
        "content": content,
    }


@pytest.mark.asyncio
async def test_write_creates_a_topic_without_prior_read(tmp_path: Path) -> None:
    store = _indexed_store(tmp_path)
    env = _env(tmp_path, store)

    outcome = await _call(tmp_path, env, _write_call("testing"))

    assert outcome.result.outcome == "OK"
    assert (store.topics_dir("project") / "testing.md").read_text(encoding="utf-8") == (
        "- pytest 细节\n"
    )
    index = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")
    assert "- [测试](topics/testing.md) — pytest" in index
    read = await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})
    assert read.result.outcome == "OK"
    assert read.result.content == "- pytest 细节\n"


@pytest.mark.asyncio
async def test_write_replacing_a_topic_requires_read(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 旧正文\n"}
    )
    env = _env(tmp_path, store)
    before = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")

    outcome = await _call(tmp_path, env, _write_call("testing", content="- 新正文\n"))

    assert outcome.result.outcome == "WRITE_WITHOUT_READ"
    assert (store.topics_dir("project") / "testing.md").read_text(encoding="utf-8") == "- 旧正文\n"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == before


@pytest.mark.asyncio
async def test_write_replacing_after_read_updates_body_and_index_line(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — 旧摘要\n", {"testing": "- 旧正文\n"}
    )
    env = _env(tmp_path, store)
    await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})

    outcome = await _call(
        tmp_path,
        env,
        _write_call("testing", title="测试策略", summary="新摘要", content="- 新正文\n"),
    )

    assert outcome.result.outcome == "OK"
    assert (store.topics_dir("project") / "testing.md").read_text(encoding="utf-8") == "- 新正文\n"
    index = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")
    assert "- [测试策略](topics/testing.md) — 新摘要" in index
    assert "旧摘要" not in index


@pytest.mark.asyncio
async def test_write_after_external_topic_change_is_stale(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 旧正文\n"}
    )
    env = _env(tmp_path, store)
    await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})
    (store.topics_dir("project") / "testing.md").write_text("- 外部改\n", encoding="utf-8")

    outcome = await _call(tmp_path, env, _write_call("testing", content="- 新正文\n"))

    assert outcome.result.outcome == "STALE_EDIT"
    assert (store.topics_dir("project") / "testing.md").read_text(encoding="utf-8") == "- 外部改\n"


@pytest.mark.asyncio
async def test_write_index_capacity_is_checked_before_topic_write(tmp_path: Path) -> None:
    entries = f"- [已有](topics/existing.md) — {'x' * 4000}\n"
    store = _indexed_store(tmp_path, entries, {"existing": "x\n"})
    env = _env(tmp_path, store)
    before = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")

    outcome = await _call(tmp_path, env, _write_call("testing", summary="s" * 100))

    assert outcome.result.outcome == "MEMORY_FULL"
    assert not (store.topics_dir("project") / "testing.md").exists()
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == before


@pytest.mark.asyncio
async def test_write_in_flat_mode_is_not_indexed(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")

    outcome = await _call(tmp_path, env, _write_call("testing"))

    assert outcome.result.outcome == "MEMORY_NOT_INDEXED"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 一条\n"
    assert not (tmp_path / ".minihns" / "memory" / "topics").exists()


@pytest.mark.asyncio
async def test_bare_append_in_index_mode_is_rejected(tmp_path: Path) -> None:
    store = _indexed_store(tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "x\n"})
    env = _env(tmp_path, store)
    before = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "append", "scope": "project", "content": "- [新](topics/new.md) — y\n"},
    )

    assert outcome.result.outcome == "MEMORY_NOT_INDEXED"
    assert "write(topic" in outcome.result.content
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == before


@pytest.mark.asyncio
async def test_write_duplicate_title_is_rejected(tmp_path: Path) -> None:
    store = _indexed_store(tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "x\n"})
    env = _env(tmp_path, store)
    before = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")

    outcome = await _call(tmp_path, env, _write_call("testing-2", title="测试"))

    assert outcome.result.outcome == "MEMORY_DUPLICATE"
    assert not (store.topics_dir("project") / "testing-2.md").exists()
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == before


@pytest.mark.asyncio
async def test_write_rejects_multiline_title_or_summary(tmp_path: Path) -> None:
    env = _env(tmp_path, _indexed_store(tmp_path))

    multiline_title = await _call(tmp_path, env, _write_call("testing", title="甲\n乙"))
    multiline_summary = await _call(tmp_path, env, _write_call("testing", summary="甲\n乙"))

    assert multiline_title.result.outcome == "TOOL_ARGS_INVALID"
    assert multiline_summary.result.outcome == "TOOL_ARGS_INVALID"


@pytest.mark.asyncio
async def test_write_index_failure_leaves_an_orphan_topic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _indexed_store(tmp_path)
    env = _env(tmp_path, store)
    before = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")

    def boom(scope: str, text: str) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(store, "_write_index_text", boom)
    outcome = await _call(tmp_path, env, _write_call("testing"))

    assert outcome.result.outcome == "TOOL_IO_FAILED"
    assert "已写" in outcome.result.content
    assert "索引未更新" in outcome.result.content
    assert (store.topics_dir("project") / "testing.md").exists()
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == before


@pytest.mark.asyncio
async def test_delete_requires_read(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 正文\n"}
    )
    env = _env(tmp_path, store)
    before = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")

    outcome = await _call(
        tmp_path, env, {"action": "delete", "scope": "project", "topic": "testing"}
    )

    assert outcome.result.outcome == "WRITE_WITHOUT_READ"
    assert (store.topics_dir("project") / "testing.md").exists()
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == before


@pytest.mark.asyncio
async def test_delete_after_read_removes_index_line_and_file(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 正文\n"}
    )
    env = _env(tmp_path, store)
    await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})

    outcome = await _call(
        tmp_path, env, {"action": "delete", "scope": "project", "topic": "testing"}
    )

    assert outcome.result.outcome == "OK"
    assert not (store.topics_dir("project") / "testing.md").exists()
    index = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")
    assert INDEX_MARKER in index
    assert "topics/testing.md" not in index
    assert "project:testing" not in env.memory_state.last_read


@pytest.mark.asyncio
async def test_delete_after_external_change_is_stale(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 正文\n"}
    )
    env = _env(tmp_path, store)
    await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})
    (store.topics_dir("project") / "testing.md").write_text("- 外部改\n", encoding="utf-8")
    before = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")

    outcome = await _call(
        tmp_path, env, {"action": "delete", "scope": "project", "topic": "testing"}
    )

    assert outcome.result.outcome == "STALE_EDIT"
    assert (store.topics_dir("project") / "testing.md").read_text(encoding="utf-8") == "- 外部改\n"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == before


@pytest.mark.asyncio
async def test_delete_missing_topic_is_not_found(tmp_path: Path) -> None:
    env = _env(tmp_path, _indexed_store(tmp_path))

    outcome = await _call(tmp_path, env, {"action": "delete", "scope": "project", "topic": "gone"})

    assert outcome.result.outcome == "MEMORY_NOT_FOUND"


@pytest.mark.asyncio
async def test_delete_in_flat_mode_is_not_indexed(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")

    outcome = await _call(
        tmp_path, env, {"action": "delete", "scope": "project", "topic": "testing"}
    )

    assert outcome.result.outcome == "MEMORY_NOT_INDEXED"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 一条\n"


@pytest.mark.asyncio
async def test_delete_index_failure_has_no_side_effects(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 正文\n"}
    )
    env = _env(tmp_path, store)
    await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})
    before = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")

    def boom(scope: str, text: str) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(store, "_write_index_text", boom)
    outcome = await _call(
        tmp_path, env, {"action": "delete", "scope": "project", "topic": "testing"}
    )

    assert outcome.result.outcome == "TOOL_IO_FAILED"
    assert (store.topics_dir("project") / "testing.md").read_text(encoding="utf-8") == "- 正文\n"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == before


@pytest.mark.asyncio
async def test_delete_file_failure_leaves_an_orphan_and_can_retry(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 正文\n"}
    )
    env = _env(tmp_path, store)
    await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})
    topics = store.topics_dir("project")
    topics.chmod(0o555)
    try:
        outcome = await _call(
            tmp_path, env, {"action": "delete", "scope": "project", "topic": "testing"}
        )
    finally:
        topics.chmod(0o755)

    assert outcome.result.outcome == "TOOL_IO_FAILED"
    assert "索引已删" in outcome.result.content
    assert (topics / "testing.md").exists()
    assert "topics/testing.md" not in (tmp_path / "MEMORY.md").read_text(encoding="utf-8")

    retry = await _call(tmp_path, env, {"action": "delete", "scope": "project", "topic": "testing"})

    assert retry.result.outcome == "OK"
    assert not (topics / "testing.md").exists()


@pytest.mark.asyncio
async def test_append_to_topic_requires_read_topic(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 旧\n"}
    )
    env = _env(tmp_path, store)
    await _call(tmp_path, env, {"action": "read", "scope": "project"})

    outcome = await _call(
        tmp_path,
        env,
        {"action": "append", "scope": "project", "topic": "testing", "content": "- 新\n"},
    )

    assert outcome.result.outcome == "WRITE_WITHOUT_READ"
    assert (store.topics_dir("project") / "testing.md").read_text(encoding="utf-8") == "- 旧\n"


@pytest.mark.asyncio
async def test_append_to_topic_after_read_writes_body_and_keeps_the_index(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 旧\n"}
    )
    env = _env(tmp_path, store)
    await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})
    before = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "append", "scope": "project", "topic": "testing", "content": "- 新\n"},
    )

    assert outcome.result.outcome == "OK"
    assert (store.topics_dir("project") / "testing.md").read_text(
        encoding="utf-8"
    ) == "- 旧\n- 新\n"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == before

    again = await _call(
        tmp_path,
        env,
        {"action": "append", "scope": "project", "topic": "testing", "content": "- 再一条\n"},
    )

    assert again.result.outcome == "OK"
    assert (
        (store.topics_dir("project") / "testing.md")
        .read_text(encoding="utf-8")
        .endswith("- 再一条\n")
    )


@pytest.mark.asyncio
async def test_replace_in_topic_after_read_changes_the_body_only(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 旧\n"}
    )
    env = _env(tmp_path, store)
    await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})
    before = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {
            "action": "replace",
            "scope": "project",
            "topic": "testing",
            "old_string": "- 旧",
            "new_string": "- 新",
        },
    )

    assert outcome.result.outcome == "OK"
    assert (store.topics_dir("project") / "testing.md").read_text(encoding="utf-8") == "- 新\n"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == before


@pytest.mark.asyncio
async def test_topic_edit_after_external_change_is_stale(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 旧\n"}
    )
    env = _env(tmp_path, store)
    await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})
    (store.topics_dir("project") / "testing.md").write_text("- 外部改\n", encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "append", "scope": "project", "topic": "testing", "content": "- 新\n"},
    )

    assert outcome.result.outcome == "STALE_EDIT"
    assert (store.topics_dir("project") / "testing.md").read_text(encoding="utf-8") == "- 外部改\n"


@pytest.mark.asyncio
async def test_topic_edit_in_flat_mode_is_not_indexed(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "append", "scope": "project", "topic": "testing", "content": "- 新\n"},
    )

    assert outcome.result.outcome == "MEMORY_NOT_INDEXED"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 一条\n"


@pytest.mark.asyncio
async def test_append_to_topic_over_the_topic_budget_is_memory_full(tmp_path: Path) -> None:
    body = "x" * (TOPIC_BUDGET - 2) + "\n"
    store = _indexed_store(tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": body})
    env = _env(tmp_path, store)
    await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})

    outcome = await _call(
        tmp_path,
        env,
        {"action": "append", "scope": "project", "topic": "testing", "content": "- 新\n"},
    )

    assert outcome.result.outcome == "MEMORY_FULL"
    assert (store.topics_dir("project") / "testing.md").read_text(encoding="utf-8") == body


@pytest.mark.asyncio
async def test_a_file_tool_read_does_not_satisfy_the_topic_cas(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 旧\n"}
    )
    env = _env(
        tmp_path,
        store,
        registry=ToolRegistry([*file_tool_definitions(), *memory_tool_definitions()]),
    )
    topic_path = store.topics_dir("project") / "testing.md"

    read = await dispatch_call(
        tmp_path, "read", {"file_path": str(topic_path)}, registry=env.registry, session=env
    )
    outcome = await _call(
        tmp_path,
        env,
        {"action": "append", "scope": "project", "topic": "testing", "content": "- 新\n"},
    )

    assert read.result.outcome == "OK"
    assert outcome.result.outcome == "WRITE_WITHOUT_READ"
    assert topic_path.read_text(encoding="utf-8") == "- 旧\n"


# --- 索引模式：档位 / 审批 / 预算（MEM2 2.7） -------------------------------


@pytest.mark.asyncio
async def test_write_and_delete_are_denied_in_read_only(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 旧\n"}
    )
    env = _env(tmp_path, store)
    await _call(tmp_path, env, {"action": "read", "scope": "project", "topic": "testing"})

    write = await _call(tmp_path, env, _write_call("new-topic"), sandbox="read-only")
    delete = await _call(
        tmp_path,
        env,
        {"action": "delete", "scope": "project", "topic": "testing"},
        sandbox="read-only",
    )

    assert write.result.outcome == "DENIED_BY_FENCE"
    assert delete.result.outcome == "DENIED_BY_FENCE"
    assert not (store.topics_dir("project") / "new-topic.md").exists()
    assert (store.topics_dir("project") / "testing.md").exists()


@pytest.mark.asyncio
async def test_write_asks_in_ask_mode_and_plan_blocks_it(tmp_path: Path) -> None:
    store = _indexed_store(tmp_path)
    env = _env(tmp_path, store)

    asked = await _call(
        tmp_path, env, _write_call("testing"), approval="ask", approval_gate=_DenyGate()
    )
    planned = await _call(tmp_path, env, _write_call("testing"), plan_active=True)

    assert asked.result.outcome == "DENIED_BY_APPROVAL"
    assert planned.result.outcome == "DENIED_BY_PLAN"
    assert not (store.topics_dir("project") / "testing.md").exists()


@pytest.mark.asyncio
async def test_read_topic_is_allowed_in_read_only(tmp_path: Path) -> None:
    store = _indexed_store(
        tmp_path, "- [测试](topics/testing.md) — pytest\n", {"testing": "- 正文\n"}
    )
    env = _env(tmp_path, store)

    outcome = await _call(
        tmp_path,
        env,
        {"action": "read", "scope": "project", "topic": "testing"},
        sandbox="read-only",
    )

    assert outcome.result.outcome == "OK"


@pytest.mark.asyncio
async def test_write_over_the_topic_budget_is_memory_full(tmp_path: Path) -> None:
    store = _indexed_store(tmp_path)
    env = _env(tmp_path, store)

    outcome = await _call(tmp_path, env, _write_call("testing", content="x" * (TOPIC_BUDGET + 1)))

    assert outcome.result.outcome == "MEMORY_FULL"
    assert not (store.topics_dir("project") / "testing.md").exists()


@pytest.mark.asyncio
async def test_topic_write_reports_budget_and_warns_at_eighty_percent(tmp_path: Path) -> None:
    env = _env(tmp_path, _indexed_store(tmp_path))

    outcome = await _call(tmp_path, env, _write_call("testing", content="x" * 14000))

    assert outcome.result.outcome == "OK"
    assert "14000/16384 字节（85%）" in outcome.result.content
    assert "接近上限" in outcome.result.content


@pytest.mark.asyncio
async def test_write_refuses_a_33rd_index_entry(tmp_path: Path) -> None:
    entries = "".join(f"- [t{i}](topics/t{i}.md) — x\n" for i in range(32))
    store = _indexed_store(tmp_path, entries, {f"t{i}": "x\n" for i in range(32)})
    env = _env(tmp_path, store)
    before = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")

    outcome = await _call(tmp_path, env, _write_call("new-topic"))

    assert outcome.result.outcome == "MEMORY_FULL"
    assert not (store.topics_dir("project") / "new-topic.md").exists()
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == before


@pytest.mark.asyncio
async def test_duplicate_append_is_rejected(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 项目用 pnpm\n", encoding="utf-8")
    await _call(tmp_path, env, {"action": "read", "scope": "project"})

    outcome = await _call(
        tmp_path,
        env,
        {"action": "append", "scope": "project", "content": "- 项目用 pnpm\n"},
    )

    assert outcome.result.outcome == "MEMORY_DUPLICATE"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 项目用 pnpm\n"


@pytest.mark.asyncio
async def test_duplicate_multiline_block_is_rejected(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("甲\n乙\n", encoding="utf-8")
    await _call(tmp_path, env, {"action": "read", "scope": "project"})

    outcome = await _call(
        tmp_path, env, {"action": "append", "scope": "project", "content": "甲\n乙\n"}
    )

    assert outcome.result.outcome == "MEMORY_DUPLICATE"


@pytest.mark.asyncio
async def test_paraphrase_is_not_a_duplicate(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 项目用 pnpm\n", encoding="utf-8")
    await _call(tmp_path, env, {"action": "read", "scope": "project"})

    outcome = await _call(
        tmp_path,
        env,
        {"action": "append", "scope": "project", "content": "- 包管理器是 pnpm\n"},
    )

    assert outcome.result.outcome == "OK"


@pytest.mark.asyncio
async def test_write_reports_budget_and_warns_at_eighty_percent(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- " + "x" * 6997 + "\n", encoding="utf-8")
    await _call(tmp_path, env, {"action": "read", "scope": "project"})

    outcome = await _call(
        tmp_path, env, {"action": "append", "scope": "project", "content": "- 新事实\n"}
    )

    assert outcome.result.outcome == "OK"
    assert "（85%）" in outcome.result.content
    assert "接近上限" in outcome.result.content


@pytest.mark.asyncio
async def test_read_over_budget_adds_an_injection_hint(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- " + "x" * 8997 + "\n", encoding="utf-8")

    outcome = await _call(tmp_path, env, {"action": "read", "scope": "project"})

    assert outcome.result.outcome == "OK"
    assert "注入只含前 8192 字节" in outcome.result.content
    assert "search" in outcome.result.content


def test_tool_description_teaches_what_to_record() -> None:
    description = memory_tool_definitions()[0].description

    for phrase in ("隐性规则", "一行一条", "不记临时状态", "replace"):
        assert phrase in description
