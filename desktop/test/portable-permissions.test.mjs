import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { test } from 'node:test'

const root = join(import.meta.dirname, '..', '..')

/** 只截取拉起 host 的那一段，避免把注释或 web 命令里的字样当成证据。 */
function hostCommand(text, marker, end) {
  const from = text.indexOf(marker)
  assert.notEqual(from, -1, `找不到 host 启动命令：${marker}`)
  const to = end === undefined ? text.length : text.indexOf(end, from)
  assert.notEqual(to, -1, `找不到 host 启动命令的结束标记：${end}`)
  return text.slice(from, to)
}

test('便携包 Unix 启动脚本给 host 下发两个权限开关', () => {
  const text = readFileSync(join(root, 'scripts', 'portable', 'start.sh'), 'utf8')
  const command = hostCommand(text, 'cli.main host', 'host.log')
  assert.match(command, /--allow-danger-full-access/)
  assert.match(command, /--allow-auto-approval/)
})

test('便携包 Windows 启动脚本给 host 下发两个权限开关', () => {
  const text = readFileSync(join(root, 'scripts', 'portable', 'start.cmd'), 'utf8')
  const line = text.split('\n').find((item) => item.includes("'host'"))
  assert.ok(line, '找不到 host 启动命令')
  assert.match(line, /--allow-danger-full-access/)
  assert.match(line, /--allow-auto-approval/)
})
