# 变异测试（`schedule-adapter-cas` §5.3）

**状态：7 个单点变异全部被杀（7/7 KILLED），基线复核通过数不降（149 passed / 1 条钉住失败）。**

杀灭判据：**除那条 2026-12-31 人审钉住的既知失败外，出现任何新的失败**。
钉住项：`stage-wip-limit.test.ts::013.2 the delete / undo restore sends the recorded stage's limit, and addStage keeps it`
（sidecar 门禁既知钉住项，见 `sidecar/schedule-adapter/scripts/gate.sh`）。

## 1. 跑法（不动分支工作树）

变异在 **工作树的逐字节副本** 上做，跑完即还原：
`/tmp/mh-cas-mut` = `sidecar/schedule-adapter` 的副本（`node_modules` 软链回原处，`dist/` 不带过去）。
每个变异 = 改**一个**锚点 → `npx vitest run --reporter=json` → 记录失败用例 → **把文件内容还原**。
副本与分支工作树分离，所以分支工作树在整轮变异期间**字节未变**（`git status` 只含本 change 自己的改动）。

基线（未变异，副本内）：`149 passed / 1 failed`（1 = 上面那条钉住项，`unexpected = []`）。
变异跑完后再次跑基线：`149 passed / 1 failed`，`unexpected = []` —— 还原无残留。

## 2. 变异—杀灭对照表

| # | 变异点（单点改动） | 文件 | 锚点 | 结果 | 杀死它的用例（节选） |
| --- | --- | --- | --- | --- | --- |
| M1 | **比较方向反了**：`actualVersion !== expectedVersion` → `actualVersion > expectedVersion`（过期版本被放行） | `vendor/core/src/application/schedule-service.ts` | `assertExpectedVersion` | **KILLED**（146 passed / 4 failed，新增失败 3 条） | `adapter.test.ts::A1 CAS：过期 expectedVersion 的 PUT 回 409…`；`adapter.test.ts::A2 CAS：过期 expectedVersion 的 DELETE 回 409…`；`cas-version.test.ts::P8: deleteItem honours expectedVersion…` |
| M2 | **适配层剥离 `expectedVersion`**（F8 症状回归：字段照收但不传给 core） | `src/adapter.ts` | `commitWrite(root, "put_item", [merged, expectedVersion])` → `[merged, undefined]` | **KILLED**（147 / 3，新增失败 2 条） | `adapter.test.ts::A1 CAS…`；`adapter.test.ts::CAS：并发两个带同一 expectedVersion 的写，恰好一成一拒` |
| M3 | **409 被改成 200**（状态码映射错） | `src/adapter.ts` | `CODES.SCHEDULE_VERSION_CONFLICT: 409` → `200` | **KILLED**（146 / 4，新增失败 3 条） | `A1 CAS…`；`A2 CAS…`；`CAS：并发…一成一拒` |
| M4 | **错误码写错**：`SCHEDULE_VERSION_CONFLICT` → `SCHEDULE_CONFLICT` | `vendor/core/src/application/schedule-service.ts` | `assertExpectedVersion` 抛错的 code | **KILLED**（144 / 6，新增失败 5 条） | `A1 CAS…`；`A2 CAS…`；`cas-version.test.ts::P8: concurrent writes…`；`P8: a stale expectedVersion is rejected…`；`P8: deleteItem honours expectedVersion…` |
| M5 | **per-root 串行队列被绕过**：`commitWrite` 不再 `serialize`（比较与写之间可被插队 → TOCTOU） | `vendor/core/src/application/schedule-service.ts` | `return serialize(root, () => commit(root, op, args));` → `return commit(root, op, args);` | **KILLED**（146 / 4，新增失败 3 条） | `adapter.test.ts::CAS：并发两个带同一 expectedVersion 的写，恰好一成一拒（版本只 +1）`；`undo.test.ts::并发写：每次已提交写各留一条记录，undo 一次只撤一条`；`cas-version.test.ts::P8: concurrent writes with the same expectedVersion…` |
| M6 | **不带 `expectedVersion` 时误报冲突**：`expectedVersion === undefined` 不再直接返回，改为抛冲突 | `vendor/core/src/application/schedule-service.ts` | `assertExpectedVersion` 的早退分支 | **KILLED**（74 / 76，新增失败 75 条） | 波及面最广：`adapter.test.ts::只读面：state / items/{id} / export…` 起，几乎全部写面用例都红（省略版本的 LWW 路径被破坏） |
| M7 | **DELETE 不做 CAS 判定**：`deleteItem` 的版本比较被短路 | `vendor/core/src/application/schedule-service.ts` | `if (expectedVersion !== undefined)` → `if (false && …)` | **KILLED**（147 / 3，新增失败 2 条） | `adapter.test.ts::A2 CAS：过期 expectedVersion 的 DELETE 回 409，条目仍在、字节不变`；`cas-version.test.ts::P8: deleteItem honours expectedVersion…` |

## 3. 判读

- **7/7 全杀**：任务书要求的「≥5 个变异全部被杀」满足；覆盖面覆盖任务点名的五类
  （比较方向 M1、适配层剥离 M2、409→200 M3、错误码写错 M4、队列被绕过 M5），
  另加两项（省略即误报冲突 M6、DELETE 不校验 M7）。
- **杀灭机制可信**：每个变异都由**至少 2 条**本 change 自带的用例独立捕获；
  M6/M5 还能顺带打死 undo 并发用例与写面用例——说明队列与早退这两处不是「只有一个断言盯着」。
- **M2 特别值得记**：它是 F8 的原始症状（适配层收下 `expectedVersion` 却不下传），
  一旦回归，`A1 CAS` 与并发用例会立刻变红——即「F8 不会悄悄回来」。
- 变异都在副本目录做、逐个还原、最后复核基线；分支工作树字节未变。
- 局限：变异判据跑的是 **sidecar 的 vitest 契约面**（core 副本 4 条 + 适配层 7 条 CAS 用例）。
  mini 侧（Python `tests/test_schedule_tools.py`）与壳侧不在本轮变异范围——
  mini 侧的 409 透传由 §5.2 U7 覆盖，壳侧由 U9（SHELL-3）覆盖。
