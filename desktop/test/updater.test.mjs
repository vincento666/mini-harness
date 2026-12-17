import assert from 'node:assert/strict'
import { EventEmitter } from 'node:events'
import { test } from 'node:test'

import { createUpdater } from '../src/updater.mjs'

function fakeUpdater({ version = '0.1.1', fail = null } = {}) {
  const emitter = new EventEmitter()
  const calls = { check: 0, setFeedURL: [], quitAndInstall: [], removeListener: 0 }
  const autoUpdater = {
    on: (event, handler) => emitter.on(event, handler),
    removeListener: (event, handler) => {
      calls.removeListener += 1
      emitter.removeListener(event, handler)
    },
    checkForUpdates: async () => {
      calls.check += 1
      if (fail !== null) throw fail
      emitter.emit('checking-for-update')
      emitter.emit('update-available', { version })
      return { updateInfo: { version } }
    },
    setFeedURL: (options) => calls.setFeedURL.push(options),
    quitAndInstall: (...args) => calls.quitAndInstall.push(args),
    emit: (event, payload) => emitter.emit(event, payload),
    autoDownload: false,
    autoInstallOnAppQuit: false,
  }
  return { autoUpdater, calls }
}

function makeUpdater(overrides = {}) {
  const { autoUpdater, calls } = fakeUpdater(overrides)
  const logs = []
  const updater = createUpdater({
    app: { getVersion: () => overrides.currentVersion ?? '0.1.0' },
    autoUpdater,
    logger: { info: (line) => logs.push(line), error: (line) => logs.push(line) },
    delayMs: 10_000,
    setTimer: () => ({ unref: () => {} }),
    ...overrides.options,
  })
  return { updater, autoUpdater, calls, logs }
}

test('检查到更高版本 → available，下载进度与完成态', async () => {
  const { updater, autoUpdater, calls } = makeUpdater()
  const seen = []
  updater.subscribe((state) => seen.push(state.phase))

  await updater.check()
  assert.equal(updater.snapshot().phase, 'available')
  assert.equal(updater.snapshot().message, '发现新版本 0.1.1')
  assert.equal(calls.check, 1)

  autoUpdater.emit('download-progress', { percent: 0, transferred: 0, total: 100 })
  autoUpdater.emit('download-progress', { percent: 55.4, transferred: 55, total: 100 })
  assert.equal(updater.snapshot().phase, 'downloading')
  assert.equal(updater.snapshot().percent, 55)

  autoUpdater.emit('update-downloaded', { version: '0.1.1' })
  assert.equal(updater.snapshot().phase, 'downloaded')
  assert.equal(updater.snapshot().canInstall, true)
  assert.match(updater.snapshot().message, /已下载/)
  assert.ok(seen.includes('available'))
  assert.ok(seen.includes('downloading'))
})

test('feed 版本不高于当前版本 → up-to-date，不进入下载', async () => {
  const { updater, autoUpdater } = makeUpdater({ version: '0.1.0' })
  await updater.check()
  autoUpdater.emit('update-available', { version: '0.1.0' })
  assert.equal(updater.snapshot().phase, 'up-to-date')
  assert.equal(updater.snapshot().version, null)

  updater.dispose()
  const second = makeUpdater({ version: '0.0.9', options: { currentVersion: '0.1.0' } })
  await second.updater.check()
  second.autoUpdater.emit('update-available', { version: '0.0.9' })
  assert.equal(second.updater.snapshot().phase, 'up-to-date')
})

test('error 事件按类给出中文，校验失败不允许安装', async () => {
  const { updater, autoUpdater } = makeUpdater()
  autoUpdater.emit('error', { code: 'ERR_UPDATER_INVALID_SIGNATURE' })
  assert.equal(updater.snapshot().phase, 'error')
  assert.equal(updater.snapshot().message, '更新包校验失败，已放弃安装')
  assert.equal(updater.snapshot().canInstall, false)
  assert.equal(await updater.install(), false)
})

test('检查抛网络错误 → 网络文案，且可重试', async () => {
  const { updater } = makeUpdater({ options: {} })
  const { autoUpdater } = fakeUpdater({ fail: Object.assign(new Error('getaddrinfo ENOTFOUND'), { code: 'ENOTFOUND' }) })
  const failing = createUpdater({
    app: { getVersion: () => '0.1.0' },
    autoUpdater,
    logger: { info: () => {}, error: () => {} },
  })
  await failing.check()
  assert.equal(failing.snapshot().phase, 'error')
  assert.equal(failing.snapshot().message, '检查更新失败：网络不可达')
  assert.equal(failing.snapshot().canCheck, true)
  updater.dispose()
})

test('不支持形态：check 不发请求，给出形态文案', async () => {
  const { updater, calls } = makeUpdater({
    options: { supported: false, unsupportedReason: 'portable' },
  })
  const state = await updater.check()
  assert.equal(state.phase, 'unsupported')
  assert.match(state.message, /便携版/)
  assert.equal(calls.check, 0)
  assert.equal(await updater.install(), false)
})

test('安装：先停服务再 quitAndInstall(false, true)', async () => {
  const order = []
  const { updater, autoUpdater, calls } = makeUpdater({
    options: { beforeInstall: async () => order.push('stop') },
  })
  autoUpdater.quitAndInstall = (...args) => {
    order.push('quitAndInstall')
    calls.quitAndInstall.push(args)
  }
  await updater.check()
  autoUpdater.emit('update-downloaded', { version: '0.1.1' })
  assert.equal(await updater.install(), true)
  assert.deepEqual(order, ['stop', 'quitAndInstall'])
  assert.deepEqual(calls.quitAndInstall[0], [false, true])
  assert.equal(updater.snapshot().phase, 'installing')
})

test('停服务失败则放弃安装', async () => {
  const { updater, autoUpdater, calls } = makeUpdater({
    options: {
      beforeInstall: async () => {
        throw new Error('stop failed')
      },
    },
  })
  await updater.check()
  autoUpdater.emit('update-downloaded', { version: '0.1.1' })
  assert.equal(await updater.install(), false)
  assert.equal(calls.quitAndInstall.length, 0)
  assert.equal(updater.snapshot().phase, 'error')
  assert.equal(updater.snapshot().message, '停止本地服务失败，未安装')
})

test('autoInstallOnAppQuit 只在非 Linux 打开；feed 覆盖只接受 http(s)', () => {
  const linux = makeUpdater({ options: { platform: 'linux', feedUrl: 'http://127.0.0.1:8100/' } })
  assert.equal(linux.autoUpdater.autoInstallOnAppQuit, false)
  assert.deepEqual(linux.calls.setFeedURL[0], { provider: 'generic', url: 'http://127.0.0.1:8100' })

  const windows = makeUpdater({ options: { platform: 'win32', feedUrl: 'file:///tmp/feed' } })
  assert.equal(windows.autoUpdater.autoInstallOnAppQuit, true)
  assert.equal(windows.calls.setFeedURL.length, 0)
})

test('启动后延迟自动检查：默认 10 秒，unsupported 不排程', () => {
  let timer = null
  const scheduled = []
  const { updater, calls } = makeUpdater({
    options: {
      setTimer: (fn, ms) => {
        timer = fn
        scheduled.push(ms)
        return { unref: () => {} }
      },
    },
  })
  updater.startAutoCheck()
  assert.deepEqual(scheduled, [10_000])
  timer()
  assert.equal(calls.check, 1)

  const unsupported = makeUpdater({ options: { supported: false, unsupportedReason: 'deb', setTimer: (fn, ms) => { scheduled.push(ms); return null } } })
  unsupported.updater.startAutoCheck()
  assert.deepEqual(scheduled, [10_000])
})
