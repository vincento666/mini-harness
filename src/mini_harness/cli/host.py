"""`minihns host` 的 HTTP 层：常驻、多会话、token 鉴权（H1 design D1/D4/D5）。

与 `serve` 分开：`serve` 是一进程一会话、会话收尾即退出；host 是服务比会话活得久。
这一层不跑内核，只把 HTTP 请求翻译成对 `HostState` 与会话句柄的操作。
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import hmac
import json
import os
import re
import signal
import ssl
import sys
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import replace
from pathlib import Path
from types import FrameType
from typing import Any

from aiohttp import web

from mini_harness.cli.host_trust import (
    SlidingWindow,
    host_header_allowed,
    is_bindable_literal,
    is_loopback_host,
    is_wildcard_host,
    origin_matches_host,
    parse_trusted_hosts,
)
from mini_harness.cli.serve import StreamPump, sse_frame, stream_end_frame
from mini_harness.commands import command_catalog, direct_skill
from mini_harness.events import EventRecord, LogReadFailure, read_events
from mini_harness.events.fold import fold
from mini_harness.events.projection import UNITS, project
from mini_harness.session.assembly import (
    EXIT_INVALID_ARGUMENT,
    AssemblyRequest,
    Failure,
    request_from_args,
)
from mini_harness.session.host import (
    MAX_SESSIONS,
    QUEUE_DEPTH,
    SESSION_ENDED,
    HostState,
    _title_from_records,
    cancel_session,
    close_session,
    create_session,
    expand_skill_command,
    resolve_approval,
    resolve_question,
    resume_session,
    run_command,
    select_model,
    select_permission,
    shutdown,
    submit_message,
    visible_skills,
)
from mini_harness.skills import Skill
from mini_harness.tools.command_runner import SandboxUnavailable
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

HEALTH_PATH = "/health"
SESSIONS_PATH = "/sessions"
COMMANDS_PATH = "/commands"
SEARCH_PATH = "/search"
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

# 工作区文件列举（B2）：默认 100 条、上限 200 条，超出部分用 `truncated` 报告。
FILE_LIST_DEFAULT = 100
FILE_LIST_MAX = 200

# 会话内容搜索（B6）：默认 20 条命中、上限 100 条；snippet 是命中词前后各 40 字符。
SEARCH_DEFAULT = 20
SEARCH_MAX = 100
SEARCH_SNIPPET_RADIUS = 40


def _bounded_limit(raw: str | None, default: int, maximum: int) -> int | None:
    """`?limit=` 解析：缺省取默认、非正整数是坏形状（None）、过大夹到上限。"""
    if raw is None:
        return default
    if _CURSOR_DIGITS.fullmatch(raw) is None:
        return None
    value = int(raw)
    if value < 1:
        return None
    return min(value, maximum)


def _files_prefix(raw: str) -> str | None:
    """前缀必须是工作区相对路径：绝对路径、空段、`..`、NUL 都是坏形状（None）。"""
    if raw == "":
        return ""
    if "\x00" in raw or raw.startswith("/") or raw.startswith("\\"):
        return None
    if any(part in ("", "..") for part in raw.split("/")):
        return None
    return raw


def _inside(root: Path, path: Path) -> bool:
    """`path` 解析（含软链）之后是否仍在 `root` 里；不存在也算它的最近祖先。"""
    try:
        return path.resolve().is_relative_to(root)
    except (OSError, ValueError):
        return False


def _workspace_listing(root: Path, prefix: str, limit: int) -> tuple[list[dict[str, object]], bool]:
    """按目录逐层遍历（每层按名字排序），只回路径/类型/大小；不看文件内容。"""
    entries: list[dict[str, object]] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        current = Path(dirpath)
        # 逃出工作区的软链目录既不列出也不下钻；工作区内的软链目录只算一条 dir。
        kept = [
            name
            for name in sorted(dirnames)
            if not (current / name).is_symlink() or _inside(root, current / name)
        ]
        dirnames[:] = kept
        for name in kept:
            relative = (current / name).relative_to(root).as_posix()
            if relative.startswith(prefix):
                entries.append({"path": relative, "type": "dir", "size": 0})
        for name in sorted(filenames):
            path = current / name
            if path.is_symlink() and not _inside(root, path):
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            relative = path.relative_to(root).as_posix()
            if relative.startswith(prefix):
                entries.append({"path": relative, "type": "file", "size": size})
        if len(entries) > limit:
            return entries[:limit], True
    return entries, False


def _string_values(value: object) -> list[str]:
    """payload 里的字符串叶子，按插入顺序；搜索只在值上匹配、不看键名。"""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        found: list[str] = []
        for item in value.values():
            found.extend(_string_values(item))
        return found
    if isinstance(value, list):
        found = []
        for item in value:
            found.extend(_string_values(item))
        return found
    return []


def _record_snippet(record: EventRecord, needle: str) -> str | None:
    """一条记录的第一处命中：纯文本，命中词前后各 `SEARCH_SNIPPET_RADIUS` 字符。"""
    lowered = needle.lower()
    for value in _string_values(record.payload):
        index = value.lower().find(lowered)
        if index < 0:
            continue
        start = max(0, index - SEARCH_SNIPPET_RADIUS)
        end = index + len(needle) + SEARCH_SNIPPET_RADIUS
        return value[start:end]
    return None


def _search_hits(
    files: list[Path], needle: str, limit: int
) -> tuple[list[dict[str, object]], int, bool]:
    """只读扫描：每条记录最多一处命中；第 limit+1 处即停并报 truncated。"""
    hits: list[dict[str, object]] = []
    scanned = 0
    for path in files:
        records = read_events(path)
        if isinstance(records, LogReadFailure):
            continue
        title = _title_from_records(records, session_id=path.stem)
        for record in records:
            scanned += 1
            snippet = _record_snippet(record, needle)
            if snippet is None:
                continue
            hits.append(
                {
                    "session_id": record.session_id,
                    "title": title,
                    "seq": record.seq,
                    "type": record.type,
                    "snippet": snippet,
                }
            )
            if len(hits) > limit:
                return hits[:limit], scanned, True
    return hits, scanned, False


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
    }
)
_SESSION_INT_FIELDS = frozenset({"max_steps", "window", "reserve"})
_SESSION_FIELDS = _SESSION_STRING_FIELDS | _SESSION_INT_FIELDS

_RequestHandler = Callable[[web.Request], Awaitable[web.StreamResponse]]


def _error(status: int, code: str, detail: str) -> web.Response:
    """宿主错误信封：`{"error": {"code": ..., "detail": ...}}`；detail 不含密钥。"""
    return web.json_response({"error": {"code": code, "detail": detail}}, status=status)


def _rate_limited(retry_after: int) -> web.Response:
    response = _error(429, "RATE_LIMITED", "请求过于频繁")
    response.headers["Retry-After"] = str(retry_after)
    return response


# 宿主层只读 `Failure.code`，不读 `exit_code`（那是 CLI 的映射）。
_FAILURE_TABLE: dict[str, tuple[int, str]] = {
    "TOO_MANY_SESSIONS": (429, "TOO_MANY_SESSIONS"),
    "SESSION_BUSY": (409, "SESSION_BUSY"),
    "SESSION_NOT_FOUND": (404, "SESSION_NOT_FOUND"),
    "WORKSPACE_MISSING": (409, "WORKSPACE_MISSING"),
    "MODEL_UNAVAILABLE": (400, "MODEL_UNAVAILABLE"),
    "PERMISSION_UNAVAILABLE": (400, "PERMISSION_UNAVAILABLE"),
    "LOG_WRITE_FAILED": (500, "INTERNAL"),
    "INTERNAL": (500, "INTERNAL"),
}


def _failure_response(failure: Failure) -> web.Response:
    status, code = _FAILURE_TABLE.get(failure.code, (400, "INVALID_ARGUMENT"))
    return _error(status, code, failure.detail)


def _cors_headers(origin: str) -> dict[str, str]:
    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Headers": "Authorization, Content-Type",
        "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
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
        session_dir = state.defaults.session_dir
        self._session_root = (
            Path(session_dir) if session_dir is not None else Path.cwd() / "sessions"
        ).resolve()
        self._mutating = SlidingWindow(MUTATING_RATE_LIMIT, RATE_WINDOW_SECONDS)
        self._auth_failures = SlidingWindow(AUTH_FAILURE_RATE_LIMIT, RATE_WINDOW_SECONDS)
        self._active_streams = 0
        self._session_streams: dict[str, int] = {}
        self._application = web.Application(
            middlewares=[self._guard], client_max_size=REQUEST_BODY_LIMIT
        )
        router = self._application.router
        router.add_get(HEALTH_PATH, self._health)
        router.add_get(SESSIONS_PATH, self._list_sessions)
        router.add_get(COMMANDS_PATH, self._list_commands)
        router.add_get(SEARCH_PATH, self._search)
        router.add_post(SESSIONS_PATH, self._create_session)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}", self._get_session)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/tools", self._get_tools)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/files", self._get_files)
        router.add_post(f"{SESSIONS_PATH}/{{session_id}}/messages", self._post_message)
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
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/projections/{{name}}", self._get_projection)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/events", self._events)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/history/events", self._history_events)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/artifacts", self._artifact_missing)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/artifacts/", self._artifact_missing)
        router.add_get(f"{SESSIONS_PATH}/{{session_id}}/artifacts/{{path:.+}}", self._get_artifact)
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

    async def _health(self, request: web.Request) -> web.Response:
        return web.json_response(
            {
                "protocol": PROTOCOL_VERSION,
                "sessions": self._state.session_count(),
                "features": ["delta", "chunks"],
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
        sessions = dict(self._state.index)
        sessions.update(
            {session_id: handle.view() for session_id, handle in self._state.sessions.items()}
        )
        return web.json_response({"sessions": list(sessions.values())})

    async def _create_session(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        parsed = _session_request(self._state.defaults, body)
        if isinstance(parsed, Failure):
            return _failure_response(parsed)
        fixed = self._state.fixed_workspace
        if fixed is not None and parsed.workspace != str(fixed):
            return _error(400, "INVALID_ARGUMENT", f"远程会话的工作区由启动期固定为 {fixed}")
        created = create_session(self._state, parsed, os.environ)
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
        indexed = self._state.index.get(session_id)
        if indexed is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        # 子会话只登记在索引里（M12）：它是已结束的一条只读视图。
        return web.json_response(indexed)

    async def _get_tools(self, request: web.Request) -> web.Response:
        """工具 Schema 只读面：与 `session/start.payload.tools` 同源（同一个注册表）。"""
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None or handle.status == SESSION_ENDED:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        return web.json_response(
            {
                "tools": [
                    {
                        "name": spec.name,
                        "description": spec.description,
                        "parameters": spec.parameters,
                    }
                    for spec in handle.env.components.tool.specs()
                ]
            }
        )

    async def _get_files(self, request: web.Request) -> web.Response:
        """工作区文件列举（B2）：只回相对路径、类型与大小，不含文件内容。"""
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None or handle.status == SESSION_ENDED:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        prefix = _files_prefix(request.query.get("prefix", ""))
        if prefix is None:
            return _error(
                400, "INVALID_ARGUMENT", "prefix 必须是工作区相对路径：不含空段、`..` 或开头的 `/`"
            )
        limit = _bounded_limit(request.query.get("limit"), FILE_LIST_DEFAULT, FILE_LIST_MAX)
        if limit is None:
            return _error(400, "INVALID_ARGUMENT", "limit 必须是不小于 1 的整数")
        root = handle.settings.workspace.resolve()
        if not _inside(root, root / prefix if prefix else root):
            return _error(403, "FORBIDDEN", "路径不在会话工作区内")
        files, truncated = _workspace_listing(root, prefix, limit)
        return web.json_response({"files": files, "truncated": truncated})

    async def _search(self, request: web.Request) -> web.Response:
        """会话内容搜索（B6）：只读 `session_dir/*.jsonl`，零写盘、零游标、不建索引。"""
        raw = request.query.get("q")
        needle = "" if raw is None else raw.strip()
        if not needle:
            return _error(400, "INVALID_ARGUMENT", "q 必须是非空字符串")
        limit = _bounded_limit(request.query.get("limit"), SEARCH_DEFAULT, SEARCH_MAX)
        if limit is None:
            return _error(400, "INVALID_ARGUMENT", "limit 必须是不小于 1 的整数")
        session_id = request.query.get("session_id")
        if session_id is None:
            files = sorted(self._session_root.glob("*.jsonl"))
        else:
            if re.fullmatch(SESSION_ID_PATTERN, session_id) is None:
                return _error(400, "INVALID_ARGUMENT", "session_id 只接受 32 位小写十六进制")
            path = self._session_root / f"{session_id}.jsonl"
            if not path.is_file():
                return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
            files = [path]
        hits, scanned, truncated = _search_hits(files, needle, limit)
        return web.json_response({"hits": hits, "scanned": scanned, "truncated": truncated})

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

    async def _post_message(self, request: web.Request) -> web.Response:
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        content = body.get("content") if isinstance(body, dict) else None
        if not isinstance(content, str) or not content.strip():
            return _error(400, "INVALID_ARGUMENT", "content 必须是非空字符串")
        accepted = submit_message(handle, content)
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
        selected = select_model(self._state, handle, body, os.environ)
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
        if handle is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        if cancel_session(handle):
            return web.json_response({"cancelled": True}, status=202)
        return web.json_response({"cancelled": False}, status=200)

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
        return web.json_response(handle.view(), status=200)

    async def _post_approval(self, request: web.Request) -> web.Response:
        session_id = request.match_info["session_id"]
        handle = self._state.sessions.get(session_id)
        if handle is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        try:
            body = await request.json()
        except (ValueError, TypeError, web.HTTPBadRequest):
            return _error(400, "INVALID_ARGUMENT", "请求体必须是 JSON 对象")
        decision = body.get("decision") if isinstance(body, dict) else None
        if decision not in {"approve", "deny"}:
            return _error(400, "INVALID_ARGUMENT", 'decision 只接受 "approve" 或 "deny"')
        tool_call_id = request.match_info["tool_call_id"]
        if not resolve_approval(handle, tool_call_id, approve=decision == "approve"):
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
        if handle is None:
            return _error(404, "SESSION_NOT_FOUND", f"没有会话 {session_id}")
        cursor = _cursor(request)
        if cursor is None:
            return _error(400, "INVALID_ARGUMENT", "游标必须是非负整数")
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
                    return _error(500, "INTERNAL", records.detail)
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
    return replace(defaults, **body)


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
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    previous = _install_stop_handlers(stop, loop)
    try:
        await stop.wait()
    finally:
        _restore_stop_handlers(previous)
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
