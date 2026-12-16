import assert from 'node:assert/strict'
import { test } from 'node:test'

import { resolveRuntime, resolveUiDir, userDataDirs } from '../src/paths.mjs'

test('安装包运行时是嵌入式 Python，用 -m 启动内核', () => {
  assert.deepEqual(
    resolveRuntime({ resourcesPath: '/res', env: {}, platform: 'win32', existsImpl: () => true }),
    { command: '/res/runtime/python/python.exe', prefixArgs: ['-m', 'mini_harness.cli.main'] },
  )
  assert.deepEqual(
    resolveRuntime({ resourcesPath: '/res', env: {}, platform: 'linux', existsImpl: () => true }),
    { command: '/res/runtime/python/python3', prefixArgs: ['-m', 'mini_harness.cli.main'] },
  )
})

test('MINIHNS_RUNTIME 优先，并允许带前缀参数', () => {
  assert.deepEqual(
    resolveRuntime({
      resourcesPath: '/res',
      env: { MINIHNS_RUNTIME: '/dev/python', MINIHNS_RUNTIME_ARGS: '-m mini_harness.cli.main' },
    }),
    { command: '/dev/python', prefixArgs: ['-m', 'mini_harness.cli.main'] },
  )
  assert.deepEqual(
    resolveRuntime({ resourcesPath: '/res', env: { MINIHNS_RUNTIME: '/dev/minihns' } }),
    { command: '/dev/minihns', prefixArgs: [] },
  )
})

test('运行时缺失时给出可操作的错误，而不是静默回落', () => {
  assert.throws(
    () => resolveRuntime({ resourcesPath: '/res', env: {}, existsImpl: () => false }),
    /MINIHNS_RUNTIME/,
  )
})

test('UI 目录优先安装包，其次开发期的 shell/dist', () => {
  assert.equal(
    resolveUiDir({ resourcesPath: '/res', repoRoot: '/repo', existsImpl: (path) => path === '/res/ui/index.html' }),
    '/res/ui',
  )
  assert.equal(
    resolveUiDir({ resourcesPath: '/res', repoRoot: '/repo', existsImpl: (path) => path === '/repo/shell/dist/index.html' }),
    '/repo/shell/dist',
  )
  assert.throws(() => resolveUiDir({ resourcesPath: '/res', repoRoot: '/repo', existsImpl: () => false }), /index\.html/)
})

test('工作区与会话目录落在 userData 下', () => {
  const dirs = userDataDirs('/home/u/.config/mini-harness')
  assert.equal(dirs.workspace, '/home/u/.config/mini-harness/workspace')
  assert.equal(dirs.sessionDir, '/home/u/.config/mini-harness/sessions')
})
