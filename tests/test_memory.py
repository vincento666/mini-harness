"""记忆 store：字符上限、digest、原子写与冻结注入（seam ③ / ①）。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from cli_blackbox import _cli
from mini_harness.components import config_hash
from mini_harness.memory import (
    PROJECT_CHAR_LIMIT,
    USER_CHAR_LIMIT,
    FileMemoryStore,
    MemoryTooLarge,
    render_memory,
)


def _store(tmp_path: Path) -> FileMemoryStore:
    return FileMemoryStore(project=tmp_path / "MEMORY.md", user=tmp_path / "home" / "MEMORY.md")


def test_budgets_are_pinned_to_the_spec_values() -> None:
    assert PROJECT_CHAR_LIMIT == 2200
    assert USER_CHAR_LIMIT == 1375


def test_file_store_info_hash_covers_both_budgets(tmp_path: Path) -> None:
    info = _store(tmp_path).info

    assert info.id == "memory/file"
    assert info.config_hash == config_hash(
        {"project_limit": PROJECT_CHAR_LIMIT, "user_limit": USER_CHAR_LIMIT}
    )


def test_load_returns_content_digest_and_bytes(tmp_path: Path) -> None:
    project = tmp_path / "MEMORY.md"
    text = "- 用 pnpm\n- 回答先给结论\n"
    # 记忆是字节忠实的（digest 算原文、content 是解出来的原文），fixture 必须钉死 LF：
    # `write_text` 在 Windows 上默认把 `\n` 翻成 `\r\n`，那就换了一份文件。
    project.write_text(text, encoding="utf-8", newline="\n")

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


def test_project_load_truncates_at_character_limit(tmp_path: Path) -> None:
    project = tmp_path / "MEMORY.md"
    project.write_text("记" * (PROJECT_CHAR_LIMIT + 10), encoding="utf-8")

    doc = _store(tmp_path).load("project")

    assert doc is not None
    assert doc.truncated is True
    assert doc.content == "记" * PROJECT_CHAR_LIMIT
    assert doc.bytes == PROJECT_CHAR_LIMIT * 3
    assert doc.digest == hashlib.sha256(project.read_bytes()).hexdigest()


def test_user_load_truncates_at_character_limit(tmp_path: Path) -> None:
    user = tmp_path / "home" / "MEMORY.md"
    user.parent.mkdir()
    user.write_text("x" * (USER_CHAR_LIMIT + 1), encoding="utf-8")

    doc = _store(tmp_path).load("user")

    assert doc is not None
    assert doc.truncated is True
    assert doc.content == "x" * USER_CHAR_LIMIT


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


def test_render_marks_truncation_without_read_or_search_hints(tmp_path: Path) -> None:
    project = tmp_path / "MEMORY.md"
    project.write_text("x" * (PROJECT_CHAR_LIMIT + 10), encoding="utf-8")
    doc = _store(tmp_path).load("project")
    assert doc is not None and doc.truncated

    rendered = render_memory(doc)

    assert f"truncated MEMORY.md to {PROJECT_CHAR_LIMIT} characters" in rendered
    assert 'memory(action="remove")' in rendered
    assert 'memory(action="search")' not in rendered
    assert 'memory(action="read")' not in rendered
    assert "Memory dir" not in rendered


def test_read_returns_full_text(tmp_path: Path) -> None:
    project = tmp_path / "MEMORY.md"
    project.write_text("- 一条\n", encoding="utf-8", newline="\n")

    assert _store(tmp_path).read("project") == "- 一条\n"


def test_read_missing_file_is_none(tmp_path: Path) -> None:
    assert _store(tmp_path).read("user") is None


def test_write_creates_parent_directories(tmp_path: Path) -> None:
    _store(tmp_path).write("user", "- 新事实\n")

    target = tmp_path / "home" / "MEMORY.md"
    assert target.read_text(encoding="utf-8") == "- 新事实\n"


def test_write_rejects_over_budget_without_touching_the_file(tmp_path: Path) -> None:
    project = tmp_path / "MEMORY.md"
    project.write_text("- 旧\n", encoding="utf-8")

    with pytest.raises(MemoryTooLarge):
        _store(tmp_path).write("project", "x" * (PROJECT_CHAR_LIMIT + 1))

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
    assert "kind" not in loaded[0]
    assert "topics" not in loaded[0]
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


def test_a_change_mid_session_is_not_reemitted(tmp_path: Path) -> None:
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
    assert [item["scope"] for item in loaded] == ["project", "user"]
    assert "新事实" not in str(loaded[0]["content"])


def test_a_deleted_memory_is_not_retired(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()

    _run(tmp_path, workspace, home, _fixture(tmp_path, _bash("rm MEMORY.md"), _stop()))

    loaded = _loaded(_payloads(_rows(tmp_path), "memory/loaded"))
    assert [item["scope"] for item in loaded] == ["project"]
    assert all(not item.get("removed") for item in loaded)
    assert "Memory removed" not in str(loaded[0]["content"])


def test_a_memory_file_created_mid_session_is_not_injected(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    home = tmp_path / "home"
    home.mkdir()

    _run(
        tmp_path,
        workspace,
        home,
        _fixture(tmp_path, _bash("printf -- '- 新事实\\n' > MEMORY.md"), _stop()),
    )

    loaded = _loaded(_payloads(_rows(tmp_path), "memory/loaded"))
    assert loaded == []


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
            _memory_call("add", content="- 项目用 pnpm\n"),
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


def test_project_memory_is_writable_as_a_plain_file_when_workspace_covers_it(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "MEMORY.md").write_text("- 旧事实\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    fixture = _fixture(
        tmp_path,
        {
            "content": "",
            "finish_reason": "tool_calls",
            "tool_calls": [
                {
                    "id": "c1",
                    "name": "read",
                    "arguments": {"file_path": "MEMORY.md"},
                }
            ],
        },
        {
            "content": "",
            "finish_reason": "tool_calls",
            "tool_calls": [
                {
                    "id": "c2",
                    "name": "write",
                    "arguments": {"file_path": "MEMORY.md", "content": "- 文件工具写\n"},
                }
            ],
        },
        _stop(),
    )

    _run(tmp_path, workspace, home, fixture)

    assert (workspace / "MEMORY.md").read_text(encoding="utf-8") == "- 文件工具写\n"
    loaded = _loaded(_payloads(_rows(tmp_path), "memory/loaded"))
    assert [item["scope"] for item in loaded] == ["project"]
    assert "旧事实" in str(loaded[0]["content"])


def test_the_memory_subcommand_is_gone(tmp_path: Path) -> None:
    proc = _cli("memory", "lint", cwd=tmp_path, env={"MINIHNS_HOME": str(tmp_path / "home")})

    assert proc.returncode == 2
    assert "memory" not in proc.stdout.lower()

    help_proc = _cli("--help", cwd=tmp_path, env={"MINIHNS_HOME": str(tmp_path / "home")})

    assert help_proc.returncode == 0
    assert "memory" not in help_proc.stdout.lower()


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
