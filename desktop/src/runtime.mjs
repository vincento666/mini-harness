/**
 * 便携运行时的安装与启停：复用 `scripts/portable/` 那一套（build.sh / build-windows.ps1 产出的
 * `bin|runtime` + `lib` + `ui` + `start.*` / `stop.*`），Electron 只负责把它从只读的
 * `resources/` 装到可写的 userData，再调包内启停脚本。
 *
 * 为什么不直接跑 `resources/runtime`：AppImage 是只读挂载，`start.sh` 要写 `config/`、`run/`、
 * `data/`；统一搬到 userData 后三端语义一致。
 */

import { cpSync, existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'

export const RUNTIME_MARKER = '.mini-harness-runtime'

/** 安装包里的运行时根：electron-builder 的 extraResources 把便携包内容放在这里。 */
export function bundledRuntimeDir(resourcesPath) {
  return join(resourcesPath, 'runtime')
}

/** userData 下的安装位置按版本分目录：升级后旧目录不再复用。 */
export function installedRuntimeDir(userData, version) {
  return join(userData, 'runtime', version)
}

/** 起停脚本按平台选；两者职责相同（生成令牌、写 pidfile、轮询健康检查）。 */
export function scriptPath(root, platform, action) {
  return join(root, platform === 'win32' ? `${action}.cmd` : `${action}.sh`)
}

/**
 * 会话、workspace 与技能/记忆的落点：用户主目录下的 `~/.mini-harness`。
 * 不放安装目录里的 `runtime/<version>/data`——升级换版本目录时数据会跟着丢。
 */
export function homeDataDir(home) {
  return join(home, '.mini-harness')
}

/**
 * 幂等安装：有标记文件就直接复用；否则拷到临时目录、写标记、再原子改名。
 * 拷完才改名，避免中途失败留下半套运行时被当成可用。
 */
export function ensureRuntime({ sourceDir, userData, version, fs = defaultFs }) {
  const target = installedRuntimeDir(userData, version)
  if (fs.exists(join(target, RUNTIME_MARKER))) return target
  if (!fs.exists(sourceDir)) throw new Error(`安装包里没有运行时：${sourceDir}`)
  const staging = `${target}.staging-${process.pid}`
  fs.mkdir(dirname(target), { recursive: true })
  fs.rm(staging, { recursive: true, force: true })
  fs.cp(sourceDir, staging, { recursive: true, verbatimSymlinks: true })
  fs.write(join(staging, RUNTIME_MARKER), `${version}\n`)
  fs.rm(target, { recursive: true, force: true })
  fs.rename(staging, target)
  return target
}

const defaultFs = {
  exists: existsSync,
  mkdir: mkdirSync,
  cp: cpSync,
  rm: rmSync,
  rename: renameSync,
  write: writeFileSync,
  read: (path) => readFileSync(path, 'utf8'),
}

/** 令牌由包内启停脚本生成在 `config/web-token`（0600）；Electron 只读不生成。 */
export function readWebToken(root, fs = defaultFs) {
  return fs.read(join(root, 'config', 'web-token')).trim()
}
