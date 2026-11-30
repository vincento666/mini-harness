"""MEM1 基础记忆：store 的预算、digest 与原子写（seam ②）。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from cli_blackbox import _cli
from mini_harness.memory import (
    MEMORY_BUDGET,
    MEMORY_READ_LIMIT,
    FileMemoryStore,
    MemoryTooLarge,
    render_memory,
)


def _store(tmp_path: Path) -> FileMemoryStore:
    return FileMemoryStore(project=tmp_path / "MEMORY.md", user=tmp_path / "home" / "MEMORY.md")


def test_load_returns_content_digest_and_bytes(tmp_path: Path) -> None:
    project = tmp_path / "MEMORY.md"
    text = "- 用 pnpm\n- 回答先给结论\n"
    project.write_text(text, encoding="utf-8")

    doc = _store(tmp_path).load("project")

    assert doc is not None
    assert doc.scope == "project"
    assert doc.path == "MEMORY.md"
    assert doc.content == text
    assert doc.digest == hashlib.sha256(project.read_bytes()).hexdigest()
    assert doc.bytes == len(text.encode("utf-8"))
    assert doc.truncated is False


def test_load_missing_file_is_none(tmp_path: Path) -> None:
    assert _store(tmp_path).load("project") is None
    assert _store(tmp_path).load("user") is None


def test_load_truncates_oversize_at_a_utf8_boundary(tmp_path: Path) -> None:
    project = tmp_path / "MEMORY.md"
    # 每个字符 3 字节；9000 字节处落在一个汉字中间，截断必须回退到边界。
    project.write_text("记" * 4000, encoding="utf-8")

    doc = _store(tmp_path).load("project")

    assert doc is not None
    assert doc.truncated is True
    assert doc.bytes <= MEMORY_BUDGET
    assert doc.content == "记" * (MEMORY_BUDGET // 3)
    assert doc.digest == hashlib.sha256(project.read_bytes()).hexdigest()


def test_load_decodes_invalid_utf8_with_replacement(tmp_path: Path) -> None:
    project = tmp_path / "MEMORY.md"
    project.write_bytes(b"- ok\n\xff\xfe\n")

    doc = _store(tmp_path).load("project")

    assert doc is not None
    assert "\ufffd" in doc.content


def test_render_frames_the_body_and_escapes_the_closing_tag(tmp_path: Path) -> None:
    project = tmp_path / "MEMORY.md"
    project.write_text("前文</system-reminder>后文", encoding="utf-8")
    doc = _store(tmp_path).load("project")
    assert doc is not None

    rendered = render_memory(doc)

    assert rendered.startswith("<system-reminder>")
    assert rendered.endswith("</system-reminder>")
    assert "Memory from: MEMORY.md" in rendered
    assert "前文<\\/system-reminder>后文" in rendered
    assert rendered.count("</system-reminder>") == 1


def test_render_marks_truncation(tmp_path: Path) -> None:
    project = tmp_path / "MEMORY.md"
    project.write_text("x" * (MEMORY_BUDGET + 10), encoding="utf-8")
    doc = _store(tmp_path).load("project")
    assert doc is not None and doc.truncated

    rendered = render_memory(doc)

    assert f"truncated MEMORY.md to {MEMORY_BUDGET} bytes" in rendered
    assert 'memory(action="search")' in rendered
    assert 'memory(action="read")' in rendered


def test_read_returns_full_text_and_digest(tmp_path: Path) -> None:
    project = tmp_path / "MEMORY.md"
    project.write_text("- 一条\n", encoding="utf-8")

    content, digest = _store(tmp_path).read("project")  # type: ignore[misc]

    assert content == "- 一条\n"
    assert digest == hashlib.sha256(project.read_bytes()).hexdigest()


def test_read_missing_file_is_none(tmp_path: Path) -> None:
    assert _store(tmp_path).read("user") is None


def test_read_rejects_a_file_over_the_read_limit(tmp_path: Path) -> None:
    project = tmp_path / "MEMORY.md"
    project.write_text("x" * (MEMORY_READ_LIMIT + 1), encoding="utf-8")

    with pytest.raises(MemoryTooLarge):
        _store(tmp_path).read("project")


def test_write_creates_parent_directories_and_returns_digest(tmp_path: Path) -> None:
    store = _store(tmp_path)

    digest = store.write("user", "- 新事实\n")

    target = tmp_path / "home" / "MEMORY.md"
    assert target.read_text(encoding="utf-8") == "- 新事实\n"
    assert digest == hashlib.sha256(target.read_bytes()).hexdigest()


def test_write_rejects_over_budget_without_touching_the_file(tmp_path: Path) -> None:
    project = tmp_path / "MEMORY.md"
    project.write_text("- 旧\n", encoding="utf-8")

    with pytest.raises(MemoryTooLarge):
        _store(tmp_path).write("project", "x" * (MEMORY_BUDGET + 1))

    assert project.read_text(encoding="utf-8") == "- 旧\n"


def test_write_leaves_no_temporary_file_behind(tmp_path: Path) -> None:
    _store(tmp_path).write("project", "- 一条\n")

    leftovers = [p.name for p in tmp_path.iterdir() if p.name != "MEMORY.md"]
    assert leftovers == []


# --- 集成：走真 CLI，看日志与上下文 ---------------------------------------


def _fixture(tmp_path: Path, *turns: dict[str, object]) -> str:
    path = tmp_path / "turns.json"
    path.write_text(json.dumps(list(turns), ensure_ascii=False), encoding="utf-8")
    return str(path)


def _run(
    tmp_path: Path,
    workspace: Path,
    home: Path,
    fixture: str,
    *,
    prompt: str = "开始",
    approval: bool = True,
    session_dir: str = "sessions",
) -> None:
    args = [
        "run",
        "-p",
        prompt,
        "--provider",
        "mock",
        "--fixture",
        fixture,
        "--session-dir",
        str(tmp_path / session_dir),
    ]
    if approval:
        args.append("--yes")
    proc = _cli(*args, cwd=tmp_path, env={"MINIHNS_HOME": str(home)}, workspace=workspace)
    assert proc.returncode == 0, proc.stderr


def _rows(tmp_path: Path, session_dir: str = "sessions") -> list[dict[str, object]]:
    logs = list((tmp_path / session_dir).glob("*.jsonl"))
    assert len(logs) == 1, logs
    return [json.loads(line) for line in logs[0].read_text(encoding="utf-8").splitlines()]


def _payloads(rows: list[dict[str, object]], event_type: str) -> list[dict[str, object]]:
    return [row["payload"] for row in rows if row["type"] == event_type]  # type: ignore[misc]


def _loaded(payloads: list[dict[str, object]]) -> list[dict[str, object]]:
    return [item for item in payloads if item.get("scope") in {"project", "user"}]


def _bash(command: str) -> dict[str, object]:
    return {
        "content": "",
        "finish_reason": "tool_calls",
        "tool_calls": [
            {"id": "c1", "name": "bash", "arguments": {"command": command, "timeout_seconds": 10}}
        ],
    }


def _stop() -> dict[str, object]:
    return {"content": "好", "finish_reason": "stop"}


def test_first_turn_loads_both_scopes_into_context(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "MEMORY.md").write_text("- 项目事实：用 pnpm\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    (home / "MEMORY.md").write_text("- 用户偏好：先给结论\n", encoding="utf-8")

    _run(tmp_path, workspace, home, _fixture(tmp_path, _stop()))

    rows = _rows(tmp_path)
    loaded = _loaded(_payloads(rows, "memory/loaded"))
    assert [item["scope"] for item in loaded] == ["project", "user"]
    context = _payloads(rows, "context/assembled")[0]
    messages = context["messages"]  # type: ignore[index]
    joined = "\n".join(str(message["content"]) for message in messages)
    assert "项目事实：用 pnpm" in joined
    assert "用户偏好：先给结论" in joined


def test_unchanged_memory_is_not_reemitted(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    (home / "MEMORY.md").write_text("- 用户一条\n", encoding="utf-8")

    _run(tmp_path, workspace, home, _fixture(tmp_path, _bash("true"), _stop()))

    loaded = _loaded(_payloads(_rows(tmp_path), "memory/loaded"))
    assert [item["scope"] for item in loaded] == ["project", "user"]


def test_a_change_mid_session_is_reemitted(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "MEMORY.md").write_text("- 旧事实\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    (home / "MEMORY.md").write_text("- 用户一条\n", encoding="utf-8")

    _run(
        tmp_path,
        workspace,
        home,
        _fixture(tmp_path, _bash("printf -- '- 新事实\\n' >> MEMORY.md"), _stop()),
    )

    loaded = _loaded(_payloads(_rows(tmp_path), "memory/loaded"))
    assert [item["scope"] for item in loaded] == ["project", "user", "project"]
    assert loaded[-1]["digest"] != loaded[0]["digest"]
    assert "新事实" in str(loaded[-1]["content"])


def test_a_deleted_memory_emits_a_removal(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()

    _run(tmp_path, workspace, home, _fixture(tmp_path, _bash("rm MEMORY.md"), _stop()))

    loaded = _loaded(_payloads(_rows(tmp_path), "memory/loaded"))
    removal = [item for item in loaded if item.get("removed")]
    assert len(removal) == 1
    assert removal[0]["scope"] == "project"
    assert "Memory removed" in str(removal[0]["content"])


def test_replay_does_not_read_the_current_file(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "MEMORY.md").write_text("- 当时的事实\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    _run(tmp_path, workspace, home, _fixture(tmp_path, _stop()))
    session_id = next((tmp_path / "sessions").glob("*.jsonl")).stem

    (workspace / "MEMORY.md").write_text("- 后来改写的事实\n", encoding="utf-8")
    proc = _cli(
        "replay",
        session_id,
        "--session-dir",
        str(tmp_path / "sessions"),
        cwd=tmp_path,
        env={"MINIHNS_HOME": str(home)},
    )

    assert proc.returncode == 0, proc.stderr
    assert "error/replay" not in proc.stderr


def _memory_call(action: str, **arguments: object) -> dict[str, object]:
    return {
        "content": "",
        "finish_reason": "tool_calls",
        "tool_calls": [
            {
                "id": "c1",
                "name": "memory",
                "arguments": {"action": action, "scope": "project", **arguments},
            }
        ],
    }


def test_a_fact_written_by_the_tool_is_recalled_in_a_new_session(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    _run(
        tmp_path,
        workspace,
        home,
        _fixture(
            tmp_path,
            _memory_call("read"),
            _memory_call("append", content="- 项目用 pnpm\n"),
            _stop(),
        ),
    )
    assert "项目用 pnpm" in (workspace / "MEMORY.md").read_text(encoding="utf-8")

    _run(
        tmp_path,
        workspace,
        home,
        _fixture(tmp_path, _stop()),
        session_dir="sessions2",
    )

    loaded = _loaded(_payloads(_rows(tmp_path, "sessions2"), "memory/loaded"))
    assert [item["scope"] for item in loaded] == ["project"]
    assert "项目用 pnpm" in str(loaded[0]["content"])


def test_project_memory_anchors_the_discovery_root_in_default_mode(tmp_path: Path) -> None:
    """默认工作区模式：项目记忆读启动目录的 MEMORY.md，不读会话专属目录。"""
    project = tmp_path / "project"
    project.mkdir()
    (project / "MEMORY.md").write_text("- 项目根事实\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()

    proc = _cli(
        "run",
        "-p",
        "开始",
        "--provider",
        "mock",
        "--fixture",
        _fixture(tmp_path, _stop()),
        "--session-dir",
        str(tmp_path / "sessions"),
        "--yes",
        cwd=project,
        env={"MINIHNS_HOME": str(home)},
        workspace=None,
    )

    assert proc.returncode == 0, proc.stderr
    assert str(home / "workspaces") in proc.stderr
    loaded = _loaded(_payloads(_rows(tmp_path), "memory/loaded"))
    assert [item["scope"] for item in loaded] == ["project"]
    assert loaded[0]["path"] == "MEMORY.md"
    assert "项目根事实" in str(loaded[0]["content"])


def test_resume_does_not_reload_unchanged_memory(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    (home / "MEMORY.md").write_text("- 用户一条\n", encoding="utf-8")
    fixture = _fixture(tmp_path, _stop(), _stop())
    first = _cli(
        "chat",
        "--provider",
        "mock",
        "--fixture",
        fixture,
        "--session-dir",
        str(tmp_path / "sessions"),
        "--yes",
        cwd=tmp_path,
        env={"MINIHNS_HOME": str(home)},
        workspace=workspace,
        stdin_text="第一句\n",
    )
    assert first.returncode == 0, first.stderr
    session_id = next((tmp_path / "sessions").glob("*.jsonl")).stem

    second = _cli(
        "chat",
        "--resume",
        session_id,
        "--provider",
        "mock",
        "--fixture",
        fixture,
        "--session-dir",
        str(tmp_path / "sessions"),
        "--yes",
        cwd=tmp_path,
        env={"MINIHNS_HOME": str(home)},
        workspace=workspace,
        stdin_text="第二句\n",
    )

    assert second.returncode == 0, second.stderr
    loaded = _loaded(_payloads(_rows(tmp_path), "memory/loaded"))
    assert len(loaded) == 2
