## ADDED Requirements

### Requirement: 检查更新

桌面壳 SHALL 在应用就绪后延迟 10 秒自动检查一次更新，并在「关于 mini-harness」里提供「检查更新」手动入口；自动检查 MUST NOT 在 `--smoke`、`--check-update` 与未打包（`app.isPackaged === false`）时发起。检查结果 SHALL 归为四类之一并给出中文反馈：`已是最新版本`（feed 版本不高于 `app.getVersion()`）、`发现新版本 <版本>`、`检查失败：<原因>`、`当前版本形态不支持自动更新`。`MINIHNS_UPDATE_URL` 存在时 SHALL 用 `autoUpdater.setFeedURL({ provider: "generic", url })` 覆盖构建期内置的更新源，值不是 `http(s)` 绝对 URL 时 MUST NOT 发起请求，直接归为「检查失败」。

#### Scenario: 手动检查发现新版本

- **WHEN** 当前 `app.getVersion()` 为 `0.1.0`，feed 的 `latest*.yml` 里 `version: 0.1.1`
- **THEN** 状态先变 `checking`，随后 `phase === "available"`、`version === "0.1.1"`，界面显示「发现新版本 0.1.1」，并自动进入下载

#### Scenario: 已是最新

- **WHEN** 当前 `app.getVersion()` 与 feed 版本同为 `0.1.0`（或 feed 版本更低）
- **THEN** `phase === "up-to-date"`，界面显示「已是最新版本」，不发起下载

#### Scenario: 检查失败给出原因

- **WHEN** 更新源不可达（`ENOTFOUND` / `ETIMEDOUT` / HTTP 404）
- **THEN** `phase === "error"`，`message` 为「检查更新失败：网络不可达」或「检查更新失败：更新源没有可用版本」，界面显示该文案与「重试」入口，应用其余功能不受影响

### Requirement: 下载与进度（Windows / Linux）

检查到更高版本后 SHALL 自动下载（`autoDownload = true`），并把 `download-progress` 的 `percent` / `transferred` / `total` 推给界面；下载完成后 `phase === "downloaded"`，界面显示「新版本 0.1.1 已下载，重启后安装」与「重启并安装」按钮。下载失败 SHALL 归为 `phase === "error"`，并区分「网络中断」与「更新包校验失败」（sha512 不符或 `ERR_UPDATER_INVALID_SIGNATURE`）；校验失败 MUST NOT 允许安装。

#### Scenario: 下载进度可见并可安装

- **WHEN** 下载事件依次给出 0%、55%、100%
- **THEN** 界面依次显示 `正在下载 0%` / `正在下载 55%` / `新版本已下载`；`downloaded` 时「重启并安装」按钮可用

#### Scenario: 校验失败不安装

- **WHEN** 下载完成但 `error` 事件的 `code` 为 `ERR_UPDATER_INVALID_SIGNATURE` 或错误信息含 `sha512`
- **THEN** `phase === "error"`、`message === "更新包校验失败，已放弃安装"`，「重启并安装」按钮不出现

### Requirement: 重启安装时序（Windows / Linux）

点击「重启并安装」时 SHALL 先停止本地 `minihns` 服务（等待 `stop` 完成），再调用 `autoUpdater.quitAndInstall(false, true)`；`before-quit` 处理 SHALL 在服务已停止时直接返回、不 `preventDefault()`，保证安装与重启不被延迟。安装期间界面 SHALL 显示「正在重启并安装…」，并禁用重复点击。`autoInstallOnAppQuit` SHALL 在 Windows 为 `true`、在 Linux 为 `false`（AppImageUpdater 在非强制重启分支会同步启动新 AppImage 并阻塞退出）。

#### Scenario: 先停服务再安装

- **WHEN** 下载完成且用户点击「重启并安装」
- **THEN** 主进程先 `await` 停止服务（端口释放），再调用 `quitAndInstall(false, true)`；`before-quit` 因 `services === null` 不阻止退出；新版本启动后 `app.getVersion()` 为 `0.1.1`，`userData/runtime/0.1.1` 存在

### Requirement: macOS 降级通道（下载 dmg，人工覆盖）

macOS SHALL 使用降级通道：`check` 读取 `latest-mac.yml`（相对 URL 以 feed 为基准解析）、比较版本、流式下载 `.dmg`（没有 dmg 才退回 `.zip`）到 `downloads/mini-harness-updates/`，下载过程 SHALL 给出进度并在结束时用 feed 的 `sha512` 校验；校验失败 MUST 删除半成品并归为「更新包校验失败，已放弃安装」。`downloaded` 时 SHALL 显示「打开安装包」按钮，点击后调用系统打开该 dmg，并提示「把 mini-harness 拖进『应用程序』覆盖安装；未签名包首次打开需在『系统设置 → 隐私与安全性』点『仍要打开』」。macOS MUST NOT 调用 `autoUpdater.quitAndInstall` 或 Squirrel 自动替换；签名/公证配置就位后可切回全自动（本 change 只留钩子）。

#### Scenario: macOS 检查到新版本并下载

- **WHEN** 当前 `app.getVersion()` 为 `0.1.0`，`latest-mac.yml` 的 `version: 0.1.1` 且含 dmg 文件与 sha512
- **THEN** 状态依次为 `checking` → `available` → `downloading`（有 `percent`）→ `downloaded`；`filePath` 以 `0.1.1-` 开头且以 `.dmg` 结尾；`message` 含「手动覆盖安装」

#### Scenario: macOS 下载校验失败

- **WHEN** 下载完成但文件 sha512 与 feed 不符
- **THEN** `phase === "error"`、`message === "更新包校验失败，已放弃安装"`，`filePath` 对应文件被删除，「打开安装包」按钮不出现

#### Scenario: macOS 打开安装包

- **WHEN** 在 `downloaded` 状态点「打开安装包」
- **THEN** 调用系统打开该 dmg，状态回到 `downloaded`，文案提示拖进「应用程序」与「隐私与安全性」放行；不退出应用、不调用 `quitAndInstall`

#### Scenario: macOS 无更新源

- **WHEN** 既没有 `MINIHNS_UPDATE_URL`，`resources/app-update.yml` 也不存在或没有 url
- **THEN** `check()` 不发网络请求，`message` 为「检查更新失败：更新源未配置」，可重试

### Requirement: 不支持的形态

`process.env.PORTABLE_EXECUTABLE_DIR` 存在（portable exe）、`resources/package-type` 为 `deb`、或应用未打包时，更新模块 SHALL 处于 `phase === "unsupported"`，`check()` MUST NOT 发起网络请求，界面显示「当前版本（便携版 / deb / 开发模式）不支持自动更新，请手动下载」并附 `homepage` 链接。

#### Scenario: portable 不检查更新

- **WHEN** 以 portable exe 启动（`PORTABLE_EXECUTABLE_DIR` 已设置）并点击「检查更新」
- **THEN** 界面显示不支持文案与下载链接，不产生对更新源的请求

#### Scenario: deb 只提示手动下载

- **WHEN** 以 deb 安装的包启动（`resources/package-type` 内容为 `deb`）
- **THEN** `phase === "unsupported"`，不调用 `quitAndInstall`，文案说明「deb 版请手动下载新包」

### Requirement: 更新元数据与版本

构建 SHALL 产出与安装包同目录的 `latest.yml`（Windows）、`latest-mac.yml`、`latest-linux.yml` 及对应 `*.blockmap`；`electron-builder` 的 `publish` SHALL 为 `generic`，指向固定 feed 目录；NSIS SHALL 开启 `differentialPackage`。发布 workflow SHALL 上传 `latest*.yml` 与 `*.blockmap`，并把 `latest*.yml` 发布到固定 tag 的 feed release；构建身份 tag SHALL 形如 `nightly-<YYYYMMDD>-<7 位提交短 SHA>` 且指向实际构建提交。`pyproject.toml`、`src/mini_harness/__init__.py`、`desktop/package.json` 的版本 SHALL 由同一脚本同步，三者 MUST 相等。

#### Scenario: 构建产物自带 feed 元数据

- **WHEN** 在 Linux 上执行 `npx electron-builder --config electron-builder.mjs --linux AppImage deb --x64 --publish never`
- **THEN** `release/` 下同时存在 `latest-linux.yml`、AppImage、deb 与 AppImage 的 `.blockmap`；`latest-linux.yml` 的 `version` 等于 `desktop/package.json` 的版本

#### Scenario: tag 指向实际构建提交

- **WHEN** workflow 在提交 `abc1234...` 上完成打包并发布
- **THEN** release tag 为 `nightly-20261217-abc1234`，release 的 `target_commitish` 为该提交；同一提交重跑只覆盖同名 tag，不产生指向别处的 tag

### Requirement: macOS 签名公证钩子

macOS 打包 SHALL 从环境读取 `CSC_LINK`、`CSC_KEY_PASSWORD`、`APPLE_ID`、`APPLE_APP_SPECIFIC_PASSWORD`、`APPLE_TEAM_ID`：齐全时启用 Developer ID 签名、`hardenedRuntime`、entitlements 与公证，嵌套 Python runtime 的 Mach-O 文件 SHALL 用同一身份签名；缺失时 MUST 保持 `identity: null`、`notarize: false`，构建产物名与证据 MUST 标注「未签名/未公证，自动更新未验证」。

#### Scenario: 无 secrets 时降级

- **WHEN** 五个 secrets 都为空
- **THEN** macOS 构建成功且不查找证书；证据文档写明「未签名/未公证、自动更新未验证」，不写成已验证

#### Scenario: 有 secrets 时启用

- **WHEN** 五个 secrets 齐全
- **THEN** 构建日志出现签名与公证步骤，`codesign --verify --deep --strict` 对 `.app` 返回 0，`spctl --assess` 通过；任何一个缺失时回到降级分支并打印缺哪一个
