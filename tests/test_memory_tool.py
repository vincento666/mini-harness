"""`memory` 工具（薄化）：add / replace / remove、字符上限与档位约束（seam ② / ①）。"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import cast

import pytest

from mini_harness.components import DEFAULT_COMPONENTS, ComponentInfo, MemoryStore, bind_tool
from mini_harness.events import EventLog
from mini_harness.events.reader import read_events
from mini_harness.loop import SessionEnv
from mini_harness.loop.settings import SessionSettings
from mini_harness.loop.turn_loop import _maybe_emit_memory
from mini_harness.memory import (
    PROJECT_CHAR_LIMIT,
    USER_CHAR_LIMIT,
    FileMemoryStore,
    MemoryDocument,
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


class _ApproveGate:
    """批准并记下问过哪些工具：计划模式下的记忆写入只受审批约束。"""

    def __init__(self) -> None:
        self.asked: list[str] = []

    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> ApprovalDecision:
        self.asked.append(tool_name)
        return "APPROVED"


def _store(tmp_path: Path) -> FileMemoryStore:
    return FileMemoryStore(project=tmp_path / "MEMORY.md", user=tmp_path / "home" / "MEMORY.md")


class _DictMemoryStore:
    """只记在进程内的 fake store：证明写入走组件而不是默认文件。"""

    def __init__(self) -> None:
        self.data: dict[str, str] = {}
        self.info = ComponentInfo("memory/dict", "test", "deadbeef0000")

    def load(self, scope: str) -> MemoryDocument | None:
        return None

    def read(self, scope: str) -> str | None:
        return self.data.get(scope)

    def write(self, scope: str, content: str, *, enforce_budget: bool = True) -> None:
        self.data[scope] = content

    def display(self, scope: str) -> str:
        return scope


def _env(tmp_path: Path, store: MemoryStore) -> SessionEnv:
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
        registry=env.components.tool,
        session=env,
        plan_active=plan_active,
        approval_gate=approval_gate,  # type: ignore[arg-type]
    )


@pytest.mark.asyncio
async def test_memory_tool_writes_through_component_store(tmp_path: Path) -> None:
    store = _DictMemoryStore()
    env = _env(tmp_path, store)

    outcome = await _call(
        tmp_path, env, {"action": "add", "scope": "project", "content": "- 组件存储\n"}
    )

    assert outcome.result.outcome == "OK"
    assert store.data["project"] == "- 组件存储\n"
    assert not (tmp_path / "MEMORY.md").exists()


@pytest.mark.asyncio
async def test_add_appends_without_prior_read(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 旧\n", encoding="utf-8")

    outcome = await _call(tmp_path, env, {"action": "add", "scope": "project", "content": "- 新\n"})

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 旧\n- 新\n"
    assert f"/{PROJECT_CHAR_LIMIT} 字符" in outcome.result.content


@pytest.mark.asyncio
async def test_add_exact_duplicate_is_rejected(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 项目用 pnpm\n", encoding="utf-8", newline="\n")

    outcome = await _call(
        tmp_path, env, {"action": "add", "scope": "project", "content": "- 项目用 pnpm\n"}
    )

    assert outcome.result.outcome == "MEMORY_DUPLICATE"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 项目用 pnpm\n"


@pytest.mark.asyncio
async def test_add_user_scope_writes_the_home_file(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path, env, {"action": "add", "scope": "user", "content": "- 先给结论\n"}
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "home" / "MEMORY.md").read_text(encoding="utf-8") == "- 先给结论\n"


@pytest.mark.asyncio
async def test_replace_unique_target_swaps_once(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("甲\n乙\n", encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "replace", "scope": "project", "old_string": "乙", "new_string": "丙"},
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "甲\n丙\n"


@pytest.mark.asyncio
async def test_replace_zero_occurrences_is_not_found(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("甲\n乙\n", encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "replace", "scope": "project", "old_string": "丙", "new_string": "丁"},
    )

    assert outcome.result.outcome == "EDIT_TARGET_NOT_FOUND"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "甲\n乙\n"


@pytest.mark.asyncio
async def test_replace_multiple_occurrences_is_ambiguous(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("甲\n甲\n", encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "replace", "scope": "project", "old_string": "甲", "new_string": "乙"},
    )

    assert outcome.result.outcome == "EDIT_TARGET_AMBIGUOUS"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "甲\n甲\n"


@pytest.mark.asyncio
async def test_replace_with_empty_new_string_is_allowed(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("甲\n乙\n", encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "replace", "scope": "project", "old_string": "乙", "new_string": ""},
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "甲\n\n"


@pytest.mark.asyncio
async def test_remove_deletes_the_unique_substring(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 甲\n- 乙\n", encoding="utf-8", newline="\n")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "remove", "scope": "project", "old_string": "- 乙\n"},
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 甲\n"


@pytest.mark.asyncio
async def test_remove_whole_line_without_newline_leaves_no_blank(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 甲\n- 乙\n", encoding="utf-8", newline="\n")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "remove", "scope": "project", "old_string": "- 乙"},
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 甲\n"


@pytest.mark.asyncio
async def test_remove_only_line_leaves_empty_file(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("甲\n", encoding="utf-8", newline="\n")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "remove", "scope": "project", "old_string": "甲"},
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == ""


@pytest.mark.asyncio
async def test_remove_mid_line_substring_keeps_bytes_around_it(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("前缀甲后缀\n", encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "remove", "scope": "project", "old_string": "甲"},
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "前缀后缀\n"


@pytest.mark.asyncio
async def test_remove_missing_is_not_found(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 甲\n", encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "remove", "scope": "project", "old_string": "- 乙\n"},
    )

    assert outcome.result.outcome == "EDIT_TARGET_NOT_FOUND"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 甲\n"


@pytest.mark.asyncio
async def test_project_over_budget_is_memory_full(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("x" * PROJECT_CHAR_LIMIT, encoding="utf-8")

    outcome = await _call(tmp_path, env, {"action": "add", "scope": "project", "content": "- 新\n"})

    assert outcome.result.outcome == "MEMORY_FULL"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "x" * PROJECT_CHAR_LIMIT


@pytest.mark.asyncio
async def test_user_budget_is_1375_characters(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    user = tmp_path / "home" / "MEMORY.md"
    user.parent.mkdir()
    user.write_text("x" * USER_CHAR_LIMIT, encoding="utf-8")

    outcome = await _call(tmp_path, env, {"action": "add", "scope": "user", "content": "- 新\n"})

    assert outcome.result.outcome == "MEMORY_FULL"
    assert user.read_text(encoding="utf-8") == "x" * USER_CHAR_LIMIT


@pytest.mark.asyncio
async def test_remove_can_shrink_an_oversize_file(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("A" + "x" * (PROJECT_CHAR_LIMIT + 9), encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "remove", "scope": "project", "old_string": "A"},
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "x" * (PROJECT_CHAR_LIMIT + 9)


@pytest.mark.asyncio
async def test_read_only_sandbox_denies_the_write(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))

    outcome = await _call(
        tmp_path,
        env,
        {"action": "add", "scope": "project", "content": "- 新\n"},
        sandbox="read-only",
    )

    assert outcome.result.outcome == "DENIED_BY_FENCE"
    assert outcome.fence_code == "SANDBOX_DENIES_WRITE"
    assert not (tmp_path / "MEMORY.md").exists()


@pytest.mark.asyncio
async def test_ask_mode_and_denied_gate_rejects_the_write(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("甲\n", encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "replace", "scope": "project", "old_string": "甲", "new_string": "乙"},
        approval="ask",
        approval_gate=_DenyGate(),
    )

    assert outcome.result.outcome == "DENIED_BY_APPROVAL"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "甲\n"


@pytest.mark.asyncio
async def test_plan_mode_leaves_the_memory_write_to_the_sandbox(tmp_path: Path) -> None:
    """A 案：计划模式不额外拒记忆写入，`read-only` 档位照旧拒（`SANDBOX_DENIES_WRITE`）。"""
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("甲\n", encoding="utf-8")

    outcome = await _call(
        tmp_path,
        env,
        {"action": "remove", "scope": "project", "old_string": "甲"},
        plan_active=True,
        sandbox="read-only",
    )

    assert outcome.result.outcome == "DENIED_BY_FENCE"
    assert outcome.fence_code == "SANDBOX_DENIES_WRITE"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "甲\n"


@pytest.mark.asyncio
async def test_plan_mode_asks_before_writing_memory(tmp_path: Path) -> None:
    """计划模式 + `approval=ask`：先问人，批准后写入成功，结果不是 `DENIED_BY_PLAN`。"""
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("甲\n", encoding="utf-8", newline="\n")
    gate = _ApproveGate()

    outcome = await _call(
        tmp_path,
        env,
        {"action": "remove", "scope": "project", "old_string": "甲"},
        plan_active=True,
        approval="ask",
        approval_gate=gate,
    )

    assert gate.asked == ["memory"]
    assert outcome.result.outcome == "OK", outcome.result.content
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == ""


@pytest.mark.asyncio
async def test_missing_arguments_are_rejected(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))

    add = await _call(tmp_path, env, {"action": "add", "scope": "project"})
    replace = await _call(
        tmp_path, env, {"action": "replace", "scope": "project", "old_string": "甲"}
    )
    remove = await _call(tmp_path, env, {"action": "remove", "scope": "project"})
    unknown = await _call(tmp_path, env, {"action": "read", "scope": "project"})

    assert add.result.outcome == "TOOL_ARGS_INVALID"
    assert replace.result.outcome == "TOOL_ARGS_INVALID"
    assert remove.result.outcome == "TOOL_ARGS_INVALID"
    assert unknown.result.outcome == "TOOL_ARGS_INVALID"


@pytest.mark.asyncio
async def test_eighty_percent_hint(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))

    payload = "x" * (PROJECT_CHAR_LIMIT * 4 // 5)
    outcome = await _call(tmp_path, env, {"action": "add", "scope": "project", "content": payload})

    assert outcome.result.outcome == "OK"
    assert "接近上限" in outcome.result.content
    assert "consolidate 或 remove" in outcome.result.content


def _loaded(env: SessionEnv) -> list[object]:
    events = read_events(env.log.path)
    assert not isinstance(events, Exception)
    return [event for event in events if event.type == "memory/loaded"]


def test_injection_is_frozen_and_shadow_reemits_current_file(tmp_path: Path) -> None:
    env = _env(tmp_path, _store(tmp_path))
    (tmp_path / "MEMORY.md").write_text("- 旧\n", encoding="utf-8")

    assert _maybe_emit_memory(env, "t1") is None
    first = _loaded(env)
    assert len(first) == 1
    assert "- 旧" in str(first[0].payload["content"])  # type: ignore[attr-defined]

    (tmp_path / "MEMORY.md").write_text("- 新\n", encoding="utf-8")
    assert _maybe_emit_memory(env, "t2") is None
    assert len(_loaded(env)) == 1

    seq = first[0].seq  # type: ignore[attr-defined]
    env.log.append(
        "compaction/summary",
        {
            "turn_id": "t2",
            "shadowed_range": {"start": seq, "end": seq},
            "content": "summary",
        },
    )
    assert _maybe_emit_memory(env, "t3") is None
    second = _loaded(env)
    assert len(second) == 2
    assert "- 新" in str(second[-1].payload["content"])  # type: ignore[attr-defined]
