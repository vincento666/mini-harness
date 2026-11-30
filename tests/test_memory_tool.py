"""`memory` 工具（MEM1）：固定 scope、CAS、预算与档位/计划约束（seam ②）。"""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest

from mini_harness.events import EventLog
from mini_harness.loop import SessionEnv
from mini_harness.loop.settings import SessionSettings
from mini_harness.memory import (
    MEMORY_BUDGET,
    MEMORY_READ_LIMIT,
    MEMORY_SEARCH_LIMIT,
    FileMemoryStore,
    MemoryState,
)
from mini_harness.provider import Provider
from mini_harness.tools import ToolRegistry
from mini_harness.tools.fences import ApprovalDecision
from mini_harness.tools.memory import memory_tool_definitions
from tool_harness import dispatch_call


class _DenyGate:
    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> ApprovalDecision:
        return "DENIED"


def _store(tmp_path: Path) -> FileMemoryStore:
    return FileMemoryStore(project=tmp_path / "MEMORY.md", user=tmp_path / "home" / "MEMORY.md")


def _env(tmp_path: Path, store: FileMemoryStore) -> SessionEnv:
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
        registry=ToolRegistry(memory_tool_definitions()),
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
