# 设计：release-signing

## 1. 边界与模块

| 模块 | 职责 | 依赖 |
|---|---|---|
| `desktop/scripts/signpath-sign.cjs` | electron-builder 的自定义 Windows 签名函数：读 `SIGNPATH_*`、生成 PowerShell 脚本、提交签名请求、用签名产物覆盖原文件 | Node 标准库 + `pwsh` + SignPath PowerShell 模块 |
| `desktop/electron-builder.config.cjs` | 凭据齐全时挂 `win.signtoolOptions.sign` 与单哈希；缺凭据时保留 `-unsigned` 与「未签名」日志 | 上面的钩子 |
| `.github/workflows/desktop-package.yml` | 装模块、透传 secret、签名校验门禁、`checksums.txt` 与 GPG 分离签名 | SignPath / gnupg |
| `scripts/release-notes.mjs` | 把 `WINDOWS_SIGNING` / `LINUX_SIGNING` 注解保留到发布说明的 Verification 段 | 无 |

签名只在 Windows 腿发生；Linux/macOS 腿不读 `SIGNPATH_*`，也不安装 PowerShell 模块。

## 2. 接入点与字节时序

```
electron-builder --win nsis portable
  └─ signApp            → exe（appOutDir）
  └─ computeScriptAndSignUninstaller → 卸载器 exe
  └─ makensis 产出 installer
  └─ signIf(installer)  ← 本钩子在这里把字节定稿
  └─ createBlockmap(installer)
node scripts/build-feed.mjs → latest.yml 的 sha512 / size
```

依据是 app-builder-lib 26.17.0 `out/targets/nsis/NsisTarget.js`：`signIf` 与 `createBlockmap` 在同一
`buildQueueManager` 回调里先后执行，`signIf` 在前。只要钩子在 `signIf` 内把文件替换成签名后的字节，
后续块索引与 feed 摘要都基于最终字节；`build-feed.mjs` 本来就在整个打包之后运行。

## 3. 失败语义

| 情况 | 行为 |
|---|---|
| 四件 `SIGNPATH_*` 缺任一项 | 不挂钩子；钩子内也会再判一次并打印 `WINDOWS_SIGNING 未签名`；产物名 `-unsigned`；退出码 0 |
| 凭据齐全但模块缺失 / 请求失败 / 无签名产物 | 抛错，`signIf` 的 promise 拒绝，打包步骤红 |
| 签名产物 `Get-AuthenticodeSignature` 非 `Valid` | PowerShell 内抛错；另有独立的 `校验 Windows 签名` 步骤再断言一次 |
| `LINUX_GPG_PRIVATE_KEY` 缺失 | 只生成 `checksums.txt`，打印 `LINUX_SIGNING 未签名`，继续发布 |
| GPG 导入/签名/自检失败 | 步骤红，publish 不建 release |

## 4. 被否掉的替代：先打包再签名

SignPath 的 GitHub Action 以「GitHub workflow artifact」为单位签名，天然是后置的。若用它签安装器，
必须同时重算 `.blockmap` 与 `latest.yml`：blockmap 是 Rabin 分块 + gzip protobuf，重算要依赖
`app-builder-lib` 的内部模块（非公开 API），且卸载器与应用 exe 仍在安装器内部、无法再签。故不采用。
若 SignPath 侧策略只允许 connector 流程，需要在 SignPath 组织侧把本 workflow 的 REST 提交纳入
`release-signing` 策略，而不是改成本方案的反向顺序。

## 5. 测试策略

- 钩子与配置是纯 Node 逻辑：`desktop/test/signpath-sign.test.mjs`（`node --test`，与
  `app-auto-update` 同口径）注入假的 `run`，覆盖「缺凭据 → 未签名 + 不执行」「齐全 → 覆盖原文件 +
  脚本不含 token」「无签名产物 → 抛错」，以及配置对象上的钩子/产物名分支。
- workflow 用 actionlint 做静态校验，checkout 与 secret 名逐条人工比对。
- 真实签名链路需 SignPath 与 GPG 凭据；本轮标「未验证」，验证步骤写在 `docs/release/signing.md`。
- 变异种子：去掉 `-unsigned`、缺凭据静默通过、签名失败降级、`checksums.txt` 漏掉某端安装包、
  GPG 签的不是 `checksums.txt`。
