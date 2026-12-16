/**
 * 服务监督：Electron 主进程只做三件事——挑端口、拉起 `minihns host` 与 `minihns web`、等健康检查通过。
 *
 * 这里的函数都把 `spawn` / `fetch` 作为参数注入，纯 Node 单测就能覆盖「启动顺序、就绪判定、失败收敛」，
 * 不需要真的开窗口（本 spike 的验证环境没有 GTK/NSS，见 docs/verification/desktop-distribution-spike.md）。
 */

import { spawn as nodeSpawn } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { createServer } from 'node:net'

export const READY_TIMEOUT_MS = 30_000
export const READY_INTERVAL_MS = 200
export const EXIT_SERVICE_FAILED = 11

/** 32 字节随机令牌：与 `MINIHNS_HOST_TOKEN` / `MINIHNS_WEB_TOKEN` 的长度下限（32）同量级。 */
export function createToken() {
  return randomBytes(32).toString('base64url')
}

/** 让内核挑一个当前空闲的 loopback 端口，避免固定 19410/19420 撞车。 */
export async function pickFreePort(host = '127.0.0.1') {
  return await new Promise((resolve, reject) => {
    const server = createServer()
    server.unref()
    server.once('error', reject)
    server.listen(0, host, () => {
      const address = server.address()
      if (address === null || typeof address === 'string') {
        server.close(() => reject(new Error('没有拿到端口')))
        return
      }
      server.close(() => resolve(address.port))
    })
  })
}

/** 两个进程的命令行：`web` 是浏览器唯一入口，`host` 是数据面（ADR-0061）。 */
export function serviceArgs({ hostPort, webPort, workspace, sessionDir, staticDir }) {
  return {
    host: [
      'host',
      '--http',
      '--host',
      '127.0.0.1',
      '--port',
      String(hostPort),
      '--workspace',
      workspace,
      '--session-dir',
      sessionDir,
    ],
    web: [
      'web',
      '--host',
      '127.0.0.1',
      '--port',
      String(webPort),
      '--upstream',
      `http://127.0.0.1:${hostPort}`,
      '--static-dir',
      staticDir,
    ],
  }
}

/** 两个子进程共用的环境：令牌只走环境变量，绝不写进命令行或 URL。 */
export function serviceEnv(baseEnv, token) {
  return {
    ...baseEnv,
    MINIHNS_HOST_TOKEN: token,
    MINIHNS_WEB_TOKEN: token,
  }
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

/**
 * 轮询一个 URL 直到拿到期望状态码；超时抛错。
 * `probe` 参数让判据可以钉「拿到哪个状态码」，而不是只钉「没抛错」。
 */
export async function waitForHttp({
  url,
  token,
  timeoutMs = READY_TIMEOUT_MS,
  intervalMs = READY_INTERVAL_MS,
  fetchImpl = fetch,
  probe = async (response) => response.status === 200,
  sleepImpl = sleep,
  now = () => Date.now(),
}) {
  const deadline = now() + timeoutMs
  let lastDetail = '还没有请求过'
  for (;;) {
    try {
      const headers = token === undefined ? {} : { Authorization: `Bearer ${token}` }
      const response = await fetchImpl(url, { headers })
      const ok = await probe(response)
      if (ok) return response
      lastDetail = `状态码 ${response.status}`
    } catch (error) {
      lastDetail = error instanceof Error ? error.message : String(error)
    }
    if (now() >= deadline) {
      throw new Error(`等待 ${url} 超时（${timeoutMs}ms）：${lastDetail}`)
    }
    await sleepImpl(intervalMs)
  }
}

/** 起一个子进程，把 stdout/stderr 前缀成 `[label]` 转给宿主日志。 */
export function startProcess({
  label,
  command,
  args,
  env,
  cwd,
  spawnImpl = nodeSpawn,
  onLog = () => {},
  onExit = () => {},
}) {
  const child = spawnImpl(command, args, { cwd, env, stdio: ['ignore', 'pipe', 'pipe'] })
  child.on('error', (error) => {
    // 二进制不存在/不可执行时 spawn 只发 error，不发 exit；这里把它变成一条可读日志，
    // 让就绪等待按超时收敛，而不是让主进程挂在未捕获的 'error' 事件上。
    onLog(`[${label}] 启动失败：${error instanceof Error ? error.message : String(error)}`)
  })
  for (const stream of [child.stdout, child.stderr]) {
    if (stream === null || stream === undefined) continue
    stream.setEncoding('utf8')
    stream.on('data', (chunk) => {
      for (const line of String(chunk).split('\n')) {
        if (line !== '') onLog(`[${label}] ${line}`)
      }
    })
  }
  child.once('exit', (code, signal) => onExit({ label, code, signal }))
  return child
}

/** 子进程树必须整棵收掉：Windows 上 `child.kill()` 只杀得住直接子进程。 */
export function killProcessTree(child, spawnImpl = nodeSpawn) {
  if (child === null || child === undefined || child.exitCode !== null) return
  if (process.platform === 'win32' && child.pid !== undefined) {
    spawnImpl('taskkill', ['/pid', String(child.pid), '/T', '/F'], { stdio: 'ignore' })
    return
  }
  child.kill('SIGTERM')
}

/**
 * 完整启动序列：host 就绪 → web 就绪 → 返回窗口该加载的 URL 与令牌。
 * 任一步失败都先收掉已起的进程，错误原样抛给主进程弹窗。
 */
export async function bootServices({
  runtimeCommand,
  runtimePrefixArgs = [],
  workspace,
  sessionDir,
  staticDir,
  token = createToken(),
  baseEnv = process.env,
  spawnImpl = nodeSpawn,
  fetchImpl = fetch,
  onLog = () => {},
  readinessTimeoutMs = READY_TIMEOUT_MS,
}) {
  const hostPort = await pickFreePort()
  const webPort = await pickFreePort()
  const args = serviceArgs({ hostPort, webPort, workspace, sessionDir, staticDir })
  const env = serviceEnv(baseEnv, token)
  const children = []
  const stop = () => {
    for (const child of children.splice(0)) killProcessTree(child, spawnImpl)
  }
  const spawnOne = (label, serviceArgsList) => {
    const child = startProcess({
      label,
      command: runtimeCommand,
      args: [...runtimePrefixArgs, ...serviceArgsList],
      env,
      cwd: workspace,
      spawnImpl,
      onLog,
      onExit: ({ code, signal }) => {
        if (code !== 0 && code !== null) onLog(`[${label}] 退出 ${code}${signal === null ? '' : ` (${signal})`}`)
      },
    })
    children.push(child)
    return child
  }
  try {
    spawnOne('host', args.host)
    const hostUrl = `http://127.0.0.1:${hostPort}`
    await waitForHttp({
      url: `${hostUrl}/health`,
      token,
      timeoutMs: readinessTimeoutMs,
      fetchImpl,
    })
    spawnOne('web', args.web)
    const webUrl = `http://127.0.0.1:${webPort}`
    // 静态面免 Bearer（`web` 的静态路由先于鉴权），所以这里只要求 200，不带令牌。
    await waitForHttp({ url: `${webUrl}/`, timeoutMs: readinessTimeoutMs, fetchImpl })
    return { webUrl, hostUrl, token, stop, children }
  } catch (error) {
    stop()
    throw error
  }
}
