# 设计：app-auto-update

## 1. 边界与模块

| 模块 | 职责 | 依赖 |
|---|---|---|
| `desktop/src/updater-core.mjs` | 纯函数：版本比较、`latest*.yml` 解析、错误分类、状态对象构造 | 无（可被 `node --test` 直接导入） |
| `desktop/src/updater.mjs` | 状态机：订阅 electron-updater 事件、`check()` / `download()` / `install()`、自动检查计时器；`manual` 模式改走 feed + dmg 下载 | 注入 `autoUpdater` / `app` / `logger` / 计时器，不 import electron |
| `desktop/src/manual-update.mjs` | macOS 降级通道：读 `latest-mac.yml`、流式下载 dmg、sha512 校验 | 只依赖 Node 标准库与 `updater-core.mjs` |
| `desktop/src/main.mjs` | 装配：平台/形态判定、feed 覆盖、IPC、安装前停服务与第二次确认对话框、`--check-update` 与更新 E2E 模式 | electron、`updater.mjs` |
| `desktop/src/preload.cjs` | `contextBridge` 暴露最小 API（state / check / download / install / subscribe） | electron |
| `shell/src/runtime/updater.ts` | 渲染进程唯一桥接层：类型、订阅、动作转发；浏览器无桥时返回 `null` | 无 UI 框架 |
| `shell/src/components/UpdatePanel.tsx` | 「关于 mini-harness」里的更新区块：版本、按钮、进度、错误文案 | React |

安装前停服务放在 `main.mjs`（`install` 回调），不放 `updater.mjs`：updater 只管更新状态，进程监督仍归 main。

## 2. 状态机

```
unsupported ──(check)──────────────> unsupported（不发请求）
idle ──(check)──> checking ──> up-to-date | available ──(用户点「下载更新」)──> downloading ──> downloaded ──(用户确认「重启并安装」)──> installing
checking / downloading ──(error)──> error ──(check)──> checking
```

交互按 DSH 官方版收敛：`autoDownload = false`、`autoInstallOnAppQuit = false`；启动后只静默检查，不弹窗、不自动下载；`available` 只给「下载更新」按钮。自动通道（Windows/Linux）的 `install` = 停服务 → `quitAndInstall(true, true)`（isSilent → NSIS `/S`，isForceRunAfter → 自动重启并带 `--updated`）；降级通道（macOS）的 `download` = 下载 dmg 并校验 sha512，`install` = `shell.openPath(dmg)`，状态回到 `downloaded` 并提示手动覆盖。macOS 的 `check` 不经过 electron-updater：读 `latest-mac.yml`、`pickMacPayload` 选 dmg、`downloadFile` 流式下载并校验 sha512。

第二次确认放在 `main.mjs` 的 `updater:install` IPC 里（`dialog.showMessageBox`，文案「正在运行的任务会被中断」），`updater.mjs` 只负责任务态与停服务，不弹窗；`--check-update` / 更新 E2E 不经过对话框，但仍走同一条 `download` → `install` 路径。

状态对象固定字段：`phase`、`currentVersion`、`version`、`percent`、`transferred`、`total`、`message`、`canCheck`、`canInstall`、`manual`、`filePath`。`up-to-date` 与 `unsupported` 都允许再点「检查更新」；`checking` / `downloading` / `installing` 期间按钮禁用。

触发源：electron-updater 的 `checking-for-update`、`update-available`、`update-not-available`、`download-progress`、`update-downloaded`、`error`。`update-available` 里用本地 `compareVersions` 复核，feed 版本不更高时归为 `up-to-date`，不下载（防陈旧/回退 feed）。

## 3. 错误分类

| 输入 | 归类 | 文案 |
|---|---|---|
| `ERR_UPDATER_INVALID_SIGNATURE` / 含 `sha512` | 校验失败 | 更新包校验失败，已放弃安装 |
| `ENOTFOUND` / `ETIMEDOUT` / `ECONNREFUSED` / `ERR_NETWORK` | 网络 | 检查更新失败：网络不可达 |
| HTTP 404 / `ERR_UPDATER_LATEST_VERSION_NOT_FOUND` / `ERR_UPDATER_CHANNEL_FILE_NOT_FOUND` | 无 feed | 检查更新失败：更新源没有可用版本 |
| 其它 | 通用 | 检查更新失败：<原始 message> |

`sha512` 大小写不敏感匹配；错误对象优先读 `code`，没有再读 `message`。

## 4. 更新源与产物

- `electron-builder.config.cjs` 替代 YAML（需要按 secrets 条件分支）：`publish` 为 `github`（`owner: vincento666`、`repo: mini-harness`、`channel: latest`、`releaseType: release`）。electron-builder 把坐标写进 `resources/app-update.yml`；`electron-updater` 的 GitHub provider 请求 `releases/latest/download/latest*.yml`。
- **渠道规则**：更新源只认正式 release（非 prerelease、`gh release create --latest`），客户端 `allowPrerelease` 保持 `false`；`change/**` 等分支构建发 prerelease，不参与更新。GitHub 的 `releases/latest` 会跳过 prerelease 与 draft，所以 prerelease 对自动更新不可见；这是选正式 release 而非 `allowPrerelease` 的原因（可实测、无需额外 channel 命名）。
- `MINIHNS_UPDATE_URL` 在运行时覆盖为任意 http(s) feed（`setFeedURL({ provider: "generic", url })`），本地静态 feed 验证用；构建期的 `CSC_*` 不参与 feed。
- 产物名：Windows 未签名带 `-unsigned`、签名后去掉；macOS 未签名带 `-unsigned`、五 secrets 齐全后才去掉；Linux 恒为 `-unsigned`。更新载荷：Windows NSIS setup、Linux AppImage、macOS dmg（降级通道人工覆盖；zip 供将来签名后的 Squirrel）。portable exe、Windows zip、deb 只做手动分发，产物内写通道标记（zip 写 `resources/install-channel=zip`，由单独 `--win zip` 构建写入）。
- NSIS 用 per-user 安装（`perMachine: false`、`allowElevation: false`），静默更新不需要 UAC；`differentialPackage: true` 产出 `.exe.blockmap`。AppImage 的块信息嵌在文件尾部，`build-feed.mjs` 从末尾 4 字节读 `blockMapSize` 写进 feed，否则差分退化为全量。
- workflow：构建身份 tag `nightly-<YYYYMMDD>-<短SHA>`（`--target ${GITHUB_SHA}`）；`latest*.yml` 与 `*.blockmap` 随安装包一起上传到**同一个正式 release**，feed 里的相对文件名按 release 资产解析（不再有 `update-feed` 可变指针，也不再改写 URL）。
- Windows 签名钩子：`WIN_CSC_LINK`（PFX，base64；优先）或 `CSC_LINK` + `WIN_CSC_KEY_PASSWORD` / `CSC_KEY_PASSWORD`；缺失时 `forceCodeSigning: false` 保持未签名，不阻断构建。macOS 签名/公证钩子见 C3。

## 5. 测试策略（seam）

| 层 | 判据 | 跑法 |
|---|---|---|
| desktop 单元 | 版本比较（含 prerelease）、feed 解析、错误分类、状态机失败分支、`available` 不自动下载、`download()` 后才 `downloaded`、`install()` 调 `quitAndInstall(true, true)`、不支持形态不发请求 | `cd desktop && npm test`（`node --test`） |
| shell 单元 | 桥接缺失时隐藏、状态文案、进度百分比、`available` 时「下载更新」调用 download、「重启并安装」触发 install | `cd shell && npm run test`（vitest + jsdom） |
| Linux 真机 E2E | 0.1.0 AppImage → 静态 feed → 检查 → 确认下载 → 替换 → 重启后 `app.getVersion() === "0.1.1"`、`userData/runtime/0.1.1` 存在、`--smoke` index/health 200 | `docs/verification/app-auto-update/` 里记录命令与原文 |
| Windows 真机 | NSIS 0.1.0 → 0.1.1 更新一次（CI `windows-latest`），断言版本与 runtime 目录切到 0.1.1 | workflow `update-e2e` job |
| macOS | 无证书时只验 dmg/zip 产出与冒烟；更新检查/下载/打开 dmg 由单测覆盖，真机标「降级、未签名、自动安装未验证」 | CI + 单测 |

E2E 模式：`MINIHNS_UPDATE_E2E_FROM=0.1.0` + `MINIHNS_UPDATE_E2E_RESULT=<path>`。旧版本走静默 `check()` → `download()`（模拟用户确认）→ 停服务 → `quitAndInstall(true, true)`；新版本（版本不等于 `FROM`）走 `--smoke` 同路径并把 `version` / runtime root / index / health 写入 JSON。`MINIHNS_NO_SANDBOX=1` 时主进程在 ready 前 `appendSwitch("no-sandbox")`，让 updater 拉起的子进程在 CI 容器里也能起 Chromium。

## 6. 代价与偏离

- **`autoDownload` / `autoInstallOnAppQuit` 恒为 false**：安装必须经用户两次确认（下载、重启），所以关窗时不会静默装已下载的更新；代价是用户必须回到更新面板点「重启并安装」，收益是不会在用户不知情时中断任务。
- **macOS 走降级通道**：未签名/未公证时 Squirrel 自动替换会被 Gatekeeper 拦且失败不可解释，所以只下载 dmg 并打开，由用户拖进「应用程序」。代价是更新多两步人工操作；证书就位后把 `manual` 分支关掉即可切回全自动（钩子已留）。
- **未签名包无发布者校验**：NSIS 的 `publisherName` 校验在无签名时跳过，只剩 feed sha512；Windows 未签名还会触发 SmartScreen，首次安装需点「更多信息 → 仍要运行」。签名钩子已接（Windows `WIN_CSC_LINK` / `CSC_LINK`；macOS 五个 secrets），缺证书时不阻断构建。**公开发布前要先定 publisher 身份再签名**：签名主体变化会让 `publisherName` 校验与既有安装对不上，存在更新链断掉的风险。
- **更新源是 GitHub `releases/latest`**：它按 release 创建时间指向最新正式 release，意味着任何一次新的正式 release（即使版本号未 bump）都会成为 feed；检查仍以 semver 复核，版本不更高时归为 `up-to-date`。
- **per-user 安装**：NSIS 装到 `%LOCALAPPDATA%\Programs`，静默更新不需要 UAC；代价是不能给全机所有用户共用一份安装。
