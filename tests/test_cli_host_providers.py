"""seam ⑥：宿主侧 provider 的加法面（凭据文件、不回显、模型列表、迁移与失败面）。

判据钉「值」：`providers.json` 只有键名、值在 0600 凭据文件里、响应里不出现 token 原文、
`/models` 用宿主侧解析到的密钥、会话开始前装配到同一端点、拉取失败回落静态列表。
预设的 `/models` 走真实端点，测试里只对自定义端点起本地桩，避免门禁联网。
"""

from __future__ import annotations

import json
import os
import stat
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar

import httpx
import pytest

from cli_blackbox import _cli_process
from mini_harness.cli.host import _bind_provider
from mini_harness.cli.provider_store import (
    TOKEN_ENV_NAME,
    ProviderRecord,
    ProviderStore,
    api_key_env_for,
    migrate,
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
)

SECRET = "sk-provider-secret-123456"
MANAGED = ".credentials.yaml"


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
    yield SimpleNamespace(root=root, port=port, config=config, home=root / ".minihns-home")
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
        json={"mode": "preset", "preset": "openai", "token": SECRET},
    )
    assert response.status_code == 201
    provider = response.json()["provider"]
    assert provider["base_url"] == "https://api.openai.com/v1"
    assert provider["has_token"] is True
    # token 不回显：保存与列表响应里都没有原文。
    assert SECRET not in response.text
    listed = client.get("/providers", headers=_headers())
    assert SECRET not in listed.text
    assert listed.json()["default_provider_id"] == provider["id"]
    # 记录只留键名：`providers.json` 里没有 token，键名是预设的默认名。
    stored = json.loads((host.config / "providers.json").read_text(encoding="utf-8"))
    entry = next(item for item in stored["providers"] if item["id"] == provider["id"])
    assert stored["version"] == 2 and entry["api_key_env"] == "MINIHNS_API_KEY"
    assert "token" not in entry and SECRET not in json.dumps(stored)
    # 值落在受管凭据文件：宿主侧 0600，目录 0700。Windows 没有 POSIX 权限位
    # （`stat` 只报只读位），那边的判据退化成「文件在且内容正确」——ACL 是 S4 的事。
    managed = host.home / MANAGED
    if os.name == "posix":
        assert stat.S_IMODE(managed.stat().st_mode) == 0o600
        assert stat.S_IMODE(host.home.stat().st_mode) == 0o700
    assert f'MINIHNS_API_KEY: "{SECRET}"' in managed.read_text(encoding="utf-8")


def test_replacing_without_token_keeps_it_and_delete_clears_it(
    client: httpx.Client, host: SimpleNamespace, stub_models: str
) -> None:
    provider = _custom(client, stub_models)
    key = f"MINIHNS_PROVIDER_{provider['id'].upper()}_API_KEY"
    replaced = _save(client, id=provider["id"], mode="custom", base_url=stub_models, model="m2")
    assert replaced["id"] == provider["id"]
    assert replaced["has_token"] is True
    assert replaced["model"] == "m2"

    deleted = client.delete(f"/providers/{provider['id']}", headers=_headers())
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] == provider["id"]
    remaining = _providers(client)
    assert provider["id"] not in {item["id"] for item in remaining["providers"]}
    managed = (host.home / ".credentials.yaml").read_text(encoding="utf-8")
    assert key not in managed
    assert SECRET not in (host.config / "providers.json").read_text(encoding="utf-8")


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
    assert store.load() == ((), None, 2)
    store.path.write_text("{not json", encoding="utf-8")
    assert store.load() == ((), None, 2)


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
    # 日志里只出现键名（F2 派生的自定义键），没有密钥值。
    assert start["payload"]["api_key_env"] == f"MINIHNS_PROVIDER_{provider['id'].upper()}_API_KEY"
    # 原始 token 既不进请求体也不进日志。
    assert SECRET not in log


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


def _post(client: httpx.Client, path: str = "/providers", **body: object) -> httpx.Response:
    return client.post(path, headers=_headers(), json=body)


def test_the_host_re_resolves_the_key_on_every_call(
    client: httpx.Client, host: SimpleNamespace, stub_models: str
) -> None:
    """热更新回归：改受管文件后，下一次宿主侧调用用新值（已建实例不换 key 见 seam ⑤）。"""
    provider = _custom(client, stub_models, model="m1")
    key = f"MINIHNS_PROVIDER_{provider['id'].upper()}_API_KEY"
    _ModelsHandler.seen.clear()
    _post(client, f"/providers/{provider['id']}/models")
    managed = host.home / MANAGED
    text = managed.read_text(encoding="utf-8").replace(f'{key}: "{SECRET}"', f'{key}: "sk-new"')
    managed.write_text(text, encoding="utf-8")
    managed.chmod(0o600)

    _post(client, f"/providers/{provider['id']}/models")

    assert _ModelsHandler.seen == [f"Bearer {SECRET}", "Bearer sk-new"]
    # F2 的键名只由 id 派生：非法字符转 `_`、转大写。
    assert api_key_env_for("a-b.c") == "MINIHNS_PROVIDER_A_B_C_API_KEY"


def test_the_store_keeps_keys_and_references(client: httpx.Client, host: SimpleNamespace) -> None:
    """自定义记录的键名由 id 派生并落盘；删除只清没有其它记录引用的键。"""
    url = "http://127.0.0.1:9/v1"
    saved = _post(client, mode="custom", base_url=url, model="m", token=SECRET).json()["provider"]
    key = f"MINIHNS_PROVIDER_{saved['id'].upper()}_API_KEY"
    stored = json.loads((host.config / "providers.json").read_text(encoding="utf-8"))
    assert next(i for i in stored["providers"] if i["id"] == saved["id"])["api_key_env"] == key
    first = _post(client, mode="preset", preset="deepseek", token=f"{SECRET}-1").json()["provider"]
    second = _post(client, mode="preset", preset="deepseek", token=f"{SECRET}-2").json()["provider"]
    managed = host.home / MANAGED
    assert client.delete(f"/providers/{first['id']}", headers=_headers()).status_code == 200
    assert f"{SECRET}-2" in managed.read_text(encoding="utf-8")
    assert client.delete(f"/providers/{second['id']}", headers=_headers()).status_code == 200
    assert "DEEPSEEK_API_KEY" not in managed.read_text(encoding="utf-8")


def _v1(base_url: str) -> dict[str, object]:
    record = {
        "id": "p1",
        "mode": "custom",
        "preset": "",
        "provider": "openai",
        "base_url": base_url,
    }
    record |= {"model": "m1", "proxy": "", "token": SECRET}
    return {"version": 1, "default_id": "p1", "providers": [record]}


def _credentials(home: Path) -> Credentials:
    return Credentials(environ={"MINIHNS_HOME": str(home)})


def test_a_v1_store_migrates_to_v2_with_a_backup(tmp_path: Path) -> None:
    store = ProviderStore(tmp_path)
    store.path.write_text(json.dumps(_v1("http://127.0.0.1:9/v1")), encoding="utf-8")

    assert migrate(store, _credentials(tmp_path / "home")) is None

    stored = json.loads(store.path.read_text(encoding="utf-8"))
    assert stored["version"] == 2
    assert stored["providers"][0]["api_key_env"] == "MINIHNS_PROVIDER_P1_API_KEY"
    assert SECRET not in store.path.read_text(encoding="utf-8")
    managed = tmp_path / "home" / MANAGED
    assert f'MINIHNS_PROVIDER_P1_API_KEY: "{SECRET}"' in managed.read_text(encoding="utf-8")
    # F1 的回滚窗口：迁移写出 v1 的整份副本，两者都 0600。
    assert json.loads(store.backup_path.read_text(encoding="utf-8"))["version"] == 1
    if os.name == "posix":
        assert stat.S_IMODE(managed.stat().st_mode) == 0o600
        assert stat.S_IMODE(store.backup_path.stat().st_mode) == 0o600


def test_a_failed_migration_keeps_v1_and_the_legacy_binding(tmp_path: Path) -> None:
    store = ProviderStore(tmp_path)
    store.path.write_text(json.dumps(_v1("http://127.0.0.1:9/v1")), encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    (home / MANAGED).write_text("version: 9\n", encoding="utf-8")
    (home / MANAGED).chmod(0o600)

    detail = migrate(store, _credentials(home))

    assert detail is not None and SECRET not in detail
    assert json.loads(store.path.read_text(encoding="utf-8"))["version"] == 1
    assert not store.backup_path.exists()
    # 本次启动仍按旧口径服务：把遗留 token 注入进程内环境变量。
    bound = _bind_provider({"provider_id": "p1"}, store, {})
    assert isinstance(bound, tuple) and bound[1][TOKEN_ENV_NAME] == SECRET


def test_a_write_after_a_failed_migration_keeps_v1_and_retries(
    tmp_path: Path, stub_models: str
) -> None:
    """F-1：迁移失败后任意写路径都不得把库改成 `version: 2` + 明文 token；修好后重启要重试。"""
    config, home = tmp_path / "config", tmp_path / "home"
    config.mkdir()
    home.mkdir()
    (config / "providers.json").write_text(json.dumps(_v1(stub_models)), encoding="utf-8")
    (home / MANAGED).write_text("version: 9\n", encoding="utf-8")
    (home / MANAGED).chmod(0o600)
    url = "http://127.0.0.1:9/v1"

    with _isolated(tmp_path) as host:
        created = _post(host.client, mode="custom", base_url=url, model="m")
        assert created.status_code == 201
        stored = json.loads((config / "providers.json").read_text(encoding="utf-8"))
        # 写路径没有把 v1 库改成 v2，也没有丢掉/新增明文 token。
        assert stored["version"] == 1
        first = next(item for item in stored["providers"] if item["id"] == "p1")
        assert first["token"] == SECRET
        new = next(item for item in stored["providers"] if item["id"] != "p1")
        assert new["api_key_env"] and "token" not in new
        assert _session(host.client, "p1", host.root).status_code == 201

    (home / MANAGED).write_text("version: 1\nrefs:\n", encoding="utf-8")
    (home / MANAGED).chmod(0o600)
    with _isolated(tmp_path) as host:
        stored = json.loads((config / "providers.json").read_text(encoding="utf-8"))
        assert stored["version"] == 2
        assert "token" not in json.dumps(stored)
        managed = (home / MANAGED).read_text(encoding="utf-8")
        assert f'MINIHNS_PROVIDER_P1_API_KEY: "{SECRET}"' in managed
        assert not (config / "providers.json.bak").exists()
        listed = {item["id"]: item for item in _providers(host.client)["providers"]}
        assert listed["p1"]["has_token"] is True


def test_editing_a_legacy_custom_record_without_a_token_keeps_the_key(
    tmp_path: Path, stub_models: str
) -> None:
    """F-1 残留：迁移失败期间不带 token 改写已有 custom 记录，必须保旧 token、库仍是 v1。"""
    config, home = tmp_path / "config", tmp_path / "home"
    config.mkdir()
    home.mkdir()
    (config / "providers.json").write_text(json.dumps(_v1(stub_models)), encoding="utf-8")
    (home / MANAGED).write_text("version: 9\n", encoding="utf-8")
    (home / MANAGED).chmod(0o600)

    with _isolated(tmp_path) as host:
        edited = _post(host.client, id="p1", mode="custom", base_url=stub_models, model="m2")
        assert edited.status_code == 200
        assert edited.json()["provider"]["has_token"] is True
        stored = json.loads((config / "providers.json").read_text(encoding="utf-8"))
        assert stored["version"] == 1
        record = next(item for item in stored["providers"] if item["id"] == "p1")
        assert record["token"] == SECRET and record["model"] == "m2"
        # 仍带明文 token 的记录保持 v1 形状：键名留空，解析走旧口径。
        assert record["api_key_env"] == ""
        assert _session(host.client, "p1", host.root).status_code == 201

    (home / MANAGED).write_text("version: 1\nrefs:\n", encoding="utf-8")
    (home / MANAGED).chmod(0o600)
    with _isolated(tmp_path) as host:
        stored = json.loads((config / "providers.json").read_text(encoding="utf-8"))
        assert stored["version"] == 2 and "token" not in json.dumps(stored)
        managed = (home / MANAGED).read_text(encoding="utf-8")
        assert f'MINIHNS_PROVIDER_P1_API_KEY: "{SECRET}"' in managed
        assert not (config / "providers.json.bak").exists()
        assert _session(host.client, "p1", host.root).status_code == 201


def test_other_write_paths_keep_v1_while_migration_failed(tmp_path: Path, stub_models: str) -> None:
    """迁移失败期间设默认 / 拉模型 / 删记录都保持 `version: 1` 与原有明文 token。"""

    def record(provider_id: str, token: str) -> dict[str, object]:
        return {
            "id": provider_id,
            "mode": "custom",
            "preset": "",
            "provider": "openai",
            "base_url": stub_models,
            "model": "m0",
            "proxy": "",
            "token": token,
        }

    config, home = tmp_path / "config", tmp_path / "home"
    config.mkdir()
    home.mkdir()
    fields = {"version": 1, "default_id": "p1"}
    fields["providers"] = [record("p1", f"{SECRET}-1"), record("p2", f"{SECRET}-2")]
    (config / "providers.json").write_text(json.dumps(fields), encoding="utf-8")
    (home / MANAGED).write_text("version: 9\n", encoding="utf-8")
    (home / MANAGED).chmod(0o600)

    def tokens() -> dict[str, object]:
        stored = json.loads((config / "providers.json").read_text(encoding="utf-8"))
        assert stored["version"] == 1
        return {item["id"]: item.get("token") for item in stored["providers"]}

    with _isolated(tmp_path) as host:
        defaulted = _post(host.client, "/providers/p1/default", model="m9")
        assert defaulted.status_code == 200 and tokens() == {
            "p1": f"{SECRET}-1",
            "p2": f"{SECRET}-2",
        }
        assert _post(host.client, "/providers/p1/models").status_code == 200
        assert tokens() == {"p1": f"{SECRET}-1", "p2": f"{SECRET}-2"}
        assert host.client.delete("/providers/p2", headers=_headers()).status_code == 200
        assert tokens() == {"p1": f"{SECRET}-1"}
        # 删掉最后一条带明文 token 的记录后，库里没有明文了，这时才允许 v2。
        assert host.client.delete("/providers/p1", headers=_headers()).status_code == 200
        stored = json.loads((config / "providers.json").read_text(encoding="utf-8"))
        assert stored["version"] == 2 and "token" not in json.dumps(stored)


def test_two_v1_records_with_the_same_key_and_different_tokens_do_not_merge(
    tmp_path: Path,
) -> None:
    """F-2：同 preset 两条记录不同 token 时安全失败，v1 与 `.bak` 都留下，提示不含值。"""

    def record(provider_id: str, token: str) -> dict[str, object]:
        return {
            "id": provider_id,
            "mode": "preset",
            "preset": "deepseek",
            "provider": "deepseek",
            "base_url": "https://api.deepseek.com",
            "model": "deepseek-chat",
            "proxy": "",
            "token": token,
        }

    (tmp_path / "config").mkdir()
    store = ProviderStore(tmp_path / "config")
    fields = {"version": 1, "default_id": "d1"}
    fields["providers"] = [record("d1", f"{SECRET}-1"), record("d2", f"{SECRET}-2")]
    store.path.write_text(json.dumps(fields), encoding="utf-8")

    detail = migrate(store, _credentials(tmp_path / "home"))

    assert detail is not None and detail.startswith("CREDENTIALS_MIGRATION_CONFLICT")
    assert f"{SECRET}-1" not in detail and f"{SECRET}-2" not in detail
    assert json.loads(store.path.read_text(encoding="utf-8"))["version"] == 1
    backup = json.loads(store.backup_path.read_text(encoding="utf-8"))
    assert backup["version"] == 1 and len(backup["providers"]) == 2
    managed = tmp_path / "home" / MANAGED
    text = managed.read_text(encoding="utf-8") if managed.exists() else ""
    assert f"{SECRET}-1" not in text and f"{SECRET}-2" not in text

    with _isolated(tmp_path) as host:
        listed = _providers(host.client)["providers"]
        assert {item["id"] for item in listed} == {"d1", "d2"}
        assert all(item["has_token"] is True for item in listed)
        assert _session(host.client, "d1", host.root).status_code == 201

    # `confirm_startup` 只在 v2 时才删；冲突仍是 v1，`.bak` 必须留着。
    assert store.backup_path.exists()


def test_a_v1_start_migrates_and_drops_the_backup(tmp_path: Path, stub_models: str) -> None:
    """F1：从 v1 启动的那次（迁移 + 绑定成功）就删 `.bak`，不留到下一次。"""
    (tmp_path / "config").mkdir()
    store = ProviderStore(tmp_path / "config")
    store.path.write_text(json.dumps(_v1(stub_models)), encoding="utf-8")

    with _isolated(tmp_path) as host:
        stored = json.loads(store.path.read_text(encoding="utf-8"))
        assert stored["version"] == 2 and "token" not in json.dumps(stored)
        assert not store.backup_path.exists()
        assert _session(host.client, "p1", host.root).status_code == 201

    assert not store.backup_path.exists()


@contextmanager
def _isolated(root: Path, extra_env: dict[str, str] | None = None) -> Iterator[SimpleNamespace]:
    """独立宿主进程：自己的 config 与 `MINIHNS_HOME`，能预置 v2 库、坏凭据与锁。"""
    config, home = root / "config", root / "home"
    config.mkdir(exist_ok=True)
    home.mkdir(exist_ok=True)
    (root / "ws").mkdir(exist_ok=True)
    port = _free_port()
    env = {
        "MINIHNS_HOST_TOKEN": HOST_TOKEN,
        "MINIHNS_CONFIG_DIR": str(config),
        "MINIHNS_HOME": str(home),
        **(extra_env or {}),
    }
    process = _cli_process("host", "--http", "--port", str(port), cwd=root, env=env)
    try:
        _wait_for_health(port)
        base = f"http://127.0.0.1:{port}"
        with httpx.Client(trust_env=False, base_url=base, timeout=15.0) as client:
            yield SimpleNamespace(root=root, config=config, home=home, client=client)
    finally:
        _stop(process)


def _session(client: httpx.Client, provider_id: str, root: Path) -> httpx.Response:
    return _post(
        client,
        "/sessions",
        provider_id=provider_id,
        workspace=str(root / "ws"),
        sandbox="workspace-write",
        approval="ask",
    )


def test_a_v2_start_drops_the_backup_and_serves(tmp_path: Path, stub_models: str) -> None:
    """F1：迁移在宿主外完成后，第一次以 v2 启动（绑定成功）即删 `.bak`；迁移那次启动同理。"""
    (tmp_path / "config").mkdir()
    store = ProviderStore(tmp_path / "config")
    store.path.write_text(json.dumps(_v1(stub_models)), encoding="utf-8")
    assert migrate(store, _credentials(tmp_path / "home")) is None
    assert store.backup_path.exists()

    with _isolated(tmp_path) as host:
        assert not store.backup_path.exists()
        listed = host.client.get("/providers", headers=_headers()).json()
        assert listed["providers"][0]["has_token"] is True
        assert _session(host.client, "p1", host.root).status_code == 201


def test_credentials_failures_are_500_and_keep_records(tmp_path: Path) -> None:
    """失败面：锁超时与坏文件都是 500、响应不含值、记录不变；`has_token` 只问存在性。"""
    url = "http://127.0.0.1:9/v1"
    with _isolated(tmp_path, {"DEEPSEEK_API_KEY": ""}) as host:
        saved = _post(host.client, mode="custom", base_url=url, model="m", token=SECRET).json()[
            "provider"
        ]
        before = (host.config / "providers.json").read_text(encoding="utf-8")
        (host.home / ".credentials.lock").write_text("", encoding="utf-8")
        locked = _post(host.client, mode="preset", preset="deepseek", token=f"{SECRET}-x")
        (host.home / ".credentials.lock").unlink()
        managed = host.home / MANAGED
        managed.write_text("version: 1\nrefs:\n", encoding="utf-8")
        managed.chmod(0o600)
        listed = next(
            item for item in _providers(host.client)["providers"] if item["id"] == saved["id"]
        )
        refused = _post(host.client, id=saved["id"], mode="preset", preset="deepseek")

        assert locked.status_code == 500
        assert locked.json()["error"]["code"] == "CREDENTIALS_WRITE_FAILED"
        assert listed["has_token"] is False
        # 预设记录不再允许没有密钥：这是 400，不是 500。
        assert refused.status_code == 400 and "token" in refused.json()["error"]["detail"]
        assert (host.config / "providers.json").read_text(encoding="utf-8") == before

        managed.write_text("version: 9\n", encoding="utf-8")
        managed.chmod(0o600)
        created = _session(host.client, saved["id"], host.root)
        broken = _post(host.client, mode="custom", base_url=url, model="m", token=f"{SECRET}-y")

        assert created.status_code == 500
        assert created.json()["error"]["code"] == "CREDENTIALS_UNAVAILABLE"
        assert broken.status_code == 500
        assert broken.json()["error"]["code"] == "CREDENTIALS_UNAVAILABLE"
        assert SECRET not in created.text + broken.text
        assert (host.config / "providers.json").read_text(encoding="utf-8") == before
