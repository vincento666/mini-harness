"""seam ③/④ 的底座：附件存储的尺寸解析、副本后缀与 payload 形状。

尺寸解析是预算与 provider 降级的输入，判据直接钉四类图片头部的值；
坏字节只让「没有尺寸」，不让上传失败（host-api 规格）。
"""

from __future__ import annotations

import struct
import zlib

from mini_harness.attachments import (
    AttachmentStore,
    StoredAttachment,
    image_size,
    read_from_root,
    split_fallback,
)

_FALLBACK_ID = "b" * 64


def _chunk(tag: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)


def _png(width: int, height: int) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(b"\x00" * 8))
        + _chunk(b"IEND", b"")
    )


def _gif(width: int, height: int, version: bytes = b"89a") -> bytes:
    return b"GIF" + version + struct.pack("<HH", width, height) + b"\x00" * 8


def _jpeg(width: int, height: int) -> bytes:
    # SOI → APP0（跳过）→ DHT（C4，不是 SOF）→ RST0（无长度的独立标记）→ SOF0。
    app0 = b"\xff\xe0" + struct.pack(">H", 6) + b"JFIF\x00"
    dht = b"\xff\xc4" + struct.pack(">H", 4) + b"\x00\x00"
    rst = b"\xff\xd0" + b"\x00"  # 标记后的填充字节走「不是 0xFF 就前进一格」那一支
    sof = (
        b"\xff\xc0"
        + struct.pack(">H", 17)
        + b"\x08"
        + struct.pack(">HH", height, width)
        + b"\x03"
        + b"\x01\x11\x00\x02\x11\x01\x03\x11\x01"
    )
    return b"\xff\xd8" + app0 + dht + rst + sof


def _webp_vp8(width: int, height: int) -> bytes:
    body = b"\x00\x00\x00" + b"\x9d\x01\x2a" + struct.pack("<HH", width, height) + b"\x00" * 4
    payload = b"WEBP" + b"VP8 " + struct.pack("<I", len(body)) + body
    return b"RIFF" + struct.pack("<I", len(payload)) + payload


def _webp_vp8l(width: int, height: int) -> bytes:
    bits = (width - 1) | ((height - 1) << 14)
    body = b"\x2f" + struct.pack("<I", bits) + b"\x00" * 4
    payload = b"WEBP" + b"VP8L" + struct.pack("<I", len(body)) + body
    return b"RIFF" + struct.pack("<I", len(payload)) + payload


def _webp_vp8x(width: int, height: int) -> bytes:
    body = b"\x00" * 4 + (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
    payload = b"WEBP" + b"VP8X" + struct.pack("<I", len(body)) + body
    return b"RIFF" + struct.pack("<I", len(payload)) + payload


def test_png_size_comes_from_ihdr() -> None:
    assert image_size("image/png", _png(640, 480)) == (640, 480)
    assert image_size("image/png", b"\x89PNG\r\n\x1a\n" + b"x" * 32) is None
    assert image_size("image/png", b"tiny") is None


def test_gif_size_comes_from_the_logical_screen() -> None:
    assert image_size("image/gif", _gif(320, 200)) == (320, 200)
    assert image_size("image/gif", _gif(320, 200, version=b"87a")) == (320, 200)
    assert image_size("image/gif", b"GIF89a") is None


def test_jpeg_size_scans_to_the_sof_marker() -> None:
    """跳过 APP0、DHT（C4）与 RST0 之后才读到 SOF0 的宽高。"""
    assert image_size("image/jpeg", _jpeg(4000, 3000)) == (4000, 3000)
    assert image_size("image/jpeg", b"\xff\xd8\xff\xd9") is None
    assert image_size("image/jpeg", b"\xff\xd8\xff\xe0\x00\x01") is None


def test_webp_size_reads_all_three_headers() -> None:
    assert image_size("image/webp", _webp_vp8(640, 480)) == (640, 480)
    assert image_size("image/webp", _webp_vp8l(1024, 768)) == (1024, 768)
    assert image_size("image/webp", _webp_vp8x(4096, 2048)) == (4096, 2048)
    assert image_size("image/webp", b"RIFF\x00\x00\x00\x00WEBXXXX" + b"\x00" * 20) is None
    assert image_size("image/webp", _webp_vp8x(640, 480)[:20]) is None


def test_unknown_image_mime_has_no_size() -> None:
    assert image_size("image/bmp", _png(640, 480)) is None


def test_fallback_suffix_is_split_off_the_display_name() -> None:
    assert split_fallback("shot.webp") == ("shot.webp", None, None)
    assert split_fallback(f"shot.webp~fb-{_FALLBACK_ID}-png") == (
        "shot.webp",
        _FALLBACK_ID,
        "image/png",
    )
    # 扩展名认不出：整段当普通文件名，不猜 mime。
    assert split_fallback(f"shot.webp~fb-{_FALLBACK_ID}-bmp") == (
        f"shot.webp~fb-{_FALLBACK_ID}-bmp",
        None,
        None,
    )
    # 后缀之外什么都没有时也不让 `~fb-` 落进日志。
    assert split_fallback(f"~fb-{_FALLBACK_ID}-jpg") == (
        "attachment",
        _FALLBACK_ID,
        "image/jpeg",
    )


def test_payload_only_carries_the_fields_it_has() -> None:
    plain = StoredAttachment(id="a" * 64, name="a.png", mime="image/png", bytes=10)
    assert plain.payload() == {"id": "a" * 64, "name": "a.png", "mime": "image/png", "bytes": 10}

    full = StoredAttachment(
        id="a" * 64,
        name="a.png",
        mime="image/png",
        bytes=10,
        width=640,
        height=480,
        fallback_id=_FALLBACK_ID,
        fallback_mime="image/jpeg",
    )
    assert full.payload() == {
        "id": "a" * 64,
        "name": "a.png",
        "mime": "image/png",
        "bytes": 10,
        "width": 640,
        "height": 480,
        "fallback_id": _FALLBACK_ID,
        "fallback_mime": "image/jpeg",
    }


def test_read_returns_none_for_unknown_or_missing_ids(tmp_path) -> None:
    store = AttachmentStore(tmp_path / "attachments")
    stored = store.save(_png(2, 2), name="a.png", mime="image/png")

    assert store.read(stored.id) == _png(2, 2)
    assert store.read("not-an-id") is None
    assert store.read("f" * 64) is None
    assert read_from_root(None, stored.id) is None
    assert read_from_root(tmp_path / "attachments", stored.id) == _png(2, 2)


def test_truncated_headers_only_lose_the_size() -> None:
    """坏字节不让上传失败：解析返回 None，由调用方决定不带尺寸。"""
    assert image_size("image/jpeg", b"\xff\xd8\xff\xd9" + b"\x00" * 10) is None
    assert image_size("image/jpeg", b"\xff\xd8\xff\xe0\x00\x01" + b"\x00" * 10) is None
    broken_vp8 = bytearray(_webp_vp8(640, 480))
    broken_vp8[23] = 0x00
    assert image_size("image/webp", bytes(broken_vp8)) is None
    broken_vp8l = bytearray(_webp_vp8l(640, 480))
    broken_vp8l[20] = 0x00
    assert image_size("image/webp", bytes(broken_vp8l)) is None
