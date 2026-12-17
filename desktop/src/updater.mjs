// 更新状态机：只依赖注入进来的 autoUpdater / app，不 import electron，
// 所以 `node --test` 能用假对象覆盖全部分支。
//
// 交互按 DSH 官方版收敛：
// - 启动后静默检查，不弹窗、不自动下载（autoDownload = false）；
// - 用户确认「下载」后才后台下载并给进度；
// - 下载完成后再确认一次「重启并安装」（提示会中断正在跑的任务），
//   然后 quitAndInstall(true, true)：NSIS 用 /S 静默安装并 --force-run 自动重启。
//
// 两种通道：
// - 自动（Windows NSIS / Linux AppImage）：electron-updater 检查、下载、重启安装；
// - 降级（macOS）：自己读 feed、下载 dmg、打开安装包，由用户手动覆盖（未签名/未公证时不做 Squirrel 自动替换）。

import { downloadFile, fetchLatestFeed, manualDownloadPath } from './manual-update.mjs'
import {
  classifyUpdateError,
  compareVersions,
  normalizeFeedUrl,
  pickMacPayload,
} from './updater-core.mjs'

const CHECKABLE = new Set(['idle', 'up-to-date', 'available', 'error'])

function unsupportedMessage(reason) {
  if (reason === 'portable') return '当前版本（便携版）不支持自动更新，请手动下载'
  if (reason === 'zip') return '当前版本（zip 解压版）不支持自动更新，请手动下载'
  if (reason === 'deb') return '当前版本（deb）不支持自动更新，请手动下载'
  if (reason === 'unpacked') return '当前版本（开发模式/解压运行）不支持自动更新，请手动下载'
  return '当前版本不支持自动更新，请手动下载'
}

/**
 * @param {object} options
 * @param {object} options.app               electron app（只用 getVersion）
 * @param {object|null} [options.autoUpdater] electron-updater 的 autoUpdater；manual 模式下可省略
 * @param {object} [options.logger]
 * @param {string} [options.platform]
 * @param {number} [options.delayMs]         启动后自动检查的延迟
 * @param {boolean} [options.supported]      当前形态是否支持更新检查
 * @param {string|null} [options.unsupportedReason]
 * @param {string|null} [options.feedUrl]    自动通道的更新源覆盖（必须是 http(s)）
 * @param {object|null} [options.manual]     { feedUrl, dir, fetchImpl, open }：macOS 降级通道
 * @param {() => Promise<void>} [options.beforeInstall] 自动通道安装前停服务
 */
export function createUpdater({
  app,
  autoUpdater = null,
  logger = console,
  platform = process.platform,
  delayMs = 10_000,
  supported = true,
  unsupportedReason = null,
  feedUrl = null,
  manual = null,
  beforeInstall = async () => {},
  setTimer = setTimeout,
  clearTimer = clearTimeout,
}) {
  const currentVersion = app.getVersion()
  const listeners = new Set()
  let timer = null
  let checking = false
  let pendingManual = null

  const state = {
    phase: supported ? 'idle' : 'unsupported',
    currentVersion,
    version: null,
    percent: 0,
    transferred: 0,
    total: 0,
    message: supported ? null : unsupportedMessage(unsupportedReason),
    canCheck: supported,
    canInstall: false,
    unsupportedReason: supported ? null : unsupportedReason,
    manual: manual !== null,
    filePath: null,
  }

  function snapshot() {
    return { ...state }
  }

  function publish(patch) {
    Object.assign(state, patch)
    const copy = snapshot()
    for (const listener of listeners) listener(copy)
    if (patch.phase !== undefined) logger.info?.(`updater: ${patch.phase}${copy.version ? ` ${copy.version}` : ''}`)
  }

  function onChecking() {
    publish({ phase: 'checking', message: null, percent: 0, transferred: 0, total: 0 })
  }

  function onAvailable(info) {
    const version = typeof info?.version === 'string' ? info.version : null
    if (version === null || compareVersions(version, currentVersion) <= 0) {
      publish({ phase: 'up-to-date', version: null, message: '已是最新版本', canInstall: false, canCheck: true })
      return
    }
    // autoDownload = false：这里只报「有新版本」，下载要等用户确认。
    // canCheck 必须跟着复位：check() 开头把它关了，只有这里（和 onNotAvailable / onError）能开回来，
    // 漏了它「检查更新」按钮就永久禁用，得重启应用（UAT U2）。
    publish({ phase: 'available', version, message: `发现新版本 ${version}`, canInstall: false, canCheck: true })
  }

  function onNotAvailable() {
    publish({ phase: 'up-to-date', version: null, message: '已是最新版本', canInstall: false, canCheck: true })
  }

  function onProgress(progress) {
    const total = Number(progress?.total ?? 0)
    const transferred = Number(progress?.transferred ?? 0)
    const percent = Number.isFinite(progress?.percent) ? Math.round(progress.percent) : 0
    publish({ phase: 'downloading', percent, transferred, total })
  }

  function onDownloaded(info) {
    const version = typeof info?.version === 'string' ? info.version : state.version
    publish({
      phase: 'downloaded',
      version,
      percent: 100,
      message: `新版本 ${version ?? ''} 已下载，重启后安装`.trim(),
      canInstall: true,
      canCheck: false,
    })
  }

  function onError(error) {
    checking = false
    const { kind, message } = classifyUpdateError(error)
    logger.error?.(`updater error (${kind}): ${error?.message ?? error}`)
    publish({ phase: 'error', message, canInstall: false, canCheck: true, errorKind: kind })
  }

  const handlers = {
    'checking-for-update': onChecking,
    'update-available': onAvailable,
    'update-not-available': onNotAvailable,
    'download-progress': onProgress,
    'update-downloaded': onDownloaded,
    error: onError,
  }

  if (manual === null) {
    for (const [event, handler] of Object.entries(handlers)) autoUpdater.on(event, handler)
    // DSH 交互：不自动下载；退出时也不静默装（安装必须经用户确认）。
    autoUpdater.autoDownload = false
    autoUpdater.autoInstallOnAppQuit = false
    const normalized = normalizeFeedUrl(feedUrl)
    if (normalized !== null) autoUpdater.setFeedURL({ provider: 'generic', url: normalized })
  }

  async function manualCheck() {
    const normalized = normalizeFeedUrl(manual.feedUrl)
    if (normalized === null) {
      publish({ phase: 'error', message: '检查更新失败：更新源未配置', canCheck: true })
      return
    }
    publish({ phase: 'checking', message: null, percent: 0, transferred: 0, total: 0, canCheck: false })
    try {
      const feed = await fetchLatestFeed({ feedUrl: normalized, platform, fetchImpl: manual.fetchImpl })
      if (compareVersions(feed.version, currentVersion) <= 0) {
        publish({ phase: 'up-to-date', version: null, message: '已是最新版本', canCheck: true })
        return
      }
      const payload = pickMacPayload(feed.files)
      if (payload === null) {
        publish({ phase: 'error', message: '检查更新失败：更新源没有可用安装包', canCheck: true })
        return
      }
      pendingManual = { version: feed.version, payload, feedUrl: normalized }
      publish({ phase: 'available', version: feed.version, message: `发现新版本 ${feed.version}`, canInstall: false })
    } catch (error) {
      onError(error)
    }
  }

  async function manualDownload() {
    if (pendingManual === null) return false
    const { version, payload, feedUrl: base } = pendingManual
    publish({ phase: 'downloading', percent: 0, transferred: 0, total: 0, message: `正在下载 ${version}` })
    try {
      const dest = manualDownloadPath(manual.dir, version, payload.url)
      const url = new URL(payload.url, `${base}/`).toString()
      const downloaded = await downloadFile({
        url,
        dest,
        sha512: payload.sha512 ?? null,
        fetchImpl: manual.fetchImpl,
        onProgress: (progress) => onProgress(progress),
      })
      publish({
        phase: 'downloaded',
        version,
        percent: 100,
        filePath: downloaded.path,
        canInstall: true,
        canCheck: false,
        message: `新版本 ${version} 已下载，打开安装包后手动覆盖安装`,
      })
      return true
    } catch (error) {
      onError(error)
      return false
    }
  }

  async function check() {
    if (!supported) {
      publish({ phase: 'unsupported', message: unsupportedMessage(unsupportedReason), canCheck: false })
      return snapshot()
    }
    if (!CHECKABLE.has(state.phase) || checking) return snapshot()
    checking = true

    if (manual !== null) {
      await manualCheck()
      checking = false
      return snapshot()
    }

    publish({ phase: 'checking', message: null, percent: 0, transferred: 0, total: 0, canCheck: false })
    try {
      const result = await autoUpdater.checkForUpdates()
      if (result === null || result === undefined) {
        checking = false
        publish({ phase: 'error', message: '检查更新失败：更新器未启用', canCheck: true })
      }
    } catch (error) {
      onError(error)
    } finally {
      checking = false
      if (state.phase === 'checking') {
        // 事件没来（例如被取消）时不要卡在 checking。
        publish({ phase: 'error', message: '检查更新失败：没有响应', canCheck: true })
      }
    }
    return snapshot()
  }

  /** 用户确认「下载」后才开始；autoDownload 必须保持 false。 */
  async function download() {
    if (!supported || state.phase !== 'available') return false
    if (manual !== null) return await manualDownload()

    publish({ phase: 'downloading', percent: 0, transferred: 0, total: 0, message: null })
    try {
      await autoUpdater.downloadUpdate()
    } catch (error) {
      onError(error)
    }
    return state.phase === 'downloaded'
  }

  async function openManualInstaller() {
    publish({ phase: 'installing', message: '正在打开安装包…', canCheck: false, canInstall: false })
    try {
      const failure = await manual.open(state.filePath)
      if (typeof failure === 'string' && failure !== '') throw new Error(failure)
      publish({
        phase: 'downloaded',
        message: '已打开安装包：把 mini-harness 拖进「应用程序」覆盖安装；未签名包首次打开需在「系统设置 → 隐私与安全性」点「仍要打开」',
        canInstall: true,
        canCheck: false,
      })
      return true
    } catch (error) {
      logger.error?.(`打开安装包失败：${error?.message ?? error}`)
      publish({ phase: 'error', message: `打开安装包失败：${error?.message ?? error}`, canInstall: true, canCheck: true })
      return false
    }
  }

  async function install() {
    if (state.phase !== 'downloaded') return false
    if (manual !== null) return await openManualInstaller()

    publish({ phase: 'installing', message: '正在重启并安装…', canCheck: false, canInstall: false })
    try {
      await beforeInstall()
    } catch (error) {
      logger.error?.(`安装前停服务失败：${error?.message ?? error}`)
      publish({ phase: 'error', message: '停止本地服务失败，未安装', canCheck: true, canInstall: true })
      return false
    }
    // isSilent=true → NSIS /S；isForceRunAfter=true → 自动重启（带 --updated）。
    autoUpdater.quitAndInstall(true, true)
    return true
  }

  function startAutoCheck() {
    if (!supported || timer !== null) return
    timer = setTimer(() => {
      timer = null
      void check()
    }, delayMs)
    timer?.unref?.()
  }

  function dispose() {
    if (timer !== null) clearTimer(timer)
    timer = null
    if (manual === null) {
      for (const [event, handler] of Object.entries(handlers)) autoUpdater.removeListener(event, handler)
    }
    listeners.clear()
  }

  return {
    snapshot,
    subscribe(listener) {
      listeners.add(listener)
      listener(snapshot())
      return () => listeners.delete(listener)
    },
    check,
    download,
    install,
    startAutoCheck,
    dispose,
  }
}
