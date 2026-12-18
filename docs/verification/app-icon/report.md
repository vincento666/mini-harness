# 应用图标（app-icon）验证报告

日期：2026-12-18 · 分支：`change/app-icon`（自 `main@dd45448` 切出，未合并、未 force push）
范围：只动 `build/`、`electron-builder.config.cjs`、`docs/verification/app-icon/`；另外为让产物能入库改了 `.gitignore` 的一处规则（理由见 §6）。
未改 `shell/` 组件与内核源码。

## 1. 结论速览

| 项 | 状态 | 证据 |
|---|---|---|
| 母版 + 1024 PNG | PASS | `build/icon.svg`、`build/icon-1024.png`，1024×1024 RGBA |
| `icon.icns` 含 16–1024 | PASS | 11 个槽位全部解出且尺寸相符（§4.1） |
| `icon.ico` 含 16/32/48/64/128/256 | PASS | 6 项声明尺寸与实际 PNG 全部相符（§4.1） |
| `icon.png`（Linux） | PASS | 1024×1024 |
| 三端图标位指向正确文件 | PASS | 干跑日志 `path resolved … outputFormat=icns/ico/set`（§4.4） |
| 16px / 32px 可辨认 | PASS | 16px 两眼间 2px 暗缝、弧线每列覆盖 ≥0.52；32px 每列 ≥0.90（§4.3） |
| electron-builder `--dir` 读取图标 | 部分 | macOS / Linux 通过；Windows 读到 ico 后卡在缺 `wine`（§4.4） |
| 真实安装包在 Dock / 资源管理器 / 桌面的观感、exe 图标嵌入 | **未验证** | 待下次 nightly 构建确认，见 §5 |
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
| `electron-builder.config.cjs` | mac/win/linux 图标位与产物目录 |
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

从 `icon.ico` 直接解出 16/32 px 位图（与三端实际使用的字节一致），按「像素与底色的距离 / 脸与底色的距离」算覆盖度：

| 尺寸 | 眼睛 | 眼睛之间的暗缝 | 嘴巴横跨列 | 每列最低覆盖 | 4-连通分量（阈值 0.3） |
|---|---|---|---|---|---|
| 16px | 列 5–6、9–10（各 2×2） | 列 7–8（2px） | 列 5–10 | 0.516 | 3 个（嘴 8px + 眼 4px + 眼 4px） |
| 32px | 列 9–13、18–22 | 列 14–17（4px） | 列 10–21 | 0.899 | 3 个（嘴 28px + 眼 17px + 眼 17px） |
| 48px | — | — | — | — | 3 个 |

- 16px：嘴巴横跨的每一列都有 ≥0.52 覆盖，**没有列断口**，弧线不断线；严格阈值 0.5 做 4-连通时会因为弧线跨行是斜向相邻而分段（`[4,4,4,1,1]`），这属于栅格阶梯，不是可见断裂，放大图 `assets/16@8x.png` 可直接肉眼确认。
- 32px：三个阈值下都是 3 个连通分量，形状完整。
- 证据图：`icon-sizes.png`（尺寸阶梯 + 深色 Dock 观感）、`preview-1440.png`（含 16/32/48 的 ×8 放大）。

首版参数（眼睛 r=70、嘴巴线宽 46）在 16px 下是 5 个连通分量（弧线碎成 3 段），据此才把眼睛放大到 144、线宽加到 60。

### 4.4 electron-builder 干跑

仓库里**还没有 Electron 主进程**，直接在仓库跑 `electron-builder` 只会报找不到入口。所以干跑用 `/tmp/eb-app` 里的最小 staging app（`package.json` + 3 行 `main.js`，`electron@33.4.11`、`electron-builder@25.1.8`），**配置与图标直接复制自本仓库**，用 `--config electron-builder.config.cjs` 显式加载：

**macOS（`--dir --mac`）→ 通过**

```
• path resolved   path=/tmp/eb-app/build/icon.icns outputFormat=icns
• skipped macOS application code signing  reason=supported only on macOS
dist/mac/mini-harness.app
```

- `Contents/Resources/icon.icns` 与 `build/icon.icns` **逐字节一致**（`cmp` 通过）；
- `Info.plist` 里 `CFBundleIconFile = icon.icns`；
- 应用名变成 `mini-harness.app`，说明配置里的 `productName` 生效（即配置确实被加载，不是回落到默认值）。

**Linux（`--linux AppImage`）→ 通过**

```
• building        target=AppImage arch=x64 file=dist/mini-harness-0.0.0.AppImage
• path resolved   path=/tmp/eb-app/build/icon.png outputFormat=set
```

- 解包后 `usr/share/icons/hicolor/1024x1024/apps/*.png` 与 `build/icon.png` **逐字节一致**，`.DirIcon` 指向它，`.desktop` 里 `Icon=` 同名；
- 注：hicolor 里只有 1024 一档（electron-builder 对单张 png 只生成源尺寸）。桌面环境会自行缩放，未在真实桌面验证。

**Linux（`--linux deb`）→ 环境缺 `ar`，未完成**

日志里能看到映射关系，但打包器在最后一步失败：

```
/tmp/eb-app/build/icon.png=/usr/share/icons/hicolor/1024x1024/apps/minihns-icon-dryrun.png
⨯ Need executable 'ar' to convert dir to deb
```

**Windows（`--dir --win`）→ 图标读到了，exe 生成失败**

```
• path resolved   path=/tmp/eb-app/build/icon.ico outputFormat=ico
• wine version check result  error=exec: "wine": executable file not found in $PATH
⨯ wine is required, please see https://electron.build/multi-platform-build#linux
```

即：ico 被解析并归一化成功，但把图标写进 exe 资源需要 wine，本机没有。**exe 图标嵌入属未验证**。

**`--dir` 与 Linux 图标**：`--linux --dir` 只产出 `linux-unpacked/`，里面没有图标文件（图标只在 AppImage/deb 这类安装产物里），所以 Linux 一侧用 AppImage 取证。

## 5. 未验证与风险

1. **真实安装包在 Dock / 资源管理器 / 桌面里的观感**：没有在 macOS Dock、Windows 资源管理器、Linux 桌面看过实际 .app、.exe、AppImage 的图标；**待下次 nightly 构建出安装包后再确认**。
2. **Windows exe 的图标嵌入**：缺 wine，只验证到「ico 被读取」，exe 资源里的图标**待下次 nightly 构建确认**。
3. **macOS 系统侧效果**：系统对 .icns 的圆角遮罩、Dock 缩放、Squircle 与 Apple 网格的贴合度都未验证；我们的超椭圆是 n=5 的近似（与理想超椭圆最大偏差 0.56px），与 Apple 自家 mask 可能有亚像素级差异。
4. **Linux 只有 1024 一档 hicolor 图标**，小尺寸由桌面环境缩放。
5. **打包入口缺失**：`electron-builder.config.cjs` 目前只钉了图标与产物目录，没有 `files`/入口；等 Electron 主进程落地后需要补。
6. 图标在浅色 Dock / 浅色主题下的对比度未做量化（深棕对白底足够，未测）。

## 6. 与约束相关的说明

- **`.gitignore` 的改动是必需的配套，不是顺手改配置**。原因链：
  1. `build/` 在 `.gitignore` 里属于 Python 构建产物段（`pip`/`python -m build` 的默认输出目录），这次图标母版与三端产物按需求也放在 `build/`；
  2. git 的规则是「目录被整体忽略后不再向下递归」，所以只要保留 `build/` 这一条，`!build/icon.svg` 这类反选**不会生效**——产物根本进不了版本库；
  3. 于是把它改成 `build/*`（内容仍全部忽略，Python 构建产物照旧不入库）再加 6 条 `!build/icon*` 白名单，只放行图标母版、1024 PNG、icns、ico、Linux PNG 与生成脚本；
  4. 另一条路是 `git add -f` 强行加，但入库后下一个人 `git add -A` / `git add .` 时这些文件仍在忽略规则下，任何重新生成或删除后都会静默丢失，所以不采用。
  代价是 `build/` 的忽略粒度从「整目录」变成「目录内容」，与原来对 Python 构建产物的效果等价。
- 没有跑变异测试 / UAT：本次不新增运行时行为，也不改 `src`/`tests`，四道门禁（ruff / mypy / pytest / 覆盖率）不受影响；`build/` 下的 Python 脚本不在门禁扫描范围（AGENTS.md 只扫 `src` 与 `tests`）。
- 未改动 `shell/`、`src/`、OpenSpec 规格；未合并 main、未 force push。

## 7. 复现

```bash
python3 build/build-icons.py                     # 重新生成 5 个产物（需要本机 Chrome）
python3 docs/verification/app-icon/check-icons.py # 容器与尺寸断言
```

预览图（需要 Chrome；1440 宽页面）：

```bash
chrome --headless=new --window-size=1440,3000 --hide-scrollbars \
  --screenshot=preview-1440.png docs/verification/app-icon/preview.html
```

打包干跑：把 `electron-builder.config.cjs` 与 `build/icon.*` 复制进一个带 `main.js` 的最小 Electron 工程，`npx electron-builder --dir --mac --config electron-builder.config.cjs`。

## 8. 回滚

单个提交，`git revert <sha>` 即可；`build/` 下产物是派生的，删掉后由 `build/build-icons.py` 重建。
