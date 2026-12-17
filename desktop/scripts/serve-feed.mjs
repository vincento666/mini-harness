// 本地静态 feed：验证「检查 → 下载 → 替换 → 重启」时替代真实发布源。
// 只读、不写盘，每个请求打一行日志，方便把「更新器到底取了哪些文件」抄进证据。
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

const dir = resolve(process.argv[2] ?? '.')
const port = Number(process.argv[3] ?? 8100)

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
    response.writeHead(200, {
      'Content-Length': info.size,
      'Content-Type': TYPES[extname(target)] ?? 'application/octet-stream',
    })
    console.log(`${request.method} ${pathname} ${info.size} bytes`)
    createReadStream(target).pipe(response)
  } catch {
    console.log(`${request.method} ${pathname} 404`)
    response.writeHead(404).end('not found')
  }
})

server.listen(port, '127.0.0.1', () => {
  console.log(`feed: http://127.0.0.1:${port}/ dir=${dir}`)
})
