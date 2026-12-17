// 更新状态机：只依赖注入进来的 autoUpdater / app，不 import electron，
// 所以 `node --test` 能用假对象覆盖全部分支。

import { classifyUpdateError, compareVersions, normalizeFeedUrl } from './updater-core.mjs'

const CHECKABLE = new Set(['idle', 'up-to-date', 'available', 'error', 'downloaded'])

/**
 * @param {object} options
 * @param {object} options.app               electron app（只用 getVersion）
 * @param {object} options.autoUpdater       electron-updater 的 autoUpdater
 * @param {object} [options.logger]
 * @param {string} [options.platform]
 * @param {number} [options.delayMs]         启动后自动检查的延迟
 * @param {boolean} [options.supported]      当前形态是否支持自动更新
 * @param {string|null} [options.unsupportedReason]
 * @param {string|null} [options.feedUrl]    覆盖更新源（必须是 http(s)）
 * @param {() => Promise<void>} [options.beforeInstall] 安装前停服务
 */
export function createUpdater({
  app,
  autoUpdater,
  logger = console,
  platform = process.platform,
  delayMs = 10_000,
  supported = true,
  unsupportedReason = null,
  feedUrl = null,
  beforeInstall = async () => {},
  setTimer = setTimeout,
  clearTimer = clearTimeout,
}) {
  const currentVersion = app.getVersion()
  const listeners = new Set()
  let timer = null
  let checking = false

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
  }

  function unsupportedMessage(reason) {
    if (reason === 'portable') return '当前版本（便携版）不支持自动更新，请手动下载'
    if (reason === 'deb') return '当前版本（deb）不支持自动更新，请手动下载'
    if (reason === 'unpacked') return '当前版本（开发模式）不支持自动更新'
    return '当前版本不支持自动更新，请手动下载'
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
      publish({ phase: 'up-to-date', version: null, message: '已是最新版本', canInstall: false })
      return
    }
    publish({ phase: 'available', version, message: `发现新版本 ${version}`, canInstall: false })
  }

  function onNotAvailable() {
    publish({ phase: 'up-to-date', version: null, message: '已是最新版本', canInstall: false })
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
  for (const [event, handler] of Object.entries(handlers)) autoUpdater.on(event, handler)

  autoUpdater.autoDownload = true
  // Linux 的 AppImageUpdater 在「非强制重启」分支会同步启动新 AppImage 并阻塞退出，
  // 所以只在 Windows/macOS 允许退出时静默安装；Linux 走显式「重启并安装」。
  autoUpdater.autoInstallOnAppQuit = platform !== 'linux'

  const normalized = normalizeFeedUrl(feedUrl)
  if (normalized !== null) autoUpdater.setFeedURL({ provider: 'generic', url: normalized })

  async function check() {
    if (!supported) {
      publish({ phase: 'unsupported', message: unsupportedMessage(unsupportedReason), canCheck: false })
      return snapshot()
    }
    if (!CHECKABLE.has(state.phase) || checking) return snapshot()
    checking = true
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

  async function install() {
    if (state.phase !== 'downloaded') return false
    publish({ phase: 'installing', message: '正在重启并安装…', canCheck: false, canInstall: false })
    try {
      await beforeInstall()
    } catch (error) {
      logger.error?.(`安装前停服务失败：${error?.message ?? error}`)
      publish({ phase: 'error', message: '停止本地服务失败，未安装', canCheck: true, canInstall: true })
      return false
    }
    autoUpdater.quitAndInstall(false, true)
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
    for (const [event, handler] of Object.entries(handlers)) autoUpdater.removeListener(event, handler)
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
    install,
    startAutoCheck,
    dispose,
  }
}
