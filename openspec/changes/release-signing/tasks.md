# 任务：release-signing

> 测试写在桌面层既有 seam（`desktop/test/*.test.mjs`，`node --test`，与 `app-auto-update` 同口径）；
> `src/mini_harness` 零改动，不新增七缝之外的 harness 测试。

## C1 Windows 打包期签名

- [x] 1.1 `desktop/scripts/signpath-sign.cjs`：凭据缺失返回 false 并打印 `WINDOWS_SIGNING 未签名`；齐全时生成 PowerShell 脚本、调 `Submit-SigningRequest`、覆盖原文件；无签名产物即抛错；脚本内不含 token。先红（模块不存在）→ 转绿（`desktop/test/signpath-sign.test.mjs`）
- [x] 1.2 `desktop/electron-builder.config.cjs`：`signpathSigned` 时挂 `win.signtoolOptions.sign` 与 `['sha256']`、产物名去 `-unsigned`；只配 PFX 时不挂钩子；无凭据打印未签名。先红 → 转绿

## C2 workflow 与门禁

- [x] 2.1 `.github/workflows/desktop-package.yml`：`HAS_SIGNPATH` 归一、Windows 腿装 SignPath 模块、两次 electron-builder 透传五个 `SIGNPATH_*`；无凭据时输出「未签名」注解
- [x] 2.2 同文件：`校验 Windows 签名（SignPath 或 PFX）` 覆盖 setup / portable / win-unpacked exe，非 `Valid` 即红

## C3 Linux 校验和与 GPG

- [x] 3.1 `.github/workflows/desktop-package.yml`：publish 生成 `checksums.txt`（所有安装包）并自检；有 `LINUX_GPG_PRIVATE_KEY` 时生成 `checksums.txt.asc`、`gpg --verify` 自检；缺失时 `LINUX_SIGNING 未签名`
- [x] 3.2 `scripts/release-notes.mjs`：Verification 段保留 `WINDOWS_SIGNING` / `LINUX_SIGNING` 注解

## C4 文档

- [x] 4.1 `docs/release/signing.md`（申请流程、secret 清单、Artifact configuration、校验命令、macOS 现状与下一轮）、`docs/release/known-issues.md`、`docs/verification/release-signing-uat.md`

## 收尾（change 末尾固定）

- [ ] 5.1 真实端点验收：SignPath 与 GPG 各跑一次真实签名并核对 `latest.yml` 的 `sha512` 与最终字节；**当前无 secrets，标「未验证」**，步骤见 `docs/release/signing.md`
- [ ] 5.2 UAT 验收：独立代理跑与独立判决（`docs/verification/release-signing-uat.md`）；U2/U4 需要组织侧凭据，先问人「继续代跑还是人来跑」
- [ ] 5.3 变异测试一轮：`-unsigned` 去掉、缺凭据静默、签名失败降级、`checksums.txt` 漏包、GPG 签错对象
- [ ] 5.4 Learning Gate：可复用教训写进 `docs/lessons.md` 收件箱，没有则 `NO-PROMOTION`
