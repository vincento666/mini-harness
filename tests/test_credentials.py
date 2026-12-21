"""seam ⑤：受管凭据层（三层解析、原子写、跨进程锁、只读回退）。

判据钉「值」：文件权限 0600 / 目录 0700、磁盘上的形状、失败码，以及诊断里不出现密钥值。
每个用例都用临时 `MINIHNS_HOME`，不读也不写真实家目录。
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from mini_harness.credentials import (
    CREDENTIALS_FILENAME,
    CREDENTIALS_UNAVAILABLE,
    CREDENTIALS_WRITE_FAILED,
    DEFAULT_ENV_FILENAME,
    CredentialFailure,
    Credentials,
    SecretToolKeychain,
    detect_keychain,
    sanitized_environ,
)

NAME = "DEEPSEEK_API_KEY"
OTHER_NAME = "OPENAI_API_KEY"
SECRET = "sk-managed-0123456789abcdef"
OTHER_SECRET = "sk-other-0123456789abcdef"
# 与 SECRET 等长：紧邻重写后文件大小不变，只有内容变。
SAME_SIZE_SECRET = "sk-managed-fedcba9876543210"
# 等长的键名与值：delete + put 后整份文件回到缓存时的字节数。
SHORT_NAME = "AAA_KEY"
OTHER_SHORT_NAME = "BBB_KEY"
SHORT_SECRET = "sk-aaa-0123456789"
OTHER_SHORT_SECRET = "sk-bbb-0123456789"

POSIX_ONLY = pytest.mark.skipif(os.name != "posix", reason="POSIX 权限位只在这里可判")


def _cred(
    home: Path,
    *,
    environ: dict[str, str] | None = None,
    api_key_file: str | None = None,
    keychain: object | None = None,
    lock_timeout: float = 5.0,
) -> Credentials:
    return Credentials(
        environ={} if environ is None else environ,
        home=home,
        api_key_file=api_key_file,
        keychain=keychain,  # type: ignore[arg-type]
        lock_timeout=lock_timeout,
    )


class _Keychain:
    """注入用的钥匙串兄弟后端：不碰真实钥匙串，只回答固定的读/写结果。"""

    name = "fake"

    def __init__(self, values: dict[str, str] | None = None, *, fail: bool = False) -> None:
        self.values = dict(values or {})
        self.fail = fail
        self.written: list[tuple[str, str]] = []

    def get(self, name: str) -> str | None:
        if self.fail:
            raise OSError("keychain 不可用")
        return self.values.get(name)

    def set(self, name: str, secret: str) -> bool:
        if self.fail:
            raise OSError("keychain 不可用")
        self.written.append((name, secret))
        self.values[name] = secret
        return True

    def delete(self, name: str) -> bool:
        if self.fail:
            raise OSError("keychain 不可用")
        self.values.pop(name, None)
        return True


def _write_managed(home: Path, text: str, *, mode: int = 0o600) -> Path:
    home.mkdir(parents=True, exist_ok=True)
    path = home / CREDENTIALS_FILENAME
    path.write_text(text, encoding="utf-8")
    os.chmod(path, mode)
    return path


def test_env_wins_over_managed_file_and_dotenv(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(home, f'version: 1\nrefs:\n  {NAME}: "{SECRET}"\n')
    key_file = tmp_path / "keys.env"
    key_file.write_text(f"{NAME}=sk-from-dotenv\n", encoding="utf-8")

    resolved = _cred(home, environ={NAME: "sk-from-env"}, api_key_file=str(key_file)).resolve(NAME)

    assert resolved == "sk-from-env"


def test_empty_env_falls_through_to_managed_file(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None

    resolved = _cred(home, environ={NAME: ""}).resolve(NAME)

    assert resolved == SECRET


def test_managed_file_fills_missing_env(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None

    assert _cred(home, environ={}).resolve(NAME) == SECRET


def test_dotenv_is_lowest_fallback(tmp_path: Path) -> None:
    home = tmp_path / "home"
    key_file = tmp_path / "keys.env"
    key_file.write_text(
        f'# 注释行\n\nexport {NAME}="sk-from-dotenv"\n',
        encoding="utf-8",
    )

    assert _cred(home, api_key_file=str(key_file)).resolve(NAME) == "sk-from-dotenv"


def test_explicit_key_file_missing_is_unavailable(tmp_path: Path) -> None:
    home = tmp_path / "home"
    missing = tmp_path / "nope.env"

    resolved = _cred(home, api_key_file=str(missing)).resolve(NAME)

    assert isinstance(resolved, CredentialFailure)
    assert resolved.code == CREDENTIALS_UNAVAILABLE
    assert str(missing) in resolved.detail
    assert SECRET not in resolved.detail


def test_explicit_key_file_bad_format_is_unavailable_without_content(tmp_path: Path) -> None:
    home = tmp_path / "home"
    key_file = tmp_path / "keys.env"
    key_file.write_text(f"{NAME}={SECRET}\n没有等号的一行 {SECRET}\n", encoding="utf-8")

    resolved = _cred(home, api_key_file=str(key_file)).resolve(NAME)

    assert isinstance(resolved, CredentialFailure)
    assert resolved.code == CREDENTIALS_UNAVAILABLE
    assert "第 2 行" in resolved.detail
    assert SECRET not in resolved.detail


def test_default_dotenv_absent_is_normal(tmp_path: Path) -> None:
    home = tmp_path / "home"

    assert _cred(home).resolve(NAME) is None


def test_default_dotenv_is_read(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir(parents=True)
    (home / DEFAULT_ENV_FILENAME).write_text(f"{NAME}=sk-default-dotenv\n", encoding="utf-8")

    assert _cred(home).resolve(NAME) == "sk-default-dotenv"


def test_invalid_name_is_unavailable(tmp_path: Path) -> None:
    resolved = _cred(tmp_path / "home").resolve("9BAD-NAME")

    assert isinstance(resolved, CredentialFailure)
    assert resolved.code == CREDENTIALS_UNAVAILABLE
    assert "9BAD-NAME" in resolved.detail


@POSIX_ONLY
def test_put_creates_0700_dir_and_0600_file(tmp_path: Path) -> None:
    home = tmp_path / "home"

    assert _cred(home).put(NAME, SECRET) is None

    path = home / CREDENTIALS_FILENAME
    assert stat.S_IMODE(home.stat().st_mode) == 0o700
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    text = path.read_text(encoding="utf-8")
    assert text.startswith("version: 1\nrefs:\n")
    assert f"  {NAME}: {json.dumps(SECRET)}" in text


def test_put_preserves_unknown_top_level_keys(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(
        home,
        f'version: 1\nnote: "留给后续"\nrefs:\n  {OTHER_NAME}: "{OTHER_SECRET}"\n',
    )

    assert _cred(home).put(NAME, SECRET) is None

    text = (home / CREDENTIALS_FILENAME).read_text(encoding="utf-8")
    assert 'note: "留给后续"' in text
    assert _cred(home).resolve(OTHER_NAME) == OTHER_SECRET
    assert _cred(home).resolve(NAME) == SECRET


def test_empty_secret_is_rejected(tmp_path: Path) -> None:
    failure = _cred(tmp_path / "home").put(NAME, "")

    assert isinstance(failure, CredentialFailure)
    assert failure.code == CREDENTIALS_WRITE_FAILED
    assert not (tmp_path / "home" / CREDENTIALS_FILENAME).exists()


def test_corrupt_file_is_unavailable_without_content(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(home, f"refs:\n  {NAME}: {SECRET}\n这不是键值对\n")

    resolved = _cred(home).resolve(NAME)

    assert isinstance(resolved, CredentialFailure)
    assert resolved.code == CREDENTIALS_UNAVAILABLE
    assert "第 3 行" in resolved.detail
    assert SECRET not in resolved.detail


def test_empty_value_in_refs_is_unavailable(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(home, f'version: 1\nrefs:\n  {NAME}: ""\n')

    resolved = _cred(home).resolve(NAME)

    assert isinstance(resolved, CredentialFailure)
    assert resolved.code == CREDENTIALS_UNAVAILABLE
    assert SECRET not in resolved.detail


@POSIX_ONLY
def test_permissions_too_wide_are_rejected_without_value(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None
    os.chmod(home / CREDENTIALS_FILENAME, 0o644)

    resolved = _cred(home).resolve(NAME)

    assert isinstance(resolved, CredentialFailure)
    assert resolved.code == CREDENTIALS_UNAVAILABLE
    assert "chmod 600" in resolved.detail
    assert SECRET not in resolved.detail


def test_lock_timeout_keeps_original_and_leaves_no_temp(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None
    lock = home / ".credentials.lock"
    lock.write_text("held", encoding="utf-8")

    failure = _cred(home, lock_timeout=0.05).put(OTHER_NAME, OTHER_SECRET)
    lock.unlink()

    assert isinstance(failure, CredentialFailure)
    assert failure.code == CREDENTIALS_WRITE_FAILED
    text = (home / CREDENTIALS_FILENAME).read_text(encoding="utf-8")
    assert OTHER_SECRET not in text
    assert SECRET in text
    assert list(home.glob("*.tmp")) == []


def test_lock_is_exclusive_across_processes(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None
    lock = home / ".credentials.lock"
    lock.write_text("held", encoding="utf-8")

    child = subprocess.run(
        [
            sys.executable,
            "-c",
            _CHILD_PUT,
            str(home),
            OTHER_NAME,
            OTHER_SECRET,
            "0.05",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    lock.unlink()

    assert child.returncode == 3, child.stderr
    text = (home / CREDENTIALS_FILENAME).read_text(encoding="utf-8")
    assert OTHER_SECRET not in text


def test_concurrent_processes_keep_both_entries(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None

    children = [
        subprocess.Popen(
            [sys.executable, "-c", _CHILD_PUT, str(home), name, secret, "5"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        for name, secret in ((OTHER_NAME, OTHER_SECRET), ("OPENROUTER_API_KEY", "sk-third"))
    ]
    codes = [child.wait(timeout=30) for child in children]

    assert codes == [0, 0]
    resolved = _cred(home)
    assert resolved.resolve(OTHER_NAME) == OTHER_SECRET
    assert resolved.resolve("OPENROUTER_API_KEY") == "sk-third"
    assert resolved.resolve(NAME) == SECRET


def test_no_temp_file_after_success(tmp_path: Path) -> None:
    home = tmp_path / "home"

    assert _cred(home).put(NAME, SECRET) is None

    assert sorted(path.name for path in home.iterdir()) == [CREDENTIALS_FILENAME]


def test_resolve_rereads_after_file_changes(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None
    assert _cred(home).resolve(NAME) == SECRET

    assert _cred(home).put(NAME, OTHER_SECRET) is None

    assert _cred(home).resolve(NAME) == OTHER_SECRET


def test_put_reads_new_value_after_same_size_rewrite(tmp_path: Path) -> None:
    home = tmp_path / "home"
    credentials = _cred(home)
    assert credentials.put(NAME, SECRET) is None
    assert credentials.resolve(NAME) == SECRET

    path = home / CREDENTIALS_FILENAME
    before = path.stat()
    assert credentials.put(NAME, SAME_SIZE_SECRET) is None
    # 钉住 mtime 粒度：紧邻重写的 mtime_ns 与 size 都与缓存命中时相同。
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert path.stat().st_size == before.st_size

    assert credentials.resolve(NAME) == SAME_SIZE_SECRET


def test_delete_invalidates_cache_when_size_returns_to_cached_value(tmp_path: Path) -> None:
    home = tmp_path / "home"
    credentials = _cred(home)
    assert credentials.put(SHORT_NAME, SHORT_SECRET) is None
    assert credentials.resolve(SHORT_NAME) == SHORT_SECRET

    path = home / CREDENTIALS_FILENAME
    before = path.stat()
    assert credentials.delete(SHORT_NAME) is None
    assert credentials.put(OTHER_SHORT_NAME, OTHER_SHORT_SECRET) is None
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert path.stat().st_size == before.st_size

    assert credentials.resolve(SHORT_NAME) is None
    assert credentials.resolve(OTHER_SHORT_NAME) == OTHER_SHORT_SECRET


def test_reader_sees_a_write_from_another_process_with_same_stat(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None
    assert _cred(home).resolve(NAME) == SECRET

    path = home / CREDENTIALS_FILENAME
    before = path.stat()
    child = subprocess.run(
        [sys.executable, "-c", _CHILD_PUT, str(home), NAME, SAME_SIZE_SECRET, "5"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert child.returncode == 0, child.stderr
    assert path.stat().st_size == before.st_size

    assert _cred(home).resolve(NAME) == SAME_SIZE_SECRET


def test_delete_removes_only_that_key(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None
    assert _cred(home).put(OTHER_NAME, OTHER_SECRET) is None

    assert _cred(home).delete(NAME) is None

    resolved = _cred(home)
    assert resolved.resolve(NAME) is None
    assert resolved.resolve(OTHER_NAME) == OTHER_SECRET


def test_keychain_value_is_used_and_file_is_fallback(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None

    with_keychain = _cred(home, keychain=_Keychain({NAME: "sk-keychain"}))
    empty_keychain = _cred(home, keychain=_Keychain())
    broken_keychain = _cred(home, keychain=_Keychain(fail=True))

    assert with_keychain.resolve(NAME) == "sk-keychain"
    assert empty_keychain.resolve(NAME) == SECRET
    assert broken_keychain.resolve(NAME) == SECRET


def test_put_tolerates_broken_keychain(tmp_path: Path) -> None:
    home = tmp_path / "home"

    assert _cred(home, keychain=_Keychain(fail=True)).put(NAME, SECRET) is None

    assert _cred(home).resolve(NAME) == SECRET


def test_has_reports_existence_only(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None

    assert _cred(home).has(NAME) is True
    assert _cred(home).has(OTHER_NAME) is False


def test_detect_keychain_follows_the_platform_probe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("mini_harness.credentials.shutil.which", lambda _name: None)
    assert detect_keychain() is None

    monkeypatch.setattr("mini_harness.credentials.shutil.which", lambda _name: "/usr/bin/tool")
    monkeypatch.setattr("mini_harness.credentials.sys.platform", "linux")
    # 没有 D-Bus 会话总线时 `secret-tool` 每次调用都会挂到超时，视为没有后端。
    monkeypatch.delenv("DBUS_SESSION_BUS_ADDRESS", raising=False)
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "no-bus"))
    assert detect_keychain() is None

    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/tmp/bus")
    assert isinstance(detect_keychain(), SecretToolKeychain)


def test_home_follows_minihns_home(tmp_path: Path) -> None:
    home = tmp_path / "h"
    assert Credentials(environ={"MINIHNS_HOME": str(home)}).home == home
    assert Credentials(environ={}).home.name == ".mini-harness"


def _assert_unavailable(home: Path, text: str, *, needle: str = "") -> CredentialFailure:
    _write_managed(home, text)
    resolved = _cred(home).resolve(NAME)
    assert isinstance(resolved, CredentialFailure)
    assert resolved.code == CREDENTIALS_UNAVAILABLE
    if needle:
        assert needle in resolved.detail
    return resolved


def test_unclosed_double_quote_is_unavailable(tmp_path: Path) -> None:
    failure = _assert_unavailable(
        tmp_path / "home", 'version: 1\nrefs:\n  DEEPSEEK_API_KEY: "sk-half\n', needle="双引号"
    )
    assert "sk-half" not in failure.detail


def test_bad_json_escape_is_unavailable_without_the_line(tmp_path: Path) -> None:
    failure = _assert_unavailable(
        tmp_path / "home", 'version: 1\nrefs:\n  DEEPSEEK_API_KEY: "sk-\\q"\n', needle="第 3 行"
    )
    assert "sk-" not in failure.detail


def test_single_quoted_value_is_accepted(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(home, "version: 1\nrefs:\n  DEEPSEEK_API_KEY: 'sk-single'\n")

    assert _cred(home).resolve(NAME) == "sk-single"


def test_unclosed_single_quote_is_unavailable(tmp_path: Path) -> None:
    _assert_unavailable(
        tmp_path / "home", "version: 1\nrefs:\n  DEEPSEEK_API_KEY: 'sk-half\n", needle="单引号"
    )


def test_indented_line_before_refs_is_unavailable(tmp_path: Path) -> None:
    _assert_unavailable(tmp_path / "home", '  DEEPSEEK_API_KEY: "x"\nversion: 1\nrefs:\n')


def test_invalid_ref_name_is_unavailable(tmp_path: Path) -> None:
    _assert_unavailable(tmp_path / "home", 'version: 1\nrefs:\n  9BAD: "sk-x"\n', needle="第 3 行")


def test_refs_must_be_a_mapping(tmp_path: Path) -> None:
    _assert_unavailable(tmp_path / "home", "version: 1\nrefs: {a: b}\n")


def test_missing_version_is_unavailable(tmp_path: Path) -> None:
    failure = _assert_unavailable(
        tmp_path / "home", 'refs:\n  DEEPSEEK_API_KEY: "sk-x"\n', needle="version"
    )
    assert failure.code == CREDENTIALS_UNAVAILABLE


def test_dotenv_unclosed_quote_is_unavailable(tmp_path: Path) -> None:
    home = tmp_path / "home"
    key_file = tmp_path / "keys.env"
    key_file.write_text('DEEPSEEK_API_KEY="sk-half\n', encoding="utf-8")

    resolved = _cred(home, api_key_file=str(key_file)).resolve(NAME)

    assert isinstance(resolved, CredentialFailure)
    assert resolved.code == CREDENTIALS_UNAVAILABLE
    assert "sk-half" not in resolved.detail


def test_managed_file_that_is_a_directory_is_unavailable(tmp_path: Path) -> None:
    home = tmp_path / "home"
    (home / CREDENTIALS_FILENAME).mkdir(parents=True)
    os.chmod(home / CREDENTIALS_FILENAME, 0o700)

    resolved = _cred(home).resolve(NAME)

    assert isinstance(resolved, CredentialFailure)
    assert resolved.code == CREDENTIALS_UNAVAILABLE


def test_default_dotenv_that_is_a_directory_is_unavailable(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir(parents=True)
    (home / DEFAULT_ENV_FILENAME).mkdir()

    resolved = _cred(home).resolve(NAME)

    assert isinstance(resolved, CredentialFailure)
    assert resolved.code == CREDENTIALS_UNAVAILABLE


@POSIX_ONLY
def test_put_refuses_a_world_readable_file(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None
    os.chmod(home / CREDENTIALS_FILENAME, 0o644)

    failure = _cred(home).put(OTHER_NAME, OTHER_SECRET)

    assert isinstance(failure, CredentialFailure)
    assert failure.code == CREDENTIALS_UNAVAILABLE
    assert OTHER_SECRET not in (home / CREDENTIALS_FILENAME).read_text(encoding="utf-8")


def test_put_refuses_to_rewrite_a_corrupt_file(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(home, "refs:\n  DEEPSEEK_API_KEY: sk-x\n坏行\n")

    failure = _cred(home).put(NAME, SECRET)

    assert isinstance(failure, CredentialFailure)
    assert failure.code == CREDENTIALS_UNAVAILABLE


def test_put_fails_when_home_path_is_a_file(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.write_text("not a directory", encoding="utf-8")

    failure = _cred(home).put(NAME, SECRET)

    assert isinstance(failure, CredentialFailure)
    assert failure.code == CREDENTIALS_WRITE_FAILED


def test_put_fails_when_the_lock_path_is_a_directory(tmp_path: Path) -> None:
    home = tmp_path / "home"
    home.mkdir()
    (home / ".credentials.lock").mkdir()

    failure = _cred(home).put(NAME, SECRET)

    assert isinstance(failure, CredentialFailure)
    assert failure.code == CREDENTIALS_WRITE_FAILED
    assert not (home / CREDENTIALS_FILENAME).exists()


def test_delete_without_a_file_is_a_noop(tmp_path: Path) -> None:
    keychain = _Keychain({NAME: SECRET})

    assert _cred(tmp_path / "home", keychain=keychain).delete(NAME) is None

    assert keychain.values == {}


def test_delete_propagates_a_corrupt_file(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(home, "坏行\n")

    failure = _cred(home).delete(NAME)

    assert isinstance(failure, CredentialFailure)
    assert failure.code == CREDENTIALS_UNAVAILABLE


def test_delete_of_an_absent_key_keeps_the_file(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(OTHER_NAME, OTHER_SECRET) is None

    assert _cred(home).delete(NAME) is None

    assert _cred(home).resolve(OTHER_NAME) == OTHER_SECRET


def test_put_writes_the_keychain_when_it_works(tmp_path: Path) -> None:
    home = tmp_path / "home"
    keychain = _Keychain()

    assert _cred(home, keychain=keychain).put(NAME, SECRET) is None
    assert _cred(home, keychain=keychain).delete(NAME) is None

    assert keychain.written == [(NAME, SECRET)]
    assert keychain.values == {}


def test_delete_tolerates_a_broken_keychain(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None

    assert _cred(home, keychain=_Keychain(fail=True)).delete(NAME) is None

    assert _cred(home).resolve(NAME) is None


def test_replace_failure_keeps_original_and_leaves_no_temp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    assert _cred(home).put(NAME, SECRET) is None

    def boom(source: Path, target: Path) -> None:
        raise OSError("磁盘满")

    monkeypatch.setattr("mini_harness.credentials._replace", boom)
    failure = _cred(home).put(OTHER_NAME, OTHER_SECRET)

    assert isinstance(failure, CredentialFailure)
    assert failure.code == CREDENTIALS_WRITE_FAILED
    assert OTHER_SECRET not in (home / CREDENTIALS_FILENAME).read_text(encoding="utf-8")
    assert list(home.glob("*.tmp")) == []


def test_unknown_top_level_block_is_preserved_with_its_nested_content(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(
        home,
        "version: 1\n"
        "refs:\n"
        f'  {NAME}: "{SECRET}"\n'
        "keychain:\n"
        "  enabled: true\n"
        "  backends:\n"
        "    - secret-tool\n",
    )

    assert _cred(home).resolve(NAME) == SECRET
    assert _cred(home).put(OTHER_NAME, OTHER_SECRET) is None

    text = (home / CREDENTIALS_FILENAME).read_text(encoding="utf-8")
    assert "keychain:\n  enabled: true\n  backends:\n    - secret-tool" in text
    assert _cred(home).resolve(NAME) == SECRET


def test_indented_content_under_version_is_still_a_bad_document(tmp_path: Path) -> None:
    failure = _assert_unavailable(
        tmp_path / "home", "version: 1\n  nested: true\nrefs: {}\n", needle="version"
    )
    assert "nested" not in failure.detail


def test_leading_indented_line_is_still_a_bad_document(tmp_path: Path) -> None:
    failure = _assert_unavailable(
        tmp_path / "home", f"  {NAME}: {SECRET}\nversion: 1\nrefs:\n", needle="缩进"
    )
    assert SECRET not in failure.detail


def test_bare_scalar_strips_a_trailing_comment(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(
        home,
        "version: 1\n"
        "refs:\n"
        f"  {NAME}: sk-bare # rotated 2026-12-20\n"
        f'  {OTHER_NAME}: "sk-quoted # not-a-comment"\n',
    )

    assert _cred(home).resolve(NAME) == "sk-bare"
    # 引号里的 `#` 是值的一部分；没有空格分隔的 `#` 也不是注释。
    assert _cred(home).resolve(OTHER_NAME) == "sk-quoted # not-a-comment"

    _write_managed(home, f"version: 1\nrefs:\n  {NAME}: sk-bare#literal\n")
    assert _cred(home).resolve(NAME) == "sk-bare#literal"


def test_put_rejects_a_whitespace_only_secret(tmp_path: Path) -> None:
    home = tmp_path / "home"

    failure = _cred(home).put(NAME, "   ")

    assert isinstance(failure, CredentialFailure)
    assert failure.code == CREDENTIALS_WRITE_FAILED
    assert not (home / CREDENTIALS_FILENAME).exists()


def test_explicit_key_file_missing_fails_even_when_env_hits(tmp_path: Path) -> None:
    missing = tmp_path / "nope.env"
    credentials = _cred(tmp_path / "home", environ={NAME: "sk-from-env"}, api_key_file=str(missing))

    resolved = credentials.resolve(NAME)

    assert isinstance(resolved, CredentialFailure)
    assert resolved.code == CREDENTIALS_UNAVAILABLE
    assert str(missing) in resolved.detail
    assert credentials.check_key_file() is not None


def test_secret_tool_keychain_maps_to_the_cli_with_the_value_on_stdin() -> None:
    calls: list[tuple[tuple[str, ...], str | None]] = []

    def runner(argv: tuple[str, ...], stdin: str | None) -> tuple[int, str, str]:
        calls.append((argv, stdin))
        return (0, "sk-from-keychain\n", "") if "lookup" in argv else (0, "", "")

    keychain = SecretToolKeychain(runner=runner)

    assert keychain.get(NAME) == "sk-from-keychain"
    assert keychain.set(NAME, SECRET) is True
    assert keychain.delete(NAME) is True
    # 值只走 stdin：argv 里绝不出现它（design §8）。
    assert calls[1][1] == SECRET
    assert all(SECRET not in " ".join(argv) for argv, _ in calls)
    assert calls[0][0][:2] == ("secret-tool", "lookup")
    assert calls[2][0][:2] == ("secret-tool", "clear")


def test_secret_tool_keychain_failure_is_a_fallback_not_a_crash(tmp_path: Path) -> None:
    def missing(argv: tuple[str, ...], stdin: str | None) -> tuple[int, str, str]:
        return 127, "", ""

    keychain = SecretToolKeychain(runner=missing)
    home = tmp_path / "home"

    assert _cred(home, keychain=keychain).put(NAME, SECRET) is None
    # 钥匙串读不到时透明回落受管文件，装配不会因为钥匙串不可用而失败。
    assert _cred(home, keychain=keychain).resolve(NAME) == SECRET
    assert _cred(home, keychain=keychain).delete(NAME) is None
    assert _cred(home).resolve(NAME) is None


def test_sanitized_environ_drops_preset_managed_and_extra_names(tmp_path: Path) -> None:
    home = tmp_path / "home"
    assert _cred(home).put("MANAGED_ONLY_KEY", SECRET) is None
    environ = {
        "PATH": "/bin",
        "DEEPSEEK_API_KEY": "preset-value",
        "MANAGED_ONLY_KEY": SECRET,
        "CUSTOM_KEY": "custom-value",
        "MINIHNS_HOME": str(home),
    }

    cleaned = sanitized_environ(environ, extra_names=["CUSTOM_KEY", ""])

    assert cleaned == {"PATH": "/bin", "MINIHNS_HOME": str(home)}


def test_sanitized_environ_keeps_working_with_a_corrupt_managed_file(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write_managed(home, "refs:\n  坏行\n")
    environ = {"PATH": "/bin", "DEEPSEEK_API_KEY": "preset-value", "MINIHNS_HOME": str(home)}

    assert sanitized_environ(environ) == {"PATH": "/bin", "MINIHNS_HOME": str(home)}


_CHILD_PUT = """
import sys
from pathlib import Path

from mini_harness.credentials import Credentials

home = Path(sys.argv[1])
credentials = Credentials(environ={}, home=home, lock_timeout=float(sys.argv[4]))
result = credentials.put(sys.argv[2], sys.argv[3])
raise SystemExit(0 if result is None else 3)
"""


def test_secret_tool_treats_a_missing_entry_as_absent() -> None:
    keychain = SecretToolKeychain(runner=lambda argv, stdin: (1, "", ""))

    assert keychain.get(NAME) is None


def test_secret_tool_runs_a_real_command_and_returns_its_stdout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _Completed:
        returncode = 0
        stdout = "sk-from-store\n"
        stderr = ""

    monkeypatch.setattr(
        "mini_harness.credentials.subprocess.run", lambda *args, **kwargs: _Completed()
    )

    assert SecretToolKeychain().get(NAME) == "sk-from-store"


def test_secret_tool_command_that_cannot_run_falls_back_to_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing(*args: object, **kwargs: object) -> None:
        raise FileNotFoundError("secret-tool")

    monkeypatch.setattr("mini_harness.credentials.subprocess.run", missing)
    keychain = SecretToolKeychain()
    home = tmp_path / "home"

    assert _cred(home, keychain=keychain).put(NAME, SECRET) is None
    assert _cred(home, keychain=keychain).resolve(NAME) == SECRET
