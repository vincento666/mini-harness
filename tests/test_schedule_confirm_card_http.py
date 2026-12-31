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

    payload = _approval_request_payload(
        "st1",
        ToolCall(
            id="c1",
            name="schedule_create_item",
            arguments={**write, "planId": plan_id, "rowId": "r1"},
        ),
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
    for args in ({**write, "planId": "nope", "rowId": "r1"}, write):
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
