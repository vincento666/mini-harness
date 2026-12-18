#!/usr/bin/env python3
"""生成 build/icon.svg 母版（v2：纯色底 + 射影变形笑脸）。

用法：python3 build/icon-master.py
依赖：Python 3.12 标准库（只用 math / pathlib）。

几何：笑脸当成贴在一张朝「左斜对角上方」转过去的平面上（偏航 −23°、俯仰 −16°、
弱透视相机距离 4.6 倍边长），五官在该平面上做射影变换后按 bbox 等比放大 1.2 并居中。
因为射影不是仿射，眼睛的投影是椭圆、嘴的投影两端粗细不同，所以输出用多边形而不是
circle / 圆弧；坐标由本脚本算出后写死进 SVG，肉眼与逐像素校验见
docs/verification/app-icon/report-v2.md。
"""

from __future__ import annotations

import math
from pathlib import Path

CANVAS = 1024.0
CONTENT = 824.0          # 内容区，四周 100 透明边距
HALF = CONTENT / 2
YAW = math.radians(-23)
PITCH = math.radians(-16)
CAM = 4.6                # 相机距离，单位＝立方体边长
FEAT = 1.2               # 五官在平面上的放大系数（沿用定稿参数）
SCALE = 1.2              # bbox 等比放大
GROUND = "#2B1D15"
GLYPH = "#FEF3C7"

EYE_X, EYE_Y, EYE_R = 136.0, 74.0, 72.0      # 平面坐标（相对内容区中心）
MOUTH_R, MOUTH_W = 236.69, 60.0
MOUTH_Y, MOUTH_X = -94.0, 170.0
C_V = MOUTH_Y + math.sqrt(MOUTH_R**2 - MOUTH_X**2)
ANG_NEAR = math.atan2(MOUTH_Y - C_V, MOUTH_X)
ANG_FAR = math.atan2(MOUTH_Y - C_V, -MOUTH_X)

OUT = Path(__file__).resolve().parent / "icon.svg"

SQUIRCLE = (
    "M512 924 C711.85 924 746.43 922.42 792.56 911.16 C826.28 902.93 851.46 889.87 870.67 870.67 "
    "C889.87 851.46 902.93 826.28 911.16 792.56 C922.42 746.43 924 711.85 924 512 C924 312.15 "
    "922.42 277.57 911.16 231.44 C902.93 197.72 889.87 172.54 870.67 153.33 C851.46 134.13 826.28 121.07 "
    "792.56 112.84 C746.43 101.58 711.85 100 512 100 C312.15 100 277.57 101.58 231.44 112.84 "
    "C197.72 121.07 172.54 134.13 153.33 153.33 C134.13 172.54 121.07 197.72 112.84 231.44 "
    "C101.58 277.57 100 312.15 100 512 C100 711.85 101.58 746.43 112.84 792.56 C121.07 826.28 "
    "134.13 851.46 153.33 870.67 C172.54 889.87 197.72 902.93 231.44 911.16 C277.57 922.42 312.15 924 512 924 Z"
)


def rotation() -> list[list[float]]:
    ry = [[math.cos(YAW), 0, math.sin(YAW)], [0, 1, 0], [-math.sin(YAW), 0, math.cos(YAW)]]
    rx = [[1, 0, 0], [0, math.cos(PITCH), -math.sin(PITCH)], [0, math.sin(PITCH), math.cos(PITCH)]]
    return [[sum(rx[i][k] * ry[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


ROT = rotation()


def project(points: list[tuple[float, float, float]]) -> list[tuple[float, float]]:
    out = []
    for x, y, z in points:
        vx, vy, vz = (sum(ROT[i][k] * (x, y, z)[k] for k in range(3)) for i in range(3))
        scale = 1.0 / (1.0 - vz / CAM)
        out.append((vx * scale, vy * scale))
    return out


def face(u: float, v: float) -> tuple[float, float, float]:
    return (u / CONTENT * FEAT, v / CONTENT * FEAT, 0.5)


def circle(cu: float, cv: float, r: float, n: int = 96) -> list[tuple[float, float, float]]:
    return [face(cu + r * math.cos(t), cv + r * math.sin(t))
            for t in (2 * math.pi * i / n for i in range(n))]


def mouth(n: int = 160) -> list[tuple[float, float, float]]:
    """圆头弧线的描边轮廓：外缘 → 近端圆帽 → 内缘（反向）→ 远端圆帽。"""
    half = MOUTH_W / 2
    angles = [ANG_FAR + (ANG_NEAR - ANG_FAR) * i / (n - 1) for i in range(n)]
    outer = [((MOUTH_R + half) * math.cos(a), C_V + (MOUTH_R + half) * math.sin(a)) for a in angles]
    inner = [((MOUTH_R - half) * math.cos(a), C_V + (MOUTH_R - half) * math.sin(a)) for a in angles]
    end = (MOUTH_R * math.cos(ANG_NEAR), C_V + MOUTH_R * math.sin(ANG_NEAR))
    start = (MOUTH_R * math.cos(ANG_FAR), C_V + MOUTH_R * math.sin(ANG_FAR))
    cap_near = [(end[0] + half * math.cos(t), end[1] + half * math.sin(t))
                for t in (ANG_NEAR + math.pi * i / 20 for i in range(21))]
    cap_far = [(start[0] + half * math.cos(t), start[1] + half * math.sin(t))
               for t in (ANG_FAR + math.pi + math.pi * i / 20 for i in range(21))]
    return [face(u, v) for u, v in outer + cap_near + inner[::-1] + cap_far]


def cube_unit() -> float:
    pts = [(x * 0.5, y * 0.5, z * 0.5) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    proj = project(pts)
    return max(max(p[0] for p in proj) - min(p[0] for p in proj),
               max(p[1] for p in proj) - min(p[1] for p in proj))


def build() -> str:
    k = 0.88 * CONTENT / cube_unit() * SCALE   # 0.88：立方体边长相对内容区（定稿参数）
    shapes = [project(s) for s in (circle(-EYE_X, EYE_Y, EYE_R), circle(EYE_X, EYE_Y, EYE_R), mouth())]
    flat = [p for s in shapes for p in s]
    cx = (min(p[0] for p in flat) + max(p[0] for p in flat)) / 2
    cy = (min(p[1] for p in flat) + max(p[1] for p in flat)) / 2

    polys = []
    for s in shapes:
        pts = [f"{CANVAS / 2 + (x - cx) * k:.2f},{CANVAS / 2 - (y - cy) * k:.2f}" for x, y in s]
        lines = [", ".join(pts[i:i + 6]) for i in range(0, len(pts), 6)]
        polys.append('<polygon fill="%s" points="%s"/>' % (GLYPH, "\n          ".join(lines)))

    width = (max(p[0] for p in flat) - min(p[0] for p in flat)) * k
    height = (max(p[1] for p in flat) - min(p[1] for p in flat)) * k
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024" role="img" aria-label="mini-harness">
  <!--
    mini-harness 应用图标母版（v2，2026-12-18 定稿；本文件由 build/icon-master.py 生成，勿手改）。

    网格：Apple macOS app icon 模板。1024 画布，内容区 824×824 居中（四周 100 透明边距），
    圆角为超椭圆（superellipse，n=5，半轴 412，等效圆角半径 ≈185 = 824 的 22.5%），
    由 16 段三次贝塞尔拟合（与理想超椭圆最大偏差 < 0.6px @1024，肉眼不可见）。

    颜色：底色纯色 #2B1D15（需求指定，无渐变、无描边、无投影）；五官取壳的设计 token
    --a-100 = rgb(254 243 199) = #FEF3C7（与需求 #FFF4CC 相差 (1,1,5)）。

    几何：笑脸贴在朝「左斜对角上方」转过去的平面上——偏航 −23°、俯仰 −16°、弱透视
    （相机 4.6 倍边长），五官在平面上按 {FEAT}× 绘制后投影，再按 bbox 等比放大 {SCALE}× 居中。
    射影不是仿射：眼睛投成椭圆（近眼高宽比 1.037、远眼 1.077），嘴近端 56.99 / 远端 61.03。
    五官 bbox = {width:.0f}×{height:.0f}（比 v1 的约 416×342 略小，已由用户确认定稿）。

    为什么是 polygon 而不是 circle / 圆弧：射影后的圆不是正圆、弧的粗细沿长度变化，
    用解析图形会放弃透视。多边形在 1024 下每边 96/160 点，16px 下无可见折线。
  -->
  <path fill="{GROUND}" d="{SQUIRCLE}"/>
  <g>
    {polys[0]}
    {polys[1]}
    {polys[2]}
  </g>
</svg>
'''


if __name__ == "__main__":
    OUT.write_text(build(), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size:,} bytes)")
