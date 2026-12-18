#!/usr/bin/env python3
"""从 build/icon.svg 生成三端图标产物。

用法：python3 build/build-icons.py

依赖：本机 Chrome/Chromium（用无头模式把 SVG 光栅化到精确像素尺寸）+ Python 3.12 标准库。
ICNS / ICO 容器由本脚本直接组装（内嵌 PNG），不依赖 iconutil / ImageMagick。

产物：
  build/icon-1024.png   1024×1024 母版位图
  build/icon.png        Linux 图标（1024×1024）
  build/icon.icns       macOS 图标（icp4 16 / icp5 32 / icp6 64 / ic07 128 / ic08 256 /
                        ic09 512 / ic10 1024，另含 ic11/ic12/ic13/ic14 视网膜槽位）
  build/icon.ico        Windows 图标（16/32/48/64/128/256）
中间尺寸写到临时目录，不留在仓库里。
"""

from __future__ import annotations

import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SVG = ROOT / "build" / "icon.svg"
BUILD = ROOT / "build"

CHROME_CANDIDATES = [
    "/opt/google/chrome/chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]


def chrome() -> str:
    for candidate in CHROME_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    found = shutil.which("chromium") or shutil.which("google-chrome")
    if found is None:
        raise SystemExit("找不到 Chrome/Chromium，无法光栅化 SVG")
    return found


def render(svg_text: str, size: int, out: Path) -> None:
    """用无头 Chrome 把内联 SVG 渲染成 size×size 的透明底 PNG。"""
    page = (
        "<!doctype html><meta charset=utf-8>"
        "<style>html,body{margin:0;padding:0;background:transparent;overflow:hidden}"
        f"svg{{display:block;width:{size}px;height:{size}px}}</style>{svg_text}"
    )
    html = out.with_suffix(".html")
    html.write_text(page, encoding="utf-8")
    subprocess.run(
        [
            chrome(),
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            f"--window-size={size},{size}",
            "--default-background-color=00000000",
            "--virtual-time-budget=3000",
            f"--screenshot={out}",
            f"file://{html}",
        ],
        check=True,
        capture_output=True,
    )
    html.unlink()
    width, height = png_size(out)
    if (width, height) != (size, size):
        raise SystemExit(f"{out.name}: 期望 {size}×{size}，得到 {width}×{height}")


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit(f"{path.name} 不是 PNG")
    return struct.unpack(">II", data[16:24])


def icns(pngs: dict[str, Path], out: Path) -> None:
    body = b""
    for kind, path in pngs.items():
        data = path.read_bytes()
        body += kind.encode("ascii") + struct.pack(">I", len(data) + 8) + data
    out.write_bytes(b"icns" + struct.pack(">I", len(body) + 8) + body)


def ico(pngs: dict[int, Path], out: Path) -> None:
    header = struct.pack("<HHH", 0, 1, len(pngs))
    entries = b""
    payload = b""
    offset = len(header) + 16 * len(pngs)
    for size, path in pngs.items():
        data = path.read_bytes()
        entries += struct.pack(
            "<BBBBHHII",
            0 if size >= 256 else size,  # 0 表示 256
            0 if size >= 256 else size,
            0,
            0,
            1,
            32,
            len(data),
            offset + len(payload),
        )
        payload += data
    out.write_bytes(header + entries + payload)


def main() -> None:
    svg_text = SVG.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        sizes = (16, 32, 48, 64, 128, 256, 512, 1024)
        pngs = {}
        for size in sizes:
            target = tmpdir / f"{size}.png"
            render(svg_text, size, target)
            pngs[size] = target

        shutil.copyfile(pngs[1024], BUILD / "icon-1024.png")
        shutil.copyfile(pngs[1024], BUILD / "icon.png")

        icns(
            {
                "icp4": pngs[16],
                "icp5": pngs[32],
                "icp6": pngs[64],
                "ic07": pngs[128],
                "ic08": pngs[256],
                "ic09": pngs[512],
                "ic10": pngs[1024],
                "ic11": pngs[32],
                "ic12": pngs[64],
                "ic13": pngs[256],
                "ic14": pngs[512],
            },
            BUILD / "icon.icns",
        )
        ico({size: pngs[size] for size in (16, 32, 48, 64, 128, 256)}, BUILD / "icon.ico")

    for name in ("icon.svg", "icon-1024.png", "icon.png", "icon.icns", "icon.ico"):
        path = BUILD / name
        print(f"{name:16} {path.stat().st_size:>9,d} bytes")


if __name__ == "__main__":
    main()
