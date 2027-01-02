"""seam ②/⑥：schedule_* 工具与 host 同源代理的判据。"""

# ruff: noqa: E501, E702
# fmt: off
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from pydantic import ValidationError

from mini_harness.cli import host as host_cli
from mini_harness.cli import web as web_cli
from mini_harness.config import (
    ConfigFailure,
    ScheduleIntegration,
    build_registry,
    build_schedule_integration,
    build_subagent_policy,
)
from mini_harness.session.assembly import AssemblyRequest
from mini_harness.session.host import HostState
from mini_harness.tools import ToolRegistry
from mini_harness.tools import schedule_tools as st
from tool_harness import dispatch_context

TOKEN = "schedule-test-token-" + "s" * 32
def _tools(handler: Any) -> dict[str, Any]:
    defs = st.schedule_tool_definitions(transport=httpx.MockTransport(handler), base_url="http://127.0.0.1:9", token="local-token")
    return {d.name: d for d in defs}
async def _call(defs: dict[str, Any], name: str, args: dict[str, Any], tmp_path: Path) -> Any:
    d = defs[name]
    return await d.run(d.args_model.model_validate(args), dispatch_context(tmp_path))
async def test_schedule_tools_schema_projection_and_required_filter(tmp_path: Path) -> None:
    defs = _tools(lambda request: httpx.Response(200, json={}))
    assert tuple(defs) == st.SCHEDULE_TOOL_NAMES
    assert [defs[n].mutates for n in st.SCHEDULE_TOOL_NAMES] == [False, False, False, True, True, True, False]
    assert all(d.args_model.model_json_schema()["additionalProperties"] is False and "model" not in d.args_model.model_json_schema()["properties"] and "tier" not in d.args_model.model_json_schema()["properties"] for d in defs.values())
    items = [
        {"id": "A", "title": "a", "kind": "task", "status": "planned", "projectId": "p1", "plainDate": "2026-12-28", "notes": "heavy", "version": 1},
        {"id": "U", "title": "u", "kind": "time_block", "status": "planned", "projectId": "p1", "plainDate": None, "refTaskId": "T1", "version": 1},
        {"id": "P", "title": "p", "kind": "milestone", "status": "planned", "projectId": "p2", "plainDate": "2026-12-28", "version": 1},
    ]
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer local-token"
        return httpx.Response(200, json={"items": items}, headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "7"})
    defs = _tools(handler)
    bad = await _call(defs, st.TOOL_LIST_ITEMS, {}, tmp_path); err = json.loads(bad.content)
    assert bad.outcome == "TOOL_ARGS_INVALID" and err["ok"] is False and set(err["error"]) == {"code", "detail", "retryable", "field", "details", "epoch", "revision"} and err["error"]["code"] == "SCHEDULE_INVALID_ARGUMENT" and err["error"]["field"] == "dateFrom"
    for bad_args in ({"dateFrom": None}, {"dateTo": None}):
        res = await _call(defs, st.TOOL_LIST_ITEMS, bad_args, tmp_path); assert res.outcome == "TOOL_ARGS_INVALID" and json.loads(res.content)["error"]["code"] == "SCHEDULE_INVALID_ARGUMENT"
    res = await _call(defs, st.TOOL_LIST_ITEMS, {"projectId": "p1"}, tmp_path); data = json.loads(res.content)
    assert res.outcome == "OK" and data["epoch"] == "e1" and data["revision"] == 7 and [i["id"] for i in data["items"]] == ["A", "U"]
    assert all(set(i) <= set(st.SUMMARY_FIELDS) for i in data["items"]) and "notes" not in data["items"][0]
    rng = await _call(defs, st.TOOL_LIST_ITEMS, {"dateFrom": "2026-12-28", "dateTo": "2026-12-28", "includeUndated": False}, tmp_path)
    assert [i["id"] for i in json.loads(rng.content)["items"]] == ["A", "P"]
async def test_schedule_get_state_has_no_include_pending_and_never_calls_proposals(tmp_path: Path) -> None:
    seen: list[httpx.Request] = []
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"workspace": {}, "items": []}, headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "3"})
    defs = _tools(handler)
    schema = defs[st.TOOL_GET_STATE].args_model.model_json_schema()
    assert "includePending" not in schema.get("properties", {})
    assert schema.get("additionalProperties") is False
    # includePending 已被移除：再传即非法入参。
    with pytest.raises(ValidationError):
        defs[st.TOOL_GET_STATE].args_model.model_validate({"includePending": True})
    res = await _call(defs, st.TOOL_GET_STATE, {}, tmp_path); data = json.loads(res.content)
    assert res.outcome == "OK" and data["state"] == {"workspace": {}, "items": []} and "pendingProposals" not in data
    # 只打 canonical /api/state，不再请求 /api/proposals。
    assert [request.url.path for request in seen] == ["/api/state"]
    assert all("/api/proposals" not in str(request.url) for request in seen)
    assert "includePending" not in defs[st.TOOL_GET_STATE].description

async def test_schedule_tools_writes_409_and_network(tmp_path: Path) -> None:
    seen: list[httpx.Request] = []
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.method == "POST":
            body = json.loads(request.content)
            assert request.headers["x-schedule-actor"] == "ai"
            return httpx.Response(202, json={"status": "pending", "item": body, "proposalId": "p1", "operationId": "o1"}, headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "2"})
        if request.method == "PUT":
            return httpx.Response(409, json={"error": "version conflict", "errorDetail": {"code": "SCHEDULE_VERSION_CONFLICT", "detail": "version conflict for T03: expected 2, found 3", "retryable": False, "field": "expectedVersion", "details": {"expectedVersion": 2, "actualVersion": 3}, "epoch": "e1", "revision": 17}})
        return httpx.Response(409, json={"errorDetail": {"code": "SCHEDULE_APPROVAL_REQUIRED", "detail": "需要人工确认", "retryable": False, "field": "id", "details": {}, "epoch": "e1", "revision": 18}})
    defs = _tools(handler)
    ok = await _call(defs, st.TOOL_CREATE_ITEM, {"title": "新任务", "kind": "task", "projectId": "p1", "reason": "新建一条"}, tmp_path); data = json.loads(ok.content)
    assert ok.outcome == "OK" and (data["status"], data["proposalId"], data["operationId"], data["revision"]) == ("pending", "p1", "o1", 2)
    assert json.loads(seen[0].content) == {"title": "新任务", "kind": "task", "projectId": "p1"}
    conflict = await _call(defs, st.TOOL_UPDATE_ITEM, {"id": "T03", "expectedVersion": 2, "title": "x", "reason": "改标题"}, tmp_path)
    assert conflict.outcome == "TOOL_IO_FAILED" and json.loads(conflict.content)["error"] == {"code": "SCHEDULE_VERSION_CONFLICT", "detail": "version conflict for T03: expected 2, found 3", "retryable": False, "field": "expectedVersion", "details": {"expectedVersion": 2, "actualVersion": 3}, "epoch": "e1", "revision": 17} and json.loads(seen[1].content) == {"expectedVersion": 2, "title": "x"}
    denied = await _call(defs, st.TOOL_DELETE_ITEM, {"id": "T03", "expectedVersion": 3, "reason": "删掉它"}, tmp_path); assert denied.outcome == "TOOL_IO_FAILED" and json.loads(denied.content)["error"]["code"] == "SCHEDULE_APPROVAL_REQUIRED" and seen[2].url.params["expectedVersion"] == "3"
    with pytest.raises(ValidationError):
        await _call(defs, st.TOOL_DELETE_ITEM, {"id": "T03"}, tmp_path)
    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)
    net = await _call(_tools(refused), st.TOOL_GET_ITEM, {"id": "T1"}, tmp_path); ne = json.loads(net.content)["error"]
    assert net.outcome == "NETWORK_ERROR" and ne["code"] == "SCHEDULE_UNAVAILABLE" and ne["retryable"] is True
    blocked = await _call({d.name: d for d in st.schedule_tool_definitions(base_url="http://example.com:3210", token="t")}, st.TOOL_GET_ITEM, {"id": "T1"}, tmp_path); assert blocked.outcome == "TOOL_ARGS_INVALID" and json.loads(blocked.content)["error"]["code"] == "SCHEDULE_INVALID_ARGUMENT"
    for raw_url in ("http://127.0.0.1:notaport", "http://127.0.0.1:99999"):
        bad_port = await _call({d.name: d for d in st.schedule_tool_definitions(base_url=raw_url, token="t")}, st.TOOL_GET_ITEM, {"id": "T1"}, tmp_path); assert bad_port.outcome == "TOOL_ARGS_INVALID" and json.loads(bad_port.content)["error"]["code"] == "SCHEDULE_INVALID_ARGUMENT"
async def test_host_schedule_proxy_passthrough_and_sse(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}
    release = asyncio.Event()
    async def upstream(request: web.Request) -> web.StreamResponse:
        if request.path == "/api/events":
            res = web.StreamResponse(headers={"Content-Type": "text/event-stream", "X-Schedule-Epoch": "e2", "X-Schedule-Revision": "9"})
            await res.prepare(request); await res.write(b"event: schedule/ready\ndata: {}\n\n"); await release.wait(); return res
        seen.update(method=request.method, path=request.path, query=request.query_string, headers={k.lower(): v for k, v in request.headers.items()}, body=await request.read())
        return web.json_response({"items": []}, headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "5"})
    app = web.Application(); app.router.add_route("*", "/{tail:.*}", upstream)
    upstream = TestServer(app); await upstream.start_server()
    monkeypatch.setenv("MINIHNS_SCHEDULE_URL", str(upstream.make_url("")).rstrip("/"))
    fixture = tmp_path / "turns.json"; fixture.write_text("[]")
    state = HostState(defaults=AssemblyRequest(workspace=str(tmp_path), provider="mock", fixture=str(fixture), session_dir=str(tmp_path / "sessions")))
    client = TestClient(TestServer(host_cli.HostServer(host="127.0.0.1", port=0, tokens=(TOKEN,), state=state)._application))
    await client.start_server()
    web_app = web_cli.create_app(upstream=str(client.make_url("")).rstrip("/"), tokens=(TOKEN,), service_token=TOKEN, bind_host="127.0.0.1"); web_app.state.client = httpx.AsyncClient()
    wc = httpx.AsyncClient(transport=httpx.ASGITransport(app=web_app), base_url="http://127.0.0.1")
    try:
        auth = {"Authorization": f"Bearer {TOKEN}"}; res = await client.get("/schedule/items/T1?expectedVersion=2", headers={**auth, "X-Schedule-Actor": "ai", "Last-Event-ID": "e1:4"})
        traversal = await client.get("/schedule/..%2f..%2fhealth", headers=auth); assert traversal.status == 400 and json.loads(await traversal.text())["error"]["code"] == "INVALID_ARGUMENT"
        monkeypatch.setenv("MINIHNS_SCHEDULE_URL", "http://127.0.0.1:notaport")
        bad = TestClient(TestServer(host_cli.HostServer(host="127.0.0.1", port=0, tokens=(TOKEN,), state=state)._application)); await bad.start_server()
        bad_res = await bad.get("/schedule/state", headers=auth); assert bad_res.status == 400 and json.loads(await bad_res.text())["error"]["code"] == "SCHEDULE_INVALID_ARGUMENT"
        await bad.close()
        assert res.status == 200 and res.headers["X-Schedule-Epoch"] == "e1" and res.headers["X-Schedule-Revision"] == "5"
        assert seen["path"] == "/api/items/T1" and seen["query"] == "expectedVersion=2" and seen["headers"]["authorization"] == f"Bearer {st.local_schedule_token()}"
        assert seen["headers"]["x-schedule-actor"] == "ai" and seen["headers"]["last-event-id"] == "e1:4" and seen["headers"]["host"] == f"127.0.0.1:{upstream.port}"
        put = await client.put("/schedule/items/T1", headers=auth, data=b'{"title":"x"}'); assert put.status == 200 and seen["method"] == "PUT" and seen["body"] == b'{"title":"x"}'
        wres = await wc.get("/api/schedule/state", headers=auth); assert wres.status_code == 200 and seen["path"] == "/api/state"
        sse = await client.get("/schedule/events", headers=auth); assert sse.status == 200 and sse.headers["content-type"].startswith("text/event-stream") and sse.headers["X-Schedule-Revision"] == "9"
        line = await asyncio.wait_for(sse.content.readline(), 2); release.set()
        assert line == b"event: schedule/ready\n"
    finally:
        release.set(); await client.close(); await upstream.close(); await wc.aclose(); await web_app.state.client.aclose()
_STATE: dict[str, Any] = {
    "rangeStart": "2026-12-01", "rangeEnd": "2026-12-31",
    "projects": [{"id": "p1", "name": "项目一"}], "stages": [{"id": "s1", "name": "阶段一"}],
    "items": [{"id": "T03", "title": "旧标题", "kind": "task", "status": "planned", "projectId": "p1", "stageId": "s1", "plainDate": "2026-12-28", "refTaskId": "T1", "version": 3}],
    "tasks": [{"id": "T1", "title": "关联任务"}],
}
async def _brief(defs: dict[str, Any], name: str, args: dict[str, Any], tmp_path: Path) -> str:
    d = defs[name]
    assert d.approval_brief is not None
    return await d.approval_brief(d.args_model.model_validate(args), dispatch_context(tmp_path))
async def test_schedule_write_approval_brief_carries_the_four_sections(tmp_path: Path) -> None:
    """A-7：写工具的审批简报齐备状态 / schema / 上下文 / 改动理由；读不到状态就如实标出来。"""
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET" and request.url.path == "/api/state"
        return httpx.Response(200, json=_STATE, headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "17"})
    defs = _tools(handler)
    assert [n for n in st.SCHEDULE_TOOL_NAMES if defs[n].approval_brief is not None] == [st.TOOL_CREATE_ITEM, st.TOOL_UPDATE_ITEM, st.TOOL_DELETE_ITEM]
    update = await _brief(defs, st.TOOL_UPDATE_ITEM, {"id": "T03", "title": "新标题", "expectedVersion": 3, "reason": "标题写错了"}, tmp_path)
    assert [line.split("】", 1)[0] + "】" for line in update.splitlines()] == ["【状态】", "【schema】", "【上下文】", "【改动理由】"]
    assert "version=3" in update and "epoch=e1，revision=17" in update and "服务端做 CAS 判定" in update and "SCHEDULE_VERSION_CONFLICT" in update and "本次带 expectedVersion=3" in update
    assert "不能假定 CAS" not in update
    assert "title（字符串，1-80 字符）" in update and "expectedVersion（整数 ≥ 1 或 null" in update and "静默丢弃" in update and "不触发级联" in update
    assert "项目一" in update and "阶段一" in update and "关联任务" in update and "2026-12-28" in update and "2026-12-01 → 2026-12-31" in update
    assert update.endswith("【改动理由】标题写错了")
    create = await _brief(defs, st.TOOL_CREATE_ITEM, {"title": "新任务", "kind": "task", "projectId": "p1", "plainDate": "2026-12-30", "reason": "排进本周"}, tmp_path)
    assert "新建 item（尚不存在）" in create and "目标项目 p1（项目一）" in create and "初始字段" in create and create.endswith("【改动理由】排进本周")
    delete = await _brief(defs, st.TOOL_DELETE_ITEM, {"id": "T03", "reason": "重复条目"}, tmp_path)
    assert "本次未带" in delete and "本次写入字段：id（字符串" in delete and delete.endswith("【改动理由】重复条目")
    gone = await _brief(_tools(lambda request: httpx.Response(200, json={"items": []})), st.TOOL_UPDATE_ITEM, {"id": "T03", "title": "x", "reason": "试试"}, tmp_path)
    assert "在日程服务里不存在" in gone and gone.endswith("【改动理由】试试")
    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)
    failed = await _brief(_tools(refused), st.TOOL_UPDATE_ITEM, {"id": "T03", "title": "x", "reason": "试试"}, tmp_path)
    assert "读取失败" in failed and "SCHEDULE_UNAVAILABLE" in failed and "审批内容不完整" in failed and "上下文只取自本次入参" in failed
    assert failed.endswith("【改动理由】试试")
def test_schedule_write_reason_is_required_off_the_confirm_card_and_waived_on_it() -> None:
    """已裁口径（2026-12-31 18:3x）：A-7 四类信息保留给非确认卡路径；确认卡路径豁免展示、不带 reason。

    本分支不带 `planId` / `rowId`（确认卡分支在同一处补）；对齐按属性是否存在判定，
    这里用本地子类把两个属性补上，验证确认卡路径：不带 reason 且不回简报、带 reason 反而非法。
    """
    from pydantic import Field
    for model, base in ((st.CreateItemArgs, {"title": "t", "kind": "task", "projectId": "p1"}), (st.UpdateItemArgs, {"id": "T1", "title": "t"}), (st.DeleteItemArgs, {"id": "T1"})):
        with pytest.raises(ValidationError):
            model.model_validate(base)  # 非确认卡路径：reason 必填
        assert model.model_validate({**base, "reason": "r"}).reason == "r"
    class _ConfirmDelete(st.DeleteItemArgs):
        planId: str | None = Field(default=None)
        rowId: str | None = Field(default=None)
    assert _ConfirmDelete.model_validate({"id": "T1", "planId": "p1", "rowId": "r1"}).reason is None
    with pytest.raises(ValidationError):
        _ConfirmDelete.model_validate({"id": "T1", "planId": "p1", "rowId": "r1", "reason": "r"})
    with pytest.raises(ValidationError):
        _ConfirmDelete.model_validate({"id": "T1"})  # 无引用键仍是非确认卡路径
    def unreachable(request: httpx.Request) -> httpx.Response:
        raise AssertionError(f"确认卡路径不回简报，不应读状态：{request.url.path}")
    client = st._Schedule(httpx.MockTransport(unreachable), "http://127.0.0.1:9", "t")
    brief = asyncio.run(st._approval_brief(client, st.TOOL_DELETE_ITEM, _ConfirmDelete.model_validate({"id": "T1", "planId": "p1", "rowId": "r1"})))
    assert brief == ""
def test_schedule_integration_section_shape() -> None:
    """seam ②：`[integrations.schedule]` 的形状与失败码（已裁 P-1..P-4）。"""
    assert build_schedule_integration(None) == ScheduleIntegration(enabled=True, url=None, timeout=10.0)
    assert build_schedule_integration({}) == ScheduleIntegration()
    assert build_schedule_integration({"schedule": {}}) == ScheduleIntegration()
    assert build_schedule_integration({"schedule": {"enabled": False, "url": "http://localhost:4000/", "timeout": 5}}) == ScheduleIntegration(enabled=False, url="http://localhost:4000", timeout=5.0)
    for raw, code, needle in (
        ({"calendar": {"enabled": True}}, "CONFIG_UNKNOWN_KEY", "calendar"),
        ({"schedule": {"retries": 3}}, "CONFIG_UNKNOWN_KEY", "retries"),
        (True, "CONFIG_INVALID_VALUE", "必须是一张表"),
        ({"schedule": 1}, "CONFIG_INVALID_VALUE", "必须是一张表"),
        ({"schedule": {"enabled": "yes"}}, "CONFIG_INVALID_VALUE", "enabled"),
        ({"schedule": {"url": 5}}, "CONFIG_INVALID_VALUE", "url"),
        ({"schedule": {"url": "http://10.0.0.5:3210"}}, "CONFIG_INVALID_VALUE", "url"),
        ({"schedule": {"url": "http://127.0.0.1:3210/api"}}, "CONFIG_INVALID_VALUE", "url"),
        ({"schedule": {"timeout": True}}, "CONFIG_INVALID_VALUE", "timeout"),
        ({"schedule": {"timeout": 0}}, "CONFIG_INVALID_VALUE", "timeout"),
        ({"schedule": {"timeout": -1}}, "CONFIG_INVALID_VALUE", "timeout"),
        ({"schedule": {"timeout": float("nan")}}, "CONFIG_INVALID_VALUE", "timeout"),
        ({"schedule": {"timeout": float("inf")}}, "CONFIG_INVALID_VALUE", "timeout"),
        ({"schedule": {"enabled": False, "timeout": 0}}, "CONFIG_INVALID_VALUE", "timeout"),
    ):
        failure = build_schedule_integration(raw)  # type: ignore[arg-type]
        assert isinstance(failure, ConfigFailure) and failure.code == code and needle in failure.detail, raw
def test_schedule_integration_gates_the_catalog_and_the_read_timeout() -> None:
    """seam ②：enabled 同时门控工具目录、白名单与 preset；timeout 覆盖读超时。"""
    on = build_registry(None)
    assert isinstance(on, ToolRegistry) and [t.name for t in on.definitions() if t.name.startswith("schedule_")] == list(st.SCHEDULE_TOOL_NAMES)
    off = build_registry(None, schedule=ScheduleIntegration(enabled=False))
    assert isinstance(off, ToolRegistry) and [t for t in off.definitions() if t.name.startswith("schedule_")] == []
    whitelisted = build_registry([st.TOOL_GET_STATE], schedule=ScheduleIntegration(enabled=False))
    assert isinstance(whitelisted, ConfigFailure) and whitelisted.code == "UNKNOWN_TOOL_NAME"
    preset = build_subagent_policy({"presets": {"worker": {"tools": [st.TOOL_GET_STATE]}}}, schedule=ScheduleIntegration(enabled=False))
    assert isinstance(preset, ConfigFailure) and preset.code == "UNKNOWN_TOOL_NAME"
    client = st._Schedule(None, "http://127.0.0.1:9", "t", 1.5)
    assert (client._timeout.read, client._timeout.connect, client._timeout.write, client._timeout.pool) == (1.5, 2.0, 5.0, 2.0)
    assert st._Schedule(None, "http://127.0.0.1:9", "t")._timeout.read == 10.0
async def test_host_schedule_proxy_follows_the_config_switch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """seam ②：宿主 `/schedule/*` 与工具同源读配置——配置 url 优先、env 兜底，关闭与坏配置都门控，读超时取配置。"""
    seen: list[str] = []
    async def upstream(request: web.Request) -> web.StreamResponse:
        seen.append(request.path)
        return web.json_response({"items": []}, headers={"X-Schedule-Epoch": "e1", "X-Schedule-Revision": "5"})
    app = web.Application(); app.router.add_route("*", "/{tail:.*}", upstream)
    server = TestServer(app); await server.start_server()
    fixture = tmp_path / "turns.json"; fixture.write_text("[]")
    state = HostState(defaults=AssemblyRequest(workspace=str(tmp_path), provider="mock", fixture=str(fixture), session_dir=str(tmp_path / "sessions")))
    auth = {"Authorization": f"Bearer {TOKEN}"}
    monkeypatch.setenv("MINIHNS_SCHEDULE_URL", "http://127.0.0.1:9")
    config = tmp_path / "mini.config.toml"
    async def probe(body: str) -> tuple[int, str]:
        config.write_text(body, encoding="utf-8")
        client = TestClient(TestServer(host_cli.HostServer(host="127.0.0.1", port=0, tokens=(TOKEN,), state=state)._application)); await client.start_server()
        try:
            res = await client.get("/schedule/state", headers=auth)
            return res.status, json.loads(await res.text()).get("error", {}).get("code", "")
        finally:
            await client.close()
    try:
        upstream_url = str(server.make_url("")).rstrip("/")
        # 配置显式 url 优先于环境变量（此刻 env 指向不可达的 :9）。
        assert await probe(f'[integrations.schedule]\nurl = "{upstream_url}"\n') == (200, "") and seen == ["/api/state"]
        # 迁移窗口的 env 兜底：配置没写 url 时取环境变量（已裁 P-4）。
        monkeypatch.setenv("MINIHNS_SCHEDULE_URL", upstream_url)
        assert await probe("[integrations.schedule]\nenabled = true\n") == (200, "") and seen == ["/api/state", "/api/state"]
        monkeypatch.setenv("MINIHNS_SCHEDULE_URL", "http://127.0.0.1:9")
        assert await probe("[integrations.schedule]\nenabled = false\n") == (400, "SCHEDULE_INVALID_ARGUMENT")
        assert await probe("[integrations.schedule]\ntimeout = 0\n") == (400, "SCHEDULE_INVALID_ARGUMENT")
        assert seen == ["/api/state", "/api/state"]
        # 读超时取生效配置（已裁 P-3），缺省 10.0 秒；SSE 恒为 None，长连接不被读超时掐断。
        config.write_text("[integrations.schedule]\ntimeout = 3\n", encoding="utf-8")
        assert host_cli.HostServer(host="127.0.0.1", port=0, tokens=(TOKEN,), state=state)._schedule_read_timeout == 3.0
        config.write_text("", encoding="utf-8")
        assert host_cli.HostServer(host="127.0.0.1", port=0, tokens=(TOKEN,), state=state)._schedule_read_timeout == 10.0
        assert host_cli._SCHEDULE_PROXY_TIMEOUT.read is None
    finally:
        await server.close()
# fmt: on
# fmt: off
async def test_schedule_tools_cas_wording_and_conflict_passthrough(tmp_path: Path) -> None:
    """A7：写工具的 expectedVersion 文案按 D-7 改为 CAS 口径；409 结构化为 TOOL_IO_FAILED + 原码 + details 透传。"""
    defs = _tools(lambda request: httpx.Response(200, json={}))
    for name in (st.TOOL_UPDATE_ITEM, st.TOOL_DELETE_ITEM):
        definition = defs[name]
        field = definition.args_model.model_json_schema()["properties"]["expectedVersion"]
        described = f"{field.get('description', '')} {definition.description}"
        assert "CAS" in described and "SCHEDULE_VERSION_CONFLICT" in described
        assert "不能假定 CAS" not in described and "忽略 expectedVersion" not in described
    def conflict(request: httpx.Request) -> httpx.Response:
        return httpx.Response(409, json={"error": "version conflict for T03: expected 2, found 3", "errorDetail": {"code": "SCHEDULE_VERSION_CONFLICT", "detail": "version conflict for T03: expected 2, found 3", "retryable": False, "field": "expectedVersion", "details": {"expectedVersion": 2, "actualVersion": 3}, "epoch": "e1", "revision": 17}})
    result = await _call(_tools(conflict), st.TOOL_UPDATE_ITEM, {"id": "T03", "expectedVersion": 2, "title": "x", "reason": "改标题"}, tmp_path)
    error = json.loads(result.content)["error"]
    assert result.outcome == "TOOL_IO_FAILED"
    assert error["code"] == "SCHEDULE_VERSION_CONFLICT" and error["retryable"] is False
    assert error["field"] == "expectedVersion" and error["details"] == {"expectedVersion": 2, "actualVersion": 3}
# fmt: on
