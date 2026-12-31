# schedule-write-confirm-card：Gate Report（索引）

**日期**：2026-12-31 · **分支** `change/schedule-confirm-card`（隔离工作树 `feat-auto-20261231-82f6e03b`，基线 `origin/main@17a81158`，未 push、未开 PR、未合 main）· **HEAD** 见本节末尾「复核返工后的提交」的终末提交号

## 四道门禁（实测）

| 门禁 | 命令 | 读数 |
| --- | --- | --- |
| ruff format | `uv run --frozen ruff format --diff src tests` | 218 files already formatted（exit 0） |
| ruff check | `uv run --frozen ruff check src tests` | All checks passed（exit 0） |
| mypy strict | `uv run --frozen mypy --strict src` | Success: no issues found in 79 source files（exit 0） |
| pytest（全量） | `uv run --frozen pytest -q -p no:cacheprovider --deselect tests/test_cli_web.py::test_unreachable_upstream_is_502_envelope` | 复核返工**前** 2218 passed, 13 skipped, 1 deselected；复核返工**后**：**2223 passed, 13 skipped, 1 deselected**（549.19s，exit 0，+5 新增判据）。**`test_cli_web.py::test_unreachable_upstream_is_502_envelope` 在基线 `origin/main@17a81158` 上也 FAIL（环境项，非本 change 回归）** |
| shell tsc | `cd shell && npx tsc --noEmit` | exit 0 |
| shell vitest | `cd shell && npx vitest run`（PATH 带 `uv`） | 返工前 98 files / 781 passed；返工后 **98 files / 787 passed**（`tests/schedule-card.test.tsx` 16 passed） |
| openspec | `openspec validate schedule-write-confirm-card --strict` | valid |
| openspec 全库 | `openspec validate --all --strict` | 55 passed / 2 failed（57 items）——**基线是 54 passed / 2 failed（56 items）**，2 个失败是既有的 `change/agent-team-dsh-parity`、`change/main-gate-fix`，非本 change |

**边界扫描**（`scripts/shell-gates.sh` 的边界扫描段）：新增文件未出现在违规列表里；脚本报的 2 处违规（`SessionCanvas.tsx`、`stores/app.ts` 的 setTimeout）在 `origin/main@17a81158` 基线同样存在（环境/存量，非本 change）。

## 新增 / 相关判据（复核返工后行数）

- `tests/test_schedule_confirm_card.py`（369 行）：计划存储（进程内存 / 惰性过期 / TTL 1800s / clear 后取不到）、`schedule_confirm_write_plan` 入参校验、发卡载荷（无 A-7、日志无正文）、预读失败不发卡、问不到人不伪造答案、整批否决与轮次上限 `PLAN_ROUND_LIMIT`、`toInbox` 与不降级、**真实回合（`run_session_env`）会话事件日志无计划行正文**（`test_real_turn_log_has_no_plan_body`，复核缺口 1）。
- `tests/test_schedule_confirm_card_http.py`（410 行）：凭证消费与回落（未采纳 / 整批否决 / 过期 / 伪造引用 / 重复消费 / 未带引用 / read-only 沙箱）、`approval/request` 载荷 `source: "plan_card"`、实际写入参数回卡可见（`PLAN_STORE.result_of`）、宿主 `schedule-plans` 端点（202 / 404 / 410、GET 重放、`answered` 状态、PATCH 计划行调整 200/400、惰性过期）。
- `tests/test_schedule_confirm_credential.py`（292 行，**复核新增**）：冲突后同 intent 调整时间／时长重试仍 APPROVED、每行 3 次尝试上限（第 4 次回落）、越界回落（换目标 / 换操作类型 / 改落 inbox / 改非时间字段）、未采纳 / 整批否决 / 跨会话回落、计划行驱动写入（只带 `planId`+`rowId` 时写入内容取自进程内存计划行，时间覆盖生效）。
- `tests/test_tool_registry.py`：ToolOutcome 值数 43→44（新增 `PLAN_ROUND_LIMIT`）。
- `tests/test_vocabulary_reachability.py`：新增 `PLAN_ROUND_LIMIT` 的可达性。
- `shell/tests/schedule-card.test.tsx`（308 行）：同一张 `kind:'schedule'` 卡片的 `mode:'plan'` 渲染、两个独立控件默认值、delete 行单控件、无 A-7 / 批次摘要 / planId / 意见框、表头三态 + `data-sp-all-inbox` / `data-sp-all-local` 接上线、计划态无「已排期／已改期」、单行撤销（无「撤销整批」）、过期只读只留「重新生成」、倒计时按 `expires_at`、成员只读；**复核缺口判据**（返工新增）：`source: "plan_card"` 的 approval 不变成待审批条、计划值 vs 实际值差异判定与「已按冲突调整」+ 实际时间、结果态卡片单行撤销 / 整批否决、按 `plan_id` 重挂 key 不串状态、会话流 `schedule-result` 行。

**相关子集实测**（复核返工后）：`tests/test_schedule_confirm_card.py` + `test_schedule_confirm_card_http.py` + `test_schedule_confirm_credential.py` + `test_schedule_tools.py` + `test_tool_registry.py` + `test_vocabulary_reachability.py` + `test_plan_mode.py` → **74 passed**。

## 三半验收

| 半 | 状态 |
| --- | --- |
| mock（门禁） | ruff / mypy / tsc / vitest / 相关 pytest 全绿（见上）；全量 pytest 返工后 **2223 passed / 13 skipped**（1 deselected 为基线既有环境失败） |
| 真实端点 | **未跑**（适配层未落地；`toInbox=true` 路径记未验） |
| UAT | **未跑**（骨架在 `docs/verification/schedule-write-confirm-card-uat.md`，待人跑） |
| 变异 | **未跑**（种子见 `openspec/changes/schedule-write-confirm-card/verification-contract.md` 坏法清单） |
| Learning Gate | **未写**（待收尾） |
| **e2e（Playwright）** | **未跑**：缺 `schedule-workbench` 检出（`shell/e2e/schedule-fusion.spec.ts` 依赖适配层），如实记为未验 |

## 记账清单

- **blocker**：无（在本地实现与规格层；未 push/未开 PR）。复核提出的 5 项阻塞缺口已在本轮返工修复（见下表）。
- **debt**：
  1. 本分支**总改动 36 文件 / ~4,070 行**（`git diff --shortstat origin/main..HEAD` 实测：见「复核返工后的提交」段），超过仓库「单 PR ≤400 改动行且 ≤20 文件」；本分支按**每提交 ≤400 行**拆开（每个本地提交 ≤376 行），**若开 PR 需再拆或走人裁豁免**。
  2. **服务端权威 undo 未落地**：结果态单行撤销在本 change 实现为壳对**单条已写入行**的补偿写（新建→删除该条、改动→写回执行前值、删除→重建）；11 §4 的 `POST /schedule/undo` / ADR-0082 §4 P2 的服务器权威 undo 由**适配层（schedule-adapter-process）后续 change** 承接并替换这层补偿写。已写进主 spec 的「实现注记」。
  3. **日程 / 任务 items 分离**：属 workbench 侧真相边界（08 §2），本 change 不涉及、未实现；由 workbench 迁移 line 承接。
  4. `toInbox` 的适配层映射（`inbox: true`）在 `origin/main` 上适配层未落地，只验了「不降级」判据。
  5. `A-7` 四类信息的非确认卡路径（逐条审批门）依赖另一条分支 `change/schedule-integrations-config-impl`（未在本分支），本 change 未实现该半。
  6. 成员会话只读：沿用 `Composer` 既有的 `pending !== null && !readonly` 条件，只读会话不渲染 pending 位（等价于不可操作，但未按 spec 场景渲染只读卡）。
  7. 结果态「调整时间」在已写入行上走日程面板的 `writeItem`（本地客户端 undo 栈）；在尚未写入的行走计划行 PATCH。
- **nit（可只记录的已知偏差）**：
  1. `question/asked` 载荷缺 spec 早期草稿提到的 `defaults` 字段（客户端常量已保证默认值：采纳勾选开、落 inbox 关）。
  2. `schedule_tools.py` 的 `asyncio.wait_for(..., timeout=remaining)` 到 deadline 时把计划置 `expired`——与「只在读／应答／执行／渲染时判定」的严格字面有解释空间（仍是 in-flight await 的超时，不是独立定时器）。
  3. 表头在三态开关之外又加了「全部落 inbox／全部不落」两个按钮（把原型里两个死 handler `data-sp-all-inbox` / `data-sp-all-local` 接上线），与「不是两个独立按钮」的口径有重复感。
  4. `rejected` / `replaced` 状态未区分渲染（结果态已否决显示「已否决」；`replaced` 未见）。
  5. `notify.ts` 的 `AttentionItem.kind` 只有 `approval | question`，确认卡 pending 会被归为 `question` 的提示文案（「需要回答」）。

## 复核 5 项阻塞缺口的修复点

| # | 缺口 | 修复点 |
| --- | --- | --- |
| 1 | 计划正文仍进会话事件日志 | `src/mini_harness/loop/turn_loop.py` `_redact_plan_arguments` / `_redact_plan_blocks`（`model/response` 的 `tool_calls` / `blocks`、`model/attempt.partial_blocks`、`tool/call` / `approval/request` 的 `arguments` 单点脱敏，只留 `rows_count` + `{rowId, op, targetId}`）；配套 `src/mini_harness/tools/schedule_tools.py` `_Schedule._write`（写工具带 `planId`+`rowId` 时写入内容取自进程内存计划行，时间／时长可显式覆盖）、`src/mini_harness/tools/dispatch.py` `_plan_drift`。判据：`tests/test_schedule_confirm_card.py::test_real_turn_log_has_no_plan_body`（走 `run_session_env` 真回合）。 |
| 2 | 结果态与单行撤销运行期不可达 | `shell/src/core/transcript.ts`（`question/answered` → `schedule-result` 行）、`shell/src/components/SessionCanvas.tsx`（渲染 `ScheduleResultView`）、`shell/src/components/ScheduleCard.tsx` `ScheduleResultCard` / `ScheduleResultView`、`shell/src/stores/app.ts` `refreshSchedulePlan` / `adjustSchedulePlanRow` / `undoSchedulePlanRow`、`shell/src/runtime/schedule.ts` `deleteScheduleItem`、`shell/src/runtime/controller.ts` `adjustSchedulePlanRow`；内核侧 `src/mini_harness/cli/host.py` `_patch_schedule_plan_row`（PATCH 计划行）、`src/mini_harness/tools/schedule_plan.py` `view_status` / `adjust_row`；`src/mini_harness/tools/dispatch.py` `_mark_plan_credential_succeeded` 记下真实 item id。主 spec 新增 §「结果态接进会话流」+ §「执行后才出现撤销且只有单行」加实现注记（服务端 undo 由后续 change 承接）。 |
| 3 | 冲突重试与越界无测试、结果文案误显示 | `shell/src/core/schedule-card.ts` `planRowChanged`（按值比较 5 个时间／时长字段）与 `actualTimeLabel`（显示实际时间）；`ScheduleCard.tsx` 行内改用它；判据 `tests/test_schedule_confirm_credential.py`（4 条）+ `shell/tests/schedule-card.test.tsx`「复核缺口判据」（差异判定 / 结果态 / 整批否决 / key）。 |
| 4 | `source:"plan_card"` 的 approval/request 仍被渲染成审批条 | `shell/src/core/pending.ts`（跳过 `source === "plan_card"`）、`shell/src/core/phases.ts` 同步；判据 `shell/tests/schedule-card.test.tsx`「带 source:'plan_card' 的 approval/request 不变成待审批条」。 |
| 5 | `ScheduleCard` 未按 `plan_id` 设 key | `shell/src/components/Composer.tsx` `key={pending.id}`；判据 `shell/tests/schedule-card.test.tsx`「计划按 plan_id 重挂 key」。 |

## 复核后仍待人裁 / 未跑

- 真实端点验收、UAT（独立代理）、变异一轮、Learning Gate：**未跑**（与复核前一致）。
- e2e（Playwright）：**未跑**（缺 `schedule-workbench` 检出）。
- `PLAN_ROUND_LIMIT`（新 ToolOutcome 词）是否算协议面变更需人审。
- 开 PR 的体积拆分方式（人裁）。

## 复核返工后的提交

返工前 HEAD `d045ad60`；返工提交（均在 `change/schedule-confirm-card`、本地、未 push）：
`66c495bc`（日志脱敏 + 计划行驱动写入 + 真实回合判据）· `fb2d14b7`（凭证缺口判据）· `3abc83e7`（结果态/计划行调整内核支撑）· `0b145161`（plan_card 审批不渲染 + key）· `4c64d037`（结果态接进会话流 + 单行撤销）· `c609f74a`（壳判据）· `c27e7800`（规格/设计/tasks 同步）· 本报告提交（最后一条）。

返工后总 diff：`git diff --shortstat origin/main..HEAD` 实测 **37 文件 / 4,255 行**（含规格与报告）；每个本地提交 ≤400 行。
