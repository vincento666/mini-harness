"""`minihns web`：单用户控制面（C1，ADR-0061）。

浏览器只连这一个进程；它管用户鉴权、来源栅栏、限流与静态 UI，把 `/api/*` 以服务令牌
流式反代给只绑 loopback 的 `minihns host`。控制面不认识会话，也不写任何会话日志。
"""

from __future__ import annotations

import argparse
import asyncio
import hmac
import os
import re
import signal
import socket
import sys
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager
from pathlib import Path
from types import FrameType
from urllib.parse import unquote, urlsplit

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    Response,
    StreamingResponse,
)

from mini_harness.attachments import MAX_ATTACHMENT_BYTES
from mini_harness.cli.host import (
    AUTH_FAILURE_RATE_LIMIT,
    MIN_TOKEN_LENGTH,
    MUTATING_RATE_LIMIT,
    RATE_WINDOW_SECONDS,
    REQUEST_BODY_LIMIT,
    prepare_static_root,
)
from mini_harness.cli.host_trust import (
    SlidingWindow,
    host_header_allowed,
    is_bindable_literal,
    is_loopback_host,
    is_wildcard_host,
    origin_matches_host,
    parse_trusted_hosts,
)
from mini_harness.session.assembly import EXIT_INVALID_ARGUMENT

WEB_TOKEN_ENV = "MINIHNS_WEB_TOKEN"
WEB_TOKEN_PREVIOUS_ENV = "MINIHNS_WEB_TOKEN_PREVIOUS"
SERVICE_TOKEN_ENV = "MINIHNS_HOST_TOKEN"
DEFAULT_WEB_PORT = 19420
API_PREFIX = "/api"

# 发往上游前剥掉的头：hop-by-hop、浏览器语义（Origin / Fetch Metadata）、转发头。
# 用户令牌在 Authorization 里被服务令牌替换，浏览器语义在控制面的来源栅栏处终结。
_FORWARD_STRIP = frozenset(
    {
        "host",
        "origin",
        "sec-fetch-site",
        "x-forwarded-for",
        "x-forwarded-proto",
        "x-forwarded-host",
        "content-length",
        "connection",
        "keep-alive",
        "transfer-encoding",
        "te",
        "trailer",
        "upgrade",
        "proxy-authorization",
        "proxy-authenticate",
    }
)
# 回传时同样剥掉 hop-by-hop 与 `Content-Length`（流式响应是 chunked）；CORS 由控制面自己加。
# `server` / `date` 让 uvicorn 统一生成，避免与上游的同名头重复。
_RESPONSE_STRIP = frozenset(
    {
        "connection",
        "keep-alive",
        "transfer-encoding",
        "te",
        "trailer",
        "upgrade",
        "proxy-authorization",
        "proxy-authenticate",
        "content-length",
        "server",
        "date",
    }
)
_UPSTREAM_TIMEOUT = httpx.Timeout(connect=5.0, read=None, write=None, pool=None)
# 「变更类」= 会改服务端状态的请求；GET/HEAD/OPTIONS 不计入限流（与 host 同一份词表）。
_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
# 附件上传是唯一放行到内核 20 MiB 契约的路由；其余反代面仍在 1 MiB 处 fail-closed（P1-1）。
_ATTACHMENT_UPLOAD = re.compile(r"/sessions/[^/]+/attachments\Z")

# 静态 UI：路径表与扩展名白名单与 `host-api` 静态节同形（控制面不复用 host 的私有常量，
# 也不改 host 一行代码）。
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


def _error(status: int, code: str, detail: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "detail": detail}}, status_code=status)


def _report_failure(code: str, detail: str, exit_code: int) -> int:
    sys.stderr.write(f"{code}: {detail}\n" if detail else f"{code}\n")
    return exit_code


def read_tokens(source: Mapping[str, str]) -> tuple[str, ...] | str:
    """读用户面 current / previous 两个 token；任何校验失败都返回面向人的 detail。"""
    current = source.get(WEB_TOKEN_ENV)
    if current is None or len(current) < MIN_TOKEN_LENGTH:
        return f"{WEB_TOKEN_ENV} 未设置或短于 {MIN_TOKEN_LENGTH} 字符"
    previous = source.get(WEB_TOKEN_PREVIOUS_ENV)
    if previous is not None:
        if len(previous) < MIN_TOKEN_LENGTH:
            return f"{WEB_TOKEN_PREVIOUS_ENV} 短于 {MIN_TOKEN_LENGTH} 字符"
        if previous == current:
            return f"{WEB_TOKEN_PREVIOUS_ENV} 不能与 {WEB_TOKEN_ENV} 相同"
        return (current, previous)
    return (current,)


def read_service_token(source: Mapping[str, str]) -> str | None:
    token = source.get(SERVICE_TOKEN_ENV)
    if token is None or len(token) < MIN_TOKEN_LENGTH:
        return None
    return token


def parse_upstream(raw: str) -> str | None:
    """`--upstream` 只接受 `scheme://host[:port]`；返回归一化后的 authority 前缀。"""
    split = urlsplit(raw)
    if split.scheme not in {"http", "https"}:
        return None
    if not split.hostname:
        return None
    if split.path not in ("", "/") or split.query or split.fragment:
        return None
    if split.username is not None or split.password is not None:
        return None
    return f"{split.scheme}://{split.netloc}"


def validate_startup(args: argparse.Namespace) -> str | None:
    port = args.port
    if not isinstance(port, int) or port < 1 or port > 65535:
        return f"--port 只接受 1 至 65535 的整数，收到 {port}"
    host = args.host
    if is_wildcard_host(host):
        return f"--host 不接受通配地址（{host}）；请给具体接口地址"
    if not is_bindable_literal(host):
        return f"--host 只接受 loopback 或具体接口地址字面量，收到 {host}"
    if not args.upstream:
        return "--upstream 未给出；数据面地址形如 http://127.0.0.1:19410"
    if parse_upstream(args.upstream) is None:
        return f"--upstream 只接受 scheme://host[:port]，收到 {args.upstream}"
    cert = args.tls_cert
    key = args.tls_key
    if (cert is None) != (key is None):
        return "--tls-cert 与 --tls-key 必须成对给出"
    if not is_loopback_host(host) and cert is None:
        return "非 loopback 绑定必须开启 TLS（--tls-cert 与 --tls-key 成对给出，不回退明文）"
    return None


def _cors_headers(origin: str) -> dict[str, str]:
    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Headers": "Authorization, Content-Type",
        "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
        "Vary": "Origin",
    }


def _finish(response: Response, origin: str | None) -> Response:
    """被放行的 Origin 回显给浏览器；没有 Origin 的请求不加 CORS 头。"""
    if origin is not None:
        response.headers.update(_cors_headers(origin))
    return response


def _source_allowed(request: Request, *, bind_host: str, trusted: tuple[str, ...]) -> bool:
    """Host 栅栏 + Origin / Fetch Metadata；来源拒绝不建立身份。"""
    host = request.headers.get("host")
    if not host_header_allowed(host, bind_host=bind_host, trusted=trusted):
        return False
    if request.headers.get("sec-fetch-site", "").lower() == "cross-site":
        return False
    origin = request.headers.get("origin")
    return origin is None or (origin != "null" and origin_matches_host(origin, host))


def _peer(request: Request) -> str:
    """限流按连接的 peer 计——控制面直接接受浏览器连接，不采信转发头。"""
    return request.client.host if request.client is not None else "unknown"


def _authorized(request: Request, tokens: tuple[str, ...]) -> bool:
    header = request.headers.get("authorization", "")
    if not header.startswith("Bearer "):
        return False
    presented = header[len("Bearer ") :]
    return any(hmac.compare_digest(presented, token) for token in tokens)


def _has_traversal(raw_path: str) -> bool:
    """剥前缀后的路径不能含 `..` 段；`%2e%2e` 与 `%2f` 先解码再判。"""
    return any(segment == ".." for segment in unquote(raw_path).split("/"))


def _body_limit(method: str, remainder: str) -> int:
    """附件上传按内核契约放行 20 MiB；其余反代面保持 1 MiB。"""
    if method == "POST" and _ATTACHMENT_UPLOAD.fullmatch(remainder):
        return MAX_ATTACHMENT_BYTES
    return REQUEST_BODY_LIMIT


def _too_large(limit: int) -> JSONResponse:
    return _error(413, "PAYLOAD_TOO_LARGE", f"请求体超过 {limit // (1024 * 1024)} MiB")


class _BodyTooLarge(Exception):
    """流式转发途中越过上限：中止上游请求，客户端拿 413，不落任何半截正文。"""


async def _metered_body(request: Request, limit: int) -> AsyncIterator[bytes]:
    """边转发边计数：超过上限立刻抛错，不把整段正文读进内存再比对。"""
    seen = 0
    async for chunk in request.stream():
        seen += len(chunk)
        if seen > limit:
            raise _BodyTooLarge
        yield chunk


def _is_static_path(path: str) -> bool:
    if path in _STATIC_FILES:
        return True
    return path.startswith(STATIC_ASSETS_PREFIX) and len(path) > len(STATIC_ASSETS_PREFIX)


def _static_rel(path: str) -> str:
    if path in ("/", "/index.html"):
        return STATIC_INDEX
    if path.startswith(STATIC_ASSETS_PREFIX):
        return "assets/" + path[len(STATIC_ASSETS_PREFIX) :]
    return path.lstrip("/")


def _static_response(root: Path | None, path: str) -> Response:
    """resolve 后必须落在静态根内；扩展名白名单 fail-closed。"""
    if root is None:
        return Response(status_code=404)
    rel = _static_rel(path)
    if not rel or rel.startswith("/") or any(part == "" for part in rel.split("/")):
        return Response(status_code=404)
    try:
        target = (root / rel).resolve()
    except (OSError, ValueError):
        return Response(status_code=404)
    if not target.is_relative_to(root) or not target.is_file():
        return Response(status_code=404)
    media = _STATIC_MIME.get(target.suffix.lower())
    if media is None:
        return Response(status_code=404)
    headers = {"Content-Type": media, "X-Content-Type-Options": "nosniff"}
    if rel == STATIC_INDEX:
        headers["Cache-Control"] = "no-store"
    return FileResponse(target, headers=headers)


def create_app(
    *,
    upstream: str,
    tokens: tuple[str, ...],
    service_token: str,
    bind_host: str,
    trusted: tuple[str, ...] = (),
    static_root: Path | None = None,
) -> FastAPI:
    upstream_authority = urlsplit(upstream).netloc

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.client = httpx.AsyncClient(timeout=_UPSTREAM_TIMEOUT, follow_redirects=False)
        try:
            yield
        finally:
            await app.state.client.aclose()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    auth_failures = SlidingWindow(AUTH_FAILURE_RATE_LIMIT, RATE_WINDOW_SECONDS)
    mutating = SlidingWindow(MUTATING_RATE_LIMIT, RATE_WINDOW_SECONDS)

    @app.api_route(
        "/{path:path}",
        methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    )
    async def dispatch(request: Request, path: str) -> Response:
        del path
        if request.headers.get("host") is None:
            return _error(400, "INVALID_ARGUMENT", "缺少 Host 头")
        if not _source_allowed(request, bind_host=bind_host, trusted=trusted):
            return _error(403, "FORBIDDEN", "来源不在放行名单里")
        origin = request.headers.get("origin")
        if request.method in _MUTATING_METHODS:
            peer = _peer(request)
            if not mutating.hit(peer):
                limited = _error(429, "RATE_LIMITED", "请求过于频繁")
                limited.headers["Retry-After"] = str(mutating.retry_after(peer))
                return _finish(limited, origin)
        if request.method == "OPTIONS":
            return _finish(Response(status_code=204), origin)
        url_path = request.url.path
        if _is_static_path(url_path):
            if request.method not in ("GET", "HEAD"):
                return _finish(Response(status_code=405, headers={"Allow": "GET, HEAD"}), origin)
            # 静态面免 Bearer，但仍过来源栅栏；不消耗鉴权失败配额、不打上游。
            return _finish(_static_response(static_root, url_path), origin)
        raw_path = url_path
        if (
            raw_path == API_PREFIX
            or raw_path == API_PREFIX + "/"
            or not raw_path.startswith(API_PREFIX)
        ):
            return _finish(Response(status_code=404), origin)
        if not _authorized(request, tokens):
            peer = _peer(request)
            if not auth_failures.hit(peer):
                limited = _error(429, "RATE_LIMITED", "请求过于频繁")
                limited.headers["Retry-After"] = str(auth_failures.retry_after(peer))
                return _finish(limited, origin)
            return _finish(_error(401, "UNAUTHORIZED", "缺少或错误的 Bearer token"), origin)
        raw_path = request.scope.get("raw_path", b"").decode("latin-1")
        if _has_traversal(raw_path):
            return _finish(_error(400, "INVALID_ARGUMENT", "路径不能被反代"), origin)
        remainder = raw_path[len(API_PREFIX) :]
        limit = _body_limit(request.method, remainder)
        content: bytes | AsyncIterator[bytes]
        if limit == REQUEST_BODY_LIMIT:
            content = await request.body()
            if len(content) > limit:
                return _finish(_too_large(limit), origin)
        else:
            declared = request.headers.get("content-length")
            if declared is not None and declared.isdigit() and int(declared) > limit:
                return _finish(_too_large(limit), origin)
            content = _metered_body(request, limit)
        headers = {
            key: value
            for key, value in request.headers.items()
            if key.lower() not in _FORWARD_STRIP
        }
        headers["authorization"] = f"Bearer {service_token}"
        headers["host"] = upstream_authority
        query = request.scope.get("query_string", b"").decode("latin-1")
        url = f"{upstream}{remainder}" + (f"?{query}" if query else "")
        client: httpx.AsyncClient = request.app.state.client
        try:
            outgoing = client.build_request(request.method, url, headers=headers, content=content)
            upstream_response = await client.send(outgoing, stream=True)
        except _BodyTooLarge:
            return _finish(_too_large(limit), origin)
        except httpx.TransportError as error:
            return _finish(_error(502, "UPSTREAM_UNAVAILABLE", f"上游不可达：{error}"), origin)
        response_headers = {
            key: value
            for key, value in upstream_response.headers.items()
            if key.lower() not in _RESPONSE_STRIP and not key.lower().startswith("access-control-")
        }
        if origin is not None:
            response_headers.update(_cors_headers(origin))
        if request.method == "HEAD":
            # HEAD 没有流式正文：保留上游 `Content-Length`（与 GET 头一致），不挂流。
            content_length = upstream_response.headers.get("content-length")
            if content_length is not None:
                response_headers["Content-Length"] = content_length
            await upstream_response.aclose()
            return _finish(
                Response(status_code=upstream_response.status_code, headers=response_headers),
                None,
            )

        async def body_stream() -> AsyncIterator[bytes]:
            try:
                async for chunk in upstream_response.aiter_raw():
                    yield chunk
            finally:
                await upstream_response.aclose()

        return StreamingResponse(
            body_stream(),
            status_code=upstream_response.status_code,
            headers=response_headers,
        )

    return app


def _bind(host: str, port: int) -> socket.socket | str:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((host, port))
        sock.listen(128)
        sock.setblocking(False)
    except OSError as error:
        sock.close()
        return str(error)
    return sock


class _WebServer(uvicorn.Server):
    """不接管信号的 uvicorn：uvicorn 默认在优雅关闭后把原信号重新抛出，进程直接死掉，
    覆盖率数据与收尾逻辑都来不及走。信号由 `_serve` 自己接，收尾后正常返回。"""

    def install_signal_handlers(self) -> None:
        return


def _stop_handler(
    server: uvicorn.Server, loop: asyncio.AbstractEventLoop
) -> Callable[[int, FrameType | None], None]:
    """信号处理器只调度，不直接动 asyncio 对象（与 host 同一条规矩）。"""

    def handle(signum: int, frame: FrameType | None) -> None:
        loop.call_soon_threadsafe(setattr, server, "should_exit", True)

    return handle


def _install_stop_handlers(
    server: uvicorn.Server, loop: asyncio.AbstractEventLoop
) -> dict[int, object]:
    previous: dict[int, object] = {}
    handler = _stop_handler(server, loop)
    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        value = getattr(signal, name, None)
        if isinstance(value, int):
            previous[value] = signal.getsignal(value)
            signal.signal(value, handler)
    return previous


async def _serve(
    *,
    args: argparse.Namespace,
    upstream: str,
    tokens: tuple[str, ...],
    service_token: str,
    trusted: tuple[str, ...],
    static_root: Path | None,
) -> int:
    sock = _bind(args.host, args.port)
    if isinstance(sock, str):
        return _report_failure(
            "INVALID_ARGUMENT",
            f"--host {args.host} --port {args.port} 绑定失败：{sock}",
            EXIT_INVALID_ARGUMENT,
        )
    app = create_app(
        upstream=upstream,
        tokens=tokens,
        service_token=service_token,
        bind_host=args.host,
        trusted=trusted,
        static_root=static_root,
    )
    config = uvicorn.Config(
        app,
        log_level="warning",
        lifespan="on",
        ssl_certfile=args.tls_cert,
        ssl_keyfile=args.tls_key,
    )
    scheme = "https" if args.tls_cert is not None else "http"
    sys.stderr.write(f"web 监听 {scheme}://{args.host}:{args.port} -> {upstream}\n")
    server = _WebServer(config)
    loop = asyncio.get_running_loop()
    previous = _install_stop_handlers(server, loop)
    try:
        await server.serve(sockets=[sock])
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)  # type: ignore[arg-type]
        sock.close()
    return 0


def web_main(args: argparse.Namespace, environ: Mapping[str, str] | None = None) -> int:
    """全部启动校验都在 bind 之前，不建日志、不占端口。"""
    source = os.environ if environ is None else environ
    tokens = read_tokens(source)
    if isinstance(tokens, str):
        return _report_failure("INVALID_ARGUMENT", tokens, EXIT_INVALID_ARGUMENT)
    service_token = read_service_token(source)
    if service_token is None:
        return _report_failure(
            "INVALID_ARGUMENT",
            f"{SERVICE_TOKEN_ENV} 未设置或短于 {MIN_TOKEN_LENGTH} 字符",
            EXIT_INVALID_ARGUMENT,
        )
    invalid = validate_startup(args)
    if invalid is not None:
        return _report_failure("INVALID_ARGUMENT", invalid, EXIT_INVALID_ARGUMENT)
    static_root, static_detail = prepare_static_root(args.static_dir)
    if static_detail is not None:
        return _report_failure("INVALID_ARGUMENT", static_detail, EXIT_INVALID_ARGUMENT)
    trusted = parse_trusted_hosts(args.trusted_host or [])
    if trusted is None:
        return _report_failure(
            "INVALID_ARGUMENT", "--trusted-host 只接受 host 或 host:port", EXIT_INVALID_ARGUMENT
        )
    if args.tls_cert is not None and args.tls_key is not None:
        from mini_harness.cli.host import _build_ssl_context

        ssl_context, detail = _build_ssl_context(args.tls_cert, args.tls_key)
        if ssl_context is None:
            return _report_failure(
                "INVALID_ARGUMENT", detail or "TLS 材料无效", EXIT_INVALID_ARGUMENT
            )
    upstream = parse_upstream(args.upstream)
    assert upstream is not None
    return asyncio.run(
        _serve(
            args=args,
            upstream=upstream,
            tokens=tokens,
            service_token=service_token,
            trusted=trusted,
            static_root=static_root,
        )
    )


__all__ = ["API_PREFIX", "DEFAULT_WEB_PORT", "create_app", "web_main"]
