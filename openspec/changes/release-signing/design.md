# 设计：release-signing

## 1. 边界

| 模块 | 职责 |
|---|---|
| `desktop/scripts/signpath-sign.cjs` | 自定义签名函数：读 `SIGNPATH_*`、生成 PowerShell、提交签名请求、覆盖原文件 |
| `desktop/electron-builder.config.cjs` | 只在 `SIGNPATH_ENABLED=true` 时挂钩子与 `['sha256']`；否则保留 `-unsigned` |
| `.github/workflows/desktop-package.yml` | 通道分流（`IS_RC`）、模块安装、secret 透传、签名校验、`checksums.txt` + GPG |
| `scripts/release-notes.mjs` | 让 `WINDOWS_SIGNING` / `LINUX_SIGNING` 注解进发布说明 |

## 2. 字节时序

`electron-builder --win nsis portable`：`signApp`（exe）→ 卸载器 → `makensis` → `signIf(installer)` →
`createBlockmap`；随后 `build-feed.mjs` 按最终字节写 `latest.yml`。依据是 app-builder-lib 26.17.0
`out/targets/nsis/NsisTarget.js`：`signIf` 与 `createBlockmap` 在同一回调里先后执行。钩子在 `signIf` 内
替换字节，所以块索引与 feed 摘要都基于签名后的安装器。

## 3. 失败语义

| 情况 | 行为 |
|---|---|
| nightly / 非 RC | 不装模块、不挂钩子，打印 `nightly 未签名`，产物 `-unsigned`，退出码 0 |
| RC 但凭据不全 | 打印 `RC 未签名`，产物 `-unsigned`，退出码 0 |
| 模块缺失 / 请求失败 / 无产物 / 审批超时 | 抛错，打包步骤红 |
| 签名状态非 `Valid` | PowerShell 抛错，另有独立校验步骤再断言一次 |
| 无 `LINUX_GPG_PRIVATE_KEY` | 只出 `checksums.txt`，打印 `LINUX_SIGNING 未签名`，继续发布 |
| GPG 导入/签名/自检失败 | 步骤红，publish 不建 release |

审批是预期阻塞：每个请求都要 Approvers 在 SignPath 界面批准，一次 RC 会按 PE 文件数提交多次。

## 4. 被否掉的替代：先打包再签名

SignPath 的 GitHub Action 以 workflow artifact 为单位签名，天然后置。若用它签安装器，必须重算
`.blockmap`（Rabin + gzip protobuf，只能依赖 app-builder-lib 内部模块）与 `latest.yml`，且安装器内部的
应用 exe/卸载器仍无法补签，故不采用。若 SignPath 策略只允许 connector 流程，应在 SignPath 侧把本
workflow 的 REST 提交纳入 `release-signing` 策略，而不是反向改签名顺序。

## 5. 测试策略

`desktop/test/signpath-sign.test.mjs`（`node --test`，与 `app-auto-update` 同口径）注入假 `run`：缺凭据 →
未签名且不执行；齐全 → 覆盖原文件且脚本不含 token；无产物 → 抛错；配置按 nightly / RC / 仅 PFX 分流。
workflow 用 actionlint 静态校验；真实签名链路需凭据，本轮标「未验证」。GPG 只做下载后人工校验：
AppImage 的 blockmap 内嵌，`electron-updater` 只认 feed 的 `sha512`。变异种子：nightly 也签、去掉
`-unsigned`、缺凭据静默、签名失败降级、`checksums.txt` 漏包、GPG 签错对象。
