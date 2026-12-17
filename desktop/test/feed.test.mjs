import assert from 'node:assert/strict'
import { test } from 'node:test'

import { rewriteFeedUrls } from '../scripts/rewrite-feed.mjs'

const BASE = 'https://github.com/vincento666/mini-harness/releases/download/nightly-20261217-abc1234'

test('改写 Windows latest.yml 的 path 与 files[].url', () => {
  const input = `version: 0.1.1
files:
  - url: mini-harness-0.1.1-win-x64-setup.exe
    sha512: abc==
    size: 12345
path: mini-harness-0.1.1-win-x64-setup.exe
sha512: abc==
releaseDate: '2026-12-17T00:00:00.000Z'
`
  const output = rewriteFeedUrls(input, BASE)
  assert.match(output, /^ {2}- url: https:\/\/github\.com\/.*\/mini-harness-0\.1\.1-win-x64-setup\.exe$/m)
  assert.match(output, /^path: https:\/\/github\.com\/.*\/mini-harness-0\.1\.1-win-x64-setup\.exe$/m)
  assert.match(output, /sha512: abc==/)
  assert.match(output, /version: 0\.1\.1/)
})

test('已是绝对 URL 的行保持原样', () => {
  const input = 'path: https://cdn.example.com/a.exe\nfiles:\n  - url: https://cdn.example.com/a.exe\n'
  assert.equal(rewriteFeedUrls(input, BASE), input)
})

test('base 末尾有斜杠时不重复', () => {
  const output = rewriteFeedUrls('path: a.AppImage\n', `${BASE}/`)
  assert.ok(output.includes(`${BASE}/a.AppImage`))
  assert.ok(!output.includes('//a.AppImage'))
})

test('不碰无关的行与缩进', () => {
  const input = 'releaseDate: 2026-12-17T00:00:00.000Z\nfiles:\n  - url: x.zip\n    size: 1\n'
  const output = rewriteFeedUrls(input, BASE)
  assert.equal(
    output,
    `releaseDate: 2026-12-17T00:00:00.000Z\nfiles:\n  - url: ${BASE}/x.zip\n    size: 1\n`,
  )
})
