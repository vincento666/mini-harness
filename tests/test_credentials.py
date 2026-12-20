"""seam ⑤：受管凭据的三层解析、权限、原子写、跨进程锁与子进程环境清洗。

判据钉值不钉形状：三层各给一个不同的值，看解析到的是哪一个；失败只看错误码、行号与
「detail 里没有密钥」，不看文案。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from mini_harness.credentials import (
    CREDENTIALS_UNAVAILABLE,
    CREDENTIALS_WRITE_FAILED,
    LOCK_FILENAME,
    MANAGED_FILENAME,
    CredentialFailure,
    Credentials,
    sanitized_environ,
)
from mini_harness.session.assembly import ProviderBuildFailure, build_provider

_KEY = "DEEPSEEK_API_KEY"
_ENV = "sk-env-1111"
_MANAGED = "sk-managed-2222"
_DOTENV = "sk-dotenv-3333"


def _home(tmp_path: Path) -> Path:
    home = tmp_path / "home"
    home.mkdir()
    return home


def _creds(
    home: Path,
    environ: dict[str, str] | None = None,
    *,
    api_key_file: str | None = None,
    lock_timeout: float = 5.0,
) -> Credentials:
    return Credentials(
        environ={"MINIHNS_HOME": str(home), **(environ or {})},
        api_key_file=api_key_file,
        lock_timeout=lock_timeout,
    )


def _seed(home: Path, text: str, mode: int = 0o600) -> Path:
    path = home / MANAGED_FILENAME
    path.write_text(text, encoding="utf-8")
    path.chmod(mode)
    return path


def _refs(**pairs: str) -> str:
    body = "".join(f'  {name}: "{value}"\n' for name, value in pairs.items())
    return f"version: 1\nrefs:\n{body}"


def _build(home: Path, api_key_file: str | None = None) -> object:
    return build_provider(
        "openai",
        base_url="https://example.invalid/v1",
        model="m",
        api_key_env=_KEY,
        proxy=None,
        reasoning_effort="off",
        fixture=None,
        environ={"MINIHNS_HOME": str(home)},
        api_key_file=api_key_file,
    )


def test_resolution_order_is_env_then_managed_then_dotenv(tmp_path: Path) -> None:
    home = _home(tmp_path)
    managed = _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED))
    (home / ".env").write_text(f"{_KEY}={_DOTENV}\n", encoding="utf-8")

    assert _creds(home, {_KEY: _ENV}).resolve(_KEY) == _ENV
    assert _creds(home).resolve(_KEY) == _MANAGED
    managed.unlink()
    assert _creds(home).resolve(_KEY) == _DOTENV
    (home / ".env").unlink()
    assert _creds(home).resolve(_KEY) is None


def test_empty_inherited_value_yields_to_the_managed_file(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED))

    assert _creds(home, {_KEY: ""}).resolve(_KEY) == _MANAGED
    assert _creds(home, {_KEY: ""}).has(_KEY) is True


def test_a_broken_managed_file_is_not_read_when_env_wins(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, "version: 1\nrefs:\n  坏行\n")

    assert _creds(home, {_KEY: _ENV}).resolve(_KEY) == _ENV


def test_a_broken_managed_file_fails_without_leaking_the_line(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, f'version: 1\nrefs:\n  {_KEY}: "{_MANAGED}"\n  这一行不是合法键值\n')

    result = _creds(home).resolve(_KEY)

    assert isinstance(result, CredentialFailure)
    assert result.code == CREDENTIALS_UNAVAILABLE
    assert "第 4 行" in result.detail
    assert _MANAGED not in result.detail
    assert "这一行" not in result.detail


def test_an_empty_ref_value_is_a_load_error(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, f'version: 1\nrefs:\n  {_KEY}: ""\n')

    result = _creds(home).resolve(_KEY)

    assert isinstance(result, CredentialFailure)
    assert result.code == CREDENTIALS_UNAVAILABLE


@pytest.mark.skipif(sys.platform == "win32", reason="Windows 不检查 POSIX mode")
def test_group_or_other_readable_file_is_rejected(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED), mode=0o644)

    result = _creds(home).resolve(_KEY)

    assert isinstance(result, CredentialFailure)
    assert result.code == CREDENTIALS_UNAVAILABLE
    assert "chmod 600" in result.detail
    assert _MANAGED not in result.detail


@pytest.mark.skipif(sys.platform == "win32", reason="Windows 上 chmod 只影响只读位")
def test_put_writes_a_private_file_and_leaves_no_temporary_behind(tmp_path: Path) -> None:
    home = _home(tmp_path)

    assert _creds(home).put(_KEY, _MANAGED) is None

    path = home / MANAGED_FILENAME
    assert path.stat().st_mode & 0o777 == 0o600
    assert home.stat().st_mode & 0o777 == 0o700
    assert list(home.glob("*.tmp")) == []
    assert _creds(home).resolve(_KEY) == _MANAGED


def test_put_keeps_unknown_top_level_keys(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, 'version: 1\nfuture:\n  keep: "yes"\nrefs:\n  OTHER_KEY: "sk-other"\n')

    assert _creds(home).put(_KEY, _MANAGED) is None

    text = (home / MANAGED_FILENAME).read_text(encoding="utf-8")
    assert 'keep: "yes"' in text
    assert _creds(home).resolve("OTHER_KEY") == "sk-other"
    assert _creds(home).resolve(_KEY) == _MANAGED


def test_put_rejects_an_empty_secret_and_an_illegal_name(tmp_path: Path) -> None:
    home = _home(tmp_path)
    creds = _creds(home)

    empty = creds.put(_KEY, "  ")
    illegal = creds.put("BAD-NAME", _MANAGED)

    assert isinstance(empty, CredentialFailure) and empty.code == CREDENTIALS_WRITE_FAILED
    assert isinstance(illegal, CredentialFailure) and illegal.code == CREDENTIALS_WRITE_FAILED
    assert not (home / MANAGED_FILENAME).exists()


def test_delete_removes_only_its_own_key(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED, OTHER_KEY="sk-other"))

    assert _creds(home).delete(_KEY) is None

    assert _creds(home).resolve(_KEY) is None
    assert _creds(home).resolve("OTHER_KEY") == "sk-other"


def test_write_lock_timeout_keeps_the_file_untouched(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED))
    (home / LOCK_FILENAME).write_text("被别人持有", encoding="utf-8")

    result = _creds(home, lock_timeout=0.05).put("OTHER_KEY", "sk-other")

    assert isinstance(result, CredentialFailure)
    assert result.code == CREDENTIALS_WRITE_FAILED
    assert _creds(home).resolve("OTHER_KEY") is None
    assert list(home.glob("*.tmp")) == []


def test_dotenv_syntax_and_explicit_file(tmp_path: Path) -> None:
    home = _home(tmp_path)
    explicit = tmp_path / "keys.env"
    explicit.write_text(
        "# 注释\nexport DEEPSEEK_API_KEY='sk-quoted'\nOTHER_KEY=bare  # 行尾注释\n",
        encoding="utf-8",
    )
    missing = tmp_path / "missing.env"

    assert _creds(home, api_key_file=str(explicit)).resolve(_KEY) == "sk-quoted"
    assert _creds(home, api_key_file=str(explicit)).resolve("OTHER_KEY") == "bare"
    gone = _creds(home, api_key_file=str(missing)).resolve(_KEY)
    assert isinstance(gone, CredentialFailure) and gone.code == CREDENTIALS_UNAVAILABLE
    # 默认 .env 不存在是正常的：没有这一层，继续报「没有密钥」。
    assert _creds(home).resolve(_KEY) is None


def test_build_provider_resolves_every_call_and_keeps_built_instances(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED))

    first = _build(home)
    assert not isinstance(first, ProviderBuildFailure)
    provider, _ = first
    _seed(home, _refs(DEEPSEEK_API_KEY="sk-rotated-4444"))
    second = _build(home)

    assert not isinstance(second, ProviderBuildFailure)
    assert provider._api_key == _MANAGED  # 已建实例不中途换 key（F4）
    assert second[0]._api_key == "sk-rotated-4444"


def test_missing_key_names_the_three_sources(tmp_path: Path) -> None:
    home = _home(tmp_path)

    result = _build(home)

    assert isinstance(result, ProviderBuildFailure)
    assert result.code == "INVALID_ARGUMENT"
    assert _KEY in result.detail
    assert str(home / MANAGED_FILENAME) in result.detail
    assert str(home / ".env") in result.detail


def test_sanitized_environ_drops_known_key_names(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(MINIHNS_PROVIDER_CUSTOM_API_KEY="sk-custom"))
    environ = {
        "MINIHNS_HOME": str(home),
        "DEEPSEEK_API_KEY": _MANAGED,
        "MINIHNS_PROVIDER_CUSTOM_API_KEY": "sk-custom",
        "PATH": "/usr/bin",
    }

    sanitized = sanitized_environ(environ)

    assert "DEEPSEEK_API_KEY" not in sanitized
    assert "MINIHNS_PROVIDER_CUSTOM_API_KEY" not in sanitized
    assert sanitized["PATH"] == "/usr/bin"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows 的 shell 引号方言不同，另有一层判定")
async def test_bash_child_does_not_inherit_known_secrets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mini_harness.tools.command_runner import PosixCommandRunner

    home = _home(tmp_path)
    _seed(home, _refs(MINIHNS_PROVIDER_CUSTOM_API_KEY="sk-custom"))
    monkeypatch.setenv("MINIHNS_HOME", str(home))
    monkeypatch.setenv("DEEPSEEK_API_KEY", _MANAGED)
    monkeypatch.setenv("MINIHNS_PROVIDER_CUSTOM_API_KEY", "sk-custom")
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "probe.py").write_text(
        "import os\n"
        "for name in ('DEEPSEEK_API_KEY', 'MINIHNS_PROVIDER_CUSTOM_API_KEY', 'PATH'):\n"
        "    print(f'{name}={os.environ.get(name, \"<absent>\")}')\n",
        encoding="utf-8",
    )

    result = await PosixCommandRunner().run(
        f"{sys.executable} probe.py",
        cwd=workspace,
        timeout_seconds=30,
        sandbox="workspace-write",
    )

    assert "DEEPSEEK_API_KEY=<absent>" in result.output
    assert "MINIHNS_PROVIDER_CUSTOM_API_KEY=<absent>" in result.output
    assert f"PATH={os.environ.get('PATH', '')}" in result.output
