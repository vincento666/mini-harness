## ADDED Requirements

### Requirement: 确认卡与日程卡是同一张卡（`kind:'schedule'` + `mode:'plan'`）

日程写入计划确认卡 SHALL 是 `kind:'schedule'` 这一种卡片类型的一个模式 `mode:'plan'`（多行待确认、执行前），与既有单行结果态 `mode:'created' | 'resched'` **共用卡片外壳与行渲染**。系统 MUST NOT 为确认卡新增卡片类型，MUST NOT 把多行硬塞进单行渲染函数（`schedCardHtml` 单行路径）。壳的 pending 集合 SHALL 只增加这一个 `kind:'schedule'` 变体（`mode:'plan'`），MUST NOT 新增独立面板页或新路由。成员会话对计划卡 SHALL 只读（不持有凭证，MUST NOT 渲染采纳／落 inbox／执行／整批否决的可用控件）。

#### Scenario: 计划态是多行卡片且可确认

- **WHEN** 会话日志出现 `schedule_confirm_write_plan` 发出的计划（`plan_id` 在进程内存里有正文，`round == 1`）
- **THEN** pending 交互位出现一张 `kind:'schedule'`、`mode:'plan'` 的卡片，含 N 行待确认行（N = 计划行数）；页面没有新增独立面板页或新路由

#### Scenario: 成员会话只读

- **WHEN** 成员会话收到同一份计划卡的只读副本
- **THEN** 卡片展示为只读：采纳勾选、落 inbox 开关、整批否决、执行按钮均不可操作，MUST NOT 产生任何应答请求

#### Scenario: 计划态不显示已排期／已改期

- **WHEN** 卡片处于计划态（`plan` / `pending`）
- **THEN** 行内 MUST NOT 出现「已排期」或「已改期」标签（尚未写盘）；行内保留「调整时间」与「去日程」入口，其中「调整时间」修改的是**计划行**（尚未写盘）

#### Scenario: 执行后才出现撤销且只有单行

- **WHEN** 计划执行完成（结果态）
- **THEN** 已写入的行内出现 调整时间／去日程／**撤销**（单行）；页面 MUST NOT 出现「撤销整批」按钮或任何批量 undo 入口；每次撤销只撤一条已提交的写
- **实现注记**：本 change 的单行撤销是壳对**单条**已写入行发起的补偿写（新建→删除该条；改动→写回执行前值；删除→重建该条），只作用于被点的这一行；**服务端权威 undo（11 §4 `POST /schedule/undo`、ADR-0082 §4 P2）尚未落地**，由适配层 / workbench 迁移的后续 change 承接并替换这层补偿写（见 `docs/verification/schedule-write-confirm-card-report.md` 的记账清单）

### Requirement: 日程写入计划确认卡的行内两个独立控件与默认值

确认卡每行 SHALL 有**两个互相独立的控件**：「采纳」（勾选）与「落 inbox」（开关），**不合并成一个开关**。两个控件的默认值 SHALL 为：**采纳默认勾选、落 inbox 默认关**（`defaults: {adopt: true, to_inbox: false}`）。`op` 为 `delete` 的行是例外：SHALL 只有「是否采纳」一个控件、MUST NOT 呈现「落 inbox」控件（落 inbox 的映射是省略 / 清除 `plainDate`，删除没有该字段），并 SHALL 标注「删除无收件箱落点」。三种结果 SHALL 分别是：未采纳＝不执行（不写入、不调用写入 API）；采纳且落 inbox＝写入时省略（创建）或清除（更新）`plainDate`，生成 workbench 自带 inbox 的条目，由人在 workbench 自带 inbox 挑选落点；采纳但不落 inbox＝带 `plainDate` 直接落盘写入。`to_inbox` 在 `adopt=false` 时不产生任何效果。

#### Scenario: 默认值

- **WHEN** 模型用两行合法计划（`op` 均为 `create` 或 `update`）调用 `schedule_confirm_write_plan`
- **THEN** 卡片两行的采纳勾选初始为勾选态、落 inbox 开关初始为关；卡片载荷的 `defaults` 为 `{"adopt": true, "to_inbox": false}`

#### Scenario: 未采纳的行零写入

- **WHEN** 卡片三行，人提交 `adopt` 分别为 `true` / `false` / `true`
- **THEN** 只产生两次写入调用（对应第 1、3 行），第 2 行不产生任何写入调用，也没有任何 item 被创建或修改

#### Scenario: 采纳且落 inbox

- **WHEN** 某 `create` 行 `adopt=true`、`to_inbox=true`，且该行 `write` 带 `plainDate`
- **THEN** 该行写入时省略 `plainDate`（收件箱条目，由人在 workbench 自带 inbox 挑落点）；不产生带日期的落盘条目

#### Scenario: 采纳但不落 inbox

- **WHEN** 某 `create` 行 `adopt=true`、`to_inbox=false`，且该行 `write` 带 `plainDate`
- **THEN** 该行写入后 item 的 `plainDate` 等于 `write` 里的值（直接落盘），不生成收件箱条目

#### Scenario: 控件互相独立

- **WHEN** 某行 `adopt=true`、`to_inbox=false`，另一行 `adopt=false`、`to_inbox=true`
- **THEN** 第一行直接落盘写入；第二行不执行（`to_inbox` 在未采纳时不产生任何效果）

#### Scenario: delete 行只有一个控件

- **WHEN** 卡片某行 `op` 为 `delete`
- **THEN** 该行只呈现采纳勾选，并显示「删除无收件箱落点」；提交体里该行 `to_inbox` 为 `false`（MUST NOT 出现落 inbox 开关）

### Requirement: 卡片不展示 A-7 四类信息、批次摘要、planId 与计划级理由

确认卡 SHALL NOT 展示 A-7 的四类信息（状态 / schema / 上下文 / 改动理由），MUST NOT 为它们补展开区。A-7 四类信息 SHALL 保留给**非确认卡路径的逐条 mini 审批门**（`schedule_*` 写工具不经确认卡直接调用时，`approval/request` 载荷与审批提问内容仍须齐备状态 / schema / 上下文 / 改动理由）。确认卡卡片头 SHALL NOT 显示批次摘要「将执行 N 条 · 其中 M 条落 inbox」；`plan_id` MUST NOT 渲染；计划级改动理由 MUST NOT 展示。确认卡 MUST NOT 新增卡片内意见输入框（意见走引用回复），MUST NOT 支持长按拖动。表头 SHALL 保留**现有三态 inbox 开关 + 文字描述**（全选采纳／全部落 inbox／全部不落），MUST NOT 改成两个独立按钮；原型里的 `data-sp-all-inbox` / `data-sp-all-local` 两个死 handler 由实现 SHALL 接上线。执行按钮上的计数属数据层，保留即可。

#### Scenario: 卡片没有四类信息

- **WHEN** 卡片以 `mode:'plan'` 渲染
- **THEN** 卡片正文不含状态 / schema / 上下文 / 改动理由四类区块（无展开区、无「改动理由」行）；卡片头不含「将执行 N 条」摘要；不显示 `plan_id`；没有意见输入框；没有长按拖动手势

#### Scenario: 表头三态开关接线

- **WHEN** 人点表头三态 inbox 开关
- **THEN** 所有已采纳且非 delete 的行在「全部落 inbox」与「全部不落」之间切换（`data-sp-all-inbox-toggle`），`data-sp-all-inbox` 与 `data-sp-all-local` 两个 handler 已接线上线；全选采纳控件（`data-sp-all-adopt`）可全选／取消全选

#### Scenario: 非确认卡路径的四类信息保留

- **WHEN** 模型不经确认卡直接调用 `schedule_update_item`（带 `reason`），审批档为 `ask`
- **THEN** `approval/request` 载荷与审批提问内容仍含状态 / schema / 上下文 / 改动理由四类信息摘要（与确认卡路径无关）

### Requirement: 计划正文进程内存暂存，不落盘、不进事件日志，刷新后按 plan_id 重放

计划正文（`plan_id` 对应的行内容：`row_id` / `op` / 目标 / 写入参数 / 展示字段）SHALL 只存**进程内存**、按 `plan_id` 索引：MUST NOT 落盘（不写会话目录文件、不写独立 iCloud／zot 文件）、MUST NOT 进会话事件日志。会话事件日志 SHALL 只落 `plan_id` 与决策（每行 `row_id`、采纳与否、落 inbox 开关；整批否决）与凭证消费记录，MUST NOT 含计划行正文（排班数据不进日志，11 §1）。刷新页面后，壳 SHALL 能按 `plan_id` 从宿主内存重放该卡（`GET /sessions/{session_id}/schedule-plans/{plan_id}` 返回 `plan` 正文与状态）。进程结束即销毁内存中的全部计划——**立刻过期**（见过期 Requirement）。

#### Scenario: 正文不进事件日志

- **WHEN** `schedule_confirm_write_plan` 发出一张含两行的计划
- **THEN** 会话日志新增的记录（`question/asked`）只带 `plan_id`（`question_id`）与卡片元数据（行数、`round`、`expires_at`、`kind: "schedule-plan"`），MUST NOT 含每行的 `title` / `write` / 时间等计划正文；进程内存里按 `plan_id` 可取到完整正文

#### Scenario: 刷新后从内存重放

- **WHEN** 页面刷新（壳重新加载会话事件日志）
- **THEN** 壳据 `question/asked` 的 `plan_id` 调 `GET /sessions/{session_id}/schedule-plans/{plan_id}` 取回正文并从内存重放同一张卡片（同样的行、同样的默认值、同样的状态）

#### Scenario: 进程结束即销毁、立刻过期

- **WHEN** 宿主进程结束（内存清空）后再读同一 `plan_id`
- **THEN** 该 `plan_id` 在内存中不存在，`GET` 返回 404（`PLAN_NOT_FOUND`）；卡片呈现为过期只读态（只留「重新生成」），该 `plan_id` 全部凭证失效

### Requirement: 过期与计时器（同提问卡机制，不持久化，惰性判定）

确认卡 SHALL 采用与提问卡同机制的过期模型：签发时记录服务端绝对 deadline（`expires_at` = 签发时刻 + TTL，TTL = **1800 秒**），过期判定以**服务端时钟**比较 deadline 为权威；客户端倒计时只显示、不判定。过期判定 SHALL 是**惰性**的（读取／应答／执行／渲染时比较 deadline），MUST NOT 新增独立定时器或调度器。TTL 必须有限——MUST NOT 无限等待。过期后：计划状态 `plan → expired`；该 `plan_id` **全部凭证失效**（含已勾选未执行的行）；卡片 SHALL 渲染为历史态只读（无采纳／落 inbox／执行／整批否决），**只留「重新生成」**；过期 MUST NOT 产生任何写入。过期 SHALL 不持久化——进程结束即销毁、立刻过期。确认卡在计划态是**持久等待**（人在 TTL 内任意时刻可回来勾选），不占用「轮」，MUST NOT 引入问不到人即自动执行或默认答案。

#### Scenario: 过期后凭证全失效且只留重新生成

- **WHEN** 计划签发后超过 1800 秒才有人点「执行」（或提交应答）
- **THEN** 计划按惰性判定为 `expired`；提交返回拒绝（过期）；没有任何写入调用产生；卡片渲染为历史态只读，只留「重新生成」按钮（无采纳／落 inbox／执行／整批否决控件）

#### Scenario: 过期判定惰性、无独立定时器

- **WHEN** 计划签发后 TTL 内无人操作、宿主进程一直存活
- **THEN** 不出现任何独立的定时器／调度器任务在 TTL 到点时主动改状态；过期只在读取／应答／执行／渲染比较 deadline 时被判定（惰性）

#### Scenario: 计时器权威在服务端、客户端只显示

- **WHEN** 壳展示计划卡的倒计时
- **THEN** 倒计时按服务端 `expires_at`（绝对 deadline）计算剩余，客户端 MUST NOT 自行判定过期；刷新后按同一 `expires_at` 重算，不重新计时

#### Scenario: 过期后重新生成

- **WHEN** 人在过期卡片上点「重新生成」
- **THEN** agent 生成新计划（新 `plan_id`）并重新走勾选；旧 `plan_id` 不可复活；过期后 MUST NOT 再做任何冲突调整重试

#### Scenario: 进程结束立刻过期

- **WHEN** 宿主进程结束（内存清空）
- **THEN** 所有未决计划的 `plan_id` 全部不存在（立刻过期）；凭证不可再用；重放返回 404 并按过期态渲染

### Requirement: 整批否决、意见走引用回复与轮次上限

确认卡 SHALL 支持「整批否决」：整批写入计划作废、**一条都不执行（含已勾选的）**，该 `plan_id` 全部凭证作废；人可附意见后重新生成新计划（新 `plan_id` 重新走勾选），新计划新卡片重新走勾选。否决粒度 SHALL 只到整批，MUST NOT 提供部分否决（行级采纳是执行与否，不是部分否决）。意见走**引用回复**，**不新增卡片内意见输入框**，按「**支持意见、不强制必填**」处理：`reject_all=true` 时 `opinion` 可为空。同一会话内连续整批否决 SHALL 最多 2 次，第 3 张卡片为最后一轮；第 3 张卡片仍被整批否决时工具 SHALL 返回 `PLAN_ROUND_LIMIT`，整批作废且 MUST NOT 再重新生成，agent MUST 停下回报。轮次计数 SHALL 按会话日志里连续的 `reject_all=true` 应答链计算，`round` SHALL 等于 1 + 该连续链的长度，MUST NOT 按 `plan_id` 计算（换计划内容不能绕过上限）。

#### Scenario: 整批否决整批零写入

- **WHEN** 卡片三行都被勾选，人点整批否决
- **THEN** 没有任何写入调用产生（已勾选的行也不执行）；工具结果回传 `reject_all=true`（`opinion` 可为空）与 `round`；该 `plan_id` 全部凭证作废

#### Scenario: 意见不强制必填

- **WHEN** 人点整批否决且意见为空
- **THEN** 提交被接受（不报 400）；整批作废；人可用引用回复另行补充意见（意见走引用回复，不走卡片内输入框）

#### Scenario: 轮次到上限后不再重新生成

- **WHEN** 同一会话内连续三次整批否决（中间没有一次成功提交）
- **THEN** 第三张卡片的工具结果是 `PLAN_ROUND_LIMIT`；此后 agent MUST NOT 再发第四张卡片

#### Scenario: 换计划内容不能绕过上限

- **WHEN** 同一会话内连续两次整批否决后，agent 用内容完全不同的新计划再发一张卡片
- **THEN** 该卡片的 `round` 仍为 3（不是 1），因为计数按日志连续链而非 `plan_id`

#### Scenario: 一次成功提交重置轮次

- **WHEN** 同一会话内先整批否决两次（前两张卡片 `round` 依次为 1、2），第三张卡片人正常提交（`reject_all=false`，该卡片 `round` 为 3），随后 agent 再发一张卡片
- **THEN** 第四张卡片的 `round` 为 1（`round` = 1 + 连续整批否决次数，成功提交已把连续链清零）；若第四张卡片再被整批否决，第五张卡片的 `round` 为 2

### Requirement: 问不到人时整批不执行、不伪造答案

确认卡在问不到人、宿主超时、宿主停止或计划过期时 SHALL 返回 `QUESTION_UNAVAILABLE`（或过期对应结果），整批 MUST NOT 执行任何一条写入，MUST NOT 伪造或默认任何开关取值（不默认采纳、不默认落 inbox、不默认整批否决）。宿主应答端点 SHALL 为 `POST /sessions/{session_id}/schedule-plans/{plan_id}`（宿主路由，无 `/api` 前缀；壳经 `requestJson` 发同一路径，`http.ts` 自动加 `/api` 前缀），请求体 `{rows: [{row_id, adopt, to_inbox}], reject_all, opinion}`，成功返回 `202`；`plan_id` 不存在或已应答返回 `404`；计划已过期返回 `410`（或等价的过期拒绝，见 design §5）。

#### Scenario: 问不到人整批不执行

- **WHEN** 卡片发出后无人应答，宿主超时、宿主停止或门不可用
- **THEN** 工具结果是 `QUESTION_UNAVAILABLE`；没有任何写入调用；没有任何 item 被创建或修改

#### Scenario: 无人值守不伪造答案

- **WHEN** 会话没有挂问答门（无人值守）
- **THEN** 工具结果仍是 `QUESTION_UNAVAILABLE`，不会以「默认采纳」当作人的答复执行

#### Scenario: 应答端点形状

- **WHEN** 壳向 `POST /sessions/{session_id}/schedule-plans/{plan_id}` 提交 `{rows: [{row_id: "r1", adopt: true, to_inbox: false}], reject_all: false}`
- **THEN** 返回 `202`；决策被记录（日志落 `question/answered` 载荷带 `plan_id` 与各行决策）

#### Scenario: 重复应答被拒

- **WHEN** 对同一个 `plan_id` 第二次提交应答
- **THEN** 返回 `404`（已应答）；同一 `plan_id` 只接受一次应答

### Requirement: 凭证消费——审批门凭确认卡凭证返回批准，每次派发逐次校验

`schedule_create_item` / `schedule_update_item` / `schedule_delete_item` SHALL 仍为 `mutates=True`，`judge_fence` 仍返回 `NEEDS_APPROVAL`。审批档为 `ask` 时，带确认卡引用（`planId` + `rowId`）的写调用 SHALL 由**审批门一侧**（mini 审批门 / 派发前凭证核验）逐次校验凭证：该 `plan_id` 存在且未过期、未被否决、未被取代、未执行完；该 `row_id` 在计划内且 `adopt=true`；该行未被消费（未执行成功）；同一会话（不跨会话、不跨 agent）；同 intent（同一目标条目 + 同一操作类型；时间／时长可调）；`toInbox` 与人的落 inbox 决策一致。全部满足 → 门返回 `APPROVED` 并留下**凭证被消费**的落盘记录（`approval/request` 载荷带 `plan_id` / `row_id` / `source: "plan_card"`，`approval/response` 仍落盘且 `decision == "APPROVED"`）；任一项不满足 → **回落为普通审批门**（照常向人提问，不静默放行）。引用 MUST 只按日志／计划内存核验，MUST NOT 信任工具入参里的 `planId` / `rowId` 取值。未带引用的写调用行为 MUST NOT 改变。沙箱 `read-only` 档 SHALL 先拒（`DENIED_BY_FENCE` / `SANDBOX_DENIES_WRITE`），确认卡引用 MUST NOT 绕过沙箱轴。

#### Scenario: 卡片覆盖的写调用不重复提问

- **WHEN** 某行在卡片上 `adopt=true`，模型随后带该 `planId` + `rowId` 调用 `schedule_update_item`，审批档为 `ask`
- **THEN** 审批门不再向人提问，直接判定 `APPROVED`；落盘记录带 `plan_id` / `row_id` / `source: "plan_card"`；写入照常执行

#### Scenario: 未采纳的行照常提问

- **WHEN** 某行在卡片上 `adopt=false`，模型仍带该 `planId` + `rowId` 调用写工具
- **THEN** 审批门照常向人提问（不静默放行）；人批准才写入，拒绝则结果是 `DENIED_BY_APPROVAL`

#### Scenario: 整批否决的计划不可消费

- **WHEN** 卡片被整批否决（`reject_all=true`），模型仍带该 `planId` + `rowId` 调用写工具
- **THEN** 审批门照常向人提问；MUST NOT 因存在该 `plan_id` 就放行

#### Scenario: 伪造引用被拒

- **WHEN** 模型传入进程内存里不存在的 `planId`（或该 plan 下不存在的 `rowId`）
- **THEN** 审批门照常向人提问；MUST NOT 判定 `APPROVED`

#### Scenario: 同一行不能消费两次

- **WHEN** 同一 `planId` + `rowId` 被第二次写调用引用（同一行已成功执行）
- **THEN** 第二次照常向人提问；已成功执行的行 MUST NOT 在同一 `plan_id` 下被重跑

#### Scenario: 未带引用的写调用行为不变

- **WHEN** 模型不带 `planId` / `rowId` 调用 `schedule_create_item`，审批档为 `ask`
- **THEN** 行为与加本条之前逐项相同：审批门向人提问，日志落 `approval/request` 与 `approval/response`

#### Scenario: 沙箱档位仍然优先

- **WHEN** 沙箱档为 `read-only`，模型带合法 `planId` + `rowId` 调用写工具
- **THEN** 结果是 `DENIED_BY_FENCE`（`SANDBOX_DENIES_WRITE`）；确认卡引用 MUST NOT 绕过沙箱轴

#### Scenario: 过期／被否决／被取代后的写不再放行

- **WHEN** 计划已过期（或已被整批否决、已被新计划取代），模型带该 `planId` + `rowId` 调用写工具
- **THEN** 凭证失效，审批门照常向人提问

### Requirement: 结果态接进会话流（执行后卡片转为结果态、结果回卡可见）

计划被应答后（`question/answered`，`kind: "schedule-plan"`），壳 SHALL 在会话流里把同一张 `kind:'schedule'` 卡片渲染为**结果态**（`ScheduleResultCard`，从 `GET /sessions/{session_id}/schedule-plans/{plan_id}` 重放结果，`status` 为 `answered` / `rejected`）：逐行显示实际写入状态（已写入 / 未执行）、**实际写入的时间／时长**（取 `result.actual`），当实际值与计划行值不同时 SHALL 标「**已按冲突调整**」（按值比较，不是按字段是否存在——`delete` 行与落 inbox 行没有 `plainDate` 不得误标）；已写入行 SHALL 可**单行撤销**（无「撤销整批」）；整批否决时 SHALL 显示「已整批否决，未执行任何改动」。计划态「调整时间」SHALL 回写宿主计划行（`PATCH /sessions/{session_id}/schedule-plans/{plan_id}/rows/{row_id}`，仅时间／时长字段，不写盘），并作废该行凭证（需重新勾选）。

#### Scenario: 执行后卡片转为结果态并显示实际写入与「已按冲突调整」

- **WHEN** 计划被提交（`question/answered`）且部分行已写入成功、其中一行按冲突调整过时间
- **THEN** 会话流出现结果态卡片：成功行显示「已写入」与实际时间，时间与计划行不同的一行标「已按冲突调整」；未写入的行显示「未执行」；没有计划态的采纳／落 inbox 控件

#### Scenario: 差异判定按值比较

- **WHEN** `delete` 行或落 inbox 行写入成功但没有 `plainDate`
- **THEN** 该行 MUST NOT 显示「已按冲突调整」（仅当时间／时长实际值与计划值不同才标）

#### Scenario: 已写入行单行撤销

- **WHEN** 人在结果态点某一已写入行的「撤销」
- **THEN** 只撤这一条已提交的写（新建行→删除该条；改动行→写回执行前值；删除行→重建该条）；卡片上 MUST NOT 出现「撤销整批」按钮或任何批量撤销入口

#### Scenario: 整批否决的结果态

- **WHEN** 计划被整批否决
- **THEN** 结果态卡片显示「已整批否决，未执行任何改动」，没有撤销按钮

#### Scenario: 计划态调整时间回写宿主

- **WHEN** 人在计划态对某行点「调整时间」并保存新时间
- **THEN** 壳发 `PATCH /sessions/{session_id}/schedule-plans/{plan_id}/rows/{row_id}`，该计划行的 `write` 与 `display.after` 被改写（不写盘）；该行采纳被重置（凭证作废，需重新勾选）；非时间／时长字段被拒（400）

### Requirement: 冲突判定以 workbench 返回码为权威、同一 intent 内调整重试、结果回卡可见

确认卡路径 SHALL **不做 mini 侧执行前预检**（不重读比对前像、不拦截漂移行）。写入冲突 SHALL 以 **workbench（适配层）返回码**为权威判定依据。出现冲突时，agent SHALL 在**同一 intent 内**（同一目标条目 + 同一操作类型，仅**时间／时长**可调）调整原计划后重试写入覆盖：MUST NOT 回落逐条审批门、MUST NOT 整批中止（其他已采纳行照常执行）。同一 intent 内的调整重试 SHALL 算**同一次批准**（凭证继续有效），但调整后的实际写入参数 SHALL 回卡可见（结果态行内显示实际写入值与「已按冲突调整」标记）并落消费／调整留痕。**越界**（换目标条目、换操作类型、新增条目、改落 inbox 参数、无 workbench 冲突码的自主改参数）SHALL 视为越界、必须**重新勾选**（新计划行 / 新 `plan_id`）或回落逐条审批门。调整重试 SHALL 有上限（每行单次计划内合计最多 3 次尝试，含首次）；超限即停、重新勾选。计划过期／被否决／被取代后 MUST NOT 再继续调整重试。

#### Scenario: 不冲突直接写

- **WHEN** 计划行内部不冲突且被采纳，agent 按行调用写工具（带 `planId` + `rowId`）
- **THEN** mini 侧不做执行前预检，直接写；不因「前像可能漂移」拦截

#### Scenario: 冲突后同 intent 调整重试不回落审批门

- **WHEN** 某被采纳行的写入返回 workbench 冲突码（如「已有计划无法覆盖」），agent 在**同一目标条目 + 同一操作类型**内调整时间／时长后用同一 `planId` + `rowId` 重试
- **THEN** 重试仍凭同一凭证通过审批门（不回落逐条审批门、不整批中止）；重试上限内允许；写入成功后结果态行内显示实际写入值与「已按冲突调整」标记，调整前后参数与 workbench 返回码留痕

#### Scenario: 换目标或换操作类型必须重新勾选

- **WHEN** 冲突后 agent 把目标条目换成另一条、或把操作类型从改动别的时间改成 `delete`、或改落 inbox 参数后用同一 `planId` + `rowId` 调用写工具
- **THEN** 凭证无效（越界），审批门照常向人提问（或要求新计划行 / 新 `plan_id` 重新勾选）；MUST NOT 放行

#### Scenario: 重试有上限

- **WHEN** 同一行在同一 `plan_id` 内调整重试超过上限（3 次尝试）
- **THEN** 该行停止重试，不再凭凭证放行；agent 必须停下回报或重新生成计划

#### Scenario: 已成功的行不因重试被重写

- **WHEN** 整批部分失败，已成功的行保留，失败行按行重试
- **THEN** 重试 MUST NOT 重写已成功的行（已成功行不允许同 `plan_id` 重跑）

#### Scenario: 计划过期后不得继续调整重试

- **WHEN** 冲突后计划已过期（或被否决／被取代），agent 再带该 `planId` + `rowId` 重试
- **THEN** 凭证失效，审批门照常向人提问；MUST NOT 凭过期凭证放行

### Requirement: 计划态「调整时间」改计划行并作废该行凭证

人在计划态对某行点「调整时间」并保存后，该行 SHALL 被改写为新的计划行（未写盘），该行凭证 SHALL **作废**、需重新勾选（新计划行 / 新 `plan_id`）；此点与执行期 agent 在同一 intent 内的冲突调整重试（仍算同一次批准）区分。计划态 MUST NOT 显示「已排期／已改期」；「调整时间」改的是计划行。这一改写在语义上等价于重新发起该行（该行采纳勾选重置为未勾选或需人重新确认）。

#### Scenario: 计划态调整时间后凭证作废

- **WHEN** 人在计划态对某行点「调整时间」并保存新时间
- **THEN** 该行被改写为新的计划行；该行之前的凭证作废——agent 若用旧凭证调用写工具会被回落为普通审批门；该行需人重新勾选

#### Scenario: 调整时间不写盘

- **WHEN** 人在计划态点「调整时间」并保存
- **THEN** 不产生任何写入调用（尚未写盘）；结果态之前不显示「已排期／已改期」标签

### Requirement: 写入映射与 inbox 参数、不降级规则

确认卡的三种结果到写入 API 的映射 SHALL 是一条一次调用：每条 `adopt=true` 的行各自调用一次 `schedule_create_item` / `schedule_update_item` / `schedule_delete_item`（按 `op`），按卡片行序串行执行；`adopt=false` 的行 MUST NOT 产生任何写入调用；`reject_all=true` 时 MUST NOT 产生任何写入调用（含已勾选的行）。单行失败 SHALL NOT 阻断后续行，各行结果 SHALL 如实回报。`schedule_create_item` 与 `schedule_update_item` SHALL 接受可选入参 `toInbox`（bool，缺省 `false`，缺省时行为与加该参数之前逐项相同）；`schedule_delete_item` MUST NOT 接受 `toInbox`。`toInbox=true` 与显式 `plainDate` 同传时 SHALL 以 `toInbox` 为准并清除 `plainDate`。适配层未落地或不支持该参数时，`toInbox=true` 的行 SHALL 返回结构化失败（`retryable=false`），MUST NOT 静默降级为带 `plainDate` 的直接落盘写入。

#### Scenario: 缺省不改变现状

- **WHEN** 模型调用 `schedule_create_item` 不带 `toInbox`
- **THEN** 行为与加该参数之前逐项相同：带 `plainDate` 就落盘，不带就是收件箱条目

#### Scenario: toInbox 与 plainDate 冲突以 toInbox 为准

- **WHEN** 某行 `toInbox=true` 且 `write.plainDate` 为 `2026-12-31`
- **THEN** 写入后 item 的 `plainDate` 为空；不产生带 `2026-12-31` 的落盘条目

#### Scenario: 适配层未落地时不降级

- **WHEN** 某行 `toInbox=true`，适配层对该参数返回不支持
- **THEN** 该行返回结构化失败且 `retryable=false`；item 的 `plainDate` 保持原值；MUST NOT 出现「人勾了落 inbox 却直接落盘」的结果

#### Scenario: 删除不接受落 inbox 参数

- **WHEN** 模型给 `schedule_delete_item` 传 `toInbox`
- **THEN** 结果是 `TOOL_ARGS_INVALID`（入参模型拒绝未知键），删除本身不发生

#### Scenario: 单行失败不阻断后续行

- **WHEN** 三行都被采纳，第 2 行的写入返回结构化失败
- **THEN** 第 1、3 行照常执行，第 2 行的失败如实出现在回报里；工具不抛异常、不中断回合

### Requirement: 卡片参数校验与发卡前置（不做 A-7 预读展示）

`schedule_confirm_write_plan` SHALL 接受 1–50 行、每行 `{rowId, op, targetId?, write, reason}`，`op` 取 `create` / `update` / `delete`，`reason` MUST 非空（审计留痕用，**不在卡片上展示**）。行数为 0、超过 50、`rowId` 重复或 `reason` 为空时 SHALL 返回 `TOOL_ARGS_INVALID` 且不落任何计划（不注册 `plan_id`）。工具 SHALL 在发卡前读 `GET /schedule/state` 解析每行的展示字段（目标名、项目、时间／前后时间、操作）——只为「人逐行可见待审条目本身」；MUST NOT 在这一步组装或展示 A-7 四类信息，MUST NOT 做 mini 侧执行前预检或冲突拦截。读失败时不发卡、返回结构化失败。工具 MUST NOT 在发卡前向人提问。

#### Scenario: 行数越界是参数错误

- **WHEN** 模型用 0 行或 51 行调用 `schedule_confirm_write_plan`
- **THEN** 结果是 `TOOL_ARGS_INVALID`，日志里没有该计划的记录，也没有向人提问

#### Scenario: 缺改动理由是参数错误

- **WHEN** 某一行 `reason` 为空串
- **THEN** 结果是 `TOOL_ARGS_INVALID`，不发卡

#### Scenario: 发卡载荷只含逐行可见条目

- **WHEN** 模型用两行合法计划调用 `schedule_confirm_write_plan`，预读成功
- **THEN** 卡片每行有目标、项目、操作、时间（前后）；MUST NOT 含 A-7 的 schema／上下文／改动理由文档区；计划注册进进程内存（`plan_id`）；日志记一条 `question/asked`（`kind: "schedule-plan"`，带 `plan_id` / 行数 / `round` / `expires_at`），不含行正文

#### Scenario: 预读失败不发卡

- **WHEN** 预读 `GET /schedule/state` 失败（连接被拒或返回 5xx）
- **THEN** 结果是结构化失败（`NETWORK_ERROR`，带结构化 code 且 `retryable` 为真）；没有登记计划；没有向人提问
