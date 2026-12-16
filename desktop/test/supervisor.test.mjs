import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  bootServices,
  createToken,
  serviceArgs,
  serviceEnv,
  waitForHttp,
} from '../src/supervisor.mjs'

function fakeProcess() {
  const child = {
    pid: 4242,
    exitCode: null,
    stdout: null,
    stderr: null,
    killed: [],
    once() {},
    on() {},
    kill(signal) {
      this.killed.push(signal)
      return true
    },
  }
  return child
}

test('令牌长度满足两个 token 环境变量的 32 字符下限，且每次不同', () => {
  const first = createToken()
  const second = createToken()
  assert.ok(first.length >= 32)
  assert.notEqual(first, second)
})

test('serviceArgs 钉住「web 指向 host 的 loopback upstream」与静态目录', () => {
  const args = serviceArgs({
    hostPort: 19410,
    webPort: 19420,
    workspace: '/tmp/ws',
    sessionDir: '/tmp/ws/sessions',
    staticDir: '/app/ui',
  })
  assert.deepEqual(args.host, [
    'host',
    '--http',
    '--host',
    '127.0.0.1',
    '--port',
    '19410',
    '--workspace',
    '/tmp/ws',
    '--session-dir',
    '/tmp/ws/sessions',
  ])
  assert.deepEqual(args.web, [
    'web',
    '--host',
    '127.0.0.1',
    '--port',
    '19420',
    '--upstream',
    'http://127.0.0.1:19410',
    '--static-dir',
    '/app/ui',
  ])
})

test('serviceEnv 只改两个令牌，不丢调用方环境', () => {
  const env = serviceEnv({ PATH: '/usr/bin', MINIHNS_API_KEY: 'k' }, 'tok')
  assert.equal(env.PATH, '/usr/bin')
  assert.equal(env.MINIHNS_API_KEY, 'k')
  assert.equal(env.MINIHNS_HOST_TOKEN, 'tok')
  assert.equal(env.MINIHNS_WEB_TOKEN, 'tok')
})

test('waitForHttp 按状态码收敛：503 → 200 才算就绪', async () => {
  const statuses = [503, 200]
  const calls = []
  const response = await waitForHttp({
    url: 'http://127.0.0.1:1/health',
    token: 'tok',
    fetchImpl: async (url, init) => {
      calls.push({ url, init })
      return { status: statuses.shift() }
    },
    sleepImpl: async () => {},
  })
  assert.equal(response.status, 200)
  assert.equal(calls.length, 2)
  assert.equal(calls[0].init.headers.Authorization, 'Bearer tok')
})

test('waitForHttp 超时错误里带上最后一次看到的状态码', async () => {
  let clock = 0
  await assert.rejects(
    waitForHttp({
      url: 'http://127.0.0.1:1/health',
      fetchImpl: async () => ({ status: 502 }),
      sleepImpl: async (ms) => {
        clock += ms
      },
      now: () => clock,
      timeoutMs: 100,
      intervalMs: 60,
    }),
    /状态码 502/,
  )
})

test('waitForHttp 不给令牌时请求头里没有 Authorization', async () => {
  let seen = null
  await waitForHttp({
    url: 'http://127.0.0.1:1/',
    fetchImpl: async (_url, init) => {
      seen = init
      return { status: 200 }
    },
  })
  assert.deepEqual(seen.headers, {})
})

test('bootServices 成功时先 host 后 web，并交出窗口该加载的 URL', async () => {
  const spawned = []
  const result = await bootServices({
    runtimeCommand: '/runtime/minihns',
    workspace: '/tmp/ws',
    sessionDir: '/tmp/ws/sessions',
    staticDir: '/app/ui',
    token: 'tok',
    spawnImpl: (_command, args) => {
      spawned.push(args)
      return fakeProcess()
    },
    fetchImpl: async () => ({ status: 200 }),
  })
  assert.equal(spawned.length, 2)
  assert.equal(spawned[0][0], 'host')
  assert.equal(spawned[1][0], 'web')
  assert.match(result.webUrl, /^http:\/\/127\.0\.0\.1:\d+$/)
  assert.match(result.hostUrl, /^http:\/\/127\.0\.0\.1:\d+$/)
  result.stop()
})

test('bootServices 在就绪失败时收掉已起的子进程，不把半启动状态留给窗口', async () => {
  const children = []
  await assert.rejects(
    bootServices({
      runtimeCommand: '/runtime/minihns',
      workspace: '/tmp/ws',
      sessionDir: '/tmp/ws/sessions',
      staticDir: '/app/ui',
      spawnImpl: () => {
        const child = fakeProcess()
        children.push(child)
        return child
      },
      fetchImpl: async () => ({ status: 500 }),
      readinessTimeoutMs: 50,
    }),
    /超时/,
  )
  assert.equal(children.length, 1)
  assert.deepEqual(children[0].killed, ['SIGTERM'])
})
