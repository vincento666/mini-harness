import assert from 'node:assert/strict'
import { EventEmitter } from 'node:events'
import { join } from 'node:path'
import { test } from 'node:test'

import { scriptCommand, startPortable, runScript, waitForHttp } from '../src/supervisor.mjs'

function fakeChild() {
  const child = new EventEmitter()
  child.stdout = new EventEmitter()
  child.stderr = new EventEmitter()
  child.stdout.setEncoding = () => {}
  child.stderr.setEncoding = () => {}
  child.kill = () => {}
  return child
}

test('waitForHttp 按状态码收敛：503 → 200 才算就绪', async () => {
  const statuses = [503, 200]
  const calls = []
  const response = await waitForHttp({
    url: 'http://127.0.0.1:1/api/health',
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
      url: 'http://127.0.0.1:1/',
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

test('Windows 的 .cmd 必须经 cmd.exe，Unix 用 sh', () => {
  assert.deepEqual(scriptCommand('C:\\pkg\\start.cmd', 'win32'), {
    command: 'cmd.exe',
    args: ['/d', '/c', 'C:\\pkg\\start.cmd'],
  })
  assert.deepEqual(scriptCommand('/pkg/start.sh', 'linux'), { command: 'sh', args: ['/pkg/start.sh'] })
})

test('runScript 成功返回退出码与输出尾部', async () => {
  const child = fakeChild()
  const pending = runScript({
    script: '/pkg/start.sh',
    cwd: '/pkg',
    env: {},
    spawnImpl: () => {
      queueMicrotask(() => {
        child.stdout.emit('data', 'mini-harness 已就绪\n')
        child.emit('exit', 0)
      })
      return child
    },
  })
  const result = await pending
  assert.equal(result.code, 0)
  assert.match(result.tail.join('\n'), /已就绪/)
})

test('runScript 非零退出把输出一起抛出来', async () => {
  const child = fakeChild()
  await assert.rejects(
    runScript({
      script: '/pkg/start.sh',
      cwd: '/pkg',
      env: {},
      spawnImpl: () => {
        queueMicrotask(() => {
          child.stderr.emit('data', '启动失败：端口被占\n')
          child.emit('exit', 1)
        })
        return child
      },
    }),
    /脚本退出 1[\s\S]*端口被占/,
  )
})

test('startPortable 起脚本 → 读令牌 → 复核首页与 health → stop 调停止脚本', async () => {
  const scripts = []
  const fetchUrls = []
  const services = await startPortable({
    root: '/pkg',
    env: { MINIHNS_WEB_PORT: '19421' },
    platform: 'linux',
    readToken: () => 'tok',
    spawnImpl: (_command, args) => {
      scripts.push(args.at(-1))
      const child = fakeChild()
      queueMicrotask(() => child.emit('exit', 0))
      return child
    },
    fetchImpl: async (url) => {
      fetchUrls.push(url)
      return { status: 200 }
    },
  })
  assert.equal(services.webUrl, 'http://127.0.0.1:19421')
  assert.equal(services.token, 'tok')
  assert.deepEqual(fetchUrls, ['http://127.0.0.1:19421/', 'http://127.0.0.1:19421/api/health'])
  await services.stop()
  assert.deepEqual(scripts, [join('/pkg', 'start.sh'), join('/pkg', 'stop.sh')])
})

test('startPortable 在 start 脚本失败时直接抛出，不去读令牌', async () => {
  let read = false
  await assert.rejects(
    startPortable({
      root: '/pkg',
      env: {},
      readToken: () => {
        read = true
        return 'tok'
      },
      spawnImpl: () => {
        const child = fakeChild()
        queueMicrotask(() => child.emit('exit', 1))
        return child
      },
      fetchImpl: async () => ({ status: 200 }),
    }),
    /脚本退出 1/,
  )
  assert.equal(read, false)
})
