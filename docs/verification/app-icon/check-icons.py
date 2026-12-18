#!/usr/bin/env python3
"""校验 build/ 下 icns / ico / png 的容器结构与其内嵌位图尺寸（只用标准库）。

用法：python3 docs/verification/app-icon/check-icons.py
"""

from __future__ import annotations

import struct
import sys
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


def png_size(blob: bytes) -> tuple[int, int] | None:
    if blob[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", blob[16:24])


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


def main() -> int:
    icns_sizes = check_icns(BUILD / "icon.icns")
    missing = ICNS_REQUIRED - icns_sizes
    assert not missing, f"icns 缺尺寸：{sorted(missing)}"
    ico_sizes = check_ico(BUILD / "icon.ico")
    assert ico_sizes == ICO_REQUIRED, f"ico 尺寸集不符：{ico_sizes}"
    check_png(BUILD / "icon-1024.png", 1024)
    check_png(BUILD / "icon.png", 1024)
    print("\nALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
