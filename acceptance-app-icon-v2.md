# 应用图标 v2 独立验收（change/app-icon-v2 @ c25a8cfc）

验收人：测试工程师（独立上下文，不采信开发方脚本与 `report-v2.md` 的结论，仅事后对照）
基线：`1ad74894` = 当前 `origin/integration/nightly-2026-12-18` head
日期：2026-12-18

## 结论

**PASS**（6 项检查全部通过；macOS 整包因 Linux 宿主限制未完成，见「未验证项」）

| # | 检查项 | 结论 |
|---|---|---|
| 1 | diff 范围 / 配置未动 | PASS |
| 2 | 容器与几何 | PASS |
| 3 | 小尺寸可辨识 | PASS（附 1 条观测） |
| 4 | 母版可重现 | PASS |
| 5 | 真实打包（Linux / Windows / macOS 图标） | PASS |
| 6 | 与当前 nightly 的 merge-tree | PASS |

## 1. diff 范围

- `git diff --name-status 1ad74894 c25a8cfc`：21 个文件，全部落在 `build/`（5 件资产 + 新增 `icon-master.py`）、`.gitignore`（+1 行 `!build/icon-master.py`）、`docs/verification/app-icon/`（资产、`check-icons.py`、`preview.html`、截图、`report.md` 加 4 行取代声明、新增 `report-v2.md`）。
- `git diff --name-only 1ad74894 c25a8cfc -- src tests scripts desktop shell pyproject.toml openspec` 输出为空：代码与测试零改动。
- 配置未动：`git rev-parse {1ad74894,c25a8cfc}:desktop/electron-builder.config.cjs` 均为 `75b74b0ba3ca44a282a33f3964d00b514f17ad6a`，blob 完全相同。
- 仓库内无其它位置残留 v1 图标副本（`git ls-files` 只命中 `build/` 与 `docs/verification/app-icon/`）。

## 2. 容器与几何（自写解析器，不调用 `check-icons.py`）

- **icns**：声明长度 83,429 = 实际 83,429；槽位 11 个，`icp4/icp5/icp6/ic07/ic08/ic09/ic10/ic11/ic12/ic13/ic14` 齐全，内嵌 PNG 解码尺寸 16/32/64/128/256/512/1024/32/64/256/512 与槽位声明逐一相符，全部 depth=8 ctype=6；槽位遍历正好走到文件末尾。
- **ico**：`reserved=0 type=1 count=6`，声明尺寸 16/32/48/64/128/256 与解码一致，bpp=32，偏移/长度连续无越界。
- **1024 PNG**：`icon-1024.png` 与 `icon.png` 均 1024×1024、IHDR depth=8 color=6（RGBA8），两者 sha256 相同 `6dd0f9a0…bedd2`。
- **居中**：alpha≥250 包围盒 x[100,923] y[100,923] = 824×824，中心 (511.5,511.5)。
- **底色纯色**：内容区四向取样均为 (43,29,21) = `#2B1D15`，无渐变；五官最亮像素 (254,243,199) = `#FEF3C7`；四角与上/左边距处 alpha=0。
- 五官 bbox 实测 386×360、中心 (511.5,511.5)，与用户已确认的取舍一致，不计缺陷。

## 3. 小尺寸可辨识

从 **容器内嵌**图（`icns icp4`、`icns icp5`、`ico` 16/32/48）计算 4-连通分量（覆盖度 = min(1, ‖RGB−底色‖/‖脸−底色‖) × alpha，阈值 0.3）：

- 16px：3 个分量 `[9, 5, 4]`（两眼 + 一嘴）
- 32px：3 个分量 `[29, 17, 16]`
- 48px：3 个分量 `[65, 38, 34]`

16px 结构肉眼复核（最近邻 ×8）：两眼之间 2px 暗缝清晰（x=7,8 三行全暗），嘴弧两端高、中间低，呈可读的笑弧。

**观测（非缺陷，开发方已在 `preview.html`/`report-v2.md` 披露同口径）**：16px 下右眼下缘 (10,8) 覆盖度 0.43 与嘴右端 (10,9) 0.44 垂直相邻，因此在更严阈值（≥0.5）下嘴会断成 3 段、分量数变 5。按约定的 0.3 阈值与肉眼观感不构成缺陷，但 16px 右侧是这套图标的可辨识度下限，若后续放大五官需重新核这一档。

## 4. 母版可重现

用 `build/icon-master.py` 在干净目录重跑（系统 `python3`，仅标准库）：

- 重生成 `icon.svg` 11,446 B，与入库 `build/icon.svg` **字节一致**（sha256 `37e972d0…5fd79`）。
- 用自己的 Chrome 无头渲染重生成 SVG 到 8 档尺寸，与入库件**逐项字节一致 + 逐像素一致**：`icns` 全 11 槽、`ico` 全 6 项、`icon-1024.png`、`icon.png`（共 19 组比对，无差异）。

## 5. 真实打包（在本机用未改动的 `electron-builder.config.cjs` 实跑）

- **Linux AppImage**（`--linux AppImage --x64`，electron-builder 26.18.0）：解包后 `usr/share/icons/hicolor/1024x1024/apps/mini-harness-desktop.png` sha256 `6dd0f9a0…bedd2` = `build/icon.png`；`.DirIcon` 指向同文件；`.desktop` 的 `Icon=mini-harness-desktop`。
- **Windows `--dir`**：自写 PE 资源解析 `release/win-unpacked/mini-harness.exe`（247,881,216 B）→ `RT_ICON` 6 项（16/32/48/64/128/256，lang 1033）与 `build/icon.ico` 六项**逐字节相同**；`RT_GROUP_ICON` 1 项、成员 6 个，尺寸/字节数/id 与对应 `RT_ICON` 全部匹配。无需 wine 即写出。
- **macOS `--dir`**：`release/mac/mini-harness.app/Contents/Resources/icon.icns` sha256 `92fde1ca…04b51` = `build/icon.icns`；`CFBundleIconFile=icon.icns`、`CFBundleIdentifier=com.minihns.desktop`。构建随后在 `afterPack` 的 `adHocSign` 处因 `spawnSync xattr ENOENT`（Linux 宿主无 xattr/codesign）中断，`.app` 与图标已落盘，dmg/公证未跑。
- 打包日志另有一条与本 change 无关的既有告警：`file source doesn't exist from=desktop/build/runtime`（便携运行时由 `scripts/portable/build.sh` 生成、未入库），只影响产物是否可运行，不影响图标验证结论。

## 6. 合入

- 当前 nightly `origin/integration/nightly-2026-12-18` head = `1ad74894`，正是本次基线，且是 `c25a8cfc` 的祖先 → 可 fast-forward。
- `git merge-tree --write-tree origin/integration/nightly-2026-12-18 c25a8cfc` → `7a1411ab…`，退出码 0、无冲突，且该 tree 与 `c25a8cfc^{tree}` 相同（即合入后 nightly 树 = 本分支树）。
- 对 `main@dd45448` 的 merge-tree 同为 `7a1411ab…`、无冲突（仅信息，本 change 的合入目标是 nightly）。

## 未验证项（不计为通过）

1. **真机观感**：macOS Dock、Windows 资源管理器/任务栏、Linux 桌面里的实际显示，以及 macOS 系统圆角遮罩与 824 内容区的叠加效果——需真机安装，本轮只验证到「图标被正确读取并写进产物」。
2. **macOS 整包**：ad-hoc 签名、`--verify --deep`、dmg、公证、hardenedRuntime 全未跑（Linux 宿主缺 `xattr`/`codesign`）。
3. **Windows 安装器与签名**：只跑 `--dir`，未出 NSIS/portable，签名未验证。
4. **Windows 高 DPI 缩放**：256 槽位齐备，任务栏 150%/200% 的实际取用未在真机确认。
5. **CI 三端 `gates`**：未在本轮独立跑（`src`/`tests` 零改动，四道门禁对本 change 不构成新风险），分支 CI 结论未观测。
6. **Linux 多尺寸**：AppImage 内只有 hicolor 1024 一档，48/64 档由桌面环境自行缩放——属既有打包行为（配置未改），本轮只记录不判定。

## 复现

```bash
git fetch origin refs/heads/change/app-icon-v2:refs/remotes/origin/change/app-icon-v2
git worktree add /tmp/audit-icon-v2 c25a8cfc
# 容器/几何/小尺寸、母版重渲染、PE 资源：本轮自写脚本，等价命令为
python3 build/icon-master.py            # 与入库 icon.svg 比对
cd desktop && npm ci && npx electron-builder --config electron-builder.config.cjs --linux AppImage --x64 --publish never
npx electron-builder --config electron-builder.config.cjs --win --dir
npx electron-builder --config electron-builder.config.cjs --mac --dir
```
