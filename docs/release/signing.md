# 发布产物签名

Windows 走 SignPath.io 的 OSS 免费通道；Linux 走 `sha256sum` + GPG 分离签名；macOS 本轮不动（现状见末节）。
凭据只放 GitHub Secrets，仓库里只有占位名。没有凭据时**必须**跳过并在日志/注解里出现一行「未签名」。

## Windows：SignPath.io（打包阶段签名）

### 为什么必须发生在打包阶段

electron-builder 26.17.0 的 `NsisTarget` 先 `signIf(installerPath)`，再 `createBlockmap(installerPath)`
（`app-builder-lib/out/targets/nsis/NsisTarget.js`）；`desktop/scripts/build-feed.mjs` 又在打包结束后按
release 目录里的最终字节算 `sha512`。所以安装器只有在 **blockmap 与 `latest.yml` 生成之前**签好，
块索引与 `sha512` 才对得上。先打包再签、且不重算这两样，自动更新必然失败——本方案不接受。

接入点是 `win.signtoolOptions.sign` 自定义签名函数：`desktop/scripts/signpath-sign.cjs` 在打包期被
逐个文件调用（应用 exe、卸载器、安装器、portable），签完覆盖原文件才继续。为了同一个文件只发一次
签名请求，`signingHashAlgorithms` 固定 `['sha256']`（electron-builder 默认会对同一文件按 sha1、sha256
各调一次）。只配 PFX（`WIN_CSC_LINK`）时不挂这个钩子，保留 electron-builder 自带的 signtool 路径。

### 一次性申请（ORG 管理员）

1. 在 <https://signpath.io/solutions/open-source-community> 点「Apply for free signing」，填仓库
   `https://github.com/vincento666/mini-harness`、许可证与发布方式，等待人工审核（约一周）。
2. 审核通过后在项目里建：Project slug（建议 `mini-harness`）、Signing policy slug（建议
   `release-signing`，Approval mode 选 Automatic）、Artifact configuration slug（建议
   `windows-exe`），Trusted build system 选 GitHub，仓库与 workflow 填本仓库与
   `.github/workflows/desktop-package.yml`。分支策略按发布通道定（nightly / `release/*`）。
3. 建一个 Artifact configuration，根元素就是被提交的单个 exe（SignPath 文档的 `<pe-file>` 写法）：

```xml
<artifact-configuration xmlns="http://signpath.io/artifact-configuration/v1">
  <pe-file path="*.exe">
    <authenticode-sign/>
  </pe-file>
</artifact-configuration>
```

### 需要的 secrets（仓库 → Settings → Secrets and variables → Actions）

| Secret | 必需 | 用途 |
| --- | --- | --- |
| `SIGNPATH_ORGANIZATION_ID` | 是 | SignPath 组织 UUID |
| `SIGNPATH_PROJECT_SLUG` | 是 | 项目 slug |
| `SIGNPATH_SIGNING_POLICY_SLUG` | 是 | 签名策略 slug |
| `SIGNPATH_API_TOKEN` | 是 | 提交者权限的 API token（只从环境变量读，不落盘、不打印） |
| `SIGNPATH_ARTIFACT_CONFIGURATION_SLUG` | 否 | 不填则用项目默认产物配置 |

四件必需项齐全才启用；缺任一项按未签名构建，日志与注解里出现
`WINDOWS_SIGNING 未签名：…`，产物名带 `-unsigned`。

### 流水线行为与校验

- 有凭据：`安装 SignPath 模块` → 两次 electron-builder 调用都透传 `SIGNPATH_*` → 打包期逐文件签名 →
  `校验 Windows 签名` 步骤对 setup、portable 与 `win-unpacked/mini-harness.exe` 断言
  `Get-AuthenticodeSignature` 为 `Valid`，否则这一步红、release 不会建。
- 无凭据：跳过签名并打印 `WINDOWS_SIGNING 未签名：…`；构建与其它验证照常。
- 签名失败（模块报错、产物缺失、签名状态非 `Valid`）：**让构建红**，不降级。
- **未验证**：仓库当前没有任何 SignPath secret，上述链路未做过端到端验证。配好 secret 后按此验：
  1. 重跑 `desktop-package`，日志应出现 `WINDOWS_SIGNING 已签名（SignPath）` 与
     `WINDOWS_SIGNATURE <setup.exe> status=Valid`；
  2. 下载 `mini-harness-*-setup.exe`，`signtool verify /pa /v <setup.exe>` 通过；
  3. 用签名后的 exe 重算摘要，与同 release 的 `latest.yml` 里 `sha512` 一致：
     `openssl dgst -sha512 -binary <setup.exe> | openssl base64 -A`；
  4. `latest.yml` 的 `files[].size` 等于 `setup.exe` 字节数，`.blockmap` 与 exe 同批上传。

## Linux：`checksums.txt` + GPG 分离签名

`publish` job 把三端产物合并后，对**所有安装包**（`*.AppImage`、`*.deb`、`*.dmg`、`*.exe`、`*.zip`）
生成 `checksums.txt`（`sha256sum`，按文件名排序），随后用 GPG 生成 `checksums.txt.asc` 分离签名，
并把两者随 release 上传；生成后立刻 `sha256sum -c` 与 `gpg --verify` 自检。

| Secret | 必需 | 用途 |
| --- | --- | --- |
| `LINUX_GPG_PRIVATE_KEY` | 是（否则跳过） | ASCII-armored 私钥，导入临时 `GNUPGHOME`，用完即删 |
| `LINUX_GPG_KEY_ID` | 否 | 多把钥匙时指定 fingerprint |
| `LINUX_GPG_PASSPHRASE` | 否 | 有口令时走 `--pinentry-mode loopback` |

缺失时打印 `LINUX_SIGNING 未签名：未配置 LINUX_GPG_PRIVATE_KEY，checksums.txt.asc 未生成` 并继续发布。

用户侧校验：

```bash
gpg --verify checksums.txt.asc checksums.txt   # 先验签名，再验文件
sha256sum -c checksums.txt
```

导出公钥给用户的命令（维护者执行一次，公钥可入库/放 release 正文）：
`gpg --armor --export <KEY_ID> > mini-harness-release.asc`。

## macOS：本轮不动

保持现状：无证书时整包 ad-hoc 签名（`desktop/electron-builder.config.cjs` 的 `adHocSign`），
不公证，首次打开走「系统设置 → 隐私与安全性 → 仍要打开」。**未验证**：有证书路径本轮不触碰。

下一轮再做：Apple Developer ID（`CSC_LINK` / `CSC_KEY_PASSWORD` / `CSC_NAME`）+ `notarytool`
公证（`APPLE_ID` / `APPLE_APP_SPECIFIC_PASSWORD` / `APPLE_TEAM_ID`），并把 dmg/zip 的双签与
`stapler` 校验纳入门禁。现有五个 macOS secrets 的降级分支已经存在，本轮不改。

## 密钥纪律

- 任何 token / 私钥 / 口令只以 secret 注入，不写进命令回显、`set -x`、注解或发布说明。
- SignPath 脚本只以 `$env:` 引用凭据；GPG 私钥经 stdin 导入临时 keyring，步骤结束即删。
- 日志里允许出现的只有：签名状态、文件名、签名者 subject、`checksums.txt` 的 sha256 行。
