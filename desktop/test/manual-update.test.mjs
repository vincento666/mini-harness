import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { Readable } from 'node:stream'
import { test } from 'node:test'

import { downloadFile, fetchLatestFeed, manualDownloadPath } from '../src/manual-update.mjs'

const BODY = Buffer.from('mini-harness dmg bytes')
const SHA = createHash('sha512').update(BODY).digest('base64')

function response(body, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: (name) => (name === 'content-length' ? String(body.length) : null) },
    text: async () => body.toString(),
    body: Readable.from([body]),
  }
}

test('downloadFile 流式写盘、报进度、sha512 相符', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'minihns-dl-'))
  try {
    const progress = []
    const result = await downloadFile({
      url: 'http://feed/x.dmg',
      dest: join(dir, 'x.dmg'),
      sha512: SHA,
      fetchImpl: async () => response(BODY),
      onProgress: (item) => progress.push(Math.round(item.percent)),
    })
    assert.equal(readFileSync(result.path, 'utf8'), BODY.toString())
    assert.deepEqual(progress, [100])
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})

test('downloadFile 校验失败删掉半成品并给 ERR_UPDATER_CHECKSUM', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'minihns-dl-'))
  try {
    await assert.rejects(
      downloadFile({
        url: 'http://feed/x.dmg',
        dest: join(dir, 'x.dmg'),
        sha512: 'wrong',
        fetchImpl: async () => response(BODY),
      }),
      (error) => error.code === 'ERR_UPDATER_CHECKSUM',
    )
    assert.equal(existsSync(join(dir, 'x.dmg')), false)
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})

test('downloadFile 网络 404 原样抛出状态码', async () => {
  await assert.rejects(
    downloadFile({
      url: 'http://feed/x.dmg',
      dest: join(tmpdir(), 'never.dmg'),
      fetchImpl: async () => response(Buffer.from('nope'), 404),
    }),
    (error) => error.code === '404',
  )
})

test('fetchLatestFeed 解析 latest-mac.yml 并取 dmg 元数据', async () => {
  const yml = `version: 0.1.1
files:
  - url: mini-harness-0.1.1-mac-arm64.zip
    sha512: zipsha
    size: 1
  - url: mini-harness-0.1.1-mac-arm64.dmg
    sha512: dmgsha
    size: 2
`
  const feed = await fetchLatestFeed({
    feedUrl: 'http://feed',
    platform: 'darwin',
    fetchImpl: async (url) => {
      assert.equal(url, 'http://feed/latest-mac.yml')
      return response(Buffer.from(yml))
    },
  })
  assert.equal(feed.version, '0.1.1')
  assert.equal(feed.files.length, 2)
})

test('manualDownloadPath 带版本前缀，避免两次下载互相覆盖', () => {
  assert.equal(
    manualDownloadPath('/tmp/dl', '0.1.1', 'https://x/y/mini-harness-0.1.1-mac-arm64.dmg'),
    join('/tmp/dl', '0.1.1-mini-harness-0.1.1-mac-arm64.dmg'),
  )
})
