# full-access-capability：变异测试一轮

**日期**：2026-12-18。方法：逐条改坏实现 → 跑对应判据 → 记录哪些测试变红 → 用 `/tmp` 备份原样还原，再确认 `git diff` 回到本次改动基线。

| # | 变异 | 改法 | 变红的判据 | 结论 |
|---|---|---|---|---|
| M1 | 便携包不下发许可 | 从 `scripts/portable/start.sh` 与 `start.cmd` 的 host 命令删掉 `--allow-danger-full-access` / `--allow-auto-approval` | `desktop/test/portable-permissions.test.mjs` 两条全红（2 failed） | 杀死 |
| M2 | 不可用原因漏报 auto | 删掉 `fullAccessUnavailableReason` 里 `allow_auto_approval` 缺失时 push 的那行 | `shell/tests/core/workspaces.test.ts`「未双开时回落」与 `shell/tests/components/ComposerPermission.test.tsx`「点名缺的启动开关」红（2 failed） | 杀死 |
| M3 | 壳不再拦截未开放的完全访问 | `Composer.tsx` 里把 `blocked` 恒置 `false` | `ComposerPermission.test.tsx`「未双开时禁用」红（1 failed） | 杀死 |

**还原确认**：三次变异后 `git diff --stat` 与变异前一致（6 个已跟踪文件、50 insertions / 22 deletions），工作区只余本 change 的预期改动。三个变异都改变可观察行为（能力位、文案、可选态），不是 dud mutant。
