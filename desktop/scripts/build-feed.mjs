// 生成 electron-updater 的 latest*.yml。
//
// electron-builder 只在真正 publish 时写这些文件（PublishManager 里 `if (this.isPublish)`），
// 而 CI 用 `--publish never`（发布由 gh CLI 做），所以按它的格式自己生成：
//   version / files[]（url、sha512、size、blockMapSize）/ path / sha512 / releaseDate
// 差值块存在时带 blockMapSize，NSIS 才能走差分下载。
//
// 用法：node desktop/scripts/build-feed.mjs <release 目录>
import { createHash } from 'node:crypto'
import { closeSync, existsSync, openSync, readdirSync, readFileSync, readSync, statSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

function sha512(path) {
  return createHash('sha512').update(readFileSync(path)).digest('base64')
}

/**
 * AppImage 的 blockmap 是「追加在文件尾部」的：末尾 4 字节是压缩 blockmap 的长度（BE）。
 * electron-updater 的 FileWithEmbeddedBlockMapDifferentialDownloader 就是按这个偏移取元数据，
 * 所以 feed 里必须给出 blockMapSize，否则差分下载会因为 size=NaN 退化成全量下载。
 */
function embeddedBlockMapSize(path) {
  const size = statSync(path).size
  const buffer = Buffer.allocUnsafe(4)
  const fd = openSync(path, 'r')
  try {
    readSync(fd, buffer, 0, 4, size - 4)
    return buffer.readUInt32BE(0)
  } finally {
    closeSync(fd)
  }
}

/** 纯函数：给定文件（含绝对路径、名字、大小、sha512、blockMapSize）生成 yml 文本。 */
export function renderFeed({ version, files, releaseDate }) {
  const lines = [`version: ${version}`, 'files:']
  for (const file of files) {
    lines.push(`  - url: ${file.name}`)
    lines.push(`    sha512: ${file.sha512}`)
    lines.push(`    size: ${file.size}`)
    if (file.blockMapSize !== null) lines.push(`    blockMapSize: ${file.blockMapSize}`)
  }
  const first = files[0]
  lines.push(`path: ${first.name}`)
  lines.push(`sha512: ${first.sha512}`)
  lines.push(`releaseDate: '${releaseDate}'`)
  return `${lines.join('\n')}\n`
}

function describe(dir, name) {
  const path = join(dir, name)
  const blockMap = `${path}.blockmap`
  const external = existsSync(blockMap) ? statSync(blockMap).size : null
  return {
    name,
    sha512: sha512(path),
    size: statSync(path).size,
    blockMapSize: external ?? (name.endsWith('.AppImage') ? embeddedBlockMapSize(path) : null),
  }
}

const PLATFORMS = [
  // portable 与 deb 不在更新通道里：只取 NSIS setup。
  { file: 'latest.yml', match: (name) => /-setup[^/]*\.exe$/.test(name) },
  { file: 'latest-linux.yml', match: (name) => name.endsWith('.AppImage') },
  // macOS 用 zip 作为（将来签名后的）自动更新载荷，dmg 只用于当前的人工覆盖安装。
  // 必须限定 `-mac-`：否则 Windows 的 zip 会被误当成 mac 产物生成假 feed。
  { file: 'latest-mac.yml', match: (name) => /-mac-[^/]*\.(zip|dmg)$/.test(name), rank: (name) => (name.endsWith('.zip') ? 0 : 1) },
]

export function buildFeeds({ dir, version, releaseDate = new Date().toISOString() }) {
  const names = readdirSync(dir)
  // 只收当前版本的产物：release 目录里可能残留旧版本安装包（本地重跑、增量构建），
  // 混进 files[] 会让 electron-updater 选到旧文件名并 404。
  const current = names.filter((name) => name.includes(`-${version}-`))
  const written = []
  for (const platform of PLATFORMS) {
    const matched = current
      .filter(platform.match)
      .sort((a, b) => (platform.rank?.(a) ?? 0) - (platform.rank?.(b) ?? 0) || a.localeCompare(b))
    if (matched.length === 0) continue
    const files = matched.map((name) => describe(dir, name))
    writeFileSync(join(dir, platform.file), renderFeed({ version, files, releaseDate }))
    written.push(platform.file)
  }
  return written
}

function main(argv) {
  const dir = argv[2]
  if (dir === undefined) {
    console.error('用法：build-feed.mjs <release 目录>')
    return 2
  }
  const version = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8')).version
  const written = buildFeeds({ dir, version })
  if (written.length === 0) {
    console.error(`没有可生成 feed 的安装包：${dir}`)
    return 1
  }
  console.log(`feed: ${written.join(', ')} -> ${dir}`)
  return 0
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  process.exit(main(process.argv))
}
