# schedule-write-confirm-card：Gate Report（索引）

**日期**：2026-12-31 · **分支** `change/schedule-confirm-card`（隔离工作树 `feat-auto-20261231-82f6e03b`，基线 `origin/main@17a81158`，未 push、未开 PR、未合 main）· **HEAD** 见本节末尾「复核返工后的提交」的终末提交号

## 四道门禁（实测）

| 门禁 | 命令 | 读数 |
| --- | --- | --- |
| ruff format | `uv run --frozen ruff format --diff src tests` | 218 files already formatted（exit 0） |
| ruff check | `uv run --frozen ruff check src tests` | All checks passed（exit 0） |
| mypy strict | `uv run --frozen mypy --strict src` | Success: no issues found in 79 source files（exit 0） |
| pytest（全量） | `uv run --frozen pytest -q -p no:cacheprovider --deselect tests/test_cli_web.py::test_unreachable_upstream_is_502_envelope` | 首轮返工 2223 passed / 13 skipped / 1 deselected；第二轮 2227 passed；**第三轮 2229 passed；第四轮 2231 passed；第五轮 2233 passed, 13 skipped, 1 deselected**（530.42s，exit 0）。**`test_cli_web.py::test_unreachable_upstream_is_502_envelope` 在基线 `origin/main@17a81158` 上也 FAIL（环境项，非本 change 回归）** |
| shell tsc | `cd shell && npx tsc --noEmit` | exit 0 |
| shell vitest | `cd shell && npx vitest run`（PATH 带 `uv`） | 首轮返工后 98 files / 787 passed；**第四轮复核后 99 files / 798 passed**（`tests/schedule-undo.test.ts` 8 passed；`tests/schedule-card.test.tsx` 19 passed） |
| openspec | `openspec validate schedule-write-confirm-card --strict` | valid |
| openspec 全库 | `openspec validate --all --strict` | 55 passed / 2 failed（57 items）——**基线是 54 passed / 2 failed（56 items）**，2 个失败是既有的 `change/agent-team-dsh-parity`、`change/main-gate-fix`，非本 change |

**边界扫描**（`scripts/shell-gates.sh` 的边界扫描段）：新增文件未出现在违规列表里；脚本报的 2 处违规（`SessionCanvas.tsx`、`stores/app.ts` 的 setTimeout）在 `origin/main@17a81158` 基线同样存在（环境/存量，非本 change）。

## 新增 / 相关判据（复核返工后行数）

- `tests/test_schedule_confirm_card.py`（969 行）：计划存储（进程内存 / 惰性过期 / TTL 1800s / clear 后取不到）、`schedule_confirm_write_plan` 入参校验、发卡载荷（无 A-7、日志无正文）、预读失败不发卡、问不到人不伪造答案、整批否决与轮次上限 `PLAN_ROUND_LIMIT`、`toInbox` 与不降级、**真实回合（`run_session_env`）会话事件日志无计划行正文**（`test_real_turn_log_has_no_plan_body`，复核缺口 1）。
- `tests/test_schedule_confirm_card_http.py`（779 行）：凭证消费与回落（未采纳 / 整批否决 / 过期 / 伪造引用 / 重复消费 / 未带引用 / read-only 沙箱）、`approval/request` 载荷 `source: "plan_card"`、实际写入参数回卡可见（`PLAN_STORE.result_of`）、宿主 `schedule-plans` 端点（202 / 404 / 410、GET 重放、`answered` 状态、PATCH 计划行调整 200/400、惰性过期）。
- `tests/test_schedule_confirm_credential.py`（311 行，**复核新增**）：冲突后同 intent 调整时间／时长重试仍 APPROVED、每行 3 次尝试上限（第 4 次回落）、越界回落（换目标 / 换操作类型 / 改落 inbox / 改非时间字段）、未采纳 / 整批否决 / 跨会话回落、计划行驱动写入（只带 `planId`+`rowId` 时写入内容取自进程内存计划行，时间覆盖生效）。
- `tests/test_tool_registry.py`：ToolOutcome 值数 43→44（新增 `PLAN_ROUND_LIMIT`）。
- `tests/test_vocabulary_reachability.py`：新增 `PLAN_ROUND_LIMIT` 的可达性。
- `shell/tests/schedule-card.test.tsx`（367 行）：
- `shell/tests/schedule-undo.test.ts`（315 行，**第二轮新增 / 第三轮扩**）：`undoSchedulePlanRow` 八条判据——create（真实形状**无 before**，只凭 `actual.item_id` 删除）· update（PUT 体只含白名单可写字段、按前像原值写回）· delete（按前像重建）· 前像缺失/不完整（零写请求、拒绝提示）· update 前像不完整（空对象/单字段/缺 title/时间不成对 → 拒绝、不标 undone）· update 前像没值但写动过的字段显式 null 清空（没写动过的不带键）· 未写入行 · 已撤销不可重复补偿。同一张 `kind:'schedule'` 卡片的 `mode:'plan'` 渲染、两个独立控件默认值、delete 行单控件、无 A-7 / 批次摘要 / planId / 意见框、表头三态 + `data-sp-all-inbox` / `data-sp-all-local` 接上线、计划态无「已排期／已改期」、单行撤销（无「撤销整批」）、过期只读只留「重新生成」、倒计时按 `expires_at`、成员只读；**复核缺口判据**（返工新增）：`source: "plan_card"` 的 approval 不变成待审批条、计划值 vs 实际值差异判定与「已按冲突调整」+ 实际时间、结果态卡片单行撤销 / 整批否决、按 `plan_id` 重挂 key 不串状态、会话流 `schedule-result` 行。

**相关子集实测**（第五轮复核后）：`tests/test_schedule_confirm_card.py` + `test_schedule_confirm_card_http.py` + `test_schedule_confirm_credential.py` + `test_schedule_tools.py` + `test_tool_registry.py` + `test_vocabulary_reachability.py` + `test_plan_mode.py` → **84 passed**。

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
  1. 本分支**总改动 38 文件 / 6,114 insertions / 32 deletions**（`git diff --shortstat origin/main..HEAD` 实测，最终读数见「复核返工后的提交」段），超过仓库「单 PR ≤400 改动行且 ≤20 文件」；本分支按**每提交 ≤400 行**拆开（45 个本地提交，单提交最大 388 行），**若开 PR 需再拆或走人裁豁免**。
  2. **服务端权威 undo 未落地**：结果态单行撤销在本 change 实现为壳对**单条已写入行**的补偿写（新建→删除该条、改动→写回执行前值、删除→重建）；11 §4 的 `POST /schedule/undo` / ADR-0082 §4 P2 的服务器权威 undo 由**适配层（schedule-adapter-process）后续 change** 承接并替换这层补偿写。已写进主 spec 的「实现注记」。
  3. **日程 / 任务 items 分离**：属 workbench 侧真相边界（08 §2），本 change 不涉及、未实现；由 workbench 迁移 line 承接。
  4. `toInbox` 的适配层映射（`inbox: true`）在 `origin/main` 上适配层未落地，只验了「不降级」判据。
  5. `A-7` 四类信息的非确认卡路径（逐条审批门）依赖另一条分支 `change/schedule-integrations-config-impl`（未在本分支），本 change 未实现该半。
  6. 成员会话只读：沿用 `Composer` 既有的 `pending !== null && !readonly` 条件，只读会话不渲染 pending 位（等价于不可操作，但未按 spec 场景渲染只读卡）。
  7. 结果态「调整时间」在已写入行上走日程面板的 `writeItem`（本地客户端 undo 栈）；在尚未写入的行走计划行 PATCH。
  8. **读工具的 `tool/result` 仍回显整份排班 —— 既有行为，不修**：`schedule_get_item` / `schedule_list_items` 的 `tool/result.content` 带完整条目／列表（含 title / plainDate / startsAt / endsAt），属 `origin/main` 既有行为（`src/mini_harness/tools/schedule_tools.py` 读路径），2026-12-31 22:0x 澄清后定性为正常（工具调用与返回落 `tool/call`／`tool/result` 是内核既有事件，不算污染），本 change 不脱敏也不改；确认卡写路径的脱敏（A 项）保持原样，不回退也不扩面。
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


## 第二轮复核返工（A 写阶段脱敏 / B 写前完整前像与拒绝撤销）

| 项 | 缺口 | 修复点（file:line） |
| --- | --- | --- |
| A（阻塞） | 写阶段仍把排班正文写进会话事件日志（含显式时间覆盖与 `tool/result` 的 item 回显） | `src/mini_harness/loop/turn_loop.py:400`（`_PLAN_WRITE_TOOLS`）· `:405`（`_SCHEDULE_WRITE_KEEP_KEYS` = `id/planId/rowId/toInbox/expectedVersion`——第三轮起不含 `reason`）· `:408`（`_redact_plan_arguments`：三个写工具在 `planId`+`rowId` 齐备的确认卡路径只留 keep 键，显式时间覆盖与同值 body 一律不落日志）· `:446`（`_redact_write_result`：确认卡写路径 `tool/result` 的 `item` 收敛为只留 `id`；第四轮起入参校验错误文本也收敛为不含入参值的通用文案 `:461`）· `:643`（`settle` 里 `content` 经 `_redact_write_result`）。非确认卡写路径与读工具原样返回。design §4 与工具描述同步（`openspec/changes/schedule-write-confirm-card/design.md` 第 56 行）。 |
| A 判据 | 带显式时间覆盖（冲突重试形状）的真实回合 | `tests/test_schedule_confirm_card.py::test_real_turn_explicit_time_override_log_has_no_schedule_body`：计划 id = `tool_call_id`（`c-plan`），写调用带 `planId`+`rowId` 与显式覆盖 `startsAt=15:05, endsAt=16:35`；扫描**全部事件**（`model/response` / `tool/call` / `approval/request` / `context/assembled` / `tool/result`）断言 jsonl 不含 `magic_title` / `magic_date` / `magic_reason` / `13:15` / `14:45` / `15:05` / `16:35`；断言 `tool/result` `outcome=="OK"` 且 `item` 只含 `id`；断言 mock 传输层收到的 `startsAt=="15:05"`（覆盖路径确实走过）。 |
| B（阻塞） | 单行撤销前像不完整、会静默丢字段 | 内核：`src/mini_harness/tools/schedule_tools.py:197`（`_Schedule._snapshot_before`：写前只读 `GET /api/items/{id}` 取完整前像，不做冲突预检）· `:191`（delete 写前快照）· `:238`（update 写前快照）；`src/mini_harness/tools/schedule_plan.py:177`（`set_before`）· `:185`（`mark_succeeded(..., before=)`）· `:201`/`:215`/`:216`（`result_of` 带 `before` 与 `undone`）· `:219`（`mark_undone`）。壳：`shell/src/stores/app.ts:1362`（`undoSchedulePlanRow`：前像缺失 → `interactionError` 提示并拒绝，不写 null／默认值；update 按完整前像写回；delete 用前像的 `kind`/`title`/`projectId` + 全字段重建；成功后标 `undone` 再刷新）· `shell/src/runtime/controller.ts:276`（`markSchedulePlanRowUndone`）· `shell/src/runtime/schedule.ts:13`（`ScheduleItemCreate` 补 `id/status/assigneeId/timelineRank/refTaskId`）· `shell/src/core/schedule-card.ts:38`（`SchedulePlanRowResult` 增 `before`/`undone`）· `shell/src/components/ScheduleCard.tsx:423`/`:472`（已撤销态：tag「已撤销」、撤销按钮 disabled + 文案）。 |
| B 已撤销态 | 撤销后进入已撤销态、按钮禁用、不可重复补偿 | 宿主端点 `src/mini_harness/cli/host.py:1720`（`_post_schedule_plan_row_undone`，`mark_undone` 成功 200，否则 409 `PLAN_ROW_NOT_UNDOABLE`）· 路由注册 `:603`；判据 `tests/test_schedule_confirm_card_http.py::test_host_plan_undone_endpoint_marks_once`（首次 200 → 二次 409 → GET 显示 `result.undone=true` → 未写入行 409）、`tests/test_schedule_confirm_card_http.py::test_snapshot_before_is_recorded_before_write_without_conflict_precheck`（update 先 GET 后 PUT、delete 先 GET 后 DELETE、create 不发 GET 不存前像）、`tests/test_schedule_confirm_card.py::test_plan_store_snapshot_before_and_undone_guard`。 |
| B 壳判据 | `undoSchedulePlanRow` 三种行 + 前像缺失 | `shell/tests/schedule-undo.test.ts`（6 条）：create（DELETE 写出的条目 + POST undone + 再次撤销被拒且不发写请求）· update（PUT 写回完整前像含 `assigneeId`/`timelineRank`/`endsDate`，不写默认 null）· delete（POST 按前像重建 `id/kind/title/projectId` + 全字段）· 前像缺失（`interactionError` 含「缺少写前快照」，零写请求）· 前像不完整（「前像不完整」，零写请求）· 未写入行（零请求）。 |
| 中等 | 计划卡行时间显示「待定」（delete 行 `after:{}`、只改时段 update 行 `after` 缺 `plainDate`） | `shell/src/core/schedule-card.ts:199`（`mergedTime`：`after` 里显式给的字段（含显式 `null`）覆盖 `before`，没给的沿用 `before`）· `:209`（`actualTimeLabel` 兜底用 `mergedTime`）；`shell/src/components/ScheduleCard.tsx:100`（计划行时间用 `mergedTime`）· `:435`（结果态未写入行同）；`shell/tests/schedule-card.test.tsx` 夹具 `rows[1].display.after` 由 `null` 改成与内核一致的 `{}`，并补只改时段 update 行（`after` 只有 `startsAt`/`endsAt`）+ 两条判据（合并结果与卡片渲染无「待定」）。 |

## 第三轮独立复核返工（B1 create 行撤销 / B2 update 前像不完整 / 顺带）

| 项 | 缺口 | 修复点（file:line） |
| --- | --- | --- |
| B1（阻塞） | create 行撤销在真实链路上永远被拒：内核 create 不取前像（`result` 只有 `actual.item_id`，无 `before` 键），壳却对**所有 op** 无条件要求 `before` | `shell/src/stores/app.ts:1362` `undoSchedulePlanRow` 重构：create 行只凭 `actual.item_id` 走 `deleteScheduleItem`（**不要求 before**）；`before` 校验下移到 update/delete 两分支。判据：`shell/tests/schedule-undo.test.ts` create 夹具改为真实形状（去掉 `before`）；`tests/test_schedule_confirm_card_http.py::test_real_credential_chain_create_row_has_actual_id_without_before`（真实凭证链 `approval="ask"`：`result_of` 有 `actual.item_id`、**无 before 键**、`undone=false`，GET 重放同形，宿主 undone 端点 200）。 |
| B2（中等） | update 行只要 `before` 是非 null 对象（哪怕 `{}` 或只有 1 个字段）就整对象 PUT 并标 undone → 「撤销成功但没还原」的静默态 | `shell/src/core/schedule-card.ts:246` `updateBeforeMissing`（写回前校验 `kind`/`title`/`projectId`/`status` 非空字符串 + `startsAt`/`endsAt` 成对）· `:263` `updateUndoPatch`（只写 workbench PUT 白名单字段：前像有值按原值写回；前像没值但 `write ∪ actual` 写动过的字段显式 `null` 清空；没写动过的字段不带键；不带 id/version/schemaVersion 等元字段）· `:255` `updateTouchedFields`；`shell/src/stores/app.ts:1399` 不齐备 → `interactionError`「前像不完整（缺 …）」并拒绝（不 PUT、不标 undone）。判据：`shell/tests/schedule-undo.test.ts`「update 行前像不完整」与「前像里没值、写动过的字段显式 null 清空」。 |
| 顺带 | 写工具入参不含 `reason`（`extra="forbid"`）；非法调用带的 `reason` 文本会落 `model/response`/`tool/call`/`tool/result` | `src/mini_harness/loop/turn_loop.py:405` `_SCHEDULE_WRITE_KEEP_KEYS` 去掉 `reason`（只留 `id/planId/rowId/toInbox/expectedVersion`）；删除未用常量 `_SCHEDULE_WRITE_BODY_KEYS`；docstring 同步。**第四轮补充**：`_redact_write_result`（`:441`）对确认卡写路径的非 JSON 内容（入参校验失败文本）收敛为不含入参值的通用文案——`tool/result` 的 Pydantic 错误不再回显 `input_value`（含非法 `reason` 与被当时间传入的排班正文值）；`model/response`／`tool/call` 由 `_redact_plan_arguments` 脱敏，`context/assembled` 随脱敏后的 `tool/result` 一并干净。判据：`tests/test_schedule_confirm_card.py::test_redact_plan_arguments_drops_reason_on_plan_write_path` 与 `::test_real_turn_invalid_args_on_plan_path_do_not_echo_input_values`。非确认卡路径校验错误保持既有行为（原样含 `input_value`）。 |
| 报告 | 提交数 27→34；`test_schedule_confirm_credential.py` 292→311 行；终末 HEAD | 本文件（提交数、行数、终末 HEAD 见「复核返工后的提交」段）。 |

### 只记录、不修（真实端点/边界的已知口径）

1. **撤销写回体与真实 workbench 端点的字段严格性**：update 撤销现在只写 workbench PUT 端点认得的白名单可写字段（不带 id/version/schemaVersion/createdAt/updatedAt/refTaskId）——**白名单不含 `refTaskId`**，因此写了 `refTaskId` 的 update 行撤销时不会还原该字段（workbench PUT 端点的 `ScheduleItemPatch` 也不接受它）；delete 撤销的重建仍整体发送前像对象（含 id/version/schemaVersion 等元字段）。若真实 workbench 端点对未知字段严格、或按 body.version 做 CAS，delete 重建可能被拒——这是「真实端点未跑」debt（见下方 debt 1 与 4），接真实端点的 change 里要明确裁剪 body 字段。
2. **`approval="auto"` 会话**：写已成功但 `result_of` 仍为 null（凭证路径不消费、不标成功），结果态显示「未执行」且无撤销按钮。默认 `approval="ask"` 不受影响；这是该模式的语义边界，记录不提修。
3. **快照 GET 失败时写仍成功**：`_snapshot_before` 失败静默返回 → 写照常执行、无前像；之后该行撤销被壳拒绝（安全、不写默认值，但该行不可撤销）。记录不提修。

## 第四轮独立复核修复（脱敏判据墙钟敏感 / 非法入参回显 / 报告更正）

| 项 | 问题 | 修复点（file:line） |
| --- | --- | --- |
| 1（阻塞） | 真实回合脱敏判据对整份 jsonl 做 `"14:45" not in raw` 子串断言，而 `question/asked.expires_at = now + 1800s` 的 ISO 时间戳会撞串时间字面（22:15 CST 跑全量时 `expires_at` 恰含 `14:45` → 误报 2 failed）。 | `tests/test_schedule_confirm_card.py`：新增 `_event_text_without_clock` / `_session_text_without_clock` 辅助——按 `read_events` 解析后逐事件检查 payload 并剔除 `ts`／`expires_at`；`test_real_turn_log_has_no_plan_body` 与 `test_real_turn_explicit_time_override_log_has_no_schedule_body` 两处断言改用该辅助（不再对整份 raw 做子串匹配）。新增撞串回归判据 `test_real_turn_plan_body_assertion_survives_colliding_expires_at`（`tests/test_schedule_confirm_card.py:578`；固定时钟 14:15 UTC → `expires_at` = 14:45 UTC 含 `14:45`，断言旧断言会命中而新断言不命中、计划正文/时间均不在）。 |
| 2（中等） | 确认卡写路径（`planId+rowId` 齐备）的非法入参，Pydantic 校验错误文本（带 `input_value='…'`）经 `tool/result` 回显，`context/assembled` 随之带入参值（非法 `reason`、非法 `startsAt` 取计划标题值）。 | `src/mini_harness/loop/turn_loop.py`：`_redact_write_result` 对确认卡写路径的非 JSON 内容（`:458-461`）返回通用文案 `工具 {name} 的入参不合法（确认卡写路径，不回显入参值）`——不含 `input_value`／入参值；`model/response`／`tool/call` 仍经 `_redact_plan_arguments` 脱敏。非确认卡路径 `tool/result` 保持既有行为（校验错误原样含 `input_value`）。判据：`tests/test_schedule_confirm_card.py::test_real_turn_invalid_args_on_plan_path_do_not_echo_input_values`（真实回合，非法 `reason` 与非法 `startsAt` 两条，断言 `tool/result` 与 `context/assembled` 均无入参值、`outcome==TOOL_ARGS_INVALID`、产出通用文案）+ 单测 `test_redact_plan_arguments_drops_reason_on_plan_write_path` 新增校验错误分支。 |
| 报告更正 | `CONCRETE_EVENT_TYPES` 写「27 个既有类型」（实测基线与当前均为 **28**）；「reason 同样不落日志」需与实测一致；全量/子集读数改为修后实测。 | 本文件：`CONCRETE_EVENT_TYPES` 改为 **28**（数量未变）；「顺带」行补 `_redact_write_result` 校验错误收敛（`model/response`/`tool/call` 由 `_redact_plan_arguments` 脱敏，`tool/result`/`context/assembled` 由 `_redact_write_result` 收敛）；门禁读数更新为第四轮实测值。 |
| 顺手 ① | `succeeded=false` 的 create 行夹具带 `before`（真实形状没有）。 | `shell/tests/schedule-undo.test.ts`：去掉该夹具的 `before`。 |
| 顺手 ② | 缺 `undone=true` 渲染断言。 | `shell/tests/schedule-card.test.tsx`：补「已撤销态：标签已撤销、行组件不渲染撤销按钮」断言。 |
| 顺手 ③ | update 行撤销白名单详注。 | 本文件「只记录、不修」第 1 条：注明白名单**不含 `refTaskId`**——写了 `refTaskId` 的 update 行撤销不会还原该字段。 |

**撞串时间窗重跑证据**：`TZ=UTC` 下四个真实回合用例（含 `test_real_turn_plan_body_assertion_survives_colliding_expires_at` 的固定时钟）**4 passed**；固定时钟探针显示旧断言 `"14:45" in raw` 为 True——命中的是 `question/asked` 的 `expires_at` 字段（`…T14:45:00+00:00`，即固定时钟 14:15 UTC + 1800s），新断言（剔除 `ts`／`expires_at` 后）为 False。

## 第五轮独立复核修复（M1 非 JSON 收敛过宽 / 顺带 4 项）

| 项 | 问题 | 修复点（file:line） |
| --- | --- | --- |
| M1（中等） | 第四轮引入的 `_redact_write_result` 非 JSON 分支把确认卡写路径上**所有**纯文本结果都改成「入参不合法」：审批被拒（`DENIED_BY_APPROVAL`，「没有获得批准：…」）、`ABORTED_BEFORE_DISPATCH`、`TOOL_CANCELLED`、只读档位 `DENIED_BY_FENCE`、日志写失败都被误标，模型拿错归因。 | `src/mini_harness/loop/turn_loop.py:446` `_redact_write_result`：非 JSON 分支只在内容以 `工具 {name} 的入参不合法` 开头（即 `dispatch.py:93` 的 Pydantic 校验错误文案）时收敛为 `工具 {name} 的入参不合法（确认卡写路径，不回显入参值）`；其余纯文本结果原样返回（内核自产、不含入参值）。真实回合判据 `tests/test_schedule_confirm_card.py::test_real_turn_denied_approval_on_plan_path_keeps_real_reason`：计划行 adopt=false → 凭证不成立回落审批门 → DENIED；断言 `tool/result` outcome=`DENIED_BY_APPROVAL`、content 以「没有获得批准」开头且无「入参不合法」/`input_value`/排班正文；修复前该用例红（实测旧代码返回「入参不合法」），修复后绿。单测同时断言 4 类内核文本原样返回。 |
| 顺带 1 | 报告四处事实更正 | 提交号 `7ca2c17a` → `4c89a1fb`；撞串回归判据行号 → `tests/test_schedule_confirm_card.py:578`；「事件类型既有 14 种」→ **无新增类型**（见下方「事件类型」口径）；撞串叙述改为与实测一致（命中的是 `question/asked.expires_at` = 固定时钟 14:15 UTC + 1800s → `…T14:45:00+00:00`）。 |
| 顺带 2 | 非法形状的确认卡引用（`planId=123`、只带 `planId` 不带 `rowId`）此前不走确认卡写路径脱敏 → `tool/result` 带 `input_value`、`tool/call.arguments` 含计划标题 | `src/mini_harness/loop/turn_loop.py:437` 新增 `_on_plan_write_path(raw)`：**带确认卡引用键**（`"planId" in raw or "rowId" in raw`，不要求两键都是合法字符串）即判定为确认卡写路径；`_redact_plan_arguments`（`:408`）与 `_redact_write_result`（`:446`）改用它。不新增协议面（只是内部判定条件放宽）。判据 `tests/test_schedule_confirm_card.py::test_real_turn_malformed_plan_ref_on_write_still_redacts`（`planId=123` 与只带 `planId` 两条：全事件无标题/时间正文，`planId=123` 的 `tool/result` 为 `TOOL_ARGS_INVALID` 收敛文案；只带 `planId` 的 `tool/call.arguments` 只剩 keep 键）+ 单测断言。 |
| 备注 | 已知边界 | ① 若写调用**完全不带** `planId`/`rowId` 键，则属非确认卡写路径（既有行为不脱敏，2026-12-31 22:0x 澄清口径）；② `_on_plan_write_path` 按**键出现**判定——含 `planId` 或 `rowId` 键但值为 `null` 也算确认卡路径（实测 `tool/call` 只剩 `['planId','rowId']`、排班标题不写日志）；若要覆盖①须改内核字段白名单声明机制（协议面加法，待裁）。 |

### 第六轮复核结案小修（记录层 / 判据，不改实现）

第五轮后第六轮独立复核判 **PASS（无阻塞缺口），任务结案**；随后按复核列出的记录层遗留做了 5 项小修（只改报告 / tasks 措辞与补判据，不改实现行为、不改协议面）：

| # | 遗留 | 处理 |
| --- | --- | --- |
| 1 | 报告撞串判据行号与历史轮次表格行号有偏差 | `tests/test_schedule_confirm_card.py:573` → `:578`（`:103`、`:117`）；同表 `:441`→`:446`、`:449-452`→`:458-461`、`:634`→`:643`（均为当前实测行号）。 |
| 2 | `tasks.md:70`（第 8 节 A 项）写确认卡写路径保留 `reason`，与代码 `turn_loop.py:405`（不含 `reason`）、`design.md:56` 矛盾 | 按代码与 design 口径改 `tasks.md`（只留 `id/planId/rowId/toInbox/expectedVersion`，并注明「写工具入参本就不含 `reason`，非法调用带的 `reason` 文本同样不落日志」）；**未改代码、未改 design.md**（两者本就不含 `reason`，以它们为准）。 |
| 3 | 缺冲突返回码保留的仓内判据（原 `test_schedule_confirm_credential.py:113` 只断言 outcome） | `tests/test_schedule_confirm_credential.py`：在 3 次冲突重试循环内补断言（`SCHEDULE_CONFLICT` / 「已有计划无法覆盖」，再过 `_redact_write_result` 后仍完整）；新增 `test_conflict_409_shapes_keep_code_and_reason_on_plan_path`（409 纯文本 → `SCHEDULE_VERSION_CONFLICT` / `HTTP 409`；legacy `{error:str}` → `SCHEDULE_VERSION_CONFLICT` / 「已有计划无法覆盖」；脱敏后一字不动）。已做坏改法验证：把 JSON 分支压成空信封时两条判据均红。 |
| 4 | 报告「已知边界」只写了「完全不带两键」 | 补第 ② 条：`_on_plan_write_path` 按**键出现**判定，含 `planId` 或 `rowId` 键但值为 `null` 也算确认卡路径（实测 `tool/call` 只剩 `['planId','rowId']`、标题不写日志）。 |
| 5 | 「事件类型仅既有 13 种」措辞 | 改为实质表述「**无新增类型**（全部为既有类型）」，并注明实测：干净确认卡回合（`approval=ask`，计划卡应答 + 凭证写）**15 种**、审批被拒回合 **16 种**（若回合无 `question/*` 或无 `error/fence` 则分别为 14／15 种）。 |

## 第四轮：排班专用 durable 日志核查（2026-12-31 22:0x 澄清口径）

**口径**（22:0x 澄清）：`tool/call` 与 `tool/result` 落内核 durable 日志是正常事件（外部模块能力作为工具被调用、结果回喂模型），不算污染；禁止的是**为排班单独立一种 durable 日志／事件类型**（日志流、落盘文件、审计条目都不行）。读工具 `tool/result` 与非确认卡写路径保持既有行为，不脱敏。

**核查结论：本分支未新增任何排班专用 durable 日志／事件类型／落盘文件／日志流。无需改代码。**

| 核查面 | 证据 |
| --- | --- |
| 事件词表 | `git diff origin/main..HEAD -- src/mini_harness/events/` 为空（`vocabulary.py` 零改动）；`CONCRETE_EVENT_TYPES` 仍为 **28** 个既有类型（基线与当前均为 28，数量未变），无 `schedule/*` 或任何新类型。 |
| 新增事件类型 | 本分支 `src/` diff 中新增的事件类型字面量只有既有 `question/asked`、`question/answered`（确认卡借用提问卡事件，`src/mini_harness/tools/schedule_tools.py:326`、`:344`）；`approval/request` 沿用既有事件并复用 `source/plan_id/row_id` 字段（`turn_loop.py:479-500`）。 |
| 落盘扫描 | `src/` diff 中无新增文件打开／写入（无 `open(` / `write_text` / `mkdir` / `.jsonl` / `.json` 后缀字面量）；`schedule_plan.py` 只 import `time/dataclasses/typing`，纯内存。真实回合 probe：session_dir 只产出既有 `<session_id>.jsonl` 一个文件，**无新增类型**（全部为既有类型）——实测干净确认卡回合（`approval=ask`，计划卡应答 + 凭证写）**15 种**（既有 13 种 + `approval/request`、`approval/response`，凭证据留痕），审批被拒回合 **16 种**（再加 `error/fence`）——若回合里没有 `question/*` 或没有 `error/fence` 则分别为 14／15 种，**全部为既有类型、无新增类型**；jsonl 查不到排班正文。 |
| 计划暂存 | `src/mini_harness/tools/schedule_plan.py`：`PlanStore` 为进程内存 dict，无持久化（无 `pathlib`/`json`/文件 IO import；TTL 1800s、惰性过期、进程结束即销毁）。 |
| 宿主端点 | `src/mini_harness/cli/host.py` 新增 4 条 `schedule-plans` 路由（`:589-603`）全部读写进程内存 `PLAN_STORE` 与 `HostSession.plans` future；不写日志、不落盘（handler `:1644`／`:1691`／`:1720`／`:1735`）。`HostSession.plans` 是内存 dict（`session/host.py:1273`）。 |
| 审批与凭证留痕 | 复用既有 `approval/request` / `approval/response` 与 `question/asked` / `question/answered`；`approval/request` 额外带 `source: "plan_card"`、`plan_id`、`row_id`（引用 id，非排班正文），`question/answered` 只带决策行 `{row_id, adopt, to_inbox}` 与 `opinion`。 |
| 新文件 | `git diff --diff-filter=A --name-only origin/main..HEAD` 新增的代码文件只有 `src/mini_harness/tools/schedule_plan.py`（内存）与两个壳 TS/TSX 文件；无新 `.jsonl`／日志目录／sidecar。 |
| 壳侧 | `shell/src/` diff 无 `localStorage`／`sessionStorage`／`indexedDB`／文件写；计划正文只经 `GET /sessions/{id}/schedule-plans/{plan_id}` 从宿主内存重放。 |

**待裁评估（不在本轮实现）**：`turn_loop.py` 目前对确认卡写路径的脱敏按字段名硬编码（`_SCHEDULE_WRITE_KEEP_KEYS` / `_PLAN_WRITE_TOOLS`）。更干净的形态是内核对 workbench 一无所知、由工具声明「参数/结果里哪些字段不进日志」（工具声明字段），但那会给 `ToolDefinition` 加协议面、触及工具契约，需人裁后再立 change；本轮只记录评估，不动。

## 复核后仍待人裁 / 未跑

- 真实端点验收、UAT（独立代理）、变异一轮、Learning Gate：**未跑**（与复核前一致）。
- e2e（Playwright）：**未跑**（缺 `schedule-workbench` 检出）。
- `PLAN_ROUND_LIMIT`（新 ToolOutcome 词）是否算协议面变更需人审。
- 开 PR 的体积拆分方式（人裁）。

## 复核返工后的提交

返工前 HEAD `d045ad60`。

**第一轮返工提交**（5 项阻塞缺口；均在 `change/schedule-confirm-card`、本地、未 push）：
`66c495bc`（日志脱敏 + 计划行驱动写入 + 真实回合判据）· `fb2d14b7`（凭证缺口判据）· `3abc83e7`（结果态/计划行调整内核支撑）· `0b145161`（plan_card 审批不渲染 + key）· `4c64d037`（结果态接进会话流 + 单行撤销）· `c609f74a`（壳判据）· `c27e7800`（规格/设计/tasks 同步）· `93d30569`（Gate Report 更正与实测）。

**第二轮返工提交**（A 写阶段脱敏 / B 写前完整前像与拒绝撤销 / 中等行时间 / 报告更正）：
`38b61a2c`（内核 A/B：确认卡写路径脱敏扩面 + 写前完整前像快照/已撤销标记 + 宿主 undone 端点 + design/tasks 同步，164 行）· `16c2e9bc`（壳 B：按完整前像还原/缺前像拒绝 + 已撤销态禁用 + 行时间 `mergedTime`，110 行）· `47c9deed`（壳判据：三种行撤销/前像缺失拒绝/已撤销不可重复补偿/行时间合并，296 行）· `d0b92527`（内核判据：显式时间覆盖真实回合全事件无正文、写前完整前像与 undone 端点、PlanStore 前像守卫，388 行）· `9b955aec`（冲突传输层桩给写前 GET 快照回完整条目，19 行）· 本报告更正提交（最后一条）。

**第三轮返工提交**（B1/B2 + 顺带 + 报告）：
`438b3ce1`（壳 B1/B2：create 行只凭 `actual.item_id` 撤销；update 写回前校验前像齐备并只写白名单可写字段，97 行）· `195155c8`（脱敏不留 `reason` + 清理未用常量，4/18 行）· `f0978916`（壳与内核 B1/B2 判据 + reason 判据，107 行）· `8a949ea4`（真实凭证链 create 行结果形状判据，106 行）· `0d77570d`（design/tasks 同步：脱敏不留 reason、B1/B2 口径与 tasks 第 9 节）· 本报告更正提交。

**第四轮复核提交**（脱敏判据墙钟敏感 / 非法入参回显 / 顺手）：
`bd92938e`（内核：`_redact_write_result` 对确认卡写路径校验错误文本收敛为不含入参值；真实回合判据改为按解析后 payload 逐事件检查并剔除 `ts`／`expires_at`，新增撞串回归与非法入参回显判据，230/14 行）· `20f843a7`（壳顺手项：`succeeded=false` create 夹具去 `before`；补 `undone=true` 渲染断言，13/1 行）· `4c89a1fb`（durable 日志核查入报告）· 本报告更正提交。

**第五轮复核提交**（M1 非 JSON 收敛过宽 / 非法形状引用 / 报告顺带）：
`6704438e`（内核：`_redact_write_result` 非 JSON 分支只收敛真正校验错误（按「工具 {name} 的入参不合法」前缀），审批拒绝/取消/围栏/日志写失败原样；`_on_plan_write_path` 改为带引用键判定，非法形状引用同样脱敏，19/10 行）· `d0d12fda`（判据：真实回合审批被拒保留真实原因、非法形状引用脱敏、单测内核纯文本原样，228 行）· 本报告更正提交。

**第六轮复核结案小修提交**（记录层 / 判据，不改实现）：
`576de92f`（判据：冲突返回码保留护栏——3 次冲突重试循环内断言 `SCHEDULE_CONFLICT`/「已有计划无法覆盖」经脱敏后完整；新增 409 纯文本与 legacy 字符串形状的码映射保留测试，90 行）· `e970c479`（记录：tasks.md 第 8 节 A 项对齐代码/design（不含 `reason`）、报告行号 `:578`/`:446`/`:458-461`/`:643`、无新增类型+实测 15/16 种、`_on_plan_write_path` 含 null 值边界、第六轮小修小节，并计 diff 统计）。

**终末 HEAD**：本报告提交本身（`git log -1 --format=%h`；其前 `576de92f` 为第六轮判据提交；功能提交止于 `d0d12fda`（第五轮判据，前一内核修复 `6704438e`））。

总 diff：`git diff --shortstat origin/main..HEAD` 实测 **38 文件 / 6,114 insertions / 32 deletions**（含规格与报告）；每个本地提交 ≤400 行（最大 `d0b92527` 388 行）。
