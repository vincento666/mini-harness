"""MEM2 记忆 Wiki：索引布局、topic 元数据与读取（seam ②）。"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from mini_harness.memory import (
    INDEX_MARKER,
    MEMORY_READ_LIMIT,
    FileMemoryStore,
    MemoryTooLarge,
    is_valid_slug,
    parse_index,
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
