// macOS 降级通道：只「检查 + 下载 dmg」，安装交给用户手动覆盖。
// 不走 Squirrel.Mac 自动替换（未签名/未公证时会被 Gatekeeper 拦住，且失败无法解释）。
//
// 与 Windows/Linux 的差别只在安装那一步；检查与下载同样有进度、sha512 校验与失败回退。

import { createHash } from 'node:crypto'
import { createWriteStream } from 'node:fs'
import { mkdir, rm } from 'node:fs/promises'
import { basename, dirname, join } from 'node:path'

import { feedFileName, parseLatestYml } from './updater-core.mjs'

export async function fetchLatestFeed({ feedUrl, platform, fetchImpl = fetch }) {
  const url = `${feedUrl}/${feedFileName(platform)}`
  const response = await fetchImpl(url)
  if (!response.ok) {
    throw Object.assign(new Error(`HttpError: ${response.status}`), { code: String(response.status) })
  }
  return parseLatestYml(await response.text())
}

/** 流式下载并顺带算 sha512；校验失败删掉半成品，绝不留下可被误装的包。 */
export async function downloadFile({
  url,
  dest,
  sha512 = null,
  fetchImpl = fetch,
  onProgress = () => {},
  createStream = () => createWriteStream(dest),
}) {
  const response = await fetchImpl(url)
  if (!response.ok) {
    throw Object.assign(new Error(`HttpError: ${response.status}`), { code: String(response.status) })
  }
  const total = Number(response.headers?.get?.('content-length') ?? 0)
  await mkdir(dirname(dest), { recursive: true })

  const hash = createHash('sha512')
  const out = createStream()
  const finished = new Promise((resolve, reject) => {
    out.on('finish', resolve)
    out.on('error', reject)
  })

  let transferred = 0
  try {
    for await (const chunk of response.body) {
      const buffer = Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk)
      hash.update(buffer)
      transferred += buffer.length
      if (!out.write(buffer)) await new Promise((resolve) => out.once('drain', resolve))
      onProgress({ transferred, total, percent: total > 0 ? (transferred / total) * 100 : 0 })
    }
    out.end()
    await finished
  } catch (error) {
    out.destroy()
    await rm(dest, { force: true }).catch(() => {})
    throw error
  }

  const actual = hash.digest('base64')
  if (sha512 !== null && actual !== sha512) {
    await rm(dest, { force: true })
    throw Object.assign(new Error('sha512 mismatch'), { code: 'ERR_UPDATER_CHECKSUM' })
  }
  return { path: dest, sha512: actual }
}

/** 下载目标：Downloads/mini-harness-updates/<版本>-<原文件名>。 */
export function manualDownloadPath(dir, version, url) {
  return join(dir, `${version}-${basename(url.split('?')[0])}`)
}
