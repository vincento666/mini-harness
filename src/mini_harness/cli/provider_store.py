"""宿主侧 provider 配置与凭据：token 只落 0600 文件，任何响应只有 `has_token`。

形状：`{version, default_id, providers: [{id, mode, preset, provider, base_url, model,
proxy, token}]}`，放在 POSIX `~/.config/minihns/providers.json`、Windows
`%APPDATA%/minihns/providers.json`（测试用 `MINIHNS_CONFIG_DIR` 覆盖根目录）。

两套互斥模式：`preset` 只认预设名（base_url 写死），`custom` 认 base_url / model /
proxy。token 是宿主侧事实：它不进 localStorage、不进日志、不在任何响应里回显。
"""

from __future__ import annotations

import json
import os
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from mini_harness.attachments import config_dir
from mini_harness.loop.settings import PROVIDER_PRESETS, REASONING_EFFORTS
from mini_harness.provider.openai_compat import validate_base_url, validate_proxy
from mini_harness.session.assembly import EXIT_INVALID_ARGUMENT, Failure

PROVIDERS_FILE = "providers.json"
STORE_VERSION = 1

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
    """一条 provider 配置；`token` 只在宿主侧活着，`public()` 不包含它。"""

    id: str
    mode: str
    preset: str
    provider: str
    base_url: str
    model: str
    proxy: str
    token: str
    # 视觉能力（composer-attachments-vision）：人工声明；旧记录缺键按 `False`。
    vision: bool = False
    # 选中的思考强度（model-reasoning-effort）：空串是「按模型默认档」，旧记录缺键即空串。
    reasoning_effort: str = ""

    def public(self, *, default: bool) -> dict[str, object]:
        return {
            "id": self.id,
            "mode": self.mode,
            "preset": self.preset,
            "provider": self.provider,
            "base_url": self.base_url,
            "model": self.model,
            "proxy": self.proxy,
            "vision": self.vision,
            "reasoning_effort": self.reasoning_effort,
            "has_token": self.token != "",
            "default": default,
        }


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
        token=_text(value.get("token")),
        vision=value.get("vision") is True,
        reasoning_effort=_text(value.get("reasoning_effort")),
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

    def load(self) -> tuple[tuple[ProviderRecord, ...], str | None]:
        try:
            raw: object = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return (), None
        if not isinstance(raw, dict):
            return (), None
        items = raw.get("providers")
        records = (
            tuple(record for record in (_record_of(item) for item in items) if record is not None)
            if isinstance(items, list)
            else ()
        )
        ids = {record.id for record in records}
        default_id = raw.get("default_id")
        return records, default_id if isinstance(default_id, str) and default_id in ids else None

    def write(self, records: tuple[ProviderRecord, ...], default_id: str | None) -> None:
        """原子写：临时文件先 0600，再 `os.replace`；目录 0700。"""
        self.root.mkdir(parents=True, exist_ok=True)
        _chmod(self.root, 0o700)
        payload = {
            "version": STORE_VERSION,
            "default_id": default_id,
            "providers": [
                {
                    "id": record.id,
                    "mode": record.mode,
                    "preset": record.preset,
                    "provider": record.provider,
                    "base_url": record.base_url,
                    "model": record.model,
                    "proxy": record.proxy,
                    "token": record.token,
                    "vision": record.vision,
                    "reasoning_effort": record.reasoning_effort,
                }
                for record in records
            ],
        }
        temporary = self.path.with_name(f"{PROVIDERS_FILE}.tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        _chmod(temporary, 0o600)
        os.replace(temporary, self.path)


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


def build_record(body: object, existing: tuple[ProviderRecord, ...]) -> ProviderRecord | Failure:
    """请求体 → 一条可存记录；token 缺省时沿用同 id 的旧 token（不回显、不重填）。"""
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
        "vision",
        "reasoning_effort",
    }
    if unknown:
        return _bad(f"请求体里有不认识的字段：{' / '.join(sorted(str(key) for key in unknown))}")
    for key in ("id", "mode", "preset", "base_url", "model", "proxy", "token", "reasoning_effort"):
        if key in body and not isinstance(body[key], str):
            return _bad(f"字段 {key} 必须是字符串")
    if "vision" in body and not isinstance(body["vision"], bool):
        return _bad("字段 vision 必须是布尔值")
    mode = body.get("mode")
    if mode not in MODES:
        return _bad(f"mode 只接受 {' / '.join(MODES)}，收到 {mode!r}")
    raw_id = _text(body.get("id"))
    previous = find(existing, raw_id) if raw_id != "" else None
    if raw_id != "" and previous is None:
        return Failure("PROVIDER_NOT_FOUND", f"没有 provider {raw_id}", EXIT_INVALID_ARGUMENT)
    # 视觉能力缺省沿用同 id 的旧记录；新记录缺省为 `False`（旧客户端不带这个键）。
    vision = body.get("vision", previous.vision if previous is not None else False)
    # 强度同样缺省沿用旧记录；空串是「按模型默认档」，词表外直接拒（不静默改档）。
    effort = body.get("reasoning_effort", previous.reasoning_effort if previous is not None else "")
    if not isinstance(effort, str) or (effort != "" and effort not in REASONING_EFFORTS):
        return _bad(f"reasoning_effort 只接受 {' / '.join(REASONING_EFFORTS)} 或空串")
    token = _text(body.get("token")).strip()
    if token == "" and previous is not None:
        token = previous.token
    proxy = _text(body.get("proxy")).strip()
    invalid_proxy = validate_proxy(proxy) if proxy != "" else None
    if invalid_proxy is not None:
        return _bad(invalid_proxy)
    if mode == "preset":
        preset = _text(body.get("preset")).strip()
        if preset not in PRESET_KEYS:
            return _bad(f"preset 只接受 {' / '.join(PRESET_KEYS)}，收到 {preset!r}")
        base_url = _preset_base_url(preset)
        if base_url is None:
            return _bad(f"preset {preset} 没有 base_url")
        model = _text(body.get("model")).strip() or _preset_default_model(preset)
        if token == "":
            return _bad("预设模式需要 token：宿主用它拉模型列表并在会话里使用")
        return ProviderRecord(
            id=raw_id or uuid.uuid4().hex[:12],
            mode=mode,
            preset=preset,
            provider=preset,
            base_url=base_url,
            model=model,
            proxy=proxy,
            token=token,
            vision=vision,
            reasoning_effort=effort,
        )
    base_url = _text(body.get("base_url")).strip()
    model = _text(body.get("model")).strip()
    if base_url == "" or model == "":
        return _bad("自定义模式需要 base_url 与 model")
    invalid_base = validate_base_url(base_url)
    if invalid_base is not None:
        return _bad(invalid_base)
    return ProviderRecord(
        id=raw_id or uuid.uuid4().hex[:12],
        mode=mode,
        preset="",
        provider=CUSTOM_PROVIDER,
        base_url=base_url,
        model=model,
        proxy=proxy,
        token=token,
        vision=vision,
        reasoning_effort=effort,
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
