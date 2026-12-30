# 验证契约

**日期**：2026-12-30。proposal 阶段的人审页；通过后进入实现。**本契约不写实现代码。**

## 目标

给日程写入计划一张会话内确认卡：表格、每行两个独立开关（默认全选；delete 行只呈现「是否采纳」）、三种结果、全盘否定 + 意见 + 重新生成（轮次有上限）、每行展示 A-7 四类信息、每行映射到一次写入 API 调用；并写清它与 mini 既有审批门的关系（同一张卡）。不改 `ask_user` 与 `question/*` 既有形状，不改适配层，不恢复壳「待确认区」，不新建 proposals 线。

## 可观察行为

1. 卡片载荷齐备且两列默认全选（seam ②）
2. 逐行三种结果落到「零调用 / 落 inbox / 直写」，映射是一条一次调用（seam ② + ⑥）
3. 全盘否定整批零写入、意见必填、轮次有上限且换 `plan_id` 绕不过（seam ② + ⑥）
4. 问不到人 / 预读失败 / 超时都整批不执行，不伪造答案（seam ② + ⑥）
5. 卡片覆盖的写调用不重复提问；未覆盖 / 未采纳 / 全盘否定 / 伪造引用 / 重复消费一律照常提问（seam ② + ⑥）
6. `toInbox` 缺省不改变现状；适配层未落地时不降级为直写（seam ②）
7. 壳渲染表格与两列开关、不新增面板页、卡片覆盖的审批请求不渲染成审批条（shell `vitest`）

## 判据（seam 映射）

| 行为 | 判据 | 证据等级 |
| --- | --- | --- |
| 1 | seam ②：0 行 / 51 行 / `rowId` 重复 / `reason` 空 → `TOOL_ARGS_INVALID` 且日志无 `schedule/plan_asked`；合法两行 → 一条 `schedule/plan_asked`，`defaults == {adopt: true, to_inbox: true}`，`round == 1`，`max_rounds == 3`，每行 `state` / `schema` / `context` / `reason` 四键非空 | 跑到 |
| 2 | seam ② + ⑥：三行 `adopt = true/false/true` → 恰好两次写入调用；`adopt=true` + `to_inbox=true` → 写入后 `plainDate` 为空；`adopt=true` + `to_inbox=false` → `plainDate` 等于 `write` 值；`adopt=false` + `to_inbox=true` → 零调用；第 2 行失败时第 1、3 行照常执行 | 跑到 |
| 3 | seam ② + ⑥：三行全勾 + 全盘否定 → 零写入调用、`reject_all=true` 与 `opinion` 回传；空 / 纯空白意见 → `400` 且卡片保持未决；连续三次全盘否定 → 第三次工具结果 `PLAN_ROUND_LIMIT`、日志 `schedule/plan_asked` 恰好 3 条；换内容的新计划仍 `round == 3`；中间一次 `reject_all=false` 后下一张卡片 `round` 回到 1（`round` = 1 + 连续全盘否定次数），该张再被全盘否定后下一张为 2 | 跑到 |
| 4 | seam ② + ⑥：预读失败 → `NETWORK_ERROR`、无 `schedule/plan_asked`、未提问；无人应答超时 → `QUESTION_UNAVAILABLE`、无 `schedule/plan_answered`、零写入；无问答门的会话 → 同样 `QUESTION_UNAVAILABLE`，不以「默认全选」当作答复 | 跑到 |
| 5 | seam ② + ⑥：卡片覆盖的写调用 → 不提问 + 一条 `schedule/plan_consumed`；未采纳 / 全盘否定 / 伪造 `planId` / 不存在的 `rowId` / 第二次消费同一行 / 未带引用 → 照常提问；`read-only` 沙箱下带合法引用仍 `DENIED_BY_FENCE` | 跑到 |
| 6 | seam ②：不带 `toInbox` 时行为与加参数前逐项相同；`toInbox=true` + 显式 `plainDate` → 写入后 `plainDate` 为空；`schedule_delete_item` 传 `toInbox` → `TOOL_ARGS_INVALID`；适配层不支持时 → 结构化失败 `retryable=false` 且 `plainDate` 原值不变 | 跑到 |
| 7 | shell `vitest`：表格 + 两列开关默认勾选 + 每行四类信息可见；提交体与人的操作一致；空意见不可全盘否定；delete 行只一个开关；`source: "plan_card"` 的 `approval/request` 不出现审批条；三种收口（`schedule/plan_answered` / `QUESTION_UNAVAILABLE` / `PLAN_ROUND_LIMIT`）后卡片不可交互；两张未应答卡片只展示先出现的一张；无新增面板页或新路由 | 跑到 |
| 边界 | 词表：新增 `schedule/plan_asked` / `schedule/plan_answered` / `schedule/plan_consumed` 后 `is_known_type` 为真，既有 28 个具体类型与 `error/*` 行为不变；`approval/response` 仍落盘且 `decision == "APPROVED"` | 读到 |

## 坏法清单（变异种子）

1. 有一列默认不勾选（例如 `to_inbox` 默认 `false`），悄悄改变默认行为
2. 未采纳（`adopt=false`）的行仍被写入
3. 全盘否定后仍执行已勾选的行
4. 空意见 / 纯空白意见被接受为全盘否定
5. 轮次计数按 `plan_id` 算，换计划内容即可无限重生成
6. 到轮次上限后仍再发一张卡片
7. 伪造的 `planId` / `rowId` 被判定 `APPROVED`（信任工具入参而非日志）
8. 同一行被消费两次（缺 `schedule/plan_consumed` 校验）
9. `toInbox=true` 在适配层未落地时静默降级为带 `plainDate` 的直写
10. `toInbox=true` 与显式 `plainDate` 冲突时以 `plainDate` 为准（人勾的落 inbox 失效）
11. 预读失败仍发出缺信息的卡片
12. 问不到人时以「默认全选」当作答复执行
13. 单行失败中断整批（后面已授权的行不执行）
14. 壳把带 `source: "plan_card"` 的 `approval/request` 渲染成待审批条
15. 壳新增独立面板页承载卡片
16. 确认卡引用绕过沙箱 `read-only` 轴
17. 改 `ask_user` / `question/*` 既有形状来承载表格（扩大旧名词外延）

## 不验什么

- 适配层实现、core 副本补丁 P1–P7、SSE / epoch / revision / undo / redo 语义（11 契约与 ADR-0082）。
- workbench 侧 proposals / approve / reject / `X-Schedule-Actor: ai`（P6 不启用）；壳收件箱「待确认区」不恢复、undo 栈不动（11 §7 方案 A）。
- `schedule_tools.py` 现状仍发 `X-Schedule-Actor: ai` 并读 `/api/proposals` 的偏差（归适配层 / 工具对齐 change）。
- 收件箱条目在 workbench 侧的挑选与展示（本 change 只保证写入时省略 / 清除 `plainDate`）。
- 部分否决（契约面只要求整批否决，本 change 定为只到整批）。
- `refTaskId` 写入方（mini 任务账本在 10 路线图是 P3，未落地）。

## 待裁决

design §9.1 的 2 项（**本提案不自行改判**）：① 审批门消费确认卡结论的机制（须立 ADR + 人裁；否决则按 design §5 路径 Y 或 X 替换 `specs/fences/spec.md` 那条 Requirement）；② 卡片载荷落会话事件日志与「排班数据不进会话事件日志」硬规则的读法。

**已定（Bunny 2026-12-30 裁，用户可推翻）**：③ delete 行只呈现「是否采纳」（落 inbox 的映射是省略 / 清除 `plainDate`，删除没有该字段）；④ UAT 骨架放 `docs/verification/schedule-write-confirm-card-uat.md`，本目录 `uat.md` 改为指针；⑤ `inbox` / `toInbox` 形状不算改 11 §2（A-8 已裁「写入 API 增加可选参数」，形状属落地），实现阶段在 11 §2 补一句参数说明即可。

## Attention（交付前证据审计）

- **本轮（proposal 阶段）**：只落规格与验收骨架，未实现、未跑门禁、未跑真实端点；`openspec validate schedule-write-confirm-card --strict` 的读数见提交说明。**实现阶段必须重填本段**：门禁四道原文读数、`openspec validate --all --strict`、真实端点记录、变异杀死率、判据是否被放宽、判据 ↔ 规格覆盖缺口。
