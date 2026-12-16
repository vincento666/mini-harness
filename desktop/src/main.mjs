/**
 * Electron 主进程：一个窗口 + 两个子进程（host / web）。
 * 窗口加载的是本机 web 控制面，壳不直接碰会话与日志。
 */

import { app, BrowserWindow, dialog } from 'electron'
import { mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

import { resolveRuntime, resolveUiDir, userDataDirs } from './paths.mjs'
import { bootServices } from './supervisor.mjs'

const sourceDir = dirname(fileURLToPath(import.meta.url))
const repoRoot = join(sourceDir, '..', '..')

let services = null
let window = null

function shellLog(line) {
  process.stdout.write(`${line}\n`)
}

async function openWindow() {
  const { workspace, sessionDir } = userDataDirs(app.getPath('userData'))
  mkdirSync(workspace, { recursive: true })
  mkdirSync(sessionDir, { recursive: true })
  const runtime = resolveRuntime({ resourcesPath: process.resourcesPath })
  const staticDir = resolveUiDir({ resourcesPath: process.resourcesPath, repoRoot })
  services = await bootServices({
    runtimeCommand: runtime.command,
    runtimePrefixArgs: runtime.prefixArgs,
    workspace,
    sessionDir,
    staticDir,
    onLog: shellLog,
  })

  window = new BrowserWindow({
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
  window.once('ready-to-show', () => window?.show())
  window.on('closed', () => {
    window = null
  })
  await window.loadURL(services.webUrl)
}

app.whenReady().then(openWindow).catch((error) => {
  dialog.showErrorBox('mini-harness 启动失败', error instanceof Error ? error.stack ?? error.message : String(error))
  app.exit(11)
})

app.on('window-all-closed', () => {
  app.quit()
})

app.on('before-quit', () => {
  services?.stop()
  services = null
})
