"""`TeamPresetCatalog` 的判据（seam：配置层）：懒检查、整表校验、失败保持旧表、一行日志。

这里只压目录本身：不派生成员、不建会话。派生门的接线在 `test_team_preset_hot_reload.py`。
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pytest

from mini_harness.config import ConfigFailure, TeamPresetCatalog, build_team_presets, load_config

GOOD = """\
[team]
enabled = true

[team.presets.explorer]
tools = ["read"]
persona = "只读探索"

[team.presets.implementer]
tools = ["read", "edit"]
"""


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "mini.config.toml"
    path.write_text(body, encoding="utf-8")
    return path


def _catalog(tmp_path: Path, body: str = GOOD) -> tuple[TeamPresetCatalog, list[dict[str, Any]]]:
    """装配期口径的目录：初始表由同一个文件编译，第一次快照即稳定态。"""
    path = _write(tmp_path, body)
    values = load_config(path)
    assert not isinstance(values, ConfigFailure)
    table = build_team_presets(values.get("team"))
    assert table is not None and not isinstance(table, ConfigFailure)
    events: list[dict[str, Any]] = []
    catalog = TeamPresetCatalog(path, allowed=table.ids(), table=table, on_event=events.append)
    assert catalog.snapshot() is table
    events.clear()
    return catalog, events


def test_an_unchanged_file_keeps_the_assembled_table(tmp_path: Path) -> None:
    """装配期那张表就是第一次快照：文件没变就不重新校验、不发事件。"""
    catalog, events = _catalog(tmp_path)
    first = catalog.snapshot()

    assert first is catalog.snapshot()
    assert first.revision == catalog.revision
    assert catalog.allowed == ("explorer", "implementer")
    assert first.facts() == catalog.facts()
    assert events == []


def test_a_legal_change_swaps_the_whole_table_once(tmp_path: Path) -> None:
    """合法候选：整表换成新 revision，只发一行 applied。"""
    catalog, events = _catalog(tmp_path)
    before = catalog.snapshot()

    _write(tmp_path, GOOD.replace('tools = ["read"]\npersona', 'tools = ["read", "glob"]\npersona'))
    after = catalog.snapshot()

    assert after is not before
    assert after.revision != before.revision
    assert after.entries["explorer"].tools == ("read", "glob")
    assert len(events) == 1 and events[0]["outcome"] == "applied"
    # 旧表事后不被修改：交换只换引用，不改旧对象。
    assert before.entries["explorer"].tools == ("read",)
    assert json.dumps(events[0], ensure_ascii=False).count("\n") == 0


def test_an_invalid_candidate_keeps_the_old_table_and_logs_once(tmp_path: Path) -> None:
    """坏表：旧表继续，同一个内容版本只记一行（重复快照不再记）。"""
    catalog, events = _catalog(tmp_path)
    before = catalog.snapshot()

    _write(tmp_path, GOOD.replace('tools = ["read"]\npersona', 'tools = ["read", "nope"]\npersona'))
    for _ in range(3):
        assert catalog.snapshot() is before

    assert len(events) == 1
    assert events[0]["outcome"] == "rejected"
    # UAT ISSUE-3：rejected 行按 `CONFIG_*` 分类，detail 带键路径（与未知键同形）。
    assert events[0]["code"] == "CONFIG_INVALID_VALUE"
    assert "[team.presets].explorer.tools" in events[0]["detail"]
    assert events[0]["active_revision"] == before.revision


def test_a_touch_without_a_content_change_logs_nothing(tmp_path: Path) -> None:
    """mtime 变了但字节没变：不重新校验、不发事件。"""
    catalog, events = _catalog(tmp_path)
    path = tmp_path / "mini.config.toml"
    before = catalog.snapshot()

    path.write_text(GOOD, encoding="utf-8")
    assert catalog.snapshot() is before
    assert events == []


@pytest.mark.parametrize("delay", [0.0, 0.002])
def test_a_same_size_rewrite_is_detected_even_without_a_clock_gap(
    tmp_path: Path, delay: float
) -> None:
    """UAT I3：同尺寸、0/2 ms 内的原地改写也必须换表。

    版本判据是字节哈希而不是 stat：同尺寸快改会得到相同的 `(mtime_ns, size, ino)`，
    靠 stat 短路会静默漏检。`read` → `grep` 保证改写前后字节数不变。
    """
    catalog, events = _catalog(tmp_path)
    before = catalog.snapshot()
    rewritten = GOOD.replace('tools = ["read"]\npersona', 'tools = ["grep"]\npersona')
    assert len(rewritten) == len(GOOD)

    _write(tmp_path, rewritten)
    if delay:
        time.sleep(delay)
    after = catalog.snapshot()

    assert after is not before
    assert after.entries["explorer"].tools == ("grep",)
    assert len(events) == 1 and events[0]["outcome"] == "applied"


def test_a_missing_file_keeps_the_old_table(tmp_path: Path) -> None:
    """配置文件消失：一行 rejected（`CONFIG_NOT_FOUND`），派生仍拿得到旧表。"""
    catalog, events = _catalog(tmp_path)
    before = catalog.snapshot()

    (tmp_path / "mini.config.toml").unlink()
    assert catalog.snapshot() is before
    assert catalog.snapshot() is before

    assert len(events) == 1
    assert events[0]["code"] == "CONFIG_NOT_FOUND"
    assert events[0]["candidate_hash"] == "missing"


def test_a_deleted_authorized_preset_rejects_the_whole_table(tmp_path: Path) -> None:
    """候选删掉装配期授权的 id：整表拒绝，合法条目也不生效。"""
    catalog, events = _catalog(tmp_path)
    before = catalog.snapshot()

    _write(
        tmp_path,
        '[team]\nenabled = true\n\n[team.presets.implementer]\ntools = ["read", "edit"]\n',
    )
    assert catalog.snapshot() is before
    assert len(events) == 1 and events[0]["outcome"] == "rejected"
    assert "explorer" in events[0]["detail"]


def test_a_candidate_without_the_table_is_rejected(tmp_path: Path) -> None:
    """候选里 `[team.presets]` 整节消失：不是「关闭特性」，是拒绝并保持旧表。"""
    catalog, events = _catalog(tmp_path)

    _write(tmp_path, "[team]\nenabled = true\n")
    catalog.snapshot()

    assert len(events) == 1
    assert events[0]["outcome"] == "rejected"
    assert "消失" in events[0]["detail"]


def test_a_reordered_but_equivalent_table_is_not_swapped(tmp_path: Path) -> None:
    """字节变了但整表逐点相同（只调换条目顺序）：不交换、不记。"""
    catalog, events = _catalog(tmp_path)
    before = catalog.snapshot()

    _write(
        tmp_path,
        '[team]\nenabled = true\n\n[team.presets.implementer]\ntools = ["read", "edit"]\n\n'
        '[team.presets.explorer]\ntools = ["read"]\npersona = "只读探索"\n',
    )
    assert catalog.snapshot() is before
    assert events == []


def test_the_default_sink_is_one_line_on_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """默认出口是 stderr 的一行 JSON：没有 session 日志、没有 durable 事件。"""
    path = _write(tmp_path, GOOD)
    values = load_config(path)
    assert not isinstance(values, ConfigFailure)
    table = build_team_presets(values.get("team"))
    assert table is not None and not isinstance(table, ConfigFailure)
    catalog = TeamPresetCatalog(path, allowed=table.ids(), table=table)
    catalog.snapshot()
    capsys.readouterr()

    _write(tmp_path, GOOD.replace('tools = ["read"]\npersona', 'tools = ["read", "glob"]\npersona'))
    catalog.snapshot()

    lines = [json.loads(line) for line in capsys.readouterr().err.splitlines() if line.strip()]
    assert len(lines) == 1
    assert lines[0]["event"] == "team.presets.reload"
    assert lines[0]["outcome"] == "applied"
    assert list((tmp_path / "sessions").glob("*.jsonl")) == []
