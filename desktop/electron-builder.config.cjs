// 桌面分发：Electron 壳 + electron-updater。
//
// 写成 CJS 而不是 YAML 的原因：签名与产物名要按环境分支（有证书才去掉 -unsigned、
// 才开 hardenedRuntime/公证），YAML 无法表达「键不存在」。字段语义与旧 electron-builder.yml
// 逐项一致，差异只在 mac 签名、publish 与 Windows 的 zip 通道标记。
//
// 形状对齐 DSH：Windows 出 NSIS + portable + zip（热更新只走 NSIS）、macOS 出 dmg + zip、
// Linux 出 AppImage + deb。

const { execFileSync } = require('node:child_process')
const { existsSync, writeFileSync } = require('node:fs')
const { join } = require('node:path')

/** 签名需要五个 secrets；CSC_NAME 可选（缺省由 electron-builder 从 CSC_LINK 自动找）。 */
const SIGNING_ENV = ['CSC_LINK', 'CSC_KEY_PASSWORD', 'APPLE_ID', 'APPLE_APP_SPECIFIC_PASSWORD', 'APPLE_TEAM_ID']

function missingSigningEnv() {
  return SIGNING_ENV.filter((name) => !process.env[name])
}

/** 只有五个 secrets 齐全才真正签名/公证；缺项降级为未签名，并打印缺哪个。 */
const macSigned = missingSigningEnv().length === 0

if (process.env.CSC_LINK && !macSigned) {
  console.warn(`macOS 签名配置不完整，缺 ${missingSigningEnv().join(' / ')}：本次按未签名构建`)
}

/**
 * Windows 代码签名（Authenticode）：PFX 走 `WIN_CSC_LINK`（优先）或 `CSC_LINK`，
 * 密码走 `WIN_CSC_KEY_PASSWORD`（优先）或 `CSC_KEY_PASSWORD`——这是 electron-builder
 * 的既有约定，不另造变量。缺任一项就保持未签名（`forceCodeSigning: false` 不阻断构建）。
 */
const winCscLink = process.env.WIN_CSC_LINK || process.env.CSC_LINK
const winCscPassword = process.env.WIN_CSC_KEY_PASSWORD || process.env.CSC_KEY_PASSWORD
const winSigned = Boolean(winCscLink) && Boolean(winCscPassword)

if (winCscLink && !winSigned) {
  console.warn('Windows 签名配置不完整，缺 CSC_KEY_PASSWORD / WIN_CSC_KEY_PASSWORD：本次按未签名构建')
}

/**
 * SignPath（开源免费）只签 **RC / stable 通道**：workflow 在 `release/*` 的构建里把
 * `SIGNPATH_ENABLED` 置为 `'true'`，nightly 一律不置，保持未签名现状。
 * 挂的是 `win.signtoolOptions.sign` 自定义签名函数——它在打包阶段被调用（应用 exe、卸载器、
 * 安装器、portable 逐个签），所以 blockmap 与 latest*.yml 都基于签名后的最终字节；
 * 后置签名会让 sha512 与块索引失配，自动更新必失败（见 desktop/scripts/signpath-sign.cjs）。
 */
const SIGNPATH_ENV = ['SIGNPATH_ORGANIZATION_ID', 'SIGNPATH_PROJECT_SLUG', 'SIGNPATH_SIGNING_POLICY_SLUG', 'SIGNPATH_API_TOKEN']
const signpathMissing = SIGNPATH_ENV.filter((name) => !process.env[name])
const signpathRequested = process.env.SIGNPATH_ENABLED === 'true'
const signpathSigned = signpathRequested && signpathMissing.length === 0

if (signpathSigned) {
  console.log('::notice::WINDOWS_SIGNING SignPath 已启用（RC）：打包阶段逐个签 exe，逐个请求需在 SignPath 界面人工审批')
} else if (!signpathRequested) {
  // nightly / 本地构建：即便配了 secret 也不签，日志里必须写清未签名（workflow 另有更精确的注解）。
  console.log('::notice::WINDOWS_SIGNING 未签名：非 RC 通道或本地构建不启用 SignPath（nightly 只发未签名包）')
} else if (!winSigned) {
  console.log(`::notice::WINDOWS_SIGNING 未签名：RC 构建缺少 ${signpathMissing.join(' / ')} 或 PFX secrets`)
}

/** 未签名产物名固定带 unsigned；签名成功后去掉。 */
const winSuffix = winSigned || signpathSigned ? '' : '-unsigned'
const linuxSuffix = '-unsigned'
const macSuffix = macSigned ? '' : '-unsigned'

const macSigning = macSigned
  ? {
      identity: process.env.CSC_NAME || undefined,
      hardenedRuntime: true,
      gatekeeperAssess: false,
      entitlements: 'scripts/entitlements.mac.plist',
      entitlementsInherit: 'scripts/entitlements.mac.plist',
      notarize: true,
    }
  : {
      identity: null,
      notarize: false,
      hardenedRuntime: false,
    }

/**
 * 未签名构建的 ad-hoc 签名。
 *
 * arm64 的 macOS 上「bundle 里没有有效签名」和「签名被破坏」在 Gatekeeper 眼里是同一件事：
 * 用户双击拿到的是 `“mini-harness”已损坏，无法打开`（不是「无法验证开发者」），右键打开也救不回来。
 * 0.1.1 的 dmg 就是这么发出去的（`identity: null` 让 electron-builder 整段跳过签名）。
 * 所以没有证书时也必须整包 ad-hoc 签（`-`），让 dmg 里的签名链自洽；代价是仍未公证，
 * 用户首次打开会看到「无法验证开发者」，要去系统设置里放行——那是未签名内测的既定预期。
 *
 * 顺序不能反：先清扩展属性再签（从 dmg / zip 里解出来的文件带 quarantine 与 resource fork，
 * 签完再清就把封印破坏了），签完立刻 `--verify --deep --strict` 自检，不自洽就让构建红。
 */
function adHocSign(appPath) {
  if (!existsSync(appPath)) throw new Error(`找不到 .app：${appPath}`)
  execFileSync('xattr', ['-cr', appPath], { stdio: 'ignore' })
  console.log(`ad-hoc 签名（没有 Developer ID）：${appPath}`)
  execFileSync('codesign', ['--force', '--deep', '--sign', '-', '--timestamp=none', appPath], {
    stdio: 'inherit',
  })
  execFileSync('codesign', ['--verify', '--deep', '--strict', '--verbose=2', appPath], {
    stdio: 'inherit',
  })
}

module.exports = {
  appId: 'com.minihns.desktop',
  productName: 'mini-harness',
  copyright: 'Copyright © 2026 mini-harness',

  directories: {
    output: 'release',
  },

  files: ['src/**/*', 'package.json'],

  // 便携包整棵树（bin|runtime + lib + ui + start/stop）作为普通文件随包携带；
  // 首次启动时由壳复制到 userData 再运行（AppImage 是只读挂载）。
  extraResources: [
    {
      from: 'build/runtime',
      to: 'runtime',
    },
  ],

  artifactName: `mini-harness-\${version}-\${os}-\${arch}${macSuffix}.\${ext}`,

  // 更新源统一用 GitHub 的 tag release（formal release，非 prerelease）。
  // electron-builder 把 owner/repo/channel 写进 app-update.yml；上传由 CI 的 gh 完成
  // （每个 OS 只 --publish never 出包，避免三端并发写同一个 release）。
  publish: [
    {
      provider: 'github',
      owner: 'vincento666',
      repo: 'mini-harness',
      releaseType: 'release',
      channel: 'latest',
    },
  ],

  /**
   * zip 解压版没有安装器，不能走 NSIS 热更新。
   * 只在单独 `--win zip` 的构建里写 resources/install-channel=zip；
   * NSIS/portable 同一次构建里没有这个文件，避免误伤（见 README/证据的通道规则）。
   * 必须先判平台：macOS 的 appOutDir 下没有 `resources/`（资源在 .app/Contents 里）。
   */
  afterPack: async (context) => {
    // macOS 未签名构建：整包 ad-hoc 签（理由见 adHocSign 的注释）。有证书时交给
    // electron-builder 自己签，这里不插手，避免把 Developer ID 覆盖成 ad-hoc。
    if (context.electronPlatformName === 'darwin' && !macSigned) {
      adHocSign(join(context.appOutDir, `${context.packager.appInfo.productFilename}.app`))
    }
    if (context.electronPlatformName !== 'win32') return
    const targets = (context.targets ?? []).map((target) => target.name)
    if (targets.includes('zip')) {
      writeFileSync(join(context.appOutDir, 'resources', 'install-channel'), 'zip')
    }
  },

  win: {
    target: ['nsis', 'portable', 'zip'],
    // 有证书就签；没有就保持未签名，不阻断构建与其它验证。
    forceCodeSigning: false,
    artifactName: `mini-harness-\${version}-win-\${arch}${winSuffix}.\${ext}`,
    // SignPath 走自定义签名函数；只配 sha256，避免同一文件被签两遍（SignPath 每次都是一个签名请求）。
    // 只配 PFX 时不挂这个钩子，让 electron-builder 走自己的 signtool 路径。
    ...(signpathSigned
      ? { signtoolOptions: { sign: './scripts/signpath-sign.cjs', signingHashAlgorithms: ['sha256'] } }
      : {}),
  },

  nsis: {
    oneClick: false,
    // 按用户安装：静默更新不需要 UAC（per-machine 才会提权）。
    perMachine: false,
    allowElevation: false,
    allowToChangeInstallationDirectory: true,
    // 差分更新：产出 .exe.blockmap，electron-updater 按块下载。
    differentialPackage: true,
    artifactName: `mini-harness-\${version}-win-\${arch}-setup${winSuffix}.\${ext}`,
  },

  portable: {
    artifactName: `mini-harness-\${version}-win-\${arch}-portable${winSuffix}.\${ext}`,
  },

  mac: {
    target: ['dmg', 'zip'],
    category: 'public.app-category.developer-tools',
    artifactName: `mini-harness-\${version}-mac-\${arch}${macSuffix}.\${ext}`,
    ...macSigning,
  },

  linux: {
    category: 'Development',
    target: ['AppImage', 'deb'],
    artifactName: `mini-harness-\${version}-linux-\${arch}${linuxSuffix}.\${ext}`,
  },

  appImage: {
    artifactName: `mini-harness-\${version}-linux-\${arch}${linuxSuffix}.\${ext}`,
  },

  deb: {
    artifactName: `mini-harness-\${version}-linux-\${arch}${linuxSuffix}.\${ext}`,
  },
}
