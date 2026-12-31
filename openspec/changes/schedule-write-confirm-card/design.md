# schedule-write-confirm-card：design

> 本 design 只定卡片形状、机制、seam 边界与测试策略；证据标注：`measured` = 在 `origin/main@17a81158` 源码实测；`inferred` = 由实测推断；`待核` = 需人确认。
> **权威口径** = `docs/adr/0083-confirm-card-consumes-approval-gate.md`（第三轮修订 `51ae613b`）。本轮按 2026-12-31 16:48 / 16:53 / 16:55 / 18:3x 裁决收敛；**不改 11 契约、ADR-0082、08 契约、原型 HTML**。

## 1. 目标与非目标

**目标**：把已裁的「日程写入计划确认卡」落成可实现的规格与最小实现：**同一张 `kind:'schedule'` 卡片**（`mode:'plan'` 批量模式，复用外壳与行渲染），行内两个独立控件（采纳默认勾选 + 落 inbox 默认关）、三种结果、整批否决 + 引用回复意见 + 重新生成（轮次有上限）、**不展示 A-7 四类信息**、计划正文**进程内存暂存**（不落盘、不进日志，刷新按 `plan_id` 重放）、过期同提问卡机制**不持久化**（进程结束即销毁、立刻过期、惰性判定、无独立定时器）、审批门**消费确认卡凭证**（ADR-0083）、冲突按 workbench 返回码在同 intent 内调整重试、撤销只做单行。

**非目标**：不改 11 契约 / ADR-0082 / 08 契约 / 原型 HTML；不新增事件类型；不新增卡片类型；不新增独立面板页；不恢复壳「待确认区」、不新建 proposals 线；不实现适配层；不做部分否决；不做整批撤销 / 批量 undo；不做长按拖动；不做卡片内意见输入框；不落盘持久化计划正文。

## 2. 承载方式（D-1：同一张卡 `kind:'schedule'` + `mode:'plan'`）

**定**：确认卡是 `kind:'schedule'` 这一种卡片类型的一个模式 `mode:'plan'`（多行待确认、执行前），与既有单行结果态 `mode:'created' | 'resched'` **共用卡片外壳与行渲染**。不新增卡片类型；不把多行塞进单行渲染函数。**注意（measured）**：`origin/main@17a81158` 的 `shell/src` 里没有 `kind:'schedule'` 卡片的既有实现（`shell/src` 实测零命中；只有原型 HTML `docs/prototype-agent-team-schedule-2026-12-24.html` 有 `schedCardHtml` 单行卡与 `mode:'plan'` 计划的 HTML 样例）。所以「共用外壳与行渲染」落成实现时，卡片外壳（`ScheduleCard` 组件 + 行渲染）由一个组件族承载 `mode:'plan'` 与单行结果态 `created`/`resched`，不是新开一种卡。

| 候选 | 为什么不选 |
| --- | --- |
| 新增一种卡片类型 | 用户 2026-12-31 11:0x 已裁：同一张卡；`kind:'schedule'` 一种类型，内部 `mode:'plan'` |
| 扩展问答卡 (`ask_user` / `question/*`) 形状 | 扩大 `ask_user` 外延；`pending.ts` / `fold.py` / `phases.ts` / `notify.ts` 四处消费端都按字符串读 |
| 复用审批卡 (`approval/request`) | 审批门 per-tool-call、二元、派发前触发；承载不了「N 行 × 2 个独立控件 + 整批否决」 |

**壳的 pending 形状（新增变体，不新增事件类型）**：`PendingSchedulePlan` 是 `PendingInteraction` 的第三变体（`kind: "schedule"`，`mode: "plan"`），来自 `question/asked` 事件里 `payload.kind === "schedule-plan"` 的那一条（`question_id = plan_id`）；普通 `question/asked` 行为不变。**为什么不新增事件类型**：用户 13 已裁——事件词表封闭，不得临时新造事件类型；若确实必须新增事件类型才能留痕，属协议变更，停下回报待人审。本 change **不新增**；沿用 `question/asked` / `question/answered`（载荷带确认卡字段）+ 现有 `approval/request` / `approval/response`（带 `source: "plan_card"`）。

**新增面（加法，不改既有形状）**：新工具 1 个（`schedule_confirm_write_plan`）；宿主端点 4 个（`POST` 决策 + `GET` 重放 + `PATCH` 计划行调整 + `POST` 单行已撤销标记，见 §5）；进程内存计划存储 1 份（见 §4）；三个写工具各加可选入参 `toInbox` / `planId` / `rowId`；壳 pending 变体 1 个 + 卡片组件 1 个。**不新增事件类型、不新增卡片类型、不新增面板页**。

## 3. 卡片形状

**工具入参**（`schedule_confirm_write_plan`，`mutates=False`、`concurrency="exclusive"`、能力位 `CAPABILITY_ASK_USER`）：

- `rows`：1–50 行（D-9），每行 `{rowId, op, targetId?, write, reason}`。`op ∈ {create, update, delete}`；`write` 是该行将提交的写入参数；`reason` 必填非空（审计留痕用，**不在卡片上展示**）。
- 发卡前读 `GET /schedule/state` 组装**逐行可见条目**（目标名、项目、操作、时间／前后时间）——只为「人逐行可见待审条目本身」；**不组装 / 不展示 A-7 四类信息**；**不做 mini 侧预检**。读失败 → 不发卡（结构化失败 `NETWORK_ERROR`，`retryable=true`）。
- 行为：读 state → 进程内存登记计划（`plan_id` → 正文，见 §4）→ 落 `question/asked`（载荷见下）→ 等人答（持久等待、不占轮、TTL 有限）→ 过期惰性判定 → 返回结构化结果给 agent。

**`question/asked` 载荷（沿用既有事件类型，扩展载荷字段；**不含计划正文**）**：
`{question_id: plan_id, question: "<一句话摘要>", options: [], kind: "schedule-plan", round, max_rounds: 3, expires_at: <ISO8601 绝对 deadline>, rows_count}`。**不落**每行 `title` / `write` / 时间 / `reason`（排班数据不进事件日志，11 §1）。
**计划正文**（每行 `row_id / op / target_id / write / display{title, project, opLabel, before, after} / reason`）只在进程内存、按 `plan_id` 索引。

**`question/answered` 载荷（沿用既有事件类型）**：`{question_id: plan_id, answer: "<json 串或相关文本>", plan_id, round, rows: [{row_id, adopt, to_inbox}], reject_all, opinion}`。决策只落 `plan_id` + 决策（每行 `row_id`、采纳与否、落 inbox 开关、整批否决）。
**凭证消费留痕（沿用既有事件+字段）**：`approval/request` 载荷加 `plan_id` / `row_id` / `source: "plan_card"`；`approval/response` 仍落盘且 `decision == "APPROVED"`。

**壳渲染**：复用 pending 交互位（Composer 上方），沿用 `pendingInteractions` 的「同一时刻只展示队首」。表格每行：目标 / 操作 / 时间 + 「采纳」（勾选，默认勾选）+「落 inbox」（开关，默认关）；`delete` 行只呈现采纳并标注「删除无收件箱落点」。表头：全选采纳 + **单个三态 inbox 开关 + 文字描述**（不是两个独立按钮）；`data-sp-all-inbox` / `data-sp-all-local` 两个死 handler 接上线；**不做长按拖动**。卡片头：状态徽标（待确认 / 执行中 / 已执行 / 计划已过期 / 已否决 / 已被新计划取代）+「重新生成」；**无批次摘要、无 planId、无计划级改动理由**；**无意见输入框**。计划态不显示「已排期／已改期」，保留「调整时间／去日程」；执行后行内才出现 调整时间／去日程／**单行**撤销。**不提供「撤销整批」**。

## 4. 计划正文载体（D-11，O-1 已裁=进程内存）

**定**（2026-12-31 18:3x 用户裁）：计划正文（`plan_id` 对应的行内容）**只存进程内存**、按 `plan_id` 索引，**不落盘、不进会话事件日志**。会话事件日志只落 `plan_id` 与决策（`question/asked` + `question/answered`）与凭证消费（`approval/request` + `approval/response`）——日志不含计划行正文。刷新后壳按 `plan_id`（即 `question_id`）调 `GET /sessions/{session_id}/schedule-plans/{plan_id}` 从宿主内存取回正文重放。进程结束即销毁内存——所有未决计划立刻过期（`GET` 404 → 过期只读态）。

**内存存储形状**（`src/mini_harness/tools/schedule_plan.py`）：
- `plan_id` → `ConfirmPlan{plan_id, session_id, round, status(plan|expired|rejected|replaced|executed), issued_at, expires_at, rows[...], decisions{row_id→{adopt,to_inbox}}, consumed{row_id→{attempts, succeeded}}, rejected}`。
- **TTL（D-12，O-2）＝ 1800 秒**（签发时刻 + 1800s = `expires_at`，服务端绝对 deadline）。
- **惰性过期判定**：`is_expired(plan, now)` 比较 `now >= expires_at`；在读 / 应答 / 执行 / 渲染 / 凭证核验时比较，命中即 `plan → expired`；**不新增独立定时器或调度器**（O-8：不需要）。
- **不持久化**：不写文件；进程结束内存消失。
- 并发/线程安全：单 event loop 下用普通 dict；`plan_id` = `tool_call_id`（唯一）。

**为什么选内存暂存而不是三种旧候选**（ADR-0083 §5 的 (a)/(b)/(c)）：用户 18:3x 已裁内存暂存；它满足「不落盘、不进日志」，代价是进程结束即丢失（因此与「同提问卡机制但不持久化、进程结束立刻过期」一致）。

**日志脱敏（复核缺口 1 的修法，修前实测会泄漏）**：真实回合里计划正文并不只出现在 `question/asked`——`model/response.tool_calls[*].arguments.rows[*]`、`model/response.blocks[*]`（`tool-call` 块）、`model/attempt.partial_blocks[*]`、`tool/call.arguments` 与由其折叠出的 `context/assembled.messages[*].tool_calls` 都带着 `schedule_confirm_write_plan` 的 `rows` 全文（title / plainDate / startsAt / endsAt / reason）。**修法**（`src/mini_harness/loop/turn_loop.py`）：在事件载荷写入侧单点脱敏——`_redact_plan_arguments` / `_redact_plan_blocks` 对 `schedule_confirm_write_plan` 只留 `rows_count` 与每行 `{rowId, op, targetId}`，其余（含 `write` / `reason`）不写进日志；三个写工具（`schedule_create_item` / `schedule_update_item` / `schedule_delete_item`）在**确认卡路径**（`planId` + `rowId` 齐备）只留 `id / planId / rowId / toInbox / expectedVersion`（写工具入参不含 `reason`，非法调用带的 `reason` 文本同样不落日志）——模型显式传的时间覆盖（`startsAt` / `endsAt` 等）与同值 body（`title` / `plainDate` / `reason`）也一律不写进日志，且 `tool/result` 的 `item` 回显在确认卡路径收敛为只留 `id`（`_redact_write_result`）；非确认卡写路径与读工具原样返回（读工具 tool/result 整份排班属 `origin/main` 既有行为，未改，记入报告 debt）。日志因此不再含计划正文，`context/assembled` 的重算一致性（`minihns replay`）仍成立（前缀与重算都来自脱敏后的 `model/response`）。**配套**：脱敏后 agent 的上下文里不再有计划正文，所以写工具（`schedule_create_item` / `schedule_update_item` / `schedule_delete_item`）带 `planId` + `rowId` 时，**写入参数由进程内存里的计划行驱动**（`_Schedule._write`：计划行的 `write` 为底，显式传入的时间／时长覆盖，`id` / `toInbox` 缺省取计划行的目标与人的决策）；显式传入的非时间／时长字段与计划行不同 → 凭证核验判越界（`dispatch._plan_drift`），回落逐条审批门。

## 5. 宿主端点

- `POST /sessions/{session_id}/schedule-plans/{plan_id}`（宿主路由，无 `/api` 前缀；壳经 `requestJson` 自动加 `/api` 前缀）：请求体 `{rows: [{row_id, adopt, to_inbox}], reject_all, opinion}`。语义与既有 `POST /sessions/{session_id}/questions/{question_id}` 同构。成功 `202`；`plan_id` 不存在或已应答 `404`；已过期 `410`（`PLAN_EXPIRED`，**惰性判定**：比较 `expires_at`）；整批否决时 `opinion` 可为空（**不强制必填**，走引用回复口径）。提交把决策写入内存计划 + 落 `question/answered`（载荷见 §3）。
- `GET /sessions/{session_id}/schedule-plans/{plan_id}`（重放）：返回 `{plan_id, status, expires_at, round, rows: [display...]}`；不存在（进程结束 / 已过期被清）→ `404`（`PLAN_NOT_FOUND`）；过期 → `status: "expired"`（惰性）。
- 两个端点都走宿主的 `_guard`（来源、限速、鉴权），与 approvals / questions 同形。
- `PATCH /sessions/{session_id}/schedule-plans/{plan_id}/rows/{row_id}`（计划态「调整时间」）：只接受时间／时长字段（`plainDate`/`endsDate`/`startsAt`/`endsAt`/`estimatedMinutes`），改计划行的 `write` 与 `display.after`（不写盘）；`delete` 行或非时间字段 → `400`；已应答 → `409`；过期 → `410`。改写后该行凭证作废、需重新勾选。
- `POST /sessions/{session_id}/schedule-plans/{plan_id}/rows/{row_id}/undone`（单行撤销完成后置「已撤销」，只改进程内存）：成功 `200 {undone: true}`；未写入或已撤销 → `409`（`PLAN_ROW_NOT_UNDOABLE`，不重复补偿）；计划/会话不存在 → `404`。
- **结果态接进会话流**：`question/answered`（`kind: "schedule-plan"`）在壳的 transcript 里产出 `schedule-result` 行 → `ScheduleResultView`（`ScheduleResultCard`）从 `GET` 重放取 `status` / `rows[].result`，逐行显示「已写入 + 实际时间」／「未执行」，实际值与计划行不同才标「已按冲突调整」（`planRowChanged` 按值比较，不看字段是否存在）；已写入行可**单行撤销**——本 change 实现为壳对**单条**已写入行的补偿写（新建→删除、改动→**按写前完整前像**写回、删除→按写前完整前像重建，不写 null／默认值），**写前完整前像**由写工具在写前做只读 `GET /api/items/{id}` 快照记入进程内存（不做冲突预检；`_Schedule._snapshot_before`），`GET` 重放的 `rows[].result` 带 `before` 与 `undone`；前像缺失／不完整 → **拒绝撤销并明确提示**；撤销成功后经 `POST /sessions/{session_id}/schedule-plans/{plan_id}/rows/{row_id}/undone` 在内存标记 `undone`（已撤销：按钮禁用、不可重复补偿，再次 POST 409）。**服务端权威 undo（11 §4、ADR-0082 §4 P2）由适配层后续 change 承接替换**（见报告 debt 清单）。整批否决显示「已整批否决」、无撤销。

## 6. A-7 四类信息的定位（D-7，2026-12-31 16:48 已裁）

**确认卡不展示** A-7 四类信息（状态 / schema / 上下文 / 改动理由）——用户定为 debug 技术信息、为简洁性有意去掉；**不补展开区**。A-7 四类信息按 ADR-0083 O-6 的**建议读法**保留给**非确认卡路径的逐条 mini 审批门**（写工具不经确认卡直接调用时，`approval/request` 载荷与审批提问内容仍须齐备四类信息）；确认卡路径**豁免展示**。审批门成立的前提收窄为「人**逐行可见待审条目本身**（时间／项目／操作／冲突）+ G0–G2、G4–G5 其余各条（G3 已取消）」。

## 7. 写入映射与 inbox 参数（D-3）

| 行 | 调什么 | 入参 |
| --- | --- | --- |
| `op=create` + `adopt=true` | `schedule_create_item` 一次 | 该行 `write` + `toInbox` + `planId` / `rowId` |
| `op=update` + `adopt=true` | `schedule_update_item` 一次 | 同上 |
| `op=delete` + `adopt=true` | `schedule_delete_item` 一次 | `id` + `planId` / `rowId`（无 `toInbox`） |
| `adopt=false` | **不调用** | — |
| `reject_all=true` | **一条都不调用**（含已勾选） | — |

- **串行**：写工具已是 `concurrency="exclusive"`；按卡片行序逐条执行；单行失败不阻断后续行。
- **inbox 参数**（A-8 已裁，不改契约面）：工具侧可选 `toInbox: bool`，缺省 `false`；适配层请求体可选 `inbox: bool`（映射：`true` → 创建省略 / 更新清除 `plainDate`；`false`/缺省 → 原样）。`toInbox=true` 与显式 `plainDate` 同传以 `toInbox` 为准并清除 `plainDate`。适配层未落地时不静默降级（结构化失败 `retryable=false`）。

## 8. 全盘否决、意见与轮次（D-4 / D-5 / D-6）

- **D-4 只到整批**：行级采纳是执行与否，不是部分否决；整批否决＝整批作废（含已勾选）、`plan_id` 全部凭证作废。
- **D-5 意见走引用回复、不强制必填**（2026-12-31 16:48 口径）：不新增卡片内意见输入框；`reject_all=true` 时 `opinion` 可为空。
- **D-6 轮次上限**：同一会话连续整批否决最多 2 次，第 3 张卡为最后一轮；第 3 张仍被整批否决时工具返回 `PLAN_ROUND_LIMIT`，不再重生成。`round` = 1 + 会话日志里连续 `reject_all=true` 应答链长度（不按 `plan_id` 计；成功提交清零链）。

## 9. 失败路径（都是结果，不是异常）

| 情形 | 结果 |
| --- | --- |
| `rows` 为空 / 超 50 / `reason` 空 / `rowId` 重复 | `TOOL_ARGS_INVALID`（不登记计划） |
| 预读 `GET /schedule/state` 失败 | `NETWORK_ERROR`（`retryable=true`），**不发卡** |
| 问不到人 / 超时 / 宿主停止 / 门不可用 | `QUESTION_UNAVAILABLE`，**整批不执行**，不伪造答案 |
| 计划过期（惰性） | `plan → expired`；凭证全失效；卡片只留「重新生成」；过期后写调用回落逐条审批门 |
| 整批否决且未到上限 | 回传 `reject_all=true` + `opinion` + `round`（agent 依意见重生成） |
| 整批否决且到上限 | `PLAN_ROUND_LIMIT`（整批作废，不再重生成） |
| 提交已应答 / 不存在 | `404` |
| 提交已过期 | `410`（`PLAN_EXPIRED`） |
| `toInbox=true` 但适配层未落地 | 结构化失败 `retryable=false`，**不降级为直写** |
| 冲突（workbench 返回码） | agent 同 intent 内调整后重试覆盖（同一次批准）；越界 → 回落逐条审批门；结果回卡可见 |

## 10. seam 与测试策略

**不新增 seam**（11 §7：测试落既有 seam ② 工具契约、④ 日志追加与折叠与 ⑥ CLI 黑盒；壳判据落 shell `vitest`）。

| 判什么 | seam |
| --- | --- |
| 工具入参校验、预读失败不发卡、默认 `{adopt: true, to_inbox: false}`、无 A-7 四类信息、应答回传、轮次计数与上限 | ② 工具注册与管线 |
| 凭证：卡片覆盖的写不重复提问、未覆盖照常提问、每行至多消费一次、伪造引用被拒、越界回落 | ② + ⑥ |
| 宿主端点（`202` / `404` / `410`）、重放端点、问不到人塌 `QUESTION_UNAVAILABLE`、整批零写入、过期惰性 | ⑥ CLI 黑盒 + 宿主 HTTP |
| 事件形状（`question/asked` 带 `kind: "schedule-plan"` 不含正文；`question/answered` 决策；`approval/request` 带 `source: "plan_card"`）；**词表 26+6 不变** | ④ 日志追加与折叠 |
| 壳渲染（同一张卡、两个独立控件、默认值、三态表头、无 A-7、无摘要、无 planId、无意见框、计划态 vs 结果态、单行撤销、过期只留重新生成、重放、成员只读） | shell `vitest` |

**坏法种子**（详见 `verification-contract.md`）：`to_inbox` 默认 `true`；未采纳仍写入；整批否决后仍写已勾选；意见必填被拒 400；换 `plan_id` 绕上限；伪造引用被放行；一行消费两次；`toInbox=true` 静默直写；预读失败仍发卡；卡片展示 A-7 四类信息；卡片头出现批次摘要；`plan_id` 渲染；表头改成两个独立按钮；`撤销整批` 入口；计划态显示「已排期」；计划正文落进日志；刷新后不重放；新增事件类型；独立定时器主动过期；进程结束未过期。

## 11. 与 11 契约 / ADR-0082 / 08 契约的关系

- **11 §1 硬规则**：写操作仍 `mutates=True` 走既有审批门 ✓；**排班数据不进会话事件日志** ✓（计划正文只存内存，日志只落 `plan_id` + 决策 + 凭证消费）——**本 change 按 2026-12-31 18:3x 用户裁选的读法**。
- **11 §2 / §3**：只用既有单条写端点 + `GET /schedule/state`；不启用 proposals / approve / reject / `X-Schedule-Actor: ai`（P6）。
- **11 §7.1 A-7**：确认卡路径豁免展示、非确认卡路径保留四类信息（ADR-0083 O-6 建议读法）；**同步 11 措辞是另一件事，本 change 不改 11 契约**。
- **11 §8 A-8**：默认值改「落 inbox 默认关」（**同步 11 / ADR-0082 措辞是另一件事**）。
- **ADR-0082 §2.2 / §4**：审批门保留、凭证消费由 ADR-0083 解释；副本补丁清单 P1–P7 不变。
- **08 契约 §2 / §3**：真相边界不变（排班真相在 workbench 工作区文件）。
- **ADR-0083**：§2 解释判定、§3 凭证、§3.3 G0–G2/G4–G5、§3.4 冲突重试、§6 撤销、§7 卡片形态、§12 过期——本 change 的 spec 把其中可实现的条款写成 SHALL + Scenario；**本 change 不修改 ADR-0083**.

## 12. 计时器与过期（D-12，反转 ADR-0083 §12 的持久化读法）

**定**（2026-12-31 18:3x 用户裁）：机制同提问卡（服务端绝对 deadline 权威、客户端只显示倒计时、过期即 `plan → expired` 且该 `plan_id` 全部凭证失效、只留「重新生成」、不做无限等待、持久等待不占用轮），但**不持久化——进程结束即销毁、立刻过期**；过期判定**惰性**，**不新增独立定时器**。TTL＝1800 秒（§4）。
**与 ADR-0083 §12.3 第 1/2 条的差异**：ADR 原要求「持久化 `expiresAt`」与「过期留痕事件」；用户 18:3x 改为**不持久化**（进程结束即销毁），且 **13 已裁不得新造事件类型**。本 change 按最新裁决落。

## 13. 现状实测（measured，`origin/main@17a81158`）

| 事实 | 位置 |
| --- | --- |
| 审批门 per-call、二元、派发前触发；`question = decision.detail or args.approval_detail()` | `src/mini_harness/tools/dispatch.py:147-172` |
| 审批载荷只有 `step_id` / `tool_call_id` / `name` / `arguments` | `src/mini_harness/loop/turn_loop.py:394-405` |
| `HostApprovalGate` 单挂起、超时塌 `UNAVAILABLE`；`HostQuestionGate` 单挂起、超时塌 `None` | `src/mini_harness/session/host.py` |
| `ask_user` 工具：`mutates=False`、`exclusive`、`CAPABILITY_ASK_USER`；落 `question/asked` / `question/answered` | `src/mini_harness/tools/assistant.py` |
| 壳 `PendingApproval` / `PendingQuestion` 与「同一时刻只展示队首」 | `shell/src/core/pending.ts` |
| 事件词表 26+6 项，无 `schedule/*` 命名空间 | `src/mini_harness/events/vocabulary.py` |
| `schedule_*` 6 工具（读 3 写 3），写工具 `mutates=True`、`exclusive`；无 `toInbox`/`planId`/`rowId`；无 `schedule_confirm_write_plan` | `src/mini_harness/tools/schedule_tools.py` |
| 壳无 `kind:'schedule'` 卡片实现（零命中）；原型 HTML 有 `schedCardHtml` 单行与 `mode:'plan'` 样例 | `shell/src`、`docs/prototype-agent-team-schedule-2026-12-24.html` |
| 宿主路由无 `/api` 前缀；壳 `http.ts` 自动加前缀 | `src/mini_harness/cli/host.py`、`shell/src/runtime/http.ts` |
