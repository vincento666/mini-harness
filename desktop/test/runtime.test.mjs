import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { test } from 'node:test'

import { ensureRuntime, homeDataDir, installedRuntimeDir, readWebToken, scriptPath, RUNTIME_MARKER } from '../src/runtime.mjs'

function makeSource() {
  const root = mkdtempSync(join(tmpdir(), 'minihns-src-'))
  mkdirSync(join(root, 'bin'), { recursive: true })
  writeFileSync(join(root, 'bin', 'python3.13'), '#!/bin/sh\n')
  writeFileSync(join(root, 'start.sh'), '#!/bin/sh\n')
  return root
}

test('安装位置按版本分目录', () => {
  assert.equal(
    installedRuntimeDir('/home/u/.config/mini-harness', '0.1.0'),
    join('/home/u/.config/mini-harness', 'runtime', '0.1.0'),
  )
})

test('起停脚本按平台取名', () => {
  assert.equal(scriptPath('/pkg', 'win32', 'start'), join('/pkg', 'start.cmd'))
  assert.equal(scriptPath('/pkg', 'linux', 'stop'), join('/pkg', 'stop.sh'))
})

test('会话数据落用户主目录的 .mini-harness，不落版本目录', () => {
  assert.equal(homeDataDir('/home/u'), join('/home/u', '.mini-harness'))
})

test('ensureRuntime 拷贝整棵树并写标记，第二次直接复用', () => {
  const source = makeSource()
  const userData = mkdtempSync(join(tmpdir(), 'minihns-ud-'))
  try {
    const installed = ensureRuntime({ sourceDir: source, userData, version: '0.1.0' })
    assert.equal(readFileSync(join(installed, 'start.sh'), 'utf8'), '#!/bin/sh\n')
    assert.equal(readFileSync(join(installed, RUNTIME_MARKER), 'utf8').trim(), '0.1.0')
    // 源目录改掉后第二次仍复用已安装副本，证明不是每次都重拷。
    writeFileSync(join(source, 'start.sh'), 'changed\n')
    const again = ensureRuntime({ sourceDir: source, userData, version: '0.1.0' })
    assert.equal(again, installed)
    assert.equal(readFileSync(join(installed, 'start.sh'), 'utf8'), '#!/bin/sh\n')
  } finally {
    rmSync(source, { recursive: true, force: true })
    rmSync(userData, { recursive: true, force: true })
  }
})

test('ensureRuntime 缺运行时目录时给出路径，而不是拷出空壳', () => {
  const userData = mkdtempSync(join(tmpdir(), 'minihns-ud-'))
  try {
    assert.throws(
      () => ensureRuntime({ sourceDir: join(userData, 'missing'), userData, version: '0.1.0' }),
      /安装包里没有运行时/,
    )
  } finally {
    rmSync(userData, { recursive: true, force: true })
  }
})

test('令牌读取去掉换行', () => {
  const root = mkdtempSync(join(tmpdir(), 'minihns-token-'))
  try {
    mkdirSync(join(root, 'config'), { recursive: true })
    writeFileSync(join(root, 'config', 'web-token'), 'abc123\n')
    assert.equal(readWebToken(root), 'abc123')
  } finally {
    rmSync(root, { recursive: true, force: true })
  }
})
