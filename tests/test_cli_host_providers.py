"""seam ⑥：宿主侧 provider 的加法面（受管凭据、不回显、模型列表、会话引用、热更新）。

判据钉「值」：凭据文件权限 0600/0700、`providers.json` 里没有 token、响应里不出现 token
原文、`/models` 用宿主存的 token、会话开始前装配到同一端点且只带变量名、切模型时重新解析
密钥、拉取失败回落静态列表。预设的 `/models` 走真实端点，测试里只对自定义端点起本地桩。
"""

from __future__ import annotations

import json
import os
import stat
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar

import httpx
import pytest

from mini_harness.cli.provider_store import (
    PROVIDERS_FILE,
    ProviderRecord,
    ProviderStore,
    static_models,
)
from mini_harness.credentials import Credentials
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
SECOND_SECRET = "sk-provider-secret-654321"

_PUBLIC_KEYS = {
    "id",
    "mode",
    "preset",
    "provider",
    "base_url",
    "model",
    "proxy",
    "vision",
    "reasoning_effort",
    "has_token",
    "default",
}

_STOP_BODY = {
    "id": "chatcmpl-1",
    "choices": [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "完成", "tool_calls": []},
            "finish_reason": "stop",
        }
    ],
    "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5},
}


class _ChatHandler(BaseHTTPRequestHandler):
    """最小 chat completions：记下 Authorization 与 model，回固定 stop。"""

    seen: ClassVar[list[tuple[str, str]]] = []

    def do_POST(self) -> None:
        length = int(self.headers.get("content-length", "0"))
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
            return
        payload = json.dumps(_STOP_BODY).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_args: object) -> None:
        return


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


@pytest.fixture(scope="module")
def stub_chat() -> str:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _ChatHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    server.shutdown()
    server.server_close()


def _credentials_path(host: SimpleNamespace) -> Path:
    """host 子进程的 `$MINIHNS_HOME`：黑盒 helper 默认把它放成 cwd 下的临时目录。"""
    return host.root / ".minihns-home" / ".credentials.yaml"


def _providers_path(host: SimpleNamespace) -> Path:
    return host.config / PROVIDERS_FILE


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
    # 密钥住受管凭据文件：0600/0700，`providers.json` 是 v2 且没有 token。
    # Windows 没有 POSIX 权限位（`stat` 只报只读位），那边的判据退化成「文件在且内容正确」。
    credentials = _credentials_path(host)
    store = _providers_path(host)
    if os.name == "posix":
        assert stat.S_IMODE(credentials.stat().st_mode) == 0o600
        assert stat.S_IMODE(credentials.parent.stat().st_mode) == 0o700
        assert stat.S_IMODE(store.stat().st_mode) == 0o600
        assert stat.S_IMODE(host.config.stat().st_mode) == 0o700
    credentials_text = credentials.read_text(encoding="utf-8")
    assert "DEEPSEEK_API_KEY" in credentials_text
    assert SECRET in credentials_text
    store_text = store.read_text(encoding="utf-8")
    assert SECRET not in store_text
    assert json.loads(store_text)["version"] == 2
    assert "token" not in json.loads(store_text)["providers"][0]


def test_public_shape_is_eleven_keys(
    client: httpx.Client, stub_models: str, host: SimpleNamespace
) -> None:
    provider = _custom(client, stub_models, token=SECOND_SECRET)
    listed = _providers(client)

    assert set(provider) == _PUBLIC_KEYS
    assert all(set(item) == _PUBLIC_KEYS for item in listed["providers"])
    assert SECOND_SECRET not in json.dumps(listed, ensure_ascii=False)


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
    assert token not in _providers_path(host).read_text(encoding="utf-8")
    assert token not in _credentials_path(host).read_text(encoding="utf-8")


def test_delete_keeps_a_shared_credential(client: httpx.Client, host: SimpleNamespace) -> None:
    shared = f"{SECRET}-shared"
    first = _save(client, mode="preset", preset="deepseek", token=shared)
    second = _save(client, mode="preset", preset="deepseek", token=shared)

    client.delete(f"/providers/{first['id']}", headers=_headers())

    credentials = Credentials(environ={"MINIHNS_HOME": str(host.root / ".minihns-home")})
    assert credentials.resolve("DEEPSEEK_API_KEY") == shared
    remaining = _providers(client)
    assert second["id"] in {item["id"] for item in remaining["providers"]}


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
        api_key_env="OPENROUTER_API_KEY",
    )
    assert static_models(record) == ("qwen/qwen4-35b-a3b",)


def test_broken_store_reads_as_empty(tmp_path: Path) -> None:
    store = ProviderStore(tmp_path)
    assert store.load() == ((), None)
    store.path.write_text("{not json", encoding="utf-8")
    assert store.load() == ((), None)


def test_v1_store_still_reads_its_inline_token(tmp_path: Path) -> None:
    """旧 `providers.json`（v1，内联 token）仍可读：迁移不是这个 change 的前置条件。"""
    store = ProviderStore(tmp_path, credentials=Credentials(environ={}, home=tmp_path / "home"))
    store.path.write_text(
        json.dumps(
            {
                "version": 1,
                "default_id": "old",
                "providers": [
                    {
                        "id": "old",
                        "mode": "preset",
                        "preset": "deepseek",
                        "provider": "deepseek",
                        "base_url": "https://api.deepseek.com",
                        "model": "deepseek-chat",
                        "proxy": "",
                        "token": "sk-v1-inline",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    records, default_id = store.load()

    assert default_id == "old"
    assert records[0].api_key_env == "DEEPSEEK_API_KEY"
    assert store.has_token(records[0]) is True
    assert store.credential_value(records[0]) == "sk-v1-inline"


def test_invalid_save_bodies_are_rejected(client: httpx.Client) -> None:
    for body, code in (
        ({"mode": "nope"}, "INVALID_ARGUMENT"),
        ({"mode": "preset", "preset": "nope", "token": SECRET}, "INVALID_ARGUMENT"),
        (
            {"id": "nope", "mode": "custom", "base_url": "http://127.0.0.1:9/v1", "model": "m"},
            "PROVIDER_NOT_FOUND",
        ),
        (
            {"mode": "custom", "base_url": "http://127.0.0.1:9/v1", "model": "m", "proxy": "a b"},
            "INVALID_ARGUMENT",
        ),
        ({"mode": "custom", "base_url": "ftp://127.0.0.1/v1", "model": "m"}, "INVALID_ARGUMENT"),
        ({"mode": "preset", "preset": "deepseek", "token": 1}, "INVALID_ARGUMENT"),
    ):
        response = client.post("/providers", headers=_headers(), json=body)
        assert response.status_code in (400, 404), body
        assert response.json()["error"]["code"] == code, body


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
    # 日志里只有变量名（宿主派生的那个），没有密钥值，也没有进程内注入用的旧变量名。
    expected_name = f"MINIHNS_PROVIDER_{provider['id'].upper()}_API_KEY"
    assert start["payload"]["api_key_env"] == expected_name
    assert "MINIHNS_PROVIDER_TOKEN" not in log
    # 原始 token 既不进请求体也不进日志。
    assert SECRET not in log
    client.delete(f"/sessions/{session_id}", headers=_headers())


def test_model_switch_picks_up_a_new_key_without_restart(
    client: httpx.Client, stub_chat: str, host: SimpleNamespace
) -> None:
    provider = _custom(client, stub_chat, model="m1", token=SECRET)
    created = client.post(
        "/sessions",
        headers=_headers(),
        json={
            "provider_id": provider["id"],
            "workspace": str(host.root / "ws"),
            "sandbox": "workspace-write",
            "approval": "ask",
        },
    )
    assert created.status_code == 201, created.text
    session_id = created.json()["session_id"]

    _ChatHandler.seen.clear()
    client.post(f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第一条"})
    _wait_until_idle(client, session_id)
    assert _ChatHandler.seen[-1] == (f"Bearer {SECRET}", "m1")

    # 宿主不重启：只把同一条 provider 的 token 换掉，再提交一次模型选择。
    _save(
        client,
        id=provider["id"],
        mode="custom",
        base_url=stub_chat,
        model="m1",
        token=SECOND_SECRET,
    )
    switched = client.post(
        f"/sessions/{session_id}/model",
        headers=_headers(),
        json={"provider": "openai", "model": "m1"},
    )
    assert switched.status_code == 200, switched.text

    _ChatHandler.seen.clear()
    client.post(f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第二条"})
    _wait_until_idle(client, session_id)
    assert _ChatHandler.seen[-1] == (f"Bearer {SECOND_SECRET}", "m1")

    log = (host.root / "sessions" / f"{session_id}.jsonl").read_text(encoding="utf-8")
    assert SECRET not in log
    assert SECOND_SECRET not in log
    client.delete(f"/sessions/{session_id}", headers=_headers())


def test_corrupt_credentials_is_500_and_creates_no_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / ".minihns-home"
    home.mkdir()
    (home / ".credentials.yaml").write_text(
        'refs:\n  MINIHNS_CORRUPT_TEST_KEY: "sk-corrupt"\n这不是键值对\n', encoding="utf-8"
    )
    os.chmod(home / ".credentials.yaml", 0o600)
    config = tmp_path / "config"
    config.mkdir()
    (config / PROVIDERS_FILE).write_text(
        json.dumps(
            {
                "version": 2,
                "default_id": "p1",
                "providers": [
                    {
                        "id": "p1",
                        "mode": "custom",
                        "preset": "",
                        "provider": "openai",
                        "base_url": "http://127.0.0.1:9/v1",
                        "model": "m1",
                        "proxy": "",
                        "api_key_env": "MINIHNS_CORRUPT_TEST_KEY",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("MINIHNS_CONFIG_DIR", str(config))
    workspace = tmp_path / "ws"
    workspace.mkdir()
    port = _free_port()
    process = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(tmp_path / "sessions"))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as isolated:
            response = isolated.post(
                "/sessions",
                headers=_headers(),
                json={
                    "provider_id": "p1",
                    "workspace": str(workspace),
                    "sandbox": "workspace-write",
                    "approval": "ask",
                },
            )
        assert response.status_code == 500, response.text
        assert response.json()["error"]["code"] == "CREDENTIALS_UNAVAILABLE"
        assert "sk-corrupt" not in response.text
        assert list((tmp_path / "sessions").glob("*.jsonl")) == []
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


def _write_v1_store(config: Path, records: list[dict[str, object]]) -> None:
    config.mkdir(parents=True, exist_ok=True)
    (config / PROVIDERS_FILE).write_text(
        json.dumps({"version": 1, "default_id": records[0]["id"], "providers": records}),
        encoding="utf-8",
    )


def _v1_record(provider_id: str, base_url: str, **overrides: object) -> dict[str, object]:
    record: dict[str, object] = {
        "id": provider_id,
        "mode": "custom",
        "preset": "",
        "provider": "openai",
        "base_url": base_url,
        "model": "m1",
        "proxy": "",
        "token": SECRET,
    }
    record.update(overrides)
    return record


def test_migration_moves_tokens_and_keeps_a_backup(tmp_path: Path) -> None:
    config = tmp_path / "config"
    home = tmp_path / "home"
    _write_v1_store(config, [_v1_record("p1", "http://127.0.0.1:9/v1")])
    store = ProviderStore(config, Credentials(environ={"MINIHNS_HOME": str(home)}))

    assert store.migrate() is None

    raw = json.loads((config / PROVIDERS_FILE).read_text(encoding="utf-8"))
    assert raw["version"] == 2
    assert all("token" not in item for item in raw["providers"])
    backup = json.loads((config / "providers.json.bak").read_text(encoding="utf-8"))
    assert backup["version"] == 1
    assert backup["providers"][0]["token"] == SECRET
    if os.name == "posix":
        assert stat.S_IMODE((config / "providers.json.bak").stat().st_mode) == 0o600
    records, _ = store.load()
    assert store.has_token(records[0]) is True
    assert store.credential_value(records[0]) == SECRET
    # 第二次启动已经是 v2：不再碰文件，也不重写 .bak。
    assert store.migrate() is None


def test_migration_conflict_leaves_v1_untouched(tmp_path: Path) -> None:
    config = tmp_path / "config"
    home = tmp_path / "home"
    _write_v1_store(
        config,
        [
            _v1_record("p1", "http://127.0.0.1:9/v1", api_key_env="SHARED_KEY", token=SECRET),
            _v1_record(
                "p2", "http://127.0.0.1:9/v1", api_key_env="SHARED_KEY", token=SECOND_SECRET
            ),
        ],
    )
    store = ProviderStore(config, Credentials(environ={"MINIHNS_HOME": str(home)}))

    failure = store.migrate()

    assert failure is not None
    assert failure.code == "CREDENTIALS_WRITE_FAILED"
    assert SECRET not in failure.detail
    assert json.loads((config / PROVIDERS_FILE).read_text(encoding="utf-8"))["version"] == 1
    assert not (config / "providers.json.bak").exists()
    assert not (home / ".credentials.yaml").exists()


def test_migration_write_failure_leaves_v1_untouched(tmp_path: Path) -> None:
    config = tmp_path / "config"
    _write_v1_store(config, [_v1_record("p1", "http://127.0.0.1:9/v1")])
    blocked_home = tmp_path / "home"
    blocked_home.write_text("不是目录", encoding="utf-8")
    store = ProviderStore(config, Credentials(environ={"MINIHNS_HOME": str(blocked_home)}))

    failure = store.migrate()

    assert failure is not None
    assert failure.code == "CREDENTIALS_WRITE_FAILED"
    assert json.loads((config / PROVIDERS_FILE).read_text(encoding="utf-8"))["version"] == 1
    assert not (config / "providers.json.bak").exists()


def test_host_startup_migrates_v1_and_serves_the_migrated_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stub_chat: str
) -> None:
    config = tmp_path / "config"
    _write_v1_store(config, [_v1_record("p1", stub_chat)])
    monkeypatch.setenv("MINIHNS_CONFIG_DIR", str(config))
    (tmp_path / "ws").mkdir()
    port = _free_port()
    process = _start_host(
        tmp_path,
        port,
        HOST_TOKEN,
        "--session-dir",
        str(tmp_path / "sessions"),
        "--allow-auto-approval",
    )
    try:
        _wait_for_health(port)
        raw = json.loads((config / PROVIDERS_FILE).read_text(encoding="utf-8"))
        assert raw["version"] == 2
        assert all("token" not in item for item in raw["providers"])
        assert (config / "providers.json.bak").exists()
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as isolated:
            created = isolated.post(
                "/sessions",
                headers=_headers(),
                json={
                    "provider_id": "p1",
                    "workspace": str(tmp_path / "ws"),
                    "sandbox": "workspace-write",
                    "approval": "ask",
                },
            )
            assert created.status_code == 201, created.text
    finally:
        _stop(process)


def test_custom_provider_without_a_token_uses_the_local_placeholder(
    client: httpx.Client, stub_chat: str, host: SimpleNamespace
) -> None:
    provider = _custom(client, stub_chat, model="m1", token="")

    created = client.post(
        "/sessions",
        headers=_headers(),
        json={
            "provider_id": provider["id"],
            "workspace": str(host.root / "ws"),
            "sandbox": "workspace-write",
            "approval": "ask",
        },
    )

    assert created.status_code == 201, created.text
    session_id = created.json()["session_id"]
    _ChatHandler.seen.clear()
    client.post(f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "你好"})
    _wait_until_idle(client, session_id)
    assert _ChatHandler.seen[-1] == ("Bearer local", "m1")
    client.delete(f"/sessions/{session_id}", headers=_headers())


def test_an_existing_session_picks_up_a_new_key_without_switching_model(
    client: httpx.Client, stub_chat: str, host: SimpleNamespace
) -> None:
    provider = _custom(client, stub_chat, model="m1", token=SECRET)
    created = client.post(
        "/sessions",
        headers=_headers(),
        json={
            "provider_id": provider["id"],
            "workspace": str(host.root / "ws"),
            "sandbox": "workspace-write",
            "approval": "ask",
        },
    )
    assert created.status_code == 201, created.text
    session_id = created.json()["session_id"]
    _ChatHandler.seen.clear()
    client.post(f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第一条"})
    _wait_until_idle(client, session_id)
    assert _ChatHandler.seen[-1] == (f"Bearer {SECRET}", "m1")

    # 不切模型、不重启：只改受管凭据文件，下一条请求就用新值（F4）。
    name = f"MINIHNS_PROVIDER_{provider['id'].upper()}_API_KEY"
    home = host.root / ".minihns-home"
    assert Credentials(environ={"MINIHNS_HOME": str(home)}).put(name, SECOND_SECRET) is None

    _ChatHandler.seen.clear()
    client.post(f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第二条"})
    _wait_until_idle(client, session_id)
    assert _ChatHandler.seen[-1] == (f"Bearer {SECOND_SECRET}", "m1")
    client.delete(f"/sessions/{session_id}", headers=_headers())


def test_resume_keeps_an_explicit_key_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stub_chat: str
) -> None:
    config = tmp_path / "config"
    config.mkdir()
    monkeypatch.setenv("MINIHNS_CONFIG_DIR", str(config))
    key_file = tmp_path / "keys.env"
    key_file.write_text("", encoding="utf-8")
    (tmp_path / "ws").mkdir()
    sessions = tmp_path / "sessions"
    port = _free_port()
    first = _start_host(
        tmp_path, port, HOST_TOKEN, "--session-dir", str(sessions), "--api-key-file", str(key_file)
    )
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as opened:
            provider = _custom(opened, stub_chat, model="m1", token="")
            name = f"MINIHNS_PROVIDER_{provider['id'].upper()}_API_KEY"
            key_file.write_text(f"{name}={SECOND_SECRET}\n", encoding="utf-8")
            created = opened.post(
                "/sessions",
                headers=_headers(),
                json={
                    "provider_id": provider["id"],
                    "workspace": str(tmp_path / "ws"),
                    "sandbox": "workspace-write",
                    "approval": "ask",
                },
            )
            assert created.status_code == 201, created.text
            session_id = created.json()["session_id"]
            _ChatHandler.seen.clear()
            opened.post(
                f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第一条"}
            )
            _wait_until_idle(opened, session_id)
            assert _ChatHandler.seen[-1] == (f"Bearer {SECOND_SECRET}", "m1")
            closed = opened.delete(f"/sessions/{session_id}", headers=_headers())
            assert closed.status_code == 200, closed.text
    finally:
        _stop(first)

    # 重启时不带 `--api-key-file`：resume 必须从日志恢复这条事实（V7 回归）。
    port = _free_port()
    second = _start_host(tmp_path, port, HOST_TOKEN, "--session-dir", str(sessions))
    try:
        _wait_for_health(port)
        with httpx.Client(
            trust_env=False, base_url=f"http://127.0.0.1:{port}", timeout=10.0
        ) as opened:
            resumed = opened.post(f"/sessions/{session_id}/resume", headers=_headers())
            assert resumed.status_code == 200, resumed.text
            _ChatHandler.seen.clear()
            opened.post(
                f"/sessions/{session_id}/messages", headers=_headers(), json={"content": "第二条"}
            )
            _wait_until_idle(opened, session_id)
            assert _ChatHandler.seen[-1] == (f"Bearer {SECOND_SECRET}", "m1")
    finally:
        _stop(second)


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
        assert switched.json()["selection"]["api_key_env"] == (
            f"MINIHNS_PROVIDER_{provider['id'].upper()}_API_KEY"
        )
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
        assert switched.json()["selection"]["api_key_env"] == "OPENROUTER_API_KEY"
        assert SECRET not in switched.text
    finally:
        client.delete(f"/sessions/{session_id}", headers=_headers())


def test_cross_provider_switch_sends_the_target_record_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stub_chat: str
) -> None:
    """跨 provider 换端点：下一轮带的是目标记录的 token，不是原 provider 的。"""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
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
                        "base_url": stub_chat,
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
                json={"provider": "openrouter", "model": "model-b", "base_url": stub_chat},
            )
            assert switched.status_code == 200, switched.text
            assert switched.json()["selection"]["api_key_env"] == "OPENROUTER_API_KEY"
            assert token_a not in switched.text and token_b not in switched.text

            _ChatHandler.seen.clear()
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
