"""宿主侧 provider 配置与凭据：`providers.json` 只存 `api_key_env`，值在受管凭据文件。

形状：`{version: 2, default_id, providers: [{id, mode, preset, provider, base_url, model,
proxy, api_key_env}]}`，放在 POSIX `~/.config/minihns/providers.json`、Windows
`%APPDATA%/minihns/providers.json`（测试用 `MINIHNS_CONFIG_DIR` 覆盖根目录）。

两套互斥模式：`preset` 只认预设名（base_url 写死），`custom` 认 base_url / model /
proxy。密钥是宿主侧事实：它不进 `providers.json`、不进日志、不在任何响应里回显。
v1 文件的明文 `token` 只作为未迁移记录的原样字段出现（迁移失败时本次启动仍按旧口径服务）。
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from mini_harness.credentials import Credentials
from mini_harness.loop.settings import PROVIDER_PRESETS
from mini_harness.provider.openai_compat import validate_base_url, validate_proxy
from mini_harness.session.assembly import EXIT_INVALID_ARGUMENT, Failure

CONFIG_DIR_ENV = "MINIHNS_CONFIG_DIR"
CONFIG_DIR_NAME = "minihns"
PROVIDERS_FILE = "providers.json"
# 迁移前的整份副本：v2 首次成功启动后删（F1）。
BACKUP_FILE = "providers.json.bak"
STORE_VERSION = 2

# 会话装配时 token 经这个进程内环境变量交给适配器；它不落盘、不进日志。
TOKEN_ENV_NAME = "MINIHNS_PROVIDER_TOKEN"
# 本地端点的空 token：适配器要求密钥非空，占位值只满足形状，端点自己不看它。
LOCAL_TOKEN_PLACEHOLDER = "local"

MODES = ("preset", "custom")
# 启动引导列出的预设：与壳 `provider-presets.ts` 同源（`mock` 不是端点，不列）。
PRESET_KEYS = ("deepseek", "openai", "openrouter")
CUSTOM_PROVIDER = "openai"

# `/models` 拉不到时的静态兜底；只用于让人先能保存，不保证与官方最新列表同步。
STATIC_MODELS: dict[str, tuple[str, ...]] = {
    "deepseek": ("deepseek-chat", "deepseek-reasoner"),
    "openai": ("gpt-4o-mini", "gpt-4o"),
    "openrouter": ("qwen/qwen4-35b-a3b",),
}


@dataclass(frozen=True)
class ProviderRecord:
    """一条 provider 配置；`api_key_env` 是键名，值只在受管凭据文件里。

    `token` 只给未迁移的 v1 记录用：迁移成功后恒为空串，`write` 不再落它。
    """

    id: str
    mode: str
    preset: str
    provider: str
    base_url: str
    model: str
    proxy: str
    api_key_env: str
    token: str = ""

    def public(self, *, default: bool, has_token: bool) -> dict[str, object]:
        return {
            "id": self.id,
            "mode": self.mode,
            "preset": self.preset,
            "provider": self.provider,
            "base_url": self.base_url,
            "model": self.model,
            "proxy": self.proxy,
            "has_token": has_token,
            "default": default,
        }


def config_dir(environ: Mapping[str, str]) -> Path:
    """凭据目录：测试用 `MINIHNS_CONFIG_DIR` 覆盖；其余按平台约定。"""
    override = environ.get(CONFIG_DIR_ENV)
    if override:
        return Path(override)
    if sys.platform == "win32":
        appdata = environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / CONFIG_DIR_NAME
    return Path.home() / ".config" / CONFIG_DIR_NAME


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _record_of(value: object) -> ProviderRecord | None:
    if not isinstance(value, dict):
        return None
    record = ProviderRecord(
        id=_text(value.get("id")),
        mode=_text(value.get("mode")),
        preset=_text(value.get("preset")),
        provider=_text(value.get("provider")),
        base_url=_text(value.get("base_url")),
        model=_text(value.get("model")),
        proxy=_text(value.get("proxy")),
        api_key_env=_text(value.get("api_key_env")),
        token=_text(value.get("token")),
    )
    if record.id == "" or record.mode not in MODES or record.provider == "":
        return None
    return record


def static_models(record: ProviderRecord) -> tuple[str, ...]:
    """静态兜底：预设按表，自定义按已存 model（没有就是空）。"""
    if record.mode == "preset":
        return STATIC_MODELS.get(record.preset, ())
    return (record.model,) if record.model != "" else ()


class ProviderStore:
    """一份 JSON 文件的读写；坏文件按空集合处理（不崩、不猜）。"""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.path = root / PROVIDERS_FILE

    @classmethod
    def for_environ(cls, environ: Mapping[str, str]) -> ProviderStore:
        return cls(config_dir(environ))

    def load(self) -> tuple[tuple[ProviderRecord, ...], str | None, int]:
        """读一份 `(records, default_id, version)`；坏文件按「空集合 + 当前版本」（不崩、不猜）。"""
        try:
            raw: object = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return (), None, STORE_VERSION
        if not isinstance(raw, dict):
            return (), None, STORE_VERSION
        items = raw.get("providers")
        records = (
            tuple(record for record in (_record_of(item) for item in items) if record is not None)
            if isinstance(items, list)
            else ()
        )
        ids = {record.id for record in records}
        default_id = raw.get("default_id")
        version = raw.get("version")
        return (
            records,
            default_id if isinstance(default_id, str) and default_id in ids else None,
            version if isinstance(version, int) else 1,
        )

    def write(self, records: tuple[ProviderRecord, ...], default_id: str | None) -> None:
        """原子写：临时文件先 0600，再 `os.replace`；目录 0700。

        只要还有记录带明文 token（迁移没成功），就保持 `version: 1`：v2 声明里不许出现
        明文 token（F-1），版本留在 1 才能让下次启动重新迁移。
        """
        self.root.mkdir(parents=True, exist_ok=True)
        _chmod(self.root, 0o700)
        payload = {
            "version": 1 if any(record.token != "" for record in records) else STORE_VERSION,
            "default_id": default_id,
            "providers": [_stored(record) for record in records],
        }
        temporary = self.path.with_name(f"{PROVIDERS_FILE}.tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        _chmod(temporary, 0o600)
        os.replace(temporary, self.path)

    @property
    def backup_path(self) -> Path:
        return self.root / BACKUP_FILE

    def write_backup(self) -> None:
        """把当前整份复制成同目录 `.bak`（从创建起 0600）：迁移前的回滚窗口（F1）。"""
        descriptor = os.open(self.backup_path, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(self.path.read_bytes())
        _chmod(self.backup_path, 0o600)


def _stored(record: ProviderRecord) -> dict[str, object]:
    """一条落盘形状；`token` 只在迁移失败留下的 v1 记录上原样保留。"""
    stored: dict[str, object] = {
        "id": record.id,
        "mode": record.mode,
        "preset": record.preset,
        "provider": record.provider,
        "base_url": record.base_url,
        "model": record.model,
        "proxy": record.proxy,
        "api_key_env": record.api_key_env,
    }
    if record.token:
        stored["token"] = record.token
    return stored


def _chmod(path: Path, mode: int) -> None:
    try:
        path.chmod(mode)
    except OSError:
        # 平台或文件系统不支持时保持默认权限即可；判据在测试里按 POSIX 断。
        return


def find(records: tuple[ProviderRecord, ...], provider_id: str) -> ProviderRecord | None:
    return next((record for record in records if record.id == provider_id), None)


def _bad(detail: str) -> Failure:
    return Failure("INVALID_ARGUMENT", detail, EXIT_INVALID_ARGUMENT)


def _preset_base_url(preset: str) -> str | None:
    return PROVIDER_PRESETS[preset].base_url


def _preset_default_model(preset: str) -> str:
    preset_model = PROVIDER_PRESETS[preset].model
    if preset_model is not None:
        return preset_model
    return STATIC_MODELS.get(preset, ("",))[0]


def api_key_env_for(provider_id: str) -> str:
    """自定义记录的键名（F2）：宿主派生、壳不暴露、跨重启稳定。"""
    return f"MINIHNS_PROVIDER_{re.sub(r'[^A-Za-z0-9]', '_', provider_id).upper()}_API_KEY"


def record_env_name(record: ProviderRecord) -> str:
    """这条记录该用哪个键：v2 存着的名字优先，v1 按预设/自定义规则派生（迁移用）。"""
    if record.api_key_env != "":
        return record.api_key_env
    if record.mode == "preset":
        preset = PROVIDER_PRESETS.get(record.preset)
        return (preset.api_key_env or "") if preset is not None else ""
    return api_key_env_for(record.id)


def has_token(record: ProviderRecord, credentials: Credentials) -> bool:
    """只回答存在性：v2 问三层解析，未迁移的 v1 看遗留明文 token。"""
    if record.token != "":
        return True
    return record.api_key_env != "" and credentials.has(record.api_key_env)


def migrate(store: ProviderStore, credentials: Credentials) -> str | None:
    """v1 → v2：先写凭据并读回确认，再备份 + 原子替换；失败返回不含值的 detail（v1 不动）。

    返回 `None` 表示「没有可做的迁移」或「迁移成功」。失败时调用方保留旧 token 口径服务本次启动。
    """
    records, default_id, version = store.load()
    if version >= STORE_VERSION or not store.path.exists():
        return None
    # 同一个键对应不同 token 时不能静默合并（会丢一份 key）：安全失败，v1 与 `.bak` 都留下。
    owners: dict[str, tuple[str, str]] = {}
    for record in records:
        if record.token == "":
            continue
        name = record_env_name(record)
        seen = owners.get(name)
        if seen is not None and seen[1] != record.token:
            # 备份写不出不影响「v1 不动」；下次启动会重试。
            with contextlib.suppress(OSError):
                store.write_backup()
            return (
                "CREDENTIALS_MIGRATION_CONFLICT: "
                f"{seen[0]} 与 {record.id} 指向同一个键 {name} 但 token 不同；"
                "保留 v1，改动其中一条后重启重试"
            )
        owners[name] = (record.id, record.token)
    migrated = []
    for record in records:
        name = record_env_name(record)
        if record.token != "":
            failure = credentials.put(name, record.token)
            if failure is not None:
                return failure.detail
            if not credentials.has(name):
                return f"{name} 读不回来"
        migrated.append(replace(record, api_key_env=name, token=""))
    try:
        store.write_backup()
        store.write(tuple(migrated), default_id)
    except OSError as error:
        return error.strerror or type(error).__name__
    return None


def build_record(
    body: object, existing: tuple[ProviderRecord, ...]
) -> tuple[ProviderRecord, str] | Failure:
    """请求体 →（可存记录, 待写凭据）。

    不带 token 时不动凭据；若同 id 的旧记录还带明文 token（迁移没成功），把它原样带回记录，
    改写才不会丢 key。带了新 token 就只走 `put`，记录里不再留旧明文。
    """
    if not isinstance(body, dict):
        return _bad("请求体必须是 JSON 对象")
    unknown = set(body) - {
        "id",
        "mode",
        "preset",
        "base_url",
        "model",
        "proxy",
        "token",
    }
    if unknown:
        return _bad(f"请求体里有不认识的字段：{' / '.join(sorted(str(key) for key in unknown))}")
    for key in ("id", "mode", "preset", "base_url", "model", "proxy", "token"):
        if key in body and not isinstance(body[key], str):
            return _bad(f"字段 {key} 必须是字符串")
    mode = body.get("mode")
    if mode not in MODES:
        return _bad(f"mode 只接受 {' / '.join(MODES)}，收到 {mode!r}")
    raw_id = _text(body.get("id"))
    previous = find(existing, raw_id) if raw_id != "" else None
    if raw_id != "" and previous is None:
        return Failure("PROVIDER_NOT_FOUND", f"没有 provider {raw_id}", EXIT_INVALID_ARGUMENT)
    token = _text(body.get("token")).strip()
    inherited = "" if token != "" else (previous.token if previous is not None else "")
    # 还带着明文 token 的记录保持 v1 形状（`api_key_env` 空）：解析走旧口径，迁移成功后才换成引用。
    legacy = inherited != ""
    proxy = _text(body.get("proxy")).strip()
    invalid_proxy = validate_proxy(proxy) if proxy != "" else None
    if invalid_proxy is not None:
        return _bad(invalid_proxy)
    record_id = raw_id or uuid.uuid4().hex[:12]
    if mode == "preset":
        preset = _text(body.get("preset")).strip()
        if preset not in PRESET_KEYS:
            return _bad(f"preset 只接受 {' / '.join(PRESET_KEYS)}，收到 {preset!r}")
        base_url = _preset_base_url(preset)
        if base_url is None:
            return _bad(f"preset {preset} 没有 base_url")
        model = _text(body.get("model")).strip() or _preset_default_model(preset)
        return (
            ProviderRecord(
                id=record_id,
                mode=mode,
                preset=preset,
                provider=preset,
                base_url=base_url,
                model=model,
                proxy=proxy,
                api_key_env="" if legacy else (PROVIDER_PRESETS[preset].api_key_env or ""),
                token=inherited,
            ),
            token,
        )
    base_url = _text(body.get("base_url")).strip()
    model = _text(body.get("model")).strip()
    if base_url == "" or model == "":
        return _bad("自定义模式需要 base_url 与 model")
    invalid_base = validate_base_url(base_url)
    if invalid_base is not None:
        return _bad(invalid_base)
    return (
        ProviderRecord(
            id=record_id,
            mode=mode,
            preset="",
            provider=CUSTOM_PROVIDER,
            base_url=base_url,
            model=model,
            proxy=proxy,
            api_key_env="" if legacy else api_key_env_for(record_id),
            token=inherited,
        ),
        token,
    )


def replace_record(
    records: tuple[ProviderRecord, ...], record: ProviderRecord
) -> tuple[ProviderRecord, ...]:
    """同 id 替换、新 id 追加：旧凭据随旧记录一起被覆盖，不留副本。"""
    replaced = tuple(record if item.id == record.id else item for item in records)
    if any(item.id == record.id for item in records):
        return replaced
    return (*records, record)


def remove_record(
    records: tuple[ProviderRecord, ...], provider_id: str
) -> tuple[ProviderRecord, ...]:
    return tuple(item for item in records if item.id != provider_id)
