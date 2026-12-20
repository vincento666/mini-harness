"""受管凭据：三层解析（继承 env > 受管文件 > `.env`）、0600 原子写、跨进程锁。

形状照 dsh 的 `dsh-credentials-local`：`$MINIHNS_HOME/.credentials.yaml` 是 `version: 1` +
`refs`（键就是 `api_key_env` 名）；解析顺序见 config-layering 的「密钥的来源与解析优先级」。
失败是结果不是异常（不变量 B）：`CredentialFailure` 只带错误码与「名字 / 路径 / 行号」，
绝不引用文件内容——那一行就是密钥。
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import sys
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from mini_harness.contracts import contract_home

MANAGED_FILENAME = ".credentials.yaml"
ENV_FILENAME = ".env"
LOCK_FILENAME = ".credentials.lock"
# 等锁上限：写一方崩在锁里时，另一方的等待必须有个尽头；锁本身绝不自动删（见 design §4）。
LOCK_TIMEOUT_SECONDS = 5.0
DOC_VERSION = 1

CREDENTIALS_UNAVAILABLE = "CREDENTIALS_UNAVAILABLE"
CREDENTIALS_WRITE_FAILED = "CREDENTIALS_WRITE_FAILED"

_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_COMMENT_AT = " #"


@dataclass(frozen=True)
class CredentialFailure:
    """凭据层的失败结果：`code` 是 `CREDENTIALS_*` 之一，`detail` 只含名字、路径、行号。"""

    code: str
    detail: str


@dataclass(frozen=True)
class ManagedFile:
    """受管文件的一份解析结果：认得的 `refs` 与认不得的顶层块（原样保留、不解释）。"""

    refs: dict[str, str] = field(default_factory=dict)
    extra: tuple[str, ...] = ()


def _unavailable(detail: str) -> CredentialFailure:
    return CredentialFailure(CREDENTIALS_UNAVAILABLE, detail)


def _write_failed(detail: str) -> CredentialFailure:
    return CredentialFailure(CREDENTIALS_WRITE_FAILED, detail)


def _reason(error: OSError) -> str:
    """OSError 只取错误名：`str(error)` 在少数平台会带上被操作的内容。"""
    return error.strerror or type(error).__name__


def _restrict(path: Path, mode: int) -> None:
    """权限是尽力而为：平台或文件系统不认 mode 时保持默认（判据只在 POSIX 上断）。"""
    with contextlib.suppress(OSError):
        path.chmod(mode)


def _scalar(raw: str, *, where: str) -> str | CredentialFailure:
    """一个标量：双引号走 JSON 转义，单引号按 YAML 的 `''` 转义，裸标量去掉行尾注释。"""
    value = raw.strip()
    if value.startswith('"'):
        if len(value) < 2 or not value.endswith('"'):
            return _unavailable(f"{where} 的引号没有闭合")
        try:
            decoded = json.loads(value)
        except ValueError:
            return _unavailable(f"{where} 的双引号标量不是合法 JSON 字符串")
        return decoded if isinstance(decoded, str) else _unavailable(f"{where} 不是字符串")
    if value.startswith("'"):
        if len(value) < 2 or not value.endswith("'"):
            return _unavailable(f"{where} 的引号没有闭合")
        return value[1:-1].replace("''", "'")
    return value.split(_COMMENT_AT, 1)[0].strip()


def parse_managed(text: str, *, path: str) -> ManagedFile | CredentialFailure:
    """扁平 YAML 子集（F6）：只认 `version` 与 `refs`，其余顶层块原样留着。"""
    refs: dict[str, str] = {}
    extra: list[str] = []
    block = ""
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        where = f"{path} 第 {number} 行"
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[:1] not in {" ", "\t"}:
            key, separator, rest = line.partition(":")
            block = key.strip()
            if not separator or block == "":
                return _unavailable(f"{where} 不是合法文档")
            if block == "version":
                if rest.strip() != str(DOC_VERSION):
                    return _unavailable(f"{where} 的 version 只接受 {DOC_VERSION}")
            elif block == "refs":
                if rest.strip():
                    return _unavailable(f"{where} 的 refs 必须是映射")
            else:
                extra.append(raw)
            continue
        if block != "refs":
            extra.append(raw)
            continue
        name, separator, rest = line.strip().partition(":")
        name = name.strip()
        if not separator or not _NAME.match(name):
            return _unavailable(f"{where} 不是合法的 refs 条目")
        value = _scalar(rest, where=where)
        if isinstance(value, CredentialFailure):
            return value
        if value == "":
            return _unavailable(f"{where} 的值是空串")
        refs[name] = value
    return ManagedFile(refs=refs, extra=tuple(extra))


def render_managed(document: ManagedFile) -> str:
    """整份重渲染（不做注释保形的行级补丁）：值用 JSON 转义后加双引号。"""
    entries = [
        f"  {name}: {json.dumps(value, ensure_ascii=False)}"
        for name, value in sorted(document.refs.items())
    ]
    return "\n".join([f"version: {DOC_VERSION}", "refs:", *entries, *document.extra]) + "\n"


def parse_dotenv(text: str, *, path: str) -> dict[str, str] | CredentialFailure:
    """`NAME=VALUE` 每行一条，`#` 注释，可选 `export `，值可单/双引号。"""
    values: dict[str, str] = {}
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        where = f"{path} 第 {number} 行"
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line.removeprefix("export ").lstrip()
        name, separator, rest = line.partition("=")
        name = name.strip()
        if not separator or not _NAME.match(name):
            return _unavailable(f"{where} 不是 NAME=VALUE")
        value = _scalar(rest, where=where)
        if isinstance(value, CredentialFailure):
            return value
        values[name] = value
    return values


KEYCHAIN_EXECUTABLES = {"darwin": "security", "linux": "secret-tool"}


class CredentialBackend(Protocol):
    """密钥来源的兄弟后端（seam）：只回答这一层有没有值，失败由解析方吞掉。"""

    def read(self, name: str) -> str | None: ...


@dataclass(frozen=True)
class KeychainBackend:
    """OS keychain 兄弟后端：本 change 只落探测与 seam，读取/写入留到 F5。"""

    executable: str

    def read(self, name: str) -> str | None:
        return None


def detect_keychain(
    *, platform: str | None = None, which: Callable[[str], str | None] = shutil.which
) -> KeychainBackend | None:
    """按平台探测可选后端：只有 macOS `security` 与 Linux `secret-tool`，Windows 没有。

    探测是尽力而为：平台不认识、命令不在 PATH、`which` 自己抛错，都只表示「没有这个后端」。
    """
    executable = KEYCHAIN_EXECUTABLES.get(platform or sys.platform)
    if executable is None:
        return None
    try:
        found = which(executable)
    except Exception:  # 探测失败不能阻塞解析：没有后端就回落文件
        return None
    return KeychainBackend(executable) if found else None


class Credentials:
    """按名解析、写入、删除；三层的顺序与失败结果都只在这里判。"""

    def __init__(
        self,
        *,
        environ: Mapping[str, str],
        api_key_file: str | None = None,
        lock_timeout: float = LOCK_TIMEOUT_SECONDS,
        keychain: CredentialBackend | None = None,
    ) -> None:
        self._environ = environ
        self.home = contract_home(environ)
        self.api_key_file = api_key_file
        self.lock_timeout = lock_timeout
        # `keychain` 缺省是「自动探测」；探测或后端自身抛错都只表示「这次没有兄弟后端」。
        try:
            self._keychain = keychain if keychain is not None else detect_keychain()
        except Exception:  # 可选后端不得让任何请求失败
            self._keychain = None

    @property
    def managed_path(self) -> Path:
        return self.home / MANAGED_FILENAME

    @property
    def env_path(self) -> Path:
        """最低一层：显式 `--api-key-file` 只读它，否则是 `$MINIHNS_HOME/.env`。"""
        if self.api_key_file is not None:
            return Path(self.api_key_file)
        return self.home / ENV_FILENAME

    def resolve(self, name: str) -> str | CredentialFailure | None:
        """第一个非空值胜出；三层都没有是 `None`（缺密钥由调用方判成参数错误）。"""
        if not _NAME.match(name):
            return _unavailable(f"{name} 不是合法的环境变量名")
        inherited = self._environ.get(name, "")
        if inherited:
            return inherited
        # 兄弟后端与受管文件同属第二层：keychain 先答，没有或失败就落回文件。
        from_keychain = self._from_keychain(name)
        if from_keychain is not None:
            return from_keychain
        # 继承 env 命中时连文件都不读：文件坏了也不该让已经生效的密钥失败。
        loaded = self._load()
        if isinstance(loaded, CredentialFailure):
            return loaded
        managed = loaded.refs.get(name)
        if managed is not None:
            return managed
        return self._from_dotenv(name)

    def has(self, name: str) -> bool:
        """只回答存在性：这条路径永远不把值交出去。"""
        found = self.resolve(name)
        return isinstance(found, str) and found != ""

    def put(self, name: str, secret: str) -> CredentialFailure | None:
        if not _NAME.match(name) or secret.strip() == "":
            return _write_failed(f"{name}：键名必须是环境变量名，值不能为空")
        with self._locked() as failure:
            if failure is not None:
                return failure
            loaded = self._load()
            if isinstance(loaded, CredentialFailure):
                return loaded
            refs = dict(loaded.refs)
            refs[name] = secret
            return self._write(ManagedFile(refs=refs, extra=loaded.extra))

    def delete(self, name: str) -> CredentialFailure | None:
        if not _NAME.match(name):
            return _write_failed(f"{name} 不是合法的环境变量名")
        with self._locked() as failure:
            if failure is not None:
                return failure
            loaded = self._load()
            if isinstance(loaded, CredentialFailure):
                return loaded
            if name not in loaded.refs:
                return None
            refs = {key: value for key, value in loaded.refs.items() if key != name}
            return self._write(ManagedFile(refs=refs, extra=loaded.extra))

    def _from_keychain(self, name: str) -> str | None:
        """兄弟后端只答「有值 / 没有」：任何异常都当作没有，绝不把错误或值带进 detail。"""
        if self._keychain is None:
            return None
        try:
            value = self._keychain.read(name)
        except Exception:  # 可选后端失败不阻塞请求
            return None
        return value or None

    def _load(self) -> ManagedFile | CredentialFailure:
        path = self.managed_path
        try:
            if not path.exists():
                return ManagedFile()
            # Windows 的 chmod 只影响只读位：那里不伪造 mode 检查，靠 profile 目录的继承 ACL。
            if sys.platform != "win32" and path.stat().st_mode & 0o077:
                return _unavailable(f"{path} 对 group/other 可读：运行 chmod 600 后重试")
            text = path.read_text(encoding="utf-8")
        except OSError as error:
            return _unavailable(f"{path} 读不出来：{_reason(error)}")
        return parse_managed(text, path=str(path))

    def _from_dotenv(self, name: str) -> str | CredentialFailure | None:
        path = self.env_path
        if not path.is_file():
            # 显式给出的文件不存在是失败；默认 `.env` 不存在是正常。
            return _unavailable(f"{path} 不存在") if self.api_key_file is not None else None
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as error:
            return _unavailable(f"{path} 读不出来：{_reason(error)}")
        values = parse_dotenv(text, path=str(path))
        if isinstance(values, CredentialFailure):
            return values
        return values.get(name) or None

    def _write(self, document: ManagedFile) -> CredentialFailure | None:
        # 惰性 import：`memory` 经 `components` 反向依赖 `tools.command_runner`，模块级会成环。
        from mini_harness.memory import atomic_write_text

        try:
            self.home.mkdir(parents=True, exist_ok=True)
            _restrict(self.home, 0o700)
            atomic_write_text(self.managed_path, render_managed(document))
        except OSError as error:
            return _write_failed(f"{self.managed_path} 写不进去：{_reason(error)}")
        return None

    @contextmanager
    def _locked(self) -> Iterator[CredentialFailure | None]:
        """`O_EXCL` 跨进程锁：等不到就失败，绝不删别人的锁。"""
        lock = self.home / LOCK_FILENAME
        try:
            self.home.mkdir(parents=True, exist_ok=True)
            _restrict(self.home, 0o700)
        except OSError as error:
            yield _write_failed(f"{self.home} 建不出来：{_reason(error)}")
            return
        deadline = time.monotonic() + self.lock_timeout
        delay = 0.01
        while True:
            try:
                descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                if time.monotonic() >= deadline:
                    yield _write_failed(f"{lock} 被占用超过 {self.lock_timeout} 秒：不自动删锁")
                    return
                time.sleep(delay)
                delay = min(delay * 2, 0.2)
                continue
            except OSError as error:
                yield _write_failed(f"{lock} 建不出来：{_reason(error)}")
                return
            try:
                yield None
            finally:
                os.close(descriptor)
                with contextlib.suppress(OSError):
                    lock.unlink()
            return


def secret_env_names(environ: Mapping[str, str]) -> frozenset[str]:
    """已知可能装着密钥的变量名：预设的默认名 + 受管文件里的键。

    受管文件坏了只丢这一份键名单，不影响清洗——预设名照样剔除。
    """
    # 惰性 import：本模块被 `tools.command_runner` 依赖，而 `loop.settings` 会顺着
    # `loop.__init__` 拉起 turn_loop → components → tools，模块级 import 会成环。
    from mini_harness.loop.settings import PROVIDER_PRESETS

    names = {preset.api_key_env for preset in PROVIDER_PRESETS.values() if preset.api_key_env}
    loaded = Credentials(environ=environ)._load()
    if not isinstance(loaded, CredentialFailure):
        names |= set(loaded.refs)
    return frozenset(names)


def sanitized_environ(
    environ: Mapping[str, str], extra_names: Iterable[str] = ()
) -> dict[str, str]:
    """bash 子进程的环境：去掉已知的密钥名，其余原样传下去（不是换掉整个环境）。

    `extra_names` 是这一跑自己配置的 `api_key_env` 名（CLI `--api-key-env`、配置文件、
    宿主记录）——预设名与受管文件键之外，自定义名字同样不能在子进程里出现（O4）。
    """
    secret_names = secret_env_names(environ) | set(extra_names)
    return {name: value for name, value in environ.items() if name not in secret_names}
