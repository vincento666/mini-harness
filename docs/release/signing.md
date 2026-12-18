# 发布产物签名

Windows 走 SignPath.io 的 OSS 免费通道，**只签 RC / stable**；nightly 一律不签，保持现状。Linux 走
`sha256sum` + GPG 分离签名（**只用于人工校验**，更新链路不校验它）；macOS 本轮不动。凭据只放 GitHub
Secrets，仓库里只有占位名；没有凭据或不是 RC 通道时必须跳过，并在日志/注解/发布说明里出现「未签名」。

## 通道分流

| 通道 | 来源 | Windows 签名 | 说明 |
| --- | --- | --- | --- |
| nightly | `integration/nightly-*` | 不签 | 注解：`WINDOWS_SIGNING nightly 未签名：SignPath 只签 RC/stable 产物，SmartScreen 会提示未知发布者` |
| RC | `release/*`（workflow_dispatch） | 签 | 不带 `-unsigned`，每个请求人工审批 |
| stable | `promote-release.yml` 翻转同一批字节 | 沿用 RC 签名 | 不重打、不再提交请求 |

workflow 用 `IS_RC`（`refs/heads/release/*`）与 `SIGNPATH_ENABLED`（IS_RC 且有四件 secret）分流；
`electron-builder.config.cjs` 只在 `SIGNPATH_ENABLED=true` 时挂钩子，nightly 即使配了 secret 也不签。

## Windows：SignPath.io（打包阶段签名）

**为什么必须在打包阶段**：electron-builder 26.17.0 的 `NsisTarget` 先 `signIf(installerPath)` 再
`createBlockmap(installerPath)`，`build-feed.mjs` 又在打包后按最终字节算 `sha512`。安装器若在 blockmap 与
`latest.yml` 生成后再签，块索引与 sha512 都会失配，自动更新必失败——不接受后置签名。

接入点是 `win.signtoolOptions.sign`：`desktop/scripts/signpath-sign.cjs` 在打包期逐个文件签名
（应用 exe、卸载器、安装器、portable）并覆盖原文件；`signingHashAlgorithms` 固定 `['sha256']`，每个文件
只发一次请求。只配 PFX（`WIN_CSC_LINK`）时不挂钩子，保留 electron-builder 自带的 signtool 路径。

### 一次性申请（ORG 管理员）

1. 在 <https://signpath.io/solutions/open-source-community> 点「Apply for free signing」，填仓库
   `https://github.com/vincento666/mini-harness`、许可证与发布方式，等待审核（约一周）。
2. 建 Project slug（建议 `mini-harness`）、Signing policy slug（建议 `release-signing`）、Artifact
   configuration slug（建议 `windows-exe`）；Trusted build system 选 GitHub，分支只放 `release/*`。
3. Artifact configuration 根元素就是被提交的单个 exe：

```xml
<artifact-configuration xmlns="http://signpath.io/artifact-configuration/v1">
  <pe-file path="*.exe"><authenticode-sign/></pe-file>
</artifact-configuration>
```

### 需要的 secrets

| Secret | 必需 | 用途 |
| --- | --- | --- |
| `SIGNPATH_ORGANIZATION_ID` | 是 | 组织 UUID |
| `SIGNPATH_PROJECT_SLUG` | 是 | 项目 slug |
| `SIGNPATH_SIGNING_POLICY_SLUG` | 是 | 签名策略 slug |
| `SIGNPATH_API_TOKEN` | 是 | 提交者权限的 API token（只从环境变量读） |
| `SIGNPATH_ARTIFACT_CONFIGURATION_SLUG` | 否 | 不填用项目默认配置 |

### 人工审批与发布者

SignPath 条款要求**每个 release 人工审批**，策略里有 **Approvers** 角色。workflow 不会自动放行：
`Submit-SigningRequest -WaitForCompletion` 提交后停在「等待审批」，Approvers 在 SignPath 的 Signing
Requests 页面点 Approve 才继续。打包期逐个 PE 各提交一次（应用 exe、卸载器、setup、portable），一次 RC
要按顺序批准多次；`package` 超时 150 分钟，单次等待上限 30 分钟，超时即失败、不降级。

**发布者是 SignPath Foundation**：证书主体是 Foundation，不是 mini-harness 项目名；用户 UAC / 文件属性里
看到的就是 `SignPath Foundation`，发布说明与 known issues 必须如实写。

### 校验与「未验证」

- RC 且有凭据：日志出现 `已提交 SignPath，等待人工审批` → `已签名（SignPath）`；随后 `校验 Windows 签名`
  对 setup、portable、`win-unpacked/mini-harness.exe` 断言 `Get-AuthenticodeSignature` 为 `Valid`，
  否则 release 不建。
- nightly / 无凭据：跳过签名并打印未签名注解；构建与其它验证照常。
- **未验证**：仓库当前没有 SignPath secret，签名成功分支未做端到端验证。配好后在 `release/*` 上验：
  1. 批掉每次请求，日志应出现 `WINDOWS_SIGNATURE <setup.exe> status=Valid`；
  2. `signtool verify /pa /v <setup.exe>` 通过，subject 是 `SignPath Foundation`；
  3. `openssl dgst -sha512 -binary <setup.exe> | openssl base64 -A` 等于同 release `latest.yml` 的 `sha512`；
  4. `latest.yml` 的 `files[].size` 等于 exe 字节数，`.blockmap` 与 exe 同批上传。

## Linux：`checksums.txt` + GPG 分离签名

publish 合并三端产物后，对所有安装包（`*.AppImage`、`*.deb`、`*.dmg`、`*.exe`、`*.zip`）生成
`checksums.txt`（`sha256sum`，按文件名排序）；有 `LINUX_GPG_PRIVATE_KEY` 时再生成 `checksums.txt.asc`。
两者生成后立刻 `sha256sum -c` 与 `gpg --verify` 自检，并随 release 上传。

| Secret | 必需 | 用途 |
| --- | --- | --- |
| `LINUX_GPG_PRIVATE_KEY` | 是（否则跳过） | ASCII-armored 私钥，导入临时 `GNUPGHOME`，用完即删 |
| `LINUX_GPG_KEY_ID` | 否 | 多把钥匙时指定 fingerprint |
| `LINUX_GPG_PASSPHRASE` | 否 | 有口令时走 `--pinentry-mode loopback` |

缺失时打印 `LINUX_SIGNING 未签名：未配置 LINUX_GPG_PRIVATE_KEY，checksums.txt.asc 未生成` 并继续发布。

**GPG 不保护更新链路**：AppImage 的 blockmap 内嵌在文件尾部（`build-feed.mjs` 从末尾 4 字节取
`blockMapSize`），没有旁挂 `.blockmap`；`electron-updater` 只校验 feed 的 `sha512`、不读 `.asc`。
用户侧只做下载后人工校验：

```bash
gpg --verify checksums.txt.asc checksums.txt
sha256sum -c checksums.txt
```

公钥分发（维护者执行一次）：`gpg --armor --export <KEY_ID> > mini-harness-release.asc`。

## macOS：本轮不动

保持现状：无证书时整包 ad-hoc 签名（`adHocSign`）、不公证，首次打开走「系统设置 → 隐私与安全性 →
仍要打开」。**未验证**：有证书路径本轮不触碰。下一轮做 Apple Developer ID（`CSC_LINK` /
`CSC_KEY_PASSWORD` / `CSC_NAME`）+ `notarytool`（`APPLE_ID` / `APPLE_APP_SPECIFIC_PASSWORD` /
`APPLE_TEAM_ID`），并把 dmg/zip 双签与 `stapler` 校验纳入门禁。

## 密钥纪律

token / 私钥 / 口令只以 secret 注入，不写进命令回显、`set -x`、注解或发布说明；SignPath 脚本只以 `$env:`
引用凭据，GPG 私钥经 stdin 导入临时 keyring 并在步骤结束删除。日志只允许出现签名状态、文件名、签名者
subject 与 `checksums.txt` 的 sha256 行。
