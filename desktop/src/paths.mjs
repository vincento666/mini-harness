/** 路径解析：开发期用仓库里的产物，安装包里用 extraResources。 */

import { existsSync } from 'node:fs'
import { join } from 'node:path'

/**
 * 运行时：安装包里是嵌入式 Python（`resources/runtime/python/python.exe`），
 * 通过 `-m mini_harness.cli.main` 启动；开发期用 `MINIHNS_RUNTIME` + 可选 `MINIHNS_RUNTIME_ARGS` 覆盖。
 */
export function resolveRuntime({
  resourcesPath,
  env = process.env,
  platform = process.platform,
  joinPath = join,
  existsImpl = existsSync,
}) {
  if (typeof env.MINIHNS_RUNTIME === 'string' && env.MINIHNS_RUNTIME !== '') {
    return {
      command: env.MINIHNS_RUNTIME,
      prefixArgs: env.MINIHNS_RUNTIME_ARGS === undefined ? [] : env.MINIHNS_RUNTIME_ARGS.split(' '),
    }
  }
  const command = joinPath(resourcesPath, 'runtime', 'python', platform === 'win32' ? 'python.exe' : 'python3')
  if (!existsImpl(command)) {
    throw new Error(`找不到运行时：${command}（开发期用 MINIHNS_RUNTIME 指向本机 python）`)
  }
  return { command, prefixArgs: ['-m', 'mini_harness.cli.main'] }
}

/** 静态 UI 目录：安装包用 `resources/ui`，开发期回落到 `shell/dist`。 */
export function resolveUiDir({ resourcesPath, repoRoot, existsImpl = existsSync }) {
  const packaged = join(resourcesPath, 'ui')
  if (existsImpl(join(packaged, 'index.html'))) return packaged
  const development = join(repoRoot, 'shell', 'dist')
  if (existsImpl(join(development, 'index.html'))) return development
  throw new Error(`找不到 UI 产物：${packaged} 与 ${development} 都没有 index.html`)
}

/** 工作区与会话目录都放在 userData 下，安装目录保持只读。 */
export function userDataDirs(userData) {
  return {
    workspace: join(userData, 'workspace'),
    sessionDir: join(userData, 'sessions'),
  }
}
