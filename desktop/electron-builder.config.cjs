// 桌面分发：Electron 壳 + electron-updater。
//
// 写成 CJS 而不是 YAML 的原因：签名与产物名要按环境分支（有证书才去掉 -unsigned、
// 才开 hardenedRuntime/公证），YAML 无法表达「键不存在」。字段语义与旧 electron-builder.yml
// 逐项一致，差异只在 mac 签名与 publish。
//
// 形状对齐 DSH：Windows 只出 NSIS（+ 内测期 portable）、macOS 出 dmg + zip、Linux 出 AppImage + deb。

const DEFAULT_UPDATE_URL = 'https://github.com/vincento666/mini-harness/releases/download/update-feed'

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

/** 未签名产物名固定带 unsigned；签名成功后 macOS 才去掉。Windows 仍无证书，恒为 unsigned。 */
const winSuffix = '-unsigned'
const linuxSuffix = '-unsigned'
const macSuffix = macSigned ? '' : '-unsigned'

/** 更新源：构建期可用 MINIHNS_UPDATE_URL 覆盖（字符串会写进 app-update.yml）。 */
const updateUrl = process.env.MINIHNS_UPDATE_URL || DEFAULT_UPDATE_URL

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

  publish: [
    {
      provider: 'generic',
      url: updateUrl,
      channel: 'latest',
    },
  ],

  win: {
    target: [
      'nsis',
      // portable 单文件 exe：下载即用、不写安装目录；与自动更新互斥（PORTABLE_EXECUTABLE_DIR 时壳不启动 updater）。
      'portable',
    ],
    forceCodeSigning: false,
    artifactName: `mini-harness-\${version}-win-\${arch}${winSuffix}.\${ext}`,
  },

  nsis: {
    oneClick: false,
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
