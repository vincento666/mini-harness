# 任务：release-signing

> 测试写在桌面层既有 seam（`desktop/test/*.test.mjs`，`node --test`，与 `app-auto-update` 同口径）；
> `src/mini_harness` 零改动。

- [x] 1.1 `desktop/scripts/signpath-sign.cjs`：缺凭据返回 false 并打印「未签名」；齐全时生成 PowerShell、调 `Submit-SigningRequest`、覆盖原文件；无产物即抛错；脚本不含 token。先红 → 转绿（`desktop/test/signpath-sign.test.mjs`）
- [x] 1.2 `desktop/electron-builder.config.cjs`：`SIGNPATH_ENABLED=true` 且凭据齐全才挂 `win.signtoolOptions.sign` 与 `['sha256']`、产物名去 `-unsigned`；nightly / 仅 PFX 不挂钩子。先红 → 转绿
- [x] 2.1 `.github/workflows/desktop-package.yml`：`IS_RC` / `SIGNPATH_ENABLED` 分流（nightly 不签）；Windows 腿装模块、透传五个 `SIGNPATH_*`；未签名时按通道输出注解
- [x] 2.2 同文件：签名校验覆盖 setup / portable / win-unpacked exe，非 `Valid` 即红；`package` 超时 150 分钟以容纳人工审批
- [x] 3.1 同文件：publish 生成 `checksums.txt` 并自检；有 `LINUX_GPG_PRIVATE_KEY` 时生成 `checksums.txt.asc` 并 `gpg --verify`；缺失时 `LINUX_SIGNING 未签名`
- [x] 3.2 `scripts/release-notes.mjs`：Verification 段保留 `WINDOWS_SIGNING` / `LINUX_SIGNING` 注解
- [x] 4.1 `docs/release/signing.md`（通道、申请、secret、审批与 Foundation、校验、GPG 范围、macOS 下一轮）、`known-issues.md`、`docs/verification/release-signing-uat.md`

## 收尾（change 末尾固定）

- [ ] 5.1 真实端点验收：SignPath 与 GPG 各跑一次真实签名并核对 `latest.yml` 的 sha512 与最终字节；**无 secrets，标「未验证」**，步骤见 `docs/release/signing.md`
- [ ] 5.2 UAT 验收：独立代理跑与独立判决（`docs/verification/release-signing-uat.md`）；U3/U5 需要组织侧凭据，先问人「继续代跑还是人来跑」
- [ ] 5.3 变异：nightly 也签、去掉 `-unsigned`、缺凭据静默、签名失败降级、`checksums.txt` 漏包、GPG 签错对象
- [ ] 5.4 Learning Gate：可复用教训进 `docs/lessons.md` 收件箱，没有则 `NO-PROMOTION`
