# 设计：app-auto-update

## 1. 边界与模块

| 模块 | 职责 | 依赖 |
|---|---|---|
| `desktop/src/updater-core.mjs` | 纯函数：版本比较、`latest*.yml` 解析、错误分类、状态对象构造 | 无（可被 `node --test` 直接导入） |
| `desktop/src/updater.mjs` | 状态机：订阅 electron-updater 事件、`check()` / `install()`、自动检查计时器；`manual` 模式改走 feed + dmg 下载 | 注入 `autoUpdater` / `app` / `logger` / 计时器，不 import electron |
| `desktop/src/manual-update.mjs` | macOS 降级通道：读 `latest-mac.yml`、流式下载 dmg、sha512 校验 | 只依赖 Node 标准库与 `updater-core.mjs` |
| `desktop/src/main.mjs` | 装配：平台/形态判定、feed 覆盖、IPC、安装前停服务、`--check-update` 与更新 E2E 模式 | electron、`updater.mjs` |
| `desktop/src/preload.cjs` | `contextBridge` 暴露最小 API（state / check / install / subscribe） | electron |
| `shell/src/runtime/updater.ts` | 渲染进程唯一桥接层：类型、订阅、动作转发；浏览器无桥时返回 `null` | 无 UI 框架 |
| `shell/src/components/UpdatePanel.tsx` | 「关于 mini-harness」里的更新区块：版本、按钮、进度、错误文案 | React |

安装前停服务放在 `main.mjs`（`install` 回调），不放 `updater.mjs`：updater 只管更新状态，进程监督仍归 main。

## 2. 状态机

```
unsupported ──(check)──────────────> unsupported（不发请求）
idle ──(check)──> checking ──> up-to-date | available ──(autoDownload)──> downloading ──> downloaded ──(install)──> installing
checking / downloading ──(error)──> error ──(check)──> checking
```

自动通道（Windows/Linux）的 `install` = 停服务 → `quitAndInstall(false, true)`；降级通道（macOS）的 `install` = `shell.openPath(dmg)`，状态回到 `downloaded` 并提示手动覆盖。macOS 的 `check` 不经过 electron-updater：读 `latest-mac.yml`、`pickMacPayload` 选 dmg、`downloadFile` 流式下载并校验 sha512。

状态对象固定字段：`phase`、`currentVersion`、`version`、`percent`、`transferred`、`total`、`message`、`canCheck`、`canInstall`。`up-to-date` 与 `unsupported` 都允许再点「检查更新」；`downloading` / `installing` 期间按钮禁用。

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

- `electron-builder.config.cjs` 替代 YAML（需要按 secrets 条件分支）：`publish` 为 `generic`，默认 `https://github.com/vincento666/mini-harness/releases/download/update-feed`，可用 `MINIHNS_UPDATE_URL` 在构建期覆盖（写入 `app-update.yml`）；运行时同名变量再覆盖一次，便于本地静态 feed 验证。
- 产物名：未签名带 `-unsigned`，签名时去掉（`SIGNED=1`）；更新载荷永远是 NSIS setup、macOS zip、AppImage，portable 与 deb 只做手动分发。
- workflow：构建身份 tag `nightly-<YYYYMMDD>-<短SHA>`（`target_commitish=${GITHUB_SHA}`）；`latest*.yml` 与 `*.blockmap` 随安装包一起上传；另把 `latest*.yml` 的 `path` / `files[].url` 改写成指向该身份 tag 的绝对 URL 后发布到固定 `update-feed` release，避免 feed 里复制数百 MB 安装包。

## 5. 测试策略（seam）

| 层 | 判据 | 跑法 |
|---|---|---|
| desktop 单元 | 版本比较（含 prerelease）、feed 解析、错误分类、状态机失败分支、不支持形态不发请求 | `cd desktop && npm test`（`node --test`） |
| shell 单元 | 桥接缺失时隐藏、状态文案、进度百分比、「重启并安装」触发 install | `cd shell && npm run test`（vitest + jsdom） |
| Linux 真机 E2E | 0.1.0 AppImage → 静态 feed → 下载 → 替换 → 重启后 `app.getVersion() === "0.1.1"`、`userData/runtime/0.1.1` 存在、`--smoke` index/health 200 | `docs/verification/app-auto-update/` 里记录命令与原文 |
| Windows 真机 | NSIS 0.1.0 → 0.1.1 更新一次（CI `windows-latest`） | workflow `update-e2e` job |
| macOS | 无证书时只验 dmg/zip 产出与冒烟；更新检查/下载/打开 dmg 由单测覆盖，真机标「降级、未签名、自动安装未验证」 | CI + 单测 |

E2E 模式：`MINIHNS_UPDATE_E2E_FROM=0.1.0` + `MINIHNS_UPDATE_E2E_RESULT=<path>`。旧版本走检查→下载→停服务→`quitAndInstall(true, true)`；新版本（版本不等于 `FROM`）走 `--smoke` 同路径并把 `version` / runtime root / index / health 写入 JSON。`MINIHNS_NO_SANDBOX=1` 时主进程在 ready 前 `appendSwitch("no-sandbox")`，让 updater 拉起的子进程在 CI 容器里也能起 Chromium。

## 6. 代价与偏离

- **Linux 关闭 `autoInstallOnAppQuit`**：electron-updater 的 `AppImageUpdater.doInstall` 在非强制重启分支用 `execFileSync` 同步启动新 AppImage，会阻塞退出且新进程立即抢端口。保留显式「重启并安装」，代价是 Linux 用户关窗口时不会自动装已下载的更新。
- **macOS 走降级通道**：未签名/未公证时 Squirrel 自动替换会被 Gatekeeper 拦且失败不可解释，所以只下载 dmg 并打开，由用户拖进「应用程序」。代价是更新多两步人工操作；证书就位后把 `manual` 分支关掉即可切回全自动（钩子已留）。
- **未签名包无发布者校验**：NSIS 的 `publisherName` 校验在无签名时跳过，只剩 feed sha512。
- **feed 是可变指针**：`update-feed` release 的资产每次覆盖，构建身份由带短 SHA 的 tag 记录；下载中途被覆盖的极端情况不在本 change 处理。
