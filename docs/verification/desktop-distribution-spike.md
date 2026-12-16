# 桌面分发 spike：dsh 发布形态、三条路线与三端未签名内测包

**日期**：2026-12-16 · **分支**：`change/desktop-distribution`（叠在 `change/portable-bundle` 之上） · **ADR**：[0068](../adr/0068-desktop-distribution-is-electron-shell.md)

标注约定：**【measured】** = 本次实测或一手文件直读；**【inferred】** = 由实测/一手事实推出的结论，未直接验证；**【guess】** = 估计值。

---

## 0. 基线与偏差

- **【measured】** `change/portable-bundle` 在远端存在，head `564edac`：提供 `scripts/portable/{build.sh,build-windows.ps1,start.sh,start.cmd,stop.sh,stop.cmd}` 与 `.github/workflows/portable.yml`，三端产物名 `mini-harness-0.1.0-{linux-x86_64,windows-x86_64,macos-arm64}`。
- **【measured】** 本分支 `change/desktop-distribution` **rebase 到 `564edac` 之上**（后因远端存在旧 spike 头 `edc6547`，用 `-s ours` 合并了一次，未 force push），因此分支包含便携包的全部改动；PR 基准应为 `change/portable-bundle` 或等其合入后的 `main`。
- **【measured】** 上一轮 spike 自带的 35 MB「嵌入式 Python + pip --target」最小运行时**已删除**，改为复用便携包产物；Electron 不再决定运行时布局。
- 工作区首次接手时看不到 `change/portable-bundle`，原因是 `remote.origin.fetch` 只配了 `main`；`git fetch origin 'refs/heads/*:refs/remotes/origin/*'` 后可见。

---

## 1. dsh 的发布形态（一手资料）

仓库 `github.com/deepseek-ai/deepseek-harness`，读于 master `d87fa15ef2c744cab21b4684eb7bd3d882c36a39`（2026-12-16）。

| 问题 | 事实 | 来源 |
|---|---|---|
| 是不是 Electron | **是**。`apps/desktop/package.json`：`@deepseek-ai/dsh-desktop`，`electron ^44.11.5`、`electron-builder ^26.17.0`、`electron-updater ^6.8.9`；`electronFuses.runAsNode: true` 让 Electron 二进制能当 Node 跑宿主 | 【measured】[apps/desktop/package.json](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/apps/desktop/package.json) |
| 是不是 Tauri | **不是**。仓库里没有 Tauri 依赖或 `tauri.conf`；npm 上的 `dsh-desktop-app`（Tauri 2 封装）是第三方社区包，不是官方产物 | 【measured】同上；社区包见 [npm dsh-desktop-app](https://www.npmjs.com/package/dsh-desktop-app)【inferred：非官方】 |
| GitHub Releases 出什么 | **不出二进制**。`dsh-v0.2.0-rc.2` 与 `dsh-v0.3.0-alpha.1` 两个 release 的 `assets` 都是空数组，只有 tarball / zipball 源码包 | 【measured】GitHub API `/repos/deepseek-ai/deepseek-harness/releases/tags/dsh-v0.2.0-rc.2`、`/releases` |
| 二进制从哪来 | 官方 CDN `download.deepseek.com`。装好的 0.2.0-rc.2 Windows 产物里 `app-update.yml` 指向 `https://download.deepseek.com/dsh-desk/feeds/win-x64/`，channel `nightly`，`appId com.deepseek.dsh` | 【measured】[DSH逆向分析报告.md](../dsh-reference/DSH逆向分析报告.md) §更新；公开媒体直链形如 `download.deepseek.com/dsh-desk/bin/win-x64/...exe`【inferred：二手】 |
| Windows 格式 | **只有 NSIS**。`win.target: ['nsis']`，`oneClick: false`、`perMachine: false`、`allowElevation: false`、`allowToChangeInstallationDirectory: false`、`differentialPackage: true`；**没有 MSI，也没有 portable zip** | 【measured】[electron-builder-config.mjs](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/apps/desktop/scripts/electron-builder-config.mjs) |
| macOS 格式 | **dmg + zip**（有签名时两个都出，未签名只出 dmg）；`hardenedRuntime: true` + entitlements，`@electron/notarize 2.5.0` 做公证 | 【measured】同上 |
| Linux 格式 | **AppImage**（`linux.target: ['AppImage']`）；打包目标表里也有 `linux-x64` | 【measured】配置文件；官方发布渠道是否含 Linux【inferred】 |
| 有没有自动更新 | **有**。`publish: [{ provider: 'generic', url, channel }]`；发布流有 stable / develop / nightly 三通道 + 0–100 灰度 + 官网固定安装包上传；上传走腾讯 COS | 【measured】config + [desktop-publish.yml](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/.github/workflows/desktop-publish.yml)、[desktop-rollout.yml](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/.github/workflows/desktop-rollout.yml) |
| 签名 | Windows：证书文件环境变量 `DSH_DESKTOP_WINDOWS_CER_FILE`、NSIS bootstrap 签名、签名缓存；macOS：Developer ID + 公证凭据；未签名是显式分支（`*:unsigned`） | 【measured】package.json scripts + config |
| 版本策略 | 产品版本来自 `apps/desktop/package.json`；另有独立 build version，并嵌 `dshBuildCommit`；产物名 `deepseek-harness-${version}-${os}-${arch}${suffix}.${ext}` | 【measured】同上 |

**找不到的**：官方仓库没有 GitHub Releases 二进制；`dsharness.app`、`dshdesktop.com`、`harness-deepseek.org` 等站点的版本号与官方 release 对不上，**按非官方镜像处理，未采信**。

---

## 2. mini-harness 现状（分发相关）

**【measured】**

- 两个进程：`minihns host --http --host 127.0.0.1 --port 19410 --static-dir <ui> --workspace <ws>` 是数据面（`/health`、`/sessions`、SSE），`minihns web --host 127.0.0.1 --port 19420 --upstream http://127.0.0.1:19410 --static-dir <ui>` 是浏览器唯一入口（ADR-0061），`/api/*` 反代时把用户 Bearer 换服务令牌。
- 两个令牌走环境变量（`MINIHNS_WEB_TOKEN` / `MINIHNS_HOST_TOKEN`，≥32 字符）；静态面免 Bearer，`/api` 无令牌 401。
- 便携包（`change/portable-bundle`）的运行时布局：
  - Unix：`bin/python3.X` + `lib/pythonX.Y/site-packages` + `ui/` + `start.sh` / `stop.sh`；`config/`、`run/`、`data/` 在包根。
  - Windows：`runtime/python.exe` + `runtime/Lib/site-packages` + `ui/` + `start.cmd` / `stop.cmd`。
  - `start.*` 负责：生成令牌（0600）、只绑 loopback、写 pidfile、轮询 `/api/health` 到 200；`stop.*` 按 pidfile 停止且幂等。
- 本地实测便携包：**压缩 13 MB、解压 46 MB、1458 个文件**【measured】。

**结论**：桌面层只剩三件事——把便携包从只读 `resources/` 安装到可写 userData、调 `start.*`、开窗口；内核与启停脚本都不重写。

---

## 3. 三条路线的代价

| 维度 | Electron 壳（已选） | Tauri 2 壳 | 维持解压即用 |
|---|---|---|---|
| 与现有形态的距离 | 最近：复用便携包与启停脚本，内核/协议零改动 | 需 Rust 工具链 + sidecar + 每平台 WebView | 零改动 |
| 三端一致性 | 同一 Chromium，行为一致 | Windows WebView2 / macOS WKWebView / Linux WebKitGTK 三套【inferred】 | 浏览器自己决定 |
| 产物体积 | Linux AppImage **144,316,671 B（137.6 MiB）**【measured】，其中便携运行时解压 46 MB；Windows/macOS 待 CI | **guess** 15–30 MB | 13–35 MB |
| 安装/系统集成 | NSIS / dmg / AppImage 全套现成 | 有官方 bundler，Linux 更依赖发行版 | 无安装、无菜单项、无文件关联 |
| 自动更新 | electron-updater `generic` provider + blockmap 差量（与 dsh 同款） | tauri-plugin-updater，自写 feed | 手动覆盖 |
| CI 成本 | 三端各一台 runner；Linux 交叉打 NSIS 不行（wine）【measured】 | Rust 交叉矩阵 | 只需现有压缩包 |
| 主要风险 | 包体大、未签名分发被 SmartScreen / Gatekeeper 拦 | 换栈成本、Linux WebView 依赖、与 dsh 分叉 | 用户摩擦最大 |

---

## 4. 路线与各平台目标格式（已定）

```
Electron 44（electron-builder）
├─ Windows x64 : NSIS 安装器（per-user、非一键、可改目录、不申请管理员）  ← 唯一安装器形态
│                portable zip：deferred（与自动更新互斥，产物与测试面翻倍；dsh 也不出）
│                MSI：不做
├─ macOS arm64 : dmg（分发）+ zip（更新载荷）；identity: "-" 做 ad-hoc 签名，notarize: false
└─ Linux x64   : AppImage
```

- **Windows**：`oneClick: false`、`perMachine: false`，装到 `%LOCALAPPDATA%`，卸载走系统标准项。
- **macOS**：`identity: null` 会让 arm64 二进制无法执行，所以用 **ad-hoc**（`identity: "-"`）——不查找证书、不公证，但仍不是「已签名分发」；Gatekeeper 首次打开需要右键 → 打开，或 `xattr -d com.apple.quarantine`。
- **Linux**：AppImage 单文件；因为它是只读挂载，壳必须先把运行时复制到 userData（本实现如此）。
- **签名/公证/自动更新**：全部后置，见 ADR-0068「当前阶段：未签名内测」。

---

## 5. 自动更新怎么做、前置是什么（未实施）

**机制**：主进程装 `electron-updater`，`publish` 配 `generic` provider 指向静态目录；构建生成 `latest.yml` / `latest-mac.yml` + `.blockmap`，客户端比对、差量下载、校验后重启安装。

| 前置 | 具体要什么 | 谁提供 | 现状 |
|---|---|---|---|
| 更新源 | 可匿名 GET 的静态目录：安装包 + `latest*.yml` + `*.blockmap`。公开仓库的 GitHub Releases 免费；也可对象存储 + CDN | 仓库/云账号 | 未做 |
| 版本号策略 | 产品版本 semver + 独立 build version；三通道 stable/develop/nightly；灰度比例 | 工程约定 | 未做 |
| Windows 签名 | 代码签名证书或云签名服务；`publisherName` 与 updater 校验一致 | **付费/账号** | 缺 |
| macOS 签名 + 公证 | Apple Developer Program + Developer ID Application 证书 + notarytool 凭据 | **付费/账号** | 缺 |
| CI | 三端 runner（本 change 已搭好未签名版） | GitHub Actions | 部分 |
| 客户端 UX | 启动检查、菜单「检查更新」、进度、失败回退 | 工程 | 未做 |

**需要掏钱或账号的卡点**：① Apple Developer Program 年费 + 公证凭据（**inferred**：$99/年）；② Windows 代码签名证书或云签名服务（**inferred**：OV 约 $200–400/年，需硬件令牌/HSM）；③ 更新源托管（公开仓库免费，私有要 token 或对象存储）；④ macOS runner 计费倍率高（**inferred**）。

---

## 6. 本 change 做成了什么

### 6.1 结构

```
desktop/
  package.json              electron ^44.11.5 / electron-builder ^26.17.0
  electron-builder.yml      win nsis；mac dmg+zip（identity "-", notarize false）；linux AppImage；extraResources=runtime
  src/main.mjs              安装运行时 → start.* → 开窗口；`--smoke` 走同一路径不建窗口
  src/runtime.mjs           userData 分版本安装（临时目录 + 标记 + 原子改名）、令牌读取、脚本路径
  src/supervisor.mjs        调 start/stop 脚本、等首页与 /api/health、失败带日志尾部
  src/preload.cjs           令牌写入 localStorage["minihns.web.token"]
  test/*.test.mjs           node:test；集成判据在缺 MINIHNS_SPIKE_ROOT 时跳过
.github/workflows/desktop-package.yml
                            三端：构建便携包 → 套 Electron → 打各自安装包 → `--smoke` 冒烟 → 上传 artifact
```

### 6.2 冒烟口径（三端一致）

`安装/解包 → 启动 → 首页 200 → /api/health 200 → 停止 → 退出码 0`。

- Linux：解包 AppImage（`--appimage-extract`）→ `xvfb-run AppRun --smoke`。
- macOS：挂载 dmg → 拷 `.app` 到临时目录 → `Contents/MacOS/mini-harness --smoke`。
- Windows：静默安装 NSIS（`/S`）→ 运行已安装的 `mini-harness.exe --smoke`。

### 6.3 实测结果

| 判据 | 结果 |
|---|---|
| 壳单测（14 条：状态码收敛、超时细节、脚本平台分派、退出码与日志尾部、安装幂等、令牌读取、start→stop 顺序） | **13 通过 + 1 跳过（集成）**【measured】`npm test` |
| 用真实便携包跑集成：start 脚本 → 首页 200、`/api/health` 200、`/api/sessions` 无令牌 401 / 带令牌 200 → stop → 端口关闭 | **通过**【measured】，耗时 3.3 s |
| 本地构建便携包（Linux，系统 Python 3.13） | **通过**：压缩 13 MB / 解压 46 MB / 1458 文件 |
| 本地打 Linux AppImage | **通过**：144,316,671 B；解包后 `resources/runtime` 齐全 |
| 解包 AppImage 后直接跑其内置 `start.sh`：首页 200、health 200、stop 后端口关闭 | **通过**【measured】 |
| Linux AppImage 的 `AppRun --smoke`（Electron 主进程） | **未实测**：本机无 Xvfb / GTK（CI 里用 `xvfb-run` 跑） |
| Windows NSIS 安装 → `--smoke` | **待 CI**（Linux 交叉打 NSIS 会走到 wine，本机无 wine） |
| macOS dmg → `--smoke` | **待 CI** |

### 6.4 已知缺口

1. **无图标**：electron-builder 日志 `default Electron icon is used`；正式分发前补 `.ico` / `.icns`。
2. **首次启动无模型配置**：宿主默认 `mock` provider 且 mock 要 `--fixture`；窗口能开，新建会话预计报错【inferred：本次只验证到 `/api/sessions`】。
3. **未签名**：Windows SmartScreen、macOS Gatekeeper 都会拦（内测预期）。
4. **未进 OpenSpec change**：落地要另开 change（propose → 对齐复核 → 人审 → apply）。
5. **Windows/macOS 产物体积**：待 CI annotation 回报。

---

## 7. Draft PR 素材

**标题**：`feat(desktop): 三端未签名内测包（Electron 壳复用便携运行时）`

**基准**：`change/portable-bundle`（本分支叠在 `564edac` 上）。

**目标**：Windows NSIS / macOS arm64 dmg+zip / Linux AppImage 三端未签名产物 + `--smoke` 冒烟；ADR-0068 转 accepted。

**非目标**：签名与公证、自动更新、Windows portable zip、MSI、图标/托盘/深链、会话配置入口。

**可执行证据**：§6.3；复跑命令：

```bash
cd shell && npm ci && npm run build
PYTHON=/usr/bin/python3.13 OUT_DIR=/tmp/portable-dist ./scripts/portable/build.sh
rm -rf desktop/build && mkdir -p desktop/build
tar -xzf /tmp/portable-dist/*.tar.gz -C desktop/build && mv desktop/build/mini-harness-* desktop/build/runtime
cd desktop && npm ci && npm test
MINIHNS_SPIKE_ROOT=$(ls -d /tmp/portable-run/*/) node --test test/packaged-runtime.test.mjs
npx electron-builder --linux AppImage --x64 --publish never
```

**风险与回滚**：只在 `change/desktop-distribution`；不合并即回到现状；`desktop/` 与 `src/`、`shell/` 无 import 关系。

**不合并原因**：CI 三端结果待跑完、未签名、未进 OpenSpec change、窗口交互未做 UAT。

---

## 8. 传送门（待裁决）

1. 内测包发给谁、怎么发（Actions artifact / 共享盘 / 对象存储）？
2. 何时启动签名与公证（Apple 账号、Windows 证书由谁出）？
3. 自动更新首发源：公开仓库 GitHub Releases 还是对象存储 + CDN？
4. Windows 是否需要 portable zip（若需要，则该形态关闭自动更新）？

**Sources**（dsh 一手资料，读于 2026-12-16，commit `d87fa15ef2c744cab21b4684eb7bd3d882c36a39`）：

- [apps/desktop/package.json](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/apps/desktop/package.json)
- [apps/desktop/scripts/electron-builder-config.mjs](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/apps/desktop/scripts/electron-builder-config.mjs)
- [apps/desktop/scripts/package-target.ts](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/apps/desktop/scripts/package-target.ts)
- [.github/workflows/desktop-publish.yml](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/.github/workflows/desktop-publish.yml)
- GitHub API `/repos/deepseek-ai/deepseek-harness/releases/tags/dsh-v0.2.0-rc.2`（assets 为空）
- 本仓库：[DSH逆向分析报告.md](../dsh-reference/DSH逆向分析报告.md)
