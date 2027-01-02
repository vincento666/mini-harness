"""日程工具（B2）：经 loopback Schedule API 读写排班，失败一律结构化返回。"""

# ruff: noqa: E501
from __future__ import annotations

import asyncio
import json
import os
import secrets
import time
import uuid
from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx
from pydantic import ConfigDict, Field, model_validator

from mini_harness.events.writer import LogWriteFailure
from mini_harness.tools.fences import DispatchContext
from mini_harness.tools.log_policy import LogWritePolicy
from mini_harness.tools.registry import ToolArgs, ToolDefinition, ToolOutcome, ToolResult
from mini_harness.tools.schedule_plan import (
    MAX_ROUNDS,
    PLAN_STORE,
    plan_round,
)

# fmt: off
DEFAULT_SCHEDULE_URL = "http://127.0.0.1:3210"
SCHEDULE_URL_ENV = "MINIHNS_SCHEDULE_URL"
TOOL_GET_STATE, TOOL_LIST_ITEMS = "schedule_get_state", "schedule_list_items"
TOOL_GET_ITEM, TOOL_CREATE_ITEM = "schedule_get_item", "schedule_create_item"
TOOL_UPDATE_ITEM, TOOL_DELETE_ITEM = "schedule_update_item", "schedule_delete_item"
TOOL_CONFIRM_WRITE_PLAN = "schedule_confirm_write_plan"
SCHEDULE_TOOL_NAMES: tuple[str, ...] = (
    TOOL_GET_STATE, TOOL_LIST_ITEMS, TOOL_GET_ITEM, TOOL_CREATE_ITEM, TOOL_UPDATE_ITEM, TOOL_DELETE_ITEM,
    TOOL_CONFIRM_WRITE_PLAN)
# 日志写入前策略（ADR-0084 方案 A）：确认卡计划正文不进会话事件日志（11 契约 §1 硬规则）。
# `schedule_confirm_write_plan` 的 `rows[*]` 携带排班正文 → 只留每行 `rowId`/`op`/`targetId` 与
# `rows_count`；三个写工具在确认卡路径（入参出现 `planId`/`rowId`）只留标识与控制键，
# 结果里 `item` 只留 `id`、入参校验错误只收敛不带入参值的文案；读工具不声明（缺省原样）。
_CONFIRM_PLAN_POLICY = LogWritePolicy(
    arg_omit_keys=("rows",), arg_summarize=(("rows", ("rowId", "op", "targetId")),),
    keep_arg_keys=("*",))
_SCHEDULE_WRITE_POLICY = LogWritePolicy(
    keep_arg_keys=("id", "planId", "rowId", "toInbox", "expectedVersion"),
    only_when_arg_keys=("planId", "rowId"), result_json_item_keep=("id",),
    result_text_redact_prefix="工具 {name} 的入参不合法",
    result_text_redact_to="工具 {name} 的入参不合法（确认卡写路径，不回显入参值）",
    approval_trace=("plan_card", (("plan_id", "planId"), ("row_id", "rowId"))))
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
    pass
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
class _ConfirmRef(_WriteArgs):
    # 确认卡引用（ADR-0083 §3.1）：审批门凭 (planId, rowId) 凭证消费；缺省时行为不变。
    # 继承 `_WriteArgs`：非确认卡路径仍须给 reason（A-7 四类信息），确认卡路径豁免、不带 reason。
    planId: str | None = Field(default=None, pattern=_ID)
    rowId: str | None = Field(default=None, pattern=_ID)
class DeleteItemArgs(_ConfirmRef):
    id: str | None = Field(default=None, pattern=_ID)
    expectedVersion: int | None = Field(default=None, ge=1, description="可选；带则服务端做 CAS 判定，版本不符回 409 SCHEDULE_VERSION_CONFLICT；不带即 LWW")
class _InboxField(_ConfirmRef):
    # A-8 已裁：落 inbox 参数（缺省 false，不改变现状）；delete 不接受它。
    toInbox: bool = False
class _ItemFields(_InboxField):
    plainDate: date | None = None
    endsDate: date | None = None
    stageId: str | None = None
    status: Status | None = None
    estimatedMinutes: int | None = Field(default=None, ge=0)
    timelineRank: str | None = None
    assigneeId: str | None = None
    refTaskId: str | None = Field(default=None, pattern=_ID)
class CreateItemArgs(_ItemFields):
    # title / kind / projectId 可由计划行（planId + rowId）带出，见 `_Schedule._write`
    id: str | None = Field(default=None, pattern=_ID)
    title: str | None = Field(default=None, min_length=1, max_length=80)
    kind: Kind | None = None
    projectId: str | None = Field(default=None, pattern=_ID)
    startsAt: str | None = Field(default=None, pattern=_TIME)
    endsAt: str | None = Field(default=None, pattern=_END_TIME)
class UpdateItemArgs(_ItemFields):
<<<<<<< HEAD
    id: str | None = Field(default=None, pattern=_ID)
    expectedVersion: int | None = Field(default=None, ge=1, description="可选；带则服务端做 CAS 判定，版本不符回 409 SCHEDULE_VERSION_CONFLICT；不带即 LWW")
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
def _plan_row(args: Any) -> dict[str, Any] | None:
    """写调用带 `planId` + `rowId` 时取进程内存里的计划行；没有计划引用返回 None。"""
    plan_id, row_id = getattr(args, "planId", None), getattr(args, "rowId", None)
    if not isinstance(plan_id, str) or not isinstance(row_id, str):
        return None
    return PLAN_STORE.raw_row(plan_id, row_id)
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
            return _ok(tool, headers, state=state)
        if tool == TOOL_LIST_ITEMS:
            return await self._list_items(tool, args)
        if tool == TOOL_GET_ITEM:
            headers, data = await self.request(tool, "GET", f"/api/items/{args.id}")
            return _ok(tool, headers, item=data.get("item"))
        if tool == TOOL_DELETE_ITEM:
            row = _plan_row(args)
            item_id = args.id if isinstance(args.id, str) else (row or {}).get("target_id")
            if not isinstance(item_id, str):
                return _fail(tool, "TOOL_ARGS_INVALID", code="SCHEDULE_INVALID_ARGUMENT", detail="删除需要 id 或 planId+rowId", field="id")
            await self._snapshot_before(args, tool, item_id)
            query = {} if args.expectedVersion is None else {"expectedVersion": args.expectedVersion}
            headers, data = await self.request(tool, "DELETE", f"/api/items/{item_id}", params=query, actor=True)
            return _ok(tool, headers, deleted=bool(data.get("deleted", True)), id=data.get("id", item_id))
        return await self._write(tool, args)

    async def _snapshot_before(self, args: Any, tool: str, item_id: str) -> None:
        """写前取**完整前像**（只读快照，不做冲突预检）：单行撤销要按它还原。"""
        plan_id, row_id = getattr(args, "planId", None), getattr(args, "rowId", None)
        if not isinstance(plan_id, str) or not isinstance(row_id, str):
            return
        try:
            _, data = await self.request(tool, "GET", f"/api/items/{item_id}")
        except _Fail:
            return
        item = data.get("item")
        if isinstance(item, dict):
            PLAN_STORE.set_before(plan_id, row_id, item)
    async def _write(self, tool: str, args: Any) -> ToolResult:
        """新建 / 更新：带 `planId` + `rowId` 时写入参数取自进程内存里的计划行（正文不进日志/上下文）。"""
        row = _plan_row(args)
        explicit = args.model_fields_set
        if tool == TOOL_CREATE_ITEM:
            payload = _write_payload(args, exclude_none=True)
            method, path = "POST", "/api/items"
        else:
            payload = _write_payload(args, exclude_unset=True)
            method = "PUT"
            path = ""
        to_inbox_explicit = "toInbox" in explicit
        raw_to_inbox = payload.pop("toInbox", False)
        to_inbox = bool(raw_to_inbox) if to_inbox_explicit else None
        payload.pop("planId", None)
        payload.pop("rowId", None)
        if row is not None:
            body = {k: v for k, v in (row.get("write") or {}).items() if k not in ("id", "planId", "rowId", "toInbox")}
            payload = {**body, **payload}
            if tool == TOOL_UPDATE_ITEM and payload.get("id") is None:
                payload["id"] = row.get("target_id")
            if to_inbox is None:
                to_inbox = bool((PLAN_STORE.decision_of(str(args.planId), str(args.rowId)) or {}).get("to_inbox"))
        if tool == TOOL_CREATE_ITEM and not all(isinstance(payload.get(k), (str, dict)) and payload.get(k) for k in ("title", "kind", "projectId")):
            return _fail(tool, "TOOL_ARGS_INVALID", code="SCHEDULE_INVALID_ARGUMENT", detail="新建需要 title / kind / projectId（或 planId+rowId 的计划行）", field="title")
        if tool == TOOL_UPDATE_ITEM:
            item_id = payload.pop("id", None)
            if not isinstance(item_id, str):
                return _fail(tool, "TOOL_ARGS_INVALID", code="SCHEDULE_INVALID_ARGUMENT", detail="更新需要 id（或 planId+rowId 的计划行）", field="id")
            await self._snapshot_before(args, tool, item_id)
            path = f"/api/items/{item_id}"
        if to_inbox:
            payload["inbox"] = True  # A-8 映射：适配层请求体的可选 inbox 参数
        headers, data = await self.request(tool, method, path, json=payload, actor=True)
        item = data.get("item")
        if to_inbox and isinstance(item, dict) and item.get("plainDate"):
            # 适配层未支持 inbox 参数（或未落地）：MUST NOT 静默降级为直接落盘。
            return _fail(tool, "TOOL_IO_FAILED", code="SCHEDULE_INBOX_UNSUPPORTED", detail="适配层不支持落 inbox 参数，未降级为直接落盘", retryable=False, field="toInbox")
        extra = {"status": data.get("status") or "applied", "item": item}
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
    "expectedVersion": "expectedVersion（整数 ≥ 1 或 null；带则服务端做 CAS 判定，版本不符回 409 SCHEDULE_VERSION_CONFLICT；不带即 LWW）",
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
        status_line += "；带 expectedVersion 时服务端做 CAS 判定，版本不符回 409 SCHEDULE_VERSION_CONFLICT" + (f"（本次带 expectedVersion={expected}）" if expected is not None else "（本次未带，则仍是 last-write-wins）")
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
class PlanRowArgs(_Args):
    rowId: str = Field(pattern=_ID)
    op: Literal["create", "update", "delete"]
    targetId: str | None = Field(default=None, pattern=_ID)
    write: dict[str, Any] = Field(default_factory=dict)
    reason: str = Field(min_length=1)  # 必填非空（审计留痕用，不在卡片上展示）
class ConfirmWritePlanArgs(_Args):
    rows: list[PlanRowArgs] = Field(min_length=1, max_length=50)
def _plan_display(row: PlanRowArgs, by_id: dict[str, dict[str, Any]]) -> dict[str, Any]:
    item = by_id.get(row.targetId or "")
    write = row.write
    after = {k: write.get(k) for k in ("plainDate", "endsDate", "startsAt", "endsAt") if k in write}
    before = None if item is None else {k: item.get(k) for k in ("plainDate", "endsDate", "startsAt", "endsAt", "kind")}
    return {"title": (item or {}).get("title") or str(write.get("title") or ""), "projectId": (item or {}).get("projectId") or write.get("projectId") or "", "op": row.op, "before": before, "after": after}
async def _confirm_write_plan(client: _Schedule, args: ConfirmWritePlanArgs, context: DispatchContext) -> ToolResult:
    tool = "schedule_confirm_write_plan"
    if len({row.rowId for row in args.rows}) != len(args.rows) or any(not row.reason.strip() for row in args.rows):
        return _fail(tool, "TOOL_ARGS_INVALID", code="SCHEDULE_INVALID_ARGUMENT", detail="rowId 重复或 reason 为空", field="rows")
    try:
        _, state = await client.request(tool, "GET", "/api/state")
    except _Fail as failure:
        return failure.result
    items = state.get("items")
    by_id = {i["id"]: i for i in items if isinstance(i, dict) and isinstance(i.get("id"), str)} if isinstance(items, list) else {}
    rows = [{"row_id": row.rowId, "op": row.op, "target_id": row.targetId, "write": row.write, "reason": row.reason, "display": _plan_display(row, by_id)} for row in args.rows]
    records: list[Any] = []
    log = context.session.log if context.session is not None else None
    session_id = log.session_id if log is not None else ""
    if log is not None:
        from mini_harness.events.reader import read_events
        read = read_events(log.path)
        records = read if isinstance(read, list) else []
    round_no = plan_round(records)
    if round_no > MAX_ROUNDS:
        return ToolResult("PLAN_ROUND_LIMIT", json.dumps({"ok": False, "tool": tool, "error": {"code": "PLAN_ROUND_LIMIT", "detail": "连续整批否决已达上限，不再重生成", "retryable": False}}, ensure_ascii=False))
    plan_id = context.tool_call_id or uuid.uuid4().hex
    plan = PLAN_STORE.create(plan_id=plan_id, session_id=session_id, round=round_no, rows=rows)
    expires_at = datetime.fromtimestamp(plan.expires_at, UTC).isoformat()
    question = f"日程写入计划：{len(rows)} 条待确认"
    if log is not None:
        asked = log.append("question/asked", {"question_id": plan_id, "question": question, "options": [], "kind": "schedule-plan", "round": round_no, "max_rounds": MAX_ROUNDS, "expires_at": expires_at, "rows_count": len(rows)})
        if isinstance(asked, LogWriteFailure):
            return ToolResult("TOOL_IO_FAILED", "计划卡写不进日志，没有向人提问")
    try:
        answer = await asyncio.wait_for(context.plan_gate.request(plan_id=plan_id, question=question), timeout=max(0.0, plan.expires_at - time.time()))
    except TimeoutError:
        plan.status = "expired"  # 惰性过期被这次等待命中：凭证随之失效
        return ToolResult("QUESTION_UNAVAILABLE", "计划已过期，未执行任何改动；只能重新生成新计划")
    except asyncio.CancelledError:
        raise
    if answer is None:
        plan.status = "expired"
        return ToolResult("QUESTION_UNAVAILABLE", "问不到人：计划保持未决，未授权任何写入")
    decision = json.loads(answer)
    if plan.status == "plan" and not plan.decisions and not plan.rejected:
        # 宿主端点在 resolve 前已写 decisions；别的门（测试桩）没写时在这里补上同一份决策。
        PLAN_STORE.answer(plan_id, rows=decision.get("rows", []), reject_all=bool(decision.get("reject_all")), opinion=str(decision.get("opinion", "")))
    if log is not None:
        log.append("question/answered", {"question_id": plan_id, "answer": answer, "kind": "schedule-plan", "plan_id": plan_id, "round": round_no, "rows": decision.get("rows", []), "reject_all": bool(decision.get("reject_all")), "opinion": decision.get("opinion", "")})
    if decision.get("reject_all"):
        if round_no >= MAX_ROUNDS:
            return ToolResult("PLAN_ROUND_LIMIT", json.dumps({"ok": False, "tool": tool, "error": {"code": "PLAN_ROUND_LIMIT", "detail": "连续整批否决已达上限，不再重生成", "retryable": False}}, ensure_ascii=False))
        return ToolResult("OK", json.dumps({"ok": True, "tool": tool, "plan_id": plan_id, "round": round_no, "reject_all": True, "opinion": decision.get("opinion", ""), "rows": []}, ensure_ascii=False))
    by_row = {str(r.get("row_id")): r for r in decision.get("rows", []) if isinstance(r, dict)}
    result_rows = [
        {"row_id": r["row_id"], "op": r["op"], "target_id": r["target_id"], "adopt": bool(by_row.get(r["row_id"], {}).get("adopt")), "to_inbox": bool(by_row.get(r["row_id"], {}).get("to_inbox"))}
        for r in plan.rows
    ]
    return ToolResult("OK", json.dumps({"ok": True, "tool": tool, "plan_id": plan_id, "round": round_no, "reject_all": False, "rows": result_rows, "opinion": ""}, ensure_ascii=False))
def schedule_tool_definitions(*, transport: httpx.AsyncBaseTransport | None = None, base_url: str | None = None, token: str | None = None, timeout: float | None = None) -> list[ToolDefinition]:
    client = _Schedule(transport, base_url, token, timeout)
    specs: list[tuple[str, type[ToolArgs], bool, str]] = [
        (TOOL_GET_STATE, GetStateArgs, False, "读日程全量状态。"), (TOOL_LIST_ITEMS, ListItemsArgs, False, "按项目或日期区间列摘要项；必须给过滤条件。"),
        (TOOL_GET_ITEM, GetItemArgs, False, "按 id 读单条日程项。"), (TOOL_CREATE_ITEM, CreateItemArgs, True, "新建日程项（非确认卡路径须给 reason）；manual_each 下返回 pending。"),
        (TOOL_UPDATE_ITEM, UpdateItemArgs, True, "部分更新（非确认卡路径须给 reason）；显式 null 清空；可带 expectedVersion（带则服务端 CAS 判定，冲突回 409 SCHEDULE_VERSION_CONFLICT，不带即 LWW）。"), (TOOL_DELETE_ITEM, DeleteItemArgs, True, "删除（非确认卡路径须给 reason）；可带 expectedVersion（带则服务端 CAS 判定，冲突回 409 SCHEDULE_VERSION_CONFLICT）；manual_each 下返回 SCHEDULE_APPROVAL_REQUIRED。"),
    ]
    # 并集：写工具同时带 A-7 审批简报钩子（#289）与日志写入前策略（#290）。
    definitions = [ToolDefinition(name=name, description=desc, args_model=model, mutates=mutates, run=_runner(client, name), concurrency="exclusive" if mutates else "parallel", approval_brief=_brief_runner(client, name) if mutates else None, log_policy=_SCHEDULE_WRITE_POLICY if mutates else None) for name, model, mutates, desc in specs]
    definitions.append(ToolDefinition(name=TOOL_CONFIRM_WRITE_PLAN, description="发出日程写入计划确认卡：1-50 行待确认（采纳默认勾选、落 inbox 默认关），等人勾选后返回决策。", args_model=ConfirmWritePlanArgs, mutates=False, run=lambda args, context: _confirm_write_plan(client, args, context), concurrency="exclusive", log_policy=_CONFIRM_PLAN_POLICY))
    return definitions
# fmt: on
