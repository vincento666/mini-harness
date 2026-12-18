## ADDED Requirements

### Requirement: Windows 签名发生在打包阶段

Windows 构建 SHALL 在 electron-builder 打包阶段通过 `win.signtoolOptions.sign` 自定义签名函数完成
Authenticode 签名，使应用 exe、卸载器、安装器与 portable 的字节在 `.blockmap` 与 `latest*.yml` 生成前
定稿；MUST NOT 在 `latest*.yml` 或 `.blockmap` 生成之后改变安装器字节（那会使 `sha512` 与块索引失配）。
`signingHashAlgorithms` SHALL 只含 `sha256`，避免同一文件被重复提交签名。

#### Scenario: 有凭据时 feed 与签名后字节同源

- **WHEN** `SIGNPATH_ORGANIZATION_ID` / `SIGNPATH_PROJECT_SLUG` / `SIGNPATH_SIGNING_POLICY_SLUG` / `SIGNPATH_API_TOKEN` 齐全并跑 `desktop-package`
- **THEN** 每个 PE 文件在 `signIf` 内被签名并覆盖，随后才生成 `.blockmap` 与 `latest.yml`；该 yml 的 `sha512` 与发布出去的安装器字节一致

#### Scenario: 只配 PFX 时不挂 SignPath 钩子

- **WHEN** 只配置 `WIN_CSC_LINK` / `WIN_CSC_KEY_PASSWORD`
- **THEN** `win.signtoolOptions.sign` 不存在，electron-builder 继续走自带 signtool 路径；产物名不带 `-unsigned`

### Requirement: 缺少凭据必须显式跳过

未配置 SignPath 四件凭据且未配置 PFX 时，构建 SHALL 保持未签名并继续，同时 MUST 在日志与注解里输出
一行包含「未签名」的 `WINDOWS_SIGNING` 记录，产物名 SHALL 带 `-unsigned`；MUST NOT 静默通过。
凭据齐全但签名失败（模块缺失、请求失败、无签名产物、签名状态非 `Valid`）时 SHALL 让构建失败，MUST NOT
降级为未签名后继续发布。

#### Scenario: 无凭据的构建

- **WHEN** 仓库没有 SignPath 与 PFX secrets，跑 `desktop-package`
- **THEN** 日志与注解出现 `WINDOWS_SIGNING 未签名：…`，产物名为 `mini-harness-<version>-win-<arch>-setup-unsigned.exe`，workflow 继续到冒烟与发布

#### Scenario: 签名失败不降级

- **WHEN** 凭据齐全但 SignPath 返回错误或产物签名状态不是 `Valid`
- **THEN** 打包或校验步骤退出码非 0，`publish` job 因 `needs.package.result != 'success'` 不创建 release

### Requirement: Windows 签名校验作为发布门禁

有签名凭据时，workflow SHALL 用 `Get-AuthenticodeSignature` 校验 setup、portable 与
`release/win-unpacked/mini-harness.exe`，任一状态不是 `Valid` 即失败；校验结果 SHALL 以
`WINDOWS_SIGNATURE` 注解写入运行记录。

#### Scenario: 三个 exe 都是 Valid

- **WHEN** SignPath 签名成功并进入校验步骤
- **THEN** 三个文件各输出一条 `WINDOWS_SIGNATURE <name> status=Valid`，步骤退出码 0

### Requirement: Linux 校验和与 GPG 分离签名

发布 job SHALL 为所有安装包（`*.AppImage`、`*.deb`、`*.dmg`、`*.exe`、`*.zip`）生成 `checksums.txt`
（`sha256sum`），并在配置 `LINUX_GPG_PRIVATE_KEY` 时生成 `checksums.txt.asc`（GPG 分离签名）；生成后
SHALL 立即用 `sha256sum -c` 与 `gpg --verify` 自检，两个文件 SHALL 随 release 一起上传。缺少
`LINUX_GPG_PRIVATE_KEY` 时 SHALL 只上传 `checksums.txt`，并输出包含「未签名」的 `LINUX_SIGNING` 记录。
任何 token、私钥或口令 MUST NOT 出现在日志、注解或发布说明中。

#### Scenario: 有 GPG 私钥

- **WHEN** `LINUX_GPG_PRIVATE_KEY` 已配置并跑 publish
- **THEN** `assets/checksums.txt` 列出全部安装包摘要，`assets/checksums.txt.asc` 通过 `gpg --verify checksums.txt.asc checksums.txt`，日志只有 `LINUX_SIGNING 已签名`

#### Scenario: 没有 GPG 私钥

- **WHEN** `LINUX_GPG_PRIVATE_KEY` 未配置
- **THEN** `checksums.txt` 仍生成且 `sha256sum -c` 通过，`checksums.txt.asc` 不存在，日志与发布说明出现 `LINUX_SIGNING 未签名：…`

#### Scenario: 校验和漏掉安装包

- **WHEN** `assets/` 里存在某一端安装包却没被 `checksums.txt` 覆盖
- **THEN** 发布门禁失败（生成步骤的完整性检查或 UAT 的逐包比对不通过），不创建 release
