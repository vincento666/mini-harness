# schedule-write-confirm-card：Gate Report（索引）

**日期**：2026-12-31 · **分支** `change/schedule-confirm-card`（隔离工作树 `feat-auto-20261231-82f6e03b`，基线 `origin/main@17a81158`，未 push、未开 PR、未合 main）· **HEAD** `b56bf59c`

## 四道门禁（实测）

| 门禁 | 命令 | 读数 |
| --- | --- | --- |
| ruff format | `uv run --frozen ruff format --diff src tests` | 217 files already formatted（exit 0） |
| ruff check | `uv run --frozen ruff check src tests` | All checks passed（exit 0） |
| mypy strict | `uv run --frozen mypy --strict src` | Success: no issues found in 79 source files（exit 0） |
| pytest | `uv run --frozen pytest -q -p no:cacheprovider --deselect tests/test_cli_web.py::test_unreachable_upstream_is_502_envelope` | **2218 passed, 13 skipped, 1 deselected**（552.77s，exit 0）；新增/相关子集 46 passed；**`test_cli_web.py::test_unreachable_upstream_is_502_envelope` 在基线 `origin/main@17a81158` 上也 FAIL（环境项，非本 change 回归）** |
| shell tsc | `cd shell && npx tsc --noEmit` | exit 0 |
| shell vitest | `cd shell && npx vitest run`（PATH 带 `uv`） | 98 files / 781 passed（含新增 `tests/schedule-card.test.tsx` 10 passed） |
| openspec | `openspec validate schedule-write-confirm-card --strict` | valid |
| openspec 全库 | `openspec validate --all --strict` | 55 passed / 2 failed（57 items）——**基线是 54 passed / 2 failed（56 items）**，2 个失败是既有的 `change/agent-team-dsh-parity`、`change/main-gate-fix`，非本 change |

**边界扫描**（`scripts/shell-gates.sh` 的边界扫描段）：新增文件未出现在违规列表里；脚本报的 2 处违规（`SessionCanvas.tsx`、`stores/app.ts` 的 setTimeout）在 `origin/main@17a81158` 基线同样存在（环境/存量，非本 change）。

## 新增 / 相关判据

- `tests/test_schedule_confirm_card.py`（297 行）：计划存储（进程内存 / 惰性过期 / TTL 1800s / clear 后取不到）、`schedule_confirm_write_plan` 入参校验、发卡载荷（无 A-7、日志无正文）、预读失败不发卡、问不到人不伪造答案、整批否决与轮次上限 `PLAN_ROUND_LIMIT`、`toInbox` 与不降级。
- `tests/test_schedule_confirm_card_http.py`（376 行）：凭证消费与回落（未采纳 / 整批否决 / 过期 / 伪造引用 / 重复消费 / 未带引用 / read-only 沙箱）、`approval/request` 载荷 `source: "plan_card"`、实际写入参数回卡可见（`PLAN_STORE.result_of`）、宿主 `schedule-plans` 端点（202 / 404 / 410、GET 重放、惰性过期）。
- `tests/test_tool_registry.py`：ToolOutcome 值数 43→44（新增 `PLAN_ROUND_LIMIT`）。
- `tests/test_vocabulary_reachability.py`：新增 `PLAN_ROUND_LIMIT` 的可达性。
- `shell/tests/schedule-card.test.tsx`（223 行）：同一张 `kind:'schedule'` 卡片的 `mode:'plan'` 渲染、两个独立控件默认值、delete 行单控件、无 A-7 / 批次摘要 / planId / 意见框、表头三态 + `data-sp-all-inbox` / `data-sp-all-local` 接上线、计划态无「已排期／已改期」、单行撤销（无「撤销整批」）、过期只读只留「重新生成」、倒计时按 `expires_at`、成员只读。

## 三半验收

| 半 | 状态 |
| --- | --- |
| mock（门禁） | ruff / mypy / tsc / vitest / 相关 pytest 全绿（见上）；全量 pytest **2218 passed, 13 skipped**（1 deselected 为基线既有环境失败） |
| 真实端点 | **未跑**（适配层未落地；`toInbox=true` 路径记未验） |
| UAT | **未跑**（骨架在 `docs/verification/schedule-write-confirm-card-uat.md`，待人跑） |
| 变异 | **未跑**（种子见 `openspec/changes/schedule-write-confirm-card/verification-contract.md` 坏法清单） |
| Learning Gate | **未写**（待收尾） |

## 记账清单

- **blocker**：无（在本地实现与规格层；未 push/未开 PR）。
- **debt**：
  1. 本分支**总改动 31 文件 / ~3,080 行**，超过仓库「单 PR ≤400 改动行且 ≤20 文件」；本分支按**每提交 ≤400 行**（12 个本地提交，均 ≤376 行）拆开，**若开 PR 需再拆或走人裁豁免**。
  2. **结果态 / 单行结果 `mode:'created'|'resched'` 卡片**：壳只有 `ScheduleResultRow` 组件 + 单测，**未接进会话流**（`origin/main` 没有 `kind:'schedule'` 对话卡基础设施，本 change 没新建整条 transcript 卡片管线）。
  3. 「结果回卡可见」只在 GET 重放数据的 `result.actual` 与计划行文本上体现；冲突调整重试的「已按冲突调整」标记未做差异检测（简化：统一显示「已写入 / 已写入 <日期>」）。
  4. 成员会话只读：沿用 `Composer` 既有的 `pending !== null && !readonly` 条件，只读会话不渲染 pending 位（等价于不可操作，但未按 spec 场景渲染只读卡）。
  5. 计划态「调整时间」在壳里只改本地计划行并把该行采纳重置为未勾选（凭证作废）；**未回写宿主**（无对应端点）。
  6. `toInbox` 的适配层映射（`inbox: true`）在 `origin/main` 上适配层未落地，只验了「不降级」判据。
  7. `A-7` 四类信息的非确认卡路径（逐条审批门）依赖另一条分支 `change/schedule-integrations-config-impl`（未在本分支），本 change 未实现该半。
- **nit**：`notify.ts` 的 `AttentionItem.kind` 只有 `approval | question`，确认卡 pending 会被归为 `question` 的提示文案（「需要回答」）。

## 未决项

- 是否把 `PLAN_ROUND_LIMIT`（新 ToolOutcome 词）当作协议面变更走人审（本 change 已按旧提案口径保留并更新 2 条词表判据）。
- 开 PR 的体积拆分方式（人裁）。
