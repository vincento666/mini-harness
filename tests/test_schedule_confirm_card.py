"""seam ②④⑥：日程写入计划确认卡（同一张 kind:'schedule' 卡片的 mode:'plan'）的内核判据。

覆盖：计划存储（进程内存、惰性过期、TTL 1800s）、`schedule_confirm_write_plan` 入参校验与
发卡载荷（无 A-7 四类信息）、整批否决与轮次上限、凭证消费、`toInbox` 参数与不降级。
"""

from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import pytest

from mini_harness.events import read_events
from mini_harness.provider import FixtureProvider
from mini_harness.tools import ToolRegistry
from mini_harness.tools import schedule_plan as sp
from mini_harness.tools import schedule_tools as st
from tool_harness import build_session_env

_ITEMS = [
    {
        "id": "T1",
        "title": "旧任务",
        "kind": "task",
        "projectId": "p1",
        "plainDate": "2026-12-25",
        "startsAt": "10:00",
        "endsAt": "11:00",
        "version": 1,
    },
    {
        "id": "T2",
        "title": "要删的",
        "kind": "task",
        "projectId": "p2",
        "plainDate": "2026-12-26",
        "startsAt": "09:00",
        "endsAt": "10:00",
        "version": 2,
    },
]
_PLAN_ROW = {
    "rowId": "r1",
    "op": "create",
    "write": {
        "title": "新任务",
        "projectId": "p1",
        "kind": "task",
        "plainDate": "2026-12-28",
        "startsAt": "10:00",
        "endsAt": "11:00",
    },
    "reason": "排进空档",
}


def _transport(state_fail: bool = False, inbox_unsupported: bool = False) -> httpx.MockTransport:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == "/api/state":
            if state_fail:
                return httpx.Response(503, json={"error": "unavailable"})
            return httpx.Response(
                200,
                json={"items": _ITEMS},
                headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "1"},
            )
        if request.method == "DELETE":
            return httpx.Response(
                200,
                json={"deleted": True, "id": "T2"},
                headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "2"},
            )
        body = json.loads(request.content)
        item = {
            **body,
            "id": body.get("id", "new-1"),
            "plainDate": body.get("plainDate") if inbox_unsupported else None,
        }
        return httpx.Response(
            200,
            json={"status": "applied", "item": item},
            headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "2"},
        )

    transport = httpx.MockTransport(handler)
    transport.seen = seen  # type: ignore[attr-defined]
    return transport


def _event_text_without_clock(record: Any) -> str:
    """一条事件的正文（排除 `ts` 与 `expires_at` 这类墙钟字段）。

    脱敏断言按解析后的 payload 逐事件检查：`question/asked.expires_at = now + 1800s`
    会写成 `HH:MM` 的 ISO 时间戳，对整份 jsonl 做时间字面子串匹配会随时钟误报。
    """
    payload = dict(record.payload)
    for clock_key in ("ts", "expires_at"):
        payload.pop(clock_key, None)
    return json.dumps(payload, ensure_ascii=False)


def _session_text_without_clock(records: Any) -> str:
    """全会话事件的正文拼接（逐事件剔除墙钟字段）；用于「不含排班正文」断言。"""
    return "\n".join(_event_text_without_clock(record) for record in records)


def _registry(transport: httpx.MockTransport) -> ToolRegistry:
    return ToolRegistry(
        st.schedule_tool_definitions(transport=transport, base_url="http://127.0.0.1:9", token="t")
    )


class _Gate:
    """确认卡应答门：按测试预置的决策返回 JSON 串（或 None 模拟问不到人）。"""

    def __init__(self, answer: dict[str, Any] | None) -> None:
        self._answer = answer
        self.asked: list[str] = []

    async def request(self, *, plan_id: str, question: str) -> str | None:
        self.asked.append(plan_id)
        return None if self._answer is None else json.dumps(self._answer)


async def _env(tmp_path: Path, gate: _Gate | None = None):
    _, env = build_session_env(tmp_path, "s-plan", FixtureProvider(entries=[]), approval="ask")
    return env if gate is None else replace(env, plan_gate=gate)


async def _call(
    env: Any,
    workspace: Path,
    transport: httpx.MockTransport,
    name: str,
    args: dict[str, Any],
    gate: Any = None,
) -> Any:
    from mini_harness.loop.settings import SessionSettings
    from mini_harness.tools.fences import DispatchContext as DC

    settings = SessionSettings(
        workspace=workspace, provider_name="mock", max_steps=4, approval="ask"
    )
    context = DC.from_settings(settings, session=env, plan_gate=gate)
    definition = _registry(transport).lookup(name)
    assert definition is not None
    from pydantic import ValidationError

    try:
        parsed = definition.args_model.model_validate(args)
    except ValidationError as exc:
        from mini_harness.tools.registry import ToolResult

        return ToolResult("TOOL_ARGS_INVALID", f"工具 {name} 的入参不合法：{exc}")
    return await definition.run(parsed, context)


# ---- 计划存储：进程内存 · 惰性过期 · TTL ----


def test_plan_store_is_memory_only_and_expires_lazily(tmp_path: Path) -> None:
    store = sp.PlanStore(ttl=1800.0)
    plan = store.create(
        plan_id="p1", session_id="s1", round=1, rows=[{"row_id": "r1", "op": "create"}]
    )
    assert plan.expires_at - plan.issued_at == pytest.approx(1800.0)
    assert store.get("p1") is plan and store.get("p1").status == "plan"
    # 惰性：比较绝对 deadline（不回写文件、无独立定时器）
    plan.expires_at = time.time() - 1
    assert store.get("p1").status == "expired"
    # 进程结束（内存清空）即销毁、立刻过期
    store.clear()
    assert store.get("p1") is None


def test_plan_store_snapshot_before_and_undone_guard() -> None:
    """B：写前完整前像存内存；已撤销后不可重复补偿；未写入行不可撤销。"""
    store = sp.PlanStore(ttl=1800.0)
    store.create(plan_id="p1", session_id="s1", round=1, rows=[{"row_id": "r1", "op": "update"}])
    full = {
        "id": "T1",
        "title": "旧",
        "kind": "task",
        "projectId": "p1",
        "assigneeId": "m1",
        "timelineRank": "a0",
        "version": 3,
    }
    store.set_before("p1", "r1", full)
    before_result = store.result_of("p1", "r1")
    assert before_result == {"attempts": 0, "succeeded": False, "before": full, "undone": False}
    # 尚未写入：不可撤销
    assert store.mark_undone("p1", "r1") is False
    store.mark_succeeded("p1", "r1", {"plainDate": "2026-12-29"}, before=full)
    done = store.result_of("p1", "r1")
    assert done is not None and done["succeeded"] is True and done["undone"] is False
    assert done["before"] == full and done["actual"] == {"plainDate": "2026-12-29"}
    # 撤销一次成功，再撤销拒绝（不可重复补偿）；实际写入与代价不变
    assert store.mark_undone("p1", "r1") is True
    assert store.mark_undone("p1", "r1") is False
    after = store.result_of("p1", "r1")
    assert after is not None and after["undone"] is True and after["before"] == full
    # 不存在的计划/行：False（幂等、不抛）
    assert store.mark_undone("nope", "r1") is False
    assert store.mark_undone("p1", "rX") is False


def test_redact_plan_arguments_drops_reason_on_plan_write_path() -> None:
    """写工具入参没有 `reason`（extra=forbid）；非法调用带的 reason 文本同样不落日志。"""
    from mini_harness.tools.log_policy import policy_for, redact_arguments, redact_result

    policy = policy_for(
        _registry(httpx.MockTransport(lambda request: httpx.Response(200))).lookup(
            "schedule_create_item"
        )
    )
    raw = {
        "id": "T1",
        "planId": "p1",
        "rowId": "r1",
        "toInbox": True,
        "expectedVersion": 2,
        "title": "机密标题",
        "startsAt": "15:05",
        "endsAt": "16:35",
        "reason": "机密理由-非法入参",
    }
    out = redact_arguments(policy, raw)
    assert out == {
        "id": "T1",
        "planId": "p1",
        "rowId": "r1",
        "toInbox": True,
        "expectedVersion": 2,
    }
    assert "reason" not in out and "title" not in out and "startsAt" not in out
    # 非确认卡路径（无 planId/rowId）原样返回
    plain = {"title": "x", "reason": "r"}
    assert redact_arguments(policy, plain) == plain
    # 写结果里的 item 回显只留 id
    content = json.dumps({"ok": True, "item": {"id": "new-1", "title": "机密标题"}})
    redacted = json.loads(redact_result(policy, "schedule_create_item", raw, content))
    assert redacted["item"] == {"id": "new-1"}
    # 确认卡写路径的入参校验错误（非 JSON 文本，含 input_value='…'）→ 收敛为不含入参值的文案
    err_text = (
        "工具 schedule_create_item 的入参不合法：1 validation error\n"
        "reason\n  Extra inputs are not permitted [type=extra_forbidden, "
        "input_value='机密理由-非法入参', input_type=str]"
    )
    cleaned = redact_result(policy, "schedule_create_item", raw, err_text)
    assert "机密理由-非法入参" not in cleaned and "input_value" not in cleaned
    assert cleaned == "工具 schedule_create_item 的入参不合法（确认卡写路径，不回显入参值）"
    # 非确认卡路径（无 planId/rowId）校验错误原样返回
    err_args = {"title": "x", "startsAt": "bad"}
    assert redact_result(policy, "schedule_create_item", err_args, err_text) == err_text
    # 带确认卡引用键（哪怕形状非法：planId=123 / 只带 planId）同样按确认卡路径脱敏
    malformed = {"planId": 123, "rowId": "r1", "title": "机密标题", "reason": "机密理由"}
    assert redact_arguments(policy, malformed) == {"planId": 123, "rowId": "r1"}
    assert redact_arguments(policy, {"planId": "p1", "title": "机密标题"}) == {"planId": "p1"}
    assert redact_result(policy, "schedule_create_item", malformed, err_text) == cleaned
    # 非 JSON 但**不是校验错误**的文本（内核自产：审批被拒/取消/围栏拒绝/日志写失败）原样返回，
    # 不得误改成「入参不合法」（M1）
    for kernel_text in (
        "没有获得批准：schedule_update_item",
        "工具 schedule_update_item 的派发前被取消",
        "read-only 档位不许可会改动的操作",
        "工具 schedule_create_item 的审批记录写不进日志",
    ):
        assert redact_result(policy, "schedule_create_item", raw, kernel_text) == kernel_text


# ---- 工具入参校验与发卡 ----


async def test_confirm_plan_args_validation(tmp_path: Path) -> None:
    env, transport = await _env(tmp_path), _transport()
    bad_cases = [
        {"rows": []},
        {"rows": [dict(_PLAN_ROW)] * 51},
        {"rows": [_PLAN_ROW, dict(_PLAN_ROW)]},
        {"rows": [dict(_PLAN_ROW, reason="  ")]},
    ]
    for args in bad_cases:
        outcome = await _call(env, tmp_path, transport, "schedule_confirm_write_plan", args)
        assert outcome.outcome == "TOOL_ARGS_INVALID", args


async def test_confirm_plan_issues_card_without_a7_info_or_body_in_log(tmp_path: Path) -> None:
    gate = _Gate(
        {
            "rows": [{"row_id": "r1", "adopt": True, "to_inbox": False}],
            "reject_all": False,
            "opinion": "",
        }
    )
    env, transport = await _env(tmp_path, gate), _transport()
    outcome = await _call(
        env, tmp_path, transport, "schedule_confirm_write_plan", {"rows": [_PLAN_ROW]}, gate
    )
    assert outcome.outcome == "OK"
    data = json.loads(outcome.content)
    assert data["ok"] is True and data["reject_all"] is False
    plan = sp.PLAN_STORE.get(data["plan_id"])
    assert plan is not None and plan.status == "plan" and plan.round == 1
    row = plan.rows[0]
    # 逐行可见条目：目标 / 项目 / 操作 / 时间；无 A-7 四类信息
    assert set(row["display"]) == {"title", "projectId", "op", "before", "after"}
    assert "schema" not in row and "context" not in row and "state" not in row
    records = read_events(env.log.path)
    assert isinstance(records, list)
    asked = [r for r in records if r.type == "question/asked"]
    assert (
        asked
        and asked[0].payload["kind"] == "schedule-plan"
        and asked[0].payload["question_id"] == data["plan_id"]
    )
    assert asked[0].payload["round"] == 1 and asked[0].payload["max_rounds"] == 3
    # 计划正文不进日志
    assert "新任务" not in json.dumps(asked[0].payload, ensure_ascii=False)
    answered = [r for r in records if r.type == "question/answered"]
    assert answered and answered[0].payload["plan_id"] == data["plan_id"]


async def test_confirm_plan_preread_failure_does_not_issue_card(tmp_path: Path) -> None:
    env, transport = await _env(tmp_path, _Gate(None)), _transport(state_fail=True)
    outcome = await _call(
        env, tmp_path, transport, "schedule_confirm_write_plan", {"rows": [_PLAN_ROW]}, _Gate(None)
    )
    assert (
        outcome.outcome == "NETWORK_ERROR"
        and json.loads(outcome.content)["error"]["retryable"] is True
    )
    records = read_events(env.log.path)
    assert isinstance(records, list) and not any(r.type == "question/asked" for r in records)


async def test_confirm_plan_unavailable_gate_never_fabricates_answer(tmp_path: Path) -> None:
    env, transport = await _env(tmp_path), _transport()
    outcome = await _call(
        env, tmp_path, transport, "schedule_confirm_write_plan", {"rows": [_PLAN_ROW]}
    )
    assert outcome.outcome == "QUESTION_UNAVAILABLE"
    records = read_events(env.log.path)
    assert isinstance(records, list) and not any(r.type == "question/answered" for r in records)


# ---- 整批否决与轮次 ----


async def test_reject_all_and_round_limit(tmp_path: Path) -> None:
    gate = _Gate({"rows": [], "reject_all": True, "opinion": ""})
    env, transport = await _env(tmp_path, gate), _transport()
    for _ in range(2):
        env.log.append(
            "question/answered",
            {"question_id": "old", "answer": "{}", "kind": "schedule-plan", "reject_all": True},
        )
    rejected = await _call(
        env, tmp_path, transport, "schedule_confirm_write_plan", {"rows": [_PLAN_ROW]}, gate
    )
    assert rejected.outcome == "PLAN_ROUND_LIMIT"


# ---- toInbox 参数 ----


async def test_to_inbox_parameter_and_no_degrade(tmp_path: Path) -> None:
    transport = _transport()
    env = await _env(tmp_path)
    ok = await _call(
        env,
        tmp_path,
        transport,
        "schedule_create_item",
        {
            "title": "x",
            "kind": "task",
            "projectId": "p1",
            "toInbox": True,
            "reason": "测试落 inbox",
        },
    )
    assert ok.outcome == "OK"
    body = json.loads(transport.seen[-1].content)  # type: ignore[attr-defined]
    assert body.get("inbox") is True and "toInbox" not in body and "planId" not in body
    # 适配层未支持：写入后 plainDate 仍在 → 结构化失败、不降级
    bad = await _call(
        env,
        tmp_path,
        _transport(inbox_unsupported=True),
        "schedule_create_item",
        {
            "title": "x",
            "kind": "task",
            "projectId": "p1",
            "toInbox": True,
            "plainDate": "2026-12-28",
            "reason": "测试落 inbox 不降级",
        },
    )
    assert (
        bad.outcome == "TOOL_IO_FAILED"
        and json.loads(bad.content)["error"]["code"] == "SCHEDULE_INBOX_UNSUPPORTED"
    )
    # delete 不接受 toInbox
    denied = await _call(
        env,
        tmp_path,
        transport,
        "schedule_delete_item",
        {"id": "T2", "toInbox": True, "reason": "测试 delete 不接受 toInbox"},
    )
    assert denied.outcome == "TOOL_ARGS_INVALID"


# ---- 真实回合：会话事件日志里查不到计划行正文（11 §1 硬规则） ----


async def test_real_turn_log_has_no_plan_body(tmp_path: Path) -> None:
    import asyncio

    from mini_harness.loop import ENTRY_RUN
    from mini_harness.loop.turn_loop import run_session_env
    from tool_harness import DONE, tool_call_entry

    magic_title, magic_date, magic_reason = (
        "机密标题-张冠李戴-9527",
        "2026-12-05",
        "机密理由-单独出现",
    )
    plan_rows = [
        {
            "rowId": "r1",
            "op": "create",
            "write": {
                "title": magic_title,
                "kind": "task",
                "projectId": "p1",
                "plainDate": magic_date,
                "startsAt": "13:15",
                "endsAt": "14:45",
            },
            "reason": magic_reason,
        }
    ]
    gate = _Gate(
        {
            "rows": [{"row_id": "r1", "adopt": True, "to_inbox": False}],
            "reject_all": False,
            "opinion": "",
        }
    )
    transport = _transport()
    registry = _registry(transport)
    log, env = build_session_env(
        tmp_path,
        "s-turn-plan",
        FixtureProvider(
            entries=[
                tool_call_entry("schedule_confirm_write_plan", "c-plan", rows=plan_rows),
                DONE,
            ]
        ),
        registry=registry,
    )
    env = replace(env, plan_gate=gate)
    await run_session_env(prompt="排个计划", entry=ENTRY_RUN, env=env, cancel=asyncio.Event())

    # 会话事件日志（含 model/response、tool/call、context/assembled）里查不到计划行正文。
    # 逐事件解析后再查，并排除 ts / expires_at 这类墙钟字段（否则 ISO 时间戳会撞串时间字面）。
    records = read_events(log.path)
    assert isinstance(records, list)
    scanned = _session_text_without_clock(records)
    assert magic_title not in scanned and magic_date not in scanned and magic_reason not in scanned
    assert "13:15" not in scanned and "14:45" not in scanned
    asked = [
        r
        for r in records
        if r.type == "question/asked" and r.payload.get("kind") == "schedule-plan"
    ]
    assert asked and asked[0].payload["question_id"] and asked[0].payload["rows_count"] == 1
    answered = [r for r in records if r.type == "question/answered"]
    assert answered and answered[0].payload["plan_id"] == asked[0].payload["question_id"]
    plan = sp.PLAN_STORE.get(asked[0].payload["question_id"])
    assert plan is not None and plan.rows[0]["write"]["title"] == magic_title


# ---- 复核 A：带显式时间覆盖的真实回合，全部事件里查不到排班正文 ----


async def test_real_turn_explicit_time_override_log_has_no_schedule_body(tmp_path: Path) -> None:
    """写调用带显式时间覆盖（冲突重试的形状）时，整个会话 jsonl 仍查不到排班正文。

    扫描全部事件：`model/response` / `tool/call` / `approval/request` / `context/assembled` /
    `tool/result`（含写入的 item 回显）。
    """
    import asyncio

    from mini_harness.loop import ENTRY_RUN
    from mini_harness.loop.turn_loop import run_session_env
    from tool_harness import DONE, tool_call_entry

    magic_title = "机密标题-覆盖写-3141"
    magic_date = "2026-12-06"
    magic_reason = "机密理由-覆盖写"
    plan_rows = [
        {
            "rowId": "r1",
            "op": "create",
            "write": {
                "title": magic_title,
                "kind": "task",
                "projectId": "p1",
                "plainDate": magic_date,
                "startsAt": "13:15",
                "endsAt": "14:45",
            },
            "reason": magic_reason,
        }
    ]
    gate = _Gate(
        {
            "rows": [{"row_id": "r1", "adopt": True, "to_inbox": False}],
            "reject_all": False,
            "opinion": "",
        }
    )
    transport = _transport()
    registry = _registry(transport)
    log, env = build_session_env(
        tmp_path,
        "s-turn-override",
        FixtureProvider(
            entries=[
                # 计划 id = tool_call_id = "c-plan"
                tool_call_entry("schedule_confirm_write_plan", "c-plan", rows=plan_rows),
                # 写调用（凭证路径）：显式时间覆盖 15:05/16:35 + 同值 body
                tool_call_entry(
                    "schedule_create_item",
                    "c-write",
                    planId="c-plan",
                    rowId="r1",
                    title=magic_title,
                    kind="task",
                    projectId="p1",
                    plainDate=magic_date,
                    startsAt="15:05",
                    endsAt="16:35",
                ),
                DONE,
            ]
        ),
        registry=registry,
    )
    env = replace(env, plan_gate=gate)
    await run_session_env(prompt="排个计划再调整", entry=ENTRY_RUN, env=env, cancel=asyncio.Event())

    # 写阶段（含显式时间覆盖）的排班正文不得出现在任何事件里；
    # 逐事件解析后按 payload 检查并剔除 ts / expires_at（墙钟时间戳会撞串时间字面）。
    records = read_events(log.path)
    assert isinstance(records, list)
    scanned = _session_text_without_clock(records)
    assert magic_title not in scanned
    assert magic_date not in scanned
    assert magic_reason not in scanned
    for t in ("13:15", "14:45", "15:05", "16:35"):
        assert t not in scanned, t
    # 写入调用确实走过（凭证 APPROVED、tool/result 为 OK），但结果不回显整条 item
    result = next(
        r for r in records if r.type == "tool/result" and r.payload.get("tool_call_id") == "c-write"
    )
    assert result.payload["outcome"] == "OK"
    body = json.loads(str(result.payload["content"]))
    assert isinstance(body.get("item"), dict) and set(body["item"]) <= {"id"}
    # 显式覆盖生效（写到了 mock 传输层）：说明覆盖路径真的走过，不是被忽略
    sent = json.loads(transport.seen[-1].content)  # type: ignore[attr-defined]
    assert sent["startsAt"] == "15:05" and sent["endsAt"] == "16:35"
    assert sent["title"] == magic_title


async def test_real_turn_plan_body_assertion_survives_colliding_expires_at(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """墙钟撞串回归：`expires_at = now + 1800s` 在 14:15 UTC 时恰含 `14:45`。

    脱敏断言按解析后 payload 逐事件检查（剔除 ts / expires_at），因此即使 expires_at 撞上
    计划里的时间字面也不误报；同时确认计划正文真的不在任何事件里。
    """
    import asyncio

    from mini_harness.loop import ENTRY_RUN
    from mini_harness.loop import turn_loop as tl
    from mini_harness.loop.turn_loop import run_session_env
    from mini_harness.tools import schedule_plan as sp
    from tool_harness import DONE, tool_call_entry

    # 固定时钟：now = 14:15:00 UTC → expires_at = 14:45:00 UTC（含 "14:45"）
    fixed = 1767190500.0  # 2025-12-31T14:15:00+00:00
    real_time = time.time
    monkeypatch.setattr(tl.time, "time", lambda: fixed)
    monkeypatch.setattr(sp.time, "time", lambda: fixed)

    magic_title, magic_date, magic_reason = "机密标题-撞串-7777", "2026-12-06", "机密理由-撞串"
    plan_rows = [
        {
            "rowId": "r1",
            "op": "create",
            "write": {
                "title": magic_title,
                "kind": "task",
                "projectId": "p1",
                "plainDate": magic_date,
                "startsAt": "13:15",
                "endsAt": "14:45",
            },
            "reason": magic_reason,
        }
    ]
    gate = _Gate(
        {
            "rows": [{"row_id": "r1", "adopt": True, "to_inbox": False}],
            "reject_all": False,
            "opinion": "",
        }
    )
    transport = _transport()
    registry = _registry(transport)
    log, env = build_session_env(
        tmp_path,
        "s-turn-collide",
        FixtureProvider(
            entries=[
                tool_call_entry("schedule_confirm_write_plan", "c-plan", rows=plan_rows),
                DONE,
            ]
        ),
        registry=registry,
    )
    env = replace(env, plan_gate=gate)
    try:
        await run_session_env(prompt="排个计划", entry=ENTRY_RUN, env=env, cancel=asyncio.Event())
    finally:
        monkeypatch.setattr(tl.time, "time", real_time)

    records = read_events(log.path)
    assert isinstance(records, list)
    asked = [
        r
        for r in records
        if r.type == "question/asked" and r.payload.get("kind") == "schedule-plan"
    ]
    assert asked
    # 撞串确实发生：expires_at 的 ISO 时间戳里带 14:45
    assert "14:45" in str(asked[0].payload["expires_at"])
    # 但逐事件剔除墙钟字段后，计划时间 / 正文都查不到 → 不误报
    scanned = _session_text_without_clock(records)
    assert "14:45" not in scanned and "13:15" not in scanned
    assert magic_title not in scanned and magic_date not in scanned and magic_reason not in scanned


# ---- 第四轮复核：确认卡写路径的非法入参不得经校验错误回显进 tool/result / context/assembled ----


async def test_real_turn_invalid_args_on_plan_path_do_not_echo_input_values(
    tmp_path: Path,
) -> None:
    """确认卡写路径（planId+rowId 齐备）的入参校验失败：错误文本不回显入参值。

    覆盖两条：非法 `reason`（写工具入参不存在该字段）与非法 `startsAt`（值取自计划正文的
    标题——计划的 `title` 不进日志，但若被当时间传进来，校验错误文本会带 `input_value`）。
    断言 `tool/result` 与 `context/assembled` 里查不到入参值；非确认卡路径保持既有行为。
    """
    import asyncio

    from mini_harness.loop import ENTRY_RUN
    from mini_harness.loop.turn_loop import run_session_env
    from tool_harness import DONE, tool_call_entry

    magic_title = "机密标题-非法入参-4242"
    magic_reason = "机密理由-非法入参-4242"
    magic_bad_time = "机密标题-非法入参-4242"
    plan_rows = [
        {
            "rowId": "r1",
            "op": "create",
            "write": {
                "title": magic_title,
                "kind": "task",
                "projectId": "p1",
                "plainDate": "2026-12-28",
            },
            "reason": magic_reason,
        }
    ]
    gate = _Gate(
        {
            "rows": [{"row_id": "r1", "adopt": True, "to_inbox": False}],
            "reject_all": False,
            "opinion": "",
        }
    )
    transport = _transport()
    registry = _registry(transport)
    log, env = build_session_env(
        tmp_path,
        "s-turn-invalid",
        FixtureProvider(
            entries=[
                tool_call_entry("schedule_confirm_write_plan", "c-plan", rows=plan_rows),
                # 非法入参 1：带 reason（写工具入参 extra=forbid，不存在 reason）
                tool_call_entry(
                    "schedule_create_item",
                    "c-bad-reason",
                    planId="c-plan",
                    rowId="r1",
                    title=magic_title,
                    kind="task",
                    projectId="p1",
                    reason=magic_reason,
                ),
                # 非法入参 2：startsAt 取计划标题（startsAt 有 HH:MM pattern → 校验失败）
                tool_call_entry(
                    "schedule_create_item",
                    "c-bad-time",
                    planId="c-plan",
                    rowId="r1",
                    title=magic_title,
                    kind="task",
                    projectId="p1",
                    startsAt=magic_bad_time,
                    endsAt="16:00",
                ),
                DONE,
            ]
        ),
        registry=registry,
    )
    env = replace(env, plan_gate=gate)
    await run_session_env(prompt="排个计划", entry=ENTRY_RUN, env=env, cancel=asyncio.Event())

    records = read_events(log.path)
    assert isinstance(records, list)
    scanned = _session_text_without_clock(records)
    # 非法入参值不得出现在任何事件（tool/result 的校验错误文本、context/assembled 的回喂）
    assert magic_reason not in scanned
    assert magic_bad_time not in scanned
    assert magic_title not in scanned
    # 两条非法调用确实产生了 TOOL_ARGS_INVALID 结果，但错误文本不含入参值
    for call_id in ("c-bad-reason", "c-bad-time"):
        result = next(
            r
            for r in records
            if r.type == "tool/result" and r.payload.get("tool_call_id") == call_id
        )
        assert result.payload["outcome"] == "TOOL_ARGS_INVALID"
        content = str(result.payload["content"])
        assert "input_value" not in content and "机密" not in content
        assert "入参不合法" in content
    # context/assembled 的回喂也不带入参值
    assembled = [r for r in records if r.type == "context/assembled"]
    assert assembled
    assert magic_reason not in _session_text_without_clock(assembled)
    assert magic_bad_time not in _session_text_without_clock(assembled)


# ---- 第五轮复核 M1：确认卡写路径的「非校验错误」纯文本结果保持原样（不被误标成入参不合法） ----


async def test_real_turn_denied_approval_on_plan_path_keeps_real_reason(
    tmp_path: Path,
) -> None:
    """确认卡写路径上审批被拒（凭证未消费回落审批门 → DENIED）时，`tool/result` 仍是
    `DENIED_BY_APPROVAL` 与真实原因（「没有获得批准」），不是「入参不合法」，也不含入参值。

    场景：计划行被整批采纳但该行 `adopt=false`（凭证不成立）→ 写调用带 `planId`+`rowId`
    回落到逐条审批门 → 审批门 DENIED。`tool/result` 必须给模型真实原因。
    """
    import asyncio

    from mini_harness.loop import ENTRY_RUN
    from mini_harness.loop.turn_loop import run_session_env
    from tool_harness import DONE, tool_call_entry

    class _DenyGate:
        def __init__(self) -> None:
            self.asked: list[str] = []

        async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> str:
            self.asked.append(tool_name)
            return "DENIED"

    magic_title = "机密标题-审批拒-5151"
    magic_reason = "机密理由-审批拒-5151"
    plan_rows = [
        {
            "rowId": "r1",
            "op": "create",
            "write": {
                "title": magic_title,
                "kind": "task",
                "projectId": "p1",
                "plainDate": "2026-12-28",
                "startsAt": "13:15",
                "endsAt": "14:45",
            },
            "reason": magic_reason,
        }
    ]
    # 人把这一行**不采纳** → 凭证核验不通过 → 回落逐条审批门（被拒）
    gate = _Gate(
        {
            "rows": [{"row_id": "r1", "adopt": False, "to_inbox": False}],
            "reject_all": False,
            "opinion": "",
        }
    )
    deny = _DenyGate()
    transport = _transport()
    registry = _registry(transport)
    log, env = build_session_env(
        tmp_path,
        "s-turn-denied",
        FixtureProvider(
            entries=[
                tool_call_entry("schedule_confirm_write_plan", "c-plan", rows=plan_rows),
                # 写调用（确认卡路径的引用形状，但该行未采纳 → 凭证不成立）
                tool_call_entry(
                    "schedule_create_item",
                    "c-denied",
                    planId="c-plan",
                    rowId="r1",
                    title=magic_title,
                    kind="task",
                    projectId="p1",
                    startsAt="15:05",
                    endsAt="16:35",
                ),
                DONE,
            ]
        ),
        registry=registry,
        approval="ask",
        approval_gate=deny,
    )
    env = replace(env, plan_gate=gate)
    await run_session_env(prompt="排个计划", entry=ENTRY_RUN, env=env, cancel=asyncio.Event())

    records = read_events(log.path)
    assert isinstance(records, list)
    result = next(
        r
        for r in records
        if r.type == "tool/result" and r.payload.get("tool_call_id") == "c-denied"
    )
    content = str(result.payload["content"])
    # M1 回归：真实原因保持（不是「入参不合法」），且不含入参值
    assert result.payload["outcome"] == "DENIED_BY_APPROVAL"
    assert content.startswith("没有获得批准")
    assert "入参不合法" not in content
    assert "input_value" not in content
    for secret in (magic_title, magic_reason, "13:15", "14:45", "15:05", "16:35"):
        assert secret not in _session_text_without_clock(records), secret
    # 回落审批门确实被问过（凭证不成立时照常问人）
    assert deny.asked == ["schedule_create_item"]


async def test_real_turn_malformed_plan_ref_on_write_still_redacts(
    tmp_path: Path,
) -> None:
    """非法形状的确认卡引用（`planId=123`、只带 `planId` 不带 `rowId`）同样是确认卡写路径：

    入参（`model/response`/`tool/call`/`approval/request`）与校验错误文本（`tool/result`）都不得
    回显排班正文（按「带确认卡引用键」判定，不要求两键都是合法字符串）。
    """
    import asyncio

    from mini_harness.loop import ENTRY_RUN
    from mini_harness.loop.turn_loop import run_session_env
    from tool_harness import DONE, tool_call_entry

    magic_title = "机密标题-非法引用-8383"
    magic_reason = "机密理由-非法引用-8383"
    plan_rows = [
        {
            "rowId": "r1",
            "op": "create",
            "write": {
                "title": magic_title,
                "kind": "task",
                "projectId": "p1",
                "plainDate": "2026-12-28",
                "startsAt": "13:15",
                "endsAt": "14:45",
            },
            "reason": magic_reason,
        }
    ]
    gate = _Gate(
        {
            "rows": [{"row_id": "r1", "adopt": True, "to_inbox": False}],
            "reject_all": False,
            "opinion": "",
        }
    )
    transport = _transport()
    registry = _registry(transport)
    log, env = build_session_env(
        tmp_path,
        "s-turn-malformed-ref",
        FixtureProvider(
            entries=[
                tool_call_entry("schedule_confirm_write_plan", "c-plan", rows=plan_rows),
                # 非法形状 1：planId=123（非字符串）+ 同值 body
                tool_call_entry(
                    "schedule_create_item",
                    "c-bad-planid",
                    planId=123,
                    rowId="r1",
                    title=magic_title,
                    kind="task",
                    projectId="p1",
                    startsAt="13:15",
                    endsAt="14:45",
                ),
                # 非法形状 2：只带 planId，不带 rowId
                tool_call_entry(
                    "schedule_create_item",
                    "c-only-planid",
                    planId="c-plan",
                    title=magic_title,
                    kind="task",
                    projectId="p1",
                ),
                DONE,
            ]
        ),
        registry=registry,
    )
    env = replace(env, plan_gate=gate)
    await run_session_env(prompt="排个计划", entry=ENTRY_RUN, env=env, cancel=asyncio.Event())

    records = read_events(log.path)
    assert isinstance(records, list)
    scanned = _session_text_without_clock(records)
    assert magic_title not in scanned
    assert magic_reason not in scanned
    assert "13:15" not in scanned and "14:45" not in scanned
    # 非法形状 1（planId=123）：Pydantic 校验失败 → TOOL_ARGS_INVALID，错误文本收敛为不含入参值
    bad = next(
        r
        for r in records
        if r.type == "tool/result" and r.payload.get("tool_call_id") == "c-bad-planid"
    )
    assert bad.payload["outcome"] == "TOOL_ARGS_INVALID"
    bad_content = str(bad.payload["content"])
    assert "input_value" not in bad_content and "机密" not in bad_content
    assert "入参不合法" in bad_content
    # 非法形状 2（只带 planId）：不触发校验错误，但同样按确认卡写路径脱敏（tool/call 参数已收敛）
    only = next(
        r
        for r in records
        if r.type == "tool/result" and r.payload.get("tool_call_id") == "c-only-planid"
    )
    assert only.payload["outcome"] in ("OK", "TOOL_ARGS_INVALID")
    call = next(
        r
        for r in records
        if r.type == "tool/call" and r.payload.get("tool_call_id") == "c-only-planid"
    )
    args = call.payload["arguments"]
    assert set(args) <= {"id", "planId", "rowId", "toInbox", "expectedVersion"}
    # 两条调用的结果与全局扫描都不含排班正文（上面已断言 scanned 无正文）


# ---- 流式入口：durable `assistant/chunk` 的 tool-call-delta.fragment 也不落排班正文 ----


async def test_real_turn_streaming_chunk_log_has_no_plan_body(tmp_path: Path) -> None:
    """流式入口下，确认卡的 rows 正文也不进 durable `assistant/chunk`（ADR-0084 流式收口）。

    路径：provider 的 tool_deltas → `turn_loop._capture_sinks.tool` 过策略 → `producer.tool`
    → `assistant/chunk` 落盘。片段是未解析的 JSON 文本，非原样档策略置空串（块边界照发），
    正文只经 `model/response` / `tool/call` 的入参侧策略进日志。
    """
    import asyncio

    from mini_harness.loop import ENTRY_RUN
    from mini_harness.loop.turn_loop import run_session_env
    from mini_harness.session.stream import SessionStream
    from tool_harness import DONE, tool_call_entry

    magic_title = "机密标题-流式-6061"
    magic_reason = "机密理由-流式-6061"
    plan_rows = [
        {
            "rowId": "r1",
            "op": "create",
            "write": {
                "title": magic_title,
                "kind": "task",
                "projectId": "p1",
                "plainDate": "2026-12-07",
                "startsAt": "13:15",
                "endsAt": "14:45",
            },
            "reason": magic_reason,
        }
    ]
    gate = _Gate(
        {
            "rows": [{"row_id": "r1", "adopt": True, "to_inbox": False}],
            "reject_all": False,
            "opinion": "",
        }
    )
    fragment = json.dumps({"rows": plan_rows}, ensure_ascii=False)
    entry = tool_call_entry("schedule_confirm_write_plan", "c-plan", rows=plan_rows)
    entry["tool_deltas"] = [{"index": 0, "arguments": fragment}]
    stream = SessionStream()
    log, env = build_session_env(
        tmp_path,
        "s-turn-stream-plan",
        FixtureProvider(entries=[entry, DONE]),
        registry=_registry(_transport()),
        stream=stream,
    )
    stream.attach_durable(lambda chunk: log.append("assistant/chunk", chunk.payload()))
    env = replace(env, plan_gate=gate)
    await run_session_env(prompt="排个计划", entry=ENTRY_RUN, env=env, cancel=asyncio.Event())

    records = read_events(log.path)
    assert isinstance(records, list)
    chunks = [r for r in records if r.type == "assistant/chunk"]
    deltas = [c for c in chunks if c.payload.get("type") == "tool-call-delta"]
    assert deltas, "流式入口应当落 tool-call-delta 块（含空白片段保活）"
    assert all(c.payload.get("fragment") == "" for c in deltas)
    # 整份日志仍查不到计划行正文（含 assistant/chunk）
    scanned = _session_text_without_clock(records)
    assert magic_title not in scanned and magic_reason not in scanned
    assert "13:15" not in scanned and "14:45" not in scanned


async def test_real_turn_streaming_chunk_keeps_read_tool_fragment_verbatim(tmp_path: Path) -> None:
    """读工具的流式片段照旧原样落 `assistant/chunk`（原样档策略，不改既有流式行为）。"""
    import asyncio

    from mini_harness.loop import ENTRY_RUN
    from mini_harness.loop.turn_loop import run_session_env
    from mini_harness.session.stream import SessionStream
    from tool_harness import DONE, tool_call_entry

    entry = tool_call_entry("schedule_list_items", "c-read", includePending=True)
    entry["tool_deltas"] = [{"index": 0, "arguments": '{"includePending": true}'}]
    stream = SessionStream()
    log, env = build_session_env(
        tmp_path,
        "s-turn-stream-read",
        FixtureProvider(entries=[entry, DONE]),
        registry=_registry(_transport()),
        stream=stream,
    )
    stream.attach_durable(lambda chunk: log.append("assistant/chunk", chunk.payload()))
    await run_session_env(prompt="列一下", entry=ENTRY_RUN, env=env, cancel=asyncio.Event())

    records = read_events(log.path)
    assert isinstance(records, list)
    deltas = [
        r
        for r in records
        if r.type == "assistant/chunk" and r.payload.get("type") == "tool-call-delta"
    ]
    assert [d.payload["fragment"] for d in deltas] == ['{"includePending": true}']
