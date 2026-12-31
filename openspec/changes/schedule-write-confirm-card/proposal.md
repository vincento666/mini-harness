# schedule-write-confirm-card：proposal

> 基线 `origin/main@17a81158`。**2026-12-31 按 ADR-0083（第三轮修订，`51ae613b`）与用户当日 16:48 / 16:53 / 16:55 / 18:3x 裁决收敛**：确认卡与日程卡是**同一张卡**（`kind:'schedule'` 一种类型，内部加批量模式 `mode:'plan'`），计划正文**进程内存暂存**（按 `plan_id`，不落盘、不进会话事件日志），过期**惰性判定**、**同提问卡机制但不持久化**。
> 依据：`docs/adr/0083-confirm-card-consumes-approval-gate.md`（唯一权威口径）、`docs/agent-team/11-schedule-adapter-contract-2026-12-30.md` §1 / §7.1 / §8（A-7、A-8，**本轮不改**）、`docs/adr/0082-schedule-adapter-node-process-with-vendored-core.md`（**本轮不改**）、`docs/agent-team/08-schedule-fusion-contract.md`（**本轮不改**）。原型 `docs/prototype-agent-team-schedule-2026-12-24.html` **只作 UI 对齐参考，其代码逻辑设计不作实现依据**。

## 术语

- **确认卡**：一张 `kind:'schedule'` 卡片，`mode:'plan'`。一次批量日程写入计划一张；计划态多行待确认（执行前），结果态单行结果（执行后）。与单行结果态 `mode:'created'|'resched'` 共用卡片外壳与行渲染，**不新增卡片类型**。
- **行**：卡片表格里的一条日程写入（`create` / `update` / `delete`）。
- **两个独立控件**：行内互不合并的「采纳」（勾选，**默认勾选**）+「落 inbox」（开关，**默认关**）。`op` 为 `delete` 的行没有落 inbox 控件（落 inbox 的映射是省略 / 清除 `plainDate`，删除没有该字段），只呈现采纳勾选。
- **整批否决**：整批写入计划作废、一条都不执行（含已勾选）；该 `plan_id` 全部凭证失效；人可附意见后重新生成新计划（新 `plan_id` 重新走勾选）。意见走**引用回复**，**不新增卡片内意见输入框**；「支持意见、不强制必填」。
- **凭证**：一条「已采纳的计划行」`(plan_id, row_id)`（ADR-0083 §3.1）。人勾选采纳＝批准；审批门凭凭证返回批准，不再逐条弹审批。
- **适配层**：ADR-0082 的 Node 适配进程 + workbench core 可改副本（尚未实现）。

## Why

1. A-8 已裁（2026-12-30 23:16）：确认入口是会话里的一张消息卡片；表格、每行两个独立控件、三种结果、整批否决 + 意见 + 重新生成。2026-12-31 11:0x 改默认：**采纳默认勾选、落 inbox 默认关**（推翻「两个都勾选」）。2026-12-31 11:0x 收敛为**同一张卡**（`kind:'schedule'` 一种类型 + `mode:'plan'`）。
2. **现状承载不了**（measured：`origin/main@17a81158`）：审批卡是 per-tool-call、`approve|deny`、派发前触发（`dispatch.py:147-172`）；问答卡是一个问题 + 字符串选项（`assistant.py:28-59`）。两者都承载不了「N 行 × 2 个独立控件 + 整批否决」。壳只有 `PendingApproval` / `PendingQuestion` 两种 pending（`shell/src/core/pending.ts`），没有 `kind:'schedule'` 卡片（`shell/src` 实测零命中）。
3. 确认卡消费审批门结论（ADR-0083）：写工具仍 `mutates=True`、`judge_fence` 仍返回 `NEEDS_APPROVAL`；审批门凭确认卡凭证返回批准；**不追加 ADR / 不修订不变量 E 的字面**（ADR-0083 已判「解释」）。
4. **卡片不展示 A-7 四类信息**（状态 / schema / 上下文 / 改动理由；用户 2026-12-31 16:48 定为 debug 技术信息，为简洁性有意去掉）。A-7 四类信息按建议读法**保留给非确认卡路径的逐条 mini 审批门**；确认卡路径**豁免展示**。审批门成立的前提＝人**逐行可见待审条目本身**（时间／项目／操作／冲突）+ G0–G2、G4–G5 各条（G3 已取消）。
5. 撤销不做整批、冲突按 workbench 返回码重试（2026-12-31 16:53／16:55 已裁）：只做单行撤销；计划内部不冲突直接写（不做 mini 侧预检）；冲突后 agent 在**同一 intent 内**（同一目标条目 + 同一操作类型，仅时间／时长可调）调整后重试覆盖，不回落逐条审批门、不整批中止；结果回卡可见并留痕。时钟与过期见 §12。

## What Changes

1. **卡片与载体**：`kind:'schedule'` 一种卡型；`mode:'plan'` 复用同一外壳与行渲染。**计划正文进程内存暂存、按 `plan_id` 索引，不落盘、不进会话事件日志**；刷新页面后卡片从内存按 `plan_id` 重放（`GET /sessions/{session_id}/schedule-plans/{plan_id}`）。
2. **新工具 + 新宿主端点**：`schedule_confirm_write_plan`（`mutates=False`、`concurrency="exclusive"`、能力位 `ask_user`）；`POST /sessions/{session_id}/schedule-plans/{plan_id}` 提交决策（宿主路由，无 `/api` 前缀；壳经 `requestJson` 自动加 `/api`）。
3. **两个独立控件 + 三态表头**：行内采纳（勾选）默认勾选、落 inbox（开关）默认关；表头为**单个三态 inbox 开关 + 文字描述**（全选采纳／全部落 inbox／全部不落），**不改两个独立按钮**；**不做长按拖动**（与五视图拖拽改期撞手势）。原型里 `data-sp-all-inbox` / `data-sp-all-local` 两个死 handler 由实现接上线。
4. **卡片不展示**：A-7 四类信息的展开区、卡片头批次摘要「将执行 N 条 · 其中 M 条落 inbox」、`planId`、计划级改动理由；**不新增意见输入框**（意见走引用回复）。
5. **计划态 vs 结果态**：计划态**不得显示「已排期／已改期」标签**（尚未写盘），保留「调整时间／去日程」（「调整时间」改的是计划行）；执行后行内才出现 调整时间／去日程／**单行**撤销。**不提供「撤销整批」**、不得引入批量 undo 语义。执行按勾选行执行（可只执行一部分）；整批否决保留。
6. **写入**：不做 mini 侧执行前预检（ADR-0083 原 G3 取消）；冲突以 **workbench 返回码**为权威；同一 intent 内调整后重试覆盖、**结果回卡可见并留痕**；越界（换目标／换操作类型／改落 inbox）必须**重新勾选**；重试有上限。
7. **过期与计时器**：机制同提问卡（服务端绝对 deadline 权威、客户端只显示倒计时、过期即 `plan → expired` 且该 `plan_id` 全部凭证失效、只留「重新生成」、不做无限等待、持久等待不占用轮），但**不持久化——进程结束即销毁、立刻过期**；过期判定**惰性**（读取／执行／渲染时比较 deadline），**不新增独立定时器**。TTL 具体值见 design §12（**1800 秒**）。
8. **留痕**：事件词表封闭（26+6 项），**不新造事件类型**。计划决策沿用现有事件类型（`question/asked` / `question/answered` 载荷带确认卡字段）；凭证消费沿用 `approval/request` / `approval/response`（载荷带 `source: "plan_card"` 等字段）。**不新增事件类型**；若将来确需新增，属协议变更，另立 change 走人审。
9. **写工具**：`schedule_create_item` / `schedule_update_item` / `schedule_delete_item` 新增可选入参 `toInbox`、`planId`、`rowId`；`schedule_delete_item` 不接受 `toInbox`。`toInbox` / `inbox` 形状沿用 2026-12-30 已裁（A-8，不算改 11 §2 契约面）；`planId` / `rowId` 为确认卡引用（ADR-0083 §3.1）。
10. 规格 delta：`specs/schedule-write-confirm-card/`（新 capability）+ `specs/web-shell/` + `specs/fences/` 三份。

## 明确不做

- 不改 11 契约、ADR-0082、08 契约、原型 HTML（措辞同步另立 change）。
- 不新增事件类型；不新增卡片类型（`kind:'schedule'` 以外的新 `kind`）；不新增独立面板页。
- 不恢复壳收件箱「待确认区」、不新建 proposals 线。
- 不实现适配层；不改 workbench 侧 proposals / approve / reject / `X-Schedule-Actor: ai`（P6）。
- 不做部分否决（只到整批）；不做整批撤销 / 批量 undo；不做长按拖动；不做卡片内意见输入框。
- 不做计划正文落盘持久化（进程结束即销毁、立刻过期）。

## 自己定的项（契约面留白，理由见 design）

| # | 项 | 定为 |
| --- | --- | --- |
| D-1 | 承载方式 | **同一张卡**：`kind:'schedule'` + `mode:'plan'`，复用卡片外壳与行渲染；不新增卡片类型 |
| D-2 | 卡片与审批门 | 审批门消费确认卡凭证（ADR-0083 §3）；校验在 mini 审批门一侧、每次派发逐次校验、fail-closed |
| D-3 | 映射粒度 | 一条一次调用（按卡片行序串行；`adopt=false` 零调用；`reject_all=true` 零调用） |
| D-4 | 否决粒度 | 只到整批（行级采纳是执行与否，不是部分否决） |
| D-5 | 意见 | 走引用回复、**不强制必填**（2026-12-31 16:48 口径）；不新增卡片内意见输入框 |
| D-6 | 轮次上限 | 同一会话连续整批否决最多 2 次，第 3 张卡为最后一轮；`round` = 1 + 连续 `reject_all=true` 链长度（换 `plan_id` 不绕过） |
| D-7 | A-7 补法归属 | 四类信息**保留给非确认卡路径的逐条审批门**；确认卡路径**豁免展示**（2026-12-31 16:48） |
| D-8 | 渲染位置 | 复用会话里 pending 交互位（`pendingInteractions`）；不新增面板页 |
| D-9 | 行数 | 1–50；超出 `TOOL_ARGS_INVALID`；不静默截断 |
| D-10 | delete 行 | 只呈现「采纳」；不呈现落 inbox；标注「删除无收件箱落点」 |
| D-11 | 计划正文载体（O-1） | **进程内存暂存、按 `plan_id` 索引**；不落盘、不进事件日志；刷新后从内存按 `plan_id` 重放（2026-12-31 18:3x 用户裁） |
| D-12 | TTL（O-2） | **1800 秒**；服务端绝对 deadline；**惰性判定**；**不新增独立定时器**（O-8：不需要） |
| D-13 | 失败重试／冲突调整重试上限（O-3） | 每行单次计划内**最多 3 次尝试**（含首次）；已成功的行不允许同 `plan_id` 重跑；超限即停、重新勾选 |
| D-14 | 计划态「调整时间」的凭证（O-4） | **作废该行凭证**，需重新勾选（新计划行 / 新 `plan_id`）；与执行期冲突调整重试区分 |
| D-15 | 成员只读（O-5） | **成员会话只读＝不持有凭证**（`UnavailableApprovalGate` 同语义；子代理与成员不继承放行） |
| D-16 | 留痕事件（O-9） | **不新增事件类型**；沿用 `question/asked` / `question/answered`（带确认卡载荷字段）+ `approval/request` / `approval/response`（带 `source: "plan_card"` / `plan_id` / `row_id`） |

## 可执行验收

| # | 判据 | 怎么跑 |
| --- | --- | --- |
| A1 | 卡片载荷含 N 行、行内**采纳勾选默认开 + 落 inbox 开关默认关**、无 A-7 四类信息、无批次摘要、无 planId、无计划级理由、无意见输入框 | seam ② 工具契约 + shell `vitest` |
| A2 | 逐行三种结果落到「零调用 / 落 inbox / 直写」（映射一条一次调用） | seam ② + ⑥ |
| A3 | 整批否决：整批零写入；意见走引用回复不强制必填；到轮次上限 `PLAN_ROUND_LIMIT` 停 | seam ② + ⑥ |
| A4 | 凭证：卡片覆盖的写调用不重复提问；未采纳 / 整批否决 / 伪造引用 / 重复消费 / 未带引用 → 照常提问；`read-only` 沙箱不绕过 | seam ② + ⑥ |
| A5 | 计划正文只存进程内存（不落盘、不进日志）；刷新后按 `plan_id` 重放；进程结束即销毁 → 立刻过期；过期惰性判定、无独立定时器 | seam ② + ④ + ⑥ |
| A6 | 冲突以 workbench 返回码为权威；同一 intent 内调整后重试覆盖（同一次批准）、不回落逐条审批门、不整批中止；越界必须重新勾选；结果回卡可见 | seam ② + ⑥ |
| A7 | 壳：同一张 `kind:'schedule'` 卡片的 `mode:'plan'` 渲染；表头三态开关 + 文字描述、`data-sp-all-inbox` / `data-sp-all-local` 接上线；计划态无「已排期／已改期」、执行后只有单行撤销、无「撤销整批」；过期只留「重新生成」 | shell `vitest` |
| A8 | 不新造事件类型（词表 26+6 不变）；`openspec validate schedule-write-confirm-card --strict` 通过 | seam ④ + CLI |

## 需要人裁的项

**已裁（2026-12-31）**：① 确认卡与日程卡同一张卡（`kind:'schedule'` + `mode:'plan'`）；② 采纳默认勾选、落 inbox 默认关；③ 不展示 A-7 四类信息、无批次摘要、planId 不渲染、计划级理由不展示；④ 表头三态开关 + 文字描述，`data-sp-all-inbox` / `data-sp-all-local` 接上线；⑤ 无意见输入框、无长按拖动；⑥ 撤销只做单行；⑦ 不做 mini 侧预检，冲突按 workbench 返回码，同 intent 内调整重试；⑧ 计划正文进程内存暂存，不落盘、不进日志，刷新重放；⑨ 过期同提问卡机制但不持久化、惰性判定、无独立定时器；⑩ 不新造事件类型。
**遗留（待人审，不阻塞本 change 的结构）**：A-7 四类信息「保留给非确认卡路径的逐条审批门」是 ADR-0083 O-6 的**建议读法**；本轮按此建议实现，若人审否决再一并改。
