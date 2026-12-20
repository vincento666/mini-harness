/**
 * 判据：便携包启动宿主时必须下发两个服务器级权限开关。
 *
 * 桌面版的唯一启动路径是 `start.sh` / `start.cmd`（supervisor 调它们）；少一个 flag，
 * `/health.capabilities` 就是 false，壳里的「完全访问」恒禁用。许可只由启动方显式给，
 * 所以这里钉的是启动脚本本身，而不是去改宿主默认值。
 */

import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..')

/** 取「拉起 host 的命令」整段：shell 用行尾反斜杠续行，cmd 是一行 PowerShell 参数表。 */
function hostCommand(script, marker) {
  const lines = readFileSync(join(root, 'scripts', 'portable', script), 'utf8').split('\n')
  const start = lines.findIndex((line) => line.includes(marker))
  assert.notEqual(start, -1, `${script} 里找不到拉起 host 的那一行`)
  if (!script.endsWith('.sh')) {
    const line = lines[start]
    assert.ok(line !== undefined)
    return line
  }
  const block = []
  for (let index = start; index < lines.length; index += 1) {
    const line = lines[index]
    assert.ok(line !== undefined)
    block.push(line)
    if (!line.trimEnd().endsWith('\\')) break
  }
  return block.join('\n')
}

for (const [script, marker] of [
  ['start.sh', 'mini_harness.cli.main host'],
  ['start.cmd', "'mini_harness.cli.main','host'"],
]) {
  test(`${script} 拉起 host 时下发完全访问与自动审批许可`, () => {
    const command = hostCommand(script, marker)
    for (const flag of ['--allow-danger-full-access', '--allow-auto-approval']) {
      assert.ok(command.includes(flag), `${script} 的 host 命令缺少 ${flag}`)
    }
  })

  test(`${script} 仍只绑定 loopback`, () => {
    const text = readFileSync(join(root, 'scripts', 'portable', script), 'utf8')
    assert.match(text, /BIND_HOST=127\.0\.0\.1/)
  })
}
