// electron-builder 的自定义 Windows 签名函数（`win.signtoolOptions.sign`），只在 RC / stable 通道启用。
// 必须挂在打包阶段：NsisTarget 先 `signIf` 再 `createBlockmap`，`build-feed.mjs` 又在打包后按最终字节
// 算 sha512；先打包再签会让块索引与 sha512 失配，自动更新必失败。凭据只从环境变量读，脚本里不出现密钥。
const { execFileSync } = require('node:child_process')
const { copyFileSync, existsSync, rmSync } = require('node:fs')
const { basename } = require('node:path')

const REQUIRED_ENV = [
  'SIGNPATH_ORGANIZATION_ID',
  'SIGNPATH_PROJECT_SLUG',
  'SIGNPATH_SIGNING_POLICY_SLUG',
  'SIGNPATH_API_TOKEN',
]

function missingEnv(env) {
  return REQUIRED_ENV.filter((name) => !env[name])
}

/** PowerShell 单引号字面量：路径里的 `'` 要翻倍。 */
function psLiteral(value) {
  return `'${String(value).replace(/'/g, "''")}'`
}

/** 生成 `pwsh -EncodedCommand` 的脚本；`-Origin` 只在 GitHub Actions 里给（OSS 来源校验需要）。 */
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
if ($sig.Status -ne 'Valid') { throw "签名校验失败：$($sig.Status) $($sig.StatusMessage)" }
`
}

/** `run` / `log` 可注入（单测）；返回值与 electron-builder 的约定一致：签了 true，未配置 false。 */
function createSigner({ env = process.env, run = null, log = console.log } = {}) {
  const execute =
    run ??
    ((script) =>
      execFileSync('pwsh', ['-NoProfile', '-NonInteractive', '-EncodedCommand', Buffer.from(script, 'utf16le').toString('base64')], {
        stdio: 'inherit',
      }))

  return async function sign(configuration) {
    const missing = missingEnv(env)
    if (missing.length > 0) {
      log(`::notice::WINDOWS_SIGNING 未签名：缺少 ${missing.join(' / ')}`)
      return false
    }
    const file = configuration.path
    const output = `${file}.signed`
    // 人工审批是预期状态：提交后这一步会停在「等待审批」，不是自动放行。
    log(`::notice::WINDOWS_SIGNING 已提交 SignPath，等待人工审批：${basename(file)}（Approvers 在 SignPath 界面批准）`)
    execute(buildScript(file, output))
    if (!existsSync(output)) throw new Error(`SignPath 没有返回签名产物：${output}`)
    copyFileSync(output, file)
    rmSync(output, { force: true })
    log(`::notice::WINDOWS_SIGNING 已签名（SignPath）：${basename(file)}`)
    return true
  }
}

module.exports = createSigner()
module.exports.createSigner = createSigner
module.exports.buildScript = buildScript
module.exports.REQUIRED_ENV = REQUIRED_ENV
