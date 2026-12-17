#!/usr/bin/env node
// 版本唯一来源的五个落点：pyproject.toml、src/mini_harness/__init__.py、desktop/package.json、
// shell/package.json、uv.lock（editable 包的 version 段）。不带参数 = 校验五者相等（不等退出 1）；
// 带 semver 参数 = 同时改写五处。两个 package-lock 的根版本也一起改写，否则 `npm ci` 会因
// lock 与 package.json 不一致报错。
//
// 用法：
//   node scripts/version.mjs            # 校验
//   node scripts/version.mjs 0.1.1      # 同步到 0.1.1
import { readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')

const TARGETS = [
  {
    path: 'pyproject.toml',
    pep440: true,
    read: (text) => text.match(/^version = "([^"]+)"/m)?.[1],
    write: (text, version) => text.replace(/^version = "[^"]+"/m, `version = "${version}"`),
  },
  {
    path: 'src/mini_harness/__init__.py',
    pep440: true,
    read: (text) => text.match(/^__version__ = "([^"]+)"/m)?.[1],
    write: (text, version) => text.replace(/^__version__ = "[^"]+"/m, `__version__ = "${version}"`),
  },
  {
    path: 'desktop/package.json',
    read: (text) => JSON.parse(text).version,
    write: (text, version) => {
      const data = JSON.parse(text)
      data.version = version
      return `${JSON.stringify(data, null, 2)}\n`
    },
  },
  {
    path: 'shell/package.json',
    read: (text) => JSON.parse(text).version,
    write: (text, version) => {
      const data = JSON.parse(text)
      data.version = version
      return `${JSON.stringify(data, null, 2)}\n`
    },
  },
  {
    // uv.lock 里同名包只有一段（本仓库的 editable 包），按块匹配避免误改依赖的版本行。
    path: 'uv.lock',
    pep440: true,
    read: (text) => text.match(/\[\[package\]\]\nname = "mini-harness"\nversion = "([^"]+)"/)?.[1],
    write: (text, version) =>
      text.replace(/(\[\[package\]\]\nname = "mini-harness"\nversion = ")[^"]+(")/, `$1${version}$2`),
  },
]

const LOCKFILES = ['desktop/package-lock.json', 'shell/package-lock.json']

const SEMVER = /^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$/

// PEP 440 不认 semver 的 `-prerelease` 后缀（`0.1.5-nightly.0` 会让 uv 解析 tomllib 时报错），
// 所以 pyproject 与 uv.lock 只落基地版本 `0.1.5`；完整 nightly 版本只用于桌面/壳与产物名。
// 校验时按基地版本比较，两者靠同一个 base 对齐。
function pep440(version) {
  return /^(\d+\.\d+\.\d+)/.exec(version)?.[1] ?? version
}

function readVersion(target) {
  const text = readFileSync(join(ROOT, target.path), 'utf8')
  const version = target.read(text)
  if (version === undefined) throw new Error(`读不到版本：${target.path}`)
  return version
}

function main(argv) {
  const next = argv[2]
  if (next !== undefined) {
    if (!SEMVER.test(next)) {
      console.error(`不是合法 semver：${next}`)
      return 2
    }
    for (const target of TARGETS) {
      const absolute = join(ROOT, target.path)
      const text = readFileSync(absolute, 'utf8')
      writeFileSync(absolute, target.write(text, target.pep440 ? pep440(next) : next))
      console.log(`${target.path} -> ${next}`)
    }
    // package-lock 的根版本必须跟着走，否则 `npm ci` 会因 lock 与 package.json 不一致报错。
    for (const name of LOCKFILES) {
      const lockPath = join(ROOT, name)
      const lock = JSON.parse(readFileSync(lockPath, 'utf8'))
      lock.version = next
      if (lock.packages?.[''] !== undefined) lock.packages[''].version = next
      writeFileSync(lockPath, `${JSON.stringify(lock, null, 2)}\n`)
      console.log(`${name} -> ${next}`)
    }
    return 0
  }

  const versions = TARGETS.map((target) => [target.path, readVersion(target)])
  for (const [path, version] of versions) console.log(`${path}: ${version}`)
  const unique = new Set(versions.map(([, version]) => pep440(version)))
  if (unique.size !== 1) {
    console.error(`版本不一致：${[...unique].join(' / ')}`)
    return 1
  }
  return 0
}

process.exit(main(process.argv))
