"""受管凭据：按名解析密钥（继承 env > 受管文件 > dotenv），写入只落一个 0600 文件。

形状与语义照 DSH 的 credentials provider（`version: 1` + `refs`），刻意简化两处：不做加密、
不做注释保形的行级补丁。YAML 只覆盖本文件需要的扁平子集：顶层 `version` / `refs` 与
`refs` 下的 `NAME: "值"`；其它顶层块（含它们的缩进内容）原样保留在磁盘上、解析时忽略。

系统钥匙串是同一层的兄弟后端：Linux 有 `secret-tool` 时用它，值只走 stdin；读/写失败
透明回落受管文件（design §3 / F5）。

失败是结果不是异常（不变量 B）：`resolve` / `put` / `delete` 都返回 `CredentialFailure`。
诊断只带名字、路径、行列与错误码，绝不引用值——那一行本身就是密钥。
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from mini_harness.contracts import contract_home

CREDENTIALS_FILENAME = ".credentials.yaml"
DEFAULT_ENV_FILENAME = ".env"
LOCK_FILENAME = ".credentials.lock"
CREDENTIALS_UNAVAILABLE = "CREDENTIALS_UNAVAILABLE"
CREDENTIALS_WRITE_FAILED = "CREDENTIALS_WRITE_FAILED"

# 等锁上限：DSH 的 atomic-write 同一条；超时是写入失败，绝不移除别人的锁。
LOCK_TIMEOUT_SECONDS = 5.0
# 钥匙串 CLI 的超时：钥匙串慢等于不可用，回落文件，绝不卡住一条请求。
KEYCHAIN_TIMEOUT_SECONDS = 2.0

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
    """钥匙串兄弟后端：读写失败透明回落受管文件，不把凭据故障升级成装配失败。"""

    name: str

    def get(self, name: str) -> str | None: ...

    def set(self, name: str, secret: str) -> bool: ...

    def delete(self, name: str) -> bool: ...


# 钥匙串 CLI 的一次调用：`(argv, stdin) -> (退出码, stdout, stderr)`。注入它就能测真实后端。
KeychainRunner = Callable[[tuple[str, ...], str | None], tuple[int, str, str]]


def _run_command(argv: tuple[str, ...], stdin: str | None) -> tuple[int, str, str]:
    """跑一次钥匙串命令；不可用、超时都塌成退出码 127（调用方按失败回落文件）。"""
    try:
        completed = subprocess.run(
            argv,
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=KEYCHAIN_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return 127, "", ""
    return completed.returncode, completed.stdout, completed.stderr


@dataclass
class SecretToolKeychain:
    """Linux Secret Service（`secret-tool`）：值只经 stdin，绝不进 argv。"""

    name: str = "keychain/secret-tool"
    service: str = "minihns"
    runner: KeychainRunner = field(default=_run_command)

    def get(self, name: str) -> str | None:
        code, out, _ = self.runner(
            ("secret-tool", "lookup", "service", self.service, "name", name), None
        )
        if code == 127:
            # 不可用（没装 / 超时 / D-Bus 没起来）：抛出去让解析层关掉这个后端，别每条请求都等。
            raise OSError("secret-tool 不可用")
        if code != 0:
            return None
        value = out.rstrip("\n")
        return value or None

    def set(self, name: str, secret: str) -> bool:
        argv = (
            "secret-tool",
            "store",
            "--label",
            self.service,
            "service",
            self.service,
            "name",
            name,
        )
        code, _, _ = self.runner(argv, secret)
        return code == 0

    def delete(self, name: str) -> bool:
        code, _, _ = self.runner(
            ("secret-tool", "clear", "service", self.service, "name", name), None
        )
        return code == 0


def _session_bus_available() -> bool:
    """`secret-tool` 走 D-Bus：没有会话总线时每次调用都会挂到超时，等于没有后端。"""
    if os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        return True
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    return runtime is not None and (Path(runtime) / "bus").exists()


def detect_keychain() -> Keychain | None:
    """自动探测可用钥匙串：没有可用后端时返回 `None`，解析透明回落受管文件。

    只有 Linux 的 `secret-tool`：它的写路径从 stdin 读值。macOS 的 `security` 没有
    stdin 通道，写值只能进 argv，与 design §8「值不进 argv」相抵，所以那一路保持
    `deferred`（design §12 F5）。
    """
    if not sys.platform.startswith("linux"):
        return None
    if shutil.which("secret-tool") is None or not _session_bus_available():
        return None
    return SecretToolKeychain()


def _failure(code: str, detail: str) -> CredentialFailure:
    return CredentialFailure(code, detail)


def secret_env_names(environ: Mapping[str, str]) -> frozenset[str]:
    """已知可能装着密钥的变量名：预设的默认名 + 受管文件里的键。

    受管文件坏了只丢这一份键名单，不影响清洗——预设名照样剔除。
    """
    # 惰性 import：本模块被 `tools.command_runner` 依赖，而 `loop.settings` 会顺着
    # `loop.__init__` 拉起 turn_loop → components → tools，模块级 import 会成环。
    from mini_harness.loop.settings import PROVIDER_PRESETS

    names = {preset.api_key_env for preset in PROVIDER_PRESETS.values() if preset.api_key_env}
    loaded = Credentials(environ=environ)._managed_refs()
    if not isinstance(loaded, CredentialFailure):
        names |= set(loaded)
    return frozenset(names)


def sanitized_environ(
    environ: Mapping[str, str], extra_names: Iterable[str] = ()
) -> dict[str, str]:
    """bash 子进程的环境：去掉已知的密钥名，其余原样传下去（不是换掉整个环境）。

    `extra_names` 是这一跑自己配置的 `api_key_env` 名（CLI `--api-key-env`、配置文件、
    宿主记录）：预设名与受管文件键之外，自定义名字同样不能在子进程里出现（O4）。
    """
    secret_names = secret_env_names(environ) | {name for name in extra_names if name}
    return {name: value for name, value in environ.items() if name not in secret_names}


def _unquote(text: str, path: Path, lineno: int) -> str | CredentialFailure:
    """去掉成对的单/双引号；双引号按 JSON 字符串解转义（写方就是这么转义的）。

    裸标量剥行进尾的 ` #` 注释（design §2「读文件支持 `#` 注释」）；引号里的 `#` 是值的一部分。
    """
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
        return text[1:-1].replace("''", "'")
    return text.split(" #", 1)[0].strip()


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
    """受管文件 → `(refs, 未知顶层键的原文行)`；坏形状只报行列，不报内容。

    未知顶层块（如将来加 `keychain:`）连同它的缩进内容原样保留：删掉它们会改坏别人的文档，
    整体报错会一次性打死存量凭据。缩进内容只在 `refs` 下有意义；`version` 下或文件开头的
    缩进仍是坏文档。
    """
    refs: dict[str, str] = {}
    extras: list[str] = []
    version: str | None = None
    block = ""
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.rstrip()
        stripped = line.strip()
        if stripped == "" or stripped.startswith("#"):
            continue
        if line[0] in " \t":
            if block == "refs":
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
            if block == "":
                return _failure(
                    CREDENTIALS_UNAVAILABLE, f"{path} 第 {lineno} 行：缩进内容不在顶层键下"
                )
            if block == "version":
                return _failure(
                    CREDENTIALS_UNAVAILABLE, f"{path} 第 {lineno} 行：version 不能有缩进内容"
                )
            extras.append(line)
            continue
        key, separator, raw_value = line.partition(":")
        key = key.strip()
        if separator == "" or key == "":
            return _failure(CREDENTIALS_UNAVAILABLE, f"{path} 第 {lineno} 行：不是「键: 值」形状")
        block = key
        if key == "refs":
            if raw_value.strip() != "":
                return _failure(CREDENTIALS_UNAVAILABLE, f"{path} 第 {lineno} 行：refs 必须是映射")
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
        self.home = contract_home(environ) if home is None else Path(home)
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
        if secret.strip() == "":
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
            # 一次失败就在本实例内关掉这个后端：慢或坏的钥匙串等于不可用，别每条请求都等。
            self._keychain = None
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
