"""seam ②⑥：确认卡凭证——冲突同 intent 重试、重试上限、越界回落、未采纳/整批否决/跨会话回落。

覆盖复核指出的缺口：判据 8 的核心分支（此前只有凭证主路径一条）。
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import httpx

from mini_harness.tools import schedule_plan as sp
from test_schedule_confirm_card_http import (
    _PLAN_ROW,
    _AskGate,
    _call,
    _dispatch,
    _env,
    _Gate,
    _transport,
)


def _redact_write_result(name: str, plan_id: str, content: str) -> str:
    """按工具自己声明的日志策略过结果侧（原 `turn_loop._redact_write_result` 的等价调用）。"""
    import httpx

    from mini_harness.tools import schedule_tools as st
    from mini_harness.tools.log_policy import policy_for, redact_result
    from mini_harness.tools.registry import ToolRegistry

    registry = ToolRegistry(
        st.schedule_tool_definitions(
            transport=httpx.MockTransport(lambda request: httpx.Response(200)),
            base_url="http://127.0.0.1:9",
            token="t",
        )
    )
    policy = policy_for(registry.lookup(name))
    return redact_result(policy, name, {"planId": plan_id, "rowId": "r2"}, content)


_UPDATE_ROW = {
    "rowId": "r2",
    "op": "update",
    "targetId": "T1",
    "write": {"plainDate": "2026-12-29", "startsAt": "14:00", "endsAt": "15:00"},
    "reason": "顺延",
}
_DELETE_ROW = {"rowId": "r3", "op": "delete", "targetId": "T2", "write": {}, "reason": "撤下"}


def _conflict_transport(conflicts: int = 999) -> httpx.MockTransport:
    """写回冲突码 `conflicts` 次（模拟 workbench 返回码为权威），之后成功。"""
    seen: list[httpx.Request] = []
    state = {"left": conflicts}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.method == "GET" and request.url.path.startswith("/api/items/"):
            # 写前完整前像（只读快照）：独立于冲突码，照常返回完整条目
            return httpx.Response(
                200,
                json={
                    "item": {
                        "id": request.url.path.rsplit("/", 1)[-1],
                        "title": "旧任务",
                        "kind": "task",
                        "projectId": "p1",
                        "status": "planned",
                        "plainDate": "2026-12-25",
                        "startsAt": "10:00",
                        "endsAt": "11:00",
                        "version": 1,
                    }
                },
                headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "1"},
            )
        if request.url.path == "/api/state":
            return httpx.Response(
                200,
                json={"items": []},
                headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "1"},
            )
        if request.method == "DELETE":
            return httpx.Response(
                200,
                json={"deleted": True, "id": "T2"},
                headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "2"},
            )
        if state["left"] > 0:
            state["left"] -= 1
            return httpx.Response(
                409,
                json={
                    "error": "已有计划无法覆盖",
                    "errorDetail": {
                        "code": "SCHEDULE_CONFLICT",
                        "detail": "已有计划无法覆盖",
                        "retryable": True,
                        "field": None,
                        "details": {},
                        "epoch": "e1",
                        "revision": 2,
                    },
                },
                headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "2"},
            )
        body = json.loads(request.content)
        return httpx.Response(
            200,
            json={"status": "applied", "item": {**body, "id": "new-1"}},
            headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "2"},
        )

    transport = httpx.MockTransport(handler)
    transport.seen = seen  # type: ignore[attr-defined]
    return transport


async def _plan_env(tmp_path: Path, rows: list[dict[str, Any]], decisions: list[dict[str, Any]]):
    gate = _Gate({"rows": decisions, "reject_all": False, "opinion": ""})
    env = await _env(tmp_path, gate)
    transport = _transport()
    out = await _call(env, tmp_path, transport, "schedule_confirm_write_plan", {"rows": rows}, gate)
    assert out.outcome == "OK"
    return env, transport, json.loads(out.content)["plan_id"]


async def test_conflict_retry_same_intent_reuses_credential(tmp_path: Path) -> None:
    """冲突后同 intent 调整时间/时长重试：仍算同一次批准（不回落审批门），最多 3 次尝试。"""
    env, _transport_unused, plan_id = await _plan_env(
        tmp_path,
        [_UPDATE_ROW],
        [{"row_id": "r2", "adopt": True, "to_inbox": False}],
    )
    conflict = _conflict_transport(conflicts=999)  # 一直冲突：试到上限
    for i in range(3):
        g = _AskGate()
        res = await _dispatch(
            tmp_path,
            env,
            conflict,
            g,
            "schedule_update_item",
            {"planId": plan_id, "rowId": "r2", "startsAt": f"{16 + i}:00"},
        )
        assert g.asked == [] and res.approval == "APPROVED"
        assert res.result.outcome == "TOOL_IO_FAILED"
        # M1 回归护栏（第六轮补）：确认卡写路径上 workbench 409 的返回码与原因经脱敏后仍完整保留
        body = json.loads(res.result.content)
        assert body["error"]["code"] == "SCHEDULE_CONFLICT"
        assert body["error"]["detail"] == "已有计划无法覆盖"
        # 同形状再经日志策略（JSON 分支只收 item，不碰 error 信封）
        redacted = json.loads(
            _redact_write_result("schedule_update_item", plan_id, res.result.content)
        )
        assert redacted["error"]["code"] == "SCHEDULE_CONFLICT"
        assert redacted["error"]["detail"] == "已有计划无法覆盖"
    # 第 4 次（超上限 3 次）→ 回落审批门
    g4 = _AskGate()
    await _dispatch(
        tmp_path,
        env,
        conflict,
        g4,
        "schedule_update_item",
        {"planId": plan_id, "rowId": "r2", "startsAt": "20:00"},
    )
    assert g4.asked == ["schedule_update_item"]

    # 结果回卡可见：冲突后调整成功的那次把实际写入参数（startsAt）记在计划行
    env2, _t2, plan2 = await _plan_env(
        tmp_path / "ok", [_UPDATE_ROW], [{"row_id": "r2", "adopt": True, "to_inbox": False}]
    )
    once = _conflict_transport(conflicts=1)
    g = _AskGate()
    await _dispatch(
        tmp_path / "ok", env2, once, g, "schedule_update_item", {"planId": plan2, "rowId": "r2"}
    )
    assert g.asked == [] and once.seen[-1].method == "PUT"
    g2 = _AskGate()
    res2 = await _dispatch(
        tmp_path / "ok",
        env2,
        once,
        g2,
        "schedule_update_item",
        {"planId": plan2, "rowId": "r2", "startsAt": "16:00", "endsAt": "17:00"},
    )
    assert g2.asked == [] and res2.result.outcome == "OK"
    actual = sp.PLAN_STORE.result_of(plan2, "r2")
    assert actual is not None and actual["succeeded"] is True
    assert actual["actual"]["startsAt"] == "16:00" and actual["actual"]["endsAt"] == "17:00"


async def test_out_of_intent_falls_back_to_approval_gate(tmp_path: Path) -> None:
    """换目标条目 / 换操作类型 / 改落 inbox → 越界，必须重新勾选（回落逐条审批门）。"""
    env, transport, plan_id = await _plan_env(
        tmp_path,
        [_UPDATE_ROW, _DELETE_ROW],
        [
            {"row_id": "r2", "adopt": True, "to_inbox": False},
            {"row_id": "r3", "adopt": True, "to_inbox": False},
        ],
    )
    # 换目标条目（id 改成 T2，计划行是 T1）
    g = _AskGate()
    await _dispatch(
        tmp_path,
        env,
        transport,
        g,
        "schedule_update_item",
        {"id": "T2", "planId": plan_id, "rowId": "r2", "plainDate": "2026-12-30"},
    )
    assert g.asked == ["schedule_update_item"]
    # 换操作类型（r2 是 update，却用 delete 工具）
    g = _AskGate()
    await _dispatch(
        tmp_path, env, transport, g, "schedule_delete_item", {"planId": plan_id, "rowId": "r2"}
    )
    assert g.asked == ["schedule_delete_item"]
    # 改落 inbox（人勾的是不落，agent 显式传 toInbox=true）
    g = _AskGate()
    await _dispatch(
        tmp_path,
        env,
        transport,
        g,
        "schedule_update_item",
        {"planId": plan_id, "rowId": "r2", "toInbox": True},
    )
    assert g.asked == ["schedule_update_item"]
    # 无冲突码的自主改参数（改 title，不是时间/时长）→ 越界
    g = _AskGate()
    await _dispatch(
        tmp_path,
        env,
        transport,
        g,
        "schedule_update_item",
        {"planId": plan_id, "rowId": "r2", "title": "改标题"},
    )
    assert g.asked == ["schedule_update_item"]


async def test_unadopted_rejected_and_cross_session_fall_back(tmp_path: Path) -> None:
    """未采纳 / 整批否决 / 跨会话 → 凭证无效，回落审批门。"""
    # 未采纳：r1 adopt=false
    env, transport, plan_id = await _plan_env(
        tmp_path, [_PLAN_ROW], [{"row_id": "r1", "adopt": False, "to_inbox": False}]
    )
    g = _AskGate()
    await _dispatch(
        tmp_path, env, transport, g, "schedule_create_item", {"planId": plan_id, "rowId": "r1"}
    )
    assert g.asked == ["schedule_create_item"]

    # 整批否决：reject_all=true
    gate = _Gate({"rows": [], "reject_all": True, "opinion": "不要"})
    env2 = await _env(tmp_path, gate)
    out = await _call(
        env2, tmp_path, transport, "schedule_confirm_write_plan", {"rows": [_PLAN_ROW]}, gate
    )
    rejected_plan = json.loads(out.content)["plan_id"]
    g = _AskGate()
    await _dispatch(
        tmp_path,
        env2,
        transport,
        g,
        "schedule_create_item",
        {"planId": rejected_plan, "rowId": "r1"},
    )
    assert g.asked == ["schedule_create_item"]

    # 跨会话：另一会话的 env 用同一 plan_id → 凭证不跨会话
    _env3, transport3, plan3 = await _plan_env(
        tmp_path, [_PLAN_ROW], [{"row_id": "r1", "adopt": True, "to_inbox": False}]
    )
    from mini_harness.provider import FixtureProvider
    from tool_harness import build_session_env

    _, other_env = build_session_env(
        tmp_path / "other", "s-plan-other", FixtureProvider(entries=[]), approval="ask"
    )
    g = _AskGate()
    await _dispatch(
        tmp_path / "other",
        other_env,
        transport3,
        g,
        "schedule_create_item",
        {"planId": plan3, "rowId": "r1"},
    )
    assert g.asked == ["schedule_create_item"]


async def test_plan_driven_write_uses_row_content_and_overrides(tmp_path: Path) -> None:
    """计划正文不进上下文：写调用只带 planId+rowId，写入内容取自内存里的计划行；时间覆盖生效。"""
    env, _plan_transport, plan_id = await _plan_env(
        tmp_path,
        [_UPDATE_ROW],
        [{"row_id": "r2", "adopt": True, "to_inbox": False}],
    )
    conflict_transport = _conflict_transport(conflicts=0)
    gate = _AskGate()
    res = await _dispatch(
        tmp_path,
        env,
        conflict_transport,
        gate,
        "schedule_update_item",
        {"planId": plan_id, "rowId": "r2", "startsAt": "16:00"},
    )
    assert gate.asked == [] and res.approval == "APPROVED"
    body = json.loads(conflict_transport.seen[-1].content)  # type: ignore[attr-defined]
    assert (
        body["plainDate"] == "2026-12-29"
        and body["startsAt"] == "16:00"
        and body["endsAt"] == "15:00"
    )
    assert "planId" not in body and "rowId" not in body and "toInbox" not in body
    # 过期后取不到行（不写）→ 凭审批门提问；时间
    plan = sp.PLAN_STORE.get(plan_id)
    assert plan is not None
    plan.expires_at = time.time() - 1
    g2 = _AskGate()
    await _dispatch(
        tmp_path,
        env,
        conflict_transport,
        g2,
        "schedule_update_item",
        {"planId": plan_id, "rowId": "r2"},
    )
    assert g2.asked == ["schedule_update_item"]


def _conflict_plain_transport(kind: str) -> httpx.MockTransport:
    """409 的另外两种形状：`plain`=纯文本响应体（code 走 `_CODES[409]` 映射），
    `legacy`=`{"error": "…"}` 字符串（code 同样走 `_CODES[409]`，detail 取 legacy 文案）。"""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/state":
            return httpx.Response(
                200,
                json={
                    "items": [{"id": "T1", "title": "旧任务", "kind": "task", "projectId": "p1"}]
                },
                headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "1"},
            )
        if request.method == "GET" and request.url.path.startswith("/api/items/"):
            return httpx.Response(
                200,
                json={
                    "item": {
                        "id": "T1",
                        "title": "旧任务",
                        "kind": "task",
                        "projectId": "p1",
                        "status": "planned",
                        "plainDate": "2026-12-25",
                        "version": 1,
                    }
                },
                headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "1"},
            )
        headers = {"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "2"}
        if kind == "plain":
            return httpx.Response(409, text="已有计划无法覆盖", headers=headers)
        return httpx.Response(409, json={"error": "已有计划无法覆盖"}, headers=headers)

    return httpx.MockTransport(handler)


async def test_conflict_409_shapes_keep_code_and_reason_on_plan_path(tmp_path: Path) -> None:
    """确认卡写路径上 409 的码映射与原因在脱敏后仍完整保留（legacy 字符串 / 纯文本形状）。"""
    for kind, want_code, want_detail in (
        ("plain", "SCHEDULE_VERSION_CONFLICT", "HTTP 409"),
        ("legacy", "SCHEDULE_VERSION_CONFLICT", "已有计划无法覆盖"),
    ):
        env, _t, plan_id = await _plan_env(
            tmp_path / kind,
            [_UPDATE_ROW],
            [{"row_id": "r2", "adopt": True, "to_inbox": False}],
        )
        g = _AskGate()
        res = await _dispatch(
            tmp_path / kind,
            env,
            _conflict_plain_transport(kind),
            g,
            "schedule_update_item",
            {"planId": plan_id, "rowId": "r2"},
        )
        assert g.asked == [] and res.approval == "APPROVED"
        assert res.result.outcome == "TOOL_IO_FAILED"
        body = json.loads(res.result.content)
        assert body["error"]["code"] == want_code, kind
        assert body["error"]["detail"] == want_detail, kind
        # 脱敏后（确认卡写路径）错误信封一字不动
        redacted = json.loads(
            _redact_write_result("schedule_update_item", plan_id, res.result.content)
        )
        assert redacted["error"]["code"] == want_code
        assert redacted["error"]["detail"] == want_detail
