/**
 * 集成判据：拿**真实**的便携包目录（`scripts/portable/build.sh` / `build-windows.ps1` 的产物）
 * 跑一遍「start 脚本 → 首页 200 → /api/health 200 → stop 脚本」。
 * 没有 `MINIHNS_SPIKE_ROOT` 时跳过——默认单测不该依赖本机是否构建过便携包。
 */

import assert from 'node:assert/strict'
import { test } from 'node:test'

import { probeEndpoints, startPortable } from '../src/supervisor.mjs'

const root = process.env.MINIHNS_SPIKE_ROOT

test('便携包能启动、两张页面都 200、停止后端口释放', { skip: root === undefined }, async () => {
  const started = await startPortable({ root, env: process.env })
  try {
    const probe = await probeEndpoints({ webUrl: started.webUrl, token: started.token })
    assert.equal(probe.index, 200)
    assert.equal(probe.health, 200)
    const unauthorized = await fetch(`${started.webUrl}/api/sessions`)
    assert.equal(unauthorized.status, 401)
    const authorized = await fetch(`${started.webUrl}/api/sessions`, {
      headers: { Authorization: `Bearer ${started.token}` },
    })
    assert.equal(authorized.status, 200)
  } finally {
    await started.stop()
  }
  await assert.rejects(fetch(`${started.webUrl}/`))
})
