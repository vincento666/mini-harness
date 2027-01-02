"""`minihns host` 的 HTTP 层：常驻、多会话、token 鉴权（H1 design D1/D4/D5）。

与 `serve` 分开：`serve` 是一进程一会话、会话收尾即退出；host 是服务比会话活得久。
这一层不跑内核，只把 HTTP 请求翻译成对 `HostState` 与会话句柄的操作。
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import hmac
import io
import json
import os
import re
import shutil
import signal
import ssl
import sys
import zipfile
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from types import FrameType
from typing import Any
from urllib.parse import unquote, urlsplit

import httpx
from aiohttp import web

from mini_harness import attachments as attachment_store
from mini_harness.cli.host_trust import (
    SlidingWindow,
    host_header_allowed,
    is_bindable_literal,
    is_loopback_host,
    is_wildcard_host,
    origin_matches_host,
    parse_trusted_hosts,
)
from mini_harness.cli.provider_store import (
    LOCAL_TOKEN_PLACEHOLDER,
    TOKEN_ENV_NAME,
    ProviderRecord,
    ProviderStore,
    build_record,
    find,
    remove_record,
    replace_record,
    static_models,
)
from mini_harness.cli.schedules import make_scheduler, patch_task, task_from_body, task_view
from mini_harness.cli.serve import StreamPump, sse_frame, stream_end_frame
from mini_harness.commands import command_catalog, direct_skill
from mini_harness.config import (
    ConfigFailure,
    ScheduleIntegration,
    build_schedule_integration,
    discover_config,
    load_config,
)
from mini_harness.credentials import CredentialFailure, Credentials, detect_keychain
from mini_harness.events import LogReadFailure, read_events
from mini_harness.events.fold import fold
from mini_harness.events.projection import UNITS, project
from mini_harness.loop.settings import PROVIDER_PRESETS
from mini_harness.provider.effort import catalog as effort_catalog
from mini_harness.provider.openai_compat import ModelListFailure, fetch_models
from mini_harness.schedule.model import MAX_SCHEDULES
from mini_harness.session.assembly import (
    EXIT_INVALID_ARGUMENT,
    AssemblyRequest,
    Failure,
    request_from_args,
)
from mini_harness.session.host import (
    LEAD_UNAVAILABLE,
    MAX_SESSIONS,
    QUEUE_DEPTH,
    SESSION_ENDED,
    SESSION_RUNNING,
    ChildEntry,
    HostSession,
    HostState,
    cancel_child,
    cancel_session,
    close_session,
    create_session,
    deliver_human_message,
    expand_skill_command,
    request_title,
    resolve_approval,
    resolve_member_approval,
    resolve_plan_answer,
    resolve_question,
    resolve_quote,
    resume_session,
    run_command,
    select_model,
    select_permission,
    shutdown,
    start_member_drive,
    stop_members,
    submit_message,
    visible_skills,
)
from mini_harness.skill_package import (
    check_meta_json,
    check_skill_text,
    missing_skill_md_issue,
    read_skill_name,
)
from mini_harness.skills import (
    KEBAB_CASE,
    PROJECT_SKILL_DIRS,
    Skill,
    SkillToggles,
    discover_skills,
    home_dir,
    load_skill_toggles,
    read_skill_body,
    save_skill_toggles,
    skill_roots,
)
from mini_harness.tools.command_runner import SandboxUnavailable
from mini_harness.tools.schedule_plan import PLAN_STORE
from mini_harness.tools.schedule_tools import (
    DEFAULT_SCHEDULE_URL,
    SCHEDULE_URL_ENV,
    local_schedule_token,
    normalize_schedule_url,
)
from mini_harness.tools.team_messaging import TEAM_QUEUE_FULL
from mini_harness.tools.write_deny import WriteDenyProvider, write_deny_provider_for

HOST_TOKEN_ENV = "MINIHNS_HOST_TOKEN"
HOST_TOKEN_PREVIOUS_ENV = "MINIHNS_HOST_TOKEN_PREVIOUS"
MIN_TOKEN_LENGTH = 32
DEFAULT_HOST_PORT = 19410
PROTOCOL_VERSION = 1

# 资源上限（host-single-user-remote）：体量、SSE 连接、速率。
REQUEST_BODY_LIMIT = 1024 * 1024
MAX_STREAMS = 8
MAX_SESSION_STREAMS = 4
MUTATING_RATE_LIMIT = 120
AUTH_FAILURE_RATE_LIMIT = 10
RATE_WINDOW_SECONDS = 60.0
# 「变更类」= 会改服务端状态的请求；GET/HEAD/OPTIONS 不计入限流。
_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
SCHEDULE_PREFIX = "/schedule"
# SSE 是长连接：读超时对它恒为 `None`（既有行为）；普通请求的读超时取生效配置（已裁 P-3）。
_SCHEDULE_PROXY_TIMEOUT = httpx.Timeout(connect=2.0, read=None, write=5.0, pool=2.0)
_SCHEDULE_STRIP = frozenset(
    "host authorization content-length connection keep-alive transfer-encoding te trailer "  # noqa: SIM905
    "upgrade proxy-authorization proxy-authenticate origin sec-fetch-site x-forwarded-for "
    "x-forwarded-proto x-forwarded-host accept-encoding server date".split()
)

HEALTH_PATH = "/health"
SESSIONS_PATH = "/sessions"
COMMANDS_PATH = "/commands"
PROVIDERS_PATH = "/providers"
SKILLS_PATH = "/skills"
SCHEDULES_PATH = "/schedules"
# 思考强度的只读目录：壳按它渲染「推理等级」列（模型级优先，缺省 provider 级）。
MODEL_EFFORTS_PATH = "/models/efforts"
# 技能包导入的上限：压缩包 8 MiB、解压后 4 MiB、最多 200 个文件，防 zip 炸弹与误拖大包。
SKILL_IMPORT_MAX_BYTES = 8 * 1024 * 1024
SKILL_IMPORT_MAX_UNCOMPRESSED = 4 * 1024 * 1024
SKILL_IMPORT_MAX_FILES = 200
SESSION_ID_PATTERN = r"[0-9a-f]{32}"
_SESSION_PATH = re.compile(r"^/sessions/([^/]+)")
_CURSOR_DIGITS = re.compile(r"[0-9]+")
# 事件流跟日志的方式与 `serve` 同一条：轮询偏移（design D8）。
EVENTS_POLL_SECONDS = 0.02
# 空闲事件流的 SSE 注释心跳间隔：只保传输层，不落日志、不参与游标（OQ18 ㋑）。
HEARTBEAT_SECONDS = 15.0
HEARTBEAT_FRAME = b": keepalive\n\n"
# 单帧写超时：读者完全不读时 `StreamResponse.write` 会永久阻塞，队列检查就摸不到；
# 超时即按慢读者断开（先试发一帧 stream/end，失败就直接关）。
SLOW_WRITE_TIMEOUT_SECONDS = 5.0

# 只读静态资源（A①）：路径表与 DSH 同形，扩展名白名单 fail-closed。
STATIC_INDEX = "index.html"
STATIC_ASSETS_PREFIX = "/assets/"
_STATIC_FILES = ("/", "/index.html", "/favicon.svg", "/manifest.webmanifest")
_STATIC_MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json",
    ".map": "application/json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".txt": "text/plain; charset=utf-8",
    ".wasm": "application/wasm",
    ".webmanifest": "application/manifest+json",
}


# 工件只读端点（A②）：只提供被动内容；主动内容一律降级为 text/plain。
_ARTIFACT_IMAGES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}
_ARTIFACT_TEXT = frozenset(
    {
        ".md",
        ".markdown",
        ".txt",
        ".log",
        ".json",
        ".map",
        ".yaml",
        ".yml",
        ".toml",
        ".csv",
        ".tsv",
        ".py",
        ".js",
        ".mjs",
        ".ts",
        ".tsx",
        ".jsx",
        ".css",
        ".scss",
        ".html",
        ".htm",
        ".svg",
        ".xml",
        ".sh",
        ".bash",
        ".zsh",
        ".sql",
        ".rs",
        ".go",
        ".java",
        ".c",
        ".h",
        ".cpp",
        ".hpp",
        ".rb",
        ".php",
        ".ini",
        ".cfg",
        ".conf",
        ".env",
        ".diff",
        ".patch",
    }
)
_ARTIFACT_PATH = re.compile(r"^/sessions/[^/]+/artifacts(?:/.*)?$")


def artifact_media_type(path: Path) -> str | None:
    """扩展名白名单：图片给真实类型，其余文本一律纯文本，未知是 None（415）。"""
    suffix = path.suffix.lower()
    image = _ARTIFACT_IMAGES.get(suffix)
    if image is not None:
        return image
    if suffix == "" or path.name.startswith(".") or suffix in _ARTIFACT_TEXT:
        return "text/plain; charset=utf-8"
    return None


def prepare_static_root(value: str | None) -> tuple[Path | None, str | None]:
    """启动期校验并 resolve 静态根；返回 (根, 错误)。错误在 bind 之前塌成退出码 2。"""
    if value is None:
        return None, None
    root = Path(value)
    if not root.exists():
        return None, f"--static-dir 不存在：{value}"
    if not root.is_dir():
        return None, f"--static-dir 不是目录：{value}"
    resolved = root.resolve()
    index = resolved / STATIC_INDEX
    if not index.is_file():
        return None, f"--static-dir 缺少 {STATIC_INDEX}：{value}"
    if not index.resolve().is_relative_to(resolved):
        return None, f"--static-dir 的 {STATIC_INDEX} 指向目录外：{value}"
    return resolved, None


async def _write_frame(response: web.StreamResponse, data: bytes) -> None:
    await asyncio.wait_for(response.write(data), timeout=SLOW_WRITE_TIMEOUT_SECONDS)


NO_CURSOR = -1

# 请求体只接受这些设置；`session_dir` 与 `config` 是服务器路径，不接受客户端给
# （H1 spec：日志路径由 id 派生，MUST NOT 接受客户端给路径）。
_SESSION_STRING_FIELDS = frozenset(
    {
        "workspace",
        "provider",
        "fixture",
        "base_url",
        "model",
        "api_key_env",
        # 显式代理：与 `--proxy` 同一个字段，形状在装配期校验。
        "proxy",
        "append_system_prompt",
        "sandbox",
        "approval",
        # 思考强度（model-reasoning-effort）：缺省按模型默认档，词表外装配期就失败。
        "reasoning_effort",
    }
)
_SESSION_INT_FIELDS = frozenset({"max_steps", "window", "reserve"})
_SESSION_BOOL_FIELDS = frozenset({"network_access", "vision"})
_SESSION_FIELDS = _SESSION_STRING_FIELDS | _SESSION_INT_FIELDS | _SESSION_BOOL_FIELDS
# `provider_id` 是宿主层字段（不进 `AssemblyRequest`）：它换成这四项交给装配层。
_PROVIDER_ENDPOINT_FIELDS = frozenset(
    {"provider", "base_url", "model", "api_key_env", "reasoning_effort"}
)

_RequestHandler = Callable[[web.Request], Awaitable[web.StreamResponse]]


def _error(status: int, code: str, detail: str) -> web.Response:
    """宿主错误信封：`{"error": {"code": ..., "detail": ...}}`；detail 不含密钥。"""
    return web.json_response({"error": {"code": code, "detail": detail}}, status=status)


def _rate_limited(retry_after: int) -> web.Response:
    response = _error(429, "RATE_LIMITED", "请求过于频繁")
    response.headers["Retry-After"] = str(retry_after)
    return response


class _ImportRejected(Exception):
    """技能包不合法：只描述为什么，不带包内绝对路径（可能含用户目录）。"""


def _layer_label(source: str) -> str:
    """冲突提示里的层名：用户能读懂的「x 级」，不是内部 source 值。"""
    return {
        "user": "用户级",
        "project": "项目级",
        "project-shared": "项目共享层",
        "bundled": "内置层",
    }.get(source, "其它层")


def _archive_files(data: bytes) -> tuple[str | None, dict[Path, bytes]]:
    """校验一个技能包并返回 (技能名, 相对路径 → 字节)。

    只认两种形状：单个 kebab-case 顶层目录（名字即技能名），或根级直接给 `SKILL.md`
    （技能名取自 frontmatter，落盘时自动补一层目录）。绝对路径、`..`、空段、符号链接、
    超限的体量一律拒绝——包是从外部来的，落盘前必须先把形状钉死。
    """
    try:
        bundle = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, OSError) as error:
        raise _ImportRejected("这不是有效的 zip 压缩包；请用标准 zip 重新打包后再导入。") from error
    with bundle:
        infos = [info for info in bundle.infolist() if not info.is_dir()]
        if not infos:
            raise _ImportRejected("压缩包是空的；请把技能目录打进去后重试。")
        if len(infos) > SKILL_IMPORT_MAX_FILES:
            raise _ImportRejected(f"压缩包文件数超过 {SKILL_IMPORT_MAX_FILES}；请精简后重试。")
        paths: list[tuple[PurePosixPath, zipfile.ZipInfo]] = []
        for info in infos:
            pure = PurePosixPath(info.filename)
            if pure.is_absolute() or ".." in pure.parts or "" in pure.parts:
                raise _ImportRejected("包内路径不安全；请在技能目录里重新打包后再导入。")
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise _ImportRejected("包里不能有符号链接；请改成普通文件后重新打包。")
            paths.append((pure, info))
        root_shape = PurePosixPath("SKILL.md") in {pure for pure, _info in paths}
        tops = {pure.parts[0] for pure, _info in paths if len(pure.parts) >= 2}
        if root_shape:
            name: str | None = None
            offset = 0
        else:
            if len(tops) != 1:
                raise _ImportRejected("压缩包必须只有一个顶层技能目录；请重新打包。")
            name = next(iter(tops))
            if KEBAB_CASE.fullmatch(name) is None:
                raise _ImportRejected(
                    "顶层目录名必须是 kebab-case（小写字母、数字与连字符）；请改名后重新打包。"
                )
            offset = 1
        declared_total = 0
        for _pure, info in paths:
            declared_total += info.file_size
            if declared_total > SKILL_IMPORT_MAX_UNCOMPRESSED:
                raise _ImportRejected("解压后体积超过 4 MiB；请精简包里的文件后重试。")
        files: dict[Path, bytes] = {}
        total = 0
        for pure, info in paths:
            payload = bundle.read(info)
            total += len(payload)
            if total > SKILL_IMPORT_MAX_UNCOMPRESSED:
                raise _ImportRejected("解压后体积超过 4 MiB；请精简包里的文件后重试。")
            files[Path(*pure.parts[offset:])] = payload
    return name, files


# 宿主层只读 `Failure.code`，不读 `exit_code`（那是 CLI 的映射）。
_FAILURE_TABLE: dict[str, tuple[int, str]] = {
    "TOO_MANY_SESSIONS": (429, "TOO_MANY_SESSIONS"),
    "SESSION_BUSY": (409, "SESSION_BUSY"),
    "SESSION_NOT_FOUND": (404, "SESSION_NOT_FOUND"),
    "PROVIDER_NOT_FOUND": (404, "PROVIDER_NOT_FOUND"),
    "WORKSPACE_MISSING": (409, "WORKSPACE_MISSING"),
    "MODEL_UNAVAILABLE": (400, "MODEL_UNAVAILABLE"),
    "PERMISSION_UNAVAILABLE": (400, "PERMISSION_UNAVAILABLE"),
    # 引用定向回复（S3-D）：目标不存在 / 不可引用。
    "QUOTE_TARGET_NOT_FOUND": (400, "QUOTE_TARGET_NOT_FOUND"),
    "QUOTE_TARGET_NOT_QUOTABLE": (400, "QUOTE_TARGET_NOT_QUOTABLE"),
    # 成员续聊（S3-C1）：Lead 不在世时会话只读；续聊成员数到上限。
    "SESSION_READ_ONLY": (409, "SESSION_READ_ONLY"),
    "TOO_MANY_MEMBERS": (429, "TOO_MANY_MEMBERS"),
    "LOG_WRITE_FAILED": (500, "INTERNAL"),
    "CREDENTIALS_UNAVAILABLE": (500, "CREDENTIALS_UNAVAILABLE"),
    "CREDENTIALS_WRITE_FAILED": (500, "CREDENTIALS_WRITE_FAILED"),
    "INTERNAL": (500, "INTERNAL"),
}


def _failure_response(failure: Failure) -> web.Response:
    status, code = _FAILURE_TABLE.get(failure.code, (400, "INVALID_ARGUMENT"))
    return _error(status, code, failure.detail)


def _member_read_only(state: HostState, session_id: str) -> bool:
    """索引里的成员条目是不是「Lead 不在世」：与 `_resume_member` 的守卫同一条谓词。"""
    indexed = state.index.get(session_id)
    if indexed is None or indexed.get("depth") != 1:
        return False
    lead_id = indexed.get("parent_session_id")
    if not isinstance(lead_id, str):
        return False
    lead = state.sessions.get(lead_id)
    return lead is None or lead.status == SESSION_ENDED


def _cors_headers(origin: str) -> dict[str, str]:
    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Headers": "Authorization, Content-Type",
        "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
        "Vary": "Origin",
    }


def _cursor(request: web.Request) -> int | None:
    """`?from=` 覆盖 `Last-Event-ID`；没有游标时从第一条开始。非整数是 `None`（调用方回 400）。"""
    raw = request.query.get("from")
    if raw is None:
        raw = request.headers.get("Last-Event-ID")
    if raw is None:
        return NO_CURSOR
    if _CURSOR_DIGITS.fullmatch(raw) is None:
        return None
    return int(raw)


def _history_cursor(request: web.Request) -> int | None:
    """只读回放的起点：`?from=N` 含 N（0 合法）；`Last-Event-ID: N` 是半开续读（只送 > N）。

    与 `/events` 的 `?from=` 语义不同：历史回放要能用 `?from=0` 拿到含 `session/start`
    的整份日志。非整数是 `None`（调用方回 400）。
    """
    raw = request.query.get("from")
    from_query = raw is not None
    if raw is None:
        raw = request.headers.get("Last-Event-ID")
    if raw is None:
        return NO_CURSOR
    if _CURSOR_DIGITS.fullmatch(raw) is None:
        return None
    value = int(raw)
    return value - 1 if from_query else value


def _snapshot_frame(payload: dict[str, object]) -> bytes:
    return f"event: snapshot\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()


def _projection_frame(payload: dict[str, object]) -> bytes:
    return (
        f"event: session/projection\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()
    )


def _peer(request: web.Request) -> str:
    """速率限制按连接的 peer 计，不采信 `X-Forwarded-For`。"""
    return request.remote or "unknown"


def _host_schedule_integration(state: HostState) -> ScheduleIntegration | None:
    """`/schedule/*` 代理与日程工具同源读同一份 `[integrations.schedule]`（已裁 P-2，2026-12-30）。

    读不到配置或形状不对时返回 `None`：会话装配会把同一份配置当参数错误报出来，代理这一侧按
    「关闭」处理（沿用既有 `_schedule_url is None` 分支），服务器启动期不因此炸掉。
    """
    workspace = (
        Path(state.defaults.workspace) if state.defaults.workspace is not None else Path.cwd()
    )
    path = discover_config(workspace, state.defaults.config)
    if path is None:
        return ScheduleIntegration()
    values = load_config(path)
    if isinstance(values, ConfigFailure):
        return None
    integration = build_schedule_integration(values.get("integrations"))
    return None if isinstance(integration, ConfigFailure) else integration


def _capabilities(state: HostState) -> dict[str, bool | int]:
    """启动期快照：权限开关与资源上限，供壳在新会话面板事前预判。

    只含布尔与整数；MUST NOT 放密钥、环境变量值、token 或工作区路径。
    `approval_timeout_seconds` 如实反映常量/启动值，`0` 表示无限等待、不做夹值。
    """
    return {
        "allow_danger_full_access": state.allow_danger_full_access,
        "allow_auto_approval": state.allow_auto_approval,
        "max_sessions": MAX_SESSIONS,
        "queue_depth": QUEUE_DEPTH,
        "approval_timeout_seconds": int(state.approval_timeout_seconds),
        # 定时任务支持 = 上限条数；键不存在或不是正整数时壳不显示该入口（ADR-0071）。
        "schedules": MAX_SCHEDULES,
    }


class HostServer:
    """一个 aiohttp 应用 + 一个绑定：来源、限速与鉴权都在中间件里，路由只关心会话。"""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        tokens: tuple[str, ...],
        state: HostState,
        trusted_hosts: tuple[str, ...] = (),
        tls: bool = False,
        ssl_context: ssl.SSLContext | None = None,
        static_root: Path | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self._tokens = tokens
        self._state = state
        self._trusted = trusted_hosts
        self._tls = tls
        self._ssl_context = ssl_context
        self._static_root = static_root
        integration = _host_schedule_integration(state)
        self._schedule_read_timeout = (integration or ScheduleIntegration()).timeout
        self._schedule_url: str | None = None
        if integration is not None and integration.enabled:
            # 已裁 P-4：配置显式 url 优先，迁移窗口内环境变量兜底，两者都没有才取缺省。
            raw = integration.url or os.environ.get(SCHEDULE_URL_ENV) or DEFAULT_SCHEDULE_URL
            try:
                self._schedule_url = normalize_schedule_url(raw)
            except ValueError:
                self._schedule_url = None
        session_dir = state.defaults.session_dir
        self._session_root = (
            Path(session_dir) if session_dir is not None else Path.cwd() / "sessions"
        ).resolve()
        self._mutating = SlidingWindow(MUTATING_RATE_LIMIT, RATE_WINDOW_SECONDS)
        self._auth_failures = SlidingWindow(AUTH_FAILURE_RATE_LIMIT, RATE_WINDOW_SECONDS)
        # provider 凭据只在这里落地：0600 文件或内存，token 不进任何响应。
        self._providers = ProviderStore.for_environ(os.environ)
        self._active_streams = 0
        self._session_streams: dict[str, int] = {}
        self._application = web.Application(
            middlewares=[self._guard], client_max_size=REQUEST_BODY_LIMIT
        )
        router = self._application.router
        router.add_get(HEALTH_PATH, self._health)
        router.add_get(SESSIONS_PATH, self._list_sessions)
        router.add_get(COMMANDS_PATH, self._list_commands)
        router.add_get(MODEL_EFFORTS_PATH, self._list_model_efforts)
        router.add_get(PROVIDERS_PATH, self._list_providers)
        router.add_get(SKILLS_PATH, self._list_skills)
        router.add_get(f"{SKILLS_PATH}/{{name}}", self._get_skill)
        router.add_patch(f"{SKILLS_PATH}/{{name}}", self._set_skill_enabled)
        router.add_post(f"{SKILLS_PATH}/import", self._import_skill)
        router.add_post(PROVIDERS_PATH, self._save_provider)
        router.add_delete(f"{PROVIDERS_PATH}/{{provider_id}}", self._delete_provider)
        router.add_post(f"{PROVIDERS_PATH}/{{provider_id}}/models", self._provider_models)
        router.add_post(f"{PROVIDERS_PATH}/{{provider_id}}/default", self._set_provider_default)
        router.add_get(SCHEDULES_PATH, self._list_schedules)
        router.add_post(SCHEDULES_PATH, self._create_schedule)
        router.add_patch(f"{SCHEDULES_PATH}/{{task_id}}", self._patch_schedule)
        router.add_delete(f"{SCHEDULES_PATH}/{{task_id}}", self._delete_schedule)
        router.add_post(SESSIONS_PATH, self._create_session)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}", self._get_session)
        router.add_post(f"{SESSIONS_PATH}/{{session_id}}/messages", self._post_message)
        router.add_post(f"{SESSIONS_PATH}/{{session_id}}/attachments", self._post_attachment)
        router.add_post(f"{SESSIONS_PATH}/{{session_id}}/title", self._post_title)
        router.add_post(f"{SESSIONS_PATH}/{{session_id}}/model", self._post_model)
        router.add_post(f"{SESSIONS_PATH}/{{session_id}}/permission", self._post_permission)
        router.add_post(f"{SESSIONS_PATH}/{{session_id}}/commands", self._post_command)
        router.add_post(f"{SESSIONS_PATH}/{{session_id}}/cancel", self._cancel_session)
        router.add_post(f"{SESSIONS_PATH}/{{session_id}}/resume", self._resume_session)
        router.add_delete(f"{SESSIONS_PATH}/{{session_id}}", self._delete_session)
        router.add_post(
            f"{SESSIONS_PATH}/{{session_id}}/approvals/{{tool_call_id}}",
            self._post_approval,
        )
        router.add_post(
            f"{SESSIONS_PATH}/{{session_id}}/questions/{{question_id}}",
            self._post_question,
        )
        router.add_post(
            f"{SESSIONS_PATH}/{{session_id}}/schedule-plans/{{plan_id}}",
            self._post_schedule_plan,
        )
        router.add_get(
            f"{SESSIONS_PATH}/{{session_id}}/schedule-plans/{{plan_id}}",
            self._get_schedule_plan,
        )
        router.add_patch(
            f"{SESSIONS_PATH}/{{session_id}}/schedule-plans/{{plan_id}}/rows/{{row_id}}",
            self._patch_schedule_plan_row,
        )
        router.add_post(
            f"{SESSIONS_PATH}/{{session_id}}/schedule-plans/{{plan_id}}/rows/{{row_id}}/undone",
            self._post_schedule_plan_row_undone,
        )
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/projections/{{name}}", self._get_projection)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/events", self._events)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/history/events", self._history_events)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/artifacts", self._artifact_missing)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/artifacts/", self._artifact_missing)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/artifacts/{{path:.+}}", self._get_artifact)
        router.add_route("*", f"{SCHEDULE_PREFIX}/{{tail:.*}}", self._schedule_proxy)
        if static_root is not None:
            router.add_get("/", self._static_index)
            router.add_get("/index.html", self._static_index)
            router.add_get(f"{STATIC_ASSETS_PREFIX}{{path:.+}}", self._static_asset)
            router.add_get("/favicon.svg", self._static_file)
            router.add_get("/manifest.webmanifest", self._static_file)
        self._runner: web.AppRunner | None = None

    def _authorized(self, request: web.Request) -> bool:
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return False
        presented = header[len("Bearer ") :]
        return any(hmac.compare_digest(presented, token) for token in self._tokens)

    def _source_allowed(self, request: web.Request) -> bool:
        """Host 栅栏 + Origin/Fetch Metadata；来源拒绝不建立身份。"""
        if not host_header_allowed(
            request.headers.get("Host"), bind_host=self.host, trusted=self._trusted
        ):
            return False
        if request.headers.get("Sec-Fetch-Site", "").lower() == "cross-site":
            return False
        origin = request.headers.get("Origin")
        # `Origin: null` 一律拒绝（不设 loopback 例外）。
        return origin is None or (
            origin != "null" and origin_matches_host(origin, request.headers.get("Host"))
        )

    def _is_static_path(self, path: str) -> bool:
        """与静态路由注册同源：`/assets` 与 `/assets/` 不算，`/assets/` 后至少一段才算。"""
        if self._static_root is None:
            return False
        if path in _STATIC_FILES:
            return True
        return path.startswith(STATIC_ASSETS_PREFIX) and len(path) > len(STATIC_ASSETS_PREFIX)

    def _static_exempt(self, request: web.Request) -> bool:
        return request.method in ("GET", "HEAD") and self._is_static_path(request.path)

    @web.middleware
    async def _guard(self, request: web.Request, handler: _RequestHandler) -> web.StreamResponse:
        host_header = request.headers.get("Host")
        if host_header is None:
            return _error(400, "INVALID_ARGUMENT", "缺少 Host 头")
        if not self._source_allowed(request):
            return _error(403, "FORBIDDEN", "来源不在放行名单里")
        peer = _peer(request)
        if request.method in _MUTATING_METHODS and not self._mutating.hit(peer):
            return _rate_limited(self._mutating.retry_after(peer))
        origin = request.headers.get("Origin")
        if request.method == "OPTIONS":
            response: web.StreamResponse = web.Response(status=204)
        else:
            if (
                request.path != HEALTH_PATH
                and not self._static_exempt(request)
                and not self._authorized(request)
            ):
                if not self._auth_failures.hit(peer):
                    return _rate_limited(self._auth_failures.retry_after(peer))
                return _error(401, "UNAUTHORIZED", "缺少或错误的 Bearer token")
            match = _SESSION_PATH.match(request.path)
            if match is not None and re.fullmatch(SESSION_ID_PATTERN, match.group(1)) is None:
                return _error(400, "INVALID_ARGUMENT", "session_id 只接受 32 位小写十六进制")
            try:
                response = await handler(request)
            except web.HTTPRequestEntityTooLarge:
                return _error(413, "PAYLOAD_TOO_LARGE", "请求体超过 1 MiB")
            except web.HTTPMethodNotAllowed:
                if (
                    not self._is_static_path(request.path)
                    and _ARTIFACT_PATH.fullmatch(request.path) is None
                ):
                    raise
                response = web.Response(status=405, headers={"Allow": "GET, HEAD"})
        if origin is not None and not response.prepared:
            response.headers.update(_cors_headers(origin))
        return response

    # fmt: off
    async def _schedule_proxy(self, request: web.Request) -> web.StreamResponse:
        """同源 `/schedule/*` → 日程服务 `/api/*`；透传 epoch/revision 头与 SSE 原始流。

        `enabled = false` 与地址无效共用同一个门（已裁 P-2）：`_schedule_url is None` 时按既有
        结构化错误返回。读超时取生效配置，SSE 除外——长连接不能被读超时掐断。
        """
        if self._schedule_url is None:
            return _error(400, "SCHEDULE_INVALID_ARGUMENT", "日程服务地址无效或不是 loopback")
        tail = unquote(request.match_info.get("tail", ""))
        if any(part == ".." for part in tail.split("/")) or "\\" in tail:
            return _error(400, "INVALID_ARGUMENT", "路径不能越出 /api/")
        url = f"{self._schedule_url}/api/{tail}"
        if request.query_string:
            url += f"?{request.query_string}"
        headers = {k: v for k, v in request.headers.items() if k.lower() not in _SCHEDULE_STRIP}
        headers["authorization"] = f"Bearer {local_schedule_token()}"
        headers["host"] = urlsplit(self._schedule_url).netloc
        origin, body = request.headers.get("Origin"), await request.read()
        streaming = "text/event-stream" in request.headers.get("Accept", "").lower()
        timeout = _SCHEDULE_PROXY_TIMEOUT if streaming else httpx.Timeout(
            connect=2.0, read=self._schedule_read_timeout, write=5.0, pool=2.0)
        async with httpx.AsyncClient(trust_env=False, timeout=timeout) as client:
            try:
                outgoing = client.build_request(request.method, url, headers=headers, content=body)
                upstream = await client.send(outgoing, stream=True)
            except httpx.HTTPError as exc:
                return _error(503, "SCHEDULE_UNAVAILABLE", f"日程服务不可达：{exc}")
            try:
                response = web.StreamResponse(status=upstream.status_code, headers={
                    k: v for k, v in upstream.headers.items() if k.lower() not in _SCHEDULE_STRIP})
                if origin is not None:
                    response.headers.update(_cors_headers(origin))
                await response.prepare(request)
                try:
                    async for chunk in upstream.aiter_raw():
                        await response.write(chunk)
                    await response.write_eof()
                except (ConnectionResetError, TimeoutError, httpx.HTTPError):
                    pass
                return response
            finally:
                await upstream.aclose()
    # fmt: on

    async def _health(self, request: web.Request) -> web.Response:
        return web.json_response(
            {
                "protocol": PROTOCOL_VERSION,
                "sessions": self._state.session_count(),
                "features": ["delta", "chunks", "quote"],
                "capabilities": _capabilities(self._state),
            }
        )

    def _static_response(self, rel: str) -> web.StreamResponse:
        root = self._static_root
        if root is None:
            return web.Response(status=404)
        if not rel or rel.startswith("/") or any(part == "" for part in rel.split("/")):
            return web.Response(status=404)
        try:
            target = (root / rel).resolve()
        except (OSError, ValueError):
            return web.Response(status=404)
        if not target.is_relative_to(root) or not target.is_file():
            return web.Response(status=404)
        media = _STATIC_MIME.get(target.suffix.lower())
        if media is None:
            return web.Response(status=404)
        headers = {"Content-Type": media, "X-Content-Type-Options": "nosniff"}
        if rel == STATIC_INDEX:
            headers["Cache-Control"] = "no-store"
        return web.FileResponse(target, headers=headers)

    async def _static_index(self, request: web.Request) -> web.StreamResponse:
        return self._static_response(STATIC_INDEX)

    async def _static_asset(self, request: web.Request) -> web.StreamResponse:
        return self._static_response("assets/" + request.match_info["path"])

    async def _static_file(self, request: web.Request) -> web.StreamResponse:
        return self._static_response(request.path.lstrip("/"))

    async def _artifact_missing(self, request: web.Request) -> web.Response:
        return _error(404, "ARTIFACT_NOT_FOUND", "没有工件路径")

    def _artifact_workspace(self, session_id: str) -> Path | None:
        handle = self._state.sessions.get(session_id)
        if handle is not None:
            return handle.settings.workspace
        indexed = self._state.index.get(session_id)
        if indexed is None:
            return None
        raw = indexed.get("workspace")
        if not isinstance(raw, str) or not raw:
            return None
        return Path(raw)

    async def _get_artifact(self, request: web.Request) -> web.StreamResponse:
        session_id = request.match_info["session_id"]
        workspace = self._artifact_workspace(session_id)
        if workspace is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        rel = request.match_info["path"]
        if (
            not rel
            or rel.startswith("/")
            or "\x00" in rel
            or any(part == "" for part in rel.split("/"))
        ):
            return _error(400, "INVALID_ARGUMENT", "路径不在会话工作区内")
        try:
            root = workspace.resolve()
            target = (root / rel).resolve()
        except (OSError, ValueError):
            return _error(400, "INVALID_ARGUMENT", "路径不在会话工作区内")
        if not target.is_relative_to(root):
            return _error(400, "INVALID_ARGUMENT", "路径不在会话工作区内")
        if not target.is_file():
            return _error(404, "ARTIFACT_NOT_FOUND", f"没有工件 {rel}")
        if target.is_relative_to(self._session_root):
            return _error(403, "FORBIDDEN", "会话日志不可读取")
        media = artifact_media_type(target)
        if media is None:
            return _error(415, "UNSUPPORTED_MEDIA_TYPE", f"不支持的类型：{target.suffix}")
        return web.FileResponse(
            target,
            headers={
                "Content-Type": media,
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "sandbox",
                "Cache-Control": "no-store",
            },
        )

    async def _list_sessions(self, request: web.Request) -> web.Response:
        # 三处来源：磁盘索引（已收尾）→ 活根句柄 → 活子会话；后写覆盖先写，同一 id 只一条。
        sessions = dict(self._state.index)
        sessions.update(
            {session_id: handle.view() for session_id, handle in self._state.sessions.items()}
        )
        sessions.update(
            {session_id: child.view() for session_id, child in self._state.children.items()}
        )
        return web.json_response({"sessions": list(sessions.values())})

    async def _create_session(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        bound = (
            _bind_provider(
                body, self._providers, os.environ, api_key_file=self._state.defaults.api_key_file
            )
            if isinstance(body, dict)
            else (body, os.environ)
        )
        if isinstance(bound, Failure):
            return _failure_response(bound)
        resolved_body, environ = bound
        parsed = _session_request(self._state.defaults, resolved_body)
        if isinstance(parsed, Failure):
            return _failure_response(parsed)
        fixed = self._state.fixed_workspace
        if fixed is not None and parsed.workspace != str(fixed):
            return _error(400, "INVALID_ARGUMENT", f"远程会话的工作区由启动期固定为 {fixed}")
        created = create_session(self._state, parsed, environ)
        if isinstance(created, Failure):
            return _failure_response(created)
        # 工作区走服务器 stderr（design D4）：默认模式下它是会话专属目录，宿主日志里要看得到。
        print(f"工作区 {created.settings.workspace}", file=sys.stderr)
        return web.json_response(
            {"session_id": created.log.session_id, "cursor": created.last_seq},
            status=201,
        )

    async def _get_session(self, request: web.Request) -> web.Response:
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is not None:
            return web.json_response(handle.view())
        child = self._state.children.get(session_id)
        if child is not None:
            # 运行中的子会话只在这一层可见：`/events` 仍只认活根句柄（design §7 F5/1.2）。
            return web.json_response(child.view())
        indexed = self._state.index.get(session_id)
        if indexed is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        # 子会话只登记在索引里（M12）：它是已结束的一条只读视图。
        return web.json_response(indexed)

    async def _list_commands(self, request: web.Request) -> web.Response:
        session_id = request.query.get("session_id")
        skills: tuple[Skill, ...] = ()
        if session_id is not None:
            handle = self._state.sessions.get(session_id)
            if handle is None:
                return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
            skills = visible_skills(handle)
        return web.json_response(
            {
                "commands": [
                    {"name": command.name, "description": command.description}
                    for command in command_catalog(skills)
                ]
            }
        )

    def _schedules_unavailable(self) -> web.Response:
        return _error(503, "SCHEDULES_UNAVAILABLE", "宿主没有装配定时任务调度器")

    async def _list_schedules(self, request: web.Request) -> web.Response:
        scheduler = self._state.scheduler
        if scheduler is None:
            return self._schedules_unavailable()
        return web.json_response(
            {"schedules": [task_view(scheduler, task) for task in scheduler.tasks]}
        )

    async def _create_schedule(self, request: web.Request) -> web.Response:
        scheduler = self._state.scheduler
        if scheduler is None:
            return self._schedules_unavailable()
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        if len(scheduler.tasks) >= MAX_SCHEDULES:
            return _error(400, "INVALID_ARGUMENT", f"定时任务上限是 {MAX_SCHEDULES} 条")
        task = task_from_body(self._state, os.environ, body)
        if isinstance(task, Failure):
            return _failure_response(task)
        scheduler.add(task)
        return web.json_response(task_view(scheduler, task), status=201)

    async def _patch_schedule(self, request: web.Request) -> web.Response:
        scheduler = self._state.scheduler
        if scheduler is None:
            return self._schedules_unavailable()
        task = scheduler.find(request.match_info["task_id"])
        if task is None:
            return _error(404, "SCHEDULE_NOT_FOUND", "没有这条定时任务")
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        failure = patch_task(self._state, os.environ, task, body)
        if failure is not None:
            return _failure_response(failure)
        scheduler.save()
        return web.json_response(task_view(scheduler, task))

    async def _delete_schedule(self, request: web.Request) -> web.Response:
        scheduler = self._state.scheduler
        if scheduler is None:
            return self._schedules_unavailable()
        task_id = request.match_info["task_id"]
        if not scheduler.remove(task_id):
            return _error(404, "SCHEDULE_NOT_FOUND", "没有这条定时任务")
        return web.json_response({"id": task_id})

    def _skills_workspace(self) -> Path:
        """与装配期同源：宿主默认 workspace，没有就是宿主启动目录。"""
        return Path(os.path.abspath(self._state.defaults.workspace or Path.cwd()))

    @staticmethod
    def _skill_entry(skill: Skill, toggles: SkillToggles) -> dict[str, object]:
        return {
            "name": skill.name,
            "description": skill.description,
            "source": str(skill.path),
            "layer": skill.source,
            "enabled": toggles.enabled(skill.name),
        }

    def _find_skill(self, name: str) -> Skill | None:
        discovery = discover_skills(self._skills_workspace(), os.environ)
        return next((item for item in discovery.skills if item.name == name), None)

    async def _list_skills(self, request: web.Request) -> web.Response:
        """列出发现到的技能（含禁用项，否则设置页无法再打开它们）。"""
        discovery = discover_skills(self._skills_workspace(), os.environ)
        toggles = load_skill_toggles(os.environ)
        return web.json_response(
            {"skills": [self._skill_entry(skill, toggles) for skill in discovery.skills]}
        )

    async def _get_skill(self, request: web.Request) -> web.Response:
        """一条技能的详情：来源、启用态与去掉 frontmatter 的正文。"""
        name = request.match_info["name"]
        skill = self._find_skill(name)
        if skill is None:
            return _error(404, "SKILL_NOT_FOUND", f"没有技能 {name}")
        return web.json_response(
            {
                "skill": self._skill_entry(skill, load_skill_toggles(os.environ)),
                "body": read_skill_body(skill),
            }
        )

    async def _set_skill_enabled(self, request: web.Request) -> web.Response:
        """切换一个技能的启用态：先校验名字与请求体，再原子写 `skills.json`。"""
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        if not isinstance(body, dict) or not isinstance(body.get("enabled"), bool):
            return _error(400, "INVALID_ARGUMENT", "请求体需要布尔字段 enabled")
        name = request.match_info["name"]
        skill = self._find_skill(name)
        if skill is None:
            return _error(404, "SKILL_NOT_FOUND", f"没有技能 {name}")
        toggles = load_skill_toggles(os.environ).with_enabled(name, bool(body["enabled"]))
        save_skill_toggles(toggles, os.environ)
        return web.json_response({"skill": self._skill_entry(skill, toggles)})

    def _skill_target_dir(self, name: str, layer: str) -> Path:
        """所选层里这个名字的落盘目录；`project` 锚宿主默认 workspace。"""
        if layer == "project":
            root = self._skills_workspace() / PROJECT_SKILL_DIRS[0] / "skills"
        else:
            root = home_dir(os.environ) / "skills"
        return Path(os.path.abspath(root / name))

    def _skill_copy_paths(self, name: str, workspace: Path) -> list[Path]:
        """各层（内置除外）里同名技能的落盘路径；目录式与扁平 `.md` 都算。"""
        copies: list[Path] = []
        for _rank, root, source in skill_roots(workspace, os.environ):
            if source == "bundled":
                continue
            directory = root / name
            if directory.is_dir():
                copies.append(directory)
            flat = root / f"{name}.md"
            if flat.is_file():
                copies.append(flat)
        return copies

    def _stage_skill_removals(
        self, name: str, workspace: Path, staged: list[tuple[Path, Path]]
    ) -> None:
        """把同名副本先挪进各层根下的隐藏备份目录，替换失败时能原地还原。

        备份目录只放一层容器（`<root>/.skill-import-backup-xxx/<name>/`），发现扫描
        只看根的直接子项，因此备份不会被当成同名技能把新副本遮住。
        用调用方传入的 `staged` 记账：中途失败时已挪走的副本也能被回滚。
        """
        suffix = os.urandom(3).hex()
        for candidate in self._skill_copy_paths(name, workspace):
            staging = candidate.parent / f".skill-import-backup-{suffix}"
            staging.mkdir(exist_ok=True)
            backup = staging / candidate.name
            os.replace(candidate, backup)
            staged.append((candidate, backup))

    def _restore_skill_copies(
        self,
        target: Path,
        staged: list[tuple[Path, Path]],
        temporary: Path,
        *,
        installed: bool,
    ) -> None:
        """把覆盖前挪走的副本按原位置放回；尽力而为，任何一步失败都不掩盖 500。"""
        if installed:
            # 只有新内容真的落到 target 时才删它；否则 target 还是没动过的旧副本。
            with contextlib.suppress(OSError):
                if target.exists():
                    shutil.rmtree(target)
        for original, backup in staged:
            with contextlib.suppress(OSError):
                if backup.exists():
                    os.replace(backup, original)
        for _original, backup in staged:
            with contextlib.suppress(OSError):
                backup.parent.rmdir()
        shutil.rmtree(temporary, ignore_errors=True)

    def _drop_staged_copies(self, staged: list[tuple[Path, Path]]) -> None:
        """覆盖成功的收尾：删掉备份容器。"""
        for _original, backup in staged:
            shutil.rmtree(backup.parent, ignore_errors=True)

    async def _import_skill(self, request: web.Request) -> web.Response:
        """导入一个技能包（裸字节）：按 zip 结构识别（不看扩展名），校验后落到所选层级。"""
        layer = request.headers.get("X-Skill-Layer", "user").strip() or "user"
        if layer not in {"user", "project"}:
            return _error(
                400, "INVALID_ARGUMENT", "层级只能是 user 或 project；请重新选择后再导入。"
            )
        overwrite = request.headers.get("X-Skill-Overwrite", "false").strip().lower() in {
            "true",
            "1",
        }
        payload = bytearray()
        async for chunk in request.content.iter_chunked(64 * 1024):
            payload.extend(chunk)
            if len(payload) > SKILL_IMPORT_MAX_BYTES:
                return _error(
                    413,
                    "SKILL_TOO_LARGE",
                    "技能包超过 8 MiB；请删掉不必要的大文件后重新打包。",
                )
        if not payload:
            return _error(400, "INVALID_ARGUMENT", "没有收到技能包；请重新选择文件后再导入。")
        try:
            name, files = _archive_files(bytes(payload))
        except _ImportRejected as error:
            return _error(400, "INVALID_ARGUMENT", str(error))
        skill_md = files.get(Path("SKILL.md"))
        if skill_md is None:
            return _error(400, "INVALID_ARGUMENT", missing_skill_md_issue().message)
        try:
            text = skill_md.decode("utf-8")
        except UnicodeDecodeError:
            return _error(
                400, "INVALID_ARGUMENT", "SKILL.md 不是 UTF-8 文本；请另存为 UTF-8 后重新打包。"
            )
        issues = check_skill_text(text, name)
        issues += check_meta_json(files.get(Path("_meta.json")))
        if issues:
            return _error(400, "INVALID_ARGUMENT", issues[0].message)
        resolved = name if name is not None else read_skill_name(text)
        if resolved is None:
            return _error(400, "INVALID_ARGUMENT", missing_skill_md_issue().message)
        workspace = self._skills_workspace()
        existing = self._find_skill(resolved)
        target = self._skill_target_dir(resolved, layer)
        conflicted = existing is not None or target.exists()
        if conflicted:
            if existing is not None and existing.source == "bundled":
                return _error(
                    409,
                    "SKILL_EXISTS",
                    f"「{resolved}」是内置技能，不能被覆盖；请换一个名字再导入。",
                )
            if not overwrite:
                where = _layer_label(existing.source) if existing is not None else "所选层级"
                return _error(
                    409,
                    "SKILL_EXISTS",
                    f"「{resolved}」已存在于{where}；覆盖会替换那一份，取消则保持原样。",
                )
        # 先把新内容完整写进临时目录：写失败时旧副本一个都还没动。
        temporary = target.with_name(f"{resolved}.tmp-{os.urandom(3).hex()}")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            for relative, data in files.items():
                destination = temporary / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
        except OSError:
            shutil.rmtree(temporary, ignore_errors=True)
            return _error(500, "INTERNAL", "技能包写入失败；已有技能保持不变。")
        staged: list[tuple[Path, Path]] = []
        try:
            if conflicted and overwrite:
                self._stage_skill_removals(resolved, workspace, staged)
            os.replace(temporary, target)
        except OSError:
            self._restore_skill_copies(target, staged, temporary, installed=False)
            return _error(500, "INTERNAL", "技能包写入失败；已恢复原有技能。")
        skill = self._find_skill(resolved)
        if skill is None or Path(os.path.abspath(skill.path)) != target / "SKILL.md":
            # 写进去但发现不到（例如包内 SKILL.md 与目录名不一致），恢复原状不留半成品。
            self._restore_skill_copies(target, staged, temporary, installed=True)
            return _error(
                400,
                "INVALID_ARGUMENT",
                "技能包写入后发现不到这个技能；已恢复原有技能，请确认 name 与目录名一致。",
            )
        self._drop_staged_copies(staged)
        return web.json_response(
            {"skill": self._skill_entry(skill, load_skill_toggles(os.environ))}, status=201
        )

    def _provider_response(
        self, record: ProviderRecord, default_id: str | None, status: int = 200
    ) -> web.Response:
        return web.json_response(
            {
                "provider": record.public(
                    default=record.id == default_id,
                    has_token=self._providers.has_token(record),
                ),
                "default_provider_id": default_id,
            },
            status=status,
        )

    async def _list_model_efforts(self, request: web.Request) -> web.Response:
        """思考强度的只读目录：provider 级兜底 + 已实测的模型级覆盖。"""
        return web.json_response(effort_catalog())

    async def _list_providers(self, request: web.Request) -> web.Response:
        records, default_id = self._providers.load()
        return web.json_response(
            {
                "providers": [
                    record.public(
                        default=record.id == default_id,
                        has_token=self._providers.has_token(record),
                    )
                    for record in records
                ],
                "default_provider_id": default_id,
            }
        )

    async def _save_provider(self, request: web.Request) -> web.Response:
        """保存或替换一条 provider；token 写进受管凭据文件，记录里只留变量名。"""
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        records, default_id = self._providers.load()
        built = build_record(body, records, has_credential=self._providers.has_credential)
        if isinstance(built, Failure):
            return _failure_response(built)
        previous = find(records, built.id)
        stored = replace(built, token="")
        updated = replace_record(records, stored)
        # 第一条即默认：还没有默认时，新存的这条成为默认。
        next_default = default_id if find(updated, default_id or "") is not None else stored.id
        failure = self._providers.persist(
            updated, next_default, secret=built.token, secret_name=built.api_key_env
        )
        if failure is not None:
            return _error(500, failure.code, failure.detail)
        # 换了预设（密钥名跟着换）时，旧键若不再被任何记录引用就不能留在磁盘上。
        if (
            previous is not None
            and previous.api_key_env != stored.api_key_env
            and not any(item.api_key_env == previous.api_key_env for item in updated)
        ):
            orphan = self._providers.credentials.delete(previous.api_key_env)
            if orphan is not None:
                return _error(500, orphan.code, orphan.detail)
        created = (
            not isinstance(body, dict) or not isinstance(body.get("id"), str) or body["id"] == ""
        )
        return self._provider_response(stored, next_default, 201 if created else 200)

    async def _delete_provider(self, request: web.Request) -> web.Response:
        """删除一条 provider：记录消失；同一密钥名不再被别的记录引用时一并删凭据。"""
        provider_id = request.match_info["provider_id"]
        records, default_id = self._providers.load()
        removed = find(records, provider_id)
        if removed is None:
            return _error(404, "PROVIDER_NOT_FOUND", f"没有 provider {provider_id}")
        next_default = None if default_id == provider_id else default_id
        remaining = remove_record(records, provider_id)
        # 两条记录共享同一个密钥名时不能连带删掉另一条还在用的凭据。
        if not any(item.api_key_env == removed.api_key_env for item in remaining):
            failure = self._providers.credentials.delete(removed.api_key_env)
            if failure is not None:
                return _error(500, failure.code, failure.detail)
        self._providers.write(remaining, next_default)
        return web.json_response({"deleted": provider_id, "default_provider_id": next_default})

    async def _provider_models(self, request: web.Request) -> web.Response:
        """用宿主存的 token 拉 `/models`；拉不到回落静态列表（200，不阻断保存）。"""
        provider_id = request.match_info["provider_id"]
        records, default_id = self._providers.load()
        record = find(records, provider_id)
        if record is None:
            return _error(404, "PROVIDER_NOT_FOUND", f"没有 provider {provider_id}")
        fetched = await fetch_models(
            base_url=record.base_url,
            api_key=self._providers.credential_value(record) or LOCAL_TOKEN_PLACEHOLDER,
            proxy=record.proxy or None,
        )
        if isinstance(fetched, ModelListFailure):
            models = list(static_models(record))
            source = "static"
            detail: str | None = f"{fetched.detail}，已回落静态列表"
        else:
            models = list(fetched.models)
            source = "remote"
            detail = None
        if len(models) > 0 and record.model not in models:
            # 端点没有当前这一条时，用列表第一条做默认（人随后可以在设置里改）。
            record = replace(record, model=models[0])
            self._providers.write(replace_record(records, record), default_id)
        return web.json_response(
            {
                "provider": record.public(
                    default=record.id == default_id,
                    has_token=self._providers.has_token(record),
                ),
                "models": models,
                "source": source,
                "detail": detail,
            }
        )

    async def _set_provider_default(self, request: web.Request) -> web.Response:
        """设为默认；带 `model` 时同时换这个 provider 的默认模型。"""
        provider_id = request.match_info["provider_id"]
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        if not isinstance(body, dict):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        records, _ = self._providers.load()
        record = find(records, provider_id)
        if record is None:
            return _error(404, "PROVIDER_NOT_FOUND", f"没有 provider {provider_id}")
        model = body.get("model")
        if model is not None:
            if not isinstance(model, str) or model.strip() == "":
                return _error(400, "INVALID_ARGUMENT", "model 必须是非空字符串")
            record = replace(record, model=model.strip())
        self._providers.write(replace_record(records, record), record.id)
        return self._provider_response(record, record.id)

    async def _post_command(self, request: web.Request) -> web.Response:
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        name = body.get("name") if isinstance(body, dict) else None
        arguments = body.get("arguments", "") if isinstance(body, dict) else ""
        if not isinstance(name, str) or not isinstance(arguments, str):
            return _error(400, "INVALID_ARGUMENT", "name 与 arguments 必须是字符串")
        skill = direct_skill(name, visible_skills(handle))
        if skill is not None:
            accepted = expand_skill_command(handle, skill, arguments)
            if isinstance(accepted, Failure):
                return _failure_response(accepted)
            return web.json_response(
                {
                    "queued": accepted.queued,
                    "turn_id": accepted.turn_id,
                    "cursor": handle.last_seq,
                },
                status=202,
            )
        response = run_command(handle, name, arguments)
        if isinstance(response, Failure):
            return _failure_response(response)
        return web.json_response(
            {"ok": response.ok, "output": response.text, "cursor": response.cursor}
        )

    async def _post_attachment(self, request: web.Request) -> web.Response:
        """裸字节上传：内容寻址落存储，只回元数据；不写日志、不触发模型调用。"""
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None or handle.status == SESSION_ENDED:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        name = attachment_store.clean_name(request.headers.get("X-Attachment-Name"))
        if name is None:
            return _error(400, "INVALID_ARGUMENT", "X-Attachment-Name 缺失或清洗后为空")
        data = bytearray()
        async for chunk in request.content.iter_chunked(64 * 1024):
            data.extend(chunk)
            if len(data) > attachment_store.MAX_ATTACHMENT_BYTES:
                # 还没落盘就判超限：存储里不会留下任何半截文件。
                return _error(
                    413,
                    "ATTACHMENT_TOO_LARGE",
                    f"附件超过 {attachment_store.MAX_ATTACHMENT_BYTES} 字节",
                )
        mime = attachment_store.sniff_mime(bytes(data))
        if mime is None:
            return _error(
                415,
                "ATTACHMENT_TYPE_UNSUPPORTED",
                "只接受 png / jpeg / gif / webp 图片或 UTF-8 纯文本",
            )
        stored = self._state.attachments.save(bytes(data), name=name, mime=mime)
        handle.attachments[stored.id] = stored
        return web.json_response(stored.payload(), status=201)

    async def _post_message(self, request: web.Request) -> web.Response:
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None:
            child = self._state.children.get(session_id)
            if child is None:
                # 已结束的成员还没续聊：Lead 不在世时消息面与会话面同一条只读口径，
                # 其余情形仍是「先 resume 再发」（既有 404，S3-C1）。
                if _member_read_only(self._state, session_id):
                    return _error(409, "SESSION_READ_ONLY", LEAD_UNAVAILABLE)
                return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
            if child.name is None:
                return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
            return await self._post_member_message(request, session_id, child)
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        content = body.get("content", "") if isinstance(body, dict) else None
        if not isinstance(content, str):
            return _error(400, "INVALID_ARGUMENT", "content 必须是非空字符串")
        quote = None
        if isinstance(body, dict) and "quote_seq" in body:
            # 引用只认服务端快照：客户端只给 `quote_seq`，正文由日志固化（卡 5 / S3-D）。
            quote_seq = body.get("quote_seq")
            if isinstance(quote_seq, bool) or not isinstance(quote_seq, int) or quote_seq < 0:
                return _error(400, "INVALID_ARGUMENT", "quote_seq 必须是非负整数")
            resolved = resolve_quote(handle.log, quote_seq)
            if isinstance(resolved, Failure):
                return _failure_response(resolved)
            quote = resolved
        raw_attachments = body.get("attachments", []) if isinstance(body, dict) else None
        if not isinstance(raw_attachments, list) or not all(
            isinstance(item, str) for item in raw_attachments
        ):
            return _error(400, "INVALID_ARGUMENT", "attachments 必须是字符串数组")
        if len(raw_attachments) > attachment_store.MAX_MESSAGE_ATTACHMENTS:
            return _error(
                400,
                "INVALID_ARGUMENT",
                f"一条消息最多 {attachment_store.MAX_MESSAGE_ATTACHMENTS} 个附件",
            )
        if not content.strip() and not raw_attachments:
            return _error(400, "INVALID_ARGUMENT", "content 必须是非空字符串")
        refs = []
        for attachment_id in raw_attachments:
            stored = (
                handle.attachments.get(attachment_id)
                if attachment_store.ATTACHMENT_ID.fullmatch(attachment_id) is not None
                else None
            )
            if stored is None:
                # 未知、别处会话的与格式不合法一律同一个 400：整体拒绝，不落半条消息。
                return _error(
                    400,
                    "INVALID_ARGUMENT",
                    f"附件 {attachment_id} 不是本会话上传过的 id",
                )
            refs.append(stored)
        accepted = submit_message(handle, content, quote=quote, attachments=tuple(refs))
        if isinstance(accepted, Failure):
            if accepted.code == "SESSION_BUSY":
                # 消息队列满：spec 的 `/messages` 场景写死 429（DELETE 段中才是 409）。
                return _error(429, "SESSION_BUSY", accepted.detail)
            return _error(404, "SESSION_NOT_FOUND", accepted.detail)
        return web.json_response(
            {
                "turn_id": accepted.turn_id,
                "cursor": handle.last_seq,
                "queued": accepted.queued,
            },
            status=202,
        )

    async def _post_member_message(
        self, request: web.Request, session_id: str, child: ChildEntry
    ) -> web.Response:
        """运行中的成员：正文进它的收件箱，等它本轮收尾后在轮边界按序注入。

        不 mid-turn 打断：模型请求与工具调用不可取消、不可插队；忙时 `queued=true`，停在
        轮边界时 `queued=false`（下一个轮询间隔内自取）。

        续聊成员（S3-C1）停在 idle 时没有 `run_session_env` 的循环在等它：入队之后由
        `start_member_drive` 起后台驱动，消息由驱动在轮边界取走并开新轮。
        """
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        content = body.get("content") if isinstance(body, dict) else None
        if not isinstance(content, str) or not content.strip():
            return _error(400, "INVALID_ARGUMENT", "content 必须是非空字符串")
        if isinstance(body, dict) and "quote_seq" in body:
            # 引用 v1 只做 Lead 会话内（卡 5 的非目标）：成员会话显式拒绝，不静默丢掉。
            return _error(400, "INVALID_ARGUMENT", "成员会话不支持引用")
        driving = child.task is not None and not child.task.done()
        delivered = deliver_human_message(self._state, session_id, content)
        if delivered.outcome == TEAM_QUEUE_FULL:
            return _error(429, "TEAM_QUEUE_FULL", delivered.content)
        if delivered.outcome != "OK":
            return _error(404, "SESSION_NOT_FOUND", delivered.content)
        if not driving:
            start_member_drive(self._state, session_id)
        queued = driving or bool((delivered.meta or {}).get("queued"))
        return web.json_response(
            {"turn_id": None, "cursor": child.log.last_seq, "queued": queued},
            status=202,
        )

    async def _post_title(self, request: web.Request) -> web.Response:
        """按需生成会话标题：等待模型总结（首条消息另发一次请求）；失败回落派生标题。"""
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        await request_title(handle)
        return web.json_response(
            {"title": handle.view()["title"], "generated": handle.title_generated}
        )

    async def _post_model(self, request: web.Request) -> web.Response:
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None or handle.status == SESSION_ENDED:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        if not isinstance(body, dict):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        resolved = _switch_request(handle, body, self._providers)
        if isinstance(resolved, Failure):
            return _failure_response(resolved)
        resolved_body, environ = resolved
        selected = select_model(self._state, handle, resolved_body, environ)
        if isinstance(selected, Failure):
            return _failure_response(selected)
        return web.json_response(
            {
                "selection": {
                    "provider": selected.provider,
                    "model": selected.model,
                    "base_url": selected.base_url,
                    "api_key_env": selected.api_key_env,
                    "window": selected.window,
                    "reserve": selected.reserve,
                    "vision": selected.vision,
                    "reasoning_effort": selected.reasoning_effort,
                },
                # 显式降级：请求的档位不被这个模型支持时，生效值在上面，原值在这里。
                "degraded": None
                if selected.degraded_from is None
                else {
                    "requested": selected.degraded_from,
                    "applied": selected.reasoning_effort,
                },
                "applies": "next_turn",
                "cursor": handle.last_seq,
            }
        )

    async def _post_permission(self, request: web.Request) -> web.Response:
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None or handle.status == SESSION_ENDED:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        if not isinstance(body, dict):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        selected = select_permission(self._state, handle, body)
        if isinstance(selected, Failure):
            return _failure_response(selected)
        return web.json_response(
            {
                "permission": {"sandbox": selected.sandbox, "approval": selected.approval},
                "applies": "next_turn",
                "cursor": handle.last_seq,
            }
        )

    async def _cancel_session(self, request: web.Request) -> web.Response:
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is not None:
            # 根会话口径一字不改：running 202、空闲 200（C-02 只多一条子会话分支）。
            if cancel_session(handle):
                return web.json_response({"cancelled": True}, status=202)
            return web.json_response({"cancelled": False}, status=200)
        # 运行中的子会话：只置位它自己的取消事件，立即接受、不等它静止（C-02 design §3）。
        if cancel_child(self._state, session_id):
            return web.json_response({"cancelled": True}, status=202)
        indexed = self._state.index.get(session_id)
        if indexed is not None and indexed.get("parent_session_id"):
            # 读面认得这条已收尾的子会话（`GET` 是 200），取消面就不该说「不存在」。
            return web.json_response({"cancelled": False}, status=200)
        return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")

    async def _resume_session(self, request: web.Request) -> web.Response:
        session_id = request.match_info["session_id"]
        resumed = resume_session(self._state, session_id, os.environ)
        if isinstance(resumed, Failure):
            return _failure_response(resumed)
        return web.json_response(resumed.view(), status=200)

    async def _delete_session(self, request: web.Request) -> web.Response:
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        failure = close_session(handle)
        if failure is not None:
            return _failure_response(failure)
        # 根会话收尾连带它的 roster（C-10）：成员全部取消并等收尾后才回 200。
        await stop_members(self._state, root_session_id=session_id)
        return web.json_response(handle.view(), status=200)

    async def _post_approval(self, request: web.Request) -> web.Response:
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        # 应答面 = 根会话 + 运行中成员（S3-A）；两者都没有就是没有这个会话。
        if handle is None and session_id not in self._state.children:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        decision = body.get("decision") if isinstance(body, dict) else None
        if decision not in {"approve", "deny"}:
            return _error(400, "INVALID_ARGUMENT", 'decision 只接受 "approve" 或 "deny"')
        tool_call_id = request.match_info["tool_call_id"]
        resolved = (
            resolve_approval(handle, tool_call_id, approve=decision == "approve")
            if handle is not None
            else resolve_member_approval(
                self._state, session_id, tool_call_id, approve=decision == "approve"
            )
        )
        if not resolved:
            return _error(404, "SESSION_NOT_FOUND", f"没有待决的审批：{tool_call_id}")
        return web.json_response({"resolved": True}, status=200)

    async def _get_projection(self, request: web.Request) -> web.Response:
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        records = read_events(handle.log.path)
        if isinstance(records, LogReadFailure):
            return _error(500, "INTERNAL", records.detail)
        name = request.match_info["name"]
        try:
            value = project(records, name)
        except KeyError:
            return _error(404, "SESSION_NOT_FOUND", f"没有投影：{name}")
        return web.json_response(value, status=200)

    async def _post_question(self, request: web.Request) -> web.Response:
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        answer = body.get("answer") if isinstance(body, dict) else None
        if not isinstance(answer, str) or not answer.strip():
            return _error(400, "INVALID_ARGUMENT", "answer 必须是非空字符串")
        question_id = request.match_info["question_id"]
        if not resolve_question(handle, question_id, answer=answer):
            return _error(404, "SESSION_NOT_FOUND", f"没有待决的问题：{question_id}")
        return web.json_response({"resolved": True}, status=200)

    async def _post_schedule_plan(self, request: web.Request) -> web.Response:
        """确认卡应答：`POST /sessions/{id}/schedule-plans/{plan_id}`（与 questions 同形）。"""
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        if not isinstance(body, dict):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        plan_id = request.match_info["plan_id"]
        plan = PLAN_STORE.get(plan_id)
        if plan is None or plan.session_id != session_id:
            return _error(404, "PLAN_NOT_FOUND", f"没有这个计划：{plan_id}")
        if plan.status == "expired":
            return _error(410, "PLAN_EXPIRED", "计划已过期，只能重新生成")
        if plan.status != "plan":
            return _error(404, "PLAN_ALREADY_ANSWERED", f"计划已应答：{plan_id}")
        rows_raw = body.get("rows", [])
        if not isinstance(rows_raw, list):
            return _error(400, "INVALID_ARGUMENT", "rows 必须是数组")
        rows = [
            {
                "row_id": str(item.get("row_id")),
                "adopt": bool(item.get("adopt")),
                "to_inbox": bool(item.get("to_inbox")),
            }
            for item in rows_raw
            if isinstance(item, dict) and isinstance(item.get("row_id"), str)
        ]
        reject_all = bool(body.get("reject_all"))
        raw_opinion = body.get("opinion")
        opinion = raw_opinion if isinstance(raw_opinion, str) else ""
        status, _ = PLAN_STORE.answer(plan_id, rows=rows, reject_all=reject_all, opinion=opinion)
        if status == "expired":
            return _error(410, "PLAN_EXPIRED", "计划已过期，只能重新生成")
        if status != "ok":
            return _error(404, "PLAN_NOT_FOUND", f"没有待答的计划：{plan_id}")
        payload = json.dumps(
            {"rows": [] if reject_all else rows, "reject_all": reject_all, "opinion": opinion}
        )
        if not resolve_plan_answer(handle, plan_id, answer=payload):
            return _error(404, "PLAN_NOT_FOUND", f"没有待答的计划：{plan_id}")
        return web.json_response({"resolved": True}, status=202)

    async def _get_schedule_plan(self, request: web.Request) -> web.Response:
        """计划卡重放：从进程内存按 `plan_id` 取回正文（不落盘、不进事件日志）。"""
        session_id = request.match_info["session_id"]
        plan_id = request.match_info["plan_id"]
        plan = PLAN_STORE.get(plan_id)
        if plan is None or plan.session_id != session_id:
            return _error(404, "PLAN_NOT_FOUND", f"没有这个计划：{plan_id}")
        return web.json_response(
            {
                "plan_id": plan.plan_id,
                "status": PLAN_STORE.view_status(plan),
                "rejected": plan.rejected,
                "round": plan.round,
                "expires_at": datetime.fromtimestamp(plan.expires_at, UTC).isoformat(),
                "rows": [
                    {
                        "row_id": r.get("row_id"),
                        "op": r.get("op"),
                        "target_id": r.get("target_id"),
                        "display": r.get("display"),
                        "write": r.get("write"),
                        "result": PLAN_STORE.result_of(plan_id, str(r.get("row_id"))),
                    }
                    for r in plan.rows
                ],
            },
            status=200,
        )

    async def _post_schedule_plan_row_undone(self, request: web.Request) -> web.Response:
        """单行撤销完成后置「已撤销」（内存）：再次点撤销不再做重复补偿。"""
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        plan_id = request.match_info["plan_id"]
        plan = PLAN_STORE.get(plan_id)
        if plan is None or plan.session_id != session_id:
            return _error(404, "PLAN_NOT_FOUND", f"没有这个计划：{plan_id}")
        changed = PLAN_STORE.mark_undone(plan_id, request.match_info["row_id"])
        if not changed:
            return _error(409, "PLAN_ROW_NOT_UNDOABLE", "这一行不能撤销（未写入或已撤销）")
        return web.json_response({"undone": True}, status=200)

    async def _patch_schedule_plan_row(self, request: web.Request) -> web.Response:
        """计划态「调整时间」：改**计划行**（不写盘）；该行凭证作废（需重新勾选）。"""
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        patch = {
            k: v
            for k, v in (body if isinstance(body, dict) else {}).items()
            if isinstance(v, (str, int))
        }
        status, _ = PLAN_STORE.adjust_row(
            request.match_info["plan_id"],
            request.match_info["row_id"],
            session_id=session_id,
            patch=patch,
        )
        if status == "not_found":
            return _error(404, "PLAN_NOT_FOUND", "没有这个计划或行")
        if status == "expired":
            return _error(410, "PLAN_EXPIRED", "计划已过期，只能重新生成")
        if status == "answered":
            return _error(409, "PLAN_ALREADY_ANSWERED", "计划已应答，不能再改计划行")
        if status == "invalid":
            return _error(400, "INVALID_ARGUMENT", "只能调整计划行的时间/时长")
        return web.json_response({"adjusted": True}, status=200)

    def _acquire_stream(self, session_id: str) -> bool:
        """全局与每会话的 SSE 连接上限同档；读类与订阅类共用这一份计数。"""
        if (
            self._active_streams >= MAX_STREAMS
            or self._session_streams.get(session_id, 0) >= MAX_SESSION_STREAMS
        ):
            return False
        self._active_streams += 1
        self._session_streams[session_id] = self._session_streams.get(session_id, 0) + 1
        return True

    def _release_stream(self, session_id: str) -> None:
        self._active_streams -= 1
        remaining = self._session_streams.get(session_id, 1) - 1
        if remaining <= 0:
            self._session_streams.pop(session_id, None)
        else:
            self._session_streams[session_id] = remaining

    async def _history_events(self, request: web.Request) -> web.StreamResponse:
        """只读回放：按游标送完请求时刻的 durable 记录，再发 `stream/end(history_complete)`。

        读面与订阅面分离：不注册句柄、不订阅 observer、不跟随后续追加。`?path=` /
        `?log=` 等查询串与请求体一律忽略——这里没有按路径读文件的入口。
        """
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is not None:
            path = handle.log.path
        else:
            if session_id not in self._state.index:
                return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
            path = self._session_root / f"{session_id}.jsonl"
        cursor = _history_cursor(request)
        if cursor is None:
            return _error(400, "INVALID_ARGUMENT", "游标必须是非负整数")
        if not self._acquire_stream(session_id):
            return _error(429, "TOO_MANY_STREAMS", "事件流连接数超过上限")
        try:
            response = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
            origin = request.headers.get("Origin")
            if origin is not None:
                response.headers.update(_cors_headers(origin))
            await response.prepare(request)
            records = read_events(path)
            if isinstance(records, LogReadFailure):
                await _write_frame(
                    response, stream_end_frame({"reason": "error", "code": "LOG_UNREADABLE"})
                )
                return response
            after = cursor
            try:
                for record in records:
                    if record.seq <= after:
                        continue
                    await _write_frame(response, sse_frame(record))
                    after = record.seq
                await _write_frame(response, stream_end_frame({"reason": "history_complete"}))
            except (ConnectionResetError, TimeoutError):
                return response
            return response
        finally:
            self._release_stream(session_id)

    async def _events(self, request: web.Request) -> web.StreamResponse:
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        child = self._state.children.get(session_id) if handle is None else None
        if handle is None and child is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        cursor = _cursor(request)
        if cursor is None:
            return _error(400, "INVALID_ARGUMENT", "游标必须是非负整数")
        if child is not None:
            return await self._child_events(request, child, cursor)
        assert handle is not None
        if not self._acquire_stream(session_id):
            return _error(429, "TOO_MANY_STREAMS", "事件流连接数超过上限")
        events: asyncio.Queue[Any] | None = None
        pump: StreamPump | None = None
        try:
            snapshot = request.query.get("snapshot") == "1"
            response = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
            origin = request.headers.get("Origin")
            if origin is not None:
                # 中间件在 handler 返回之后才加头，而这里已经 prepare 并发流了；SSE 的 CORS
                # 头必须在 prepare 之前就位，否则浏览器读不到。
                response.headers.update(_cors_headers(origin))
            after = cursor
            if snapshot:
                records = read_events(handle.log.path)
                if isinstance(records, LogReadFailure):
                    # 与裸 `/events` 同一收口语义：先建 SSE 再发终止帧，不把读失败伪装成 500。
                    await response.prepare(request)
                    await _write_frame(
                        response, stream_end_frame({"reason": "error", "code": "LOG_UNREADABLE"})
                    )
                    return response
                last_seq = records[-1].seq if records else -1
                context = fold(records)
                await response.prepare(request)
                await _write_frame(
                    response,
                    _snapshot_frame(
                        {
                            "session_id": session_id,
                            "status": handle.status,
                            "last_seq": last_seq,
                            "messages": [
                                message.model_dump(mode="json") for message in context.messages
                            ],
                        }
                    ),
                )
                after = last_seq
            else:
                await response.prepare(request)
            events = handle.subscribe_events()
            pump = StreamPump(handle.stream)
            backlog = read_events(handle.log.path)
            if isinstance(backlog, LogReadFailure):
                await _write_frame(
                    response, stream_end_frame({"reason": "error", "code": "LOG_UNREADABLE"})
                )
                return response
            todos_unit = UNITS["todos"]
            todo_state = todos_unit.init()
            for prior in backlog:
                if prior.seq <= after:
                    todo_state = todos_unit.apply(todo_state, prior)
            for record in backlog:
                if record.seq > after:
                    await _write_frame(response, sse_frame(record))
                    after = record.seq
                    if record.type == "model/request":
                        pump.begin_step(str(record.payload.get("step_id", "")))
                    if record.type == "todo/updated" or (
                        record.type == "turn/start" and todo_state
                    ):
                        todo_state = todos_unit.apply(todo_state, record)
                        await _write_frame(
                            response,
                            _projection_frame(
                                {
                                    "name": "todos",
                                    "state_version": todos_unit.state_version,
                                    "value": todos_unit.view(todo_state),
                                }
                            ),
                        )
            loop = asyncio.get_running_loop()
            last_write = loop.time()

            async def send(data: bytes) -> None:
                nonlocal last_write
                await _write_frame(response, data)
                last_write = loop.time()

            while True:
                transport = request.transport
                if transport is None or transport.is_closing():
                    return response
                if events in handle.slow_consumers:
                    with contextlib.suppress(TimeoutError, ConnectionResetError):
                        await asyncio.wait_for(
                            response.write(stream_end_frame({"reason": "slow_consumer"})), 1.0
                        )
                    return response
                try:
                    while not events.empty():
                        if events in handle.slow_consumers:
                            # 积压已超限：不再追发存量，尽快把终止帧送出去。
                            with contextlib.suppress(TimeoutError, ConnectionResetError):
                                await asyncio.wait_for(
                                    response.write(stream_end_frame({"reason": "slow_consumer"})),
                                    1.0,
                                )
                            return response
                        record = events.get_nowait()
                        if record.seq <= after:
                            continue
                        # 写 durable 记录之前先冲掉已排队的 chunk：工具片段与 block-end
                        # 必须出现在最终 `model/response` 之前（session-stream design D3）。
                        for frame in pump.drain_chunks():
                            await send(frame)
                        await send(sse_frame(record))
                        after = record.seq
                        if record.type == "model/request":
                            pump.begin_step(str(record.payload.get("step_id", "")))
                        if record.type == "todo/updated" or (
                            record.type == "turn/start" and todo_state
                        ):
                            todo_state = todos_unit.apply(todo_state, record)
                            await send(
                                _projection_frame(
                                    {
                                        "name": "todos",
                                        "state_version": todos_unit.state_version,
                                        "value": todos_unit.view(todo_state),
                                    }
                                )
                            )
                    for frame in pump.drain_chunks():
                        await send(frame)
                    if loop.time() - last_write >= HEARTBEAT_SECONDS:
                        await send(HEARTBEAT_FRAME)
                    if handle.stream_ended:
                        await send(stream_end_frame({"reason": "session_ended"}))
                        await response.write_eof()
                        return response
                except (ConnectionResetError, TimeoutError):
                    return response
                await asyncio.sleep(EVENTS_POLL_SECONDS)
        finally:
            if events is not None:
                handle.unsubscribe_events(events)
            if pump is not None:
                pump.close()
            self._release_stream(session_id)

    async def _child_events(
        self, request: web.Request, child: ChildEntry, cursor: int
    ) -> web.StreamResponse:
        """运行中子会话的只读 durable 直播（design §3）。

        帧集只有子日志里的 durable 记录：子会话不装 `SessionStream`，所以没有
        `model/delta` / `assistant/chunk`；查询不追加记录、不激活子会话。
        子会话收尾后先冲完队列里的记录，再发 `stream/end{session_ended}` 并结束响应，
        此后同 id 的 `/events` 回落 404（客户端改用 `/history/events`）；`turns` 由
        `ChildEntry.live_turns()` 现算，与收尾登记同一算法。
        """
        session_id = child.log.session_id
        if not self._acquire_stream(session_id):
            return _error(429, "TOO_MANY_STREAMS", "事件流连接数超过上限")
        events: asyncio.Queue[Any] = asyncio.Queue()
        unsubscribe = child.log.subscribe(events.put_nowait)
        try:
            snapshot = request.query.get("snapshot") == "1"
            response = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
            origin = request.headers.get("Origin")
            if origin is not None:
                response.headers.update(_cors_headers(origin))
            after = cursor
            if snapshot:
                records = read_events(child.log.path)
                if isinstance(records, LogReadFailure):
                    # 子会话与根会话同口径：坏日志是 SSE 终止帧，不是 500。
                    await response.prepare(request)
                    await _write_frame(
                        response, stream_end_frame({"reason": "error", "code": "LOG_UNREADABLE"})
                    )
                    return response
                last_seq = records[-1].seq if records else -1
                context = fold(records)
                await response.prepare(request)
                await _write_frame(
                    response,
                    _snapshot_frame(
                        {
                            "session_id": session_id,
                            "status": SESSION_RUNNING,
                            "last_seq": last_seq,
                            "messages": [
                                message.model_dump(mode="json") for message in context.messages
                            ],
                        }
                    ),
                )
                after = last_seq
            else:
                await response.prepare(request)
            backlog = read_events(child.log.path)
            if isinstance(backlog, LogReadFailure):
                await _write_frame(
                    response, stream_end_frame({"reason": "error", "code": "LOG_UNREADABLE"})
                )
                return response
            for record in backlog:
                if record.seq > after:
                    await _write_frame(response, sse_frame(record))
                    after = record.seq
            loop = asyncio.get_running_loop()
            last_write = loop.time()
            while True:
                transport = request.transport
                if transport is None or transport.is_closing():
                    return response
                try:
                    while not events.empty():
                        record = events.get_nowait()
                        if record.seq <= after:
                            continue
                        await _write_frame(response, sse_frame(record))
                        after = record.seq
                        last_write = loop.time()
                    if loop.time() - last_write >= HEARTBEAT_SECONDS:
                        await _write_frame(response, HEARTBEAT_FRAME)
                        last_write = loop.time()
                    if session_id not in self._state.children:
                        # 收尾即收口（design §3 第 5 步）：先冲完队列里的记录再发终止帧，
                        # 之后同 id 的 `/events` 回落 404，客户端改用 `/history/events`。
                        await _write_frame(response, stream_end_frame({"reason": "session_ended"}))
                        return response
                except (ConnectionResetError, TimeoutError):
                    return response
                await asyncio.sleep(EVENTS_POLL_SECONDS)
        finally:
            unsubscribe()
            self._release_stream(session_id)

    async def bind(self) -> str | None:
        """绑定并开始接收连接；失败返回 detail（调用方映射成退出码 2）。

        绑定失败不建日志、不发模型请求：它发生在任何 `POST /sessions` 之前。
        """
        runner = web.AppRunner(self._application)
        try:
            await runner.setup()
            await web.TCPSite(runner, self.host, self.port, ssl_context=self._ssl_context).start()
        except OSError as error:
            await runner.cleanup()
            return str(error)
        self._runner = runner
        return None

    async def close(self) -> None:
        if self._runner is not None:
            await self._runner.cleanup()
            self._runner = None


def _session_request(defaults: AssemblyRequest, body: object) -> AssemblyRequest | Failure:
    """请求体覆盖服务器默认设置；不认识的键与错类型都是 INVALID_ARGUMENT 的 detail。"""

    def bad(detail: str) -> Failure:
        return Failure("INVALID_ARGUMENT", detail, EXIT_INVALID_ARGUMENT)

    if not isinstance(body, dict):
        return bad("请求体必须是 JSON 对象")
    unknown = set(body) - _SESSION_FIELDS
    if unknown:
        return bad(f"请求体里有不认识的设置：{' / '.join(sorted(str(key) for key in unknown))}")
    for key, value in body.items():
        if key in _SESSION_STRING_FIELDS and not isinstance(value, str):
            return bad(f"设置 {key} 必须是字符串")
        if key in _SESSION_INT_FIELDS and (not isinstance(value, int) or isinstance(value, bool)):
            return bad(f"设置 {key} 必须是整数")
        if key in _SESSION_BOOL_FIELDS and not isinstance(value, bool):
            return bad(f"设置 {key} 必须是布尔值")
    return replace(defaults, **body)


def _record_binding(
    record: ProviderRecord,
    environ: Mapping[str, str],
    *,
    api_key_file: str | None = None,
) -> tuple[str, Mapping[str, str]] | Failure:
    """一条 provider 记录 → `(api_key_env, 装配环境)` 或凭据失败。

    v2 记录把变量名交给装配层自己按三层解析，密钥不进进程环境；只有 v1 未迁移的记录
    还带着内联 token，维持 `TOKEN_ENV_NAME` 的进程内口径。自定义端点没有密钥时用占位值：
    适配器要求密钥非空，端点自己不看它；预设缺密钥不兜底，让装配层报缺密钥。
    """
    if record.token != "":
        # v1 未迁移的记录：沿用进程内口径（一批发 token 副本），行为与加这个能力之前一致。
        return TOKEN_ENV_NAME, {**environ, TOKEN_ENV_NAME: record.token}
    current = Credentials(
        environ=environ, api_key_file=api_key_file, keychain=detect_keychain()
    ).resolve(record.api_key_env)
    if isinstance(current, CredentialFailure):
        # 凭据文件坏了/权限过宽：建会话当场 500，不拿占位值掩盖。
        return Failure(current.code, current.detail, EXIT_INVALID_ARGUMENT)
    if isinstance(current, str):
        # v2 记录：装配层按记录里的变量名自己解析，密钥不进进程环境。
        return record.api_key_env, environ
    if record.mode == "custom":
        # 自定义本地端点（ollama / llama.cpp 一类）本来就没有密钥：占位值只满足适配器的
        # 形状要求，端点自己不看它（回归：v2 曾把这条兜底丢掉，建会话直接报缺密钥）。
        return TOKEN_ENV_NAME, {**environ, TOKEN_ENV_NAME: LOCAL_TOKEN_PLACEHOLDER}
    # 预设记录没有密钥：不兜底，让装配层按「缺密钥」报参数错误，而不是拿占位值换 401。
    return record.api_key_env, environ


def _bind_provider(
    body: dict[str, object],
    store: ProviderStore,
    environ: Mapping[str, str],
    *,
    api_key_file: str | None = None,
) -> tuple[dict[str, object], Mapping[str, str]] | Failure:
    """`provider_id` → 具体端点 + 密钥来源：请求体不必也不许再给原始 token。

    端点四件套只从宿主存的记录读（与 `provider_id` 同时给是互斥错误）。v2 记录用
    `api_key_env` 让装配层自己按三层解析，密钥不进进程环境；只有 v1 未迁移的记录还带着
    内联 token，仍走 `TOKEN_ENV_NAME` 的进程内口径，行为与加这个能力之前一致。
    """
    provider_id = body.get("provider_id")
    if provider_id is None:
        return body, environ
    if not isinstance(provider_id, str) or provider_id == "":
        return Failure("INVALID_ARGUMENT", "provider_id 必须是非空字符串", EXIT_INVALID_ARGUMENT)
    conflicts = sorted((_PROVIDER_ENDPOINT_FIELDS | {"vision"}) & set(body))
    if conflicts:
        return Failure(
            "INVALID_ARGUMENT",
            f"provider_id 与 {' / '.join(conflicts)} 互斥：端点与视觉能力只从 provider 记录读",
            EXIT_INVALID_ARGUMENT,
        )
    records, _ = store.load()
    record = find(records, provider_id)
    if record is None:
        return Failure("INVALID_ARGUMENT", f"没有 provider {provider_id}", EXIT_INVALID_ARGUMENT)
    if record.base_url == "" or record.model == "":
        return Failure(
            "INVALID_ARGUMENT",
            f"provider {provider_id} 还没有默认模型",
            EXIT_INVALID_ARGUMENT,
        )
    bound = _record_binding(record, environ, api_key_file=api_key_file)
    if isinstance(bound, Failure):
        return bound
    key_env, bound_env = bound
    resolved = dict(body)
    del resolved["provider_id"]
    resolved.update(
        provider=record.provider,
        base_url=record.base_url,
        model=record.model,
        api_key_env=key_env,
        vision=record.vision,
    )
    if record.proxy != "":
        resolved["proxy"] = record.proxy
    # 强度跟着 provider 记录走：记录里选了就带上，没选就按模型默认档（装配期不猜）。
    if record.reasoning_effort != "":
        resolved["reasoning_effort"] = record.reasoning_effort
    return resolved, bound_env


def _switch_request(
    handle: HostSession, body: Mapping[str, object], store: ProviderStore
) -> tuple[dict[str, object], Mapping[str, str]] | Failure:
    """会话内切换的请求体与凭据环境。

    目标端点能在宿主 provider 记录里找到有凭据的那条时，用记录的 `api_key_env`（与建会话
    同一条路）；只有记录没有凭据时才回落到环境变量。记录按目标 provider + `base_url`
    （再优先 model）匹配，不把本会话端点的凭据带到另一个 provider。
    """
    raw_provider = body.get("provider")
    provider_name = (
        raw_provider
        if isinstance(raw_provider, str) and raw_provider
        else handle.settings.provider_name
    )
    if "api_key_env" in body or provider_name not in PROVIDER_PRESETS:
        return dict(body), _session_environ(handle, body)
    current = handle.settings.endpoint
    same_provider = provider_name == handle.settings.provider_name
    preset = PROVIDER_PRESETS[provider_name]
    given_base_url = body.get("base_url")
    base_url = (
        given_base_url
        if isinstance(given_base_url, str) and given_base_url
        else (current.base_url if same_provider and current is not None else preset.base_url)
    )
    # 端点没换、会话又不是 provider 记录绑的（自定义 `--api-key-env`）：别拿配置里的记录
    # 覆盖用户显式指定的密钥来源。
    switching_endpoint = (
        not same_provider
        or (
            isinstance(given_base_url, str)
            and current is not None
            and given_base_url != current.base_url
        )
        or (current is not None and current.api_key_env == TOKEN_ENV_NAME)
    )
    if not switching_endpoint:
        return dict(body), _session_environ(handle, body)
    given_model = body.get("model")
    model = (
        given_model
        if isinstance(given_model, str) and given_model
        else (current.model if same_provider and current is not None else preset.model)
    )
    record = _target_record(store, provider_name, base_url, model)
    if record is not None:
        bound = _record_binding(record, os.environ, api_key_file=handle.settings.api_key_file)
        if isinstance(bound, Failure):
            return bound
        key_env, bound_env = bound
        return {**body, "api_key_env": key_env}, bound_env
    return dict(body), _session_environ(handle, body)


def _target_record(
    store: ProviderStore, provider: str, base_url: str | None, model: str | None
) -> ProviderRecord | None:
    """宿主配置里与目标端点匹配、且带凭据的那条记录；同 model 的优先。"""
    records, _ = store.load()
    candidates = [
        record
        for record in records
        if record.provider == provider and record.base_url == base_url and store.has_token(record)
    ]
    if model is not None:
        matching = [record for record in candidates if record.model == model]
        if matching:
            return matching[0]
    return candidates[0] if candidates else None


def _session_environ(handle: HostSession, body: Mapping[str, object]) -> Mapping[str, str]:
    """本会话端点自己的凭据：只有目标 provider 与 `base_url` 都没换时才借。

    `MINIHNS_PROVIDER_TOKEN` 是「本会话当前端点」的凭据槽，值只在建会话时注入过，
    `os.environ` 里没有；同端点切换不沿用就会报「未设置或为空」。换了 provider 或端点
    就不借，免得把 A 的 token 发到 B。
    """
    endpoint = handle.settings.endpoint
    target_provider = body.get("provider")
    target_base_url = body.get("base_url")
    same_provider = target_provider is None or target_provider == handle.settings.provider_name
    same_base_url = endpoint is not None and (
        not isinstance(target_base_url, str) or target_base_url == endpoint.base_url
    )
    if handle.provider_env and same_provider and same_base_url and "api_key_env" not in body:
        return {**os.environ, **handle.provider_env}
    return os.environ


def _report_failure(code: str, detail: str, exit_code: int) -> int:
    sys.stderr.write(f"{code}: {detail}\n" if detail else f"{code}\n")
    return exit_code


def _validate_startup(args: argparse.Namespace) -> str | None:
    port = args.port
    if not isinstance(port, int) or port < 1 or port > 65535:
        return f"--port 只接受 1 至 65535 的整数，收到 {port}"
    host = args.host
    if is_wildcard_host(host):
        return f"--host 不接受通配地址（{host}）；请给具体接口地址"
    if not is_bindable_literal(host):
        return f"--host 只接受 loopback 或具体接口地址字面量，收到 {host}"
    timeout = args.approval_timeout
    if not isinstance(timeout, int) or timeout < 0:
        return f"--approval-timeout 只接受 >= 0 的整数，收到 {timeout}"
    return None


def _read_tokens(source: Mapping[str, str]) -> tuple[str, ...] | str:
    """读 current / previous 两个 token；任何校验失败都返回面向人的 detail。"""
    current = source.get(HOST_TOKEN_ENV)
    if current is None or len(current) < MIN_TOKEN_LENGTH:
        return f"{HOST_TOKEN_ENV} 未设置或短于 {MIN_TOKEN_LENGTH} 字符"
    previous = source.get(HOST_TOKEN_PREVIOUS_ENV)
    if previous is not None:
        if len(previous) < MIN_TOKEN_LENGTH:
            return f"{HOST_TOKEN_PREVIOUS_ENV} 短于 {MIN_TOKEN_LENGTH} 字符"
        if previous == current:
            return f"{HOST_TOKEN_PREVIOUS_ENV} 不能与 {HOST_TOKEN_ENV} 相同"
        return (current, previous)
    return (current,)


def _build_ssl_context(cert: str, key: str) -> tuple[ssl.SSLContext | None, str | None]:
    """证书只在 bind 之前读一次；任何失败都不回退 HTTP。"""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    try:
        context.load_cert_chain(certfile=cert, keyfile=key)
    except (OSError, ssl.SSLError) as error:
        return None, f"TLS 材料无法加载：{error}"
    return context, None


def _stop_handler(
    stop: asyncio.Event, loop: asyncio.AbstractEventLoop
) -> Callable[[int, FrameType | None], None]:
    """信号处理器只调度，不直接动 asyncio 对象（与 CLI 的 Ctrl-C 同一条规矩）。"""

    def handle(signum: int, frame: FrameType | None) -> None:
        loop.call_soon_threadsafe(stop.set)

    return handle


def _install_stop_handlers(stop: asyncio.Event, loop: asyncio.AbstractEventLoop) -> dict[int, Any]:
    """SIGINT / SIGTERM / SIGBREAK 都塌成同一个停止事件；返回旧处理器以便还原。"""
    previous: dict[int, Any] = {}
    handler = _stop_handler(stop, loop)
    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        value = getattr(signal, name, None)
        if isinstance(value, int):
            previous[value] = signal.getsignal(value)
            signal.signal(value, handler)
    return previous


def _restore_stop_handlers(previous: Mapping[int, Any]) -> None:
    for signum, handler in previous.items():
        signal.signal(signum, handler)


async def _serve_loop(
    args: argparse.Namespace,
    tokens: tuple[str, ...],
    *,
    trusted_hosts: tuple[str, ...],
    ssl_context: ssl.SSLContext | None,
    fixed_workspace: Path | None,
    write_deny_provider: WriteDenyProvider | None,
    static_root: Path | None,
) -> int:
    """绑定、等停止信号、收尾；启动校验都在 `host_main` 里完成。"""
    defaults = request_from_args(args)
    if fixed_workspace is not None:
        defaults = replace(defaults, workspace=str(fixed_workspace))
    state = HostState(
        defaults=defaults,
        allow_danger_full_access=args.allow_danger_full_access,
        allow_auto_approval=args.allow_auto_approval,
        write_deny_provider=write_deny_provider,
        fixed_workspace=fixed_workspace,
        approval_timeout_seconds=float(args.approval_timeout),
    )
    scheduler = make_scheduler(state, os.environ)
    state.scheduler = scheduler
    server = HostServer(
        host=args.host,
        port=args.port,
        tokens=tokens,
        state=state,
        trusted_hosts=trusted_hosts,
        tls=ssl_context is not None,
        ssl_context=ssl_context,
        static_root=static_root,
    )
    failure = await server.bind()
    if failure is not None:
        return _report_failure(
            "INVALID_ARGUMENT",
            f"--host {server.host} --port {server.port} 绑定失败：{failure}",
            EXIT_INVALID_ARGUMENT,
        )
    scheme = "https" if ssl_context is not None else "http"
    sys.stderr.write(f"host 监听 {scheme}://{server.host}:{server.port}\n")
    if scheduler.load_error is not None:
        sys.stderr.write(f"定时任务：{scheduler.load_error}\n")
    await scheduler.start()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    previous = _install_stop_handlers(stop, loop)
    try:
        await stop.wait()
    finally:
        _restore_stop_handlers(previous)
        await scheduler.stop()
        await server.close()
        await shutdown(state)
    return 0


def host_main(args: argparse.Namespace, environ: Mapping[str, str] | None = None) -> int:
    """`minihns host --http` 的入口：全部启动校验都在绑定之前，不建日志。"""
    source = os.environ if environ is None else environ
    tokens = _read_tokens(source)
    if isinstance(tokens, str):
        return _report_failure("INVALID_ARGUMENT", tokens, EXIT_INVALID_ARGUMENT)
    invalid = _validate_startup(args)
    if invalid is not None:
        return _report_failure("INVALID_ARGUMENT", invalid, EXIT_INVALID_ARGUMENT)
    # 显式 `--api-key-file` 读不出：启动前就以自己的码退出，不建日志、不绑端口。
    key_file_failure = Credentials(
        environ=source, api_key_file=getattr(args, "api_key_file", None)
    ).check_key_file()
    if key_file_failure is not None:
        return _report_failure(
            key_file_failure.code, key_file_failure.detail, EXIT_INVALID_ARGUMENT
        )
    # v1 → v2 迁移在 bind 之前做：失败不阻断启动，本次继续用旧的内联 token（tasks 4.2）。
    migration = ProviderStore.for_environ(source).migrate()
    if migration is not None:
        sys.stderr.write(
            f"{migration.code}: 凭据迁移未完成，本次启动继续用旧记录（{migration.detail}）\n"
        )
    static_root, static_detail = prepare_static_root(getattr(args, "static_dir", None))
    if static_detail is not None:
        return _report_failure("INVALID_ARGUMENT", static_detail, EXIT_INVALID_ARGUMENT)
    trusted = parse_trusted_hosts(getattr(args, "trusted_host", []) or [])
    if trusted is None:
        return _report_failure(
            "INVALID_ARGUMENT", "--trusted-host 只接受 host 或 host:port", EXIT_INVALID_ARGUMENT
        )
    cert = getattr(args, "tls_cert", None)
    key = getattr(args, "tls_key", None)
    if (cert is None) != (key is None):
        return _report_failure(
            "INVALID_ARGUMENT", "--tls-cert 与 --tls-key 必须成对给出", EXIT_INVALID_ARGUMENT
        )
    loopback = is_loopback_host(args.host)
    if not loopback and cert is None:
        return _report_failure(
            "INVALID_ARGUMENT",
            "非 loopback 绑定必须给出 --tls-cert 与 --tls-key（不回退明文）",
            EXIT_INVALID_ARGUMENT,
        )
    ssl_context: ssl.SSLContext | None = None
    if cert is not None and key is not None:
        ssl_context, detail = _build_ssl_context(cert, key)
        if ssl_context is None:
            return _report_failure(
                "INVALID_ARGUMENT", detail or "TLS 材料无效", EXIT_INVALID_ARGUMENT
            )
    remote = not loopback or bool(trusted)
    if remote:
        if not getattr(args, "os_write_deny", False):
            return _report_failure(
                "INVALID_ARGUMENT",
                "远程可达（非 loopback 或给了 --trusted-host）必须开启 --os-write-deny",
                EXIT_INVALID_ARGUMENT,
            )
        if args.allow_danger_full_access:
            return _report_failure(
                "INVALID_ARGUMENT",
                "远程可达时不允许 --allow-danger-full-access（它会绕过 OS 写拒绝）",
                EXIT_INVALID_ARGUMENT,
            )
    write_deny_provider: WriteDenyProvider | None = None
    if getattr(args, "os_write_deny", False):
        # 探针在绑定之前：失败就不占端口、不建日志（m15b）。
        write_deny_provider = write_deny_provider_for()
        try:
            write_deny_provider.probe()
        except SandboxUnavailable as exc:
            return _report_failure("SANDBOX_UNAVAILABLE", str(exc), EXIT_INVALID_ARGUMENT)
    fixed_workspace: Path | None = None
    if remote:
        fixed_workspace = Path(args.workspace) if args.workspace is not None else Path.cwd()
    return asyncio.run(
        _serve_loop(
            args,
            tokens,
            trusted_hosts=trusted,
            ssl_context=ssl_context,
            fixed_workspace=fixed_workspace,
            write_deny_provider=write_deny_provider,
            static_root=static_root,
        )
    )
