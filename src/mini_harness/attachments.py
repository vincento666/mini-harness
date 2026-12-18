"""附件的旁路内容寻址存储：字节落在日志之外，日志里只有定位符（design §2.1 / R9）。

这一层只认字节、sha256 与文件权限，不碰 HTTP、不写事件日志。类型以内容为准：图片按 magic
bytes 认 png / jpeg / gif / webp，文本必须能按 UTF-8 解码且不含 NUL；其余一律拒绝。
"""

from __future__ import annotations

import hashlib
import os
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

# 凭据目录与附件根目录同一处：`providers.json` 与 `attachments/` 并排放在配置目录下。
CONFIG_DIR_ENV = "MINIHNS_CONFIG_DIR"
CONFIG_DIR_NAME = "minihns"

# 单文件上限 20 MiB（P4 人裁）：壳侧先压缩，内核只收原字节。
MAX_ATTACHMENT_BYTES = 20 * 1024 * 1024
# 一条消息最多 4 个附件（design §2.2）。
MAX_MESSAGE_ATTACHMENTS = 4

# 文本附件内联的两个上限（provider 规格）：单文件与单消息合计。
TEXT_INLINE_MAX_BYTES = 32 * 1024
TEXT_INLINE_TOTAL_MAX_BYTES = 64 * 1024

# 附件 id 就是内容 sha256 的小写十六进制；它同时是存储路径的唯一来源（R6）。
ATTACHMENT_ID = re.compile(r"[0-9a-f]{64}")

_NAME_MAX_CHARS = 120
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")

_IMAGE_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
)


@dataclass(frozen=True)
class StoredAttachment:
    """一条附件元数据：就是 `user/message.payload.attachments` 与上传响应里的那一份。"""

    id: str
    name: str
    mime: str
    bytes: int

    def payload(self) -> dict[str, object]:
        return {"id": self.id, "name": self.name, "mime": self.mime, "bytes": self.bytes}


def config_dir(environ: Mapping[str, str]) -> Path:
    """凭据/附件目录：测试用 `MINIHNS_CONFIG_DIR` 覆盖；其余按平台约定。"""
    override = environ.get(CONFIG_DIR_ENV)
    if override:
        return Path(override)
    if sys.platform == "win32":
        appdata = environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / CONFIG_DIR_NAME
    return Path.home() / ".config" / CONFIG_DIR_NAME


def default_root(environ: Mapping[str, str]) -> Path:
    return config_dir(environ) / "attachments"


def clean_name(raw: str | None) -> str | None:
    """`X-Attachment-Name` 只取 basename，去掉路径分隔符与控制字符，长度 ≤ 120。"""
    if raw is None:
        return None
    name = raw.replace("\\", "/").rsplit("/", 1)[-1]
    name = _CONTROL.sub("", name).strip()
    if name in ("", ".", ".."):
        return None
    return name[:_NAME_MAX_CHARS]


def sniff_mime(data: bytes) -> str | None:
    """按内容判类型：图片看 magic bytes，文本看 UTF-8 与 NUL，其余 `None`。"""
    for signature, mime in _IMAGE_SIGNATURES:
        if data.startswith(signature):
            return mime
    if len(data) >= 12 and data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    if b"\x00" in data:
        return None
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return "text/plain; charset=utf-8"


def is_image(mime: str) -> bool:
    return mime.startswith("image/")


class AttachmentStore:
    """`<root>/<2hex>/<64hex>` 的内容寻址存储；相同字节只落一份，权限 0600。"""

    def __init__(self, root: Path) -> None:
        self.root = root

    def path_of(self, attachment_id: str) -> Path:
        """路径只由 id 派生，不含任何用户可控路径段（R6）。"""
        return self.root / attachment_id[:2] / attachment_id

    def save(self, data: bytes, *, name: str, mime: str) -> StoredAttachment:
        """写一份字节：同一内容第二次上传返回同一个 id 且不重写。"""
        digest = hashlib.sha256(data).hexdigest()
        target = self.path_of(digest)
        if not target.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            _chmod(target.parent, 0o700)
            temporary = target.with_name(f"{digest}.tmp")
            temporary.write_bytes(data)
            _chmod(temporary, 0o600)
            os.replace(temporary, target)
        return StoredAttachment(id=digest, name=name, mime=mime, bytes=len(data))

    def read(self, attachment_id: str) -> bytes | None:
        """读回一份字节；id 形状不合法或文件不在都返回 `None`（读方降级，不失败整轮）。"""
        if ATTACHMENT_ID.fullmatch(attachment_id) is None:
            return None
        try:
            return self.path_of(attachment_id).read_bytes()
        except OSError:
            return None


def read_from_root(root: Path | None, attachment_id: str) -> bytes | None:
    """provider 只需要「按根目录读一次」；`root` 为 `None` 时按读不到处理。"""
    if root is None:
        return None
    return AttachmentStore(root).read(attachment_id)


def _chmod(path: Path, mode: int) -> None:
    try:
        path.chmod(mode)
    except OSError:
        # Windows 没有 POSIX 权限位；判据在 POSIX 上按 0600 断（与 provider_store 同一条）。
        return
