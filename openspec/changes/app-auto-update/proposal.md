# app-auto-update：桌面壳应用内自动更新

> 基线：`integration/nightly-2026-12-17` @ `649dd2e9`。现状见 [desktop-distribution-spike.md](../../../docs/verification/desktop-distribution-spike.md) 与 ADR-0068；一手 electron-updater 版本 6.8.11（`desktop/node_modules/electron-updater`）。

## 决策状态

- **推翻 P5 的非目标（本次人裁）**：`docs/plan/roadmap-visual-release.md` P5 行写着「不自更新、只静默提示下载 URL」。本 change 按新目标改为**应用内自动更新**：静默检查 → 用户确认后后台下载 → 用户确认后重启安装。P5 的 CLI 侧 `--version` / 提示 URL 行为不在本 change 内，仍按 P5 原文实现，只把「不自更新」这条对桌面壳失效记录在此。
- **签名/公证仍不阻塞**：macOS 证书由用户提供；未配置 secrets 时保持未签名、未公证，证据里标「降级、未签名、未公证、自动安装未验证」。ADR-0068 的「先未签名内测」结论不变，本 change 只把签名配置做成钩子。
- **更新源（人裁）**：统一用 GitHub 的 tag release（`provider: github`），`latest*.yml` 与安装包同 release 上传；更新源只认**正式 release**（非 prerelease），因为 GitHub 的 `releases/latest` 会跳过 prerelease，客户端 `allowPrerelease` 保持 `false`；`change/**` 等分支构建发 prerelease，不参与更新、也不挪动 latest 指针。这与 DSH 的 generic 不同，是本产品的选择，证据里注明。`MINIHNS_UPDATE_URL` 仍可在运行时覆盖为任意 http(s) feed（本地静态 feed 验证用）。
- **更新交互（按 DSH 官方版收敛）**：`autoDownload = false`、`autoInstallOnAppQuit = false`；启动后静默检查、不弹窗、不自动下载；用户点「下载更新」后才后台下载并显示进度；下载校验完成后再弹一次重启确认（提示会中断正在跑的任务），确认后 `quitAndInstall(true, true)`（NSIS `/S` 静默安装并自动重启）。
- **Windows 暂不买证书（本次人裁）**：先按未签名内测，签名钩子保留；secrets 为空时保持未签名、不阻断其它验证。安装说明与证据 MUST 写「首次安装需在 SmartScreen 点『更多信息 → 仍要运行』」；**公开发布前 MUST 先定 publisher 身份再签名并保持稳定**，否则既有更新链可能因 NSIS 的 `publisherName` 校验对不上而断掉。
- **平台策略**：Windows NSIS 与 Linux AppImage 全自动（后台下载、重启生效、差分、进度、失败回退）；macOS 走降级通道（下载 dmg、提示手动覆盖，需在「系统设置 → 隐私与安全性」放行），签名/公证钩子保留，证书到位后可切回全自动。
- **Windows 产物**：`setup.exe`（NSIS，唯一热更新通道）、portable exe、zip 压缩包三样都产出；portable 与 zip 标注「不参与自动更新」。NSIS 用 per-user 安装（`perMachine: false`、`allowElevation: false`），静默更新不需要 UAC。

## 做什么

- **C1 构建与发布层**：`electron-updater` 进 `dependencies`（ESM 从默认导出取 `autoUpdater`，命名导出在 Node/Electron 的 CJS 互操作下为 `undefined`，实测）；`publish` 配 `github` 正式 release；NSIS 开差分（`differentialPackage: true`）与 per-user 安装；产出 `latest*.yml` 与 `*.blockmap`；workflow 上传并发布这些元数据到正式 release；构建身份 tag 形如 `nightly-<日期>-<短SHA>` 并指向实际构建提交；版本三处（`pyproject.toml`、`src/mini_harness/__init__.py`、`desktop/package.json`）由一个脚本同步。
- **C2 客户端与 UI**：主进程 updater 模块（启动后延迟静默检查、手动检查、`download()`、`download-progress`、`update-downloaded`、`install()` → `quitAndInstall(true, true)`）；安装前先停本地服务，避免新版本抢端口；preload 暴露 `window.minihnsUpdater`（state / check / download / install / subscribe）；IPC 在 `install` 前弹系统对话框做第二次确认（「正在运行的任务会被中断」）；壳「关于 mini-harness」里加入口、版本、下载按钮、进度、失败提示与「重启并安装」按钮；无更新/网络失败/校验失败/不支持形态都有明确中文反馈。
- **macOS 按降级通道（本次人裁）**：macOS SHALL 只「检查 → 确认下载 dmg → 打开安装包」，由用户把 .app 拖进「应用程序」覆盖，并提示未签名包需在「系统设置 → 隐私与安全性」点「仍要打开」；MUST NOT 走 Squirrel 自动替换。签名/公证钩子保留，证书到位后可切回全自动。Windows NSIS 与 Linux AppImage 保持全自动。
- **C3 macOS 签名公证钩子**：`CSC_LINK`、`CSC_KEY_PASSWORD`、`APPLE_ID`、`APPLE_APP_SPECIFIC_PASSWORD`、`APPLE_TEAM_ID` 存在时启用签名、`hardenedRuntime`、entitlements 与公证；嵌套 Python runtime 由构建脚本同身份签名；未配置时保持 `identity: null` / `notarize: false` 并在证据标注「降级、未签名/未公证、自动安装未验证」。

## 不做什么

- 不改 host / `src/mini_harness` 的运行时代码（版本号常量除外）、不改协议、不加遥测、不上传任何本地数据。
- 不给 portable exe、zip 解压版与 deb 做应用内安装：它们只显示「当前形态不支持自动更新，请手动下载」；Windows 热更新只走 NSIS，Linux 只走 AppImage，macOS 走 dmg 降级通道。
- 不做灰度、stable/develop/nightly 三通道、增量回滚与强制更新；不做 Windows 代码签名（仍为未签名，SmartScreen 照旧）。
- 不改 shell 的会话/日志/审批逻辑；更新 UI 只在桌面壳里出现，浏览器打开时整块隐藏。

## DSH 对照（一手）

- **DSH 这么做**：DSH 桌面层是 Electron 44.11.5 + electron-builder 26.17.0 + electron-updater 6.8.9，`publish: [{ provider: 'generic', url, channel }]`，`nsis.differentialPackage: true`，Windows exe 有 Authenticode 签名；更新交互是启动后静默检查、用户确认后下载、下载完成再确认重启，`quitAndInstall(true, true)`（见 spike §1，读于 `d87fa15`）。
- **mini 版故意简化/偏离**：更新源改用 GitHub tag release（产品选择，非 DSH 的 generic）；只做单通道、不做灰度与 rollout 服务、不做 Windows 签名；portable/zip/deb 明确不进更新通道；**macOS 有证书前不走 Squirrel 自动安装**（DSH 在签名/公证就位后才自动替换）。代价：Windows 未签名会被 SmartScreen 提醒；macOS 的更新需要用户两次点击（打开 dmg、拖入 Applications），未签名包首次启用仍被 Gatekeeper 拦；更新不可回滚；未签名包的更新校验只能依赖 sha512 而非发布者签名。

## 风险与代价

- 未签名包自更新没有发布者校验，只有 feed 的 sha512；feed 被篡改即可替换应用。内测期接受，签名就位后由 C3 钩子收紧。
- 更新元数据（`latest*.yml`）与实际产物必须同源：workflow 从同一次构建上传，tag 带短 SHA，避免「tag 指向别处」。
- Linux 上若开启 `autoInstallOnAppQuit`，会在退出时同步启动新 AppImage 阻塞退出（`AppImageUpdater.doInstall` 的 else 分支）；本 change 三平台一律 `autoInstallOnAppQuit = false`、`autoDownload = false`（见 design §6），安装只经显式「重启并安装」。这是对 electron-updater 默认行为的显式偏离，记录在 design。
