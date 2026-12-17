"""seam ⑤：provider transport 的 TLS 判据——本地自签名证书服务，真实 TCP 请求。

判据钉「值」：默认仍然校验证书；自签名要用显式开关；有 CA 时优先用 CA；
`http://` 端点完全不受这三个值影响。证书是 `tests/fixtures/tls/` 里的固定材料，
测试不依赖 openssl 命令行，也不连外网。
"""

from __future__ import annotations

import asyncio
import json
import ssl
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, ClassVar

import pytest

from mini_harness.events.fold import Message
from mini_harness.provider.contract import ProviderFailure
from mini_harness.provider.openai_compat import (
    ModelList,
    ModelListFailure,
    OpenAICompatProvider,
    fetch_models,
    validate_ca_bundle,
)
from mini_harness.session.assembly import AssemblyRequest, Failure, assemble

_FIXTURES = Path(__file__).parent / "fixtures" / "tls"
_SERVER_CERT = _FIXTURES / "server.crt"
_SERVER_KEY = _FIXTURES / "server.key"
_OTHER_CA = _FIXTURES / "other-ca.crt"

_OK_BODY: dict[str, Any] = {
    "id": "chatcmpl-tls",
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "tls-ok", "tool_calls": []},
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5},
}


class _Handler(BaseHTTPRequestHandler):
    """最小 OpenAI 兼容端点：`/v1/models` 与 `/v1/chat/completions`。"""

    seen: ClassVar[list[str]] = []

    def _json(self, payload: object, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        _Handler.seen.append(self.path)
        if self.path != "/v1/models":
            self.send_error(404)
            return
        self._json({"data": [{"id": "m1"}, {"id": "m2"}]})

    def do_POST(self) -> None:
        _Handler.seen.append(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        self._json(_OK_BODY)

    def log_message(self, *_args: object) -> None:
        return


class _Server(ThreadingHTTPServer):
    """握手被客户端拒绝是判据本身，不要把 traceback 打到测试输出里。"""

    def handle_error(self, request: object, client_address: object) -> None:
        return


@contextmanager
def _serve(*, tls: bool) -> Iterator[str]:
    server = _Server(("127.0.0.1", 0), _Handler)
    if tls:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(certfile=str(_SERVER_CERT), keyfile=str(_SERVER_KEY))
        server.socket = context.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    scheme = "https" if tls else "http"
    try:
        yield f"{scheme}://127.0.0.1:{server.server_address[1]}/v1"
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture(scope="module")
def plain_endpoint() -> Iterator[str]:
    with _serve(tls=False) as url:
        yield url


@pytest.fixture(scope="module")
def tls_endpoint() -> Iterator[str]:
    with _serve(tls=True) as url:
        yield url


def _provider(base_url: str, **kwargs: Any) -> OpenAICompatProvider:
    return OpenAICompatProvider(
        base_url=base_url,
        model="tls-model",
        api_key="sk-tls",
        timeout_s=5.0,
        **kwargs,
    )


async def _generate(provider: OpenAICompatProvider) -> Any:
    return await provider.generate([Message(role="user", content="你好")], [], asyncio.Event())


async def test_http_endpoint_succeeds_without_tls_flags(plain_endpoint: str) -> None:
    result = await _generate(_provider(plain_endpoint))
    assert not isinstance(result, ProviderFailure)
    assert result.content == "tls-ok"


async def test_https_with_custom_ca_succeeds(tls_endpoint: str) -> None:
    result = await _generate(_provider(tls_endpoint, ca_bundle=str(_SERVER_CERT)))
    assert not isinstance(result, ProviderFailure)
    assert result.content == "tls-ok"


async def test_https_self_signed_fails_when_verification_is_on(tls_endpoint: str) -> None:
    result = await _generate(_provider(tls_endpoint))
    assert isinstance(result, ProviderFailure)
    assert result.code == "PROVIDER_TRANSPORT"
    assert "CERTIFICATE_VERIFY_FAILED" in result.detail


async def test_https_self_signed_succeeds_with_insecure_switch(tls_endpoint: str) -> None:
    result = await _generate(_provider(tls_endpoint, allow_insecure_tls=True))
    assert not isinstance(result, ProviderFailure)
    assert result.content == "tls-ok"


async def test_ca_takes_precedence_over_insecure_switch(tls_endpoint: str) -> None:
    # 两个开关同时给：CA 不是签发这张证书的那一份，仍然失败——证明没有退化成「跳过校验」。
    result = await _generate(
        _provider(tls_endpoint, allow_insecure_tls=True, ca_bundle=str(_OTHER_CA))
    )
    assert isinstance(result, ProviderFailure)
    assert result.code == "PROVIDER_TRANSPORT"


async def test_models_uses_the_same_tls_flags(tls_endpoint: str) -> None:
    blocked = await fetch_models(base_url=tls_endpoint, api_key="sk", proxy=None)
    assert isinstance(blocked, ModelListFailure)
    assert "失败" in blocked.detail

    by_ca = await fetch_models(
        base_url=tls_endpoint, api_key="sk", proxy=None, ca_bundle=str(_SERVER_CERT)
    )
    assert isinstance(by_ca, ModelList)
    assert by_ca.models == ("m1", "m2")

    by_switch = await fetch_models(
        base_url=tls_endpoint, api_key="sk", proxy=None, allow_insecure_tls=True
    )
    assert isinstance(by_switch, ModelList)
    assert by_switch.models == ("m1", "m2")


def test_validate_ca_bundle_rejects_missing_and_broken_files(tmp_path: Path) -> None:
    missing = tmp_path / "nope.crt"
    assert validate_ca_bundle(str(missing)) is not None
    broken = tmp_path / "broken.crt"
    broken.write_text("not a pem", encoding="utf-8")
    assert validate_ca_bundle(str(broken)) is not None
    assert validate_ca_bundle(str(_SERVER_CERT)) is None


async def test_missing_ca_is_a_failure_result_instead_of_a_crash(tmp_path: Path) -> None:
    # 直接构造 provider（绕过装配期校验）也不能抛未捕获异常：不变量 B 的失败也是结果。
    provider = _provider("https://127.0.0.1:9/v1", ca_bundle=str(tmp_path / "missing.crt"))
    result = await _generate(provider)
    assert isinstance(result, ProviderFailure)
    assert result.code == "PROVIDER_TRANSPORT"

    listed = await fetch_models(
        base_url="https://127.0.0.1:9/v1",
        api_key="sk",
        proxy=None,
        ca_bundle=str(tmp_path / "missing.crt"),
    )
    assert isinstance(listed, ModelListFailure)


def _request(tmp_path: Path, base_url: str, **overrides: Any) -> AssemblyRequest:
    values: dict[str, Any] = {
        "workspace": str(tmp_path),
        "session_dir": str(tmp_path / "sessions"),
        "provider": "openai",
        "base_url": base_url,
        "model": "tls-model",
        "api_key_env": "MINIHNS_TLS_TEST_KEY",
    }
    values.update(overrides)
    return AssemblyRequest(**values)


async def test_assembled_provider_receives_the_tls_switch(
    tls_endpoint: str, tmp_path: Path
) -> None:
    # 装配链路（AssemblyRequest → build_provider）也必须把开关带到 transport。
    prepared = assemble(
        _request(tmp_path, tls_endpoint, allow_insecure_tls=True),
        {"MINIHNS_TLS_TEST_KEY": "sk-tls"},
    )
    assert not isinstance(prepared, Failure)
    result = await prepared.provider.generate(
        [Message(role="user", content="你好")], [], asyncio.Event()
    )
    assert not isinstance(result, ProviderFailure)
    assert result.content == "tls-ok"

    refused = assemble(_request(tmp_path, tls_endpoint), {"MINIHNS_TLS_TEST_KEY": "sk-tls"})
    assert not isinstance(refused, Failure)
    failed = await refused.provider.generate(
        [Message(role="user", content="你好")], [], asyncio.Event()
    )
    assert isinstance(failed, ProviderFailure)
    assert failed.code == "PROVIDER_TRANSPORT"
