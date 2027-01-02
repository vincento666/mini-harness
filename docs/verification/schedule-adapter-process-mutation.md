# 变异测试：schedule-adapter-process

**日期**：2026-12-31（归档期补立于 2027-01-02）。
**范围**：本 change 的实现面 —— `sidecar/schedule-adapter/`（适配进程 + core 可改副本 + 补丁 P1–P2）与 `scripts/check-vendored-core-drift.py`。
**本文件的读数来源**：**转录自 `openspec/changes/schedule-adapter-process/tasks.md` §7.3 的原始记录**。归档期未重跑本轮变异，故不补写逐条改法细节，也不把存活项改判为「杀死」。

## 方法

每个变异只改一处可观察行为，跑本轮契约测试与冻结源基线测试；**每条变异后按 sha256 校验还原**，还原后确认回到基线（129 passed / 1 条钉住失败）。

## 基线读数

`sidecar/schedule-adapter/scripts/gate.sh` 的 vitest 步骤：**128 passed / 1 failed**（失败只许是钉住的那 1 条 `stage-wip-limit.test.ts`「013.2 the delete / undo restore …」——它读冻结源 `web/app/prototype/workspace.tsx`，按 ADR-0082 §4 不在副本范围；`gate.sh` 只放行这一条，其余失败一律红）。

## 结果汇总（转录自 `tasks.md` §7.3）

| 项 | 读数 |
| --- | --- |
| 单点变异总数 | 13 |
| 杀死 | **11** |
| 存活 | **2**（M8、M13） |
| 跳过 | 0 |

## 存活的变异（覆盖缺口）

| # | 变异 | 为什么活 | 处置 |
| --- | --- | --- | --- |
| M8 | SSE 缓冲深度改成非 64 | `src/adapter.ts:51` 的缓冲深度 64 无用例钉住，改成别的值不改变任何可观察行为 | 低优先级覆盖缺口，记在 `tasks.md` §收尾发现 1；本轮归档不改实现 |
| M13 | `PUT items` 剥离 `expectedVersion` 改成透传给 core | 该透传属**当前等价变异**（core 的 `itemBaseSchema` 非 `.strict()`，静默丢弃该字段，行为不变） | 低优先级覆盖缺口，记在 `tasks.md` §收尾发现 2；后续由 `schedule-adapter-cas` change 把 `expectedVersion` 变成有语义的字段（M13 的等价前提随之消失） |

## 过程中发现并修掉的门禁缺陷

- 构建后 `tsc` 产物 `dist/*.test.js` 被 vitest 默认 include 命中，门禁在构建后跑到 258 条并误红 → 提交 `a26240e7` 加 `test.exclude` 修正。

## 局限

- 逐条变异的「改法 / 哪些测试变红」明细**未随实现分支留存**，本文件按 `tasks.md` §7.3 的汇总读数转录；需要逐条明细时只能回到实现分支的对应提交重跑。
- 变异轮次覆盖的是实现面（适配进程 + 副本 + 漂移检查），未覆盖 `src/mini_harness/**`（本 change 明确不改内核）。
