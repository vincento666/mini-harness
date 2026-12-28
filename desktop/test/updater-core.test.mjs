import assert from 'node:assert/strict'
import { test } from 'node:test'

import {
  classifyUpdateError,
  compareVersions,
  feedFileName,
  githubLatestFeedUrl,
  normalizeFeedUrl,
  parseAppUpdateYml,
  parseLatestYml,
  pickMacPayload,
} from '../src/updater-core.mjs'

test('版本比较按 semver：补丁位、预发布、预发布数字段', () => {
  assert.equal(compareVersions('0.1.0', '0.1.1'), -1)
  assert.equal(compareVersions('0.1.1', '0.1.1'), 0)
  assert.equal(compareVersions('v0.2.0', '0.1.9'), 1)
  assert.equal(compareVersions('1.0.0', '1.0.0-beta.1'), 1)
  assert.equal(compareVersions('1.0.0-beta.1', '1.0.0-beta.2'), -1)
  assert.equal(compareVersions('1.0.0-beta.2', '1.0.0-beta.10'), -1)
  assert.equal(compareVersions('1.0.0-alpha', '1.0.0-beta'), -1)
  assert.equal(compareVersions('1.0.0-beta', '1.0.0-beta.1'), -1)
  assert.equal(compareVersions('1.0.0+build.9', '1.0.0'), 0)
})

test('版本比较拒绝非 semver，给出版本原文', () => {
  assert.throws(() => compareVersions('0.1', '0.1.0'), /不是合法版本：0\.1/)
})

test('解析 Windows latest.yml：path / files[] / size 归一为数字', () => {
  const parsed = parseLatestYml(`version: 0.1.1
files:
  - url: mini-harness-0.1.1-win-x64-setup.exe
    sha512: abc==
    size: 12345
path: mini-harness-0.1.1-win-x64-setup.exe
sha512: abc==
releaseDate: '2026-12-17T00:00:00.000Z'
`)
  assert.equal(parsed.version, '0.1.1')
  assert.equal(parsed.path, 'mini-harness-0.1.1-win-x64-setup.exe')
  assert.equal(parsed.files.length, 1)
  assert.equal(parsed.files[0].url, 'mini-harness-0.1.1-win-x64-setup.exe')
  assert.equal(parsed.files[0].sha512, 'abc==')
  assert.equal(parsed.files[0].size, 12345)
})

test('解析 macOS / Linux yml：带引号的版本与多文件', () => {
  const parsed = parseLatestYml(`version: "0.1.1"
files:
  - url: mini-harness-0.1.1-mac-arm64.zip
    sha512: one
    size: 1
  - url: mini-harness-0.1.1-mac-arm64.dmg
    sha512: two
    size: 2
path: mini-harness-0.1.1-mac-arm64.zip
sha512: one
`)
  assert.equal(parsed.version, '0.1.1')
  assert.equal(parsed.files.length, 2)
  assert.equal(parsed.files[1].url, 'mini-harness-0.1.1-mac-arm64.dmg')
})

test('缺 version 的 feed 视为坏元数据', () => {
  assert.throws(() => parseLatestYml('path: x.exe\n'), /缺少 version/)
})

test('feed 文件名按平台约定', () => {
  assert.equal(feedFileName('win32'), 'latest.yml')
  assert.equal(feedFileName('darwin'), 'latest-mac.yml')
  assert.equal(feedFileName('linux'), 'latest-linux.yml')
})

test('解析 app-update.yml 的 provider / url / channel / GitHub 坐标', () => {
  const parsed = parseAppUpdateYml(`provider: github
owner: vincento666
repo: mini-harness
releaseType: release
channel: latest
updaterCacheDirName: mini-harness-updater
`)
  assert.deepEqual(parsed, {
    provider: 'github',
    url: null,
    channel: 'latest',
    owner: 'vincento666',
    repo: 'mini-harness',
    releaseType: 'release',
  })
  assert.deepEqual(parseAppUpdateYml(''), {
    provider: null,
    url: null,
    channel: null,
    owner: null,
    repo: null,
    releaseType: null,
  })
})

test('GitHub provider 的降级 feed 用 releases/latest/download（自动跳过 prerelease）', () => {
  assert.equal(
    githubLatestFeedUrl({ provider: 'github', owner: 'o', repo: 'r' }),
    'https://github.com/o/r/releases/latest/download',
  )
  assert.equal(githubLatestFeedUrl({ provider: 'generic', url: 'https://x' }), null)
  assert.equal(githubLatestFeedUrl({ provider: 'github', owner: null, repo: 'r' }), null)
})

test('macOS 载荷优先 dmg，没有才退回 zip', () => {
  const files = [
    { url: 'a.zip' },
    { url: 'a.dmg' },
  ]
  assert.equal(pickMacPayload(files).url, 'a.dmg')
  assert.equal(pickMacPayload([{ url: 'a.zip' }]).url, 'a.zip')
  assert.equal(pickMacPayload([]), null)
  assert.equal(pickMacPayload(undefined), null)
})

test('错误分类：校验失败 / 网络 / 无 feed / 其它', () => {
  assert.deepEqual(classifyUpdateError({ code: 'ERR_UPDATER_INVALID_SIGNATURE' }), {
    kind: 'checksum',
    message: '更新包校验失败，已放弃安装',
  })
  assert.equal(classifyUpdateError(new Error('sha512 mismatch')).kind, 'checksum')
  assert.equal(classifyUpdateError({ code: 'ENOTFOUND' }).kind, 'network')
  assert.equal(classifyUpdateError(new Error('connect ETIMEDOUT 1.2.3.4:443')).kind, 'network')
  assert.deepEqual(classifyUpdateError(new Error('HttpError: 404 Not Found')), {
    kind: 'no-feed',
    message: '检查更新失败：更新源没有可用版本',
  })
  assert.equal(classifyUpdateError({ code: 'ERR_UPDATER_LATEST_VERSION_NOT_FOUND' }).kind, 'no-feed')
  assert.deepEqual(classifyUpdateError(new Error('boom')), {
    kind: 'generic',
    message: '检查更新失败：boom',
  })
})

test('更新源只接受 http(s) 绝对地址', () => {
  assert.equal(normalizeFeedUrl('http://127.0.0.1:8100/'), 'http://127.0.0.1:8100')
  assert.equal(normalizeFeedUrl('https://example.com/feed'), 'https://example.com/feed')
  assert.equal(normalizeFeedUrl('file:///tmp/feed'), null)
  assert.equal(normalizeFeedUrl('/relative'), null)
  assert.equal(normalizeFeedUrl(''), null)
  assert.equal(normalizeFeedUrl(undefined), null)
})
