"""思考强度：等级从哪来、请求体里怎么发、不支持时降到哪。

**等级来源（2026-12-18 实测 + 一手文档，原始响应见 PR 正文）**：
- OpenRouter `GET /api/v1/models` 的每个模型带 `reasoning.supported_efforts` 与
  `reasoning.default_effort`（472 个模型里 258 个非空），逐模型可查。
- DeepSeek 直连：`POST /chat/completions` 的 `reasoning_effort` 取值
  `none / low / high / max`（缺省 `high`），`GET /models` 只回模型 id。
- OpenAI 直连：`GET /v1/models` 只回 id；官方 SDK 的 `ReasoningEffort` 是
  `none|minimal|low|medium|high|xhigh|max`，逐模型可用性端点不返回。

所以等级是**模型级静态表**：能实测的按实测，测不到的按文档，都没有就不给开关。
选择路径不现拉 `/models`——切模型不该依赖 provider 此刻的可用性（理由见 PR 正文）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

# 与 `mini_harness.loop.settings.REASONING_EFFORTS` 同一份词表（判据把两处钉在一起）。
# 这里自带同值的 `Literal`，不 import loop（否则 provider → loop.__init__ → provider 成环）。
EffortLevel = Literal["off", "low", "high", "max"]
EFFORTS: tuple[EffortLevel, ...] = ("off", "low", "high", "max")
DEFAULT_EFFORT: EffortLevel = "high"

SupportSource = Literal["model", "provider", "none"]


@dataclass(frozen=True)
class EffortSupport:
    """一个（provider, model）能选的档位；`levels` 为空表示这个模型没有强度开关。"""

    levels: tuple[EffortLevel, ...]
    default: EffortLevel | None
    source: SupportSource


_PROVIDER_LEVELS: dict[str, tuple[EffortLevel, ...]] = {
    "mock": EFFORTS,  # 本地 fixture：四档都收，用来跑判据
    "deepseek": EFFORTS,  # 文档：none / low / high / max，缺省 high
    # 逐模型可用性端点不返回：保守只承诺两档，其余档位在选择时降级。
    "openai": ("low", "high"),
    "openrouter": ("low", "high"),
}

# 实测快照：`supported_efforts` 里 mini 也有的档位。`xhigh` / `medium` / `minimal`
# 不在 mini 的词表里，映射成「更弱一档」没有语义依据，直接不列。
_MODEL_LEVELS: dict[tuple[str, str], tuple[EffortLevel, ...]] = {
    ("openrouter", "qwen/qwen4-35b-a3b"): ("off", "low", "high"),
    ("openrouter", "deepseek/deepseek-v4.1-flash-1214"): ("off", "low", "high", "max"),
    ("openrouter", "deepseek/deepseek-chat"): (),
}


def support_for(provider: str, model: str | None) -> EffortSupport:
    """模型级实测表 → provider 级文档表 → 没有开关。"""
    exact = _MODEL_LEVELS.get((provider, model or ""))
    if exact is not None:
        return EffortSupport(exact, _default_of(exact), "model")
    levels = _PROVIDER_LEVELS.get(provider)
    if levels is None:
        return EffortSupport((), None, "none")
    return EffortSupport(levels, _default_of(levels), "provider")


def _default_of(levels: tuple[EffortLevel, ...]) -> EffortLevel | None:
    if not levels:
        return None
    return DEFAULT_EFFORT if DEFAULT_EFFORT in levels else levels[-1]


def resolve(
    provider: str,
    model: str | None,
    requested: EffortLevel | None,
    fallback: EffortLevel,
) -> tuple[EffortLevel | None, EffortLevel | None]:
    """→（生效档位, 被降级掉的档位）。缺省沿用 `fallback`，两者都不支持就落到模型默认档；
    模型没有开关时生效值是 `None`（一个字段都不发），不假装成 `off`。"""
    support = support_for(provider, model)
    if not support.levels:
        return None, requested
    candidate = requested if requested is not None else fallback
    if candidate in support.levels:
        return candidate, None
    return support.default, candidate


def wire(provider: str, model: str | None, level: EffortLevel | None) -> dict[str, str]:
    """请求体里那一项。`off` 在 DeepSeek / OpenRouter 上要显式发 `none`——省略字段等于
    端点的默认档，会把「别思考」翻成「按默认强度思考」；OpenAI 兼容端点没有关闭开关。
    模型没有这个档位时一个字段都不发，避免把不认识的参数塞给端点。"""
    if level is None or provider == "mock" or level not in support_for(provider, model).levels:
        return {}
    if level == "off":
        return {"reasoning_effort": "none"} if provider in ("deepseek", "openrouter") else {}
    return {"reasoning_effort": level}


def catalog() -> dict[str, object]:
    """`GET /models/efforts` 的响应：壳按它渲染「推理等级」列（模型级优先）。"""
    providers = {
        name: {"levels": list(levels), "default": _default_of(levels), "source": "provider"}
        for name, levels in sorted(_PROVIDER_LEVELS.items())
    }
    models = [
        {
            "provider": provider,
            "model": model,
            "levels": list(levels),
            "default": _default_of(levels),
        }
        for (provider, model), levels in sorted(_MODEL_LEVELS.items())
    ]
    return {"providers": providers, "models": models}
