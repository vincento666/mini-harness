# shell-inbox-narrow：proposal

> 基线 `origin/main@17a81158`（**不**基于 `change/workbench-migration-s2c`：S2c 只改 `shell/src/schedule/core/**` 与迁移规划文档，与本 change 写域不重叠）。
> 人审已裁范围（2026-12-30 18:05 拍板、23:10 复核保持）：**方案 A**——壳收件箱整块去掉「待确认区」（AI 提案的批准/拒绝），保留「待排期区」与收件箱入口；不新建 proposals 线；undo 栈本轮不动（等服务端 undo 落地）。

## 术语

- **待排期区**：收件箱里「`plainDate` 为空且非里程碑」的条目列表，含「排今天 / 排明天」两个写入动作（measured：`shell/src/components/schedule/Inbox.tsx:5,10-18`）。
- **待确认区**：收件箱里由 AI 提案（proposal）派生的 pending 操作列表，含「批准 / 拒绝」两个动作（measured：`Inbox.tsx:19-22`）。
- **proposals 链路**：壳侧 `fetchPendingProposals` / `decideProposal` 两个 HTTP 调用（`shell/src/runtime/schedule.ts:53-63`）、store 的 `pendingProposals` / `loadPending` / `decide` 与 `entity === "proposal"` 的 SSE 分支（`shell/src/stores/schedule.ts:9,12,13,25,36-38,64,94-99,116`）。

## Why

1. **契约面不暴露 proposals**：11 契约 §2 表末「不启用」行写明 proposals 列表 / approve / reject / `X-Schedule-Actor: ai` / AI delete 409 都不进契约面，走 human 语义直接写（measured：`docs/agent-team/11-schedule-adapter-contract-2026-12-30.md` §2）。
2. **保留旧调用会 404**：ADR-0082 §2 第 4 条（壳端连带改动）写明——「若保留旧调用，未暴露的 `/schedule/proposals*` 会 404」（measured：`docs/adr/0082-schedule-adapter-node-process-with-vendored-core.md` §2 第 4 条）。
3. **人审已裁方案 A**：11 §7「壳连带改动（方案 A）」与 ADR-0082 §2.4 / §8——壳只删待确认子区及其数据链路，保留待排期区与收件箱入口；收件箱条目改由人在 workbench 自带 inbox 挑选（11 §8「收件箱条目由人在哪里挑选」已裁）。

## What Changes

1. **删壳侧 proposals 调用**：`shell/src/runtime/schedule.ts` 删 `fetchPendingProposals` 与 `decideProposal` 两个函数。
2. **删 store 的待确认状态与动作**：`shell/src/stores/schedule.ts` 删 `pendingProposals` 字段、`loadPending`、`decide` 与 `entity === "proposal"` 的 SSE 分支；`toggleInbox` 只开关收件箱，不再触发拉取。
3. **删收件箱「待确认」子区**：`shell/src/components/schedule/Inbox.tsx` 删待确认块与 `pendingProposals` / `decide` 取用点；待排期区、关闭按钮与 `schedule-inbox-pop` 锚点不变。
4. **测试同步**：`shell/tests/schedule-views.test.tsx` 删 proposal fixture / 桩 / 待确认断言，并加「不出现待确认区、不发 proposals 请求、proposal SSE 只推进 revision」的判据；`shell/e2e/schedule-fusion.spec.ts` 删依赖 202 pending 与 `/operations/{id}/approve|reject` HTTP 契约的用例（冻结源 `690eed0` 没有这两个契约），改写为「收件箱只有待排期区」的用例。

## Capabilities

### New Capabilities

- `schedule-inbox`：壳日程收件箱的可见面与数据链路边界——只有待排期区，MUST NOT 有待确认区与 proposals 批准/拒绝入口。

### Modified Capabilities

（无。实测 `grep -rl "schedule\|日程" openspec/specs/` 为空：`openspec/specs/` 里没有覆盖壳日程收件箱的既有 Requirement，故走新 capability delta。）

## 明确不做

- **不改宿主侧（Python）proposals 相关代码**：`src/mini_harness/tools/schedule_tools.py:82,153-154` 的 `includePending` 与 `GET /api/proposals` 保持原样。本轮删的是**壳侧**对 workbench `/api/proposals` 的 HTTP 调用方，与宿主工具无关；宿主 `includePending=true` 待适配层按 11 §2「不启用」落地后会 404，需由宿主侧 change 处理，记为待办，不自行扩大范围。
- **不动壳 undo 栈**（`stores/schedule.ts` 的 `undoStack` / `undo`）：改服务端要等 A-2 / A-6 与补丁 P2 落地（11 §8「壳 change 归属」已裁：先做收件箱收窄）。
- 不新建 proposals 线、不做 B/C 方案、不恢复待确认区；不做 A-8 会话内确认卡片（归后续 change）。
- 不改 mini 审批门与审批内容对齐（A-7 已采纳，补法归属由实现 change 决定，本 change 不改不验）。
- 不删 `runtime/schedule.ts` 的 `ScheduleProposal` / `ScheduleProposalOperation` 类型与 `ScheduleChanged.proposal` 字段（不在已裁范围；删函数后它们无调用方，记为待办）。
- 不改 `shell/src/components/schedule/ScheduleMain.tsx:10` 的「待确认日程」上下文文案（不是收件箱待确认区）。
- 不改 `docs/agent-team/08-schedule-fusion-contract.md`（主目录只读）：08 §3 proposals 路由、§5「待确认 proposal」与 §7 SHELL-2 仍写着壳收件箱待确认区的批准/拒绝，已被 11 §2「不启用」行 / §7 方案 A 与 ADR-0082 §2 第 4 条取代（11 §7 亦写「S4 的 proposals 相关项取消」）；取代关系记在验证契约，不改 08 文档。
- 不 push、不建 PR、不合主目录、不动主目录与其它工作树。

## DSH 对齐

- **无 DSH 对应物**（inferred）：DSH 没有日程收件箱与提案批准面。本 change 是 mini 壳自有 UI 的删除，不新增错误码、不改失败口径。

## 可执行验收

| # | 判据 | 怎么跑 |
| --- | --- | --- |
| A1 | 打开收件箱：只有待排期条目与「排今天 / 排明天」，没有「待确认」块与 `pending-*` 锚点 | `cd shell && npx vitest run tests/schedule-views.test.tsx` |
| A2 | 打开收件箱与运行期间，壳不请求 `/api/schedule/proposals*` | 同上（fetch 桩记录全部 URL） |
| A3 | `entity === "proposal"` 的 `schedule/changed` 事件只推进 `revision`，不改 `items` | 同上（store 判据） |
| A4 | 壳 typecheck 全绿（`noUnusedLocals` 下无孤儿 import / 声明） | `cd shell && npx tsc --noEmit` |

## 影响面

- 壳：`shell/src/runtime/schedule.ts`、`shell/src/stores/schedule.ts`、`shell/src/components/schedule/Inbox.tsx`、`shell/tests/schedule-views.test.tsx`、`shell/e2e/schedule-fusion.spec.ts`。
- 宿主 / 内核 / 协议 / `schedule-workbench`：零改动。
