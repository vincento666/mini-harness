"""`memory(action="consolidate")`：证据校验、批量原子性与审计（seam ②）。

证据只认当前会话日志里 `user/message` 与 `tool/result` 的 `content`；
`model/response` 不计入，防止模型先自述再引用。
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import cast

import pytest

from mini_harness.components import DEFAULT_COMPONENTS, bind_tool
from mini_harness.events import EventLog, EventRecord
from mini_harness.loop import SessionEnv
from mini_harness.loop.settings import SessionSettings
from mini_harness.memory import FileMemoryStore, MemoryState
from mini_harness.provider import Provider
from mini_harness.tools import ToolRegistry
from mini_harness.tools.memory import memory_tool_definitions
from tool_harness import dispatch_call

SESSION_ID = "s-consolidate"

#: 每条证据都超过 12 个码点，且正文里各只出现一次。
E_DEPENDENCY = "项目里用 pnpm 管理依赖，不要用 npm"
E_RELEASE = "项目不再需要旧的发布脚本 release.sh"


def _env(tmp_path: Path, *, session_id: str = SESSION_ID) -> SessionEnv:
    log = EventLog.create(tmp_path / "logs", session_id=session_id)
    assert isinstance(log, EventLog)
    store = FileMemoryStore(project=tmp_path / "MEMORY.md", user=tmp_path / "home" / "MEMORY.md")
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
        contracts_home=tmp_path / "home",
    )


def _seed(env: SessionEnv, *texts: str) -> None:
    for text in texts:
        record = env.log.append(
            "user/message", {"turn_id": "t1", "content": text, "source": {"kind": "user"}}
        )
        assert isinstance(record, EventRecord)


def _seed_tool_result(env: SessionEnv, text: str) -> None:
    record = env.log.append("tool/result", {"tool_call_id": "c1", "outcome": "OK", "content": text})
    assert isinstance(record, EventRecord)


def _op(action: str, *, evidence: str, reason: str = "整理记忆", **fields: object) -> dict:
    return {"action": action, **fields, "evidence": evidence, "reason": reason}


async def _consolidate(
    env: SessionEnv,
    operations: list[dict],
    *,
    scope: str = "project",
    **kwargs: object,
):
    arguments: dict[str, object] = {
        "action": "consolidate",
        "scope": scope,
        "operations": operations,
    }
    return await dispatch_call(
        env.settings.workspace,
        "memory",
        arguments,
        registry=env.components.tool,
        session=env,
        **kwargs,
    )


def _audit_dir(tmp_path: Path) -> Path:
    return tmp_path / "home" / "consolidations"


def _audit_file(tmp_path: Path) -> Path:
    return _audit_dir(tmp_path) / f"{SESSION_ID}.jsonl"


# --- 切片 1：证据 ---------------------------------------------------------


@pytest.mark.asyncio
async def test_evidence_from_user_message_allows_the_batch(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("- 项目用 npm\n", encoding="utf-8")
    _seed(env, E_DEPENDENCY)

    outcome = await _consolidate(
        env,
        [
            _op(
                "replace",
                old_string="- 项目用 npm",
                new_string="- 项目用 pnpm",
                evidence=E_DEPENDENCY,
            )
        ],
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 项目用 pnpm\n"


@pytest.mark.asyncio
async def test_evidence_from_tool_result_counts(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("- 旧发布脚本\n", encoding="utf-8")
    _seed_tool_result(env, E_RELEASE)

    outcome = await _consolidate(
        env, [_op("remove", old_string="- 旧发布脚本\n", evidence=E_RELEASE)]
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == ""


@pytest.mark.asyncio
async def test_missing_evidence_rejects_the_whole_batch(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("- 项目用 npm\n", encoding="utf-8")
    _seed(env, E_DEPENDENCY)

    outcome = await _consolidate(
        env,
        [
            _op(
                "replace",
                old_string="- 项目用 npm",
                new_string="- 项目用 pnpm",
                evidence=E_DEPENDENCY,
            ),
            _op("add", content="- 新条目\n", evidence="这句话从未在会话里出现过"),
        ],
    )

    assert outcome.result.outcome == "MEMORY_CONSOLIDATION_REJECTED"
    assert "第 2 项" in outcome.result.content
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 项目用 npm\n"
    assert not _audit_dir(tmp_path).exists()


@pytest.mark.asyncio
async def test_evidence_must_appear_exactly_once(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("", encoding="utf-8")
    _seed(env, f"{E_DEPENDENCY}；再说一遍：{E_DEPENDENCY}")

    outcome = await _consolidate(env, [_op("add", content="- 新条目\n", evidence=E_DEPENDENCY)])

    assert outcome.result.outcome == "MEMORY_CONSOLIDATION_REJECTED"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == ""
    assert not _audit_dir(tmp_path).exists()


@pytest.mark.asyncio
async def test_evidence_split_across_messages_is_not_a_match(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("", encoding="utf-8")
    _seed(env, "项目里用 pnpm", " 管理依赖，不要用 npm")

    outcome = await _consolidate(env, [_op("add", content="- 新条目\n", evidence=E_DEPENDENCY)])

    assert outcome.result.outcome == "MEMORY_CONSOLIDATION_REJECTED"
    assert not _audit_dir(tmp_path).exists()


@pytest.mark.asyncio
async def test_short_evidence_is_rejected_even_when_present(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("", encoding="utf-8")
    _seed(env, "短摘录")

    outcome = await _consolidate(env, [_op("add", content="- 新条目\n", evidence="短摘录")])

    assert outcome.result.outcome == "MEMORY_CONSOLIDATION_REJECTED"
    assert "第 1 项" in outcome.result.content
    assert not _audit_dir(tmp_path).exists()


@pytest.mark.asyncio
async def test_model_response_is_not_evidence(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("", encoding="utf-8")
    record = env.log.append(
        "model/response", {"turn_id": "t1", "content": E_DEPENDENCY, "step_id": "s1"}
    )
    assert isinstance(record, EventRecord)

    outcome = await _consolidate(env, [_op("add", content="- 新条目\n", evidence=E_DEPENDENCY)])

    assert outcome.result.outcome == "MEMORY_CONSOLIDATION_REJECTED"
    assert not _audit_dir(tmp_path).exists()


@pytest.mark.asyncio
async def test_compaction_summary_is_not_evidence(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("", encoding="utf-8")
    record = env.log.append(
        "model/response",
        {"turn_id": "t1", "content": E_DEPENDENCY, "purpose": "compaction"},
    )
    assert isinstance(record, EventRecord)

    outcome = await _consolidate(env, [_op("add", content="- 新条目\n", evidence=E_DEPENDENCY)])

    assert outcome.result.outcome == "MEMORY_CONSOLIDATION_REJECTED"
    assert not _audit_dir(tmp_path).exists()


@pytest.mark.asyncio
async def test_missing_log_is_an_io_failure(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("- 项目用 npm\n", encoding="utf-8")
    env.log.path.unlink()

    outcome = await _consolidate(
        env,
        [
            _op(
                "replace",
                old_string="- 项目用 npm",
                new_string="- 项目用 pnpm",
                evidence=E_DEPENDENCY,
            )
        ],
    )

    assert outcome.result.outcome == "TOOL_IO_FAILED"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 项目用 npm\n"
    assert not _audit_dir(tmp_path).exists()


@pytest.mark.asyncio
async def test_bad_log_line_is_an_io_failure(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("- 项目用 npm\n", encoding="utf-8")
    with env.log.path.open("a", encoding="utf-8") as handle:
        handle.write("{这不是 JSON\n")

    outcome = await _consolidate(
        env,
        [
            _op(
                "replace",
                old_string="- 项目用 npm",
                new_string="- 项目用 pnpm",
                evidence=E_DEPENDENCY,
            )
        ],
    )

    assert outcome.result.outcome == "TOOL_IO_FAILED"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 项目用 npm\n"
    assert not _audit_dir(tmp_path).exists()


# --- 切片 1：批量语义 -----------------------------------------------------


@pytest.mark.asyncio
async def test_operations_apply_in_order(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("", encoding="utf-8")
    _seed(env, E_DEPENDENCY)

    outcome = await _consolidate(
        env,
        [
            _op("add", content="- 先用 npm\n", evidence=E_DEPENDENCY),
            _op(
                "replace", old_string="- 先用 npm", new_string="- 先用 pnpm", evidence=E_DEPENDENCY
            ),
        ],
    )

    assert outcome.result.outcome == "OK"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 先用 pnpm\n"


@pytest.mark.asyncio
async def test_duplicate_add_rejects_the_whole_batch(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("- 已有一条\n", encoding="utf-8")
    _seed(env, E_DEPENDENCY)

    outcome = await _consolidate(env, [_op("add", content="- 已有一条\n", evidence=E_DEPENDENCY)])

    assert outcome.result.outcome == "MEMORY_CONSOLIDATION_REJECTED"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "- 已有一条\n"
    assert not _audit_dir(tmp_path).exists()


@pytest.mark.asyncio
async def test_replace_target_missing_rejects(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("甲\n", encoding="utf-8")
    _seed(env, E_DEPENDENCY)

    outcome = await _consolidate(
        env,
        [_op("replace", old_string="乙", new_string="丙", evidence=E_DEPENDENCY)],
    )

    assert outcome.result.outcome == "MEMORY_CONSOLIDATION_REJECTED"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "甲\n"


@pytest.mark.asyncio
async def test_replace_target_ambiguous_rejects(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("甲\n甲\n", encoding="utf-8")
    _seed(env, E_DEPENDENCY)

    outcome = await _consolidate(
        env,
        [_op("replace", old_string="甲", new_string="乙", evidence=E_DEPENDENCY)],
    )

    assert outcome.result.outcome == "MEMORY_CONSOLIDATION_REJECTED"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "甲\n甲\n"


@pytest.mark.asyncio
async def test_remove_target_missing_rejects(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("甲\n", encoding="utf-8")
    _seed(env, E_DEPENDENCY)

    outcome = await _consolidate(env, [_op("remove", old_string="乙", evidence=E_DEPENDENCY)])

    assert outcome.result.outcome == "MEMORY_CONSOLIDATION_REJECTED"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "甲\n"


@pytest.mark.asyncio
async def test_remove_target_ambiguous_rejects(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("甲\n甲\n", encoding="utf-8")
    _seed(env, E_DEPENDENCY)

    outcome = await _consolidate(env, [_op("remove", old_string="甲", evidence=E_DEPENDENCY)])

    assert outcome.result.outcome == "MEMORY_CONSOLIDATION_REJECTED"
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "甲\n甲\n"


@pytest.mark.asyncio
async def test_second_operation_failure_leaves_first_unapplied(tmp_path: Path) -> None:
    env = _env(tmp_path)
    (tmp_path / "MEMORY.md").write_text("甲\n乙\n", encoding="utf-8")
    _seed(env, E_DEPENDENCY, E_RELEASE)

    outcome = await _consolidate(
        env,
        [
            _op("replace", old_string="乙", new_string="丙", evidence=E_RELEASE),
            _op("remove", old_string="丁", evidence=E_DEPENDENCY),
        ],
    )

    assert outcome.result.outcome == "MEMORY_CONSOLIDATION_REJECTED"
    assert "第 2 项" in outcome.result.content
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "甲\n乙\n"
    assert not _audit_dir(tmp_path).exists()


class _RecordingStore(FileMemoryStore):
    """记下每次写：证明「无变化」与失败路径都没有落盘。"""

    def __init__(self, *, project: Path, user: Path) -> None:
        super().__init__(project=project, user=user)
        self.writes: list[tuple[str, str]] = []

    def write(self, scope: str, content: str, *, enforce_budget: bool = True) -> None:
        self.writes.append((scope, content))
        super().write(scope, content, enforce_budget=enforce_budget)


@pytest.mark.asyncio
async def test_no_change_is_ok_without_write(tmp_path: Path) -> None:
    log = EventLog.create(tmp_path / "logs", session_id=SESSION_ID)
    assert isinstance(log, EventLog)
    store = _RecordingStore(project=tmp_path / "MEMORY.md", user=tmp_path / "home" / "MEMORY.md")
    (tmp_path / "MEMORY.md").write_text("甲\n", encoding="utf-8")
    settings = SessionSettings(
        workspace=tmp_path,
        provider_name="mock",
        max_steps=4,
        sandbox="workspace-write",
        approval="auto",
    )
    env = SessionEnv(
        provider=cast(Provider, None),
        log=log,
        settings=settings,
        components=replace(
            bind_tool(DEFAULT_COMPONENTS, ToolRegistry(memory_tool_definitions())),
            memory=store,
        ),
        memory_state=MemoryState(),
        contracts_home=tmp_path / "home",
    )
    _seed(env, E_DEPENDENCY)

    outcome = await _consolidate(
        env, [_op("replace", old_string="甲", new_string="甲", evidence=E_DEPENDENCY)]
    )

    assert outcome.result.outcome == "OK"
    assert "未产生变化" in outcome.result.content
    assert store.writes == []
    assert not _audit_dir(tmp_path).exists()
