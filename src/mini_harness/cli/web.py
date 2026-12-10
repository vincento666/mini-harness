"""`minihns web`：单用户控制面（C1，ADR-0061）。

浏览器只连这一个进程；它管用户鉴权、来源栅栏、限流与静态 UI，把 `/api/*` 以服务令牌
流式反代给只绑 loopback 的 `minihns host`。控制面不认识会话，也不写任何会话日志。
"""

from __future__ import annotations

import argparse
import asyncio
import os
import socket
import sys
from collections.abc import Mapping
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import Response

from mini_harness.cli.host import (
    MIN_TOKEN_LENGTH,
    prepare_static_root,
)
from mini_harness.cli.host_trust import (
    is_bindable_literal,
    is_loopback_host,
    is_wildcard_host,
    parse_trusted_hosts,
)
from mini_harness.session.assembly import EXIT_INVALID_ARGUMENT

WEB_TOKEN_ENV = "MINIHNS_WEB_TOKEN"
WEB_TOKEN_PREVIOUS_ENV = "MINIHNS_WEB_TOKEN_PREVIOUS"
SERVICE_TOKEN_ENV = "MINIHNS_HOST_TOKEN"
DEFAULT_WEB_PORT = 19420
API_PREFIX = "/api"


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
    if parse_upstream(args.upstream) is None:
        return f"--upstream 只接受 scheme://host[:port]，收到 {args.upstream}"
    cert = args.tls_cert
    key = args.tls_key
    if (cert is None) != (key is None):
        return "--tls-cert 与 --tls-key 必须成对给出"
    if not is_loopback_host(host) and cert is None:
        return "非 loopback 绑定必须开启 TLS（--tls-cert 与 --tls-key 成对给出，不回退明文）"
    return None


def create_app(*, upstream: str, tokens: tuple[str, ...], service_token: str) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.api_route(
        "/{path:path}",
        methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    )
    async def dispatch(request: Request, path: str) -> Response:
        del path
        return Response(status_code=404)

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


async def _serve(
    *,
    args: argparse.Namespace,
    upstream: str,
    tokens: tuple[str, ...],
    service_token: str,
) -> int:
    sock = _bind(args.host, args.port)
    if isinstance(sock, str):
        return _report_failure(
            "INVALID_ARGUMENT",
            f"--host {args.host} --port {args.port} 绑定失败：{sock}",
            EXIT_INVALID_ARGUMENT,
        )
    app = create_app(upstream=upstream, tokens=tokens, service_token=service_token)
    config = uvicorn.Config(
        app,
        log_level="warning",
        lifespan="on",
        ssl_certfile=args.tls_cert,
        ssl_keyfile=args.tls_key,
    )
    scheme = "https" if args.tls_cert is not None else "http"
    sys.stderr.write(f"web 监听 {scheme}://{args.host}:{args.port} -> {upstream}\n")
    server = uvicorn.Server(config)
    try:
        await server.serve(sockets=[sock])
    finally:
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
    del static_root, trusted  # 后续切片接入托管与栅栏
    upstream = parse_upstream(args.upstream)
    assert upstream is not None
    return asyncio.run(
        _serve(args=args, upstream=upstream, tokens=tokens, service_token=service_token)
    )


__all__ = ["API_PREFIX", "DEFAULT_WEB_PORT", "create_app", "web_main"]
