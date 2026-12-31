# 验证契约

**日期**：2026-12-30 初版；**2026-12-31 按 ADR-0083（`51ae613b`）与当日裁决收敛重写**。proposal 阶段的人审页；通过后进入实现。**本契约不写实现代码。**

## 目标

给日程写入一张**与日程卡同一张**的确认卡（`kind:'schedule'` + `mode:'plan'`）：表格、每行两个独立控件（采纳默认勾选 + 落 inbox 默认关；delete 行只呈现采纳）、三种结果、整批否决 + 引用回复意见 + 重新生成（轮次有上限）、**不展示 A-7 四类信息**、计划正文**进程内存暂存**（不落盘、不进日志、刷新按 `plan_id` 重放）、过期同提问卡但不持久化（进程结束即销毁、惰性判定、无独立定时器）、每行映射到一次写入 API 调用；审批门**消费确认卡凭证**（ADR-0083）。不改 11 契约 / ADR-0082 / 08 契约 / 原型；不新造事件类型。

## 可观察行为

1. 卡片是 `kind:'schedule'` 的 `mode:'plan'`（同一张卡）、行内两个独立控件默认值、无 A-7 / 无摘要 / 无 planId / 无意见框 / 无长按拖动（seam ② + shell `vitest`）
2. 逐行三种结果落到「零调用 / 落 inbox / 直写」，映射一条一次调用（seam ② + ⑥）
3. 整批否决整批零写入、意见非必填（引用回复）、轮次有上限且换 `plan_id` 绕不过、到上限 `PLAN_ROUND_LIMIT`（seam ② + ⑥）
4. 计划正文只存进程内存（不落盘、不进日志）、刷新按 `plan_id` 重放、进程结束立刻过期、过期惰性判定无独立定时器、过期只留「重新生成」（seam ② + ④ + ⑥）
5. 凭证：卡片覆盖的写不重复提问；未采纳 / 整批否决 / 过期 / 伪造引用 / 重复消费 / 跨会话 / 未带引用一律照常提问；`read-only` 沙箱不绕（seam ② + ⑥）
6. 冲突按 workbench 返回码：同 intent 调整重试复用同一凭证、不回落审批门、不整批中止；越界（换目标／换操作类型／改落 inbox）回落审批门；重试上限 3；结果回卡可见（seam ② + ⑥）
7. 壳：计划态无「已排期／已改期」、保留「调整时间／去日程」；执行后只有单行「撤销」、无「撤销整批」；表头三态开关 + 文字描述、`data-sp-all-inbox` / `data-sp-all-local` 接上线；带 `source: "plan_card"` 的 `approval/request` 不渲染成审批条；同一时刻只展示队首（shell `vitest`）
8. 不新造事件类型（词表 26+6 不变）；`toInbox` 缺省不改变现状、适配层未落地不降级（seam ② + ④）

## 判据（seam 映射 + 证据等级）

| # | 判据 | 证据等级 |
| --- | --- | --- |
| 1 | seam ②：0 行 / 51 行 / `rowId` 重复 / `reason` 空 → `TOOL_ARGS_INVALID` 且不登记计划；合法两行 → `defaults == {adopt: true, to_inbox: false}`、每行展示只含目标／项目／操作／时间（无 state/schema/context/reason 文档区）；`round == 1`、`max_rounds == 3`、`expires_at` 存在（签发 + 1800s）；日志 `question/asked` 带 `kind: "schedule-plan"` 且**不含行正文**；shell `vitest` 渲染 `mode:'plan'` 卡（同一 `kind:'schedule'`）、两控件默认值、delete 行单控件、无 A-7／无摘要／无 planId／无意见框 | 跑到 |
| 2 | seam ② + ⑥：三行 `adopt = true/false/true` → 恰好两次写入调用；`adopt=true` + `to_inbox=true` → 写入后 `plainDate` 为空；`adopt=true` + `to_inbox=false` → `plainDate` 等于 `write` 值；`adopt=false` 零调用；单行失败不阻断后续 | 跑到 |
| 3 | seam ② + ⑥：三行全勾 + `reject_all=true` → 零写入调用、回传 `reject_all=true` + `round`（`opinion` 可为空）；连续三次整批否决 → 第三次 `PLAN_ROUND_LIMIT`；换内容新计划仍 `round == 3`；成功提交后下一张 `round == 1` | 跑到 |
| 4 | seam ② + ④ + ⑥：`GET /sessions/{id}/schedule-plans/{plan_id}` 返回正文（只存内存）；日志无计划正文；刷新重放同一卡；进程（内存）清空后 `GET` 404 → 过期只读态；过期惰性（读/应答/执行/渲染比较 `expires_at`，无独立定时器）；过期后提交 `410`、凭证全失效、只留「重新生成」 | 跑到 |
| 5 | seam ② + ⑥：覆盖的写 → 不提问 + `approval/request` 带 `source: "plan_card"` / `plan_id` / `row_id` + `approval/response{decision: "APPROVED"}`；未采纳 / 整批否决 / 过期 / 伪造引用 / 重复消费 / 跨会话 / 未带引用 → 照常提问；`read-only` → `DENIED_BY_FENCE` | 跑到 |
| 6 | seam ② + ⑥：冲突码后同 intent 调整重试 → 仍 `APPROVED`（不提问）、结果回卡可见；越界（换目标／换操作类型／改落 inbox）→ 回落审批门；重试第 4 次 → 回落；成功行不重跑 | 跑到 |
| 7 | shell `vitest`：计划态无「已排期／已改期」、有 调整时间／去日程；结果态有单行撤销、无「撤销整批」；表头三态开关 + 文字描述 + `data-sp-all-inbox` / `data-sp-all-local` handler 已接；`source: "plan_card"` 的 `approval/request` 不渲染审批条；同一时刻只展示队首；提交体与操作一致 | 跑到 |
| 8 | seam ② + ④：`is_known_type` 词表 26+6 不变（无新类型）；`toInbox` 缺省不改变现状；`toInbox=true` + 显式 `plainDate` → `plainDate` 为空；`schedule_delete_item` 传 `toInbox` → `TOOL_ARGS_INVALID`；适配层不支持 → 结构化失败 `retryable=false` 且 `plainDate` 原值不变 | 跑到 |
| 边界 | `openspec validate schedule-write-confirm-card --strict` 通过；**不修改** 11 契约 / ADR-0082 / 08 契约 / 原型 HTML（实测 `git diff` 为空）；周例扫码 | 读到 |

## 坏法清单（变异种子）

1. `to_inbox` 默认 `true`（推翻「落 inbox 默认关」）
2. 未采纳（`adopt=false`）的行仍被写入
3. 整批否决后仍执行已勾选的行
4. 空意见被拒 400（推翻「意见走引用回复不强制必填」）
5. 轮次计数按 `plan_id` 算，换计划内容即可无限重生成
6. 到轮次上限后仍再发一张卡片
7. 伪造的 `planId` / `rowId` 被判定 `APPROVED`（信任工具入参而非内存/日志）
8. 同一行被消费两次（缺消费记录校验）
9. `toInbox=true` 在适配层未落地时静默降级为带 `plainDate` 的直写
10. 卡片展示 A-7 四类信息 / 卡片头出现批次摘要 / 渲染 `planId`
11. 表头改成两个独立按钮（`data-sp-all-inbox` / `data-sp-all-local` 未接上线）
12. 「撤销整批」入口 / 计划态显示「已排期」／已改期
13. 计划正文落进会话事件日志（违反 11 §1）
14. 新增事件类型（词表 26+6 被改）
15. 独立定时器主动把计划判过期（非惰性）
16. 进程结束未立即过期 / 刷新后不从内存重放
17. 预读失败仍发卡
18. 问不到人时以「默认采纳」当作答复执行
19. 单行失败中断整批
20. 壳把带 `source: "plan_card"` 的 `approval/request` 渲染成待审批条
21. 确认卡引用绕过沙箱 `read-only` 轴
22. 冲突调整重试回落逐条审批门 / 整批中止 / 越界仍放行

## 不验什么

- 适配层实现、core 副本补丁 P1–P7、SSE / epoch / revision / undo / redo 语义（11 契约与 ADR-0082）。
- workbench 侧 proposals / approve / reject / `X-Schedule-Actor: ai`（P6 不启用）；壳收件箱「待确认区」不恢复、undo 栈不动（11 §7 方案 A）。
- `schedule_tools.py` 现状 `X-Schedule-Actor: ai` 与 `/api/proposals` 的偏差（归适配层 / 工具对齐 change）。
- 收件箱条目在 workbench 侧的挑选与展示（本 change 只保证写入时省略 / 清除 `plainDate`）。
- 部分否决（只到整批）；整批撤销 / 批量 undo；长按拖动；卡片内意见输入框。
- 计划正文持久化（不落盘；进程结束即销毁）。
- `refTaskId` 写入方（mini 任务账本在 10 路线图是 P3，未落地）。

## 待裁决

**已裁（2026-12-31，用户）**：确认卡同一张卡（`kind:'schedule'` + `mode:'plan'`）；采纳默认勾选 + 落 inbox 默认关；不展示 A-7 四类信息；表头三态开关 + 文字描述、`data-sp-all-inbox` / `data-sp-all-local` 接上线；无意见输入框、无长按拖动；撤销只做单行；不做 mini 侧预检，冲突按 workbench 返回码、同 intent 调整重试；计划正文进程内存暂存（不落盘、不进日志、刷新按 `plan_id` 重放）；过期同提问卡但不持久化（进程结束即销毁、惰性判定、无独立定时器）；不新造事件类型。
**遗留（待人审，不阻塞）**：ADR-0083 O-6 的建议读法（A-7 四类信息保留给非确认卡路径的逐条审批门）——本 change 按此实现，若人审否决再改。

## Attention（交付前证据审计）

**本轮（2026-12-31）**：按收敛口径落规格 + 最小实现；门禁读数（tsc / vitest / pytest / `openspec validate --strict`）见提交说明与 `docs/verification/schedule-write-confirm-card-report.md`。**实现阶段必须**：真实端点验收、UAT（独立代理）、变异一轮（种子见坏法清单）、Learning Gate。未验项（适配层未落地、真实端点未跑、UAT 未跑、变异未跑）在报告中如实列出，不伪造。
