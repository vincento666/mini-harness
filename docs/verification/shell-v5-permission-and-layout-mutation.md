# shell-v5-permission-and-layout：变异一轮

- 日期：2026-12-15
- 方式：每个变异只改一处实现，改变**可观察行为**；跑该行为对应的判据；随后 `git checkout -- <file>` 还原并确认回到基线（还原前 `git status --short` 只有预期的未跟踪文件）。

| # | 变异（改法） | 判据 | 结果 |
|---|---|---|---|
| M1 | `turn/start` 的 `sandbox` / `approval` 写成固定 `workspace-write` / `ask`，不取该轮 `env.settings` | `tests/test_turn_loop.py` | KILLED（1 failed / 45 passed） |
| M2 | 端点跳过 `danger-full-access` 的启动开关检查（`if False and ...`） | `test_an_unavailable_axis_is_permission_unavailable` | KILLED（1 failed） |
| M3 | 轮边界不装 `pending_permission`（`if False and permission is not None`） | `test_the_next_turn_uses_the_new_axes` + `test_switching_to_read_only_denies_a_write` | KILLED（2 failed） |
| M4 | resume 不取最后一条带 `approval` 的 `turn/start`（`if False and last_turn is not None`） | `test_resume_restores_the_last_turn_permission` | KILLED（1 failed） |
| M5 | `currentPermission` 改成从头扫、取**第一条** `turn/start` | `shell/tests/core/permission.test.ts` | KILLED |
| M6 | composer 的「待生效」判据把「已受理」当成「已生效」（`&&` → `\|\|`） | `shell/tests/components/ComposerPermission.test.tsx` | KILLED |
| M7 | `modeOf` 把 `danger-full-access + auto` 反查成 `standard` | `shell/tests/core/permission.test.ts` | KILLED |

结论：7/7 被杀死，无存活变异；还原后回到基线（`git status --short` 只剩既有的两个未跟踪评审文件与本次新增的验证文档）。
