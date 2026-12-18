## ADDED Requirements

### Requirement: Windows 签名只在 RC / stable 通道、且在打包阶段完成

Windows 构建 SHALL 只在 `release/*`（RC，stable 由同一批字节 promote）且四件 SignPath 凭据齐全时启用
`win.signtoolOptions.sign`，在打包阶段逐个 PE 文件签名并覆盖原文件，使安装器字节在 `.blockmap` 与
`latest*.yml` 生成前定稿；MUST NOT 在 feed 或 blockmap 生成后改变安装器字节。nightly MUST NOT 提交签名请求、
MUST NOT 安装 SignPath 模块。`signingHashAlgorithms` SHALL 只含 `sha256`。

#### Scenario: RC 有凭据时 feed 与签名后字节同源

- **WHEN** `refs/heads/release/*` 的构建且四件 `SIGNPATH_*` 齐全
- **THEN** 每个 PE 在 `signIf` 内被签名并覆盖，随后才生成 `.blockmap` 与 `latest.yml`；该 yml 的 `sha512` 与发布出去的安装器字节一致

#### Scenario: nightly 不签

- **WHEN** `integration/nightly-*` 推送构建（即使已配置 SignPath secrets）
- **THEN** 不装模块、不传签名开关，产物名带 `-unsigned`，日志与注解出现 `WINDOWS_SIGNING nightly 未签名：…`

### Requirement: 签名请求由人工审批，发布者如实披露

workflow 提交签名请求后 SHALL 停在「等待审批」，SHALL NOT 假设自动放行；审批由 SignPath 项目的 Approvers
角色逐个请求完成，等待超时 SHALL 失败。发布说明与 `docs/release/signing.md` SHALL 写明证书主体是
**SignPath Foundation**，用户 UAC / 文件属性看到的发布者不是 mini-harness 项目名。

#### Scenario: 等待审批时构建不前进

- **WHEN** 请求已提交、Approvers 尚未批准
- **THEN** 打包步骤停在等待状态并输出「已提交 SignPath，等待人工审批」；批准后才继续生成 blockmap 与 feed

#### Scenario: 审批超时

- **WHEN** 超过单次请求上限仍未批准
- **THEN** 该步骤非 0 退出，`publish` job 不创建 release

### Requirement: 缺少凭据显式跳过，签名失败不降级

未配置 SignPath 四件凭据且未配置 PFX 时，构建 SHALL 保持未签名并继续，MUST 输出包含「未签名」的
`WINDOWS_SIGNING` 记录，产物名 SHALL 带 `-unsigned`，MUST NOT 静默通过。凭据齐全但签名失败（模块缺失、
请求失败、无产物、状态非 `Valid`）时 SHALL 让构建失败。有签名时 workflow SHALL 用
`Get-AuthenticodeSignature` 校验 setup、portable 与 `win-unpacked/mini-harness.exe`。

#### Scenario: 无凭据的 RC 构建

- **WHEN** `release/*` 构建但仓库没有 SignPath 与 PFX secrets
- **THEN** 日志与注解出现 `WINDOWS_SIGNING RC 未签名：…`，产物名含 `-unsigned`，workflow 继续到冒烟与发布

#### Scenario: 签名失败不降级

- **WHEN** 凭据齐全但 SignPath 返回错误或产物签名状态不是 `Valid`
- **THEN** 打包或校验步骤退出码非 0，`publish` job 因 `needs.package.result != 'success'` 不创建 release

### Requirement: Linux 校验和与 GPG 分离签名

发布 job SHALL 为所有安装包（`*.AppImage`、`*.deb`、`*.dmg`、`*.exe`、`*.zip`）生成 `checksums.txt`，
有 `LINUX_GPG_PRIVATE_KEY` 时再生成 `checksums.txt.asc`，两者生成后 SHALL 用 `sha256sum -c` 与
`gpg --verify` 自检并随 release 上传；缺失密钥时 SHALL 只上传 `checksums.txt` 并输出 `LINUX_SIGNING 未签名`。
任何 token、私钥或口令 MUST NOT 出现在日志、注解或发布说明中。文档 MUST NOT 把 GPG 描述成更新链路保护：
AppImage 的 blockmap 内嵌在文件尾部，`electron-updater` 只校验 feed 的 `sha512`，不读 `.asc`。

#### Scenario: 有 GPG 私钥

- **WHEN** `LINUX_GPG_PRIVATE_KEY` 已配置并跑 publish
- **THEN** `checksums.txt` 列出全部安装包摘要，`checksums.txt.asc` 通过 `gpg --verify checksums.txt.asc checksums.txt`，日志只有 `LINUX_SIGNING 已签名`

#### Scenario: 没有 GPG 私钥

- **WHEN** `LINUX_GPG_PRIVATE_KEY` 未配置
- **THEN** `checksums.txt` 仍生成且 `sha256sum -c` 通过，`checksums.txt.asc` 不存在，日志出现 `LINUX_SIGNING 未签名：…`
