# release-signing：发布签名（Windows SignPath / Linux GPG）

> 基线：`integration/nightly-2026-12-18` @ `24db8fe`。现状见 `docs/release/signing.md`、`docs/release/known-issues.md`。

## 为什么现在做

nightly 已经能出三端安装包并自更新（`app-auto-update`），但 Windows 安装器没有 Authenticode，
SmartScreen 拦一次；Linux 产物只有一个 per-artifact 的 `SHA256SUMS-*.txt`，没有可离线校验的发布签名。
本 change 把 Windows 的免费签名通道（SignPath OSS）与 Linux 的免费完整性通道（sha256 + GPG）接上，
macOS 保持现状。

## 做什么

- **C1 Windows 打包期签名**：`win.signtoolOptions.sign = ./scripts/signpath-sign.cjs`。钩子在
  electron-builder 打包阶段被逐个 PE 文件调用（应用 exe、卸载器、安装器、portable），签完覆盖原文件；
  `signingHashAlgorithms: ['sha256']` 保证每个文件只发一次签名请求。因此安装器字节在
  `createBlockmap` 与 `build-feed.mjs` 之前就已定型，`latest.yml` 的 sha512 与 `.blockmap` 天然一致。
- **C2 缺凭据显式跳过**：组织 / 项目 / 签名策略 / API token 四件齐全才启用；缺任一项时产物名保留
  `-unsigned`，日志与注解打印 `WINDOWS_SIGNING 未签名：…`，构建继续。签名失败（模块报错、无产物、
  签名状态非 `Valid`）必须让构建红，不降级。
- **C3 发布门禁**：有凭据时 `Get-AuthenticodeSignature` 对 setup、portable 与 `win-unpacked` 的 exe
  断言 `Valid`，否则 release 不建。
- **C4 Linux 校验和与 GPG**：`publish` job 合并三端产物后生成 `checksums.txt`（sha256 覆盖
  `*.AppImage` / `*.deb` / `*.dmg` / `*.exe` / `*.zip`），有 `LINUX_GPG_PRIVATE_KEY` 时再生成
  `checksums.txt.asc` 并立刻 `gpg --verify` 与 `sha256sum -c` 自检；缺失时打印 `LINUX_SIGNING 未签名`。
- **C5 文档**：`docs/release/signing.md` 写清 SignPath OSS 申请流程、secret 清单、Artifact
  configuration、Linux 校验命令、macOS 现状与下一轮；`known-issues.md` 与发布说明的注解过滤同步。

## 不做什么

- 不动 macOS 的签名/公证路径（`adHocSign` 与五个 secrets 的降级分支维持原样），Apple Developer ID
  与 `notarytool` 留到下一轮。
- 不改 `src/mini_harness`、host 协议、updater 客户端逻辑、产物命名规则（Linux 仍带 `-unsigned`）。
- 不引入新的第三方付费服务；不买 Windows 证书；不做时间戳/证书轮换策略。
- 不做 deb/rpm 的包内签名（`debsigs`），Linux 只加发布级 `checksums.txt` 与分离签名。
- 不重算已生成的 blockmap，也不接受「先打包再签名」的替代方案（见 design 的取舍）。

## DSH 对照（一手）

- **DSH 这么做**：桌面层 Windows exe 用 Authenticode 证书签名，签名发生在 electron-builder 打包期，
  更新链路校验的是 feed 的 sha512（见 `docs/verification/desktop-distribution-spike.md`）。
- **mini 版故意简化**：不买证书，改用 SignPath OSS（云签名、无本地私钥），签名请求在打包期同步完成；
  能签的只是 PE 文件，不签 macOS 的 dmg，也不做 Linux 包内签名。代价：每个文件一次云请求、release
  构建依赖 SignPath 可用性与人工审批策略；没有 secret 时仍是无签名包，SmartScreen 照旧。

## 风险与代价

- 每个 PE 文件一次 SignPath 请求，打包时间变长；自动审批策略下可接受，人工审批会卡住 nightly。
- SignPath OSS 的来源校验要求可信构建系统；本方案用 GitHub Actions + `-Origin` 元数据提交，
  若组织侧策略只接受 GitHub connector 的 artifact 流程，`Submit-SigningRequest` 会被拒——此时只能改成
  「后置签名 + 重算 feed/blockmap」，本 change 明确不接受，需要在 SignPath 侧调整策略（见 design §4）。
- 未配置 secrets 时整条签名链路无法端到端验证，证据里必须标「未验证」，不能写成已验证。
