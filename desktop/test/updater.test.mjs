import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdtempSync, rmSync } from 'node:fs'
import { EventEmitter } from 'node:events'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { Readable } from 'node:stream'
import { test } from 'node:test'

import { createUpdater } from '../src/updater.mjs'

function fakeUpdater({ version = '0.1.1', fail = null } = {}) {
  const emitter = new EventEmitter()
  const calls = { check: 0, download: 0, setFeedURL: [], quitAndInstall: [], removeListener: 0 }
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
    downloadUpdate: async () => {
      calls.download += 1
      emitter.emit('download-progress', { percent: 55.4, transferred: 55, total: 100 })
      emitter.emit('update-downloaded', { version })
      return []
    },
    setFeedURL: (options) => calls.setFeedURL.push(options),
    quitAndInstall: (...args) => calls.quitAndInstall.push(args),
    emit: (event, payload) => emitter.emit(event, payload),
    autoDownload: true,
    autoInstallOnAppQuit: true,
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

test('检查到更高版本 → available；autoDownload=false，确认后才下载', async () => {
  const { updater, calls } = makeUpdater()
  const seen = []
  updater.subscribe((state) => seen.push(state.phase))

  await updater.check()
  assert.equal(updater.snapshot().phase, 'available')
  assert.equal(updater.snapshot().message, '发现新版本 0.1.1')
  assert.equal(calls.check, 1)
  // 静默检查：不自动下载，也不给出安装按钮。
  assert.equal(calls.download, 0)
  assert.equal(updater.snapshot().canInstall, false)
  // 检查成功后按钮必须回来，否则用户点过一次就再也点不动（UAT U2）。
  assert.equal(updater.snapshot().canCheck, true)

  assert.equal(await updater.download(), true)
  assert.equal(calls.download, 1)
  assert.equal(updater.snapshot().phase, 'downloaded')
  assert.equal(updater.snapshot().percent, 100)
  assert.equal(updater.snapshot().canInstall, true)
  assert.match(updater.snapshot().message, /已下载/)
  assert.ok(seen.includes('available'))
  assert.ok(seen.includes('downloading'))
})

test('下载进度由 download-progress 驱动（不自动完成）', async () => {
  const { updater, autoUpdater } = makeUpdater()
  await updater.check()
  autoUpdater.downloadUpdate = async () => {}
  void updater.download()
  autoUpdater.emit('download-progress', { percent: 55.4, transferred: 55, total: 100 })
  assert.equal(updater.snapshot().phase, 'downloading')
  assert.equal(updater.snapshot().percent, 55)
})

test('没有可用版本时 download 不发请求', async () => {
  const { updater, calls } = makeUpdater()
  assert.equal(await updater.download(), false)
  assert.equal(calls.download, 0)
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

test('自动通道 up-to-date 后「检查更新」复位（UAT U2）', async () => {
  const { updater, autoUpdater, calls } = makeUpdater()
  autoUpdater.checkForUpdates = async () => {
    calls.check += 1
    autoUpdater.emit('checking-for-update')
    autoUpdater.emit('update-not-available', { version: '0.1.0' })
    return { updateInfo: { version: '0.1.0' } }
  }

  await updater.check()
  assert.equal(updater.snapshot().phase, 'up-to-date')
  assert.equal(updater.snapshot().canCheck, true)

  // 同一进程里再点一次：不发请求就说明按钮卡死了。
  await updater.check()
  assert.equal(calls.check, 2)
  assert.equal(updater.snapshot().phase, 'up-to-date')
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

test('安装：先停服务再 quitAndInstall(true, true)', async () => {
  const order = []
  const { updater, autoUpdater, calls } = makeUpdater({
    options: { beforeInstall: async () => order.push('stop') },
  })
  autoUpdater.quitAndInstall = (...args) => {
    order.push('quitAndInstall')
    calls.quitAndInstall.push(args)
  }
  await updater.check()
  assert.equal(await updater.download(), true)
  assert.equal(await updater.install(), true)
  assert.deepEqual(order, ['stop', 'quitAndInstall'])
  // isSilent=true → NSIS /S 静默安装；isForceRunAfter=true → 自动重启新版本。
  assert.deepEqual(calls.quitAndInstall[0], [true, true])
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
  assert.equal(await updater.download(), true)
  assert.equal(await updater.install(), false)
  assert.equal(calls.quitAndInstall.length, 0)
  assert.equal(updater.snapshot().phase, 'error')
  assert.equal(updater.snapshot().message, '停止本地服务失败，未安装')
})

test('autoDownload / autoInstallOnAppQuit 恒为 false；feed 覆盖只接受 http(s)', () => {
  const linux = makeUpdater({ options: { platform: 'linux', feedUrl: 'http://127.0.0.1:8100/' } })
  assert.equal(linux.autoUpdater.autoDownload, false)
  assert.equal(linux.autoUpdater.autoInstallOnAppQuit, false)
  assert.deepEqual(linux.calls.setFeedURL[0], { provider: 'generic', url: 'http://127.0.0.1:8100' })

  const windows = makeUpdater({ options: { platform: 'win32', feedUrl: 'file:///tmp/feed' } })
  assert.equal(windows.autoUpdater.autoDownload, false)
  assert.equal(windows.autoUpdater.autoInstallOnAppQuit, false)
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

test('macOS 降级通道：检查 → 确认下载 dmg → 打开安装包，不调用 quitAndInstall', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'minihns-manual-'))
  const body = Buffer.from('dmg payload')
  const sha = createHash('sha512').update(body).digest('base64')
  const yml = `version: 0.1.1
files:
  - url: mini-harness-0.1.1-mac-arm64.zip
    sha512: ${sha}
    size: ${body.length}
  - url: mini-harness-0.1.1-mac-arm64.dmg
    sha512: ${sha}
    size: ${body.length}
`
  const fetchImpl = async (url) => {
    if (url.endsWith('latest-mac.yml')) {
      return { ok: true, status: 200, headers: { get: () => null }, text: async () => yml, body: Readable.from([]) }
    }
    return {
      ok: true,
      status: 200,
      headers: { get: (name) => (name === 'content-length' ? String(body.length) : null) },
      text: async () => '',
      body: Readable.from([body]),
    }
  }
  const opened = []
  const quit = []
  const updater = createUpdater({
    app: { getVersion: () => '0.1.0' },
    autoUpdater: { quitAndInstall: (...args) => quit.push(args) },
    platform: 'darwin',
    logger: { info: () => {}, error: () => {} },
    manual: {
      feedUrl: 'http://feed',
      dir,
      fetchImpl,
      open: async (file) => {
        opened.push(file)
        return ''
      },
    },
  })
  try {
    const phases = []
    updater.subscribe((state) => phases.push(state.phase))
    await updater.check()
    // 检查只报「有新版本」；dmg 的下载同样要等用户确认。
    assert.equal(updater.snapshot().phase, 'available')
    assert.equal(opened.length, 0)

    assert.equal(await updater.download(), true)
    const done = updater.snapshot()
    assert.equal(done.phase, 'downloaded')
    assert.equal(done.manual, true)
    assert.ok(done.filePath.endsWith('0.1.1-mini-harness-0.1.1-mac-arm64.dmg'))
    assert.match(done.message, /手动覆盖安装/)
    assert.ok(phases.includes('downloading'))

    assert.equal(await updater.install(), true)
    assert.deepEqual(opened, [done.filePath])
    assert.match(updater.snapshot().message, /应用程序/)
    assert.equal(updater.snapshot().canInstall, true)
    assert.equal(quit.length, 0)
  } finally {
    updater.dispose()
    rmSync(dir, { recursive: true, force: true })
  }
})

test('macOS 降级通道：feed 不可达 → 网络文案，可重试', async () => {
  const updater = createUpdater({
    app: { getVersion: () => '0.1.0' },
    platform: 'darwin',
    logger: { info: () => {}, error: () => {} },
    manual: {
      feedUrl: 'http://feed',
      dir: tmpdir(),
      fetchImpl: async () => {
        throw Object.assign(new Error('getaddrinfo ENOTFOUND'), { code: 'ENOTFOUND' })
      },
      open: async () => '',
    },
  })
  await updater.check()
  assert.equal(updater.snapshot().phase, 'error')
  assert.equal(updater.snapshot().message, '检查更新失败：网络不可达')
  assert.equal(updater.snapshot().canCheck, true)
  updater.dispose()
})

test('macOS 降级通道：未配置更新源时不发请求', async () => {
  let calls = 0
  const updater = createUpdater({
    app: { getVersion: () => '0.1.0' },
    platform: 'darwin',
    logger: { info: () => {}, error: () => {} },
    manual: {
      feedUrl: null,
      dir: tmpdir(),
      fetchImpl: async () => {
        calls += 1
        return null
      },
      open: async () => '',
    },
  })
  await updater.check()
  assert.equal(calls, 0)
  assert.equal(updater.snapshot().phase, 'error')
  assert.match(updater.snapshot().message, /更新源未配置/)
  updater.dispose()
})
