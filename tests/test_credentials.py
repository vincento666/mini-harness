"""seam ⑤：受管凭据的读路径与写路径，以及它接进 `build_provider` 与 bash 后的边界。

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
    KeychainBackend,
    detect_keychain,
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
    home: Path, environ: dict[str, str] | None = None, *, api_key_file: str | None = None
) -> Credentials:
    return Credentials(
        environ={"MINIHNS_HOME": str(home), **(environ or {})}, api_key_file=api_key_file
    )


def _seed(home: Path, text: str, mode: int = 0o600) -> Path:
    path = home / MANAGED_FILENAME
    path.write_text(text, encoding="utf-8")
    path.chmod(mode)
    return path


def _refs(**pairs: str) -> str:
    body = "".join(f'  {name}: "{value}"\n' for name, value in pairs.items())
    return f"version: 1\nrefs:\n{body}"


def test_the_three_layers_resolve_in_order(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED))
    (home / ".env").write_text(f"{_KEY}={_DOTENV}\n", encoding="utf-8")

    assert _creds(home, {_KEY: _ENV}).resolve(_KEY) == _ENV
    assert _creds(home, {_KEY: ""}).resolve(_KEY) == _MANAGED
    assert _creds(home).resolve(_KEY) == _MANAGED
    (home / MANAGED_FILENAME).unlink()
    assert _creds(home).resolve(_KEY) == _DOTENV
    (home / ".env").unlink()
    assert _creds(home).resolve(_KEY) is None


def test_a_broken_file_fails_without_leaking_its_content(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, f'version: 1\nrefs:\n  {_KEY}: "{_MANAGED}"\n  这一行不是合法键值\n')

    broken = _creds(home).resolve(_KEY)
    assert isinstance(broken, CredentialFailure) and broken.code == CREDENTIALS_UNAVAILABLE
    assert "第 4 行" in broken.detail
    assert _MANAGED not in broken.detail and "这一行" not in broken.detail
    # 继承 env 命中时不读文件：坏文件不该让已经生效的密钥失败。
    assert _creds(home, {_KEY: _ENV}).resolve(_KEY) == _ENV
    _seed(home, f'version: 1\nrefs:\n  {_KEY}: ""\n')
    empty = _creds(home).resolve(_KEY)
    assert isinstance(empty, CredentialFailure) and empty.code == CREDENTIALS_UNAVAILABLE


@pytest.mark.skipif(sys.platform == "win32", reason="Windows 不检查 POSIX mode")
def test_a_group_readable_file_is_rejected(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED), mode=0o644)

    result = _creds(home).resolve(_KEY)

    assert isinstance(result, CredentialFailure) and result.code == CREDENTIALS_UNAVAILABLE
    assert "chmod 600" in result.detail and _MANAGED not in result.detail


@pytest.mark.parametrize(
    ("text", "marker"),
    [
        ("version: 2\nrefs:\n", "version"),
        ("refs: {}\n", "refs"),
        ('version: 1\nrefs:\n  BAD-NAME: "sk-x"\n', "refs 条目"),
        ('version: 1\nrefs:\n  KEY: "未闭合\n', "引号"),
        ('version: 1\nrefs:\n  KEY: "\\q"\n', "JSON"),
        ('version: 1\nrefs:\n  KEY: "sk-x"\n  坏行\n', "第 4 行"),
    ],
)
def test_bad_documents_fail_without_leaking_content(tmp_path: Path, text: str, marker: str) -> None:
    home = _home(tmp_path)
    _seed(home, text)

    result = _creds(home).resolve(_KEY)

    assert isinstance(result, CredentialFailure) and result.code == CREDENTIALS_UNAVAILABLE
    assert marker in result.detail
    assert "sk-x" not in result.detail


def test_an_illegal_name_is_a_failure(tmp_path: Path) -> None:
    result = _creds(_home(tmp_path)).resolve("BAD-NAME")

    assert isinstance(result, CredentialFailure) and result.code == CREDENTIALS_UNAVAILABLE


@pytest.mark.skipif(sys.platform == "win32", reason="Windows 上 chmod 只影响只读位")
def test_put_writes_a_private_file_and_keeps_unknown_keys(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, 'version: 1\nfuture:\n  keep: "yes"\nrefs:\n  OTHER_KEY: "sk-other"\n')

    assert _creds(home).put(_KEY, _MANAGED) is None

    assert (home / MANAGED_FILENAME).stat().st_mode & 0o777 == 0o600
    assert home.stat().st_mode & 0o777 == 0o700
    assert list(home.glob("*.tmp")) == []
    text = (home / MANAGED_FILENAME).read_text(encoding="utf-8")
    assert 'keep: "yes"' in text
    assert _creds(home).resolve("OTHER_KEY") == "sk-other"
    assert _creds(home).has(_KEY) is True


def test_write_and_delete_boundaries(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED, OTHER_KEY="sk-other"))

    empty = _creds(home).put(_KEY, "  ")
    illegal = _creds(home).put("BAD-NAME", _MANAGED)

    assert isinstance(empty, CredentialFailure) and empty.code == CREDENTIALS_WRITE_FAILED
    assert isinstance(illegal, CredentialFailure) and illegal.code == CREDENTIALS_WRITE_FAILED
    assert _creds(home).delete(_KEY) is None
    assert _creds(home).resolve(_KEY) is None
    assert _creds(home).resolve("OTHER_KEY") == "sk-other"


def test_write_lock_timeout_keeps_the_file_untouched(tmp_path: Path) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED))
    (home / LOCK_FILENAME).write_text("被别人持有", encoding="utf-8")

    result = Credentials(environ={"MINIHNS_HOME": str(home)}, lock_timeout=0.05).put(
        "OTHER_KEY", "sk-other"
    )

    assert isinstance(result, CredentialFailure) and result.code == CREDENTIALS_WRITE_FAILED
    assert _creds(home).resolve("OTHER_KEY") is None
    assert list(home.glob("*.tmp")) == []


def test_dotenv_syntax_and_explicit_file(tmp_path: Path) -> None:
    home = _home(tmp_path)
    explicit = tmp_path / "keys.env"
    explicit.write_text(
        "# 注释\nexport DEEPSEEK_API_KEY='sk-quoted'\nOTHER_KEY=bare  # 行尾注释\n",
        encoding="utf-8",
    )

    assert _creds(home, api_key_file=str(explicit)).resolve(_KEY) == "sk-quoted"
    assert _creds(home, api_key_file=str(explicit)).resolve("OTHER_KEY") == "bare"
    gone = _creds(home, api_key_file=str(tmp_path / "missing.env")).resolve(_KEY)
    assert isinstance(gone, CredentialFailure) and gone.code == CREDENTIALS_UNAVAILABLE
    broken = tmp_path / "broken.env"
    broken.write_text("不是键值\n", encoding="utf-8")
    malformed = _creds(home, api_key_file=str(broken)).resolve(_KEY)
    assert isinstance(malformed, CredentialFailure) and malformed.code == CREDENTIALS_UNAVAILABLE


def _build(home: Path) -> object:
    return build_provider(
        "openai",
        base_url="https://example.invalid/v1",
        model="m",
        api_key_env=_KEY,
        proxy=None,
        reasoning_effort="off",
        fixture=None,
        environ={"MINIHNS_HOME": str(home)},
    )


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
    # O4：自定义 `--api-key-env` 名不在预设表、也不在受管文件里，靠调用方把自己那一跑的名字传进来。
    custom = sanitized_environ(
        {"MINIHNS_TEST_KEY": "sk-custom", "PATH": "/usr/bin"}, ["MINIHNS_TEST_KEY"]
    )
    assert "MINIHNS_TEST_KEY" not in custom
    assert custom["PATH"] == "/usr/bin"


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


@pytest.mark.skipif(sys.platform == "win32", reason="Windows 的 shell 引号方言不同，另有一层判定")
async def test_a_custom_api_key_env_never_reaches_a_bash_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """O4：`--api-key-env MINIHNS_TEST_KEY` 这种自定义名字也要在 bash 子进程里消失（PATH 不动）。"""
    from types import SimpleNamespace

    from mini_harness.loop.settings import ProviderEndpoint
    from mini_harness.tools.bash_tools import BashArgs, run_bash
    from mini_harness.tools.command_runner import PosixCommandRunner
    from mini_harness.tools.fences import DispatchContext

    custom = "sk-custom-5555"
    monkeypatch.setenv("MINIHNS_TEST_KEY", custom)
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "probe.py").write_text(
        "import os\n"
        "print('KEY=' + os.environ.get('MINIHNS_TEST_KEY', '<absent>'))\n"
        "print('PATH=' + os.environ.get('PATH', '<absent>'))\n",
        encoding="utf-8",
    )
    session = SimpleNamespace(
        settings=SimpleNamespace(
            endpoint=ProviderEndpoint("https://example.invalid/v1", "m", "MINIHNS_TEST_KEY")
        ),
        components=SimpleNamespace(runner=PosixCommandRunner()),
    )
    context = DispatchContext(
        workspace=workspace, sandbox="workspace-write", approval="auto", session=session
    )

    result = await run_bash(BashArgs(command=f"{sys.executable} probe.py"), context)

    assert "KEY=<absent>" in result.content
    assert f"PATH={os.environ.get('PATH', '')}" in result.content
    assert custom not in result.content


class _FakeKeychain:
    """注入的兄弟后端：只实现 seam 的 `read`，不碰真实钥匙串（F5 之前也不读真值）。"""

    def __init__(self, value: str | None = None, error: Exception | None = None) -> None:
        self.value = value
        self.error = error

    def read(self, name: str) -> str | None:
        if self.error is not None:
            raise self.error
        return self.value


def test_keychain_detection_is_platform_scoped() -> None:
    found = detect_keychain(platform="darwin", which=lambda name: f"/usr/bin/{name}")
    assert isinstance(found, KeychainBackend)
    assert found.executable == "security"

    found = detect_keychain(platform="linux", which=lambda name: f"/usr/bin/{name}")
    assert isinstance(found, KeychainBackend)
    assert found.executable == "secret-tool"

    assert detect_keychain(platform="win32", which=lambda name: "x") is None
    assert detect_keychain(platform="darwin", which=lambda name: None) is None

    def broken(name: str) -> str | None:
        raise OSError("探测不可用")

    assert detect_keychain(platform="linux", which=broken) is None


def test_keychain_backend_reads_nothing_until_f5() -> None:
    backend = KeychainBackend("security")

    assert backend.read(_KEY) is None


def test_a_keychain_value_wins_within_the_managed_layer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED))
    monkeypatch.setattr(
        "mini_harness.credentials.detect_keychain", lambda: _FakeKeychain("sk-keychain-9999")
    )

    assert _creds(home).resolve(_KEY) == "sk-keychain-9999"
    # 继承 env 仍是最高层：keychain 可用也不改变顺序。
    assert _creds(home, {_KEY: _ENV}).resolve(_KEY) == _ENV


def test_keychain_failure_falls_back_to_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED))
    monkeypatch.setattr(
        "mini_harness.credentials.detect_keychain",
        lambda: _FakeKeychain(error=RuntimeError("sk-leak-8888 拒绝")),
    )

    assert _creds(home).resolve(_KEY) == _MANAGED


def test_an_empty_keychain_value_falls_back_to_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED))
    monkeypatch.setattr("mini_harness.credentials.detect_keychain", lambda: _FakeKeychain(""))

    assert _creds(home).resolve(_KEY) == _MANAGED


def test_keychain_detection_failure_falls_back_to_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED))

    def broken() -> KeychainBackend:
        raise RuntimeError("dbus 拒绝")

    monkeypatch.setattr("mini_harness.credentials.detect_keychain", broken)

    assert _creds(home).resolve(_KEY) == _MANAGED


def test_the_file_remains_the_default_without_a_keychain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED))
    (home / ".env").write_text(f"{_KEY}={_DOTENV}\n", encoding="utf-8")
    monkeypatch.setattr("mini_harness.credentials.detect_keychain", lambda: None)

    assert _creds(home).resolve(_KEY) == _MANAGED
    (home / MANAGED_FILENAME).unlink()
    assert _creds(home).resolve(_KEY) == _DOTENV


def test_hot_update_survives_an_available_keychain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = _home(tmp_path)
    _seed(home, _refs(DEEPSEEK_API_KEY=_MANAGED))
    monkeypatch.setattr(
        "mini_harness.credentials.detect_keychain", lambda: KeychainBackend("security")
    )

    first = _build(home)
    assert not isinstance(first, ProviderBuildFailure)
    _seed(home, _refs(DEEPSEEK_API_KEY="sk-rotated-7777"))
    second = _build(home)

    assert not isinstance(second, ProviderBuildFailure)
    assert first[0]._api_key == _MANAGED
    assert second[0]._api_key == "sk-rotated-7777"
