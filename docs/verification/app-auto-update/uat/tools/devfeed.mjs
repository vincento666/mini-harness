// UAT 用的静态 feed：可延时、可忽略 Range（全量下载）、可分片限速，便于观察进度。
// 用法：node devfeed.mjs <dir> <port> [--delay=ms] [--no-range] [--slice=bytes] [--slice-delay=ms]
import { createReadStream, statSync } from 'node:fs'
import { createServer } from 'node:http'
import { extname, join, normalize, resolve } from 'node:path'

const dir = resolve(process.argv[2])
const port = Number(process.argv[3])
const opts = Object.fromEntries(
  process.argv.slice(4).map((arg) => {
    const [k, v] = arg.replace(/^--/, '').split('=')
    return [k, v ?? 'true']
  }),
)
const delay = Number(opts.delay ?? 0)
const noRange = opts['no-range'] === 'true'
const slice = Number(opts.slice ?? 0)
const sliceDelay = Number(opts['slice-delay'] ?? 0)

const TYPES = {
  '.yml': 'text/yaml; charset=utf-8',
  '.AppImage': 'application/octet-stream',
  '.dmg': 'application/octet-stream',
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

function parseRange(header, size) {
  if (noRange || typeof header !== 'string') return null
  const m = /^bytes=(.+)$/.exec(header.trim())
  if (m === null) return null
  const first = m[1].split(',')[0].trim()
  const [a, b] = first.split('-')
  let start = a === '' ? size - Number(b) : Number(a)
  let end = b === '' ? size - 1 : Math.min(Number(b), size - 1)
  if (!Number.isFinite(start) || !Number.isFinite(end) || start > end || start >= size) return null
  return { start, end }
}

const server = createServer(async (request, response) => {
  const pathname = decodeURIComponent(new URL(request.url ?? '/', 'http://127.0.0.1').pathname)
  const target = normalize(join(dir, pathname))
  if (!target.startsWith(dir)) return response.writeHead(403).end('forbidden')
  try {
    const size = statSync(target).size
    const type = TYPES[extname(target)] ?? 'application/octet-stream'
    const range = parseRange(request.headers.range, size)
    if (delay > 0) {
      console.log(`${request.method} ${pathname} delayed ${delay}ms`)
      await sleep(delay)
    }
    if (range === null) {
      response.writeHead(200, { 'Content-Length': size, 'Content-Type': type, 'Accept-Ranges': 'bytes' })
      console.log(`${request.method} ${pathname} 200 ${size}`)
    } else {
      response.writeHead(206, {
        'Content-Length': range.end - range.start + 1,
        'Content-Range': `bytes ${range.start}-${range.end}/${size}`,
        'Content-Type': type,
        'Accept-Ranges': 'bytes',
      })
      console.log(`${request.method} ${pathname} 206 ${range.start}-${range.end}/${size}`)
    }
    const start = range?.start ?? 0
    const end = range?.end ?? size - 1
    if (slice <= 0) {
      createReadStream(target, { start, end }).pipe(response)
      return
    }
    let offset = start
    while (offset <= end) {
      const stop = Math.min(offset + slice - 1, end)
      const chunk = createReadStream(target, { start: offset, end: stop })
      await new Promise((resolveDone, reject) => {
        chunk.on('data', (buf) => response.write(buf))
        chunk.on('end', resolveDone)
        chunk.on('error', reject)
      })
      offset = stop + 1
      if (sliceDelay > 0) await sleep(sliceDelay)
    }
    response.end()
  } catch {
    console.log(`${request.method} ${pathname} 404`)
    response.writeHead(404).end('not found')
  }
})

server.listen(port, '127.0.0.1', () => console.log(`feed: http://127.0.0.1:${port}/ dir=${dir}`))
