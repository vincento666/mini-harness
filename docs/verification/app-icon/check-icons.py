#!/usr/bin/env python3
"""校验 build/ 下 icns / ico / png 的容器结构与其内嵌位图尺寸（只用标准库）。

用法：python3 docs/verification/app-icon/check-icons.py

容器层：icns 11 槽位 / ico 6 项的声明尺寸与内嵌 PNG 实际尺寸一致。
v2 增补：1024 PNG 为 RGBA8、alpha≥250 包围盒居中、16/32/48 三档 4-连通 3 个分量、
母版重渲染与 icon-1024.png 逐像素一致。
"""

from __future__ import annotations

import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT / "build"

ICNS_SLOTS = {
    "icp4": 16,
    "icp5": 32,
    "icp6": 64,
    "ic07": 128,
    "ic08": 256,
    "ic09": 512,
    "ic10": 1024,
    "ic11": 32,
    "ic12": 64,
    "ic13": 256,
    "ic14": 512,
}
ICNS_REQUIRED = {16, 32, 64, 128, 256, 512, 1024}
ICO_REQUIRED = [16, 32, 48, 64, 128, 256]

GROUND = (0x2B, 0x1D, 0x15)
GLYPH = (0xFE, 0xF3, 0xC7)


def png_size(blob: bytes) -> tuple[int, int] | None:
    if blob[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", blob[16:24])


def decode_png(blob: bytes) -> tuple[int, int, int, int, list[bytes]]:
    """最小 PNG 解码：只支持 8-bit、非隔行（RGBA8 / RGB8）。返回 (w, h, depth, color, 行列表)。"""
    assert blob[:8] == b"\x89PNG\r\n\x1a\n", "不是 PNG"
    pos, idat = 8, bytearray()
    width = height = depth = color = 0
    while pos < len(blob):
        length = struct.unpack(">I", blob[pos : pos + 4])[0]
        kind = blob[pos + 4 : pos + 8]
        body = blob[pos + 8 : pos + 8 + length]
        if kind == b"IHDR":
            width, height, depth, color, _comp, _filt, interlace = struct.unpack(">IIBBBBB", body)
            assert interlace == 0, "不支持隔行 PNG"
        elif kind == b"IDAT":
            idat += body
        elif kind == b"IEND":
            break
        pos += 12 + length
    channels = {0: 1, 2: 3, 4: 2, 6: 4}[color]
    raw = zlib.decompress(bytes(idat))
    stride = width * channels
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(height):
        kind = raw[i]
        line = bytearray(raw[i + 1 : i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            left = line[x - channels] if x >= channels else 0
            up = prev[x]
            up_left = prev[x - channels] if x >= channels else 0
            if kind == 1:
                line[x] = (line[x] + left) & 0xFF
            elif kind == 2:
                line[x] = (line[x] + up) & 0xFF
            elif kind == 3:
                line[x] = (line[x] + (left + up) // 2) & 0xFF
            elif kind == 4:
                p = left + up - up_left
                pa, pb, pc = abs(p - left), abs(p - up), abs(p - up_left)
                line[x] = (line[x] + (left if pa <= pb and pa <= pc else up if pb <= pc else up_left)) & 0xFF
        rows.append(bytes(line))
        prev = line
    return width, height, depth, color, rows


def rgba_rows(path: Path) -> tuple[int, int, list[bytes]]:
    width, height, depth, color, rows = decode_png(path.read_bytes())
    assert (depth, color) == (8, 6), f"{path.name}: 期望 RGBA8，得到 depth={depth} color={color}"
    return width, height, rows


def glyph_mask(rows: list[bytes], width: int, threshold: float = 0.3) -> list[list[bool]]:
    """覆盖度 = min(1, ‖像素RGB−底色‖ / ‖脸RGB−底色‖) × alpha，按阈值二值化（与 v1 报告同口径）。"""
    span = sum((g - b) ** 2 for g, b in zip(GLYPH, GROUND)) ** 0.5
    mask = []
    for row in rows:
        line = []
        for x in range(width):
            r, g, b, a = row[4 * x : 4 * x + 4]
            dist = sum((c - t) ** 2 for c, t in zip((r, g, b), GROUND)) ** 0.5
            line.append(min(1.0, dist / span) * (a / 255) >= threshold)
        mask.append(line)
    return mask


def components(mask: list[list[bool]]) -> list[int]:
    height, width = len(mask), len(mask[0])
    seen = [[False] * width for _ in range(height)]
    sizes = []
    for y in range(height):
        for x in range(width):
            if not mask[y][x] or seen[y][x]:
                continue
            stack, size = [(y, x)], 0
            seen[y][x] = True
            while stack:
                cy, cx = stack.pop()
                size += 1
                for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                    if 0 <= ny < height and 0 <= nx < width and mask[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = True
                        stack.append((ny, nx))
            sizes.append(size)
    return sorted(sizes, reverse=True)


def check_icns(path: Path) -> set[int]:
    data = path.read_bytes()
    assert data[:4] == b"icns", "不是 ICNS"
    declared = struct.unpack(">I", data[4:8])[0]
    print(f"ICNS {path.name}: 声明长度 {declared:,}，实际 {len(data):,}，一致={declared == len(data)}")
    assert declared == len(data)
    pos, sizes = 8, set()
    while pos < len(data):
        kind = data[pos : pos + 4].decode("ascii")
        length = struct.unpack(">I", data[pos + 4 : pos + 8])[0]
        size = png_size(data[pos + 8 : pos + length])
        assert size == (ICNS_SLOTS[kind], ICNS_SLOTS[kind]), f"{kind} 尺寸不符：{size}"
        print(f"  {kind}  {length:>7,} B  {size[0]}×{size[1]}")
        sizes.add(size[0])
        pos += length
    return sizes


def check_ico(path: Path) -> list[int]:
    data = path.read_bytes()
    reserved, kind, count = struct.unpack("<HHH", data[:6])
    print(f"\nICO {path.name}: reserved={reserved} type={kind} count={count}")
    assert (reserved, kind) == (0, 1)
    sizes = []
    for index in range(count):
        width, height, _colors, _res, planes, bits, length, offset = struct.unpack(
            "<BBBBHHII", data[6 + 16 * index : 22 + 16 * index]
        )
        size = png_size(data[offset : offset + length])
        declared = (width or 256, height or 256)
        assert size == declared, f"第 {index} 项声明 {declared}，实际 {size}"
        print(f"  #{index} 声明 {declared[0]}×{declared[1]}  planes={planes} bpp={bits}  {length:>6,} B  PNG={size[0]}×{size[1]}")
        sizes.append(declared[0])
    return sizes


def check_png(path: Path, expect: int) -> None:
    size = png_size(path.read_bytes())
    print(f"\nPNG {path.name}: {size[0]}×{size[1]}")
    assert size == (expect, expect), f"{path.name} 应为 {expect}"


def check_rgba_and_bbox() -> None:
    width, height, rows = rgba_rows(BUILD / "icon-1024.png")
    print(f"\nRGBA8 {width}×{height}（icon-1024.png 内嵌于 icns/ico 的 1024 槽位同源）")
    xs0, xs1, ys0, ys1 = width, -1, height, -1
    for y, row in enumerate(rows):
        for x in range(width):
            if row[4 * x + 3] >= 250:
                xs0, xs1 = min(xs0, x), max(xs1, x)
                ys0, ys1 = min(ys0, y), max(ys1, y)
    cx, cy = (xs0 + xs1) / 2, (ys0 + ys1) / 2
    print(f"  alpha≥250 包围盒 x[{xs0},{xs1}] y[{ys0},{ys1}] 尺寸 {xs1 - xs0 + 1}×{ys1 - ys0 + 1} 中心 ({cx},{cy})")
    assert (xs1 - xs0 + 1, ys1 - ys0 + 1) == (824, 824), "内容区应为 824×824"
    assert abs(cx - 511.5) <= 1 and abs(cy - 511.5) <= 1, f"包围盒未居中：({cx},{cy})"


def check_glyph_components() -> None:
    print("\n五官连通分量（4-连通，覆盖度阈值 0.3，与 v1 报告同口径）")
    for size in (16, 32, 48):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / f"{size}.png"
            render_subprocess(size, target)
            width, height, rows = rgba_rows(target)
            sizes = components(glyph_mask(rows, width))
            print(f"  {size}px: {len(sizes)} 个分量 {sizes}")
            assert len(sizes) == 3, f"{size}px 应为 3 个分量（两眼一嘴），实际 {len(sizes)}"


def render_subprocess(size: int, out: Path) -> None:
    """用母版 SVG 重新渲染，走与 build/build-icons.py 相同的管线。"""
    svg = (BUILD / "icon.svg").read_text(encoding="utf-8")
    html = out.with_suffix(".html")
    html.write_text(
        "<!doctype html><meta charset=utf-8><style>html,body{margin:0;padding:0;background:transparent;"
        f"overflow:hidden}}svg{{display:block;width:{size}px;height:{size}px}}</style>".replace("}}", "}")
        + svg,
        encoding="utf-8",
    )
    subprocess.run(
        [chrome(), "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
         "--force-device-scale-factor=1", f"--window-size={size},{size}",
         "--default-background-color=00000000", "--virtual-time-budget=3000",
         f"--screenshot={out}", f"file://{html}"],
        check=True, capture_output=True,
    )
    html.unlink()


def chrome() -> str:
    for candidate in ("/opt/google/chrome/chrome", "/usr/bin/google-chrome", "/usr/bin/chromium"):
        if Path(candidate).exists():
            return candidate
    raise SystemExit("找不到 Chrome/Chromium，无法重渲染母版")


def check_rerender() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "1024.png"
        render_subprocess(1024, target)
        a = (BUILD / "icon-1024.png").read_bytes()
        b = target.read_bytes()
        same_bytes = a == b
        _, _, rows_a = rgba_rows(BUILD / "icon-1024.png")
        _, _, rows_b = rgba_rows(target)
        same_pixels = rows_a == rows_b
        print(f"\n母版重渲染（icon.svg → 1024px）: 字节一致={same_bytes} 逐像素一致={same_pixels}")
        assert same_pixels, "母版重渲染与 icon-1024.png 不一致"


def main() -> int:
    icns_sizes = check_icns(BUILD / "icon.icns")
    missing = ICNS_REQUIRED - icns_sizes
    assert not missing, f"icns 缺尺寸：{sorted(missing)}"
    ico_sizes = check_ico(BUILD / "icon.ico")
    assert ico_sizes == ICO_REQUIRED, f"ico 尺寸集不符：{ico_sizes}"
    check_png(BUILD / "icon-1024.png", 1024)
    check_png(BUILD / "icon.png", 1024)
    check_rgba_and_bbox()
    check_glyph_components()
    check_rerender()
    print("\nALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
