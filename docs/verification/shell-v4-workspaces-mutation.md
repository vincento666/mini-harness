# shell-v4-workspaces：变异测试一轮

基线：`change/shell-v4-workspaces` tip（四项门禁与 48 条 E2E 全绿）。
每个变异都改变可观察行为；跑完立即 `git checkout --` 还原，`git status` 确认只剩本 change 未提交改动之外的既有未跟踪文件。

| # | 变异 | 改法 | 变红的测试 |
|---|---|---|---|
| M1 | `normalizePath` 不 trim | `const trimmed = raw.trim()` → `const trimmed = raw` | `tests/core/workspaces.test.ts` › normalizePath › 去掉首尾空白与尾斜杠 |
| M2 | 同路径更新换 id | `upsertWorkspace` 合并分支 `id: existing.id` → `id: next.id` | tests/core/workspaces.test.ts › upsertWorkspace › 同路径保留 id 与 createdAt，标题更新 |
| M3 | 「未分组」也带 `workspace` 键 | `if (workspace !== null) body.workspace = workspace.path` → `body.workspace = workspace?.path ?? ""` | tests/core/workspaces.test.ts › planSessionBody › 目标为 null 时不出现 workspace 键；tests/stores/workspaces.test.ts › createSessionInWorkspace › 目标为 null 时请求体没有 workspace 键 |
| M4 | `groupSessions` 不过滤子会话 | 删除 `if (session.depth > 0) continue` | tests/core/workspaces.test.ts › groupSessions › 过滤子会话，组内按 created_at 倒序 |
| M5 | 完全访问不回落 | `fallbackReason` 恒为 `null` | tests/core/workspaces.test.ts › planSessionBody › 完全访问在 capabilities 未双开时回落标准并给原因 / capabilities 为 null 时同样回落；tests/components/SessionSidebar.test.tsx › 宿主未允许完全访问时组头出现回落角标 |

结论：**5/5 全杀，0 存活**。M3、M5 各被两条以上测试（core + store / core + 组件）覆盖，说明判据钉在「请求体与组头可观察输出」而不是单一函数返回值。
