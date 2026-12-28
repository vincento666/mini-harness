/**
 * 服务监督：调便携包自带的 `start.sh` / `start.cmd`（生成令牌、写 pidfile、拉起 host + web、
 * 轮询健康检查到 200），就绪后交出窗口该加载的 URL 与令牌；退出时调 `stop.sh` / `stop.cmd`。
 *
 * `spawn` / `fetch` 都可注入，纯 Node 单测覆盖「退出码、就绪判定、失败带上日志尾部」。
 */

import { spawn as nodeSpawn } from 'node:child_process'

import { readWebToken, scriptPath } from './runtime.mjs'

export const READY_TIMEOUT_MS = 120_000
export const READY_INTERVAL_MS = 250

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

/** 轮询到期望状态码；错误里带最后一次看到的状态码或异常，别只说「超时」。 */
export async function waitForHttp({
  url,
  token,
  timeoutMs = READY_TIMEOUT_MS,
  intervalMs = READY_INTERVAL_MS,
  fetchImpl = fetch,
  sleepImpl = sleep,
  now = () => Date.now(),
}) {
  const deadline = now() + timeoutMs
  let lastDetail = '还没有请求过'
  for (;;) {
    try {
      const headers = token === undefined ? {} : { Authorization: `Bearer ${token}` }
      const response = await fetchImpl(url, { headers })
      if (response.status === 200) return response
      lastDetail = `状态码 ${response.status}`
    } catch (error) {
      lastDetail = error instanceof Error ? error.message : String(error)
    }
    if (now() >= deadline) throw new Error(`等待 ${url} 超时（${timeoutMs}ms）：${lastDetail}`)
    await sleepImpl(intervalMs)
  }
}

/** 起停脚本在 Windows 上是 .cmd：必须经 cmd.exe 执行；Unix 用 sh（不依赖可执行位）。 */
export function scriptCommand(script, platform, spawnImpl = nodeSpawn) {
  if (platform === 'win32') return { command: 'cmd.exe', args: ['/d', '/c', script] }
  return { command: 'sh', args: [script] }
}

/** 跑完一个脚本，收集尾部输出；非零退出把输出一起抛出去。 */
export async function runScript({
  script,
  cwd,
  env,
  platform = process.platform,
  timeoutMs = READY_TIMEOUT_MS,
  spawnImpl = nodeSpawn,
}) {
  const { command, args } = scriptCommand(script, platform)
  return await new Promise((resolve, reject) => {
    const child = spawnImpl(command, args, { cwd, env, stdio: ['ignore', 'pipe', 'pipe'] })
    const tail = []
    const collect = (chunk) => {
      for (const line of String(chunk).split('\n')) {
        if (line === '') continue
        tail.push(line)
        if (tail.length > 40) tail.shift()
      }
    }
    child.stdout?.setEncoding('utf8')
    child.stderr?.setEncoding('utf8')
    child.stdout?.on('data', collect)
    child.stderr?.on('data', collect)
    const timer = setTimeout(() => {
      child.kill?.()
      reject(new Error(`脚本超时（${timeoutMs}ms）：${script}\n${tail.join('\n')}`))
    }, timeoutMs)
    child.on('error', (error) => {
      clearTimeout(timer)
      reject(new Error(`脚本无法启动：${script}：${error instanceof Error ? error.message : String(error)}`))
    })
    child.on('exit', (code) => {
      clearTimeout(timer)
      if (code === 0) resolve({ code, tail })
      else reject(new Error(`脚本退出 ${code}：${script}\n${tail.join('\n')}`))
    })
  })
}

/** 启动便携包：start 脚本退出 0 = 已健康；再自己复核首页与 /api/health 各一次。 */
export async function startPortable({
  root,
  env = process.env,
  platform = process.platform,
  spawnImpl = nodeSpawn,
  fetchImpl = fetch,
  timeoutMs = READY_TIMEOUT_MS,
  readToken = readWebToken,
}) {
  const started = await runScript({
    script: scriptPath(root, platform, 'start'),
    cwd: root,
    env,
    platform,
    timeoutMs,
    spawnImpl,
  })
  const token = readToken(root)
  const webPort = env.MINIHNS_WEB_PORT ?? '19420'
  const webUrl = `http://127.0.0.1:${webPort}`
  await waitForHttp({ url: `${webUrl}/`, fetchImpl, timeoutMs: 15_000 })
  await waitForHttp({ url: `${webUrl}/api/health`, token, fetchImpl, timeoutMs: 15_000 })
  return { webUrl, token, startTail: started.tail, stop: () => stopPortable({ root, env, platform, spawnImpl }) }
}

/** 停止：没在跑时脚本也返回 0（幂等）。 */
export async function stopPortable({ root, env = process.env, platform = process.platform, spawnImpl = nodeSpawn, timeoutMs = 60_000 }) {
  return await runScript({
    script: scriptPath(root, platform, 'stop'),
    cwd: root,
    env,
    platform,
    timeoutMs,
    spawnImpl,
  })
}

/** 冒烟用：读首页与 /api/health 的真实状态码，不抛错，交给调用方打印。 */
export async function probeEndpoints({ webUrl, token, fetchImpl = fetch }) {
  const index = await fetchImpl(`${webUrl}/`)
  const health = await fetchImpl(`${webUrl}/api/health`, { headers: { Authorization: `Bearer ${token}` } })
  return { index: index.status, health: health.status }
}
