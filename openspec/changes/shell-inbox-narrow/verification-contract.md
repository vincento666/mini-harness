# shell-inbox-narrow：验证契约

**日期**：2026-12-30。人审已裁方案 A（18:05 拍板、23:10 复核保持），本契约是实现与验收的判据页。

## 目标

壳日程收件箱整块去掉「待确认区」（AI 提案的批准/拒绝）与其数据链路；待排期区、收件箱入口、「回收收件箱」与壳 undo 栈保持不变。

## 可观察行为

1. 收件箱只渲染待排期区（壳组件 / vitest）
2. 壳不再请求 proposals 端点，store 不再持有待确认状态与动作（壳 store / vitest）
3. `entity === "proposal"` 的 SSE 事件只推进 `revision`（壳 store / vitest）
4. 收件箱入口与「回收收件箱」保留，undo 栈行为不变（回归）
5. 壳 typecheck 全绿，宿主 / 内核零改动（命令取证）

## 判据（seam 映射）

| 行为 | 判据 | 证据等级 |
| --- | --- | --- |
| 1 | 打开收件箱后：`schedule-inbox-pop` 与 `inbox-item-T3` 在；`pending-approve-*` / `pending-reject-*` / `pending-*` 与「待确认」文案计数为 0；「排今天 / 排明天」仍可点并写入 `plainDate` | 跑到（vitest + jsdom） |
| 2 | 打开收件箱 + 一次状态刷新后：`calls` 里没有任何 URL 含 `/api/schedule/proposals`；`useScheduleStore.getState()` 上 `pendingProposals` / `loadPending` / `decide` 均为 `undefined` | 跑到（vitest + jsdom） |
| 3 | `applyChanged({entity:"proposal", epoch:"e1", revision:6, ...})` 后 `revision === 6`、`items` 与事件前逐项相同、无 `GET /schedule/state`；`revision: 8`（跳号）仍触发 `loadState` | 跑到（vitest + jsdom） |
| 4 | `inspector-to-inbox` 后条目 `plainDate` 清空且收件箱出现该条目；`schedule-undo` 仍发 `PUT` 逆写 | 跑到（vitest + jsdom 回归） |
| 5 | `cd shell && npx tsc --noEmit` 退出码 0；`git diff --name-only origin/main...HEAD -- src/ tests/` 输出为空 | 跑到（命令取证） |

**未达级项（如实记录，不写成已复现）**：e2e（`shell/e2e/schedule-fusion.spec.ts`，`SCHEDULE_FUSION_SUITE=1` 才跑）本轮**未跑**——本地演示服务 19460–19463 已停；真实端点验收与 UAT 同样未跑。e2e 改写后的用例只保证通过 `tsc --noEmit`（`include` 覆盖 `e2e/`）。

## 坏法清单（变异种子）

1. 只删 UI 不删链路：`Inbox.tsx` 不渲染待确认块，但 store 仍在 `toggleInbox` 里调 `loadPending` → 仍打 `/schedule/proposals`（404 静默吞掉，看起来「干净」）。
2. 删了 store 动作但留着孤儿 import / 声明：`noUnusedLocals` 下 `tsc` 红，或 e2e `PendingCreate` 悬空。
3. 顺手把 `entity === "proposal"` 分支改成「整表重载」：proposal 事件触发 `loadState`，行为从「忽略」变成「重载」，与判据 3 冲突。
4. 误删保留面：把 `SchedulePane` 收件箱按钮（`schedule-inbox`）、`Inspector` 的 `inspector-to-inbox` 或待排期区的「排今天 / 排明天」一起删掉。
5. 顺手改 undo 栈或宿主 `schedule_tools.py`（超出已裁范围）。

## 不验什么

- 宿主侧 proposals 端点与工具（`schedule_tools.py` 的 `includePending` / `GET /api/proposals`）：本轮不动，只记待办。
- 壳 undo 栈改服务端（A-2 / A-6 与 P2 落地后再做）。
- A-7 审批内容对齐、A-8 会话内确认卡片：归后续 change。
- `ScheduleProposal` / `ScheduleProposalOperation` / `ScheduleChanged.proposal` 是否清理：不在已裁范围，记待办。
- e2e 真实跑通：本地演示服务（19460–19463）已停，本轮只保证 e2e 文件仍通过 `tsc --noEmit`。

## 已裁（2026-12-30）

- 方案 A：壳只删待确认子区及其数据链路，保留待排期区与收件箱入口（11 §7、ADR-0082 §2 第 4 条 / §8）。
- 壳 change 单独立；undo 改服务端后做（11 §8）。
- 收件箱条目由人在 workbench 自带 inbox 挑选；mini 壳不恢复待确认区（11 §8）。
- 分支基于 `origin/main@17a81158`，不基于 `change/workbench-migration-s2c`。

## 与旧契约的关系

`docs/agent-team/08-schedule-fusion-contract.md`（2026-12-28）§3 proposals 路由、§5「待确认 proposal」与 §7 SHELL-2 仍写着壳收件箱待确认区的批准/拒绝；该要求已被 11 契约 §2「不启用」行、§7 方案 A 与 ADR-0082 §2 第 4 条取代（11 §7 亦写明「S4 的 proposals 相关项取消」）。本 change **不改 08 文档**（主目录只读），只在本文记录取代关系。

## Attention（交付前证据审计）

- 本轮交付的是「实现 + 判据绿」：判据 1–5 均为**跑到**（`cd shell && npx vitest run` 97 文件 / 773 测试全绿、`npx tsc --noEmit` 退出码 0、`git diff --name-only origin/main...HEAD -- src/ tests/` 为空）。
- **未达级**：e2e、真实端点验收、UAT、变异测试一轮、Learning Gate、归档 sync。按 `AGENTS.md` 归档条件，这些未过之前本 change 不得归档、不得合入 `main`。
