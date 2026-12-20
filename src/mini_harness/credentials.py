"""受管凭据：按名解析密钥（继承 env > 受管文件 > dotenv），写入只落一个 0600 文件。

形状与语义照 DSH 的 credentials provider（`version: 1` + `refs`），刻意简化三处：不做加密、
不做注释保形的行级补丁、不做 OS 钥匙串的真实后端（只留 seam 与探测）。YAML 只覆盖本文件
需要的扁平子集：顶层 `version` / `refs` 与 `refs` 下的 `NAME: "值"`。

失败是结果不是异常（不变量 B）：`resolve` / `put` / `delete` 都返回 `CredentialFailure`。
诊断只带名字、路径、行列与错误码，绝不引用值——那一行本身就是密钥。
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

HOME_ENV = "MINIHNS_HOME"
HOME_DIR = ".mini-harness"
CREDENTIALS_FILENAME = ".credentials.yaml"
DEFAULT_ENV_FILENAME = ".env"
LOCK_FILENAME = ".credentials.lock"
CREDENTIALS_UNAVAILABLE = "CREDENTIALS_UNAVAILABLE"
CREDENTIALS_WRITE_FAILED = "CREDENTIALS_WRITE_FAILED"

# 等锁上限：DSH 的 atomic-write 同一条；超时是写入失败，绝不移除别人的锁。
LOCK_TIMEOUT_SECONDS = 5.0

_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# 受管文件按 `mtime_ns + size + ino` 缓存解析结果：`build_provider` 每条请求都会调一次，
# 但文件没变时不该每次重解析。`mtime_ns` 在某些文件系统上只有毫秒级粒度，同长度紧邻重写
# 会撞键；`ino` 是原子写（临时文件 + `os.replace`）的换代数，跨进程也能看见。写成功后
# 另外显式失效本进程的缓存，不靠 stat 是否撞键。
_MANAGED_CACHE: dict[str, tuple[int, int, int, dict[str, str]]] = {}


@dataclass(frozen=True)
class CredentialFailure:
    """凭据读写失败：`code` 是规格里的两个错误码之一，`detail` 不含密钥值。"""

    code: str
    detail: str


class Keychain(Protocol):
    """钥匙串兄弟后端的缝：本 change 只注入测试实现，真实后端延后（design §5 F5）。"""

    name: str

    def get(self, name: str) -> str | None: ...

    def set(self, name: str, secret: str) -> bool: ...

    def delete(self, name: str) -> bool: ...


def detect_keychain() -> Keychain | None:
    """自动探测可用钥匙串：没有可用后端时返回 `None`，解析透明回落受管文件。"""
    return None


def home_dir(environ: Mapping[str, str]) -> Path:
    """用户目录：`MINIHNS_HOME` 未设时与工作区默认同一处（`~/.mini-harness`）。"""
    raw = environ.get(HOME_ENV)
    return Path(raw) if raw else Path.home() / HOME_DIR


def _failure(code: str, detail: str) -> CredentialFailure:
    return CredentialFailure(code, detail)


def _unquote(text: str, path: Path, lineno: int) -> str | CredentialFailure:
    """去掉成对的单/双引号；双引号按 JSON 字符串解转义（写方就是这么转义的）。"""
    if text.startswith('"'):
        if len(text) < 2 or not text.endswith('"'):
            return _failure(CREDENTIALS_UNAVAILABLE, f"{path} 第 {lineno} 行：双引号没有闭合")
        try:
            value = json.loads(text)
        except ValueError:
            return _failure(
                CREDENTIALS_UNAVAILABLE, f"{path} 第 {lineno} 行：双引号值不是合法字符串"
            )
        if not isinstance(value, str):
            return _failure(CREDENTIALS_UNAVAILABLE, f"{path} 第 {lineno} 行：值不是字符串")
        return value
    if text.startswith("'"):
        if len(text) < 2 or not text.endswith("'"):
            return _failure(CREDENTIALS_UNAVAILABLE, f"{path} 第 {lineno} 行：单引号没有闭合")
        return text[1:-1]
    return text


def _parse_ref(text: str, path: Path, lineno: int) -> tuple[str, str] | CredentialFailure:
    name, separator, raw_value = text.partition(":")
    name = name.strip()
    if separator == "" or _NAME.match(name) is None:
        return _failure(
            CREDENTIALS_UNAVAILABLE, f"{path} 第 {lineno} 行：refs 的键不是合法的变量名"
        )
    value = _unquote(raw_value.strip(), path, lineno)
    if isinstance(value, CredentialFailure):
        return value
    return name, value


def _parse_managed(text: str, path: Path) -> tuple[dict[str, str], list[str]] | CredentialFailure:
    """受管文件 → `(refs, 未知顶层键的原文行)`；坏形状只报行列，不报内容。"""
    refs: dict[str, str] = {}
    extras: list[str] = []
    version: str | None = None
    in_refs = False
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.rstrip()
        stripped = line.strip()
        if stripped == "" or stripped.startswith("#"):
            continue
        if line[0] in " \t":
            if not in_refs:
                return _failure(
                    CREDENTIALS_UNAVAILABLE, f"{path} 第 {lineno} 行：缩进内容不在 refs 下"
                )
            parsed = _parse_ref(stripped, path, lineno)
            if isinstance(parsed, CredentialFailure):
                return parsed
            name, value = parsed
            if value == "":
                return _failure(
                    CREDENTIALS_UNAVAILABLE, f"{path} 第 {lineno} 行：refs 的值不能为空"
                )
            refs[name] = value
            continue
        in_refs = False
        key, separator, raw_value = line.partition(":")
        key = key.strip()
        if separator == "":
            return _failure(CREDENTIALS_UNAVAILABLE, f"{path} 第 {lineno} 行：不是「键: 值」形状")
        if key == "refs":
            if raw_value.strip() != "":
                return _failure(CREDENTIALS_UNAVAILABLE, f"{path} 第 {lineno} 行：refs 必须是映射")
            in_refs = True
        elif key == "version":
            version = raw_value.strip()
        else:
            # 未知顶层键保留在磁盘上（写回时原样带上），解析时忽略（DSH 同口径）。
            extras.append(line)
    if version != "1":
        return _failure(CREDENTIALS_UNAVAILABLE, f"{path} 的 version 不是 1")
    return refs, extras


def _parse_dotenv(text: str, path: Path) -> dict[str, str] | CredentialFailure:
    """dotenv 子集：`NAME=VALUE`、`#` 注释、空行、可选 `export ` 前缀、可选的成对引号。"""
    values: dict[str, str] = {}
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if line == "" or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        name, separator, raw_value = line.partition("=")
        name = name.strip()
        if separator == "" or _NAME.match(name) is None:
            return _failure(
                CREDENTIALS_UNAVAILABLE, f"密钥文件 {path} 第 {lineno} 行：不是 NAME=VALUE 形状"
            )
        value = _unquote(raw_value.strip(), path, lineno)
        if isinstance(value, CredentialFailure):
            return value
        values[name] = value
    return values


def _render(refs: dict[str, str], extras: list[str]) -> str:
    """整份重渲染：值一律 JSON 转义后加双引号；未知顶层键原样附在末尾。"""
    lines = ["version: 1", "refs:"]
    lines.extend(f"  {name}: {json.dumps(refs[name], ensure_ascii=False)}" for name in sorted(refs))
    lines.extend(extras)
    return "\n".join(lines) + "\n"


def _unlink(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        return


def _replace(source: Path, target: Path) -> None:
    """`os.replace` 的原子替换；Windows 上目标被别的进程打开时退避重试。"""
    if sys.platform == "win32":  # pragma: no cover - Windows 专属的占用重试
        deadline = time.monotonic() + LOCK_TIMEOUT_SECONDS
        delay = 0.01
        while True:
            try:
                os.replace(source, target)
                return
            except PermissionError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(delay)
                delay = min(delay * 2, 0.25)
    os.replace(source, target)


@dataclass
class _Lock:
    fd: int
    path: Path


def _release(lock: _Lock) -> None:
    with contextlib.suppress(OSError):
        os.close(lock.fd)
    _unlink(lock.path)


class Credentials:
    """按名解析、写入、删除密钥；三层优先级与失败码都只在这里判。"""

    def __init__(
        self,
        *,
        environ: Mapping[str, str],
        home: Path | None = None,
        api_key_file: str | None = None,
        keychain: Keychain | None = None,
        lock_timeout: float = LOCK_TIMEOUT_SECONDS,
    ) -> None:
        self.home = home_dir(environ) if home is None else Path(home)
        self.path = self.home / CREDENTIALS_FILENAME
        self.lock_path = self.home / LOCK_FILENAME
        # 显式 `--api-key-file` 只读它；没给时读 `$MINIHNS_HOME/.env`，缺失是正常情况。
        self.explicit_key_file = api_key_file is not None
        self.env_path = (
            Path(api_key_file) if api_key_file is not None else self.home / DEFAULT_ENV_FILENAME
        )
        self._environ = environ
        self._keychain = keychain
        self._lock_timeout = lock_timeout

    def resolve(self, name: str) -> str | CredentialFailure | None:
        """三层里第一个非空值；三层都没有是 `None`，坏文件是失败。"""
        if _NAME.match(name) is None:
            return _failure(CREDENTIALS_UNAVAILABLE, f"凭据名不合法：{name}")
        # 显式文件先验：给了它却读不出就是失败，哪怕继承 env 已经命中（design §9）。
        dotenv = self._dotenv_values() if self.explicit_key_file else None
        if isinstance(dotenv, CredentialFailure):
            return dotenv
        inherited = self._environ.get(name)
        if inherited:
            return inherited
        from_keychain = self._keychain_value(name)
        if from_keychain is not None:
            return from_keychain
        managed = self._managed_refs()
        if isinstance(managed, CredentialFailure):
            return managed
        if name in managed:
            return managed[name]
        values = self._dotenv_values() if dotenv is None else dotenv
        if isinstance(values, CredentialFailure):
            return values
        value = values.get(name)
        return value if value else None

    def has(self, name: str) -> bool:
        """只回答存在性：宿主接口用它算 `has_token`，不读值。"""
        return isinstance(self.resolve(name), str)

    def check_key_file(self) -> CredentialFailure | None:
        """装配前先验显式 `--api-key-file`；默认 `.env` 不在这条路上读。"""
        if not self.explicit_key_file:
            return None
        values = self._dotenv_values()
        return values if isinstance(values, CredentialFailure) else None

    def put(self, name: str, secret: str) -> CredentialFailure | None:
        """读-改-写都在同一把锁下；成功时目录 0700、文件 0600、整份原子替换。"""
        if _NAME.match(name) is None:
            return _failure(CREDENTIALS_WRITE_FAILED, f"凭据名不合法：{name}")
        if secret == "":
            return _failure(CREDENTIALS_WRITE_FAILED, f"凭据 {name} 的值不能为空")
        prepared = self._prepare_home()
        if prepared is not None:
            return prepared
        lock = self._acquire_lock()
        if isinstance(lock, CredentialFailure):
            return lock
        try:
            stat = self._stat_managed()
            if isinstance(stat, CredentialFailure):
                return stat
            current = self._read_managed()
            if isinstance(current, CredentialFailure):
                return current
            refs, extras = current
            refs[name] = secret
            failure = self._write_atomic(refs, extras)
        finally:
            _release(lock)
        if failure is None:
            self._keychain_set(name, secret)
        return failure

    def delete(self, name: str) -> CredentialFailure | None:
        if _NAME.match(name) is None:
            return _failure(CREDENTIALS_WRITE_FAILED, f"凭据名不合法：{name}")
        if not self.path.exists():
            self._keychain_delete(name)
            return None
        prepared = self._prepare_home()
        if prepared is not None:
            return prepared
        lock = self._acquire_lock()
        if isinstance(lock, CredentialFailure):
            return lock
        try:
            stat = self._stat_managed()
            if isinstance(stat, CredentialFailure):
                return stat
            current = self._read_managed()
            if isinstance(current, CredentialFailure):
                return current
            refs, extras = current
            if name not in refs:
                return None
            del refs[name]
            failure = self._write_atomic(refs, extras)
        finally:
            _release(lock)
        if failure is None:
            self._keychain_delete(name)
        return failure

    def _prepare_home(self) -> CredentialFailure | None:
        try:
            self.home.mkdir(parents=True, exist_ok=True, mode=0o700)
            if sys.platform != "win32":
                os.chmod(self.home, 0o700)
        except OSError as error:
            return _failure(
                CREDENTIALS_WRITE_FAILED, f"凭据目录 {self.home} 无法创建：{error.strerror}"
            )
        return None

    def _acquire_lock(self) -> _Lock | CredentialFailure:
        deadline = time.monotonic() + self._lock_timeout
        delay = 0.01
        while True:
            try:
                fd = os.open(self.lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                if time.monotonic() >= deadline:
                    return _failure(
                        CREDENTIALS_WRITE_FAILED,
                        f"凭据写入锁 {self.lock_path} 被占用超过 {self._lock_timeout:g} 秒",
                    )
                time.sleep(delay)
                delay = min(delay * 2, 0.25)
                continue
            except OSError as error:
                return _failure(
                    CREDENTIALS_WRITE_FAILED,
                    f"凭据写入锁 {self.lock_path} 无法创建：{error.strerror}",
                )
            return _Lock(fd, self.lock_path)

    def _stat_managed(self) -> tuple[int, int, int] | CredentialFailure | None:
        try:
            info = self.path.stat()
        except FileNotFoundError:
            return None
        except OSError as error:
            return _failure(
                CREDENTIALS_UNAVAILABLE, f"受管凭据文件 {self.path} 不可读：{error.strerror}"
            )
        if sys.platform != "win32" and info.st_mode & 0o077:
            mode = info.st_mode & 0o777
            return _failure(
                CREDENTIALS_UNAVAILABLE,
                f"受管凭据文件 {self.path} 的权限是 {mode:03o}：请运行 chmod 600 {self.path}",
            )
        return info.st_mtime_ns, info.st_size, info.st_ino

    def _managed_refs(self) -> dict[str, str] | CredentialFailure:
        stat = self._stat_managed()
        if isinstance(stat, CredentialFailure):
            return stat
        if stat is None:
            return {}
        mtime_ns, size, ino = stat
        cached = _MANAGED_CACHE.get(str(self.path))
        if cached is not None and cached[:3] == (mtime_ns, size, ino):
            return dict(cached[3])
        parsed = self._read_managed()
        if isinstance(parsed, CredentialFailure):
            return parsed
        refs, _extras = parsed
        _MANAGED_CACHE[str(self.path)] = (mtime_ns, size, ino, dict(refs))
        return refs

    def _read_managed(self) -> tuple[dict[str, str], list[str]] | CredentialFailure:
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {}, []
        except (OSError, UnicodeDecodeError) as error:
            detail = getattr(error, "strerror", None) or "内容不是 UTF-8"
            return _failure(CREDENTIALS_UNAVAILABLE, f"受管凭据文件 {self.path} 不可读：{detail}")
        return _parse_managed(text, self.path)

    def _dotenv_values(self) -> dict[str, str] | CredentialFailure:
        try:
            text = self.env_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            if self.explicit_key_file:
                return _failure(CREDENTIALS_UNAVAILABLE, f"密钥文件 {self.env_path} 不存在")
            return {}
        except (OSError, UnicodeDecodeError) as error:
            detail = getattr(error, "strerror", None) or "内容不是 UTF-8"
            return _failure(CREDENTIALS_UNAVAILABLE, f"密钥文件 {self.env_path} 不可读：{detail}")
        return _parse_dotenv(text, self.env_path)

    def _write_atomic(self, refs: dict[str, str], extras: list[str]) -> CredentialFailure | None:
        temporary = self.path.with_name(f"{CREDENTIALS_FILENAME}.{uuid.uuid4().hex}.tmp")
        try:
            fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except OSError as error:
            return _failure(
                CREDENTIALS_WRITE_FAILED, f"凭据临时文件 {temporary} 无法创建：{error.strerror}"
            )
        try:
            try:
                os.write(fd, _render(refs, extras).encode("utf-8"))
            finally:
                os.close(fd)
            _replace(temporary, self.path)
        except OSError as error:
            _unlink(temporary)
            return _failure(
                CREDENTIALS_WRITE_FAILED, f"凭据文件 {self.path} 无法替换：{error.strerror}"
            )
        _MANAGED_CACHE.pop(str(self.path), None)
        return None

    def _keychain_value(self, name: str) -> str | None:
        if self._keychain is None:
            return None
        try:
            value = self._keychain.get(name)
        except Exception:
            return None
        return value if value else None

    def _keychain_set(self, name: str, secret: str) -> None:
        if self._keychain is None:
            return
        try:
            self._keychain.set(name, secret)
        except Exception:
            return

    def _keychain_delete(self, name: str) -> None:
        if self._keychain is None:
            return
        try:
            self._keychain.delete(name)
        except Exception:
            return
