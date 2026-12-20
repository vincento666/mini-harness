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

# 降级副本指针：主附件的上传头名末尾带 `~fb-<副本 id>-<扩展名>`。它只在协议里存在，
# 落盘前剥掉并写成结构化字段——日志里 MUST NOT 出现这个后缀（host-api 规格）。
FALLBACK_SUFFIX = re.compile(r"~fb-([0-9a-f]{64})-([a-z0-9]+)$")

IMAGE_MIME_BY_EXT: dict[str, str] = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "gif": "image/gif",
    "webp": "image/webp",
}


@dataclass(frozen=True)
class StoredAttachment:
    """一条附件元数据：就是 `user/message.payload.attachments` 与上传响应里的那一份。

    `width` / `height` 与 `fallback_id` / `fallback_mime` 是可选的：旧日志没有它们，
    解析不出尺寸的图片也没有。`fallback_*` 指向壳预先生成的那份降级副本（WebP→PNG、
    过大 PNG→JPEG），provider 在模型拒绝原格式时改读它。
    """

    id: str
    name: str
    mime: str
    bytes: int
    width: int | None = None
    height: int | None = None
    fallback_id: str | None = None
    fallback_mime: str | None = None

    def payload(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "id": self.id,
            "name": self.name,
            "mime": self.mime,
            "bytes": self.bytes,
        }
        if self.width is not None:
            payload["width"] = self.width
        if self.height is not None:
            payload["height"] = self.height
        if self.fallback_id is not None:
            payload["fallback_id"] = self.fallback_id
        if self.fallback_mime is not None:
            payload["fallback_mime"] = self.fallback_mime
        return payload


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


def split_fallback(name: str) -> tuple[str, str | None, str | None]:
    """把上传头名拆成 `(展示名, 副本 id, 副本 mime)`；没有后缀时后两项是 `None`。

    扩展名认不出（不是 png/jpg/jpeg/gif/webp）就整段当普通文件名，不猜。
    """
    match = FALLBACK_SUFFIX.search(name)
    if match is None:
        return name, None, None
    fallback_mime = IMAGE_MIME_BY_EXT.get(match.group(2))
    if fallback_mime is None:
        return name, None, None
    stem = name[: match.start()]
    # 后缀之外什么都不剩时给一个兜底名：日志里不能再出现 `~fb-`。
    return (stem or "attachment"), match.group(1), fallback_mime


def _png_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 24 or data[12:16] != b"IHDR":
        return None
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def _gif_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 10:
        return None
    return int.from_bytes(data[6:8], "little"), int.from_bytes(data[8:10], "little")


def _jpeg_size(data: bytes) -> tuple[int, int] | None:
    """扫到 SOF0-SOF15 的帧头（跳过 C4 / C8 / CC 这三个不是 SOF 的码）。"""
    index = 2
    while index + 9 < len(data):
        if data[index] != 0xFF:
            index += 1
            continue
        marker = data[index + 1]
        if marker == 0xD8 or marker == 0x01 or 0xD0 <= marker <= 0xD7:
            index += 2
            continue
        if marker == 0xD9:
            return None
        length = int.from_bytes(data[index + 2 : index + 4], "big")
        if length < 2:
            return None
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height = int.from_bytes(data[index + 5 : index + 7], "big")
            width = int.from_bytes(data[index + 7 : index + 9], "big")
            return width, height
        index += 2 + length
    return None


def _webp_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 20:
        return None
    chunk = data[12:16]
    if chunk == b"VP8 ":
        # 有损帧头：起始码之后两个 14 位宽的尺寸。
        if len(data) < 30 or data[23:26] != b"\x9d\x01\x2a":
            return None
        width = int.from_bytes(data[26:28], "little") & 0x3FFF
        height = int.from_bytes(data[28:30], "little") & 0x3FFF
        return width, height
    if chunk == b"VP8L":
        # 无损头：1 字节签名之后 14 位宽 + 14 位高（都存「减一」）。
        if len(data) < 25 or data[20] != 0x2F:
            return None
        bits = int.from_bytes(data[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if chunk == b"VP8X":
        # 扩展头：画布宽高各 3 字节，存「减一」。
        if len(data) < 30:
            return None
        width = int.from_bytes(data[24:27], "little") + 1
        height = int.from_bytes(data[27:30], "little") + 1
        return width, height
    return None


def image_size(mime: str, data: bytes) -> tuple[int, int] | None:
    """按内容解析图片宽高；解析失败返回 `None`（不拒绝上传，只是不带尺寸）。"""
    parser = {
        "image/png": _png_size,
        "image/gif": _gif_size,
        "image/jpeg": _jpeg_size,
        "image/webp": _webp_size,
    }.get(mime)
    if parser is None:
        return None
    size = parser(data)
    if size is None or size[0] <= 0 or size[1] <= 0:
        return None
    return size


class AttachmentStore:
    """`<root>/<2hex>/<64hex>` 的内容寻址存储；相同字节只落一份，权限 0600。"""

    def __init__(self, root: Path) -> None:
        self.root = root

    def path_of(self, attachment_id: str) -> Path:
        """路径只由 id 派生，不含任何用户可控路径段（R6）。"""
        return self.root / attachment_id[:2] / attachment_id

    def save(self, data: bytes, *, name: str, mime: str) -> StoredAttachment:
        """写一份字节：同一内容第二次上传返回同一个 id 且不重写。

        展示名先剥掉副本后缀；图片顺带解析尺寸（解析不出就不带，不因此拒绝）。
        """
        digest = hashlib.sha256(data).hexdigest()
        target = self.path_of(digest)
        if not target.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            _chmod(target.parent, 0o700)
            temporary = target.with_name(f"{digest}.tmp")
            temporary.write_bytes(data)
            _chmod(temporary, 0o600)
            os.replace(temporary, target)
        display_name, fallback_id, fallback_mime = split_fallback(name)
        size = image_size(mime, data)
        return StoredAttachment(
            id=digest,
            name=display_name,
            mime=mime,
            bytes=len(data),
            width=size[0] if size is not None else None,
            height=size[1] if size is not None else None,
            fallback_id=fallback_id,
            fallback_mime=fallback_mime,
        )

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
