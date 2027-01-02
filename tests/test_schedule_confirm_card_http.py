"""seam ②④⑥：日程写入计划确认卡的凭证消费、toInbox 参数与宿主端点判据。

覆盖：审批门凭证消费/回落、`approval/request` 载荷 source/plan_id/row_id、`toInbox` 不降级、
宿主 `schedule-plans` 端点（POST 202/404/410、GET 重放）与惰性过期。
"""

from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx

from mini_harness.provider import FixtureProvider
from mini_harness.tools import ToolRegistry
from mini_harness.tools import schedule_plan as sp
from mini_harness.tools import schedule_tools as st
from tool_harness import build_session_env, dispatch_call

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


# ---- 凭证消费（审批门一侧） ----


class _AskGate:
    """普通审批门桩：记录被问过；默认批准（用来判「有没有回落逐条审批门」）。"""

    def __init__(self) -> None:
        self.asked: list[str] = []

    async def request(self, *, tool_call_id: str, tool_name: str, detail: str) -> str:
        self.asked.append(tool_name)
        return "APPROVED"


async def _dispatch(
    tmp_path: Path,
    env: Any,
    transport: httpx.MockTransport,
    gate: _AskGate,
    name: str,
    args: dict[str, Any],
) -> Any:
    return await dispatch_call(
        tmp_path,
        name,
        args,
        registry=_registry(transport),
        session=env,
        approval_gate=gate,
        approval="ask",
    )


async def test_credential_consumption_and_fallback(tmp_path: Path) -> None:
    answer_gate = _Gate(
        {
            "rows": [{"row_id": "r1", "adopt": True, "to_inbox": False}],
            "reject_all": False,
            "opinion": "",
        }
    )
    env, transport = await _env(tmp_path, answer_gate), _transport()
    out = await _call(
        env, tmp_path, transport, "schedule_confirm_write_plan", {"rows": [_PLAN_ROW]}, answer_gate
    )
    plan_id = json.loads(out.content)["plan_id"]
    write = {"title": "新任务", "kind": "task", "projectId": "p1", "plainDate": "2026-12-28"}

    # 采纳的行：凭证消费 → 不向人提问（普通审批门一次都没被问）
    gate = _AskGate()
    approved = await _dispatch(
        tmp_path,
        env,
        transport,
        gate,
        "schedule_create_item",
        {**write, "planId": plan_id, "rowId": "r1"},
    )
    assert gate.asked == [] and approved.approval == "APPROVED"
    # 结果回卡可见：成功执行把实际写入参数记在计划行上（GET 重放可见），并标记已成功（不可重跑）
    from mini_harness.tools.schedule_plan import PLAN_STORE

    result = PLAN_STORE.result_of(plan_id, "r1")
    assert (
        result is not None
        and result["succeeded"] is True
        and result["actual"]["plainDate"] == "2026-12-28"
    )
    # approval/request 载荷带 source/plan_id/row_id（凭证消费留痕，沿用既有事件）
    from mini_harness.loop.turn_loop import _approval_request_payload
    from mini_harness.provider.contract import ToolCall
    from mini_harness.tools.log_policy import policy_for

    policy = policy_for(_registry(transport).lookup("schedule_create_item"))
    payload = _approval_request_payload(
        "st1",
        ToolCall(
            id="c1",
            name="schedule_create_item",
            arguments={**write, "planId": plan_id, "rowId": "r1"},
        ),
        policy,
    )
    assert (
        payload["source"] == "plan_card"
        and payload["plan_id"] == plan_id
        and payload["row_id"] == "r1"
    )

    # 已成功执行的行：同 plan_id 重跑 → 回落逐条审批门（照常提问）
    again_gate = _AskGate()
    again = await _dispatch(
        tmp_path,
        env,
        transport,
        again_gate,
        "schedule_create_item",
        {**write, "planId": plan_id, "rowId": "r1"},
    )
    assert again_gate.asked == ["schedule_create_item"] and again.approval == "APPROVED"
    assert again.approval == "APPROVED"

    # 伪造引用 / 未带引用：照常提问
    for args in (
        {**write, "planId": "nope", "rowId": "r1"},
        {**write, "reason": "非确认卡路径须给 reason"},
    ):
        g = _AskGate()
        await _dispatch(tmp_path, env, transport, g, "schedule_create_item", args)
        assert g.asked == ["schedule_create_item"]

    # 过期后凭证失效：照常提问
    plan = sp.PLAN_STORE.get(plan_id)
    assert plan is not None
    plan.expires_at = time.time() - 1
    exp_gate = _AskGate()
    await _dispatch(
        tmp_path,
        env,
        transport,
        exp_gate,
        "schedule_update_item",
        {"id": "T1", "plainDate": "2026-12-29", "planId": plan_id, "rowId": "r1"},
    )
    assert exp_gate.asked == ["schedule_update_item"]

    # read-only 沙箱：确认卡引用不绕沙箱轴
    sandboxed = await dispatch_call(
        tmp_path,
        "schedule_create_item",
        {**write, "planId": plan_id, "rowId": "r1"},
        registry=_registry(transport),
        session=env,
        approval_gate=_AskGate(),
        approval="ask",
        sandbox="read-only",
    )
    assert sandboxed.result.outcome == "DENIED_BY_FENCE"


# ---- 宿主端点：POST 应答 / GET 重放 / 过期 410（进程内存，不落盘） ----


async def test_host_plan_endpoints_and_lazy_expiry(tmp_path: Path) -> None:
    import asyncio

    from aiohttp.test_utils import TestClient, TestServer

    from mini_harness.cli import host as host_cli
    from mini_harness.session.assembly import AssemblyRequest
    from mini_harness.session.host import HostSession, HostState

    token = "plan-test-token-" + "p" * 32
    state = HostState(
        defaults=AssemblyRequest(
            workspace=str(tmp_path), provider="mock", session_dir=str(tmp_path / "sessions")
        )
    )
    _, env = build_session_env(tmp_path, "a" * 32, FixtureProvider(entries=[]))
    from mini_harness.session.host import HostPlanGate

    handle = HostSession(
        settings=env.settings,
        log=env.log,
        env=replace(env, plan_gate=HostPlanGate(handle=None)),
        provider_env={},
    )  # type: ignore[arg-type]
    handle.env = replace(env, plan_gate=HostPlanGate(handle))  # type: ignore[arg-type]
    state.sessions["a" * 32] = handle
    plan = sp.PLAN_STORE.create(
        plan_id="pl1",
        session_id="a" * 32,
        round=1,
        rows=[
            {
                "row_id": "r1",
                "op": "create",
                "target_id": None,
                "write": {"title": "x"},
                "reason": "r",
                "display": {
                    "title": "x",
                    "projectId": "p1",
                    "op": "create",
                    "before": None,
                    "after": {"plainDate": "2026-12-28"},
                },
            }
        ],
    )
    client = TestClient(
        TestServer(
            host_cli.HostServer(host="127.0.0.1", port=0, tokens=(token,), state=state)._application
        )
    )
    await client.start_server()
    auth = {"Authorization": f"Bearer {token}"}
    try:
        got = await client.get(
            "/sessions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/schedule-plans/pl1", headers=auth
        )
        assert got.status == 200 and json.loads(await got.text())["status"] == "plan"
        unknown = await client.get(
            "/sessions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/schedule-plans/nope", headers=auth
        )
        assert unknown.status == 404
        # 计划态「调整时间」：改计划行（不写盘），凭证作废
        adjusted = await client.patch(
            "/sessions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/schedule-plans/pl1/rows/r1",
            headers=auth,
            json={"startsAt": "15:00", "endsAt": "16:00"},
        )
        assert adjusted.status == 200 and json.loads(await adjusted.text())["adjusted"] is True
        after_adjust = json.loads(await got.text())
        assert after_adjust["status"] == "plan"
        re_get = await client.get(
            "/sessions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/schedule-plans/pl1", headers=auth
        )
        re_body = json.loads(await re_get.text())
        assert re_body["rows"][0]["display"]["after"]["startsAt"] == "15:00"
        assert re_body["rows"][0]["write"]["startsAt"] == "15:00"
        bad_adjust = await client.patch(
            "/sessions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/schedule-plans/pl1/rows/r1",
            headers=auth,
            json={"title": "非法"},
        )
        assert bad_adjust.status == 400
        # 应答：先在 handle.plans 挂 future，再 POST 202
        waiter = asyncio.ensure_future(handle.env.plan_gate.request(plan_id="pl1", question="q"))
        await asyncio.sleep(0)
        posted = await client.post(
            "/sessions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/schedule-plans/pl1",
            headers=auth,
            json={
                "rows": [{"row_id": "r1", "adopt": True, "to_inbox": False}],
                "reject_all": False,
                "opinion": "",
            },
        )
        assert posted.status == 202
        answer = await asyncio.wait_for(waiter, 2)
        assert answer is not None and json.loads(answer)["rows"][0]["adopt"] is True
        answered_get = await client.get(
            "/sessions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/schedule-plans/pl1", headers=auth
        )
        assert json.loads(await answered_get.text())["status"] == "answered"
        # 已应答 → 404
        again = await client.post(
            "/sessions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/schedule-plans/pl1",
            headers=auth,
            json={"rows": [], "reject_all": False},
        )
        assert again.status == 404
        # 过期（惰性）→ 410，GET 显示 expired
        plan.expires_at = time.time() - 1
        expired_get = await client.get(
            "/sessions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/schedule-plans/pl1", headers=auth
        )
        assert (
            expired_get.status == 200
            and json.loads(await expired_get.text())["status"] == "expired"
        )
        expired_post = await client.post(
            "/sessions/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/schedule-plans/pl1",
            headers=auth,
            json={"rows": [], "reject_all": False},
        )
        assert expired_post.status == 410
    finally:
        await client.close()


# ---- 写前完整前像（B）：update / delete 写前取只读快照，create 无前像可存 ----


def _snapshot_transport() -> httpx.MockTransport:
    """带 GET /api/items/{id}（完整条目）的传输层；DELETE/PUT 照常回写。"""
    full = {
        "id": "T2",
        "title": "要删的",
        "kind": "task",
        "projectId": "p2",
        "status": "planned",
        "plainDate": "2026-12-26",
        "endsDate": "2026-12-27",
        "startsAt": "09:00",
        "endsAt": "10:00",
        "estimatedMinutes": 45,
        "assigneeId": "m1",
        "timelineRank": "a0",
        "version": 2,
    }
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.method == "GET" and request.url.path == "/api/items/T2":
            return httpx.Response(200, json={"item": full})
        if request.method == "DELETE":
            return httpx.Response(200, json={"deleted": True, "id": "T2"})
        body = json.loads(request.content)
        return httpx.Response(
            200,
            json={"status": "applied", "item": {**full, **body}},
            headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "3"},
        )

    transport = httpx.MockTransport(handler)
    transport.seen = seen  # type: ignore[attr-defined]
    return transport


async def test_snapshot_before_is_recorded_before_write_without_conflict_precheck(
    tmp_path: Path,
) -> None:
    from mini_harness.tools.schedule_plan import PLAN_STORE

    transport = _snapshot_transport()
    seen = transport.seen  # type: ignore[attr-defined]
    env = await _env(tmp_path)
    PLAN_STORE.create(
        plan_id="undone-plan",
        session_id=env.log.session_id,
        round=1,
        rows=[
            {
                "row_id": "r1",
                "op": "update",
                "target_id": "T2",
                "write": {"plainDate": "2026-12-29"},
                "reason": "改期",
                "display": {
                    "title": "要删的",
                    "projectId": "p2",
                    "op": "update",
                    "before": {"plainDate": "2026-12-26"},
                    "after": {"plainDate": "2026-12-29"},
                },
            },
            {
                "row_id": "r2",
                "op": "delete",
                "target_id": "T2",
                "write": {},
                "reason": "删掉",
                "display": {
                    "title": "要删的",
                    "projectId": "p2",
                    "op": "delete",
                    "before": {"plainDate": "2026-12-26"},
                    "after": {},
                },
            },
            {
                "row_id": "r3",
                "op": "create",
                "target_id": None,
                "write": {
                    "title": "新任务",
                    "kind": "task",
                    "projectId": "p1",
                    "plainDate": "2026-12-28",
                },
                "reason": "新建",
                "display": {
                    "title": "新任务",
                    "projectId": "p1",
                    "op": "create",
                    "before": None,
                    "after": {"plainDate": "2026-12-28"},
                },
            },
        ],
    )
    # 直接置人的采纳决策（不经 answer：answer 会把计划转成 answered）
    plan_obj = PLAN_STORE.get("undone-plan")
    assert plan_obj is not None
    plan_obj.decisions = {
        "r1": {"adopt": True, "to_inbox": False},
        "r2": {"adopt": True, "to_inbox": False},
        "r3": {"adopt": True, "to_inbox": False},
    }
    # update 行：写前先 GET 完整条目 → 存前像；PUT 带 expectedVersion 也不做冲突预检
    updated = await _call(
        env,
        tmp_path,
        transport,
        "schedule_update_item",
        {"id": "T2", "plainDate": "2026-12-29", "planId": "undone-plan", "rowId": "r1"},
    )
    assert updated.outcome == "OK", updated.content
    snapshot = PLAN_STORE.result_of("undone-plan", "r1")
    assert snapshot is not None and snapshot["before"]["title"] == "要删的"
    assert snapshot["before"]["assigneeId"] == "m1" and snapshot["before"]["timelineRank"] == "a0"
    assert snapshot["before"]["endsDate"] == "2026-12-27"
    # 先 GET 快照、后 PUT 写入
    methods = [r.method for r in seen if r.url.path.startswith("/api/items/T2")]
    assert methods[:2] == ["GET", "PUT"]
    # create 路径不写前像（没有既有条目）：走 dispatch 走完整凭证链路后仍无 before
    seen.clear()
    created = await _call(
        env,
        tmp_path,
        transport,
        "schedule_create_item",
        {
            "planId": "undone-plan",
            "rowId": "r3",
        },
    )
    assert created.outcome == "OK", created.content
    # create 没有既有条目：写前不发 GET 快照、也不记前像
    assert [r.method for r in seen] == ["POST"]
    created_result = PLAN_STORE.result_of("undone-plan", "r3")
    assert created_result is None
    # delete 行：先 GET 完整条目存前像，再 DELETE
    seen.clear()
    deleted = await _call(
        env,
        tmp_path,
        transport,
        "schedule_delete_item",
        {"planId": "undone-plan", "rowId": "r2"},
    )
    assert deleted.outcome == "OK", deleted.content
    methods = [r.method for r in seen if r.url.path.startswith("/api/items/T2")]
    assert methods == ["GET", "DELETE"]
    assert PLAN_STORE.result_of("undone-plan", "r2")["before"]["title"] == "要删的"


async def test_real_credential_chain_create_row_has_actual_id_without_before(
    tmp_path: Path,
) -> None:
    """B1：真实凭证链（approval="ask"）下 create 行成功执行后 —— GET 重放只看得到
    `actual.item_id`、**没有 before 键**；壳的 create 行撤销因此必须只凭 `actual.item_id`
    删除该条，不要求 before（产品路径可用）。"""
    from mini_harness.tools.schedule_plan import PLAN_STORE

    transport = _transport()
    gate = _Gate(
        {
            "rows": [{"row_id": "r1", "adopt": True, "to_inbox": False}],
            "reject_all": False,
            "opinion": "",
        }
    )
    # 会话 id 用 32 位小写十六进制（宿主路由只收这个形状）
    _, base_env = build_session_env(tmp_path, "c" * 32, FixtureProvider(entries=[]), approval="ask")
    env = replace(base_env, plan_gate=gate)
    out = await _call(
        env,
        tmp_path,
        transport,
        "schedule_confirm_write_plan",
        {
            "rows": [
                {
                    "rowId": "r1",
                    "op": "create",
                    "write": {
                        "title": "新任务",
                        "kind": "task",
                        "projectId": "p1",
                        "plainDate": "2026-12-28",
                    },
                    "reason": "排进空档",
                }
            ]
        },
        gate,
    )
    assert out.outcome == "OK"
    plan_id = json.loads(out.content)["plan_id"]
    # 写调用：凭证路径（只带 planId + rowId，写入内容由计划行驱动）
    approval_gate = _AskGate()
    res = await _dispatch(
        tmp_path,
        env,
        transport,
        approval_gate,
        "schedule_create_item",
        {"planId": plan_id, "rowId": "r1"},
    )
    assert approval_gate.asked == [] and res.approval == "APPROVED"
    assert res.result.outcome == "OK"
    stored = PLAN_STORE.result_of(plan_id, "r1")
    assert stored is not None and stored["succeeded"] is True
    # 真实形状：success 记了 actual（含 item_id），**没有 before 键**（create 无既有条目可快照）
    assert isinstance(stored["actual"].get("item_id"), str) and stored["actual"]["item_id"]
    assert "before" not in stored
    assert stored["undone"] is False
    # 该行撤销可达：宿主 undone 端点按行标记（壳随后 DELETE /api/schedule/items/{actual.item_id}）
    from aiohttp.test_utils import TestClient, TestServer

    from mini_harness.cli import host as host_cli
    from mini_harness.session.assembly import AssemblyRequest
    from mini_harness.session.host import HostPlanGate, HostSession, HostState

    token = "plan-create-token-" + "p" * 32
    state = HostState(
        defaults=AssemblyRequest(
            workspace=str(tmp_path), provider="mock", session_dir=str(tmp_path / "sessions")
        )
    )
    handle = HostSession(
        settings=env.settings,
        log=env.log,
        env=replace(env, plan_gate=HostPlanGate(handle=None)),
        provider_env={},
    )  # type: ignore[arg-type]
    handle.env = replace(env, plan_gate=HostPlanGate(handle))  # type: ignore[arg-type]
    state.sessions[env.log.session_id] = handle
    client = TestClient(
        TestServer(
            host_cli.HostServer(host="127.0.0.1", port=0, tokens=(token,), state=state)._application
        )
    )
    await client.start_server()
    auth = {"Authorization": f"Bearer {token}"}
    try:
        got = await client.get(
            f"/sessions/{env.log.session_id}/schedule-plans/{plan_id}", headers=auth
        )
        row_result = json.loads(await got.text())["rows"][0]["result"]
        assert row_result["succeeded"] is True
        assert row_result["actual"]["item_id"]
        assert "before" not in row_result
        undone = await client.post(
            f"/sessions/{env.log.session_id}/schedule-plans/{plan_id}/rows/r1/undone",
            headers=auth,
        )
        assert undone.status == 200
    finally:
        await client.close()


async def test_host_plan_undone_endpoint_marks_once(tmp_path: Path) -> None:
    import asyncio

    from aiohttp.test_utils import TestClient, TestServer

    from mini_harness.cli import host as host_cli
    from mini_harness.session.assembly import AssemblyRequest
    from mini_harness.session.host import HostSession, HostState

    token = "plan-undone-token-" + "p" * 32
    state = HostState(
        defaults=AssemblyRequest(
            workspace=str(tmp_path), provider="mock", session_dir=str(tmp_path / "sessions")
        )
    )
    _, env = build_session_env(tmp_path, "b" * 32, FixtureProvider(entries=[]))
    from mini_harness.session.host import HostPlanGate

    handle = HostSession(
        settings=env.settings,
        log=env.log,
        env=replace(env, plan_gate=HostPlanGate(handle=None)),
        provider_env={},
    )  # type: ignore[arg-type]
    handle.env = replace(env, plan_gate=HostPlanGate(handle))  # type: ignore[arg-type]
    state.sessions["b" * 32] = handle
    sp.PLAN_STORE.create(
        plan_id="pl2",
        session_id="b" * 32,
        round=1,
        rows=[
            {
                "row_id": "r1",
                "op": "update",
                "target_id": "T2",
                "write": {},
                "reason": "r",
                "display": {
                    "title": "x",
                    "projectId": "p1",
                    "op": "update",
                    "before": None,
                    "after": {},
                },
            }
        ],
    )
    sp.PLAN_STORE.set_before("pl2", "r1", {"title": "x"})
    sp.PLAN_STORE.mark_succeeded("pl2", "r1", {"id": "T2"})
    client = TestClient(
        TestServer(
            host_cli.HostServer(host="127.0.0.1", port=0, tokens=(token,), state=state)._application
        )
    )
    await client.start_server()
    auth = {"Authorization": f"Bearer {token}"}
    try:
        first = await client.post(
            "/sessions/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb/schedule-plans/pl2/rows/r1/undone",
            headers=auth,
        )
        assert first.status == 200 and json.loads(await first.text())["undone"] is True
        # 已撤销 → 409，不再重复改
        second = await client.post(
            "/sessions/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb/schedule-plans/pl2/rows/r1/undone",
            headers=auth,
        )
        assert second.status == 409
        got = await client.get(
            "/sessions/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb/schedule-plans/pl2", headers=auth
        )
        body = json.loads(await got.text())
        assert body["rows"][0]["result"]["undone"] is True
        # 未写入行不可撤销
        sp.PLAN_STORE.create(
            plan_id="pl3",
            session_id="b" * 32,
            round=1,
            rows=[
                {
                    "row_id": "r9",
                    "op": "update",
                    "target_id": "T2",
                    "write": {},
                    "reason": "r",
                    "display": {
                        "title": "x",
                        "projectId": "p1",
                        "op": "update",
                        "before": None,
                        "after": {},
                    },
                }
            ],
        )
        not_written = await client.post(
            "/sessions/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb/schedule-plans/pl3/rows/r9/undone",
            headers=auth,
        )
        assert not_written.status == 409
        _ = asyncio  # 保留导入以便后续扩展
    finally:
        await client.close()
