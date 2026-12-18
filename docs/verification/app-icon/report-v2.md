# 应用图标 v2 验证记录（替换 v1 资产）

日期 2026-12-18 · 分支 `change/app-icon-v2`（自 `1ad74894`）· 本记录只覆盖图标资产与其打包行为。

**这是 v2，替换了 v1 的五件资产**（`build/icon.svg` / `icon-1024.png` / `icon.png` / `icon.icns` / `icon.ico`）。
v1 的记录见同目录 [report.md](report.md)，那份描述的是已合入 nightly 的旧图形，不要再当作现状引用。

## 结论

| 项 | 结论 | 证据 |
|---|---|---|
| icns 11 槽位 | PASS | `icp4/icp5/icp6/ic07/ic08/ic09/ic10/ic11/ic12/ic13/ic14`，尺寸 16/32/64/128/256/512/1024/32/64/256/512，内嵌 PNG 尺寸与槽位声明逐一相符 |
| ico 6 项 | PASS | 16/32/48/64/128/256，声明尺寸与实际 PNG 一致，32bpp |
| 1024 PNG | PASS | RGBA8（IHDR depth=8 color=6），1024×1024 |
| 居中 | PASS | alpha≥250 包围盒 x[100,923] y[100,923]，824×824，中心 (511.5,511.5) |
| 小尺寸可辨认 | PASS | 16/32/48 三档 4-连通均为 3 个分量（两眼一嘴）：16px `[9,5,4]`、32px `[29,17,16]`、48px `[65,38,34]` |
| 母版 ↔ 产物 | PASS | 用 `build/icon.svg` 重渲染 1024，与 `icon-1024.png` 字节一致 + 逐像素一致 |
| Linux 打包 | PASS | AppImage 内 `hicolor/1024x1024/apps/mini-harness-desktop.png` 与 `build/icon.png` sha256 相同 |
| Windows 打包 | PASS | `win-unpacked/mini-harness.exe` 的 `RT_ICON` 6 项与 `icon.ico` 内嵌 PNG 逐项字节相同，另有 1 个 `RT_GROUP_ICON` |
| macOS 打包 | 图标 PASS / 整包未完成 | `.app/Contents/Resources/icon.icns` 与 `build/icon.icns` sha256 相同，`CFBundleIconFile=icon.icns`；随后 `afterPack` 的 ad-hoc 签因本机缺 `xattr` 中断（Linux 宿主限制） |
| 真实安装后的观感 | **未验证** | 见 §5 |

## 1. 设计参数（定稿，不再调整）

- 画布 1024，内容区 824（四周 100 透明边），超椭圆 n=5（半轴 412，等效圆角 ≈185 = 824 的 22.5%）。
- 底色 **纯色 `#2B1D15`**（v1 是 ±2 的竖直微渐变，v2 去掉）；五官 `#FEF3C7` = 壳的 `--a-100`。
- 笑脸贴在一张朝「左斜对角上方」转过去的平面上：**偏航 −23°、俯仰 −16°、弱透视**（相机距离 4.6 倍边长），五官在该平面上绘制后投影，再按 bbox 等比 **1.2× 居中**。
- 射影不是仿射，所以眼睛是椭圆（近眼高宽比 1.037、远眼 1.077）、嘴两端粗细不同（近端 56.99 / 远端 61.03）；母版因此用多边形（眼 96 点、嘴 160+ 点）而非 `circle`/圆弧。
- 母版由 `build/icon-master.py` 生成（常量即上面这些数），`build/build-icons.py` 负责光栅化与容器组装。

## 2. 自检

命令与输出摘录：

```console
$ python3 docs/verification/app-icon/check-icons.py
ICNS icon.icns: 声明长度 83,429，实际 83,429，一致=True
  icp4      465 B  16×16        icp5      885 B  32×32
  icp6    1,668 B  64×64        ic07    3,379 B  128×128
  ic08    6,878 B  256×256      ic09   14,320 B  512×512
  ic10   32,075 B  1024×1024    ic11      885 B  32×32
  ic12    1,668 B  64×64        ic13    6,878 B  256×256
  ic14   14,320 B  512×512
ICO icon.ico: reserved=0 type=1 count=6
  #0 16×16 457 B · #1 32×32 877 B · #2 48×48 1,335 B
  #3 64×64 1,660 B · #4 128×128 3,371 B · #5 256×256 6,870 B
PNG icon-1024.png: 1024×1024      PNG icon.png: 1024×1024
RGBA8 1024×1024
  alpha≥250 包围盒 x[100,923] y[100,923] 尺寸 824×824 中心 (511.5,511.5)
五官连通分量（4-连通，覆盖度阈值 0.3，与 v1 报告同口径）
  16px: 3 个分量 [9, 5, 4]
  32px: 3 个分量 [29, 17, 16]
  48px: 3 个分量 [65, 38, 34]
母版重渲染（icon.svg → 1024px）: 字节一致=True 逐像素一致=True
ALL CHECKS PASSED
```

口径（可复现）：`覆盖度 = min(1, ‖像素RGB−底色‖ / ‖脸RGB−底色‖) × alpha`，底色 `#2B1D15`、脸 `#FEF3C7`，二值化阈值 0.3，4-连通计分量 —— 与 v1 记录同一口径，便于对比。在更严的阈值（≥0.5）下 16px 弧线会因跨行斜接被切成多段，属栅格阶梯；`assets/16@8x.png` 肉眼可见弧线连续。

## 3. 真实打包复验

三个平台都在本机用 `desktop/electron-builder.config.cjs` 实跑，配置未改（`buildResources: '../build'`，三端 `icon: 'icon.icns|ico|png'`）。

**Linux（AppImage）**：`npx electron-builder --config electron-builder.config.cjs --linux AppImage --x64 --publish never`

```console
$ sha256sum squashfs-root/usr/share/icons/hicolor/1024x1024/apps/mini-harness-desktop.png build/icon.png
6dd0f9a004d029f8ceee4f8501d916d8b6fe8228791dfb0663b5b0e5ea2bedd2  squashfs-root/.../mini-harness-desktop.png
6dd0f9a004d029f8ceee4f8501d916d8b6fe8228791dfb0663b5b0e5ea2bedd2  build/icon.png
$ ls -l squashfs-root/.DirIcon   → usr/share/icons/hicolor/1024x1024/apps/mini-harness-desktop.png
$ grep Icon squashfs-root/*.desktop → Icon=mini-harness-desktop
```

**Windows（`--dir`）**：`npx electron-builder --config electron-builder.config.cjs --win --dir`
用 `pefile` 解 `release/win-unpacked/mini-harness.exe`（247,881,216 B）：

```console
RT_ICON entries=6  RT_GROUP_ICON entries=1
  #0 16×16 457 B   与 ico 中 16 逐字节相同=True
  #1 32×32 877 B   #2 48×48 1,335 B   #3 64×64 1,660 B
  #4 128×128 3,371 B   #5 256×256 6,870 B   （均逐字节相同）
```

这一版**不需要 wine**：electron-builder 26 的图标管线直接写出了 exe 资源（v1 记录里「缺 wine 未验证」的结论已作废，见 report.md §5 第 2 条的更新）。

**macOS（`--dir`）**：`npx electron-builder --config electron-builder.config.cjs --mac --dir`

```console
$ sha256sum release/mac/mini-harness.app/Contents/Resources/icon.icns build/icon.icns
92fde1ca858d9365ef88d8a9cf5a74eb0f52a8329f40f4878c10a3fcc0c04b51  .../Resources/icon.icns
92fde1ca858d9365ef88d8a9cf5a74eb0f52a8329f40f4878c10a3fcc0c04b51  build/icon.icns
CFBundleIconFile = icon.icns
```

构建在 `afterPack` 的 `adHocSign` 处中断（`spawnSync xattr ENOENT`），图标在此之前已落盘；完整 dmg/公证需 macOS 宿主。

## 4. 与 v1 的差异（都是定稿决定，不是回归）

| 项 | v1 | v2 |
|---|---|---|
| 底色 | `#2D1F16 → #291B13` 微渐变 | 纯色 `#2B1D15` |
| 五官 | 正面平视：正圆眼 + 圆弧嘴 | 射影：椭圆眼 + 两端粗细不同的嘴 |
| 母版形状 | `circle` + `path stroke` | 3 个 `polygon` |
| 五官 bbox | 约 416×342 | **386×360** |
| 生成方式 | 手写 SVG | `build/icon-master.py` 生成 |

**已知点（如实记录）**：v2 的五官 bbox 386×360，比线上 v1 的约 416×342 略小（宽度 −7%，高度 +5%，视觉重量接近）。用户已确认按此定稿，**不要再放大**；如果要放大，改 `build/icon-master.py` 的 `SCALE` 后重跑两步生成，不要手改 SVG。

## 5. 未验证

1. **真实安装后的观感**：macOS Dock、Windows 资源管理器/任务栏、Linux 桌面里的实际显示效果，以及 macOS 系统圆角遮罩与本图标的叠加——都需要真机安装，本轮只验证到「图标文件被正确读取并写进产物」。
2. **macOS 整包**：`afterPack` 的 ad-hoc 签名在本机（Linux）中断，dmg / 公证 / hardenedRuntime 未跑。
3. **Windows 签名与安装器**：本轮只跑 `--dir`，未出 NSIS/portable；签名需要证书，未验证。
4. **Windows 高 DPI 缩放**：256 槽位齐备，但任务栏 150%/200% 缩放下的实际取用未在真机确认。

## 6. 复现

```bash
python3 build/icon-master.py                      # 生成 build/icon.svg
python3 build/build-icons.py                      # 生成 png / icns / ico
python3 docs/verification/app-icon/check-icons.py # 容器 + 像素 + 小尺寸 + 重渲染自检

cd desktop
npm ci
npx electron-builder --config electron-builder.config.cjs --linux AppImage --x64 --publish never
npx electron-builder --config electron-builder.config.cjs --win --dir
npx electron-builder --config electron-builder.config.cjs --mac --dir
```

预览页：[preview-1440.png](preview-1440.png)（截图）· [preview.html](preview.html)（可开）· 尺寸板 [icon-sizes.png](icon-sizes.png)。
