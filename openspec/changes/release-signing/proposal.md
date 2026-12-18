# release-signing：发布签名（Windows SignPath / Linux GPG）

> 基线：`integration/nightly-2026-12-18` @ `24db8fe`。现状见 `docs/release/signing.md`、`docs/release/known-issues.md`。

## 为什么现在做

nightly 能出三端安装包并自更新（`app-auto-update`），但 Windows 没有 Authenticode、SmartScreen 会拦；
Linux 只有 per-artifact 的 `SHA256SUMS-*.txt`，没有发布级可校验签名。本 change 接上 Windows 的免费云签名
（SignPath OSS）与 Linux 的免费完整性通道（sha256 + GPG），macOS 保持现状。

## 做什么

- **C1 Windows 打包期签名（只限 RC / stable）**：`win.signtoolOptions.sign = ./scripts/signpath-sign.cjs`，
  打包阶段逐个 PE 文件签名并覆盖原文件；`signingHashAlgorithms: ['sha256']` 让每个文件只发一次请求。
  安装器字节因此在 `createBlockmap` 与 `build-feed.mjs` 之前定型，`latest.yml` 的 sha512 与 `.blockmap`
  天然一致。workflow 用 `IS_RC`（`refs/heads/release/*`）与 `SIGNPATH_ENABLED` 分流：**nightly 一律不签**。
- **C2 缺凭据 / 非 RC 显式跳过**：否则产物名保留 `-unsigned`，日志与注解打印
  `WINDOWS_SIGNING nightly 未签名：…`（或 `RC 未签名：…`），构建继续；签名失败（模块报错、无产物、
  状态非 `Valid`、审批超时）必须让构建红，不降级。
- **C3 人工审批与发布者披露**：SignPath 条款要求每个 release 人工审批；workflow 提交后停在「等待审批」，
  由 Approvers 在 SignPath 界面逐个批准。文档与发布说明写明证书主体是 **SignPath Foundation**，
  用户 UAC 看到的发布者不是项目名。
- **C4 Linux 校验和与 GPG**：publish 合并三端产物后生成 `checksums.txt`（覆盖所有安装包），有
  `LINUX_GPG_PRIVATE_KEY` 时再生成 `checksums.txt.asc` 并 `gpg --verify` + `sha256sum -c` 自检；
  缺失时打印 `LINUX_SIGNING 未签名`。文档写明它只用于人工校验，更新链路不读 GPG。
- **C5 文档**：`docs/release/signing.md`（申请、secret、审批、校验、macOS 下一轮）、`known-issues.md`、
  发布说明保留签名注解。

## 不做什么

- 不动 macOS 签名/公证（`adHocSign` 与五个 secrets 的降级分支原样），Apple Developer ID + `notarytool` 下一轮。
- 不改 `src/mini_harness`、host 协议、updater 客户端与产物命名（Linux 仍带 `-unsigned`）。
- 不引入付费服务、不买 Windows 证书、不做包内签名（`debsigs`）、不做证书轮换。
- 不接受「先打包再签名」；若 SignPath 策略只允许 connector 流程，需在 SignPath 侧调整，而不是改签名顺序。

## DSH 对照（一手）

DSH 的 Windows exe 用 Authenticode 证书、在 electron-builder 打包期签名，更新链路校验 feed 的 sha512。
mini 版故意简化：不买证书，改用 SignPath OSS 云签名（无本地私钥）；只签 PE，不签 dmg，不做 Linux 包内签名。
代价：每个文件一次云请求、release 依赖 SignPath 可用性与人工审批；没有 secret 时仍是无签名包。

## 风险与代价

- 每个 PE 一次请求，打包变慢；人工审批会卡住 RC，nightly 不受影响（本来就不签）。
- 未配置 secrets 时签名链路无法端到端验证，证据必须标「未验证」。
