"""MEM2 记忆 Wiki：索引布局、topic 元数据、读取与注入（seam ② / ④）。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from cli_blackbox import _cli
from mini_harness.memory import (
    INDEX_BUDGET,
    INDEX_MARKER,
    MEMORY_BUDGET,
    MEMORY_READ_LIMIT,
    TOPIC_BUDGET,
    FileMemoryStore,
    MemoryTooLarge,
    is_valid_slug,
    lint_memory,
    parse_index,
    render_memory,
)


def _store(tmp_path: Path) -> FileMemoryStore:
    return FileMemoryStore(project=tmp_path / "MEMORY.md", user=tmp_path / "home" / "MEMORY.md")


def test_a_missing_memory_file_is_not_a_document(tmp_path: Path) -> None:
    assert _store(tmp_path).load("project") is None


def test_a_file_without_marker_stays_flat(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text("- 项目用 pnpm\n", encoding="utf-8")

    doc = _store(tmp_path).load("project")

    assert doc is not None
    assert doc.kind == "flat"
    assert doc.topics == ()


def test_the_marker_on_the_first_nonempty_line_selects_index_mode(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text(
        f"\n\n  {INDEX_MARKER}  \n- [测试](topics/testing.md) — pytest\n", encoding="utf-8"
    )

    doc = _store(tmp_path).load("project")

    assert doc is not None
    assert doc.kind == "index"


def test_a_utf8_bom_before_the_marker_is_ignored(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_bytes(b"\xef\xbb\xbf" + INDEX_MARKER.encode("utf-8") + b"\n")

    doc = _store(tmp_path).load("project")

    assert doc is not None
    assert doc.kind == "index"


def test_a_marker_after_content_does_not_count(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text(f"- 一条\n{INDEX_MARKER}\n", encoding="utf-8")

    doc = _store(tmp_path).load("project")

    assert doc is not None
    assert doc.kind == "flat"


def test_a_near_miss_marker_stays_flat(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text("<!-- mini-memory-index v2 -->\n", encoding="utf-8")

    doc = _store(tmp_path).load("project")

    assert doc is not None
    assert doc.kind == "flat"


def test_topics_live_under_fixed_memory_directories(tmp_path: Path) -> None:
    store = _store(tmp_path)

    assert store.memory_dir("project") == tmp_path / ".minihns" / "memory"
    assert store.topics_dir("project") == tmp_path / ".minihns" / "memory" / "topics"
    assert store.memory_dir("user") == tmp_path / "home" / "memory"
    assert store.topics_dir("user") == tmp_path / "home" / "memory" / "topics"


@pytest.mark.parametrize("slug", ["a", "testing", "package-manager", "t-abc123", "a" * 48])
def test_valid_slugs_are_accepted(slug: str) -> None:
    assert is_valid_slug(slug) is True


@pytest.mark.parametrize(
    "slug", ["", "Testing", "a" * 49, "../secrets", "a_b", "-a", "a/b", "topic.md"]
)
def test_invalid_slugs_are_rejected(slug: str) -> None:
    assert is_valid_slug(slug) is False


def test_parse_index_reads_entries_and_keeps_the_body() -> None:
    text = (
        f"{INDEX_MARKER}\n"
        "# 索引\n"
        "- [测试](topics/testing.md) — pytest 四道门禁\n"
        "- [包](topics/package-manager.md)\n"
        "- [坏](topics/../secrets.md) — 非法 slug 不算条目\n"
        "- 手写的行\n"
    )

    document = parse_index(text)

    assert document.body == text
    assert [(entry.title, entry.slug, entry.summary) for entry in document.entries] == [
        ("测试", "testing", "pytest 四道门禁"),
        ("包", "package-manager", None),
    ]


def test_index_document_is_none_for_a_flat_file(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")

    assert _store(tmp_path).index_document("project") is None


def test_index_document_parses_a_marked_file(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text(
        f"{INDEX_MARKER}\n- [测试](topics/testing.md) — pytest\n", encoding="utf-8"
    )

    document = _store(tmp_path).index_document("project")

    assert document is not None
    assert [(entry.title, entry.slug) for entry in document.entries] == [("测试", "testing")]


def test_index_load_carries_the_topic_metadata(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text(
        f"{INDEX_MARKER}\n- [测试](topics/testing.md) — pytest\n", encoding="utf-8"
    )
    store = _store(tmp_path)
    store.topics_dir("project").mkdir(parents=True)
    (store.topics_dir("project") / "testing.md").write_text("- pytest\n", encoding="utf-8")

    doc = store.load("project")

    assert doc is not None
    assert doc.kind == "index"
    assert [topic.name for topic in doc.topics] == ["testing"]
    assert doc.topics[0].bytes == len(b"- pytest\n")
    assert doc.topics[0].updated.endswith("Z")


def test_list_topics_reports_name_bytes_and_updated(tmp_path: Path) -> None:
    store = _store(tmp_path)
    topics = store.topics_dir("project")
    topics.mkdir(parents=True)
    (topics / "testing.md").write_text("- pytest\n", encoding="utf-8")
    (topics / "package-manager.md").write_text("pnpm\n", encoding="utf-8")
    (topics / "Not-A-Slug.md").write_text("忽略\n", encoding="utf-8")
    (topics / "directory.md").mkdir()

    infos = store.list_topics("project")

    assert [info.name for info in infos] == ["package-manager", "testing"]
    assert infos[1].bytes == len(b"- pytest\n")
    assert infos[1].updated.endswith("Z")


def test_read_topic_returns_the_body_and_digest(tmp_path: Path) -> None:
    store = _store(tmp_path)
    topics = store.topics_dir("project")
    topics.mkdir(parents=True)
    (topics / "testing.md").write_text("- pytest\n", encoding="utf-8")

    content, digest = store.read_topic("project", "testing")  # type: ignore[misc]

    assert content == "- pytest\n"
    assert digest == hashlib.sha256(b"- pytest\n").hexdigest()


def test_read_topic_missing_is_none(tmp_path: Path) -> None:
    assert _store(tmp_path).read_topic("project", "missing") is None


def test_read_topic_rejects_an_invalid_slug(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        _store(tmp_path).read_topic("project", "../secrets")


def test_read_topic_rejects_a_file_over_the_read_limit(tmp_path: Path) -> None:
    store = _store(tmp_path)
    topics = store.topics_dir("project")
    topics.mkdir(parents=True)
    (topics / "big.md").write_text("x" * (MEMORY_READ_LIMIT + 1), encoding="utf-8")

    with pytest.raises(MemoryTooLarge):
        store.read_topic("project", "big")


# --- 注入：索引 + 清单 + Memory dir（seam ④） ------------------------------


def _indexed_store(tmp_path: Path) -> FileMemoryStore:
    (tmp_path / "MEMORY.md").write_text(
        f"{INDEX_MARKER}\n- [测试](topics/testing.md) — pytest\n", encoding="utf-8"
    )
    store = _store(tmp_path)
    store.topics_dir("project").mkdir(parents=True)
    (store.topics_dir("project") / "testing.md").write_text(
        "- pytest 细节 pnpm-lock\n", encoding="utf-8"
    )
    return store


def test_index_render_lists_topics_and_the_memory_dir_without_bodies(tmp_path: Path) -> None:
    store = _indexed_store(tmp_path)
    doc = store.load("project")
    assert doc is not None

    rendered = render_memory(doc)

    assert rendered.startswith("<system-reminder>")
    assert rendered.endswith("</system-reminder>")
    assert INDEX_MARKER in rendered
    assert "topics/testing.md" in rendered
    assert "testing.md" in rendered
    assert f"Memory dir: {store.memory_dir('project')}" in rendered
    assert "relative to Memory dir" in rendered
    assert "pnpm-lock" not in rendered


def test_index_digest_changes_when_a_topic_changes(tmp_path: Path) -> None:
    store = _indexed_store(tmp_path)
    first = store.load("project")
    assert first is not None

    (store.topics_dir("project") / "testing.md").write_text(
        "- pytest 细节 pnpm-lock 与四道门禁\n", encoding="utf-8"
    )
    second = store.load("project")
    assert second is not None

    assert second.digest != first.digest


def test_an_oversize_index_loads_truncated_at_4096(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text(
        INDEX_MARKER + "\n" + "x" * (INDEX_BUDGET + 1000), encoding="utf-8"
    )

    doc = _store(tmp_path).load("project")

    assert doc is not None
    assert doc.kind == "index"
    assert doc.truncated is True
    assert len(doc.content.encode("utf-8")) <= INDEX_BUDGET


def test_index_render_stays_within_the_injection_budget(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text(INDEX_MARKER + "\n", encoding="utf-8")
    store = _store(tmp_path)
    topics = store.topics_dir("project")
    topics.mkdir(parents=True)
    for number in range(400):
        (topics / f"topic-{number:03d}.md").write_text("x", encoding="utf-8")
    doc = store.load("project")
    assert doc is not None

    rendered = render_memory(doc)

    assert len(rendered.encode("utf-8")) <= MEMORY_BUDGET
    assert f"Memory dir: {store.memory_dir('project')}" in rendered
    assert "清单已截断" in rendered
    assert "topic-000.md" in rendered
    assert "topic-399.md" not in rendered


# --- lint：确定性检查（seam ② / ⑥） ----------------------------------------


def _write_index(root: Path, *entries: str) -> None:
    (root / "MEMORY.md").write_text("\n".join((INDEX_MARKER, *entries)) + "\n", encoding="utf-8")


def _topics(root: Path) -> Path:
    path = root / ".minihns" / "memory" / "topics"
    path.mkdir(parents=True, exist_ok=True)
    return path


def test_lint_reports_dead_links_and_orphans(tmp_path: Path) -> None:
    _write_index(tmp_path, "- [缺失](topics/missing.md) — x")
    (_topics(tmp_path) / "orphan.md").write_text("x\n", encoding="utf-8")

    findings = lint_memory(_store(tmp_path), "project")

    assert {finding.kind for finding in findings} == {"dead_link", "orphan"}
    messages = " ".join(finding.message for finding in findings)
    assert "missing.md" in messages
    assert "orphan.md" in messages


def test_lint_reports_duplicate_titles_and_invalid_lines(tmp_path: Path) -> None:
    _write_index(
        tmp_path,
        "- [测试](topics/testing.md) — x",
        "- [测试](topics/testing-2.md) — y",
        "- 手写的行",
    )
    topics = _topics(tmp_path)
    (topics / "testing.md").write_text("x\n", encoding="utf-8")
    (topics / "testing-2.md").write_text("y\n", encoding="utf-8")

    findings = lint_memory(_store(tmp_path), "project")

    assert [finding.kind for finding in findings] == ["duplicate_title", "invalid_line"]
    assert "手写的行" in findings[1].message


def test_lint_reports_index_and_topic_oversize(tmp_path: Path) -> None:
    entries = [f"- [条目{i}](topics/topic-{i:02d}.md) — " + "x" * 140 for i in range(33)]
    _write_index(tmp_path, *entries)
    topics = _topics(tmp_path)
    for number in range(33):
        (topics / f"topic-{number:02d}.md").write_text("x\n", encoding="utf-8")
    (topics / "huge.md").write_text("x" * (TOPIC_BUDGET + 1), encoding="utf-8")

    findings = lint_memory(_store(tmp_path), "project")

    kinds = [finding.kind for finding in findings]
    assert kinds.count("index_oversize") == 2
    assert "topic_oversize" in kinds
    assert "超过上限 16384 字节" in " ".join(
        finding.message for finding in findings if finding.kind == "topic_oversize"
    )


def test_lint_reports_topics_without_a_marker(tmp_path: Path) -> None:
    (_topics(tmp_path) / "orphan.md").write_text("x\n", encoding="utf-8")
    (tmp_path / "MEMORY.md").write_text("- 扁平一条\n", encoding="utf-8")

    findings = lint_memory(_store(tmp_path), "project")

    assert [finding.kind for finding in findings] == ["missing_marker"]
    assert INDEX_MARKER in findings[0].message


def test_lint_is_clean_for_a_flat_file_without_topics(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text("- 一条\n", encoding="utf-8")

    assert lint_memory(_store(tmp_path), "project") == ()


def _lint(tmp_path: Path, *args: str, home: Path | None = None):
    return _cli(
        "memory",
        "lint",
        *args,
        cwd=tmp_path,
        env={"MINIHNS_HOME": str(home or tmp_path / "home")},
    )


def test_lint_cli_reports_findings_and_json(tmp_path: Path) -> None:
    _write_index(tmp_path, "- [缺失](topics/missing.md) — x")

    plain = _lint(tmp_path)
    assert plain.returncode == 1
    assert "missing.md" in plain.stdout

    payload = json.loads(_lint(tmp_path, "--json").stdout)
    assert [(item["scope"], item["kind"]) for item in payload["findings"]] == [
        ("project", "dead_link")
    ]


def test_lint_cli_is_clean_and_exits_zero(tmp_path: Path) -> None:
    _write_index(tmp_path, "- [测试](topics/testing.md) — x")
    (_topics(tmp_path) / "testing.md").write_text("x\n", encoding="utf-8")

    proc = _lint(tmp_path)

    assert proc.returncode == 0
    assert proc.stdout == ""


def test_lint_cli_checks_both_scopes_by_default(tmp_path: Path) -> None:
    _write_index(tmp_path, "- [测试](topics/testing.md) — x")
    (_topics(tmp_path) / "testing.md").write_text("x\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    (home / "MEMORY.md").write_text(
        f"{INDEX_MARKER}\n- [缺失](topics/missing.md) — x\n", encoding="utf-8"
    )

    proc = _lint(tmp_path, home=home)

    assert proc.returncode == 1
    assert "user:" in proc.stdout
    assert "project:" not in proc.stdout


def test_lint_cli_rejects_a_bad_scope_with_usage_error(tmp_path: Path) -> None:
    proc = _lint(tmp_path, "--scope", "bogus")

    assert proc.returncode == 2


def test_lint_does_not_modify_files(tmp_path: Path) -> None:
    _write_index(tmp_path, "- [缺失](topics/missing.md) — x")
    topic = _topics(tmp_path) / "orphan.md"
    topic.write_text("x\n", encoding="utf-8")
    before = {path: path.read_bytes() for path in (tmp_path / "MEMORY.md", topic)}

    assert _lint(tmp_path).returncode == 1

    assert {path: path.read_bytes() for path in before} == before


def test_an_index_with_findings_carries_a_lint_summary(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "MEMORY.md").write_text(
        f"{INDEX_MARKER}\n- [缺失](topics/missing.md) — x\n", encoding="utf-8"
    )
    home = tmp_path / "home"
    home.mkdir()

    _run(tmp_path, workspace, home, _fixture(tmp_path, _stop()))

    content = str(_loaded(tmp_path)[0]["content"])
    assert "Lint: 1 findings" in content
    assert "minihns memory lint" in content


def test_a_clean_index_has_no_lint_line(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "MEMORY.md").write_text(
        f"{INDEX_MARKER}\n- [测试](topics/testing.md) — x\n", encoding="utf-8"
    )
    topics = workspace / ".minihns" / "memory" / "topics"
    topics.mkdir(parents=True)
    (topics / "testing.md").write_text("- pytest\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()

    _run(tmp_path, workspace, home, _fixture(tmp_path, _stop()))

    assert "Lint:" not in str(_loaded(tmp_path)[0]["content"])


def _read_call(path: str) -> dict[str, object]:
    return {
        "content": "",
        "finish_reason": "tool_calls",
        "tool_calls": [{"id": "r1", "name": "read", "arguments": {"file_path": path}}],
    }


def test_a_topic_outside_the_workspace_is_readable_by_the_standard_file_tools(
    tmp_path: Path,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "MEMORY.md").write_text(
        f"{INDEX_MARKER}\n- [测试](topics/testing.md) — x\n", encoding="utf-8"
    )
    topics = project / ".minihns" / "memory" / "topics"
    topics.mkdir(parents=True)
    body = "- 工作区外也读得到\n"
    (topics / "testing.md").write_text(body, encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()

    proc = _cli(
        "run",
        "-p",
        "开始",
        "--provider",
        "mock",
        "--fixture",
        _fixture(
            tmp_path,
            _read_call(str(topics / "testing.md")),
            _bash(f"cat {topics / 'testing.md'}"),
            _stop(),
        ),
        "--session-dir",
        str(tmp_path / "sessions"),
        "--yes",
        cwd=project,
        env={"MINIHNS_HOME": str(home)},
        workspace=None,
    )

    assert proc.returncode == 0, proc.stderr
    results = _payloads(_rows(tmp_path), "tool/result")
    assert [payload["outcome"] for payload in results] == ["OK", "OK"]
    assert body.strip() in str(results[0]["content"])
    assert body.strip() in str(results[1]["content"])


# --- 集成：走真 CLI，看 memory/loaded 与上下文 ------------------------------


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
    session_dir: str = "sessions",
) -> None:
    proc = _cli(
        "run",
        "-p",
        "开始",
        "--provider",
        "mock",
        "--fixture",
        fixture,
        "--session-dir",
        str(tmp_path / session_dir),
        "--yes",
        cwd=tmp_path,
        env={"MINIHNS_HOME": str(home)},
        workspace=workspace,
    )
    assert proc.returncode == 0, proc.stderr


def _rows(tmp_path: Path, session_dir: str = "sessions") -> list[dict[str, object]]:
    logs = list((tmp_path / session_dir).glob("*.jsonl"))
    assert len(logs) == 1, logs
    return [json.loads(line) for line in logs[0].read_text(encoding="utf-8").splitlines()]


def _payloads(rows: list[dict[str, object]], event_type: str) -> list[dict[str, object]]:
    return [row["payload"] for row in rows if row["type"] == event_type]  # type: ignore[misc]


def _loaded(tmp_path: Path, session_dir: str = "sessions") -> list[dict[str, object]]:
    return [
        payload
        for payload in _payloads(_rows(tmp_path, session_dir), "memory/loaded")
        if payload.get("scope") == "project"
    ]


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


def test_the_first_turn_injects_index_topics_and_the_memory_dir(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "MEMORY.md").write_text(
        f"{INDEX_MARKER}\n- [测试](topics/testing.md) — pytest\n", encoding="utf-8"
    )
    topics = workspace / ".minihns" / "memory" / "topics"
    topics.mkdir(parents=True)
    (topics / "testing.md").write_text("- pytest 细节 pnpm-lock\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()

    _run(tmp_path, workspace, home, _fixture(tmp_path, _stop()))

    loaded = _loaded(tmp_path)
    assert [payload["kind"] for payload in loaded] == ["index"]
    observed = loaded[0]["topics"]  # type: ignore[index]
    assert [(item["name"], item["bytes"]) for item in observed] == [
        ("testing", len("- pytest 细节 pnpm-lock\n".encode()))
    ]
    assert str(observed[0]["updated"]).endswith("Z")  # type: ignore[index]
    content = str(loaded[0]["content"])
    assert "pnpm-lock" not in content
    memory_dir = workspace / ".minihns" / "memory"
    absolute = [line for line in content.splitlines() if str(workspace) in line]
    assert absolute == [f"Memory dir: {memory_dir}"]


def test_a_topic_change_mid_session_is_reemitted(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "MEMORY.md").write_text(
        f"{INDEX_MARKER}\n- [测试](topics/testing.md) — pytest\n", encoding="utf-8"
    )
    topics = workspace / ".minihns" / "memory" / "topics"
    topics.mkdir(parents=True)
    (topics / "testing.md").write_text("- 旧一条\n", encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()

    _run(
        tmp_path,
        workspace,
        home,
        _fixture(
            tmp_path,
            _bash("printf -- '- 追加一条\\n' >> .minihns/memory/topics/testing.md"),
            _stop(),
        ),
    )

    loaded = _loaded(tmp_path)
    assert len(loaded) == 2
    assert loaded[1]["digest"] != loaded[0]["digest"]
    before = loaded[0]["topics"]  # type: ignore[index]
    after = loaded[1]["topics"]  # type: ignore[index]
    assert after[0]["bytes"] == before[0]["bytes"] + len("- 追加一条\n".encode())


def test_a_hand_edited_oversize_index_is_marked_truncated(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "MEMORY.md").write_text(
        INDEX_MARKER + "\n" + "x" * (INDEX_BUDGET + 1000), encoding="utf-8"
    )
    home = tmp_path / "home"
    home.mkdir()

    _run(tmp_path, workspace, home, _fixture(tmp_path, _stop()))

    loaded = _loaded(tmp_path)
    assert loaded[0]["kind"] == "index"
    assert loaded[0]["truncated"] is True
    assert len(str(loaded[0]["content"]).encode("utf-8")) <= MEMORY_BUDGET
    assert "截断" in str(loaded[0]["content"])


# --- 迁移：minihns memory split（2C） --------------------------------------


def _split(tmp_path: Path, *args: str):
    return _cli(
        "memory",
        "split",
        *args,
        cwd=tmp_path,
        env={"MINIHNS_HOME": str(tmp_path / "home")},
    )


def test_split_dry_run_prints_slugs_and_writes_nothing(tmp_path: Path) -> None:
    text = "## 测试\n- pytest\n\n## 构建\n- uv\n"
    (tmp_path / "MEMORY.md").write_text(text, encoding="utf-8")

    proc = _split(tmp_path, "--scope", "project")

    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.count(" 字节)") == 2
    assert "dry-run" in proc.stdout
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == text
    assert not (tmp_path / ".minihns" / "memory" / "topics").exists()


def test_split_requires_an_explicit_scope(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text("一段散文。\n", encoding="utf-8")

    proc = _split(tmp_path)

    assert proc.returncode == 2
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == "一段散文。\n"


def test_split_refuses_an_already_indexed_file(tmp_path: Path) -> None:
    _write_index(tmp_path, "- [测试](topics/testing.md) — x")
    before = (tmp_path / "MEMORY.md").read_bytes()

    proc = _split(tmp_path, "--scope", "project", "--write")

    assert proc.returncode == 1
    assert "MEMORY_ALREADY_INDEXED" in proc.stdout + proc.stderr
    assert (tmp_path / "MEMORY.md").read_bytes() == before


def test_split_refuses_duplicate_titles(tmp_path: Path) -> None:
    text = "## Notes\nA\n## Notes\nB\n"
    (tmp_path / "MEMORY.md").write_text(text, encoding="utf-8")

    proc = _split(tmp_path, "--scope", "project", "--write")

    assert proc.returncode == 1
    assert "重复标题" in proc.stdout + proc.stderr
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == text
    assert not (tmp_path / ".minihns" / "memory" / "topics").exists()


def test_split_refuses_duplicate_slugs(tmp_path: Path) -> None:
    text = "## Foo Bar\nA\n## Foo-Bar\nB\n"
    (tmp_path / "MEMORY.md").write_text(text, encoding="utf-8")

    proc = _split(tmp_path, "--scope", "project", "--write")

    assert proc.returncode == 1
    assert "slug 重复" in proc.stdout + proc.stderr
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == text


def test_split_refuses_more_than_32_entries(tmp_path: Path) -> None:
    text = "".join(f"- 条目 {i}\n" for i in range(33))
    (tmp_path / "MEMORY.md").write_text(text, encoding="utf-8")

    proc = _split(tmp_path, "--scope", "project", "--write")

    assert proc.returncode == 1
    output = proc.stdout + proc.stderr
    assert "32" in output
    assert "##" in output
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == text


def test_split_refuses_an_oversized_index_estimate(tmp_path: Path) -> None:
    text = "".join(f"- 条目{i} " + "x" * 220 + "\n" for i in range(20))
    (tmp_path / "MEMORY.md").write_text(text, encoding="utf-8")

    proc = _split(tmp_path, "--scope", "project", "--write")

    assert proc.returncode == 1
    assert "4096" in proc.stdout + proc.stderr
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == text


def test_split_refuses_an_existing_topic_file(tmp_path: Path) -> None:
    text = "一段散文。\n"
    (tmp_path / "MEMORY.md").write_text(text, encoding="utf-8")
    (_topics(tmp_path) / "general.md").write_text("- 已有\n", encoding="utf-8")

    proc = _split(tmp_path, "--scope", "project", "--write")

    assert proc.returncode == 1
    assert "已存在" in proc.stdout + proc.stderr
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == text
    assert (_topics(tmp_path) / "general.md").read_text(encoding="utf-8") == "- 已有\n"


def test_split_ignores_headings_inside_fenced_code(tmp_path: Path) -> None:
    text = "## 甲\n```\n## 乙\n```\n## 丙\n内容\n"
    (tmp_path / "MEMORY.md").write_text(text, encoding="utf-8")

    proc = _split(tmp_path, "--scope", "project")

    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.count("→") == 2


def test_split_write_rebuilds_the_original_bytes(tmp_path: Path) -> None:
    text = "前言一句。\n\n## 测试\n- pytest\n\n## 构建\n- uv\n"
    (tmp_path / "MEMORY.md").write_text(text, encoding="utf-8")

    proc = _split(tmp_path, "--scope", "project", "--write")

    assert proc.returncode == 0, proc.stderr
    index_text = (tmp_path / "MEMORY.md").read_text(encoding="utf-8")
    assert index_text.startswith(INDEX_MARKER)
    entries = parse_index(index_text).entries
    assert [entry.title for entry in entries] == ["General", "测试", "构建"]
    rebuilt = "".join(
        (_topics(tmp_path) / f"{entry.slug}.md").read_text(encoding="utf-8") for entry in entries
    )
    assert rebuilt == text


def test_split_bullets_rebuilds_the_original_bytes(tmp_path: Path) -> None:
    text = "前言一句\n\n- 第一条\n  续行\n\n- 第二条\n尾注\n"
    (tmp_path / "MEMORY.md").write_text(text, encoding="utf-8")

    proc = _split(tmp_path, "--scope", "project", "--write")

    assert proc.returncode == 0, proc.stderr
    entries = parse_index((tmp_path / "MEMORY.md").read_text(encoding="utf-8")).entries
    assert [entry.title for entry in entries] == ["General", "第一条", "第二条"]
    rebuilt = "".join(
        (_topics(tmp_path) / f"{entry.slug}.md").read_text(encoding="utf-8") for entry in entries
    )
    assert rebuilt == text


def test_split_plain_prose_becomes_a_general_topic(tmp_path: Path) -> None:
    text = "一段散文。\n"
    (tmp_path / "MEMORY.md").write_text(text, encoding="utf-8")

    proc = _split(tmp_path, "--scope", "project", "--write")

    assert proc.returncode == 0, proc.stderr
    assert (_topics(tmp_path) / "general.md").read_text(encoding="utf-8") == text
    entries = parse_index((tmp_path / "MEMORY.md").read_text(encoding="utf-8")).entries
    assert [(entry.title, entry.slug) for entry in entries] == [("General", "general")]


def test_split_topic_write_failure_does_not_touch_memory(tmp_path: Path) -> None:
    text = "一段散文。\n"
    (tmp_path / "MEMORY.md").write_text(text, encoding="utf-8")
    topics = _topics(tmp_path)
    topics.chmod(0o555)
    try:
        proc = _split(tmp_path, "--scope", "project", "--write")
    finally:
        topics.chmod(0o755)

    assert proc.returncode == 1
    assert (tmp_path / "MEMORY.md").read_text(encoding="utf-8") == text


def test_memory_help_lists_lint_and_split(tmp_path: Path) -> None:
    proc = _cli("memory", "--help", cwd=tmp_path, env={"MINIHNS_HOME": str(tmp_path / "home")})

    assert proc.returncode == 0
    assert "lint" in proc.stdout
    assert "split" in proc.stdout


def test_split_rejects_conflicting_flags(tmp_path: Path) -> None:
    (tmp_path / "MEMORY.md").write_text("一段散文。\n", encoding="utf-8")

    proc = _split(tmp_path, "--scope", "project", "--dry-run", "--write")

    assert proc.returncode == 2
