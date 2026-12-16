# 桌面分发 spike：dsh 发布形态、三条路线与 Electron 最小链路

**日期**：2026-12-16 · **分支**：`change/desktop-distribution` · **ADR**：[0068](../adr/0068-desktop-distribution-is-electron-shell.md)

标注约定：**【measured】** = 本次实测或一手文件直读；**【inferred】** = 由实测/一手事实推出的结论，未直接验证；**【guess】** = 估计值。

---

## 0. 与任务前提的偏差（先说清楚）

任务里说「`change/portable-bundle` 三端产物全绿、已有 `start.sh`/`stop.sh` 与 health 检查」。**本工作区没有这条线**：

- `git branch -a`（含 `git fetch --all` 后）只有 `main` 与 `trae/agent-1d99b2ac37aeafc1`，没有 `change/portable-bundle`；远端的 `origin` 只有 `main`。
- 仓库里没有任何打包脚本（无 `start.sh` / `stop.sh`、无 PyInstaller / 便携压缩包产物），`pyproject.toml` 也只有一张 `minihns` 控制台入口。
- 因此本 spike **从源码状态出发**自带一条最小运行时（嵌入式 Python + `pip install --target`），不依赖那条不存在的产物线。若 `portable-bundle` 的产物在别的 sandbox 里，本 spike 的 `desktop/` 目录可以直接吃它的 `minihns` 可执行文件（`MINIHNS_RUNTIME` 覆盖），不需要改代码。

**【measured】** 当前基线：`main` = `dd45448 docs(openspec): 归档已结束会话自动恢复变更`，工作区干净。

---

## 1. dsh 的发布形态（一手资料）

仓库 `github.com/deepseek-ai/deepseek-harness`，读于 master `d87fa15ef2c744cab21b4684eb7bd3d882c36a39`（2026-12-16）。

| 问题 | 事实 | 来源 |
|---|---|---|
| 是不是 Electron | **是**。`apps/desktop/package.json`：`@deepseek-ai/dsh-desktop`，`electron ^44.11.5`、`electron-builder ^26.17.0`、`electron-updater ^6.8.9`；`electronFuses.runAsNode: true` 让 Electron 二进制能当 Node 跑宿主 | 【measured】[apps/desktop/package.json](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/apps/desktop/package.json) |
| 是不是 Tauri | **不是**。仓库里没有 Tauri 依赖或 `tauri.conf`；npm 上的 `dsh-desktop-app`（Tauri 2 封装）是第三方社区包，不是官方产物 | 【measured】同上；社区包见 [npm dsh-desktop-app](https://www.npmjs.com/package/dsh-desktop-app)【inferred：非官方】 |
| GitHub Releases 出什么 | **不出二进制**。`dsh-v0.2.0-rc.2` 与 `dsh-v0.3.0-alpha.1` 两个 release 的 `assets` 都是空数组，只有 tarball / zipball 源码包 | 【measured】GitHub API `/repos/deepseek-ai/deepseek-harness/releases/tags/dsh-v0.2.0-rc.2`、`/releases`（2026-12-16） |
| 二进制从哪来 | 官方 CDN `download.deepseek.com`。装好的 0.2.0-rc.2 Windows 产物里 `app-update.yml` 指向 `https://download.deepseek.com/dsh-desk/feeds/win-x64/`，channel `nightly`，`appId com.deepseek.dsh` | 【measured】本仓库逆向报告 [DSH逆向分析报告.md](../dsh-reference/DSH逆向分析报告.md) §更新；公开媒体给出的直链形如 `download.deepseek.com/dsh-desk/bin/win-x64/...exe`【inferred：二手】 |
| Windows 格式 | **只有 NSIS**。`win.target: ['nsis']`，且 `oneClick: false`、`perMachine: false`、`allowElevation: false`、`allowToChangeInstallationDirectory: false`、`differentialPackage: true`；**没有 MSI，也没有 portable zip** | 【measured】[electron-builder-config.mjs](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/apps/desktop/scripts/electron-builder-config.mjs) |
| macOS 格式 | **dmg + zip**（有签名时两个都出，未签名只出 dmg）；`hardenedRuntime: true` + entitlements，`@electron/notarize 2.5.0` 做公证，还有 dmg 产物签名回验脚本 | 【measured】同上 |
| Linux 格式 | **AppImage**（`linux.target: ['AppImage']`）；打包目标表里也有 `linux-x64`。官方发布渠道是否包含 Linux 未在一手发布页核实 | 【measured】配置文件；发布渠道【inferred】 |
| 有没有自动更新 | **有**。`publish: [{ provider: 'generic', url, channel }]`；发布工作流有 stable / develop / nightly 三个通道 + 0–100 灰度比例 + 官网固定安装包上传；上传走腾讯 COS SDK | 【measured】config + [desktop-publish.yml](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/.github/workflows/desktop-publish.yml)、[desktop-rollout.yml](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/.github/workflows/desktop-rollout.yml) |
| 签名要求 | Windows：证书文件环境变量 `DSH_DESKTOP_WINDOWS_CER_FILE`、NSIS bootstrap 签名、签名缓存、`forceCodeSigning: !unsigned`；macOS：Developer ID + 公证凭据 + `verify:mac-signature`。未签名构建是**显式分支**（`package:*:unsigned`、产物名带后缀） | 【measured】package.json scripts + config |
| 版本策略 | 产品版本来自 `apps/desktop/package.json`；另有独立的 build version（`DESKTOP_BUILD_VERSION_ENV`），并嵌 `dshBuildCommit` / `dshBuildDirty`；产物名 `deepseek-harness-${version}-${os}-${arch}${suffix}.${ext}` | 【measured】同上 |

**找不到的**：官方仓库没有公开「Windows 安装器是 NSIS 的哪一种子类型（assisted vs one-click）」之外的安装器文档，也没有 GitHub Releases 的二进制；`dsharness.app`、`dshdesktop.com`、`harness-deepseek.org` 等站点给出的版本号（如 0.2.17）与官方 release 对不上，**按非官方镜像处理，不引为事实**。

---

## 2. mini-harness 现状（分发相关）

**【measured】**

- 两个进程：`minihns host --http --host 127.0.0.1 --port 19410 --static-dir <ui> --workspace <ws>` 是数据面（`/health`、`/sessions`、SSE），`minihns web --host 127.0.0.1 --port 19420 --upstream http://127.0.0.1:19410 --static-dir <ui>` 是浏览器唯一入口（ADR-0061），`/api/*` 反代时把用户 Bearer 换服务令牌。
- 两个令牌都走环境变量（`MINIHNS_WEB_TOKEN` / `MINIHNS_HOST_TOKEN`，≥32 字符），静态面免 Bearer，`/api` 无令牌 401。
- 壳是纯静态产物（`shell/dist`，Vite 构建），只认同源相对 `/api`，令牌存 `localStorage["minihns.web.token"]`。
- 没有安装器、没有自动更新、没有启动器；`python -m mini_harness.cli.main` 与 `minihns` 等价。

**这意味着**：桌面层不需要把内核编进 GUI，只需要「起两个子进程 + 等 health + 开窗口 + 注入令牌」。本 spike 的壳代码共 3 个文件约 250 行。

---

## 3. 三条路线的代价

| 维度 | Electron 壳（推荐） | Tauri 2 壳 | 维持解压即用（只补安装器） |
|---|---|---|---|
| 与现有形态的距离 | 最近：窗口 + `spawn` 两个 Python 进程，内核/协议零改动 | 需要 Rust 工具链 + sidecar 机制 + 每平台 WebView | 零改动 |
| 三端一致性 | 同一 Chromium，行为一致 | Windows WebView2 / macOS WKWebView / Linux WebKitGTK 三套；Linux 依赖发行版 WebKitGTK 版本【inferred】 | 浏览器自己决定 |
| 产物体积 | 大：Electron 44 运行时 + 约 35 MB Python 运行时。本 spike 未装运行时即 285–370 MB 解包【measured】，装完预计 320–400 MB；压缩后 **guess** 110–150 MB | 小，**guess** 15–30 MB（WebView 用系统的） | 最小（现有压缩包 14–35 MB） |
| 安装/系统集成 | NSIS / dmg / AppImage 全套现成；托盘、深链、协议注册有生态 | 有官方 bundler，但 Linux 分发形态更依赖发行版 | 无安装、无菜单项、无文件关联 |
| 自动更新 | electron-updater：`generic` provider + blockmap 差量，dsh 已验证同款 | tauri-plugin-updater，需要自己写签名与 feed | 手动下载覆盖 |
| CI 成本 | Windows/macOS 各一台 runner；Linux 上交叉打 NSIS 不行（见 §5）【measured】 | 需 Rust 交叉编译矩阵 | 只需现有三端压缩包 |
| 主要风险 | 包体大、签名卡点（与 Tauri 相同） | 换栈成本、Linux WebView 依赖、与 dsh 分叉 | 用户摩擦：Gatekeeper / SmartScreen / 手动解压 |

**结论**：Electron 壳是唯一能「复用现有静态壳 + 不改内核 + 与 dsh 同形」的路线；Tauri 的体积收益抵不过三套 WebView 与 Rust 工具链的维护成本；解压即用保留为内网/CI 旁路，不作为 App 主形态。

---

## 4. 推荐路线与各平台目标格式

```
Electron 44（electron-builder 26）
├─ Windows x64 : NSIS 安装器（per-user、非一键、可改目录、不申请管理员）  ← 唯一安装器形态
│                portable zip：deferred（与自动更新互斥，产物与测试面翻倍；dsh 也不出）
│                MSI：不做（dsh 不用，WiX 是另一套工具链）
├─ macOS arm64 : dmg（分发）+ zip（electron-updater 载荷）；x64 按需
│                公证（notarization）：对外分发前必须做，见 §6 卡点
└─ Linux x64   : AppImage（与 dsh 同形）；deb：deferred（要维护依赖与 postinst）
```

理由：

- **Windows 只出 NSIS**：per-user 安装不需要管理员权限，装到 `%LOCALAPPDATA%`，卸载走系统标准项；`oneClick: false` 让用户能看见安装路径。portable zip 一旦要自动更新就必须写安装目录，二者只能选一个，先不做。
- **macOS 出 dmg + zip**：dmg 给人装，zip 给 updater（electron-updater 的 mac 载荷是 zip）。arm64 先行，x64 只在有人要时加。
- **Linux 出 AppImage**：单文件、免安装、与 dsh 一致；AppImage 的自动更新依赖 `latest-linux.yml` + blockmap，先手动更新。
- **签名先不做**：本 spike 产物名固定带 `-unsigned`，`publish: null`；签名与更新是下一步，不能和「能不能打包」混在一个变更里。

---

## 5. 自动更新怎么做、前置是什么

**机制（与 dsh 同款）**：主进程装 `electron-updater`，`publish` 配 `generic` provider 指向一个静态目录；构建时 electron-builder 生成 `latest.yml`（Windows）/ `latest-mac.yml`（macOS）+ `.blockmap`，客户端拉 yml 比对版本、按 blockmap 差量下载、校验后重启安装。

**前置清单**：

| 前置 | 具体要什么 | 谁提供 | 现状 |
|---|---|---|---|
| 更新源 | 一个可匿名 GET 的静态目录：安装包 + `latest*.yml` + `*.blockmap`。GitHub Releases（公开仓库）免费；对象存储 + CDN 也可 | 仓库/云账号 | 未做 |
| 版本号策略 | 产品版本 semver；每次构建可带独立 build version（dsh 的形状）；三通道 `stable` / `develop` / `nightly`；灰度按比例 | 工程约定 | 未做，建议照 dsh |
| Windows 签名 | 代码签名证书或云签名服务；`publisherName` 要与 updater 校验一致 | **付费/账号** | 缺 |
| macOS 签名 + 公证 | Apple Developer Program + Developer ID Application 证书 + notarytool 凭据（Apple ID 专用密码或 App Store Connect API Key） | **付费/账号** | 缺 |
| CI | Windows 打 NSIS、macOS 打 dmg + 公证、Linux 打 AppImage；三端各自 runner | GitHub Actions | Windows 工作流已写好，未跑 |
| 客户端 UX | 启动检查 + 菜单「检查更新」+ 下载进度 + 失败回退（不自动重启丢会话） | 工程 | 未做 |

**需要用户掏钱或提供账号的卡点（单独列）**：

1. **Apple Developer Program 年费 + 公证凭据**（**inferred**：$99/年）。没有它：dmg 只能在「右键打开 / `xattr -d com.apple.quarantine`」下用，正式分发会被 Gatekeeper 拦。
2. **Windows 代码签名证书或云签名服务**（**inferred**：OV 证书约 $200–400/年，且 2023 后要求硬件令牌/HSM；Azure Trusted Signing 之类的订阅制需组织资质）。没有它：SmartScreen 警告、updater 的发布者校验不能开、企业环境可能直接拦。
3. **更新源托管**：公开仓库的 GitHub Releases 免费；私有仓库要么给 updater 塞 token（有泄露面），要么买对象存储/CDN。**inferred**：对象存储月费按流量计，量小可忽略。
4. **macOS runner**：公证必须在 macOS 上做；GitHub 托管 macOS runner 的计费倍率更高（**inferred**，未核价）。
5. 可选：代码签名时间戳服务、GPG（Linux AppImage 不强制）。

---

## 6. Spike：Electron 壳加载本地 web 服务 + Windows 打包链路

### 6.1 做了什么

```
desktop/
  package.json              electron ^44.11.5 / electron-builder ^26.17.0（lock 内实际 44.13.0 / 26.18.0）
  electron-builder.yml      win: nsis；linux: AppImage；extraResources = build/runtime + build/ui；publish: null
  src/main.mjs              起服务 → 开窗口 → 退出时收子进程
  src/supervisor.mjs        挑端口、拼命令行、令牌注入环境、health 轮询、整棵进程树回收
  src/paths.mjs             运行时与 UI 目录解析（安装包 vs 开发期）
  src/preload.cjs           把一次性令牌写进 localStorage["minihns.web.token"]
  test/*.test.mjs           node:test；集成判据在缺 MINIHNS_SPIKE_RUNTIME 时跳过
.github/workflows/desktop-package.yml   windows-latest 上：壳构建 → 嵌入式 Python → pip --target → NSIS → sha256 → artifact
```

### 6.2 实测结果

| 判据 | 结果 |
|---|---|
| 单测（13 条：令牌、命令行形状、就绪按状态码收敛、超时带最后状态码、失败收子进程、路径解析） | **13/13 通过**【measured】`node --test test/*.test.mjs` |
| 集成：真实 Python 运行时起 `host` + `web`，`/health` 200、`/` 200、`/api/sessions` 无令牌 401 / 带令牌 200 | **通过**【measured】`MINIHNS_SPIKE_RUNTIME=... node --test test/packaged-runtime.test.mjs`，耗时 1.8–2.7 s |
| 运行时准备方式（`pip install --target` 装内核 + 依赖，35 MB）能启动服务 | **通过**【measured】 |
| electron-builder 配置可解析、能产出 Linux 解包产物（285 MB，含 `resources/ui`） | **通过**【measured】`electron-builder --linux dir` |
| 能产出 Windows 解包产物（370 MB，`win-unpacked`） | **通过**【measured】 |
| Linux 上交叉打 Windows NSIS | **失败：`wine process failed ENOENT`**（electron-builder 走到 wine，本机无 wine，也无 root 装）【measured】；失败留下的 189,862 B `.exe` 是半成品，不得当产物 |
| CI 工作流能否打出安装包 | **未验证**。本 sandbox 无远端 runner，`windows-latest` 任务没有实际跑过【inferred：按 electron-builder 官方支持，Windows 本机构建不需要 wine】 |
| Electron 窗口能否真正显示页面 | **未验证**。本机无 `libgtk-3` / `libnss3`、无 Xvfb、无 root，Electron 起不来【measured】；窗口层代码只有 `BrowserWindow` + `loadURL` |

### 6.3 已知缺口（写清楚，不当成完成）

1. **CI 未实跑**：`desktop-package.yml` 是「待跑」状态，第一次在 `windows-latest` 上的结果才是这条链路的验收。
2. **窗口未实测**：服务半段已实测，窗口半段只有静态阅读。
3. **没有图标**：electron-builder 日志明确 `default Electron icon is used`；正式分发要补 `.ico` / `.icns`。
4. **首次启动无模型配置**：宿主默认 `mock` provider 且 mock 要 `--fixture`，桌面壳目前不传 provider；窗口能开，但新建会话预计会报错【inferred：本次只验证到 `/api/sessions`，未发起会话】。配置入口（`mini.config.toml` / 环境变量 / 设置页）是独立一步。
5. **令牌持久化**：每次启动随机新令牌，写进 localStorage；旧令牌随进程失效，符合「令牌不落盘」但会让多窗口/刷新语义需要复核。
6. **未进 OpenSpec change**：本 spike 只是可行性验证，按仓库流程，落地要另开 change（propose → 对齐复核 → 人审 → apply）。

---

## 7. Draft PR 素材

**标题**：`spike(desktop): Electron 壳加载本地 web 服务 + Windows NSIS 打包链路（ADR-0068）`

**目标**：验证「Electron 壳 + 嵌入式 Python 运行时 + 静态壳」在 Windows 出安装器的链路是否成立，并给出分发路线的 ADR。

**非目标**：不做签名/公证；不做自动更新；不做 macOS/Linux 安装包；不改 `src/` 内核与 host 协议；不合并 `main`。

**改动**：`desktop/`（壳与测试）、`.github/workflows/desktop-package.yml`、`docs/adr/0068-*`、本文件、`.gitignore` 三行。

**可执行证据**：§6.2 的命令与结果；复跑命令：

```bash
cd shell && npm ci && npm run build
cd ../desktop && npm ci && npm test
cd .. && pip install --target /tmp/sp-target --index-url https://pypi.org/simple .
cd desktop && PYTHONPATH=/tmp/sp-target MINIHNS_SPIKE_RUNTIME=/usr/bin/python3 \
  MINIHNS_SPIKE_PREFIX="-m mini_harness.cli.main" MINIHNS_SPIKE_UI=$PWD/../shell/dist \
  node --test test/packaged-runtime.test.mjs
```

**风险与回滚**：只在 `change/desktop-distribution` 分支；不合并即回到现状；`desktop/` 与现有 `src/`、`shell/` 无 import 关系。

**不合并原因**：CI 未实跑、窗口未实测、未签名、未进 OpenSpec change、无人裁 ADR。

---

## 8. 待人裁的问题

1. Electron 壳是否作为正式方向立项（ADR-0068 转 accepted）？
2. 是否接受先发**未签名**安装包给内部/试运行用户（Windows 会有 SmartScreen，macOS 需要手动绕过 Gatekeeper）？
3. 是否申请 Apple Developer Program 与 Windows 代码签名（费用与账号由谁出）？
4. 自动更新首发用 GitHub Releases（公开仓库）还是对象存储 + CDN？
5. Windows 是否需要 portable zip（若需要，则自动更新在 portable 形态上关闭）？

**Sources**（dsh 一手资料，均读于 2026-12-16，commit `d87fa15ef2c744cab21b4684eb7bd3d882c36a39`）：

- [apps/desktop/package.json](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/apps/desktop/package.json)
- [apps/desktop/scripts/electron-builder-config.mjs](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/apps/desktop/scripts/electron-builder-config.mjs)
- [apps/desktop/scripts/package-target.ts](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/apps/desktop/scripts/package-target.ts)
- [.github/workflows/desktop-publish.yml](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/.github/workflows/desktop-publish.yml)
- [.github/workflows/desktop-rollout.yml](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/.github/workflows/desktop-rollout.yml)
- [README.md](https://github.com/deepseek-ai/deepseek-harness/blob/d87fa15ef2c744cab21b4684eb7bd3d882c36a39/README.md)
- GitHub API：`/repos/deepseek-ai/deepseek-harness/releases/tags/dsh-v0.2.0-rc.2` 与 `/releases`（assets 为空）
- 本仓库：[DSH逆向分析报告.md](../dsh-reference/DSH逆向分析报告.md)（已安装产物的 `app-update.yml`、版本、appId）
