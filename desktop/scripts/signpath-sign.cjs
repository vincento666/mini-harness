// electron-builder 的自定义 Windows 签名函数（`win.signtoolOptions.sign`）。
//
// 为什么必须挂在打包阶段，而不是打完包再签：electron-builder 的 NsisTarget 先
// `signIf(installerPath)`、再 `createBlockmap(installerPath)`（app-builder-lib
// 26.17.0 `out/targets/nsis/NsisTarget.js`），`desktop/scripts/build-feed.mjs` 又在打包之后
// 才按最终字节算 sha512。安装器一旦在 blockmap / latest.yml 生成后再被签名，块索引与 sha512
// 都会对不上，自动更新必然失败。这个钩子让签名发生在字节定型之前：应用 exe、卸载器、
// 安装器、portable 逐个签完才进 blockmap 与 feed。
//
// 签名走 SignPath 官方 PowerShell 模块（`Submit-SigningRequest -InputArtifactPath ... -WaitForCompletion`，
// 见 docs/release/signing.md）；token 只从环境变量读，脚本里不出现任何密钥。
const { execFileSync } = require('node:child_process')
const { copyFileSync, existsSync, rmSync } = require('node:fs')
const { basename } = require('node:path')

/** 四件齐全才启用；缺任一项按「未签名」处理，不阻断构建（forceCodeSigning 保持 false）。 */
const REQUIRED_ENV = [
  'SIGNPATH_ORGANIZATION_ID',
  'SIGNPATH_PROJECT_SLUG',
  'SIGNPATH_SIGNING_POLICY_SLUG',
  'SIGNPATH_API_TOKEN',
]

function missingEnv(env) {
  return REQUIRED_ENV.filter((name) => !env[name])
}

function isConfigured(env = process.env) {
  return missingEnv(env).length === 0
}

/** PowerShell 单引号字面量：路径里可能出现 `'`，按 PS 规则翻倍转义。 */
function psLiteral(value) {
  return `'${String(value).replace(/'/g, "''")}'`
}

/**
 * 生成传给 `pwsh -EncodedCommand` 的脚本。密钥只以 `$env:` 引用；
 * `-Origin` 只在 GitHub Actions 里给（OSS 项目的来源校验需要它）。
 */
function buildScript(file, output) {
  return `$ErrorActionPreference = 'Stop'
$params = @{
  InputArtifactPath = ${psLiteral(file)}
  OutputArtifactPath = ${psLiteral(output)}
  Force = $true
  OrganizationId = $env:SIGNPATH_ORGANIZATION_ID
  ProjectSlug = $env:SIGNPATH_PROJECT_SLUG
  SigningPolicySlug = $env:SIGNPATH_SIGNING_POLICY_SLUG
  ApiToken = $env:SIGNPATH_API_TOKEN
  WaitForCompletion = $true
  WaitForCompletionTimeoutInSeconds = 1800
}
if ($env:SIGNPATH_ARTIFACT_CONFIGURATION_SLUG) {
  $params['ArtifactConfigurationSlug'] = $env:SIGNPATH_ARTIFACT_CONFIGURATION_SLUG
}
if ($env:GITHUB_ACTIONS -eq 'true') {
  $branch = if ($env:GITHUB_HEAD_REF) { $env:GITHUB_HEAD_REF } else { $env:GITHUB_REF_NAME }
  $params['Origin'] = @{
    RepositoryData = @{
      SourceControlManagementType = 'git'
      Url = "$env:GITHUB_SERVER_URL/$env:GITHUB_REPOSITORY"
      BranchName = $branch
      CommitId = $env:GITHUB_SHA
    }
    BuildData = @{ Url = "$env:GITHUB_SERVER_URL/$env:GITHUB_REPOSITORY/actions/runs/$env:GITHUB_RUN_ID" }
  }
}
Submit-SigningRequest @params
$sig = Get-AuthenticodeSignature -FilePath ${psLiteral(output)}
if ($sig.Status -ne 'Valid') {
  throw "签名校验失败：$($sig.Status) $($sig.StatusMessage)"
}
`
}

/**
 * `run` 可注入（单测用），默认真起 pwsh；`log` 同理。
 * 返回值和 electron-builder 的约定一致：签了返回 true，未配置返回 false。
 */
function createSigner({ env = process.env, run = null, log = console.log } = {}) {
  const execute =
    run ??
    ((script) =>
      execFileSync(
        'pwsh',
        ['-NoProfile', '-NonInteractive', '-EncodedCommand', Buffer.from(script, 'utf16le').toString('base64')],
        { stdio: 'inherit' },
      ))

  return async function sign(configuration) {
    const missing = missingEnv(env)
    if (missing.length > 0) {
      log(`::notice::WINDOWS_SIGNING 未签名：缺少 ${missing.join(' / ')}`)
      return false
    }
    const file = configuration.path
    const output = `${file}.signed`
    execute(buildScript(file, output))
    if (!existsSync(output)) {
      throw new Error(`SignPath 没有返回签名产物：${output}`)
    }
    copyFileSync(output, file)
    rmSync(output, { force: true })
    log(`::notice::WINDOWS_SIGNING 已签名（SignPath）：${basename(file)}`)
    return true
  }
}

module.exports = createSigner()
module.exports.createSigner = createSigner
module.exports.buildScript = buildScript
module.exports.isConfigured = isConfigured
module.exports.REQUIRED_ENV = REQUIRED_ENV
