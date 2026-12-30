# schedule-write-confirm-card：proposal

> 基线 `origin/main@17a81158`。**只写规格与验收口径，不含实现代码**；不改 `src/`、`tests/`、`shell/`、`schedule-workbench`。依据：`docs/agent-team/11-schedule-adapter-contract-2026-12-30.md` §1 / §7.1 / §8（A-7、A-8）、`docs/adr/0082-schedule-adapter-node-process-with-vendored-core.md` §2.2 / §4、`docs/agent-team/08-schedule-fusion-contract.md`。

## 术语

- **确认卡**：日程管理助手在会话里发出的「选择类询问消息卡片」，一批日程写入计划一张，形态同 mini 现有审批卡片。
- **行**：卡片表格里的一条日程写入（`create` / `update` / `delete`）。
- **两个开关**：行内互相独立的「是否采纳」与「是否落 inbox」，默认都勾选；`op` 为 `delete` 的行只呈现「是否采纳」（D-10，已裁）。
- **全盘否定**：人填意见、整批作废（含已勾选的），agent 依意见重新生成新卡，新卡重新走勾选。
- **适配层**：ADR-0082 的 Node 适配进程 + workbench core 可改副本（尚未实现）。

## Why

1. A-8 已裁（2026-12-30 23:16）：确认入口是会话里的一张消息卡片；表格、每行两个独立开关、默认全选、三种结果、全盘否定 + 意见 + 重新生成；卡片即 mini 审批门在日程写入上的呈现，每条必须展示 A-7 四类信息。
2. **现状承载不了**（measured）：审批卡是 per-tool-call、二元 `approve|deny`、在派发前触发（`dispatch.py:147-172`）；问答卡是一个问题 + 字符串选项 + 字符串答案（`assistant.py:28-59`、`shell/src/core/pending.ts:41-47`、`Composer.tsx:493-520`、`controller.ts:216-228`）。两者都承载不了「N 行 × 2 个独立开关 + 意见 + 整批否决」。
3. **A-7 现状缺口是卡片前置**（11 §7.1，measured）：审批载荷只有 `step_id` / `tool_call_id` / `name` / `arguments`（`turn_loop.py:394-405`）；`schedule_*` 未覆写 `approval_detail()`（`schedule_tools.py:79-122`），审批 `question` 是空串；壳只渲染工具名与 `approvalTarget()`，对 schedule 参数返回 `null`。四类信息当前拿不到。
4. 写操作仍 `mutates=True` 走 mini 既有审批门（11 §1 硬规则）；决策、规划、提案全部在 mini 侧。

## What Changes

1. **新增一种卡片类型**（D-1）：新工具 `schedule_confirm_write_plan`（`mutates=False`、复用 `ask_user` 能力位）；新事件 `schedule/plan_asked` / `schedule/plan_answered` / `schedule/plan_consumed`；新宿主端点 `POST /sessions/{session_id}/schedule-plans/{plan_id}`；壳 pending 位新卡片。不新增独立面板页。
2. **两列开关默认全选**；逐行三种结果：未采纳＝不执行（不写入）；采纳且落 inbox＝生成收件箱条目，由人在 workbench 自带 inbox 挑落点；采纳但不落 inbox＝直接落盘写入。
3. **全盘否定**：意见必填非空（D-5），整批作废（含已勾选），agent 依意见重新生成新卡；同一会话连续全盘否定最多 2 次，第 3 张卡为最后一轮（D-6）。
4. **每行展示 A-7 四类信息**（状态 / schema / 上下文 / 改动理由）；工具发卡前用现有 `GET /schedule/state` 预读组装；预读失败则不发卡（审批门不成立）。
5. **每行到写入 API 的映射＝一条一次调用**（D-3）：`adopt=true` 的行各自调一次 `schedule_create_item` / `schedule_update_item` / `schedule_delete_item`，串行，失败不阻断后续行；写工具新增可选 `toInbox`（缺省 `false`，不改变现状），适配层请求体新增可选 `inbox`（A-8 已裁参数，映射＝省略 / 清除 `plainDate`）。
6. **卡片与审批门：同一张卡**（D-2）：写调用仍 `mutates=True` 仍过审批门；带确认卡引用（`planId` + `rowId`）的写调用由审批门消费该行结论、不再另问；未被卡片覆盖的写调用照常问。
7. **A-7 补法归属定死**（D-7）：工具侧组装（覆写 `approval_detail()`、新增 `reason` 参数、发卡前预读）+ 审批载荷 / 壳渲染扩展；适配层只做只读预检。
8. 只改规格：`specs/schedule-write-confirm-card/`（新 capability）+ `specs/web-shell/` + `specs/fences/` 三份 delta。

## 明确不做

- 不写实现代码；不改 `src/`、`tests/`、`shell/`、`schedule-workbench`。
- 不实现适配层；不新增批量写端点；不改 11 §2 其它行。
- 不恢复壳收件箱「待确认区」、不新建 proposals 线、不动壳 undo 栈（11 §7 方案 A 不变）。
- 不启用 workbench 侧 proposals 列表 / approve / reject / `X-Schedule-Actor: ai`（P6）。
- 不改 `ask_user` 与 `question/*` 的既有形状；不做部分否决（契约面只要求整批否决）。

## DSH 对齐

无 DSH 对应物（inferred）：DSH 没有「批量写入计划确认卡」。失败口径沿用 mini 既有结果词（`QUESTION_UNAVAILABLE` / `TOOL_ARGS_INVALID` / `NETWORK_ERROR`），只新增一个 `PLAN_ROUND_LIMIT`；不新造错误码族，不放宽 A–F 任一条。

## 可执行验收

| # | 判据 | 怎么跑 |
| --- | --- | --- |
| A1 | 卡片载荷含 N 行、每行四类信息齐备、两列默认全选 | seam ② 工具契约 |
| A2 | 三种结果落到应答与后续写调用（未采纳零调用） | seam ② + ⑥ |
| A3 | 全盘否定：意见必填、整批零写入、到轮次上限停 | seam ② + ⑥ |
| A4 | 卡片覆盖的写调用不重复提问；未覆盖的照常提问 | seam ② + ⑥ |
| A5 | 壳渲染表格与两列开关、不新增面板页 | shell `vitest` |

## 自己定的项（契约面留白，理由见 design §2–§7）

| # | 项 | 定为 |
| --- | --- | --- |
| D-1 | 承载方式 | 新增卡片类型（复用问答门的机制语义，不复用载荷形状） |
| D-2 | 卡片与审批门 | 同一张卡 |
| D-3 | 映射粒度 | 一条一次调用 |
| D-4 | 否决粒度 | 只到整批 |
| D-5 | 意见 | 全盘否定时必填、trim 后非空 |
| D-6 | 轮次上限 | 同一会话连续全盘否定最多 2 次（第 3 张卡为最后一轮） |
| D-7 | A-7 补法归属 | 工具侧组装 + 审批载荷 / 壳渲染扩展 |
| D-8 | 渲染位置 | 复用 pending 交互位（Composer 上方），不新增面板页 |
| D-9 | 行数 | 1–50，超出 `TOOL_ARGS_INVALID`（pending 位表格超过 50 行不可读、A-7 四类信息看不清则审批门不成立；要求分批，不静默截断） |
| D-10 | delete 行 | 只呈现「是否采纳」，标注删除无收件箱落点 |

## 需要人裁的项

见 design §9。**仍需人裁 2 项**（§9.1）：① 审批门消费确认卡结论的机制（触及围栏 / 不变量 E 解释，须立 ADR）；② 卡片载荷落会话事件日志与「排班数据不进会话事件日志」硬规则的读法。**已由 Bunny 2026-12-30 裁 3 项**（§9.2，用户可推翻）：③ delete 行只呈现「是否采纳」；④ UAT 骨架放 `docs/verification/schedule-write-confirm-card-uat.md`；⑤ `inbox` / `toInbox` 形状不算改 11 §2。
