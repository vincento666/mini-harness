// 本地静态 feed：验证「检查 → 下载 → 替换 → 重启」时替代真实发布源。
// 只读、不写盘，每个请求打一行日志，方便把「更新器到底取了哪些文件」抄进证据。
//
// 支持单段与多段 Range：electron-updater 的差分下载会先探测 206，再按块/多段取字节。
// 不支持 Range 的静态服务器只会让差分「退化成全量下载」，看不出差分的证据。
//
// 用法：node desktop/scripts/serve-feed.mjs <目录> [端口]
import { createReadStream } from 'node:fs'
import { stat } from 'node:fs/promises'
import { createServer } from 'node:http'
import { extname, join, normalize, resolve } from 'node:path'

const TYPES = {
  '.yml': 'text/yaml; charset=utf-8',
  '.yaml': 'text/yaml; charset=utf-8',
  '.json': 'application/json',
  '.AppImage': 'application/octet-stream',
  '.exe': 'application/octet-stream',
  '.dmg': 'application/octet-stream',
  '.zip': 'application/zip',
  '.deb': 'application/vnd.debian.binary-package',
  '.blockmap': 'application/octet-stream',
}

const BOUNDARY = 'MINIHNS_FEED_BOUNDARY'

const dir = resolve(process.argv[2] ?? '.')
const port = Number(process.argv[3] ?? 8100)

/** 解析 `Range: bytes=0-1,5-9`；返回 null 表示按整文件返回。 */
function parseRanges(header, size) {
  if (typeof header !== 'string') return null
  const match = /^bytes=(.+)$/.exec(header.trim())
  if (match === null) return null
  const ranges = []
  for (const spec of match[1].split(',')) {
    const [startText, endText] = spec.trim().split('-')
    if (startText === '') {
      const suffix = Number(endText)
      if (!Number.isFinite(suffix) || suffix <= 0) continue
      ranges.push({ start: Math.max(0, size - suffix), end: size - 1 })
      continue
    }
    const start = Number(startText)
    const end = endText === '' ? size - 1 : Math.min(Number(endText), size - 1)
    if (!Number.isFinite(start) || !Number.isFinite(end) || start > end || start >= size) continue
    ranges.push({ start, end })
  }
  return ranges.length === 0 ? null : ranges
}

async function writeSlice(response, target, start, end) {
  for await (const chunk of createReadStream(target, { start, end })) {
    response.write(chunk)
  }
}

const server = createServer(async (request, response) => {
  const pathname = decodeURIComponent(new URL(request.url ?? '/', 'http://127.0.0.1').pathname)
  const target = normalize(join(dir, pathname))
  if (!target.startsWith(dir)) {
    response.writeHead(403).end('forbidden')
    return
  }
  try {
    const info = await stat(target)
    if (!info.isFile()) throw new Error('not a file')
    const type = TYPES[extname(target)] ?? 'application/octet-stream'
    const ranges = parseRanges(request.headers.range, info.size)

    if (ranges === null) {
      response.writeHead(200, {
        'Content-Length': info.size,
        'Content-Type': type,
        'Accept-Ranges': 'bytes',
      })
      console.log(`${request.method} ${pathname} ${info.size} bytes`)
      createReadStream(target).pipe(response)
      return
    }

    if (ranges.length === 1) {
      const { start, end } = ranges[0]
      response.writeHead(206, {
        'Content-Length': end - start + 1,
        'Content-Range': `bytes ${start}-${end}/${info.size}`,
        'Content-Type': type,
        'Accept-Ranges': 'bytes',
      })
      console.log(`${request.method} ${pathname} range ${start}-${end}/${info.size}`)
      createReadStream(target, { start, end }).pipe(response)
      return
    }

    response.writeHead(206, {
      'Content-Type': `multipart/byteranges; boundary=${BOUNDARY}`,
      'Accept-Ranges': 'bytes',
    })
    const bytes = ranges.reduce((sum, { start, end }) => sum + (end - start + 1), 0)
    console.log(`${request.method} ${pathname} ranges=${ranges.length} bytes=${bytes}`)
    for (const { start, end } of ranges) {
      response.write(
        `--${BOUNDARY}\r\nContent-Type: ${type}\r\nContent-Range: bytes ${start}-${end}/${info.size}\r\n\r\n`,
      )
      await writeSlice(response, target, start, end)
      response.write('\r\n')
    }
    response.end(`--${BOUNDARY}--\r\n`)
  } catch {
    console.log(`${request.method} ${pathname} 404`)
    response.writeHead(404).end('not found')
  }
})

server.listen(port, '127.0.0.1', () => {
  console.log(`feed: http://127.0.0.1:${port}/ dir=${dir}`)
})
