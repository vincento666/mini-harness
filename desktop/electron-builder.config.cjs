// 桌面分发：Electron 壳 + electron-updater。
//
// 写成 CJS 而不是 YAML 的原因：签名与产物名要按环境分支（有证书才去掉 -unsigned、
// 才开 hardenedRuntime/公证），YAML 无法表达「键不存在」。字段语义与旧 electron-builder.yml
// 逐项一致，差异只在 mac 签名、publish 与 Windows 的 zip 通道标记。
//
// 形状对齐 DSH：Windows 出 NSIS + portable + zip（热更新只走 NSIS）、macOS 出 dmg + zip、
// Linux 出 AppImage + deb。

const { writeFileSync } = require('node:fs')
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

/** 未签名产物名固定带 unsigned；签名成功后去掉。 */
const winSuffix = winSigned ? '' : '-unsigned'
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
