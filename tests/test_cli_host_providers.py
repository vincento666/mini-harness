"""seam ⑥：宿主侧 provider 的加法面（0600 存 token、不回显、模型列表、会话引用）。

判据钉「值」：文件权限 0600、响应里不出现 token 原文、`/models` 用宿主存的 token、
会话开始前装配到同一端点、拉取失败回落静态列表。预设的 `/models` 走真实端点，测试里
只对自定义端点起本地桩，避免门禁联网。
"""

from __future__ import annotations

import json
import os
import stat
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar

import httpx
import pytest

from mini_harness.cli.provider_store import ProviderRecord, ProviderStore, static_models
from test_cli_host import (
    HOST_TOKEN,
    _free_port,
    _headers,
    _start_host,
    _stop,
    _wait_for_health,
    _wait_until_idle,
)

SECRET = "sk-provider-secret-123456"


class _ModelsHandler(BaseHTTPRequestHandler):
    """最小 `/v1/models`：记录 Authorization 头，回两条固定模型。"""

    seen: ClassVar[list[str]] = []

    def do_GET(self) -> None:
        _ModelsHandler.seen.append(self.headers.get("Authorization", ""))
        if self.path != "/v1/models":
            self.send_error(404)
            return
        body = json.dumps({"data": [{"id": "m1"}, {"id": "m2"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args: object) -> None:
        return


@pytest.fixture(scope="module")
def stub_models() -> str:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _ModelsHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    server.shutdown()
    server.server_close()


class _ChatHandler(BaseHTTPRequestHandler):
    """最小 `/v1/chat/completions`：记下 Authorization 与 model，回一条回答。"""

    seen: ClassVar[list[tuple[str, str]]] = []

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        body = json.loads(raw) if raw else {}
        _ChatHandler.seen.append(
            (self.headers.get("Authorization", ""), str(body.get("model", "")))
        )
        if body.get("stream") is True:
            chunk = {
                "id": "s1",
                "object": "chat.completion.chunk",
                "created": 0,
                "model": body.get("model", ""),
                "choices": [{"index": 0, "delta": {"content": "B 的回答"}, "finish_reason": None}],
            }
            stop = {
                "id": "s1",
                "object": "chat.completion.chunk",
                "created": 0,
                "model": body.get("model", ""),
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            }
            payload = (
                f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
                f"data: {json.dumps(stop, ensure_ascii=False)}\n\n"
                "data: [DONE]\n\n"
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    def log_message(self, *_args: object) -> None:
        return


@pytest.fixture
def chat_stub() -> Iterator[str]:
    _ChatHandler.seen = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _ChatHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    root = tmp_path_factory.mktemp("providers")
    (root / "ws").mkdir()
    config = root / "config"
    port = _free_port()
    previous = os.environ.get("MINIHNS_CONFIG_DIR")
    os.environ["MINIHNS_CONFIG_DIR"] = str(config)
    try:
        process = _start_host(
            root,
            port,
            HOST_TOKEN,
            "--session-dir",
            str(root / "sessions"),
            "--allow-auto-approval",
        )
        _wait_for_health(port)
    finally:
        if previous is None:
            os.environ.pop("MINIHNS_CONFIG_DIR", None)
        else:
            os.environ["MINIHNS_CONFIG_DIR"] = previous
    yield SimpleNamespace(root=root, port=port, config=config)
    _stop(process)


@pytest.fixture
def client(host: SimpleNamespace) -> httpx.Client:
    with httpx.Client(
        trust_env=False, base_url=f"http://127.0.0.1:{host.port}", timeout=10.0
    ) as opened:
        yield opened


def _save(client: httpx.Client, **body: object) -> dict[str, object]:
    response = client.post("/providers", headers=_headers(), json=body)
    assert response.status_code in (200, 201), response.text
    return response.json()["provider"]


def _providers(client: httpx.Client) -> dict[str, object]:
    response = client.get("/providers", headers=_headers())
    assert response.status_code == 200
    return response.json()


def _custom(client: httpx.Client, stub_models: str, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "mode": "custom",
        "base_url": stub_models,
        "model": "stub-model",
        "token": SECRET,
    }
    body.update(overrides)
    return _save(client, **body)


def test_preset_saves_token_host_side_only(client: httpx.Client, host: SimpleNamespace) -> None:
    response = client.post(
        "/providers",
        headers=_headers(),
        json={"mode": "preset", "preset": "deepseek", "token": SECRET},
    )
    assert response.status_code == 201
    provider = response.json()["provider"]
    assert provider["base_url"] == "https://api.deepseek.com"
    assert provider["model"] == "deepseek-chat"
    assert provider["has_token"] is True
    # token 不回显：保存与列表响应里都没有原文。
    assert SECRET not in response.text
    listed = client.get("/providers", headers=_headers())
    assert SECRET not in listed.text
    assert listed.json()["default_provider_id"] == provider["id"]
    # 宿主侧是 0600 文件：token 在里面，目录 0700。Windows 没有 POSIX 权限位
    # （`stat` 只报只读位），那边的判据退化成「文件在且内容正确」——ACL 是 S4 的事。
    store = host.config / "providers.json"
    if os.name == "posix":
        assert stat.S_IMODE(store.stat().st_mode) == 0o600
        assert stat.S_IMODE(host.config.stat().st_mode) == 0o700
    assert SECRET in store.read_text(encoding="utf-8")


def test_replacing_without_token_keeps_it_and_delete_clears_it(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    token = f"{SECRET}-delete"
    provider = _save(client, mode="preset", preset="openai", token=token)
    replaced = _save(client, id=provider["id"], mode="preset", preset="deepseek")
    assert replaced["id"] == provider["id"]
    assert replaced["has_token"] is True
    assert replaced["model"] == "deepseek-chat"

    deleted = client.delete(f"/providers/{provider['id']}", headers=_headers())
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] == provider["id"]
    remaining = _providers(client)
    assert provider["id"] not in {item["id"] for item in remaining["providers"]}
    assert token not in (host.config / "providers.json").read_text(encoding="utf-8")


def test_custom_mode_needs_base_url_and_model(client: httpx.Client) -> None:
    response = client.post(
        "/providers", headers=_headers(), json={"mode": "custom", "base_url": "http://x"}
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"
    unknown = client.post("/providers", headers=_headers(), json={"mode": "preset", "secret": "x"})
    assert unknown.status_code == 400


def test_models_uses_stored_token_and_persists_first_model(
    client: httpx.Client, stub_models: str
) -> None:
    provider = _custom(client, stub_models, model="not-in-list")
    _ModelsHandler.seen.clear()

    response = client.post(f"/providers/{provider['id']}/models", headers=_headers())
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "remote"
    assert body["models"] == ["m1", "m2"]
    assert body["provider"]["model"] == "m1"
    assert SECRET not in response.text
    assert _ModelsHandler.seen == [f"Bearer {SECRET}"]

    listed = _providers(client)
    stored = next(item for item in listed["providers"] if item["id"] == provider["id"])
    assert stored["model"] == "m1"


def test_models_failure_falls_back_to_static_list(client: httpx.Client) -> None:
    closed = f"http://127.0.0.1:{_free_port()}/v1"
    provider = _save(client, mode="custom", base_url=closed, model="local-model")
    assert provider["has_token"] is False

    response = client.post(f"/providers/{provider['id']}/models", headers=_headers())
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "static"
    assert body["models"] == ["local-model"]
    assert body["provider"]["model"] == "local-model"
    assert "回落" in body["detail"]


def test_preset_static_list_is_the_preset_models() -> None:
    record = ProviderRecord(
        id="abc",
        mode="preset",
        preset="openrouter",
        provider="openrouter",
        base_url="https://openrouter.ai/api/v1",
        model="qwen/qwen4-35b-a3b",
        proxy="",
        token="sk",
    )
    assert static_models(record) == ("qwen/qwen4-35b-a3b",)


def test_broken_store_reads_as_empty(tmp_path: Path) -> None:
    store = ProviderStore(tmp_path)
    assert store.load() == ((), None)
    store.path.write_text("{not json", encoding="utf-8")
    assert store.load() == ((), None)


def test_set_default_model(client: httpx.Client, stub_models: str) -> None:
    provider = _custom(client, stub_models)
    response = client.post(
        f"/providers/{provider['id']}/default", headers=_headers(), json={"model": "m2"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["default_provider_id"] == provider["id"]
    assert body["provider"]["model"] == "m2"
    empty = client.post(
        f"/providers/{provider['id']}/default", headers=_headers(), json={"model": "  "}
    )
    assert empty.status_code == 400


def test_unknown_provider_is_404(client: httpx.Client) -> None:
    for method, path in (
        ("POST", "/providers/nope/models"),
        ("POST", "/providers/nope/default"),
        ("DELETE", "/providers/nope"),
    ):
        response = client.request(method, path, headers=_headers(), json={})
        assert response.status_code == 404, (method, path)
        assert response.json()["error"]["code"] == "PROVIDER_NOT_FOUND"


def test_session_references_stored_provider_without_raw_token(
    client: httpx.Client, stub_models: str, host: SimpleNamespace
) -> None:
    provider = _custom(client, stub_models, model="m1")
    response = client.post(
        "/sessions",
        headers=_headers(),
        json={
            "provider_id": provider["id"],
            "workspace": str(host.root / "ws"),
            "sandbox": "workspace-write",
            "approval": "ask",
        },
    )
    assert response.status_code == 201, response.text
    session_id = response.json()["session_id"]
    log = (host.root / "sessions" / f"{session_id}.jsonl").read_text(encoding="utf-8")
    start = next(
        json.loads(line) for line in log.splitlines() if json.loads(line)["type"] == "session/start"
    )
    assert start["payload"]["provider"] == "openai"
    assert start["payload"]["base_url"] == stub_models
    assert start["payload"]["model"] == "m1"
    # 日志里只出现环境变量的名字，没有密钥值。
    assert start["payload"]["api_key_env"] == "MINIHNS_PROVIDER_TOKEN"
    # 原始 token 既不进请求体也不进日志。
    assert SECRET not in log


def test_session_switches_model_with_the_stored_provider_token(
    client: httpx.Client, stub_models: str, host: SimpleNamespace
) -> None:
    """provider 记录建的会话切模型：沿用建会话时注入的 token，不要求进程环境里有它。"""
    provider = _custom(client, stub_models, model="m1")
    workspace = host.root / "switch-ws"
    workspace.mkdir()
    created = client.post(
        "/sessions",
        headers=_headers(),
        json={"provider_id": provider["id"], "workspace": str(workspace), "approval": "auto"},
    )
    assert created.status_code == 201, created.text
    session_id = created.json()["session_id"]
    try:
        switched = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={"provider": "openai", "model": "m2", "base_url": stub_models},
        )

        assert switched.status_code == 200, switched.text
        assert switched.json()["selection"]["model"] == "m2"
        assert switched.json()["selection"]["api_key_env"] == "MINIHNS_PROVIDER_TOKEN"
        assert SECRET not in switched.text
    finally:
        client.delete(f"/sessions/{session_id}", headers=_headers())


def test_switching_to_another_base_url_does_not_borrow_the_stored_token(
    client: httpx.Client, stub_models: str, host: SimpleNamespace
) -> None:
    """跨端点切换不借本会话的 token：只给了新 base_url 时按缺密钥拒绝，不发出去。"""
    provider = _custom(client, stub_models, model="m1")
    workspace = host.root / "borrow-ws"
    workspace.mkdir()
    created = client.post(
        "/sessions",
        headers=_headers(),
        json={"provider_id": provider["id"], "workspace": str(workspace), "approval": "auto"},
    )
    assert created.status_code == 201, created.text
    session_id = created.json()["session_id"]
    try:
        switched = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={
                "provider": "openai",
                "model": "m2",
                "base_url": "http://127.0.0.1:9/other/v1",
            },
        )

        assert switched.status_code == 400, switched.text
        assert switched.json()["error"]["code"] == "MODEL_UNAVAILABLE"
        assert SECRET not in switched.text
    finally:
        client.delete(f"/sessions/{session_id}", headers=_headers())


def test_switching_to_a_preset_provider_uses_the_saved_token(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    """跨到预设 provider（openrouter）：记录里有 token 就用它，不再要求进程环境变量。"""
    provider = _save(client, mode="preset", preset="openrouter", token=SECRET)
    fixture = host.root / "openrouter-turns.json"
    fixture.write_text(
        json.dumps([{"content": "好", "finish_reason": "stop"}], ensure_ascii=False),
        encoding="utf-8",
    )
    workspace = host.root / "openrouter-ws"
    workspace.mkdir()
    created = client.post(
        "/sessions",
        headers=_headers(),
        json={
            "provider": "mock",
            "fixture": str(fixture),
            "workspace": str(workspace),
            "approval": "auto",
        },
    )
    assert created.status_code == 201, created.text
    session_id = created.json()["session_id"]
    try:
        switched = client.post(
            f"/sessions/{session_id}/model",
            headers=_headers(),
            json={
                "provider": "openrouter",
                "model": provider["model"],
                "base_url": "https://openrouter.ai/api/v1",
            },
        )

        assert switched.status_code == 200, switched.text
        assert switched.json()["selection"]["api_key_env"] == "MINIHNS_PROVIDER_TOKEN"
        assert SECRET not in switched.text
    finally:
        client.delete(f"/sessions/{session_id}", headers=_headers())


def test_cross_provider_switch_sends_the_target_record_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, chat_stub: str
) -> None:
    """跨 provider 换端点：下一轮带的是目标记录的 token，不是原 provider 的。"""
    token_a = "sk-token-a-not-the-target"
    token_b = "sk-token-b-target"
    config = tmp_path / "config"
    config.mkdir()
    (config / "providers.json").write_text(
        json.dumps(
            {
                "version": 1,
                "default_id": "recA",
                "providers": [
                    {
                        "id": "recA",
                        "mode": "custom",
                        "preset": "",
                        "provider": "openai",
                        "base_url": "http://127.0.0.1:9/v1",
                        "model": "model-a",
                        "proxy": "",
                        "token": token_a,
                    },
                    {
                        "id": "recB",
                        "mode": "preset",
                        "preset": "openrouter",
                        "provider": "openrouter",
                        "base_url": chat_stub,
                        "model": "model-b",
                        "proxy": "",
                        "token": token_b,
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("MINIHNS_CONFIG_DIR", str(config))
    workspace = tmp_path / "ws"
    workspace.mkdir()
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(tmp_path / "sessions"),
        "--allow-auto-approval",
    )
    _wait_for_health(port)
    try:
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as client:
            created = client.post(
                "/sessions",
                headers=_headers(),
                json={
                    "provider_id": "recA",
                    "workspace": str(workspace),
                    "approval": "auto",
                },
            )
            assert created.status_code == 201, created.text
            session_id = created.json()["session_id"]
            switched = client.post(
                f"/sessions/{session_id}/model",
                headers=_headers(),
                json={"provider": "openrouter", "model": "model-b", "base_url": chat_stub},
            )
            assert switched.status_code == 200, switched.text
            assert switched.json()["selection"]["api_key_env"] == "MINIHNS_PROVIDER_TOKEN"
            assert token_a not in switched.text and token_b not in switched.text

            client.post(
                f"/sessions/{session_id}/messages",
                headers=_headers(),
                json={"content": "切过去问一句"},
            )
            _wait_until_idle(client, session_id)

            assert _ChatHandler.seen == [(f"Bearer {token_b}", "model-b")]
            log = (tmp_path / "sessions" / f"{session_id}.jsonl").read_text(encoding="utf-8")
            assert token_a not in log
            assert token_b not in log
    finally:
        _stop(process)


def test_session_rejects_provider_conflicts_and_unknown_id(client: httpx.Client) -> None:
    conflict = client.post(
        "/sessions",
        headers=_headers(),
        json={"provider_id": "x", "model": "y"},
    )
    assert conflict.status_code == 400
    assert "互斥" in conflict.json()["error"]["detail"]
    unknown = client.post("/sessions", headers=_headers(), json={"provider_id": "nope"})
    assert unknown.status_code == 400
    assert "没有 provider" in unknown.json()["error"]["detail"]


# --- composer-attachments-vision：视觉能力的两条 provider 配置链路 ---


def test_vision_is_persisted_and_echoed_for_presets_and_custom(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    """两条链路都要能带 vision：预设与自定义、保存响应与列表与磁盘三处一致。"""
    preset = _save(client, mode="preset", preset="deepseek", token=SECRET, vision=True)
    custom = _custom(client, "http://127.0.0.1:9/v1", vision=True)

    assert preset["vision"] is True
    assert custom["vision"] is True
    listed = {item["id"]: item for item in _providers(client)["providers"]}
    assert listed[preset["id"]]["vision"] is True
    assert listed[custom["id"]]["vision"] is True
    stored = json.loads((host.config / "providers.json").read_text(encoding="utf-8"))
    records = {item["id"]: item for item in stored["providers"]}
    assert records[preset["id"]]["vision"] is True
    assert records[custom["id"]]["vision"] is True


def test_editing_without_vision_keeps_the_saved_value(
    client: httpx.Client, stub_models: str
) -> None:
    provider = _custom(client, stub_models, vision=True)

    replaced = _save(client, id=provider["id"], mode="custom", base_url=stub_models, model="m1")

    assert replaced["vision"] is True


def test_vision_must_be_a_boolean(client: httpx.Client) -> None:
    response = client.post(
        "/providers",
        headers=_headers(),
        json={"mode": "preset", "preset": "deepseek", "token": SECRET, "vision": "yes"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_ARGUMENT"


def test_an_old_record_without_vision_reads_false(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    """旧配置缺 `vision` 视为 false，不报错；写回时才补齐这个键。"""
    (host.config / "providers.json").write_text(
        json.dumps(
            {
                "version": 1,
                "default_id": "legacy",
                "providers": [
                    {
                        "id": "legacy",
                        "mode": "custom",
                        "preset": "",
                        "provider": "openai",
                        "base_url": "http://127.0.0.1:9/v1",
                        "model": "m1",
                        "proxy": "",
                        "token": "",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    listed = _providers(client)
    legacy = next(item for item in listed["providers"] if item["id"] == "legacy")
    assert legacy["vision"] is False

    # 写回时补齐这个键：旧记录不会因为缺字段而被后续编辑丢掉视觉位。
    _save(client, mode="preset", preset="deepseek", token=SECRET, vision=False)
    rewritten = json.loads((host.config / "providers.json").read_text(encoding="utf-8"))
    assert all("vision" in item for item in rewritten["providers"])


def test_provider_vision_reaches_the_session_snapshot(
    client: httpx.Client, host: SimpleNamespace, stub_models: str
) -> None:
    """创建会话时从 provider 记录注入 vision：预设与自定义都进 `session/start.payload`。"""
    custom = _custom(client, stub_models, vision=True)
    preset = _save(client, mode="preset", preset="deepseek", token=SECRET, vision=True)

    for provider in (custom, preset):
        created = client.post(
            "/sessions",
            headers=_headers(),
            json={"provider_id": provider["id"], "workspace": str(host.root / "ws")},
        )
        assert created.status_code == 201, created.text
        session_id = created.json()["session_id"]
        log = (host.root / "sessions" / f"{session_id}.jsonl").read_text(encoding="utf-8")
        start = next(json.loads(line) for line in log.splitlines() if '"session/start"' in line)
        assert start["payload"]["vision"] is True
        client.delete(f"/sessions/{session_id}", headers=_headers())


def test_the_effort_is_persisted_and_binds_into_the_next_session(
    client: httpx.Client, host: SimpleNamespace
) -> None:
    """强度跟 provider 记录走：列表/磁盘都留着，创建会话时进 `session/start.payload`。"""
    saved = _save(client, mode="preset", preset="deepseek", token=SECRET, reasoning_effort="low")

    assert saved["reasoning_effort"] == "low"
    listed = {item["id"]: item for item in _providers(client)["providers"]}
    assert listed[saved["id"]]["reasoning_effort"] == "low"
    stored = json.loads((host.config / "providers.json").read_text(encoding="utf-8"))
    on_disk = {item["id"]: item for item in stored["providers"]}
    assert on_disk[saved["id"]]["reasoning_effort"] == "low"

    created = client.post(
        "/sessions",
        headers=_headers(),
        json={"provider_id": saved["id"], "workspace": str(host.root / "ws")},
    )
    assert created.status_code == 201, created.text
    session_id = created.json()["session_id"]
    log = (host.root / "sessions" / f"{session_id}.jsonl").read_text(encoding="utf-8")
    start = next(json.loads(line) for line in log.splitlines() if '"session/start"' in line)
    assert start["payload"]["reasoning_effort"] == "low"
    client.delete(f"/sessions/{session_id}", headers=_headers())


def test_editing_without_effort_keeps_it_and_garbage_is_rejected(client: httpx.Client) -> None:
    provider = _save(client, mode="preset", preset="deepseek", token=SECRET, reasoning_effort="max")

    replaced = _save(client, id=provider["id"], mode="preset", preset="deepseek")
    assert replaced["reasoning_effort"] == "max"

    rejected = client.post(
        "/providers",
        headers=_headers(),
        json={"mode": "preset", "preset": "deepseek", "token": SECRET, "reasoning_effort": "ultra"},
    )
    assert rejected.status_code == 400
    assert rejected.json()["error"]["code"] == "INVALID_ARGUMENT"
