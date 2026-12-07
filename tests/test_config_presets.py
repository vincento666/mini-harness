"""seam ②：provider 预设表——预设填的是没被给的那几项，MUST NOT 覆盖已给出的那一项。

判的是 `layer_settings` 出来的那三项配对：provider 名字说 openai，端点三项就得是 openai 的预设。
今天这四个默认是两套不相关的东西（provider 默认 mock、端点默认 deepseek），所以
`--provider openai` 不带 `--base-url` 连的是 deepseek 端点。
"""

from __future__ import annotations

import argparse

from mini_harness.config.layering import layer_settings
from mini_harness.loop.settings import PROVIDER_NAMES, PROVIDER_PRESETS


def _layered(provider: str, config: dict[str, object] | None = None) -> object:
    """只给 provider，端点三项一律「没给」：判的就是预设本身。"""
    args = argparse.Namespace(provider=provider)
    return layer_settings(args, config or {})


def test_the_openai_preset_is_openai_not_deepseek() -> None:
    layered = _layered("openai")

    assert layered.base_url == "https://api.openai.com/v1"
    assert layered.model is None
    assert layered.api_key_env == "MINIHNS_API_KEY"


def test_the_deepseek_preset_is_the_deepseek_triple() -> None:
    layered = _layered("deepseek")

    assert layered.base_url == "https://api.deepseek.com"
    assert layered.model == "deepseek-chat"
    assert layered.api_key_env == "DEEPSEEK_API_KEY"


def test_the_openrouter_preset_carries_the_verification_model() -> None:
    """功能验证与调优的默认端点：一个 flag 就够，三项都由预设补齐。"""
    layered = _layered("openrouter")

    assert layered.base_url == "https://openrouter.ai/api/v1"
    assert layered.model == "qwen/qwen4-35b-a3b"
    assert layered.api_key_env == "OPENROUTER_API_KEY"


def test_a_given_model_beats_the_openrouter_default() -> None:
    """预设只填没给的：显式 `--model` 时不能被 qwen 顶掉。"""
    args = argparse.Namespace(provider="openrouter", model="别的模型")
    layered = layer_settings(args, {})

    assert layered.model == "别的模型"
    assert layered.base_url == "https://openrouter.ai/api/v1"
    assert layered.api_key_env == "OPENROUTER_API_KEY"


def test_the_mock_preset_has_no_endpoint() -> None:
    layered = _layered("mock")

    assert layered.base_url is None
    assert layered.model is None
    assert layered.api_key_env is None


def test_the_preset_never_overrides_a_flag_that_was_given() -> None:
    """CLI 给过的那一项预设一项都不覆盖：三项全给时生效的就是给进去的三项。"""
    args = argparse.Namespace(
        provider="openai",
        base_url="http://127.0.0.1:8300/v1",
        model="q",
        api_key_env="MINIHNS_TEST_PRESET_ENV",
    )

    layered = layer_settings(args, {})

    assert layered.base_url == "http://127.0.0.1:8300/v1"
    assert layered.model == "q"
    assert layered.api_key_env == "MINIHNS_TEST_PRESET_ENV"


def test_the_preset_never_overrides_a_model_the_config_file_gave() -> None:
    """配置文件给过 `model` 时预设同样不覆盖它，没给的那两项才落到预设。"""
    args = argparse.Namespace(provider="openai")

    layered = layer_settings(args, {"model": "config-model"})

    assert layered.model == "config-model"
    assert layered.base_url == "https://api.openai.com/v1"
    assert layered.api_key_env == "MINIHNS_API_KEY"


def test_a_config_file_provider_gets_its_own_preset() -> None:
    """provider 取自配置文件时预设同样生效：端点三项跟着这个名字走。"""
    args = argparse.Namespace()

    layered = layer_settings(args, {"provider": "deepseek"})

    assert layered.provider == "deepseek"
    assert layered.base_url == "https://api.deepseek.com"
    assert layered.model == "deepseek-chat"
    assert layered.api_key_env == "DEEPSEEK_API_KEY"


def test_the_key_present_makes_openai_the_builtin_default() -> None:
    """CLI 与配置文件都没给 provider 时，内置默认这一层看 `MINIHNS_API_KEY` 在场。"""
    args = argparse.Namespace()

    layered = layer_settings(args, {}, {"MINIHNS_API_KEY": "sk-from-the-test-env"})

    assert layered.provider == "openai"
    assert layered.api_key_env == "MINIHNS_API_KEY"


def test_no_key_means_the_builtin_default_is_still_mock() -> None:
    """未设与设为空串是同一条：空串不是密钥，默认就还是 mock。"""
    without = layer_settings(argparse.Namespace(), {}, {})
    empty = layer_settings(argparse.Namespace(), {}, {"MINIHNS_API_KEY": ""})

    assert without.provider == "mock"
    assert empty.provider == "mock"


def test_a_given_provider_is_not_overridden_by_the_key() -> None:
    """密钥在场只填内置默认那一层：配置文件写了 provider 就不看环境。"""
    from_config = layer_settings(
        argparse.Namespace(), {"provider": "mock"}, {"MINIHNS_API_KEY": "x"}
    )
    from_flag = layer_settings(argparse.Namespace(provider="mock"), {}, {"MINIHNS_API_KEY": "x"})

    assert from_config.provider == "mock"
    assert from_flag.provider == "mock"


def test_every_provider_name_has_a_preset_with_the_two_required_slots() -> None:
    """词表与预设表必须同名单：CLI 里「非 mock 就有 base_url 与 api_key_env」靠这一条成立。

    `cli/main.py` 那两处 `assert ... is not None` 的前提是「名字被 CLI 认了就一定有预设、
    且预设里这两项不是 None」。这条判据钉的就是这个前提——往词表里加一个名字而预设表没跟上，
    红在这里，而不是红在用户面前的一条 `AssertionError`。
    """
    assert tuple(PROVIDER_PRESETS) == PROVIDER_NAMES

    for name in PROVIDER_NAMES:
        preset = PROVIDER_PRESETS[name]
        if name == "mock":
            assert preset.base_url is None
            assert preset.api_key_env is None
            continue
        assert preset.base_url is not None, f"{name} 预设没有 base_url 默认"
        assert preset.api_key_env is not None, f"{name} 预设没有 api_key_env 默认"
