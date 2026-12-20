"""seam ⑤：受管凭据的读路径——三层解析、扁平 YAML / dotenv 解析与权限判定。

判据钉值不钉形状：三层各给一个不同的值，看解析到的是哪一个；失败只看错误码、行号与
「detail 里没有密钥」，不看文案。写路径（原子写、锁、put/delete）的判据在 `a3` 追加。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from mini_harness.credentials import (
    CREDENTIALS_UNAVAILABLE,
    MANAGED_FILENAME,
    CredentialFailure,
    Credentials,
)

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
