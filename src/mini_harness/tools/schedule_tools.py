"""日程工具（B2）：经 loopback Schedule API 读写排班，失败一律结构化返回。"""

# ruff: noqa: E501
from __future__ import annotations

import json
import os
import secrets
from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx
from pydantic import ConfigDict, Field, model_validator

from mini_harness.tools.fences import DispatchContext
from mini_harness.tools.registry import ToolArgs, ToolDefinition, ToolOutcome, ToolResult

# fmt: off
DEFAULT_SCHEDULE_URL = "http://127.0.0.1:3210"
SCHEDULE_URL_ENV = "MINIHNS_SCHEDULE_URL"
TOOL_GET_STATE, TOOL_LIST_ITEMS = "schedule_get_state", "schedule_list_items"
TOOL_GET_ITEM, TOOL_CREATE_ITEM = "schedule_get_item", "schedule_create_item"
TOOL_UPDATE_ITEM, TOOL_DELETE_ITEM = "schedule_update_item", "schedule_delete_item"
SCHEDULE_TOOL_NAMES: tuple[str, ...] = (
    TOOL_GET_STATE, TOOL_LIST_ITEMS, TOOL_GET_ITEM, TOOL_CREATE_ITEM, TOOL_UPDATE_ITEM, TOOL_DELETE_ITEM)
_LOCAL_TOKEN = secrets.token_urlsafe(32)  # 启动时生成；host 代理与工具同一进程共用
_TIMEOUT = httpx.Timeout(connect=2.0, read=10.0, write=5.0, pool=2.0)
# 读超时之外的三个位不随配置变（已裁 P-3：timeout 覆盖读超时，connect/write/pool 维持 2/5/2）。
_CONNECT, _WRITE, _POOL = 2.0, 5.0, 2.0
_ID, _TIME = r"^[A-Za-z0-9][A-Za-z0-9_-]*$", r"^([01][0-9]|2[0-3]):[0-5][0-9]$"
_END_TIME = r"^(([01][0-9]|2[0-3]):[0-5][0-9]|24:00)$"
Kind = Literal["milestone", "task", "time_block"]
Status = Literal["planned", "in_progress", "done"]
SUMMARY_FIELDS = ("id", "title", "kind", "status", "projectId", "plainDate", "endsDate",
                  "startsAt", "endsAt", "stageId", "assigneeId", "refTaskId", "version")
_CODES = {400: "SCHEDULE_INVALID_ARGUMENT", 404: "SCHEDULE_ITEM_NOT_FOUND",
          409: "SCHEDULE_VERSION_CONFLICT", 500: "SCHEDULE_INTERNAL", 503: "SCHEDULE_UNAVAILABLE"}
Reply = tuple[httpx.Headers, dict[str, Any]]
def local_schedule_token() -> str:
    return _LOCAL_TOKEN
def normalize_schedule_url(raw: str) -> str:
    p = urlsplit(raw)
    try:
        port = p.port
    except ValueError as exc:
        raise ValueError(f"日程服务地址端口无效：{raw}") from exc
    if (p.scheme not in {"http", "https"} or p.hostname not in {"127.0.0.1", "localhost", "::1"}
            or p.username or p.password or p.path not in ("", "/") or p.query or p.fragment
            or (port is not None and not 1 <= port <= 65535)):
        raise ValueError(f"日程服务地址只接受 loopback 的 scheme://host[:port]：{raw}")
    return f"{p.scheme}://{p.netloc}"
def schedule_base_url(env: Mapping[str, str] | None = None) -> str:
    source = os.environ if env is None else env
    return normalize_schedule_url(source.get(SCHEDULE_URL_ENV) or DEFAULT_SCHEDULE_URL)
def _rev(headers: httpx.Headers) -> int | None:
    raw = headers.get("x-schedule-revision")
    return int(raw) if raw is not None and raw.isdigit() else None
def _fail(tool: str, outcome: ToolOutcome, **error: Any) -> ToolResult:
    err: dict[str, Any] = {"code": "", "detail": "", "retryable": False, "field": None, "details": {}, "epoch": None, "revision": None}
    err.update(error)
    return ToolResult(outcome, json.dumps({"ok": False, "tool": tool, "error": err}, ensure_ascii=False))
def _ok(tool: str, headers: httpx.Headers, **extra: Any) -> ToolResult:
    payload = {"ok": True, "tool": tool, "epoch": headers.get("x-schedule-epoch"), "revision": _rev(headers), **extra}
    return ToolResult("OK", json.dumps(payload, ensure_ascii=False))
def _body(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except ValueError:
        return None
def _http_error(tool: str, resp: httpx.Response, body: Any) -> ToolResult:
    detail = body.get("errorDetail") if isinstance(body, dict) else None
    legacy = body.get("error") if isinstance(body, dict) else None
    detail = detail if isinstance(detail, dict) else legacy if isinstance(legacy, dict) else {}
    status, rev = resp.status_code, detail.get("revision")
    code = detail.get("code") or _CODES.get(status, "SCHEDULE_UNAVAILABLE" if status >= 500 else "SCHEDULE_INVALID_ARGUMENT")
    text = detail.get("detail") or (legacy if isinstance(legacy, str) else f"HTTP {status}")
    epoch = detail.get("epoch") or resp.headers.get("x-schedule-epoch") or None
    return _fail(tool, "NETWORK_ERROR" if status >= 500 else "TOOL_IO_FAILED", code=str(code), detail=str(text), retryable=bool(detail.get("retryable", status in {502, 503, 504})), field=detail.get("field") if isinstance(detail.get("field"), str) else None, details=detail.get("details") if isinstance(detail.get("details"), dict) else {}, epoch=str(epoch) if epoch is not None else None, revision=rev if isinstance(rev, int) else _rev(resp.headers))
class _Args(ToolArgs):
    model_config = ConfigDict(extra="forbid")
class _WriteArgs(_Args):
    # A-7 已裁口径（2026-12-31 18:3x）：四类信息保留给非确认卡路径的逐条审批门；确认卡路径豁免展示、不带 reason。
    # 改动理由由 agent 给出，只服务 mini 审批门，不进写入载荷；`planId` / `rowId` 两个确认卡引用入参
    # 由确认卡分支（change/schedule-confirm-card）在同一处补齐，这里按属性是否存在判定两条路径。
    reason: str | None = Field(default=None, min_length=1, max_length=500, description="非确认卡路径必填：本次改动的理由（进入审批门时展示）；确认卡路径豁免、不带 reason")

    @model_validator(mode="after")
    def _reason_matches_the_path(self) -> _WriteArgs:
        on_confirm_card_path = (
            getattr(self, "planId", None) is not None or getattr(self, "rowId", None) is not None
        )
        if on_confirm_card_path and self.reason is not None:
            raise ValueError("确认卡路径不带 reason（A-7 豁免展示）")
        if not on_confirm_card_path and self.reason is None:
            raise ValueError("非确认卡路径须给 reason（A-7 改动理由）")
        return self
class GetStateArgs(_Args):
    includePending: bool = Field(default=False, description="是否附带待确认 proposal 列表")
class ListItemsArgs(_Args):
    projectId: str | None = Field(default=None, description="按项目过滤；null 表示仅 null 项目")
    kind: Kind | None = None
    status: Status | None = None
    stageId: str | None = None
    assigneeId: str | None = None
    dateFrom: date | None = None
    dateTo: date | None = None
    includeUndated: bool = True
    includeReview: bool = True
    limit: int = Field(default=100, ge=1, le=200)
class GetItemArgs(_Args):
    id: str = Field(pattern=_ID)
class DeleteItemArgs(_WriteArgs):
    id: str = Field(pattern=_ID)
    expectedVersion: int | None = Field(default=None, ge=1)
class _ItemFields(_WriteArgs):
    plainDate: date | None = None
    endsDate: date | None = None
    stageId: str | None = None
    status: Status | None = None
    estimatedMinutes: int | None = Field(default=None, ge=0)
    timelineRank: str | None = None
    assigneeId: str | None = None
    refTaskId: str | None = Field(default=None, pattern=_ID)
class CreateItemArgs(_ItemFields):
    id: str | None = Field(default=None, pattern=_ID)
    title: str = Field(min_length=1, max_length=80)
    kind: Kind
    projectId: str = Field(pattern=_ID)
    startsAt: str | None = Field(default=None, pattern=_TIME)
    endsAt: str | None = Field(default=None, pattern=_END_TIME)
class UpdateItemArgs(_ItemFields):
    id: str = Field(pattern=_ID)
    expectedVersion: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=80)
    kind: Kind | None = None
    projectId: str | None = Field(default=None, pattern=_ID)
    startsAt: str | None = None
    endsAt: str | None = None
class _Fail(Exception):
    def __init__(self, result: ToolResult) -> None:
        self.result = result
def _write_payload(args: Any, **dump: Any) -> dict[str, Any]:
    """写操作发给日程服务的载荷：`reason` 只服务 mini 审批门，不进服务端。"""
    payload: dict[str, Any] = args.model_dump(mode="json", **dump)
    payload.pop("reason", None)
    return payload
class _Schedule:
    def __init__(self, transport: httpx.AsyncBaseTransport | None, base_url: str | None, token: str | None, timeout: float | None = None) -> None:
        self._transport, self._token, self._base, self._base_error = transport, token or _LOCAL_TOKEN, None, None
        self._timeout = _TIMEOUT if timeout is None else httpx.Timeout(connect=_CONNECT, read=timeout, write=_WRITE, pool=_POOL)
        try:
            self._base = schedule_base_url() if base_url is None else normalize_schedule_url(base_url)
        except ValueError as exc:
            self._base_error = str(exc)
    async def request(self, tool: str, method: str, path: str, **kw: Any) -> Reply:
        if self._base is None:
            raise _Fail(_fail(tool, "TOOL_ARGS_INVALID", code="SCHEDULE_INVALID_ARGUMENT", detail=self._base_error, field="baseUrl"))
        headers = {"Authorization": f"Bearer {self._token}"}
        if kw.pop("actor", False):
            headers["X-Schedule-Actor"] = "ai"
        try:
            async with httpx.AsyncClient(base_url=self._base, trust_env=False, timeout=self._timeout, transport=self._transport) as client:
                resp = await client.request(method, path, headers=headers, **kw)
        except httpx.HTTPError as exc:
            raise _Fail(_fail(tool, "NETWORK_ERROR", code="SCHEDULE_UNAVAILABLE", detail=f"日程服务不可达：{exc}", retryable=True)) from exc
        if resp.status_code >= 400:
            raise _Fail(_http_error(tool, resp, _body(resp)))
        data = _body(resp)
        return resp.headers, data if isinstance(data, dict) else {}
    async def call(self, tool: str, args: Any) -> ToolResult:
        if tool == TOOL_GET_STATE:
            headers, state = await self.request(tool, "GET", "/api/state")
            extra: dict[str, Any] = {"state": state}
            if args.includePending:
                _, pending = await self.request(tool, "GET", "/api/proposals", params={"state": "pending"})
                extra["pendingProposals"] = pending.get("proposals", [])
            return _ok(tool, headers, **extra)
        if tool == TOOL_LIST_ITEMS:
            return await self._list_items(tool, args)
        if tool == TOOL_GET_ITEM:
            headers, data = await self.request(tool, "GET", f"/api/items/{args.id}")
            return _ok(tool, headers, item=data.get("item"))
        if tool == TOOL_DELETE_ITEM:
            query = {} if args.expectedVersion is None else {"expectedVersion": args.expectedVersion}
            headers, data = await self.request(tool, "DELETE", f"/api/items/{args.id}", params=query, actor=True)
            return _ok(tool, headers, deleted=bool(data.get("deleted", True)), id=data.get("id", args.id))
        if tool == TOOL_CREATE_ITEM:
            payload, method, path = _write_payload(args, exclude_none=True), "POST", "/api/items"
        else:
            payload = _write_payload(args, exclude_unset=True)
            method, path = "PUT", f"/api/items/{payload.pop('id')}"
        headers, data = await self.request(tool, method, path, json=payload, actor=True)
        extra = {"status": data.get("status") or "applied", "item": data.get("item")}
        extra.update({k: data[k] for k in ("proposalId", "operationId") if data.get(k) is not None})
        return _ok(tool, headers, **extra)
    async def _list_items(self, tool: str, args: ListItemsArgs) -> ToolResult:
        if any(k in args.model_fields_set and getattr(args, k) is None for k in ("dateFrom", "dateTo")) or not ("projectId" in args.model_fields_set or args.dateFrom is not None or args.dateTo is not None):
            raise _Fail(_fail(tool, "TOOL_ARGS_INVALID", code="SCHEDULE_INVALID_ARGUMENT", detail="必须给 projectId 或日期区间（dateFrom/dateTo），且日期不能为 null", field="dateFrom"))
        if args.dateFrom and args.dateTo and args.dateFrom > args.dateTo:
            raise _Fail(_fail(tool, "TOOL_ARGS_INVALID", code="SCHEDULE_INVALID_ARGUMENT", detail="dateFrom 不能晚于 dateTo", field="dateFrom"))
        headers, state = await self.request(tool, "GET", "/api/state")
        raw = state.get("items")
        items = [i for i in raw if isinstance(i, dict)] if isinstance(raw, list) else []

        def keep(i: dict[str, Any]) -> bool:
            if any(k in args.model_fields_set and i.get(k) != getattr(args, k) for k in ("projectId", "stageId", "assigneeId")):
                return False
            if any(getattr(args, k) is not None and i.get(k) != getattr(args, k) for k in ("kind", "status")):
                return False
            if not args.includeReview and i.get("refTaskId") is not None:
                return False
            plain = i.get("plainDate")
            if plain is None:
                return args.includeUndated
            lo = args.dateFrom.isoformat() if args.dateFrom else ""
            hi = args.dateTo.isoformat() if args.dateTo else "9999-99-99"
            return lo <= str(plain) <= hi

        items.sort(key=lambda i: (i.get("plainDate") is None, str(i.get("plainDate") or ""), str(i.get("startsAt") or ""), str(i.get("id") or "")))
        summary = [{k: item[k] for k in SUMMARY_FIELDS if k in item} for item in filter(keep, items)][: args.limit]
        return _ok(tool, headers, items=summary)
def _runner(client: _Schedule, tool: str) -> Any:
    async def run(args: Any, context: DispatchContext) -> ToolResult:
        del context
        try:
            return await client.call(tool, args)
        except _Fail as failure:
            return failure.result
        except Exception as exc:
            return _fail(tool, "TOOL_IO_FAILED", code="SCHEDULE_INTERNAL", detail=f"日程工具失败：{exc}")
    return run
# A-7（2026-12-30 采纳）：写工具进入 mini 审批门时，审批内容 SHALL 齐备状态 / schema / 上下文 /
# 改动理由四类信息。补法归属 = 工具侧生成 + 内核派发钩子 + `approval/request` 载荷 + 壳审批条。
_FIELD_SCHEMA: dict[str, str] = {
    "id": "id（字符串，匹配 ^[A-Za-z0-9][A-Za-z0-9_-]*$）",
    "title": "title（字符串，1-80 字符）",
    "kind": "kind（milestone / task / time_block）",
    "projectId": "projectId（字符串，匹配 id 正则）",
    "status": "status（planned / in_progress / done）",
    "plainDate": "plainDate（date 或 null）",
    "endsDate": "endsDate（date 或 null）",
    "startsAt": "startsAt（HH:MM）",
    "endsAt": "endsAt（HH:MM 或 24:00）",
    "stageId": "stageId（字符串或 null）",
    "assigneeId": "assigneeId（字符串或 null）",
    "estimatedMinutes": "estimatedMinutes（整数 ≥ 0 或 null）",
    "timelineRank": "timelineRank（字符串或 null）",
    "refTaskId": "refTaskId（匹配 id 正则或 null）",
    "expectedVersion": "expectedVersion（整数 ≥ 1 或 null；适配层可能忽略，不能假定 CAS）",
}
_ITEM_VIEW_FIELDS: tuple[str, ...] = (*SUMMARY_FIELDS, "estimatedMinutes", "timelineRank")
def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)
def _entry(state: Mapping[str, Any], collection: str, entry_id: Any) -> Mapping[str, Any] | None:
    raw = state.get(collection)
    if not isinstance(raw, list) or not isinstance(entry_id, str):
        return None
    for item in raw:
        if isinstance(item, dict) and item.get("id") == entry_id:
            return item
    return None
def _named(entry: Mapping[str, Any] | None) -> str:
    if entry is None:
        return ""
    name = entry.get("name") if isinstance(entry.get("name"), str) else entry.get("title")
    return f"（{name}）" if isinstance(name, str) and name else ""
def _item_view(item: Mapping[str, Any]) -> str:
    fields = [k for k in _ITEM_VIEW_FIELDS if k in item]
    return "，".join(f"{k}={_json(item[k])}" for k in fields) if fields else "（服务端未返回字段）"
def _failure_text(failure: _Fail) -> str:
    try:
        error = json.loads(failure.result.content)["error"]
    except (ValueError, KeyError, TypeError):
        return failure.result.outcome
    return f"{error.get('code')}：{error.get('detail')}"
def _written_fields(tool: str, args: Any) -> dict[str, Any]:
    """这次写操作真正发出去的字段（delete 只有路径与可选版本位）。"""
    if tool == TOOL_DELETE_ITEM:
        fields: dict[str, Any] = {"id": args.id}
        if args.expectedVersion is not None:
            fields["expectedVersion"] = args.expectedVersion
        return fields
    return _write_payload(args, exclude_none=True) if tool == TOOL_CREATE_ITEM else _write_payload(args, exclude_unset=True)
async def _approval_brief(client: _Schedule, tool: str, args: Any) -> str:
    """审批前现读一次日程状态，产出 A-7 的四类信息；读不到就如实标出来，不假装齐备。"""
    if args.reason is None:
        # 确认卡路径（带 planId/rowId）豁免展示 A-7、不带 reason：不读状态、不回简报（派发侧见空串不落 brief）。
        return ""
    fields = _written_fields(tool, args)
    state: dict[str, Any] | None = None
    headers: httpx.Headers | None = None
    read_error = ""
    try:
        headers, state = await client.request(tool, "GET", "/api/state")
    except _Fail as failure:
        read_error = _failure_text(failure)
    item = _entry(state, "items", args.id) if state is not None and tool != TOOL_CREATE_ITEM else None
    read_at = datetime.now(UTC).isoformat(timespec="seconds")
    if read_error:
        status_line = f"读取失败：{read_error}（审批内容不完整）"
    elif tool == TOOL_CREATE_ITEM:
        project = _entry(state or {}, "projects", fields.get("projectId"))
        initial = "，".join(f"{k}={_json(v)}" for k, v in fields.items()) or "（无字段）"
        status_line = f"新建 item（尚不存在）；目标项目 {fields.get('projectId')}{_named(project)}；初始字段：{initial}"
    elif item is None:
        status_line = f"目标 item {args.id} 在日程服务里不存在（可能已被删除）；读取时间 {read_at}"
    else:
        version = item.get("version")
        status_line = f"目标 item {args.id} 当前：{_item_view(item)}；version={_json(version)}；读取时间 {read_at}"
    if headers is not None:
        status_line += f"（epoch={headers.get('x-schedule-epoch')}，revision={_rev(headers)}）"
    if tool != TOOL_CREATE_ITEM:
        expected = fields.get("expectedVersion")
        status_line += "；适配层忽略 expectedVersion，不能假定 CAS" + (f"（本次带 expectedVersion={expected}）" if expected is not None else "（本次未带）")
    described = "、".join(_FIELD_SCHEMA.get(name, name) for name in fields) or "（无字段）"
    schema_line = (f"本次写入字段：{described}；工具入参禁止未知字段（extra=forbid）；"
                   "core itemBaseSchema 为 z.object 非 strict，未知字段可能被静默丢弃；"
                   "本工具只写单条 item，不删 stage/project，不触发级联")
    effective: dict[str, Any] = dict(item or {})
    effective.update({k: v for k, v in fields.items() if k != "id"})
    context: list[str] = []
    plain, ends = effective.get("plainDate"), effective.get("endsDate")
    if plain or ends:
        context.append(f"日期范围：{plain or '未排期'} → {ends or plain or '未排期'}")
    if state is not None and (state.get("rangeStart") or state.get("rangeEnd")):
        context.append(f"日程视图范围：{state.get('rangeStart')} → {state.get('rangeEnd')}")
    project_id = effective.get("projectId")
    if isinstance(project_id, str):
        context.append(f"所属项目：{project_id}{_named(_entry(state or {}, 'projects', project_id))}")
    stage_id = effective.get("stageId")
    if isinstance(stage_id, str):
        context.append(f"所属阶段：{stage_id}{_named(_entry(state or {}, 'stages', stage_id))}")
    ref_task = effective.get("refTaskId")
    if isinstance(ref_task, str):
        task = _entry(state or {}, "tasks", ref_task)
        context.append(f"关联任务：{ref_task}{_named(task) or '（本服务未提供任务摘要）'}")
    if read_error:
        context.append("上下文只取自本次入参（状态读取失败，未取到服务端视图）")
    return "\n".join([
        f"【状态】{status_line}",
        f"【schema】{schema_line}",
        f"【上下文】{'；'.join(context) or '（无上下文）'}",
        f"【改动理由】{args.reason}",
    ])
def _brief_runner(client: _Schedule, tool: str) -> Any:
    async def brief(args: Any, context: DispatchContext) -> str:
        del context
        return await _approval_brief(client, tool, args)
    return brief
def schedule_tool_definitions(*, transport: httpx.AsyncBaseTransport | None = None, base_url: str | None = None, token: str | None = None, timeout: float | None = None) -> list[ToolDefinition]:
    client = _Schedule(transport, base_url, token, timeout)
    specs: list[tuple[str, type[ToolArgs], bool, str]] = [
        (TOOL_GET_STATE, GetStateArgs, False, "读日程全量状态；includePending 附带待确认 proposal。"), (TOOL_LIST_ITEMS, ListItemsArgs, False, "按项目或日期区间列摘要项；必须给过滤条件。"),
        (TOOL_GET_ITEM, GetItemArgs, False, "按 id 读单条日程项。"), (TOOL_CREATE_ITEM, CreateItemArgs, True, "新建日程项（非确认卡路径须给 reason）；manual_each 下返回 pending。"),
        (TOOL_UPDATE_ITEM, UpdateItemArgs, True, "部分更新（非确认卡路径须给 reason）；显式 null 清空，可带 expectedVersion。"), (TOOL_DELETE_ITEM, DeleteItemArgs, True, "删除（非确认卡路径须给 reason）；manual_each 下返回 SCHEDULE_APPROVAL_REQUIRED。"),
    ]
    return [ToolDefinition(name=name, description=desc, args_model=model, mutates=mutates, run=_runner(client, name), concurrency="exclusive" if mutates else "parallel", approval_brief=_brief_runner(client, name) if mutates else None) for name, model, mutates, desc in specs]
# fmt: on
