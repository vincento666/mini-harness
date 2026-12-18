import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { test } from 'node:test'

import { buildFeeds, renderFeed } from '../scripts/build-feed.mjs'

test('renderFeed 按 electron-builder 格式输出 files / path / blockMapSize', () => {
  const text = renderFeed({
    version: '0.1.1',
    releaseDate: '2026-12-17T00:00:00.000Z',
    files: [
      { name: 'a.exe', sha512: 'hash', size: 10, blockMapSize: 4 },
    ],
  })
  assert.match(text, /^version: 0\.1\.1$/m)
  assert.match(text, /^files:$/m)
  assert.match(text, /^ {2}- url: a\.exe$/m)
  assert.match(text, /^ {4}sha512: hash$/m)
  assert.match(text, /^ {4}size: 10$/m)
  assert.match(text, /^ {4}blockMapSize: 4$/m)
  assert.match(text, /^path: a\.exe$/m)
  assert.match(text, /^releaseDate: '2026-12-17T00:00:00\.000Z'$/m)
})

test('buildFeeds 为 AppImage 从尾部 4 字节取 blockMapSize（否则差分退化成全量）', () => {
  const dir = mkdtempSync(join(tmpdir(), 'minihns-feed-'))
  try {
    const header = Buffer.allocUnsafe(4)
    header.writeUInt32BE(7, 0)
    writeFileSync(join(dir, 'mini-harness-0.1.1-linux-x86_64.AppImage'), Buffer.concat([Buffer.from('image-bytes'), header]))
    buildFeeds({ dir, version: '0.1.1' })
    const yml = readFileSync(join(dir, 'latest-linux.yml'), 'utf8')
    assert.match(yml, /blockMapSize: 7/)
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})

test('buildFeeds 只收当前版本的产物，旧版本残留不进 feed', () => {
  const dir = mkdtempSync(join(tmpdir(), 'minihns-feed-'))
  try {
    writeFileSync(join(dir, 'mini-harness-0.1.0-linux-x86_64-unsigned.AppImage'), 'old')
    writeFileSync(join(dir, 'mini-harness-0.1.1-linux-x86_64-unsigned.AppImage'), 'new')
    buildFeeds({ dir, version: '0.1.1' })
    const yml = readFileSync(join(dir, 'latest-linux.yml'), 'utf8')
    assert.ok(yml.includes('mini-harness-0.1.1-linux-x86_64-unsigned.AppImage'))
    assert.ok(!yml.includes('mini-harness-0.1.0-linux-x86_64-unsigned.AppImage'))
    assert.match(yml, /^path: mini-harness-0\.1\.1-linux-x86_64-unsigned\.AppImage$/m)
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})

test('buildFeeds 只为 NSIS setup / AppImage / mac zip+dmg 生成，portable 与 Windows zip 不进 feed', () => {
  const dir = mkdtempSync(join(tmpdir(), 'minihns-feed-'))
  try {
    const files = {
      'mini-harness-0.1.1-win-x64-setup-unsigned.exe': 'setup',
      'mini-harness-0.1.1-win-x64-portable-unsigned.exe': 'portable',
      'mini-harness-0.1.1-win-x64-unsigned.zip': 'winzip',
      'mini-harness-0.1.1-linux-x86_64-unsigned.AppImage': 'appimage',
      'mini-harness-0.1.1-mac-arm64.zip': 'zip',
      'mini-harness-0.1.1-mac-arm64.dmg': 'dmg',
    }
    for (const [name, body] of Object.entries(files)) writeFileSync(join(dir, name), body)
    writeFileSync(join(dir, 'mini-harness-0.1.1-win-x64-setup-unsigned.exe.blockmap'), 'bm')

    const written = buildFeeds({ dir, version: '0.1.1', releaseDate: '2026-12-17T00:00:00.000Z' })
    assert.deepEqual(written.sort(), ['latest-linux.yml', 'latest-mac.yml', 'latest.yml'])

    const yml = readFileSync(join(dir, 'latest.yml'), 'utf8')
    assert.match(yml, /mini-harness-0\.1\.1-win-x64-setup-unsigned\.exe/)
    assert.ok(!yml.includes('portable'))
    assert.ok(!yml.includes('win-x64-unsigned.zip'))
    const expected = createHash('sha512').update('setup').digest('base64')
    assert.ok(yml.includes(expected))
    assert.match(yml, /blockMapSize: 2/)

    // macOS：zip 是（将来签名后的）自动更新载荷，排在 path；dmg 供当前降级通道人工覆盖。
    const mac = readFileSync(join(dir, 'latest-mac.yml'), 'utf8')
    assert.match(mac, /^path: mini-harness-0\.1\.1-mac-arm64\.zip$/m)
    assert.ok(mac.includes('mini-harness-0.1.1-mac-arm64.dmg'))
    assert.ok(!mac.includes('win-x64-unsigned.zip'))
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})
