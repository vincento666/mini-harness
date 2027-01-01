# schedule-write-confirm-card：tasks

> **状态（2026-12-31）**：按 ADR-0083（`51ae613b`）与 2026-12-31 裁决收敛后进 apply；每个任务是一个 red → green 单切片，括号里是它测的 seam；**不新增 seam**（落既有 seam ② 工具契约与 ⑥ CLI 黑盒，壳判据落 shell `vitest`）。
> **已裁（不再待人裁）**：确认卡同一张卡（`kind:'schedule'` + `mode:'plan'`）、采纳默认勾选 + 落 inbox 默认关、不展示 A-7 四类信息、表头三态开关 + 文字描述、无意见框、无长按拖动、单行撤销、冲突按 workbench 返回码同 intent 调整重试、计划正文进程内存暂存（不落盘、不进日志、刷新重放）、过期同提问卡但不持久化（进程结束即销毁、惰性判定、无独立定时器）、不新造事件类型。

## 0. 开工前置

- [x] 0.1 人审通过 ADR-0083 第三轮修订；2026-12-31 16:48 / 16:53 / 16:55 / 18:3x 裁决已落实为 spec 的 SHALL + Scenario（本目录 `specs/`）
- [x] 0.2 记录凭证核验落点（ADR-0083 §3.2 留白）：**mini 审批门一侧的派发前凭证核验**（`dispatch.py` `NEEDS_APPROVAL` 分支调 `schedule_plan` 内存存储核验；不是适配层、不是 workbench core）
- [x] 0.3 记录 TTL 与重试上限：**TTL = 1800s**；**每行单次计划内合计最多 3 次尝试（含首次）**
- [x] 0.4 确认写域与分支：只在隔离工作树内改；不改 11 契约 / ADR-0082 / 08 契约 / 原型 HTML；不恢复壳「待确认区」；不新建 proposals 线；不动壳 undo 栈
- [x] 0.5 对齐边界：写操作仍 `mutates=True`、`judge_fence` 仍 `NEEDS_APPROVAL`；不新造事件类型（词表 26+6 不变）；`schedule_tools.py` 现状 `X-Schedule-Actor: ai` / `/api/proposals` 偏差归适配层 / 工具对齐 change，本 change 不顺手改

## 1. 计划存储（进程内存 · 惰性过期 · TTL）

- [x] 1.1 red：`schedule_plan` 内存存储按 `plan_id` 取回正文、TTL=1800s、`is_expired` 惰性判定；进程清空后取不到（过期）（seam ② + ④）；green：内存存储模块
- [x] 1.2 red：`schedule_confirm_write_plan` 入参校验（0 行 / 51 行 / `rowId` 重复 / `reason` 空 → `TOOL_ARGS_INVALID`，不登记计划）（seam ②）；green：入参模型与校验
- [x] 1.3 red：发卡只登记内存 + 落 `question/asked`（`kind: "schedule-plan"`，带 `plan_id` / `round` / `expires_at`，**不含行正文**），每行展示字段（目标／项目／操作／时间）；**无 A-7 四类信息**；默认 `{adopt: true, to_inbox: false}`（seam ② + ④）；green：工具实现 + 预读
- [x] 1.4 red：预读 `GET /schedule/state` 失败 → 结构化失败 `NETWORK_ERROR`（`retryable=true`）、不登记计划、不提问（seam ②）；green：预读失败路径

## 2. 应答、轮次、整批否决与过期

- [x] 2.1 red：宿主端点 `POST /sessions/{session_id}/schedule-plans/{plan_id}`（`202` / `404` 不存在或重复应答 / `410` 过期）与 `GET` 重放端点（`200` / `404`）（seam ⑥）；green：端点 + 内存解析
- [x] 2.2 red：整批否决整批零写入（含已勾选）、意见可为空（不强制必填）；轮次按连续 `reject_all=true` 链、换 `plan_id` 不绕、到上限回 `PLAN_ROUND_LIMIT`（seam ② + ⑥）；green：轮次计数与上限
- [x] 2.3 red：问不到人 / 超时 / 宿主停止 / 门不可用 → `QUESTION_UNAVAILABLE`、整批不执行、不伪造答案（seam ② + ⑥）；green：等待与失败路径
- [x] 2.4 red：过期惰性判定（读 / 应答 / 执行 / 渲染比较 `expires_at`；无独立定时器）→ `plan → expired`、凭证全失效、只留「重新生成」（seam ② + ④）；green：惰性过期
- [x] 2.5 red：词表 26+6 不变、**不新造事件类型**；`question/answered` 带 `plan_id` + 决策（seam ④）；green：沿用既有事件类型

## 3. 审批门凭证消费（ADR-0083 §3）

- [x] 3.1 red：卡片覆盖的写调用（带 `planId` + `rowId`、`adopt=true`）不重复提问、审批门返回 `APPROVED` 并留消费记录（seam ② + ⑥）；green：派发前凭证核验（`dispatch.py`）
- [x] 3.2 red：未采纳 / 整批否决 / 过期 / 伪造引用 / 重复消费 / 未带引用 六种情形照常提问或行为不变（seam ② + ⑥）；green：核验失败一律回落提问路径
- [x] 3.3 red：`read-only` 沙箱下带合法引用仍 `DENIED_BY_FENCE`（引用不绕沙箱轴）（seam ②）；green：沙箱轴判定顺序不变
- [x] 3.4 red：`approval/request` 载荷带 `plan_id` / `row_id` / `source: "plan_card"`；`approval/response` 仍落盘且 `decision == "APPROVED"`（seam ④）

## 4. 写入映射、inbox 参数与冲突调整重试

- [x] 4.1 red：三种结果落到「零调用 / 省略或清除 `plainDate` / 带 `plainDate` 直写」；`toInbox` 缺省不改变现状（seam ②）；green：写工具接受 `toInbox`（缺省 `false`）
- [x] 4.2 red：`toInbox=true` 与显式 `plainDate` 同传以 `toInbox` 为准；`schedule_delete_item` 传 `toInbox` → `TOOL_ARGS_INVALID`（seam ②）
- [x] 4.3 red：适配层未落地时不降级（结构化失败 `retryable=false`）（seam ②）；green：不降级规则
- [x] 4.4 red：冲突（workbench 返回码）后同一 intent 内调整重试复用同一凭证（不回落审批门、不整批中止）；越界（换目标／换操作类型／改落 inbox）回落审批门；重试上限 3 次；已成功行不重跑；结果回卡可见（seam ② + ⑥）
- [x] 4.5 red：单行失败不阻断后续行、串行执行、逐条结果如实回报（seam ② + ⑥）

## 5. 壳渲染（shell `vitest`）

- [x] 5.1 red：同一张 `kind:'schedule'` 卡片 `mode:'plan'` 渲染；两行两个独立控件、采纳默认勾选、落 inbox 默认关；delete 行只一个控件并标注「删除无收件箱落点」（shell `vitest`）
- [x] 5.2 red：卡片不展示 A-7 四类信息、卡片头无批次摘要、`plan_id` 不渲染、无计划级理由、无意见输入框、无长按拖动；表头三态 inbox 开关 + 文字描述，`data-sp-all-inbox` / `data-sp-all-local` 接上线（shell `vitest`）
- [x] 5.3 red：提交体与人的操作一致；整批否决（意见非必填）；带 `source: "plan_card"` 的 `approval/request` 不渲染成审批条（shell `vitest`）
- [x] 5.4 red：计划态不显示「已排期／已改期」、保留「调整时间／去日程」；执行后行内只有单行「撤销」、无「撤销整批」（shell `vitest`）
- [x] 5.5 red：过期只留「重新生成」；倒计时按服务端 `expires_at` 只显示；刷新按 `plan_id` 从内存重放；成员会话只读（shell `vitest`）

## 6. 收尾

- [ ] 6.1 真实端点验收（记录 `docs/verification/schedule-write-confirm-card-real-endpoint.md`；适配层未落地时只验 `toInbox=false` 路径与不降级规则，`toInbox=true` 记为未验）
- [ ] 6.2 UAT 验收（独立代理跑与独立判决，非实现者；场次手册 `docs/verification/schedule-write-confirm-card-uat.md`，本目录 `uat.md` 只是指向它的指针）
- [ ] 6.3 变异测试一轮（记录 `docs/verification/schedule-write-confirm-card-mutation.md`；种子见 `verification-contract.md` 坏法清单）
- [ ] 6.4 Learning Gate：可复用教训写进 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`
- [ ] 6.5 归档时 sync delta 进主规格（新建 `openspec/specs/schedule-write-confirm-card/`，`web-shell` 与 `fences` 合入各自主规格），重跑 `openspec validate --all --strict`，不手改主规格假绿

## 7. 复核返工（5 项阻塞缺口）

- [x] 7.1 计划正文不进日志：事件写入侧脱敏 `schedule_confirm_write_plan` 的 `rows`（`turn_loop.py` `_redact_plan_arguments` / `_redact_plan_blocks`，含 `model/response.tool_calls` / `blocks`、`model/attempt.partial_blocks`、`tool/call` 的 `arguments`）；写工具改为按 `planId`+`rowId` 从内存计划行驱动写入（`schedule_tools.py` `_Schedule._write`）；真实回合判据 `tests/test_schedule_confirm_card.py::test_real_turn_log_has_no_plan_body`
- [x] 7.2 结果态接进会话流：`question/answered` → transcript `schedule-result` 行 → `ScheduleResultView` / `ScheduleResultCard`（实际写入 + 差异「已按冲突调整」+ 单行撤销）；计划态「调整时间」回写宿主（`PATCH /sessions/{id}/schedule-plans/{plan_id}/rows/{row_id}`）；单行撤销=壳对单条已写入行的补偿写（服务端权威 undo P2 由适配层后续 change 承接，已写入主 spec 实现注记）
- [x] 7.3 冲突重试 / 越界判据补全：`tests/test_schedule_confirm_credential.py`（同 intent 调整重试仍 APPROVED、3 次上限、越界回落、未采纳 / 整批否决 / 跨会话回落）；结果文案改按「计划值 vs 实际值」差异判定（`core/schedule-card.ts` `planRowChanged` / `actualTimeLabel`）
- [x] 7.4 `source: "plan_card"` 的 `approval/request` 不渲染成审批条（`core/pending.ts` / `core/phases.ts`）+ 判据（`shell/tests/schedule-card.test.tsx`）
- [x] 7.5 `ScheduleCard` 按 `plan_id` 设 key（`Composer.tsx`）+ 判据（切计划后状态不串）

## 8. 第二轮复核返工（A 写阶段日志脱敏 / B 写前完整前像与拒绝撤销）

- [x] A 写阶段日志脱敏扩面：三个写工具在确认卡路径（`planId`+`rowId` 齐备）只留 `id/planId/rowId/toInbox/expectedVersion`（不含 `reason`——写工具入参本就不含它，非法调用带的 `reason` 文本同样不落日志；显式时间覆盖与同值 body 一律不落日志）；`tool/result` 的 `item` 回显在该路径收敛为只留 `id`（`turn_loop.py` `_redact_write_result`）；带显式时间覆盖（冲突重试形状）的真实回合判据 `tests/test_schedule_confirm_card.py::test_real_turn_explicit_time_override_log_has_no_schedule_body`；读工具 `tool/result` 整份排班属 `origin/main` 既有行为，不改，记报告 debt
- [x] B 写前完整前像：写工具在 update / delete 前做只读 `GET /api/items/{id}` 快照记入进程内存（`schedule_tools.py` `_Schedule._snapshot_before`、`schedule_plan.py` `set_before` / `result_of` 带 `before` / `undone`）；不做冲突预检；create 行无前像可存
- [x] B 拒绝撤销：壳 `undoSchedulePlanRow` 前像缺失／不完整 → 拒绝并明确提示（不写 null／默认值）；有前像则 update 按完整前像写回、delete 按前像重建；判据 `shell/tests/schedule-undo.test.ts`（create / update / delete / 前像缺失 / 前像不完整 / 未写入行）
- [x] B 已撤销态：`POST /sessions/{session_id}/schedule-plans/{plan_id}/rows/{row_id}/undone`（`cli/host.py` `_post_schedule_plan_row_undone`、`schedule_plan.py` `mark_undone`，已撤销/未写入 409）；结果态卡片按钮禁用 + 「已撤销」、再次调用不发写请求；判据 `tests/test_schedule_confirm_card_http.py::test_host_plan_undone_endpoint_marks_once` 与 `shell/tests/schedule-undo.test.ts`
- [x] 中等：计划卡行时间不显示「待定」——delete 行与只改时段的 update 行按 before+after 合并（`core/schedule-card.ts` `mergedTime`，`ScheduleCard.tsx` 行时间用它）；shell 测试 fixture 的 `after: null` 改成内核一致的 `after: {}` 并补只改时段行

## 9. 第三轮独立复核返工（B1 create 行撤销 / B2 update 前像不完整 / 顺带）

- [x] B1 create 行单行撤销只凭 `actual.item_id` 删除该条、**不要求 before**（`shell/src/stores/app.ts` `undoSchedulePlanRow`：before 校验移到 update/delete 分支）；测试夹具改真实形状（无 before）+ 真实凭证链（`approval="ask"`）判据 `tests/test_schedule_confirm_card_http.py::test_real_credential_chain_create_row_has_actual_id_without_before`（`result_of` 有 `actual.item_id`、无 before 键、undone=false；宿主 undone 200）
- [x] B2 update 行写回前校验前像齐备（`core/schedule-card.ts` `updateBeforeMissing`：kind/title/projectId/status 非空 + 时间对成对）→ 不齐备拒绝并提示（不 PUT、不标 undone）；写回体只写 workbench PUT 白名单可写字段（`updateUndoPatch`：前像有值写回；前像无值但 `write ∪ actual` 写动过的字段显式 null 清空；没写动过的不带键）；判据 `shell/tests/schedule-undo.test.ts` 两条
- [x] 顺带：`turn_loop._SCHEDULE_WRITE_KEEP_KEYS` 去掉 `reason`（写工具入参不含 reason；非法调用带 reason 也不落日志）；删未用常量 `_SCHEDULE_WRITE_BODY_KEYS`；判据 `tests/test_schedule_confirm_card.py::test_redact_plan_arguments_drops_reason_on_plan_write_path`
- [x] 报告：提交数/行数/终末 HEAD 更正；只记录不修三条（撤销写回体与真实 workbench 字段严格性 / `approval="auto"` 边界 / 快照 GET 失败后该行不可撤销）
