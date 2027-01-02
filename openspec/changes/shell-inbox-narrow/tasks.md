# shell-inbox-narrow：tasks

> **状态（2026-12-30）**：人审已裁方案 A；proposal / design / specs / 验证契约已落盘，实现在同一分支 `change/shell-inbox-narrow`（基线 `origin/main@17a81158`）。第 1–3 节已实现并跑到；第 4 节收尾未做（本地演示服务已停 / 未归档）。
> 每个任务是一个 red → green 单切片，括号里是它测的 seam；不新增 seam（落既有壳 store / 壳组件 / E2E 三处）。

## 0. 开工前置

- [x] 0.1 人审已裁方案 A（2026-12-30 18:05 拍板、23:10 复核保持）：壳收件箱只删待确认子区及其数据链路，保留待排期区与收件箱入口；不新建 proposals 线；undo 栈本轮不动
- [x] 0.2 分支与写域确认：`change/shell-inbox-narrow` 基于 `origin/main@17a81158`（不基于 `change/workbench-migration-s2c`）；代码写域只含 `shell/src/runtime/schedule.ts`、`shell/src/stores/schedule.ts`、`shell/src/components/schedule/Inbox.tsx`、`shell/tests/schedule-views.test.tsx`、`shell/e2e/schedule-fusion.spec.ts`；文档产物另含 `openspec/changes/shell-inbox-narrow/**` 与 `docs/verification/shell-inbox-narrow-*.md`（4.1 / 4.3 落地后还有 `-real-endpoint.md`、`-mutation.md`，以及 4.4 的 `docs/lessons.md` 收件箱条目）
- [x] 0.3 边界对齐：宿主侧 proposals（`src/mini_harness/tools/schedule_tools.py:82,153-154`）本轮不动、记待办；壳 undo 栈不动（等 A-2 / A-6 与 P2）；`ScheduleProposal` / `ScheduleProposalOperation` / `ScheduleChanged.proposal` 不删、记待办

## 1. 待确认区数据链路（seam：壳 store）

- [x] 1.1 red：加判据——打开收件箱后 `calls` 里没有任何 URL 含 `/api/schedule/proposals`，且 `useScheduleStore.getState()` 上 `pendingProposals` / `loadPending` / `decide` 均为 `undefined`（红证：现状渲染出 `pending-approve-O1`）；green：删 `runtime/schedule.ts` 的 `fetchPendingProposals` / `decideProposal`，删 store 的 `pendingProposals` / `loadPending` / `decide` 与 `toggleInbox` 里的 `loadPending` 触发，清掉随之无用的 import，并同步删 `tests/schedule-views.test.tsx` 复位里的 `pendingProposals: []` 与 proposal fixture / 三条 fetch 桩
- [x] 1.2 red：加判据——`applyChanged({entity:"proposal", epoch:"e1", revision:6})` 后 `revision === 6`、`items` 与事件前逐项相同、无 `GET /schedule/state`（红证：现状 `pendingProposals` 被写入）；`revision` 跳号仍触发 `loadState`；green：删 `entity === "proposal"` 分支

## 2. 待确认区 UI（seam：壳组件）

- [x] 2.1 red：加判据——打开收件箱后 `schedule-inbox-pop` 与 `inbox-item-T3` 在，`pending-*` 锚点与「待确认」文案计数为 0；green：删 `Inbox.tsx` 的 `pendingProposals` / `decide` 取用、`pending` 派生与待确认块（保留待排期区与关闭按钮）
- [x] 2.2 回归（不是 red→green 切片）：待排期区「排今天 / 排明天」写入 `plainDate` 仍成立；`inspector-to-inbox`「回收收件箱」仍清空 `plainDate` 并让条目出现在收件箱；`schedule-undo` 仍发逆写 `PUT`（undo 栈未动）

## 3. e2e 同步（seam：E2E）

- [x] 3.1 删 `e2e/schedule-fusion.spec.ts` 里依赖 202 pending 与 `/operations/{id}/approve|reject` HTTP 契约的用例与随之无用的 `PendingCreate`；改写为「收件箱只有待排期区」用例（打开收件箱 → `inbox-item-U1` 可见 → 无 `pending-*` 锚点与「待确认」文案 → 无 `/api/schedule/proposals` 请求）。**本机未跑**（本地演示服务已停），只过 `tsc`
- [x] 3.2 门禁（不是 red→green 切片）：`cd shell && npx tsc --noEmit` 全绿（`include` 覆盖 `src` / `tests` / `e2e`，`noUnusedLocals` 会抓孤儿 import 与声明）

## 4. 收尾

- [ ] 4.1 真实端点验收（记录 `docs/verification/shell-inbox-narrow-real-endpoint.md`；本地演示服务 19460–19463 已停，本轮未跑）
- [ ] 4.2 UAT 验收（独立代理跑与独立判决，非实现者；场次手册 `docs/verification/shell-inbox-narrow-uat.md`；本轮未跑）
- [ ] 4.3 变异测试一轮（记录 `docs/verification/shell-inbox-narrow-mutation.md`；种子见验证契约「坏法清单」1–5）
- [ ] 4.4 Learning Gate：可复用教训写进 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`
- [ ] 4.5 归档时 sync delta 进主规格 `openspec/specs/schedule-inbox/spec.md`，重跑 `openspec validate --all --strict`，不手改主规格假绿
