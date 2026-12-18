// Windows 签名链路的桌面层单测（与 app-auto-update 同口径：`node --test`，不依赖 electron）。
import assert from 'node:assert/strict'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { test } from 'node:test'

const require = createRequire(import.meta.url)

const COMPLETE = {
  SIGNPATH_ORGANIZATION_ID: 'org',
  SIGNPATH_PROJECT_SLUG: 'mini-harness',
  SIGNPATH_SIGNING_POLICY_SLUG: 'release-signing',
  SIGNPATH_API_TOKEN: 'token-value',
}

test('凭据不全时明确跳过并打印「未签名」，不调用签名器', async () => {
  const { createSigner } = require('../scripts/signpath-sign.cjs')
  const calls = []
  const lines = []
  const sign = createSigner({ env: { SIGNPATH_API_TOKEN: 'x' }, run: (script) => calls.push(script), log: (line) => lines.push(line) })
  const signed = await sign({ path: '/tmp/mini-harness-setup.exe' })
  assert.equal(signed, false)
  assert.equal(calls.length, 0)
  assert.match(lines.join('\n'), /未签名/)
  assert.match(lines.join('\n'), /SIGNPATH_ORGANIZATION_ID/)
})

test('凭据齐全时逐文件提交 SignPath，并用签名产物覆盖原文件', async () => {
  const { createSigner } = require('../scripts/signpath-sign.cjs')
  const dir = mkdtempSync(join(tmpdir(), 'signpath-'))
  const file = join(dir, 'mini-harness-setup.exe')
  writeFileSync(file, 'unsigned-bytes')
  const scripts = []
  const lines = []
  const sign = createSigner({
    env: COMPLETE,
    run: (script) => {
      scripts.push(script)
      writeFileSync(`${file}.signed`, 'signed-bytes')
    },
    log: (line) => lines.push(line),
  })
  try {
    assert.equal(await sign({ path: file }), true)
    assert.equal(readFileSync(file, 'utf8'), 'signed-bytes')
    assert.equal(scripts.length, 1)
    assert.match(scripts[0], /Submit-SigningRequest/)
    assert.match(scripts[0], /InputArtifactPath/)
    assert.doesNotMatch(scripts[0], /token-value/)
    assert.match(lines.join('\n'), /已签名（SignPath）/)
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})

test('SignPath 没有返回签名产物时构建必须红，不静默通过', async () => {
  const { createSigner } = require('../scripts/signpath-sign.cjs')
  const sign = createSigner({ env: COMPLETE, run: () => {}, log: () => {} })
  await assert.rejects(() => sign({ path: '/tmp/does-not-exist.exe' }), /没有返回签名产物/)
})

test('未配置 SignPath 时产物名带 -unsigned，配置后不带且挂上 sha256 单哈希的签名钩子', () => {
  const configPath = require.resolve('../electron-builder.config.cjs')
  const load = (env) => {
    const saved = { ...process.env }
    for (const name of [...Object.keys(COMPLETE), 'WIN_CSC_LINK', 'WIN_CSC_KEY_PASSWORD', 'CSC_LINK', 'CSC_KEY_PASSWORD']) {
      delete process.env[name]
    }
    Object.assign(process.env, env)
    delete require.cache[configPath]
    try {
      return require(configPath)
    } finally {
      process.env = saved
      delete require.cache[configPath]
    }
  }

  const unsigned = load({})
  assert.match(unsigned.win.artifactName, /-unsigned/)
  assert.equal(unsigned.win.signtoolOptions, undefined)

  const signpath = load(COMPLETE)
  assert.doesNotMatch(signpath.win.artifactName, /-unsigned/)
  assert.equal(signpath.win.signtoolOptions.sign, './scripts/signpath-sign.cjs')
  assert.deepEqual(signpath.win.signtoolOptions.signingHashAlgorithms, ['sha256'])

  // 只配 PFX 时不能挂 SignPath 钩子，否则会盖掉 electron-builder 自己的 signtool 路径。
  const pfx = load({ WIN_CSC_LINK: 'cert.pfx', WIN_CSC_KEY_PASSWORD: 'pw' })
  assert.doesNotMatch(pfx.win.artifactName, /-unsigned/)
  assert.equal(pfx.win.signtoolOptions, undefined)
})
