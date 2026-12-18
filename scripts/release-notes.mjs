#!/usr/bin/env node
// 发布说明生成器：把 conventional commits 变成七段式 fix log，并当校验器用。
//
// 为什么要有它：release 页面是用户能看到的唯一 changelog，`--generate-notes` 只有一串提交标题，
// 说不清「改了什么 / 怎么验的 / 还剩什么坑」。七段是硬约束，缺段或 Fixed 没挂 commit 短 SHA
// 一律让 CI 红（发布门禁），避免又退回「随便写两句」。
//
// 七段固定顺序：Added / Changed / Fixed / Security / Verification / Known Issues / Artifacts
// 空段写「无」。
//
// 用法：
//   node scripts/release-notes.mjs --version 0.1.4 --range <prev-tag>..HEAD \
//     --artifacts assets --annotations /tmp/annotations.jsonl --checks /tmp/checks.txt \
//     --known-issues docs/release/known-issues.md --out release-notes.md
//   node scripts/release-notes.mjs --check release-notes.md     # 七段齐全 + Fixed 带短 SHA
//
// `--annotations` 是 `gh api .../jobs/<id>/annotations` 的输出（每行一个 JSON），
// 里面 `::notice::` 行就是三端冒烟与签名状态的原文（SMOKE / NSIS / portable / MACOS_* / UPDATE E2E /
// WINDOWS_SIGNING / LINUX_SIGNING）。
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { existsSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const SECTIONS = [
  ['Added', '新增'],
  ['Changed', '变更'],
  ['Fixed', '修复'],
  ['Security', '安全'],
  ['Verification', '验证'],
  ['Known Issues', '已知问题'],
  ['Artifacts', '产物'],
]

// 生成器写的是 `（`abc1234`）`：括号里包着反引号，正则必须容得下，否则门禁误杀自己生成的正文。
const NEEDS_SHA = /[（(]`?[0-9a-f]{7,40}`?[）)]/

function parseArgs(argv) {
  const out = { range: 'HEAD', artifacts: '', annotations: '', checks: '', knownIssues: 'docs/release/known-issues.md' }
  for (let i = 0; i < argv.length; i += 1) {
    const key = argv[i]
    const value = argv[i + 1]
    if (key === '--check') {
      out.check = value
      i += 1
    } else if (key.startsWith('--')) {
      const name = key.slice(2).replace(/-([a-z])/g, (_, c) => c.toUpperCase())
      out[name] = value
      i += 1
    }
  }
  return out
}

// 七段齐全、Fixed 每条带短 SHA、Verification 不是「无」。返回问题列表，空数组即通过。
export function validate(text) {
  const problems = []
  for (const [name] of SECTIONS) {
    const pattern = new RegExp(`^## ${name}\\s*$`, 'm')
    if (!pattern.test(text)) problems.push(`缺段：## ${name}`)
  }
  const fixed = text.split(/^## /m).find((block) => block.startsWith('Fixed'))
  if (fixed !== undefined) {
    const body = fixed.replace(/^Fixed[^\n]*\n/, '').trim()
    const bullets = body.split('\n').filter((line) => line.startsWith('- '))
    // 「无」是合法写法：本版可以没有修复，但不许留空。
    if (body !== '无') {
      if (bullets.length === 0) problems.push('Fixed 段没有条目（没有就写「无」）')
      for (const line of bullets) {
        if (!NEEDS_SHA.test(line)) problems.push(`Fixed 条目没有 commit 短 SHA：${line.slice(0, 60)}`)
      }
    }
  }
  const verification = text.split(/^## /m).find((block) => block.startsWith('Verification'))
  if (verification !== undefined && verification.replace(/^Verification.*$/m, '').trim() === '无') {
    problems.push('Verification 段不能是「无」：发布必须附冒烟/gates 原文')
  }
  return problems
}

function git(args) {
  return execFileSync('git', args, { encoding: 'utf8' })
}

// 提交 → 段落分类。只在「一句话有多种读法」时才会错，所以规则写死在这里，改规则就是改发布口径。
function classify(type, subject, body) {
  const text = `${subject}\n${body}`
  if (/安全|security|cve|加固|越权/i.test(text)) return 'Security'
  if (type === 'feat') return 'Added'
  if (type === 'fix') return 'Fixed'
  return 'Changed'
}

function collectCommits(range) {
  const raw = git(['log', '--no-merges', '--format=%H%x1f%s%x1f%b%x1e', range])
  const buckets = { Added: [], Changed: [], Fixed: [], Security: [] }
  for (const record of raw.split('\x1e')) {
    const [sha, subject, body] = record.split('\x1f').map((part) => (part ?? '').trim())
    if (!sha || !subject) continue
    const matched = subject.match(/^(\w+)(?:\(([^)]*)\))?!?:\s*(.+)$/)
    if (matched === null) {
      buckets.Changed.push(`- ${subject}（\`${sha.slice(0, 7)}\`）`)
      continue
    }
    const [, type, scope, text] = matched
    const section = classify(type, text, body)
    const tag = scope === undefined ? '' : `${scope}: `
    buckets[section].push(`- ${tag}${text}（\`${sha.slice(0, 7)}\`）`)
  }
  return buckets
}

function readAnnotations(path) {
  if (!existsSync(path)) return []
  const keep = /^(SMOKE|NSIS|portable|MACOS_|UPDATE E2E|WINDOWS_SIGNING|LINUX_SIGNING)/
  const lines = []
  for (const line of readFileSync(path, 'utf8').split('\n')) {
    if (line.trim() === '') continue
    let message = ''
    try {
      const annotation = JSON.parse(line)
      message = annotation.message ?? ''
    } catch {
      continue
    }
    for (const row of message.split(/\r?\n/)) {
      if (keep.test(row.trim())) lines.push(row.trim())
    }
  }
  return [...new Set(lines)]
}

function hashFile(path) {
  return createHash('sha256').update(readFileSync(path)).digest('hex')
}

function artifactsTable(dir) {
  if (dir === '' || !existsSync(dir)) return ''
  const files = readdirSync(dir)
    .filter((name) => !name.startsWith('VERIFICATION') && !name.startsWith('builder-'))
    .filter((name) => statSync(join(dir, name)).isFile())
    .sort()
  if (files.length === 0) return ''
  const rows = files.map((name) => {
    const path = join(dir, name)
    return `| \`${name}\` | ${statSync(path).size} | \`${hashFile(path)}\` |`
  })
  return ['| 文件 | 字节 | sha256 |', '| --- | --- | --- |', ...rows].join('\n')
}

function bulletList(items) {
  return items.length === 0 ? '无' : items.join('\n')
}

function buildNotes({ version, range, buckets, annotations, checks, knownIssues, artifacts }) {
  const verification = []
  if (checks !== '') {
    const gateRows = readFileSync(checks, 'utf8')
      .split('\n')
      .map((line) => line.trim())
      .filter((line) => line !== '')
    if (gateRows.length > 0) verification.push(['gates（本提交的 check-runs）：', '```text', ...gateRows, '```'].join('\n'))
  }
  if (annotations.length > 0) {
    verification.push(['三端冒烟与更新 E2E 原文：', '```text', ...annotations, '```'].join('\n'))
  }
  const known = existsSync(knownIssues) ? readFileSync(knownIssues, 'utf8').trim() : ''
  const table = artifactsTable(artifacts)
  const head = [`# mini-harness ${version}`, '', `范围：\`${range}\``, '']
  const body = [
    '## Added',
    bulletList(buckets.Added),
    '',
    '## Changed',
    bulletList(buckets.Changed),
    '',
    '## Fixed',
    bulletList(buckets.Fixed),
    '',
    '## Security',
    bulletList(buckets.Security),
    '',
    '## Verification',
    verification.length === 0 ? '无' : verification.join('\n\n'),
    '',
    '## Known Issues',
    known === '' ? '无' : known,
    '',
    '## Artifacts',
    table === '' ? '无' : table,
    '',
  ]
  return [...head, ...body].join('\n')
}

const args = parseArgs(process.argv.slice(2))
if (args.check !== undefined) {
  const problems = validate(readFileSync(args.check, 'utf8'))
  if (problems.length > 0) {
    for (const problem of problems) console.error(`::error::release-notes ${problem}`)
    console.error(`release-notes: ${problems.length} 处不合格，拒绝发布`)
    process.exit(1)
  }
  console.log(`release-notes: ${args.check} 七段齐全，Fixed 条目都带短 SHA`)
  process.exit(0)
}

if (!args.version || !args.out) {
  console.error('用法：release-notes.mjs --version <x.y.z> --range <a..b> --out <file> [--artifacts dir] [--annotations f] [--checks f]')
  process.exit(2)
}

const notes = buildNotes({
  version: args.version,
  range: args.range,
  buckets: collectCommits(args.range),
  annotations: readAnnotations(args.annotations ?? ''),
  checks: args.checks ?? '',
  knownIssues: args.knownIssues,
  artifacts: args.artifacts ?? '',
})
writeFileSync(args.out, notes)
const problems = validate(notes)
if (problems.length > 0) {
  for (const problem of problems) console.error(`::error::release-notes ${problem}`)
  process.exit(1)
}
console.log(`release-notes: 已生成 ${args.out}（${notes.split('\n').length} 行）`)
