/**
 * Electron 主进程：安装便携运行时 → 调包内 start 脚本 → 开窗口。
 * `--smoke` 走同一条路径但不建窗口：起服务、查首页与 /api/health、停止、退出，
 * CI 用它验证「安装/解包 → 启动 → health 200 → 首页 200 → 退出」。
 *
 * 更新：桌面壳自己检查更新、后台下载、重启安装（electron-updater）。
 * `--check-update` 只读 feed 并打印元数据；`MINIHNS_UPDATE_E2E_FROM` 是本地/CI 的
 * 0.1.0 → 0.1.1 真机验证模式（详见 docs/verification/app-auto-update/）。
 */

import { app, BrowserWindow, dialog, ipcMain, shell } from 'electron'
import electronUpdater from 'electron-updater'
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

import { bundledRuntimeDir, ensureRuntime } from './runtime.mjs'
import { probeEndpoints, startPortable } from './supervisor.mjs'
import { createUpdater } from './updater.mjs'
import {
  classifyUpdateError,
  compareVersions,
  feedFileName,
  normalizeFeedUrl,
  parseAppUpdateYml,
  parseLatestYml,
} from './updater-core.mjs'

const sourceDir = dirname(fileURLToPath(import.meta.url))
const smoke = process.argv.includes('--smoke')
const checkUpdate = process.argv.includes('--check-update')

/**
 * 真机更新验证的配置：优先环境变量；拿不到就读 temp 里的 marker。
 * Windows 的 NSIS 安装器负责拉起新版本，环境变量不保证透传，所以旧版本在退出前写 marker。
 */
function readE2EConfig() {
  const from = process.env.MINIHNS_UPDATE_E2E_FROM
  const result = process.env.MINIHNS_UPDATE_E2E_RESULT
  if (from !== undefined && from !== '' && result !== undefined) {
    return { from, result, marker: join(app.getPath('temp'), 'minihns-update-e2e.json') }
  }
  try {
    const markerPath = join(app.getPath('temp'), 'minihns-update-e2e.json')
    const parsed = JSON.parse(readFileSync(markerPath, 'utf8'))
    if (typeof parsed.from === 'string' && typeof parsed.result === 'string') {
      return { from: parsed.from, result: parsed.result, marker: markerPath }
    }
  } catch {
    // 没有 marker 就是正常运行。
  }
  return null
}

const e2e = readE2EConfig()

// CI 容器与 AppArmor 限制 unprivileged userns 时 Chromium 起不来。
// 只由显式环境变量打开；updater 拉起的子进程会继承它。
if (process.env.MINIHNS_NO_SANDBOX === '1') app.commandLine.appendSwitch('no-sandbox')

let services = null
let stopping = false
let updater = null

function shellLog(line) {
  process.stdout.write(`${line}\n`)
}

function prepareRuntime() {
  const userData = app.getPath('userData')
  mkdirSync(userData, { recursive: true })
  return ensureRuntime({
    sourceDir: bundledRuntimeDir(process.resourcesPath),
    userData,
    version: app.getVersion(),
  })
}

/**
 * 当前形态能不能自更新：
 * - portable exe 与 deb 明确不支持（只提示手动下载）；
 * - 未打包 / Linux 上不是 AppImage 时，没有可替换的安装位置，也不支持。
 */
function updaterSupport() {
  if (!app.isPackaged) return { supported: false, reason: 'unpacked' }
  if (process.env.PORTABLE_EXECUTABLE_DIR) return { supported: false, reason: 'portable' }
  if (process.platform === 'linux') {
    const marker = join(process.resourcesPath, 'package-type')
    const type = existsSync(marker) ? readFileSync(marker, 'utf8').trim() : ''
    if (type === 'deb') return { supported: false, reason: 'deb' }
    if (!process.env.APPIMAGE) return { supported: false, reason: 'unpacked' }
  }
  return { supported: true, reason: null }
}

async function stopServices() {
  if (services === null) return
  const current = services
  services = null
  stopping = true
  await current.stop()
}

/** 更新源：运行时环境变量优先，其次读构建期写进 resources 的 app-update.yml。 */
function resolveFeedUrl() {
  const fromEnv = normalizeFeedUrl(process.env.MINIHNS_UPDATE_URL)
  if (fromEnv !== null) return fromEnv
  try {
    const config = parseAppUpdateYml(readFileSync(join(process.resourcesPath, 'app-update.yml'), 'utf8'))
    return normalizeFeedUrl(config.url)
  } catch {
    return null
  }
}

/**
 * macOS 降级通道：未签名/未公证时 Squirrel 自动替换会被 Gatekeeper 拦住，
 * 所以只检查 + 下载 dmg，再由用户手动覆盖安装。
 */
function manualUpdateConfig() {
  if (process.platform !== 'darwin') return null
  return {
    feedUrl: resolveFeedUrl(),
    dir: join(app.getPath('downloads'), 'mini-harness-updates'),
    open: (file) => (file === null ? '没有可打开的安装包' : shell.openPath(file)),
  }
}

function buildUpdater() {
  const support = updaterSupport()
  const logger = { info: (line) => shellLog(line), error: (line) => shellLog(line) }
  const manual = manualUpdateConfig()
  const instance = createUpdater({
    app,
    // macOS 走降级通道（下载 dmg、人工覆盖），完全不碰 Squirrel 自动替换。
    autoUpdater: manual === null ? electronUpdater.autoUpdater : null,
    manual,
    logger,
    supported: support.supported,
    unsupportedReason: support.reason,
    feedUrl: process.env.MINIHNS_UPDATE_URL ?? null,
    beforeInstall: stopServices,
  })
  instance.subscribe((state) => {
    for (const window of BrowserWindow.getAllWindows()) {
      if (!window.isDestroyed()) window.webContents.send('updater:state', state)
    }
  })
  return instance
}

function wireIpc() {
  ipcMain.handle('updater:state', () => updater?.snapshot() ?? null)
  ipcMain.handle('updater:check', () => updater?.check() ?? null)
  ipcMain.handle('updater:install', () => updater?.install() ?? false)
}

async function runSmoke(resultPath = process.env.MINIHNS_SMOKE_RESULT) {
  const root = prepareRuntime()
  const started = await startPortable({ root, env: process.env })
  try {
    const probe = await probeEndpoints({ webUrl: started.webUrl, token: started.token })
    shellLog(`smoke: root=${root}`)
    shellLog(`smoke: version=${app.getVersion()}`)
    shellLog(`smoke: url=${started.webUrl}`)
    shellLog(`smoke: index=${probe.index} health=${probe.health}`)
    // portable 的 NSIS 启动器不把子进程 stdout 透出来，CI 用这个文件拿状态码。
    if (resultPath) {
      const result = {
        version: app.getVersion(),
        index: probe.index,
        health: probe.health,
        root,
        url: started.webUrl,
      }
      writeFileSync(resultPath, `${JSON.stringify(result)}\n`)
    }
    if (probe.index !== 200 || probe.health !== 200) {
      throw new Error(`冒烟失败：首页 ${probe.index}、health ${probe.health}`)
    }
  } finally {
    await started.stop()
  }
  shellLog('smoke: PASS')
}

/** 只读更新源并打印解析结果；不下载、不安装。 */
async function runCheckUpdate() {
  const feedUrl = normalizeFeedUrl(process.env.MINIHNS_UPDATE_URL)
  if (feedUrl === null) {
    shellLog('check-update: FAIL 更新源未设置或不是 http(s) 绝对地址（MINIHNS_UPDATE_URL）')
    app.exit(2)
    return
  }
  const url = `${feedUrl}/${feedFileName(process.platform)}`
  try {
    const response = await fetch(url)
    if (!response.ok) {
      throw Object.assign(new Error(`HttpError: ${response.status}`), { code: String(response.status) })
    }
    const feed = parseLatestYml(await response.text())
    const available = compareVersions(feed.version, app.getVersion()) > 0
    shellLog(`check-update: feed=${feed.version} current=${app.getVersion()} available=${available} url=${url}`)
    app.exit(0)
  } catch (error) {
    shellLog(`check-update: FAIL ${classifyUpdateError(error).message}`)
    app.exit(3)
  }
}

/**
 * 真机更新验证：
 * - 旧版本（`app.getVersion() === MINIHNS_UPDATE_E2E_FROM`）：检查 → 下载 → 停服务 → quitAndInstall；
 * - 新版本（被 updater 拉起）：跑与 `--smoke` 相同的路径，把版本与 health 写进结果文件后退出。
 */
async function runUpdateE2E(config) {
  if (app.getVersion() !== config.from) {
    shellLog(`update-e2e: installed version=${app.getVersion()} (from ${config.from})`)
    await runSmoke(config.result)
    rmSync(config.marker, { force: true })
    app.exit(0)
    return
  }

  // 安装器拉起的新进程未必继承环境变量，marker 是两段之间唯一可靠的交接。
  writeFileSync(config.marker, JSON.stringify({ from: config.from, result: config.result }))
  updater = buildUpdater()
  const terminal = new Promise((resolve) => {
    const unsubscribe = updater.subscribe((state) => {
      if (['downloaded', 'error', 'up-to-date', 'unsupported'].includes(state.phase)) {
        unsubscribe()
        resolve(state)
      }
    })
  })
  void updater.check()
  const state = await terminal
  shellLog(`update-e2e: phase=${state.phase} version=${state.version ?? '-'} message=${state.message ?? '-'}`)
  if (state.phase !== 'downloaded') {
    app.exit(1)
    return
  }
  const installed = await updater.install()
  // install 成功时 quitAndInstall 会接管退出，这条只在失败时打印。
  if (!installed) app.exit(1)
}

async function openWindow() {
  const root = prepareRuntime()
  services = await startPortable({ root, env: process.env })

  const window = new BrowserWindow({
    width: 1280,
    height: 860,
    show: false,
    backgroundColor: '#111418',
    webPreferences: {
      preload: join(sourceDir, 'preload.cjs'),
      // 令牌走 additionalArguments，渲染进程只从 argv 读一次，不进 URL、不进远程内容。
      additionalArguments: [`--minihns-token=${services.token}`],
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
    },
  })
  window.once('ready-to-show', () => window.show())
  // 更新面板里的「手动下载」是外链：交给系统浏览器，不在壳里再开一个窗口。
  window.webContents.setWindowOpenHandler(({ url }) => {
    void shell.openExternal(url)
    return { action: 'deny' }
  })
  await window.loadURL(services.webUrl)

  updater = buildUpdater()
  updater.startAutoCheck()
}

if (smoke) {
  app.whenReady().then(async () => {
    try {
      await runSmoke()
      app.exit(0)
    } catch (error) {
      shellLog(`smoke: FAIL ${error instanceof Error ? error.message : String(error)}`)
      app.exit(1)
    }
  })
} else if (checkUpdate) {
  app.whenReady().then(runCheckUpdate)
} else if (e2e !== null) {
  app.whenReady().then(async () => {
    try {
      await runUpdateE2E(e2e)
    } catch (error) {
      shellLog(`update-e2e: FAIL ${error instanceof Error ? error.stack ?? error.message : String(error)}`)
      app.exit(1)
    }
  })
} else {
  app.whenReady().then(() => {
    wireIpc()
    return openWindow()
  }).catch((error) => {
    dialog.showErrorBox('mini-harness 启动失败', error instanceof Error ? error.stack ?? error.message : String(error))
    app.exit(11)
  })
}

app.on('window-all-closed', () => {
  app.quit()
})

app.on('before-quit', (event) => {
  if (services === null || stopping) return
  event.preventDefault()
  stopping = true
  const current = services
  services = null
  current.stop().catch((error) => shellLog(`stop 失败：${error instanceof Error ? error.message : String(error)}`)).finally(() => app.quit())
})
