// 更新模块的纯函数层：版本比较、feed 解析、错误分类。
// 不 import electron / electron-updater，`node --test` 可直接导入。

const SEMVER = /^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$/

function parseVersion(value) {
  const match = SEMVER.exec(String(value).trim())
  if (match === null) throw new Error(`不是合法版本：${value}`)
  return {
    numbers: [Number(match[1]), Number(match[2]), Number(match[3])],
    prerelease: match[4] === undefined ? null : match[4].split('.'),
  }
}

/**
 * semver 比较：a > b 返回 1，相等 0，a < b 返回 -1。
 * 预发布按 semver §11：数字标识按数值比，字母按字典序，段数少的小；有预发布 < 无预发布。
 */
export function compareVersions(a, b) {
  const left = parseVersion(a)
  const right = parseVersion(b)
  for (let index = 0; index < 3; index += 1) {
    if (left.numbers[index] !== right.numbers[index]) {
      return left.numbers[index] > right.numbers[index] ? 1 : -1
    }
  }
  if (left.prerelease === null && right.prerelease === null) return 0
  if (left.prerelease === null) return 1
  if (right.prerelease === null) return -1
  const length = Math.max(left.prerelease.length, right.prerelease.length)
  for (let index = 0; index < length; index += 1) {
    const one = left.prerelease[index]
    const two = right.prerelease[index]
    if (one === undefined) return -1
    if (two === undefined) return 1
    const oneNumeric = /^\d+$/.test(one)
    const twoNumeric = /^\d+$/.test(two)
    if (oneNumeric && twoNumeric) {
      if (Number(one) !== Number(two)) return Number(one) > Number(two) ? 1 : -1
    } else if (one !== two) {
      return one > two ? 1 : -1
    }
  }
  return 0
}

function unquote(value) {
  const trimmed = value.trim()
  if (trimmed.length >= 2 && (trimmed.startsWith('"') && trimmed.endsWith('"'))) {
    return trimmed.slice(1, -1)
  }
  return trimmed
}

/**
 * 解析 electron-builder 产出的 latest*.yml 子集：version / path / sha512 / files[]。
 * 只覆盖需要的键；缺 version 视为坏 feed（抛错，调用方归为「更新源没有可用版本」）。
 */
export function parseLatestYml(text) {
  const result = { version: null, path: null, sha512: null, files: [] }
  let inFiles = false
  let current = null

  for (const raw of String(text).split('\n')) {
    const line = raw.replace(/\s+$/, '')
    const trimmed = line.trim()
    if (trimmed === '' || trimmed.startsWith('#')) continue

    const top = /^([A-Za-z][\w-]*):\s*(.*)$/.exec(line)
    if (top !== null && !line.startsWith(' ')) {
      const [, key, value] = top
      inFiles = key === 'files' && value === ''
      current = null
      if (key === 'version') result.version = unquote(value)
      if (key === 'path') result.path = unquote(value)
      if (key === 'sha512') result.sha512 = unquote(value)
      continue
    }
    if (!inFiles) continue

    const item = /^\s*-\s*([\w-]+):\s*(.*)$/.exec(line)
    if (item !== null) {
      current = { [item[1]]: unquote(item[2]) }
      result.files.push(current)
      continue
    }
    const continuation = /^\s+([\w-]+):\s*(.*)$/.exec(line)
    if (continuation !== null && current !== null) {
      current[continuation[1]] = unquote(continuation[2])
    }
  }

  if (result.version === null || result.version === '') {
    throw new Error('更新源元数据缺少 version')
  }
  for (const file of result.files) {
    if (file.size !== undefined) file.size = Number(file.size)
  }
  return result
}

/** feed 文件名按 electron-builder 的约定，Windows 叫 latest.yml。 */
export function feedFileName(platform) {
  if (platform === 'win32') return 'latest.yml'
  if (platform === 'darwin') return 'latest-mac.yml'
  return 'latest-linux.yml'
}

/**
 * 解析 electron-builder 写进 resources 的 app-update.yml。
 * GitHub provider 只有 owner/repo，没有 url；macOS 降级通道据此拼
 * `releases/latest/download`（正式 release 才有 latest）。
 */
export function parseAppUpdateYml(text) {
  const result = { provider: null, url: null, channel: null, owner: null, repo: null, releaseType: null }
  for (const raw of String(text).split('\n')) {
    const line = raw.trim()
    const match = /^(provider|url|channel|owner|repo|releaseType):\s*(.+)$/.exec(line)
    if (match === null) continue
    result[match[1]] = unquote(match[2])
  }
  return result
}

/** GitHub 正式 release 的固定下载前缀；`releases/latest` 会跳过 prerelease。 */
export function githubLatestFeedUrl(config) {
  if (config?.provider !== 'github' || !config.owner || !config.repo) return null
  return `https://github.com/${config.owner}/${config.repo}/releases/latest/download`
}

/** macOS 降级通道的载荷：优先 dmg（人要手动挂载覆盖），没有 dmg 才退回 zip。 */
export function pickMacPayload(files) {
  const list = Array.isArray(files) ? files : []
  return (
    list.find((file) => typeof file?.url === 'string' && file.url.split('?')[0].endsWith('.dmg')) ??
    list.find((file) => typeof file?.url === 'string' && file.url.split('?')[0].endsWith('.zip')) ??
    null
  )
}

const CHECKSUM = /ERR_UPDATER_INVALID_SIGNATURE|ERR_UPDATER_CHECKSUM|sha512|checksum/i
const NETWORK = /ENOTFOUND|ETIMEDOUT|ECONNREFUSED|ECONNRESET|EAI_AGAIN|ERR_NETWORK|ERR_CONNECTION|net::/i
const NO_FEED = /404|ERR_UPDATER_LATEST_VERSION_NOT_FOUND|ERR_UPDATER_CHANNEL_FILE_NOT_FOUND|Cannot find latest/i

/**
 * 错误归一：错误对象优先看 code，再看 message。
 * 返回 { kind, message }，message 是直接给用户看的中文。
 */
export function classifyUpdateError(error) {
  const code = typeof error?.code === 'string' ? error.code : ''
  const text = typeof error?.message === 'string' ? error.message : String(error ?? '')
  const haystack = `${code} ${text}`

  if (CHECKSUM.test(haystack)) {
    return { kind: 'checksum', message: '更新包校验失败，已放弃安装' }
  }
  if (NETWORK.test(code) || NETWORK.test(text)) {
    return { kind: 'network', message: '检查更新失败：网络不可达' }
  }
  if (NO_FEED.test(haystack)) {
    return { kind: 'no-feed', message: '检查更新失败：更新源没有可用版本' }
  }
  return { kind: 'generic', message: `检查更新失败：${text === '' ? '未知错误' : text}` }
}

/** 更新源必须是 http(s) 绝对地址；返回规范化后的 URL 或 null。 */
export function normalizeFeedUrl(value) {
  if (typeof value !== 'string' || value.trim() === '') return null
  try {
    const url = new URL(value.trim())
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return null
    return url.toString().replace(/\/$/, '')
  } catch {
    return null
  }
}
