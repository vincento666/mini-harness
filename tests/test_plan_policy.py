"""seam ④ / ⑦：计划提示段只由日志前缀推导（bl06）。

判据钉在可观察值上：`fold` 出来的 system 消息正文、`header_fingerprint`、`session/start.tools`
与子会话日志的事件类型。段文本按 `PLAN_POLICY_VERSION` 冻结——判据只钉「在不在、顺序对不对、
六条约束在不在」，不钉整段字面量（改文案要升版本，那时这条也该跟着改）。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mini_harness.events import EventLog, EventRecord, read_events
from mini_harness.events.fold import (
    PLAN_POLICY_SECTIONS,
    PLAN_POLICY_VERSION,
    fold,
    fold_plan_mode,
    fold_plan_state,
)

SESSION_ID = "s-plan-policy"

TOOLS = ["read", "write", "exit_plan_mode"]

#: 六条必须同时出现的约束（design §3.3 的条款，spec「计划提示段的最小内容」）。
SIX_CONSTRAINTS = (
    "工具目录",
    "唯一且最后",
    "不要用 todo",
    "留在计划模式直到用户批准",
    "不要把最终计划贴出来问要不要继续",
    "优先复用既有功能与模式",
)


def _log(tmp_path: Path, *, append_system_prompt: str = "") -> EventLog:
    log = EventLog.create(tmp_path / "sessions", session_id=SESSION_ID)
    assert isinstance(log, EventLog)
    log.append(
        "session/start",
        {
            "entry": "chat",
            "workspace": str(tmp_path),
            "provider": "mock",
            "max_steps": 4,
            "append_system_prompt": append_system_prompt,
            "prompt": "任务",
            "sandbox": "workspace-write",
            "approval": "ask",
            "window": 128000,
            "reserve": 8192,
            "tools": TOOLS,
        },
    )
    return log


def _enter(log: EventLog, **extra: Any) -> None:
    assert isinstance(log.append("plan/mode", {"active": True, **extra}), EventRecord)


def _system(records: list[EventRecord]) -> str:
    messages = fold(records).messages
    assert messages[0].role == "system"
    return messages[0].content


def test_entering_plan_mode_injects_the_section_and_leaving_drops_it(tmp_path: Path) -> None:
    log = _log(tmp_path)
    before = _system(read_events(log.path))
    assert PLAN_POLICY_SECTIONS[PLAN_POLICY_VERSION] not in before

    _enter(log, policy=PLAN_POLICY_VERSION)
    inside = _system(read_events(log.path))
    assert PLAN_POLICY_SECTIONS[PLAN_POLICY_VERSION] in inside

    assert isinstance(log.append("plan/mode", {"active": False}), EventRecord)
    after = _system(read_events(log.path))
    assert PLAN_POLICY_SECTIONS[PLAN_POLICY_VERSION] not in after
    assert after == before


def test_entering_and_leaving_changes_the_header_fingerprint(tmp_path: Path) -> None:
    """段进出是有意的可观察变化：指纹跟着变，退出后回到原值。"""
    log = _log(tmp_path)
    outermost = fold(read_events(log.path)).header_fingerprint

    _enter(log, policy=PLAN_POLICY_VERSION)
    inside = fold(read_events(log.path)).header_fingerprint
    assert inside != outermost

    assert isinstance(log.append("plan/mode", {"active": False}), EventRecord)
    assert fold(read_events(log.path)).header_fingerprint == outermost


def test_the_section_carries_the_six_constraints(tmp_path: Path) -> None:
    log = _log(tmp_path)
    _enter(log, policy=PLAN_POLICY_VERSION)

    section = PLAN_POLICY_SECTIONS[PLAN_POLICY_VERSION]
    missing = [clause for clause in SIX_CONSTRAINTS if clause not in section]
    assert missing == []


def test_the_section_sits_before_the_appended_prompt(tmp_path: Path) -> None:
    log = _log(tmp_path, append_system_prompt="追加段：这份会话是实验分支。")
    _enter(log, policy=PLAN_POLICY_VERSION)

    content = _system(read_events(log.path))
    assert content.index(PLAN_POLICY_SECTIONS[PLAN_POLICY_VERSION]) < content.index("追加段：")


def test_the_tool_catalog_is_the_same_in_both_modes(tmp_path: Path) -> None:
    log = _log(tmp_path)
    outside = _system(read_events(log.path))
    _enter(log, policy=PLAN_POLICY_VERSION)
    inside = _system(read_events(log.path))

    tool_block = "可用工具：\n" + "\n".join(TOOLS)
    assert tool_block in outside
    assert tool_block in inside
    assert [
        record.payload["tools"]
        for record in read_events(log.path)
        if record.type == "session/start"
    ] == [TOOLS]


def test_a_log_without_the_policy_version_keeps_the_header_byte_identical(tmp_path: Path) -> None:
    """改动前的旧日志：`plan/mode` 没有版本位 → 不注入，头部与不带这条事件的完全相同。"""
    log = _log(tmp_path)
    before = read_events(log.path)
    _enter(log)  # 旧形状：只有 active

    after = read_events(log.path)
    assert fold(after).messages[0].content == fold(before).messages[0].content
    assert fold(after).header_fingerprint == fold(before).header_fingerprint
    assert fold_plan_mode(after) is True
    assert fold_plan_state(after) == (True, None)


def test_an_unknown_policy_version_is_not_injected(tmp_path: Path) -> None:
    log = _log(tmp_path)
    _enter(log, policy="v9-未知")

    assert fold_plan_state(read_events(log.path)) == (True, "v9-未知")
    content = _system(read_events(log.path))
    assert PLAN_POLICY_SECTIONS[PLAN_POLICY_VERSION] not in content


def test_the_last_plan_event_decides_the_version(tmp_path: Path) -> None:
    """整值替换：最后一条 `plan/mode` 决定 active 与 version，不按「见过就走」。"""
    log = _log(tmp_path)
    _enter(log, policy=PLAN_POLICY_VERSION)
    assert isinstance(log.append("plan/mode", {"active": True}), EventRecord)

    assert fold_plan_state(read_events(log.path)) == (True, None)
    assert PLAN_POLICY_SECTIONS[PLAN_POLICY_VERSION] not in _system(read_events(log.path))
