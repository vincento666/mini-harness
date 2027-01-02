# shell-inbox-narrow：design

> 本 design 只写 seam 边界与测试策略，**不写实现代码**；实现与 proposal 同分支落地（人审已裁方案 A，2026-12-30）。

## 1. 目标与非目标

**目标**：把壳日程收件箱的「待确认区」（AI 提案的批准/拒绝）整块去掉——UI 子区、store 状态与动作、运行时两个 HTTP 调用、`entity === "proposal"` 的 SSE 分支与相关测试；保留待排期区、收件箱入口与「回收收件箱」。

**非目标**：不改宿主侧 proposals 端点与工具（`schedule_tools.py` 的 `includePending` / `GET /api/proposals`）；不动壳 undo 栈；不删 `ScheduleProposal` / `ScheduleProposalOperation` 类型与 `ScheduleChanged.proposal` 字段；不改 mini 审批门；不新建 proposals 线。

## 2. 现状与落点（measured）

| 层 | 现状 | 本 change 动作 |
| --- | --- | --- |
| 运行时 `shell/src/runtime/schedule.ts` | `fetchPendingProposals`（:53-57）、`decideProposal`（:58-63） | 删两个函数；`ScheduleProposal` / `ScheduleProposalOperation`（:10-11）与 `ScheduleChanged.proposal`（:17）保留（不在已裁范围） |
| store `shell/src/stores/schedule.ts` | `pendingProposals`（:9,25）、`loadPending`（:12,36-38）、`toggleInbox` 触发 `loadPending`（:64）、`decide`（:13,94-99）、`entity === "proposal"` 分支（:116） | 全删；`toggleInbox` 退化为纯开关；`undoStack` / `undo`（:70,80-87）不动 |
| 组件 `shell/src/components/schedule/Inbox.tsx` | `pendingProposals` / `decide` 取用（:4）、`pending` 派生（:6）、待确认块（:19-22） | 删取用点、派生与整块；待排期区（:10-18）与关闭按钮（:9）不动 |
| 单测 `shell/tests/schedule-views.test.tsx` | proposal fixture（:10）、三条 fetch 桩（:22-24）、`pendingProposals: []` 复位（:16）、待确认断言（:45-47）、用例名含「待确认批准」（:36） | 删 fixture / 桩 / 断言；加「无待确认区、无 proposals 请求、proposal SSE 只推进 revision」判据 |
| e2e `shell/e2e/schedule-fusion.spec.ts` | 「收件箱待确认：manual_each 下 AI 提案批准/拒绝」（:142-175）与 `PendingCreate`（:17-22） | 删该用例与随之无用的类型；改写为「收件箱只有待排期区」用例（不依赖 202 pending / approve-reject 契约） |

**保留锚点（回归面）**：`SchedulePane.tsx:34` 收件箱按钮（`schedule-inbox`）、`Inspector.tsx:46`「回收收件箱」（`inspector-to-inbox`）、`schedule-inbox-pop` / `schedule-inbox-close` / `inbox-item-*` / `inbox-today-*` / `inbox-tomorrow-*`。

## 3. seam 边界与测试策略

- **seam：壳 store（vitest + jsdom）**——`tests/schedule-views.test.tsx` 用 fetch 桩记录**全部**请求 URL，因此「不请求 proposals」是可判据的事实（`calls.some((c) => c.url.includes("/api/schedule/proposals"))` 为假），不是靠「没渲染出来」推断。store 判据直接读 `useScheduleStore.getState()`：`pendingProposals` / `loadPending` / `decide` 不再存在（`toBeUndefined()`）。
- **seam：壳组件（vitest + jsdom）**——渲染 `SchedulePane` 后打开收件箱，断言 `schedule-inbox-pop` 与 `inbox-item-*` 在、`pending-*` 与「待确认」文案不在。
- **seam：E2E（Playwright，独立套件）**——`e2e/schedule-fusion.spec.ts` 只在 `SCHEDULE_FUSION_SUITE=1` 时跑，需本地演示服务；本轮服务已停，e2e **不作为本轮通过依据**，只保证改动后仍可编译（`tsc --noEmit` 覆盖 `e2e/`）。
- **不新增 seam、不新增测试文件**：全部判据落在既有 `tests/schedule-views.test.tsx` 与既有 e2e 文件内。
- **类型面**：`shell/tsconfig.json` 开 `noUnusedLocals` / `noUnusedParameters` 且 `include` 覆盖 `src` / `tests` / `e2e`，因此删调用后必须清掉随之无用的 import（store 的 `decideProposal` / `fetchPendingProposals` / `type ScheduleProposal`）与声明（e2e 的 `PendingCreate`），否则 `tsc --noEmit` 红。

## 4. 失败路径（都是结果，不是异常）

- 本 change 不新增错误码：删掉的是「发起请求」的能力，不改既有 `ApiError` / `messageOf` 语义。
- 副作用边界：SSE 收到 `entity === "proposal"` 时不再有任何分支处理，`next` 只含 `revision`，`set(next)` 后状态与事件前逐项相同（除 `revision`）；epoch 不一致 / 跳号 / `requiresResync` 仍走既有 `loadState()`。
- 打开收件箱不再有「待确认区可空，不打断主视图」的静默 catch——因为不再发请求，也就没有可失败的调用。

## 5. 已裁（2026-12-30）

| # | 决定 | 依据 |
| --- | --- | --- |
| 方案 A | 壳只删待确认子区及其数据链路，保留待排期区与收件箱入口 | 11 §7、ADR-0082 §2.4 / §8；用户 2026-12-30 18:05 拍板、23:10 复核保持 |
| 壳 change 归属 | 单独立壳 change；先做收件箱收窄，undo 改服务端等 A-2 / A-6 与 P2 落地后再做 | 11 §8「壳 change 归属」已裁 |
| 收件箱条目挑选位置 | 由人在 workbench 自带 inbox 挑选；mini 壳不恢复待确认区 | 11 §8「收件箱条目由人在哪里挑选」已裁 |
| 分支基准 | 基于 `origin/main@17a81158`，不基于 `change/workbench-migration-s2c` | S2c 写域（`shell/src/schedule/core/**`、迁移规划文档）与本 change 不重叠 |

## 6. 遗留待办（不在本 change 修）

1. `runtime/schedule.ts` 仍导出 `ScheduleProposal` / `ScheduleProposalOperation` 与 `ScheduleChanged.proposal`，删函数后壳内无调用方（`ScheduleChanged.proposal` 仍是 SSE 线形状声明）。是否清理待人裁。
2. 宿主 `src/mini_harness/tools/schedule_tools.py:82,153-154` 的 `includePending` / `GET /api/proposals` 仍存在，本轮不动；本轮删的是**壳侧**对 workbench `/api/proposals` 的 HTTP 调用方，与宿主工具无关。待适配层按 11 §2「不启用」落地后，宿主 `includePending=true` 会 404，需由宿主侧 change 处理该参数与错误口径。
3. e2e 改写后的用例未在本机跑过（本地演示服务 19460–19463 已停）。
4. `docs/agent-team/08-schedule-fusion-contract.md`（主目录只读）§3 / §5 / §7 仍写着壳收件箱待确认区的批准/拒绝，与已裁方案 A 冲突；取代关系已记进验证契约，08 文档本身是否同步由人裁。
