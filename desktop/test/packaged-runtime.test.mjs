/**
 * 集成判据：拿**真实**的打包运行时跑一遍「host 就绪 → web 就绪 → 静态 UI 可读」。
 * 没有 `MINIHNS_SPIKE_RUNTIME` 时跳过——默认单测不该依赖本机是否构建过 PyInstaller 产物。
 */

import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { test } from 'node:test'

import { bootServices } from '../src/supervisor.mjs'

const runtime = process.env.MINIHNS_SPIKE_RUNTIME
const uiDir = process.env.MINIHNS_SPIKE_UI
// 打包运行时是「python.exe -m mini_harness.cli.main」这种带前缀参数的命令。
const prefixArgs = process.env.MINIHNS_SPIKE_PREFIX === undefined ? [] : process.env.MINIHNS_SPIKE_PREFIX.split(' ')

test('打包运行时能起两个服务，健康检查与静态 UI 都可达', { skip: runtime === undefined }, async () => {
  const root = mkdtempSync(join(tmpdir(), 'minihns-spike-'))
  mkdirSync(join(root, 'workspace'), { recursive: true })
  mkdirSync(join(root, 'sessions'), { recursive: true })
  const logs = []
  const services = await bootServices({
    runtimeCommand: runtime,
    runtimePrefixArgs: prefixArgs,
    workspace: join(root, 'workspace'),
    sessionDir: join(root, 'sessions'),
    staticDir: uiDir ?? join(process.cwd(), '..', 'shell', 'dist'),
    onLog: (line) => logs.push(line),
    readinessTimeoutMs: 60_000,
  })
  try {
    const health = await fetch(`${services.hostUrl}/health`, {
      headers: { Authorization: `Bearer ${services.token}` },
    })
    assert.equal(health.status, 200)
    const index = await fetch(`${services.webUrl}/`)
    assert.equal(index.status, 200)
    assert.match(await index.text(), /<div id="root">/)
    const unauthorized = await fetch(`${services.webUrl}/api/sessions`)
    assert.equal(unauthorized.status, 401)
    const authorized = await fetch(`${services.webUrl}/api/sessions`, {
      headers: { Authorization: `Bearer ${services.token}` },
    })
    assert.equal(authorized.status, 200)
  } finally {
    services.stop()
    rmSync(root, { recursive: true, force: true })
  }
  assert.ok(logs.some((line) => line.startsWith('[web]')), `web 没有输出日志：${logs.join('\n')}`)
})
