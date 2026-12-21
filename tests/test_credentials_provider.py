"""seam ⑤：`build_provider` 接上受管凭据（三层解析、热更新边界、失败码）。

判据钉「值」：建出来的实例拿到的密钥、失败码，以及每次调用都重新解析（热更新的机制）。
`environ` 只传字典，不碰进程环境，也不把值写回环境。
"""

from __future__ import annotations

import os
from pathlib import Path

from mini_harness.credentials import CREDENTIALS_FILENAME, CREDENTIALS_UNAVAILABLE, Credentials
from mini_harness.session.assembly import ProviderBuildFailure, build_provider

NAME = "DEEPSEEK_API_KEY"
SECRET = "sk-first-0123456789abcdef"
SECOND = "sk-second-0123456789abcdef"
# 与 SECOND 等长：紧邻重写后文件大小不变，只有内容变。
SAME_SIZE_SECOND = "sk-second-fedcba9876543210"


def _build(
    home: Path, *, environ: dict[str, str] | None = None, api_key_file: str | None = None
) -> object:
    merged = {"MINIHNS_HOME": str(home), "OPENAI_API_KEY": ""}
    merged.update(environ or {})
    return build_provider(
        "openai",
        base_url="http://127.0.0.1:9/v1",
        model="test-model",
        api_key_env=NAME,
        proxy=None,
        reasoning_effort="off",
        fixture=None,
        environ=merged,
        api_key_file=api_key_file,
    )


def _managed_key(built: object) -> object:
    assert isinstance(built, tuple)
    key = getattr(built[0], "_api_key", None)
    # 建出来的实例拿的是「每次请求解析」的来源（F4），不是启动期快照。
    return key() if callable(key) else key


def test_the_built_provider_resolves_the_key_per_request(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(home, SECRET)
    built = _build(home)
    assert isinstance(built, tuple)
    source = built[0]._api_key
    assert callable(source)

    _write_managed(home, SECOND)

    assert source() == SECOND


def test_the_built_provider_stops_sending_a_key_that_disappeared(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(home, SECRET)
    built = _build(home)
    assert isinstance(built, tuple)
    source = built[0]._api_key

    (home / CREDENTIALS_FILENAME).unlink()

    assert source() is None


def _write_managed(home: Path, secret: str) -> None:
    home.mkdir(parents=True, exist_ok=True)
    path = home / CREDENTIALS_FILENAME
    path.write_text(f'version: 1\nrefs:\n  {NAME}: "{secret}"\n', encoding="utf-8")
    os.chmod(path, 0o600)


def test_managed_file_supplies_the_key(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(home, SECRET)

    built = _build(home)

    assert _managed_key(built) == SECRET


def test_key_file_parameter_is_the_lowest_layer(tmp_path: Path) -> None:
    home = tmp_path / "home"
    key_file = tmp_path / "keys.env"
    key_file.write_text(f"{NAME}={SECRET}\n", encoding="utf-8")

    built = _build(home, api_key_file=str(key_file))

    assert _managed_key(built) == SECRET


def test_each_call_resolves_again(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(home, SECRET)
    first = _build(home)

    _write_managed(home, SECOND)

    # 已建实例也读新值（F4）：解析发生在请求时，不发生在构造时。
    assert _managed_key(first) == SECOND
    assert _managed_key(_build(home)) == SECOND


def test_each_build_resolves_after_same_size_rewrite(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert Credentials(environ={}, home=home).put(NAME, SECOND) is None
    first = _build(home)
    assert _managed_key(first) == SECOND

    path = home / CREDENTIALS_FILENAME
    before = path.stat()
    assert Credentials(environ={}, home=home).put(NAME, SAME_SIZE_SECOND) is None
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert path.stat().st_size == before.st_size

    # 同长度紧邻重写也换代：先失效缓存再解析，旧实例同样看到新值。
    assert _managed_key(first) == SAME_SIZE_SECOND


def test_missing_key_names_the_three_layers(tmp_path: Path) -> None:
    home = tmp_path / "home"

    built = _build(home)

    assert isinstance(built, ProviderBuildFailure)
    assert built.code == "INVALID_ARGUMENT"
    assert NAME in built.detail
    assert str(home / CREDENTIALS_FILENAME) in built.detail
    assert str(home / ".env") in built.detail


def test_corrupt_credentials_fail_before_any_request(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(home, SECRET)
    (home / CREDENTIALS_FILENAME).write_text(f"refs:\n  {NAME}: {SECRET}\n坏行\n", encoding="utf-8")

    built = _build(home)

    assert isinstance(built, ProviderBuildFailure)
    assert built.code == CREDENTIALS_UNAVAILABLE
    assert SECRET not in built.detail


def test_resolution_does_not_mutate_environ(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(home, SECRET)
    environ = {"MINIHNS_HOME": str(home)}

    _build(home, environ=environ)

    assert environ == {"MINIHNS_HOME": str(home)}
