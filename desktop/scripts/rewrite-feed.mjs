// 把 latest*.yml 里相对的 path / files[].url 改写成绝对 URL。
//
// 为什么要改写：固定 tag `update-feed` 只放元数据（小），安装包与 blockmap 留在带短 SHA 的
// 构建身份 release 里。electron-updater 用 `new URL(file.url, feedUrl)` 解析，绝对 URL 优先，
// 所以改写后仍能从正确的 release 下载，且 feed 不必复制数百 MB 资产。
//
// 用法：node desktop/scripts/rewrite-feed.mjs <release 目录> <构建身份 release 的下载前缀>
import { readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

const ABSOLUTE = /^[a-z][a-z0-9+.-]*:\/\//i

export function rewriteFeedUrls(text, baseUrl) {
  const base = baseUrl.endsWith('/') ? baseUrl : `${baseUrl}/`
  return text
    .split('\n')
    .map((line) => {
      const match = line.match(/^(\s*)(- )?(url|path):\s*(\S+)\s*$/)
      if (match === null) return line
      const [, indent, dash, key, value] = match
      if (ABSOLUTE.test(value)) return line
      return `${indent}${dash ?? ''}${key}: ${base}${value}`
    })
    .join('\n')
}

function main(argv) {
  const dir = argv[2]
  const baseUrl = argv[3]
  if (dir === undefined || baseUrl === undefined) {
    console.error('用法：rewrite-feed.mjs <release 目录> <绝对下载前缀>')
    return 2
  }
  const files = readdirSync(dir).filter((name) => /^latest.*\.yml$/.test(name))
  if (files.length === 0) {
    console.error(`没有 latest*.yml：${dir}`)
    return 1
  }
  for (const name of files) {
    const path = join(dir, name)
    const before = readFileSync(path, 'utf8')
    writeFileSync(path, rewriteFeedUrls(before, baseUrl))
    console.log(`rewrote ${name}`)
  }
  return 0
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  process.exit(main(process.argv))
}
