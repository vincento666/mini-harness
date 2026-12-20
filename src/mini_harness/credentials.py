"""受管凭据的读路径：三层解析（继承 env > 受管文件 > `.env`）与权限判定。

形状照 dsh 的 `dsh-credentials-local`：`$MINIHNS_HOME/.credentials.yaml` 是 `version: 1` +
`refs`（键就是 `api_key_env` 名）；解析顺序见 config-layering 的「密钥的来源与解析优先级」。
失败是结果不是异常（不变量 B）：`CredentialFailure` 只带错误码与「名字 / 路径 / 行号」，
绝不引用文件内容——那一行就是密钥。写路径（原子写与跨进程锁）是下一支 `a3`。
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from mini_harness.contracts import contract_home

MANAGED_FILENAME = ".credentials.yaml"
ENV_FILENAME = ".env"
DOC_VERSION = 1

CREDENTIALS_UNAVAILABLE = "CREDENTIALS_UNAVAILABLE"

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


def _reason(error: OSError) -> str:
    """OSError 只取错误名：`str(error)` 在少数平台会带上被操作的内容。"""
    return error.strerror or type(error).__name__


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


class Credentials:
    """按名解析、写入、删除；三层的顺序与失败结果都只在这里判。"""

    def __init__(self, *, environ: Mapping[str, str], api_key_file: str | None = None) -> None:
        self._environ = environ
        self.home = contract_home(environ)
        self.api_key_file = api_key_file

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
