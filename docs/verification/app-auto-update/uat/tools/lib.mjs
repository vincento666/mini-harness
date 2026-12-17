// 极简 CDP 客户端：连接 Electron 的 --remote-debugging-port，读 DOM / 点击 / 截图。
import { writeFileSync, mkdirSync } from 'node:fs'

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

export async function connect({ port = Number(process.env.UAT_DEBUG_PORT ?? 9333), urlPart = '19420', timeoutMs = 240_000 } = {}) {
  const deadline = Date.now() + timeoutMs
  let target = null
  while (Date.now() < deadline) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${port}/json`)).json()
      target = list.find((t) => t.type === 'page' && t.url.includes(urlPart)) ?? null
      if (target !== null) break
    } catch {
      // 调试端口还没起
    }
    await sleep(500)
  }
  if (target === null) throw new Error('没有等到可调试页面（port ' + port + '）')

  const ws = new WebSocket(target.webSocketDebuggerUrl)
  await new Promise((resolve, reject) => {
    ws.onopen = resolve
    ws.onerror = reject
  })
  let nextId = 1
  const pending = new Map()
  ws.onmessage = (event) => {
    const message = JSON.parse(event.data)
    if (message.id !== undefined && pending.has(message.id)) {
      const { resolve, reject } = pending.get(message.id)
      pending.delete(message.id)
      if (message.error) reject(new Error(JSON.stringify(message.error)))
      else resolve(message.result)
    }
  }
  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      const id = nextId++
      pending.set(id, { resolve, reject })
      ws.send(JSON.stringify({ id, method, params }))
    })

  await send('Runtime.enable')
  await send('Page.enable')

  const evaluate = async (expression) => {
    const result = await send('Runtime.evaluate', {
      expression,
      awaitPromise: true,
      returnByValue: true,
    })
    if (result.exceptionDetails) {
      throw new Error(result.exceptionDetails.exception?.description ?? 'evaluate 失败')
    }
    return result.result.value
  }

  return {
    evaluate,
    text: (selector) =>
      evaluate(`document.querySelector(${JSON.stringify(selector)})?.textContent ?? null`),
    exists: (selector) => evaluate(`document.querySelector(${JSON.stringify(selector)}) !== null`),
    click: (selector) =>
      evaluate(
        `(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (!el) return false; el.click(); return true })()`,
      ),
    disabled: (selector) =>
      evaluate(`document.querySelector(${JSON.stringify(selector)})?.disabled ?? null`),
    shot: async (path) => {
      const { data } = await send('Page.captureScreenshot', { format: 'png' })
      mkdirSync(new URL('.', `file://${path}`).pathname, { recursive: true })
      writeFileSync(path, Buffer.from(data, 'base64'))
      return path
    },
    close: () => ws.close(),
  }
}

export async function waitFor(cdp, predicate, { timeoutMs = 30_000, intervalMs = 200, label = '' } = {}) {
  const deadline = Date.now() + timeoutMs
  let last = null
  while (Date.now() < deadline) {
    last = await predicate()
    if (last === true) return true
    await sleep(intervalMs)
  }
  throw new Error(`等待超时：${label}（最后一次=${JSON.stringify(last)}）`)
}

/** 等壳的基础 DOM 出现；首开的 provider 引导会盖住界面，先关掉。 */
export async function waitShell(cdp, { timeoutMs = 180_000 } = {}) {
  await waitFor(cdp, () => cdp.exists('[data-testid="profile-menu"]'), { timeoutMs, label: '壳基础 DOM' })
  const startDialog = await cdp.exists('[data-testid="start-dialog"]')
  if (startDialog) {
    await cdp.click('[data-testid="start-close"]')
    await waitFor(cdp, async () => !(await cdp.exists('[data-testid="start-dialog"]')), {
      timeoutMs: 10_000,
      label: '关闭首开引导',
    })
  }
  return { startDialog }
}

export async function openAbout(cdp) {
  await cdp.click('[data-testid="profile-menu"]')
  await waitFor(cdp, () => cdp.exists('[data-testid="about-open"]'), { label: '关于入口' })
  await cdp.click('[data-testid="about-open"]')
  await waitFor(cdp, () => cdp.exists('[data-testid="updater-status"]'), { label: '更新区块' })
}

export const status = (cdp) => cdp.text('[data-testid="updater-status"]')
export const version = (cdp) => cdp.text('[data-testid="updater-version"]')
export const updateButtons = (cdp) =>
  cdp.evaluate(`[...document.querySelectorAll('[data-testid^="updater-"]')].map((el) => el.dataset.testid)`)
