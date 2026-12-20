# 应用图标（app-icon）验证报告

> **已被 v2 取代（2026-12-18）**：`build/` 下的五件图标资产已换成纯色底 + 射影变形的笑脸，
> 本文件描述的是 v1（正面平视圆脸）及其验证过程，仅作历史记录；现状与最新证据见
> [report-v2.md](report-v2.md)。

日期：2026-12-18 · 分支：`change/app-icon`（自 `main@dd45448` 切出，之后合入 `integration/nightly-2026-12-18`@`24db8fe` 以取得 `desktop/`；未 force push）
范围：只动 `build/`、`desktop/electron-builder.config.cjs`、`docs/verification/app-icon/`；另外为让产物能入库改了 `.gitignore` 的一处规则（理由见 §6）。
未改 `shell/` 组件与内核源码，未动出货 `appId`。

**复审修复（ISSUES 回单）**

| 项 | 处理 |
|---|---|
| 图标没接到出货配置 | `desktop/electron-builder.config.cjs` 加 `buildResources: '../build'` 与三端 `icon`；`appId: com.minihns.desktop` 原样（§4.4） |
| 根级孤立配置 | 已删除；全仓库无调用方，`desktop/` 与 CI 指向的都是 `desktop/electron-builder.config.cjs` |
| B-1「逐字节一致」过度断言 | 改为以「解码后逐像素一致」为判据，并说明 app-builder 图标管线可能重编码（§4.4 末） |
| B-2 覆盖率数值不可复现 | 删除 0.52 / 0.90 等具体数值，保留可复现口径（覆盖度公式 + 阈值 0.3 + 4-连通分量数）（§4.3） |
| `.DS_Store` 既有问题 | 只记录不处理（§6） |

## 1. 结论速览

| 项 | 状态 | 证据 |
|---|---|---|
| 母版 + 1024 PNG | PASS | `build/icon.svg`、`build/icon-1024.png`，1024×1024 RGBA |
| `icon.icns` 含 16–1024 | PASS | 11 个槽位全部解出且尺寸相符（§4.1） |
| `icon.ico` 含 16/32/48/64/128/256 | PASS | 6 项声明尺寸与实际 PNG 全部相符（§4.1） |
| `icon.png`（Linux） | PASS | 1024×1024 |
| 三端图标位指向正确文件 | PASS | `desktop/electron-builder.config.cjs` 的 `buildResources: '../build'` + 三端 `icon`；出货配置真实打包取证（§4.4） |
| `electron-builder` 出货配置打包 | PASS | Linux AppImage / Windows `--dir` 通过；macOS `.app` 图标已落盘，构建止于 afterPack 的 ad-hoc 签名（Linux 无 `xattr`）（§4.4） |
| 16px / 32px 可辨认 | PASS | 16px 两眼间 2px 暗缝、嘴部单块；16/32/48 均为 3 个 4-连通分量（§4.3） |
| 真实安装包在 Dock / 资源管理器 / 桌面的观感 | **未验证** | 待下次 nightly 构建确认，见 §5 |
| `file` 命令核对 | 不可用 | 本机无 `file`，改用自写解析器 + Pillow 独立解析（§4.2） |

## 2. 交付物

| 路径 | 尺寸 / 内容 |
|---|---|
| `build/icon.svg` | 母版（1024 画布，824 内容区，超椭圆圆角） |
| `build/icon-1024.png` | 1024×1024 RGBA，46,533 B |
| `build/icon.png` | 1024×1024 RGBA（Linux 位） |
| `build/icon.icns` | 110,717 B：`icp4`16 `icp5`32 `icp6`64 `ic07`128 `ic08`256 `ic09`512 `ic10`1024，另含 `ic11`32 `ic12`64 `ic13`256 `ic14`512 视网膜槽位 |
| `build/icon.ico` | 17,203 B：16 / 32 / 48 / 64 / 128 / 256，32bpp，每项内嵌 PNG |
| `build/build-icons.py` | 可重跑：SVG → 各尺寸 PNG → 组装 icns/ico（只用 Chrome + 标准库，不依赖 iconutil / ImageMagick） |
| `desktop/electron-builder.config.cjs` | 出货配置：新增 `buildResources: '../build'` 与 mac/win/linux 三处 `icon`（`appId` 未动） |
| `docs/verification/app-icon/preview.html` + `preview-1440.png` | 1440 宽预览页与其截图（1440×2338） |
| `docs/verification/app-icon/icon-sizes.png` | 多尺寸预览板：1024（1:1）+ 256 / 64 / 32 / 16 |
| `docs/verification/app-icon/assets/` | 从 `icon.ico` 解出的 16/32/48/64/256 与 ×8 放大图（预览页引用） |
| `docs/verification/app-icon/check-icons.py` | 纯标准库容器校验脚本 |

## 3. 设计规格（实际取值与偏差）

| 项 | 需求 | 实际 | 偏差与理由 |
|---|---|---|---|
| 画布 | 1024 | 1024 | 一致 |
| 内容区 | Apple 网格：824 居中、四周约 100 透明边距 | 824，offset 100 | 一致；**未**满幅画圆角矩形 |
| 圆角 | 约 185，超椭圆而非普通圆弧 | 超椭圆 n=5（半轴 412），16 段三次贝塞尔拟合，最大偏差 0.56px | 一致。n=5 时对角内缩 75.4px，与 r=185 圆弧的内缩 76.6px 相当，视觉重量与系统图标一致 |
| 底色 | 深棕约 #2B1D15，可带极轻微上浅下深 | #2D1F16 → #291B13 竖直渐变（±2/255） | 取需求值为中值；渐变幅度压到 2/255，缩小后不显脏 |
| 眼睛色 | 暖黄白约 #FFF4CC | #FEF3C7（token `--a-100` = rgb 254 243 199） | 与需求差 (1,1,5)，肉眼不可分；取 token 见 §3.1 |
| 眼睛尺寸 | 圆点，直径 ≥ 边长 12%，重心略偏上 | r=72（直径 144 = 14.1%），圆心 y=438（中线以上 74），x=512±136 | 比下限大 2.1pp：16px 时直径 2.25px、两眼缝隙正好 2px；按 12% 取值缝隙会不足 1.5px，两眼会糊在一起 |
| 嘴巴 | 圆头弧线，弧度温和 | 弦 (342,606)–(682,606)，矢高 72，半径 236.69，线宽 60，圆头 | 矢高/弦长 = 0.21，属温和弧（首版 0.245 显得像大笑，已收） |
| 嘴巴线宽 | 未指定 | 60（画布的 5.9%） | 首版 46/48：16px 下弧线被抗锯齿切碎（连通域 5 个），60 才连成一片（§4.3） |
| 文字 / 高光 / 内描边 / 投影 | 都不要 | 都没有 | 一致 |

几何自检：墨迹 bbox（眼睛顶到嘴巴圆头底）y 366–708，光学中心 537，比内容区中线（512）低 25px——眼睛在上、嘴巴是细弧，视觉重量仍偏上，符合「重心略偏上」。

### 3.1 设计 token 引用与冲突

仓库里**没有** `docs/prototype/tokens.css` / `tokens.json`（`git log --all -- docs/prototype` 为空）。壳的设计 token 在 `shell/src/index.css`：

- **能引用的**：眼睛/嘴巴用 `--a-100`（dark 主题 `254 243 199`）。这是仓库里最接近 #FFF4CC 的值（`--a-50` = 255,251,235 偏白，差 (0,7,31)）。
- **引用时要注意的冲突**：`--a-100` 在 light 主题被重映射成 `rgb(120 53 15)`。图标是静态品牌资产，固定取 dark 主题的值，不随壳主题切换。
- **不能引用的（冲突项）**：
  - **圆角**：壳只有 Tailwind 默认圆角（`rounded` 4px / `rounded-lg` 8px / `rounded-xl` 12px），属于界面尺度，没有可映射到 1024 图标的半径 token。按指示以 Apple 网格为准（185 = 824 的 22.5%）。
  - **内边距**：壳没有 spacing token；Apple 网格的 100px 是画布尺度，直接取。
  - **棕色**：仓库没有棕色 token，最近的 `--a-950` = #451A03 明显偏橙，与 #2B1D15 不是一回事，故用需求值。

## 4. 验证记录

### 4.1 容器解析（`check-icons.py`，标准库）

```
$ python3 docs/verification/app-icon/check-icons.py
ICNS icon.icns: 声明长度 110,717，实际 110,717，一致=True
  icp4      529 B  16×16
  icp5    1,044 B  32×32
  icp6    1,959 B  64×64
  ic07    3,971 B  128×128
  ic08    8,092 B  256×256
  ic09   18,739 B  512×512
  ic10   46,541 B  1024×1024
  ic11    1,044 B  32×32
  ic12    1,959 B  64×64
  ic13    8,092 B  256×256
  ic14   18,739 B  512×512

ICO icon.ico: reserved=0 type=1 count=6
  #0 声明 16×16  planes=1 bpp=32     521 B  PNG=16×16
  #1 声明 32×32  planes=1 bpp=32   1,036 B  PNG=32×32
  #2 声明 48×48  planes=1 bpp=32   1,546 B  PNG=48×48
  #3 声明 64×64  planes=1 bpp=32   1,951 B  PNG=64×64
  #4 声明 128×128  planes=1 bpp=32   3,963 B  PNG=128×128
  #5 声明 256×256  planes=1 bpp=32   8,084 B  PNG=256×256

PNG icon-1024.png: 1024×1024
PNG icon.png: 1024×1024
ALL CHECKS PASSED
```

脚本读四字节类型、大端长度、每段内嵌 PNG 的 IHDR，逐段断言，不是只看文件头。

### 4.2 独立解析（换一个工具再核一遍）

本机**没有 `file` 命令**（`which file` 无输出），所以没有用 `file` 核对，而是用 Pillow 13.0.0（一次性 venv，未写入项目依赖）独立打开两个容器并列出尺寸：

```
ICNS magic=b'icns' declared_len=110717 actual_len=110717 match=True
  icp4…ic14 每段用 PIL 打开 → 16/32/64/128/256/512/1024，与声明一致
ICO  reserved=0 type=1 count=6，每项用 PIL 打开 → 16/32/48/64/128/256，与声明一致
```

两套解析（标准库 + Pillow）结论一致。

### 4.3 16px / 32px 可辨认

从 `icon.ico` 直接解出 16/32/48 px 位图（像素与三端一致，容器字节可能不同），用两个与阈值无关的判据：

| 尺寸 | 眼睛 | 两眼之间的暗缝 | 嘴部形状 | 4-连通分量（覆盖度 ≥0.3） |
|---|---|---|---|---|
| 16px | 列 5–6、9–10（各 2×2） | 列 7–8（2px） | 单块，无列断口 | 3 个 |
| 32px | 列 9–13、18–22 | 列 14–17（4px） | 单块 | 3 个 |
| 48px | — | — | 单块 | 3 个 |

口径（可复现）：`覆盖度 = min(1, ‖像素RGB−底色‖ / ‖脸RGB−底色‖) × alpha`，底色 #2B1D15、脸 #FEF3C7；二值化阈值 0.3，4-连通计分量。

初版报告里的「每列最低覆盖 0.516 / 0.899」已删除：按列取最大值、沿弧线法向采样两种口径会给出不同数字（复审视作 0.81 / ≥1.0），单个数字不可复现，故只保留二值分量数这个无歧义判据。补充说明：16px 弧线在极严格阈值（≥0.5）下会因跨行斜接被 4-连通切成多段，属栅格阶梯；放大图 `assets/16@8x.png` 肉眼可确认弧线连续。

首版参数（眼睛 r=70、嘴巴线宽 46）在 16px 下是 5 个连通分量（弧线碎成 3 段），据此才把眼睛放大到 144、线宽加到 60。

### 4.4 用出货配置真实打包（`desktop/electron-builder.config.cjs`）

出货链路是 `desktop/package.json` 的 `dist:*` 脚本与 CI `working-directory: desktop`；该配置原有 `appId: 'com.minihns.desktop'`、`directories.output: 'release'`，没有 icon 也没有 buildResources 覆盖（于是会回落找 `desktop/build/icon.*`）。本次只加图标接线，`appId` 未动：

```js
directories: { output: 'release', buildResources: '../build' },
mac:   { icon: 'icon.icns', ... },
win:   { icon: 'icon.ico',  ... },
linux: { icon: 'icon.png',  ... },
```

`buildResources` 相对 `desktop/` 解析，`../build` 即仓库根 `build/`。

以下三条都在 `desktop/` 下执行（electron 44.13.0、electron-builder 26.18.0）：

**Linux AppImage → 通过**

```
• loaded configuration  file=.../desktop/electron-builder.config.cjs
• building        target=AppImage arch=x64 file=release/mini-harness-0.1.5-nightly.0-linux-x86_64-unsigned.AppImage
```

`--appimage-extract` 后：

- `usr/share/icons/hicolor/1024x1024/apps/mini-harness-desktop.png`，解码后与 `build/icon.png` 逐像素一致（本地这次容器 sha256 也相同：`1f9c69c0cea5…`）；
- `.DirIcon` 符号链接指向该文件；`.desktop` 的 `Icon=` 同名；
- hicolor 仍只有 1024 一档（单张 png 的既有行为）。

**macOS `--dir --mac` → 图标已落盘，构建在 afterPack 中断（Linux 无 xattr/codesign）**

```
• packaging       platform=darwin arch=x64 appOutDir=release/mac
⨯ spawnSync xattr ENOENT  failedTask=build
```

- 中断点在配置里「未签名时整包 ad-hoc 签」的 `afterPack`（`xattr`/`codesign` 只在 macOS 有），与图标无关；
- 该步骤之前 `.app` 已生成：`release/mac/mini-harness.app/Contents/Resources/icon.icns`，解码后与 `build/icon.icns` 逐像素一致（本地这次容器 sha256 也相同：`ce5168d12117…`，110,717 B）；`Info.plist` 的 `CFBundleIconFile = icon.icns`；
- 完整 dmg/签名仍需 macOS 机器。

**Windows `--dir --win` → 通过（这一版不再需要 wine）**

```
• packaging       platform=win32 arch=x64 appOutDir=release/win-unpacked
• no code signing certificate configured, signing is skipped  path=release/win-unpacked/mini-harness.exe
```

用 `pefile` 解析 `mini-harness.exe` 的资源段：

```
RT_ICON count: 6
  id 1 bytes 521  decoded (16, 16)
  id 2 bytes 1036 decoded (32, 32)
  id 3 bytes 1546 decoded (48, 48)
  id 4 bytes 1951 decoded (64, 64)
  id 5 bytes 3963 decoded (128, 128)
  id 6 bytes 8084 decoded (256, 256)
RT_GROUP_ICON groups: 1
```

六个 `RT_ICON` 的字节数与 `build/icon.ico` 内嵌的六张 PNG 逐项相同（521/1036/1546/1951/3963/8084），且用 `exe.find(payload)` 逐项命中。早期用 electron-builder 25 的 staging 尝试时，这一步报「wine is required」；26 的图标管线不再依赖 wine。

**像素一致 vs 字节一致**

- 本次三条路径的解码像素一致；容器字节不保证一致——同一张 16/32/48/64/256 图在重编码前后分别是 484/521、984/1036、1511/1546、1890/1951、8053/8084 字节，解码后像素相同；
- 因此初版报告写的「逐字节一致」是过度断言，判据改为**解码后逐像素一致**。electron-builder 会把图标交给 app-builder 的图标管线（日志 `outputFormat=icns/ico/set`），在 macOS / CI 上重编码属于预期行为。

## 5. 未验证与风险

1. **真实安装包在 Dock / 资源管理器 / 桌面里的观感**：没有在 macOS Dock、Windows 资源管理器、Linux 桌面看过实际 .app、.exe、AppImage 的图标；**待下次 nightly 构建出安装包后再确认**。
2. **Windows 在真实 Windows 上的显示**：exe 资源段已确认含 6 档 `RT_ICON` + 1 组 `RT_GROUP_ICON`（§4.4），但没在 Windows 上肉眼确认资源管理器/任务栏的渲染；**待下次 nightly 构建确认**。
3. **macOS 系统侧效果**：系统对 .icns 的圆角遮罩、Dock 缩放、Squircle 与 Apple 网格的贴合度都未验证；我们的超椭圆是 n=5 的近似（与理想超椭圆最大偏差 0.56px），与 Apple 自家 mask 可能有亚像素级差异。完整 dmg 与签名/公证需 macOS 机器（本机 `afterPack` 的 ad-hoc 签名因缺 `xattr` 中断，图标在此之前已落盘）。
4. **Linux 只有 1024 一档 hicolor 图标**，小尺寸由桌面环境缩放。
5. 图标在浅色 Dock / 浅色主题下的对比度未做量化（深棕对白底足够，未测）。

## 6. 与约束相关的说明

- **`.gitignore` 的改动是必需的配套，不是顺手改配置**。原因链：
  1. `build/` 在 `.gitignore` 里属于 Python 构建产物段（`pip`/`python -m build` 的默认输出目录），这次图标母版与三端产物按需求也放在 `build/`；
  2. git 的规则是「目录被整体忽略后不再向下递归」，所以只要保留 `build/` 这一条，`!build/icon.svg` 这类反选**不会生效**——产物根本进不了版本库；
  3. 于是把它改成 `build/*`（内容仍全部忽略，Python 构建产物照旧不入库）再加 6 条 `!build/icon*` 白名单，只放行图标母版、1024 PNG、icns、ico、Linux PNG 与生成脚本；
  4. 另一条路是 `git add -f` 强行加，但入库后下一个人 `git add -A` / `git add .` 时这些文件仍在忽略规则下，任何重新生成或删除后都会静默丢失，所以不采用。
  代价是 `build/` 的忽略粒度从「整目录」变成「目录内容」，与原来对 Python 构建产物的效果等价；合并 nightly 后该文件还带着 `desktop/build/`，两处互不影响。
- **`.DS_Store` 是既有问题，不是本 change 引入**：仓库根 `.DS_Store` 在 `main` 上已被跟踪（`git ls-tree main --name-only | grep DS_Store` 有记录，`dd45448` 就在）。本支**不顺手删**——删它会变成与图标无关的全仓库噪声，留给专门的清理 change。
- 根级 `electron-builder.config.cjs` 已删除：全仓库没有调用方（`grep -rn "electron-builder.config"` 只命中 `desktop/` 与 CI），留着会与出货配置混淆。
- 本支为拿到 `desktop/` 把 `integration/nightly-2026-12-18`（`24db8fe`）合并进来：`main@dd45448` 上根本没有 `desktop/`，而出货配置只存在于 nightly 线上。合并无冲突，非 force。
- 没有跑变异测试 / UAT：本次不新增运行时行为，也不改 `src`/`tests`，四道门禁（ruff / mypy / pytest / 覆盖率）不受影响；`build/` 下的 Python 脚本不在门禁扫描范围（AGENTS.md 只扫 `src` 与 `tests`）。
- 未改动 `shell/`、`src/`、OpenSpec 规格；未合并 main、未 force push。

## 7. 复现

```bash
python3 build/build-icons.py                       # 重新生成 5 个产物（需要本机 Chrome）
python3 docs/verification/app-icon/check-icons.py   # 容器与尺寸断言
```

预览图（需要 Chrome；1440 宽页面）：

```bash
chrome --headless=new --window-size=1440,3000 --hide-scrollbars \
  --screenshot=preview-1440.png docs/verification/app-icon/preview.html
```

出货配置真实打包（在 `desktop/` 下，README 同款命令）：

```bash
cd desktop && npm install
npx electron-builder --config electron-builder.config.cjs --linux AppImage --x64 --publish never
npx electron-builder --config electron-builder.config.cjs --dir --win
npx electron-builder --config electron-builder.config.cjs --dir --mac   # macOS 上跑完整；Linux 会停在 afterPack
```

产物核对：

```bash
# Linux：解包 AppImage，比较 hicolor 图标
./release/*.AppImage --appimage-extract && sha256sum squashfs-root/usr/share/icons/hicolor/*/apps/*.png build/icon.png
# macOS：.app 里的 icns
sha256sum release/mac/mini-harness.app/Contents/Resources/icon.icns build/icon.icns
# Windows：exe 资源段里的 RT_ICON（需 pip install pefile）
python -c "import pefile; pe=pefile.PE('release/win-unpacked/mini-harness.exe'); pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_RESOURCE']]); print([(e.id, [(i.id) for i in e.directory.entries]) for e in pe.DIRECTORY_ENTRY_RESOURCE.entries if e.id in (3,14)])"
```

注意 `extraResources: from 'build/runtime'`（`desktop/build/runtime`）需存在，否则打包先报找不到资源；空目录加占位文件即可跑干跑。

## 8. 回滚

单个提交，`git revert <sha>` 即可；`build/` 下产物是派生的，删掉后由 `build/build-icons.py` 重建。
