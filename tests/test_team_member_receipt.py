"""BL-08 `agent-team-member-receipt`：成员收尾口径统一（seam ④ 日志 / seam ⑦ 委派）。

判据钉「值」：通知正文里的 `status=` 与结构化回执**同一张表**算出的值逐字相等、未识别词
不冒充完成、每成员恰一条、批量不丢不重、通知不写子日志、正文上限只截结论文本、八词与
八键不漂移。成员的日志用真实 `run_session_env` 写；只有「确定末条收尾词」这件事用合成记录
（`EventLog.append`），因为 provider 造不出 `ABORTED` / 词表外的词。
"""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import get_args

import pytest

from mini_harness.components import (
    _STOP_REASON_STATUS,
    SubagentOutcome,
    SubagentStatus,
    subagent_status_of,
)
from mini_harness.events import read_events
from mini_harness.loop import (
    ENTRY_SUBAGENT,
    STOP_ABORTED,
    STOP_FENCE_DENIED,
    STOP_MODEL_COMPLETED,
    STOP_PROVIDER_ERROR,
    STOP_REASONS,
    STOP_TEAM_BUDGET_EXCEEDED,
    RunOutcome,
    SessionEnv,
    run_session_env,
)
from mini_harness.session.host import (
    NOTICE_SUMMARY_LIMIT,
    SESSION_ENDED,
    HostSession,
    HostState,
    _member_receipt,
    child_finished,
    deliver_to_session,
    notify_lead,
)
from mini_harness.tools.subagent import _child_outcome, _receipt
from mini_harness.tools.team_messaging import TEAM_TARGET_UNKNOWN, AgentMessage
from test_team_messaging import DONE, _drain, _finish_member, _lead, _member, _messages

#: 表驱动的唯一一份期望（N1）：通知、回执、共用函数三处都拿它比对，不许各写一份。
CASES: tuple[tuple[str, SubagentStatus], ...] = (
    (STOP_MODEL_COMPLETED, "ok"),
    (STOP_TEAM_BUDGET_EXCEEDED, "io_failed"),
    (STOP_PROVIDER_ERROR, "io_failed"),
    (STOP_FENCE_DENIED, "denied_by_fence"),
    # 人裁 L1-1：落失败侧、正文带原词；`failed` 不是八词之一，故取既有的通用失败词。
    (STOP_ABORTED, "io_failed"),
)

#: 词表外的自造收尾词（N2）：原样带出，不改写、不报错。
UNKNOWN_REASON = "SOMETHING_NEW"


def _end_with(env: SessionEnv, reason: str, *, text: str = "成员做完了") -> None:
    """把一段「成员收尾」写进子日志：`turn/end` 与 `session/end` 都用同一个词。"""
    log = env.log
    log.append("turn/start", {"turn": 1})
    log.append("model/response", {"content": text})
    log.append("turn/end", {"turn": 1, "stop_reason": reason, "steps": 1})
    log.append("session/end", {"stop_reason": reason, "steps": 1})


async def _notice(
    state: HostState, lead: HostSession, env: SessionEnv, *, name: str = "builder"
) -> str:
    """发一条收尾通知，等 Lead 把这一串轮走完，再读回它收到的那一条正文。"""
    notify_lead(state, env, name=name, roster_root=lead.log.session_id)
    await _drain(lead)
    notices = [item["content"] for item in _messages(lead.log) if item["source"]["kind"] == "agent"]
    assert len(notices) == 1, notices
    return notices[0]


# --- N1 / N2：一张表两面同值 ------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize(("reason", "expected"), CASES)
async def test_the_notice_and_the_receipt_share_one_table(
    tmp_path: Path, reason: str, expected: SubagentStatus
) -> None:
    """N1：同一收尾词下，通知 `status=`、回执 `status`、共用函数三处逐字相等。"""
    state, lead = _lead(tmp_path, [DONE])
    log, member, _cancel = _member(
        tmp_path, state, lead, session_id=f"s-{expected}", name=f"m-{expected}"
    )
    _end_with(member, reason)

    body = await _notice(state, lead, member, name=f"m-{expected}")
    assert f"status={expected}" in body
    assert f"stop_reason={reason}" in body

    # 子日志 → 通知（同一个派生函数）
    status, noticed_reason, summary = _member_receipt(read_events(log.path))
    assert (status, noticed_reason, summary) == (expected, reason, "成员做完了")

    # 同一个词 → 回执（另一个调用点，同一张表）
    outcome = _child_outcome(
        member, RunOutcome(session_id=log.session_id, stop_reason=reason, steps=1)
    )
    assert outcome.status == expected
    # 共用函数的直接读数，与上面两处同值（不许各写一份）
    assert subagent_status_of(reason) == expected


@pytest.mark.asyncio
async def test_approval_denial_is_told_apart_from_fence_denial(tmp_path: Path) -> None:
    """N1 的第四分支：`FENCE_DENIED` + `APPROVAL_` 前缀 → `denied_by_approval`。"""
    state, lead = _lead(tmp_path, [DONE])
    _log, member, _cancel = _member(tmp_path, state, lead)

    outcome = _child_outcome(
        member,
        RunOutcome(
            session_id="s-builder",
            stop_reason=STOP_FENCE_DENIED,
            steps=1,
            failure_code="APPROVAL_DENIED",
        ),
    )

    assert outcome.status == "denied_by_approval"
    assert subagent_status_of(STOP_FENCE_DENIED, "APPROVAL_DENIED") == "denied_by_approval"


@pytest.mark.asyncio
async def test_an_unknown_stop_reason_does_not_read_as_completed(tmp_path: Path) -> None:
    """N2：词表外的收尾词落失败侧，正文原样带出该词。"""
    state, lead = _lead(tmp_path, [DONE])
    _log, member, _cancel = _member(tmp_path, state, lead)
    _end_with(member, UNKNOWN_REASON)

    body = await _notice(state, lead, member)

    assert "status=ok" not in body
    assert f"stop_reason={UNKNOWN_REASON}" in body


@pytest.mark.asyncio
async def test_the_last_end_record_wins_over_the_last_turn(tmp_path: Path) -> None:
    """N1 的取舍：`session/end` 在 `turn/end` 之后，它的词才是收尾词。

    只看最后一条 `turn/end` 会把一个「轮完成、会话被预算熔断」的成员读成完成。
    """
    state, lead = _lead(tmp_path, [DONE])
    log, member, _cancel = _member(tmp_path, state, lead)
    log.append("model/response", {"content": "成员做完了"})
    log.append("turn/end", {"turn": 1, "stop_reason": STOP_MODEL_COMPLETED, "steps": 1})
    log.append("session/end", {"stop_reason": STOP_TEAM_BUDGET_EXCEEDED, "steps": 1})

    body = await _notice(state, lead, member)

    assert "status=io_failed" in body
    assert f"stop_reason={STOP_TEAM_BUDGET_EXCEEDED}" in body


# --- N3 / N4：条数纪律 ------------------------------------------------------


@pytest.mark.asyncio
async def test_one_notice_per_member_and_no_second_delivery(tmp_path: Path) -> None:
    """N3：成员收尾恰一条通知；再调一次收尾回调是空操作（条目已摘）。"""
    state, lead = _lead(tmp_path, [DONE])
    log, member, cancel = _member(tmp_path, state, lead)

    await _finish_member(state, member, cancel, log)
    await _drain(lead)
    child_finished(state, member)  # 第二次：活条目已经摘掉，不发通知
    await _drain(lead)

    notices = [item for item in _messages(lead.log) if item["source"]["kind"] == "agent"]
    assert len(notices) == 1
    assert "status=ok" in notices[0]["content"]
    # 已经被轮边界取走：Inbox 不再留一份
    assert len(state.inbox(lead.log.session_id)) == 0


@pytest.mark.asyncio
async def test_a_batch_finishes_into_one_notice_per_member(tmp_path: Path) -> None:
    """N4：两名成员同时收尾（末轮 `MODEL_COMPLETED`，即空闲回收的形状）→ 一人一条。"""
    state, lead = _lead(tmp_path, [DONE] * 5)
    first_log, first, first_cancel = _member(tmp_path, state, lead, session_id="s-a", name="alpha")
    second_log, second, second_cancel = _member(
        tmp_path, state, lead, session_id="s-b", name="beta"
    )

    await _finish_member(state, first, first_cancel, first_log)
    await _finish_member(state, second, second_cancel, second_log)
    await _drain(lead)

    notices = [item for item in _messages(lead.log) if item["source"]["kind"] == "agent"]
    assert len(notices) == 2
    assert [item["source"]["from_name"] for item in notices] == ["alpha", "beta"]
    assert all("status=ok" in item["content"] for item in notices)


# --- N5 / N6：投递纪律 ------------------------------------------------------


@pytest.mark.asyncio
async def test_a_finished_root_does_not_take_a_notice(tmp_path: Path) -> None:
    """N5：根会话已 `ended` → 通知静默丢弃，不抛异常、根日志不变。"""
    state, lead = _lead(tmp_path, [DONE])
    _log, member, _cancel = _member(tmp_path, state, lead)
    _end_with(member, STOP_MODEL_COMPLETED)
    lead.status = SESSION_ENDED
    before = lead.log.last_seq

    notify_lead(state, member, name="builder", roster_root=lead.log.session_id)

    assert lead.log.last_seq == before
    delivery = deliver_to_session(
        state,
        lead.log.session_id,
        AgentMessage(content="再试一次", from_session_id="s-builder", from_name="builder"),
    )
    assert delivery.outcome == TEAM_TARGET_UNKNOWN


@pytest.mark.asyncio
async def test_a_member_without_any_record_notifies_nobody(tmp_path: Path) -> None:
    """N5 的孪生：成员的日志一条记录都没有时不发通知（早退），Lead 的日志与 Inbox 都不动。"""
    state, lead = _lead(tmp_path, [DONE])
    _log, member, _cancel = _member(tmp_path, state, lead)
    before = lead.log.last_seq

    notify_lead(state, member, name="builder", roster_root=lead.log.session_id)
    await _drain(lead)  # 若真发了通知，Lead 会被唤醒跑一轮：日志长度与消息列表都会变

    assert lead.log.last_seq == before
    assert _messages(lead.log) == []


@pytest.mark.asyncio
async def test_a_notice_never_writes_the_member_log(tmp_path: Path) -> None:
    """N6：通知前后子日志字节与 `last_seq` 全等；Lead 只多一条 `source.kind=agent`。"""
    state, lead = _lead(tmp_path, [DONE])
    log, member, cancel = _member(tmp_path, state, lead)
    task = asyncio.create_task(
        run_session_env(prompt="成员任务", entry=ENTRY_SUBAGENT, env=member, cancel=cancel)
    )
    await task
    before = log.path.read_bytes()
    before_seq = log.last_seq

    await _notice(state, lead, member)

    assert log.path.read_bytes() == before
    assert log.last_seq == before_seq
    assert [item["source"]["kind"] for item in _messages(lead.log)] == ["agent"]


# --- N7：长度上限 ----------------------------------------------------------


@pytest.mark.asyncio
async def test_the_text_is_capped_without_cutting_the_prefix(tmp_path: Path) -> None:
    """N7：2000 字符的响应只截 summary 段；`status=` / `stop_reason=` 段完整。"""
    state, lead = _lead(tmp_path, [DONE])
    _log, member, _cancel = _member(tmp_path, state, lead)
    long_text = "长" * 2000
    _end_with(member, STOP_MODEL_COMPLETED, text=long_text)

    body = await _notice(state, lead, member)

    head, reason_segment, summary = body.split("；", 2)
    assert head == "成员 builder 收尾：status=ok"
    assert reason_segment == f"stop_reason={STOP_MODEL_COMPLETED}"
    assert len(summary) == NOTICE_SUMMARY_LIMIT
    assert long_text.startswith(summary)


# --- N9：形状不漂移 --------------------------------------------------------


def test_the_status_table_is_the_stop_reason_vocabulary() -> None:
    """N9：表键恰是 `STOP_REASONS`（加词必须两边一起改），值全在八词内。"""
    assert set(_STOP_REASON_STATUS) == set(STOP_REASONS)
    assert set(_STOP_REASON_STATUS.values()) <= set(get_args(SubagentStatus))


def test_the_receipt_keeps_its_eight_keys(tmp_path: Path) -> None:
    """N9：`tool/result.subagent` 仍恰八键；本 change 不加第九键、不扩词。"""
    meta = _receipt(
        SubagentOutcome(status="ok", session_id=""), tmp_path / "p.jsonl", time.monotonic()
    )

    assert set(meta["subagent"]) == {
        "receipt",
        "child_session_id",
        "status",
        "stop_reason",
        "turns",
        "steps",
        "duration_ms",
        "failure_code",
    }
    assert len(get_args(SubagentStatus)) == 8
