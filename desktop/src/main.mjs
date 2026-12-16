/**
 * Electron 主进程：安装便携运行时 → 调包内 start 脚本 → 开窗口。
 * `--smoke` 走同一条路径但不建窗口：起服务、查首页与 /api/health、停止、退出，
 * CI 用它验证「安装/解包 → 启动 → health 200 → 首页 200 → 退出」。
 */

import { app, BrowserWindow, dialog } from 'electron'
import { mkdirSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

import { bundledRuntimeDir, ensureRuntime } from './runtime.mjs'
import { probeEndpoints, startPortable } from './supervisor.mjs'

const sourceDir = dirname(fileURLToPath(import.meta.url))
const smoke = process.argv.includes('--smoke')

let services = null
let stopping = false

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

async function runSmoke() {
  const root = prepareRuntime()
  const started = await startPortable({ root, env: process.env })
  try {
    const probe = await probeEndpoints({ webUrl: started.webUrl, token: started.token })
    shellLog(`smoke: root=${root}`)
    shellLog(`smoke: url=${started.webUrl}`)
    shellLog(`smoke: index=${probe.index} health=${probe.health}`)
    // portable 的 NSIS 启动器不把子进程 stdout 透出来，CI 用这个文件拿状态码。
    if (process.env.MINIHNS_SMOKE_RESULT) {
      const result = { index: probe.index, health: probe.health, root, url: started.webUrl }
      writeFileSync(process.env.MINIHNS_SMOKE_RESULT, `${JSON.stringify(result)}\n`)
    }
    if (probe.index !== 200 || probe.health !== 200) {
      throw new Error(`冒烟失败：首页 ${probe.index}、health ${probe.health}`)
    }
  } finally {
    await started.stop()
  }
  shellLog('smoke: PASS')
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
  await window.loadURL(services.webUrl)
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
} else {
  app.whenReady().then(openWindow).catch((error) => {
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
