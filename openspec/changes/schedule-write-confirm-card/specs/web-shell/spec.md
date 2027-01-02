## ADDED Requirements

### Requirement: 壳渲染日程写入计划确认卡（同一张 `kind:'schedule'` 卡片的 `mode:'plan'`）

壳 SHALL 在既有 pending 交互位（Composer 上方；沿用 `pendingInteractions` 的「同一时刻只展示队首」语义）渲染确认卡，MUST NOT 新增独立面板页或新路由。确认卡 SHALL 是 `kind:'schedule'` 这一种卡片类型的 `mode:'plan'` 变体，与既有单行结果态 `mode:'created' | 'resched'` **共用卡片外壳与行渲染**，MUST NOT 新增卡片类型。卡片 SHALL 是一张表格：每条日程写入一行，行内两个**互相独立**的控件：「采纳」（勾选）与「落 inbox」（开关），默认值 SHALL 为**采纳默认勾选、落 inbox 默认关**。`op` 为 `delete` 的行 SHALL 只呈现「采纳」勾选、标注「删除无收件箱落点」、不呈现落 inbox 开关。卡片 MUST NOT 展示 A-7 四类信息（状态 / schema / 上下文 / 改动理由；无展开区）；卡片头 MUST NOT 显示批次摘要「将执行 N 条 · 其中 M 条落 inbox」；`plan_id` MUST NOT 渲染；计划级改动理由 MUST NOT 展示；MUST NOT 新增卡片内意见输入框（意见走引用回复）；MUST NOT 支持长按拖动。卡片头 SHALL 显示状态徽标（`待确认` / `执行中` / `已执行` / `计划已过期` / `已否决` / `已被新计划取代`）。提交 SHALL 经 `requestJson` 发 `POST /sessions/{session_id}/schedule-plans/{plan_id}`（宿主路由，壳侧 URL 自动带 `/api` 前缀），体为 `{rows: [{row_id, adopt, to_inbox}], reject_all, opinion}`。带 `source: "plan_card"` 的 `approval/request` MUST NOT 被渲染成待审批条。`question/asked` 的 `kind` 不为 `"schedule-plan"` 时（普通问答卡）行为 MUST NOT 改变。

#### Scenario: 表格与默认值

- **WHEN** 会话日志出现一条 `kind: "schedule-plan"` 的 `question/asked`（`plan_id` 在内存里取到两行 `mode:'plan'` 的正文）
- **THEN** pending 位出现一张 `kind:'schedule'`、`mode:'plan'` 的卡片，两行各有采纳勾选与落 inbox 开关，勾选初始为勾选态、开关初始为关；delete 行只呈现采纳勾选并显示「删除无收件箱落点」；页面没有新增面板页或新路由

#### Scenario: 卡片不展示 A-7 四类信息、摘要、planId、理由、意见框

- **WHEN** 卡片以 `mode:'plan'` 渲染
- **THEN** 不出现状态 / schema / 上下文 / 改动理由区块；卡片头不含「将执行 N 条」摘要；不出现 `plan_id`；没有计划级改动理由；没有意见输入框；没有长按拖动

#### Scenario: 人改控件后提交

- **WHEN** 人取消第 2 行的采纳勾选、打开第 1 行的落 inbox 开关，然后点提交
- **THEN** 壳发出一次 `POST /sessions/{session_id}/schedule-plans/{plan_id}`（壳侧 URL 带 `/api` 前缀），体里第 2 行 `adopt` 为 `false`、第 1 行 `to_inbox` 为 `true`、其余为默认值，`reject_all` 为 `false`

#### Scenario: 表头三态开关 + 文字描述，两个死 handler 接上线

- **WHEN** 人点表头三态 inbox 开关（`data-sp-all-inbox-toggle`）
- **THEN** 所有已采纳且非 delete 的行在「全部落 inbox」与「全部不落」之间切换；`data-sp-all-inbox` 与 `data-sp-all-local` 两个 handler 已接上线（点击后分别把已采纳非 delete 行设为落 inbox / 不落）；全选采纳（`data-sp-all-adopt`）可全选 / 取消全选；表头为**单个三态开关 + 文字描述**，不是两个独立按钮

#### Scenario: 整批否决

- **WHEN** 人点「整批否决」
- **THEN** 壳发出一次请求，`reject_all` 为 `true`；不要求意见（意见走引用回复，卡片内无意见输入框）；已勾选的开关值不改变请求语义（整批作废由后端与工具判定）

#### Scenario: 卡片覆盖的审批请求不渲染成审批条

- **WHEN** 会话日志出现一条带 `source: "plan_card"` 的 `approval/request`
- **THEN** 壳不显示待审批条（没有批准 / 拒绝按钮）；`source` 缺省或为其它值的 `approval/request` 行为不变

#### Scenario: 同一时刻只展示队首

- **WHEN** 日志里先后出现两张未应答的确认卡
- **THEN** 壳只展示先出现的那一张；第二张在第一张收口之后才出现

### Requirement: 计划态与结果态的语义隔离，撤销只做单行

计划态（`待确认`）行内 MUST NOT 显示「已排期／已改期」标签（尚未写盘），SHALL 保留「调整时间」与「去日程」；其中「调整时间」修改的是**计划行**（不写盘）。执行后（结果态）行内才 SHALL 出现 调整时间／去日程／**撤销**（单行）。壳 MUST NOT 提供「撤销整批」入口、MUST NOT 引入批量 undo 语义；每次撤销只撤一条已提交的写。整批否决 SHALL 保留。执行按勾选行执行（可只执行一部分）。

#### Scenario: 计划态没有已排期／已改期

- **WHEN** 卡片处于计划态
- **THEN** 行内不出现「已排期」或「已改期」标签；行内有「调整时间」「去日程」；没有「撤销」按钮

#### Scenario: 计划态调整时间改的是计划行

- **WHEN** 人在计划态点某行「调整时间」并保存新时间
- **THEN** 该行计划行被改写（不写盘）；该行凭证作废（需重新勾选）；页面没有写入调用

#### Scenario: 结果态只有单行撤销

- **WHEN** 计划执行完成，结果态渲染
- **THEN** 已写入行内出现 调整时间／去日程／撤销（单行）；整个卡片 MUST NOT 出现「撤销整批」按钮或任何批量撤销入口；点某行撤销只撤该行一条

### Requirement: 过期态与倒计时（服务端权威 deadline、客户端只显示）

确认卡 SHALL 按服务端 `expires_at`（绝对 deadline）渲染倒计时：客户端只显示剩余时间，MUST NOT 自行判定过期；刷新后按同一 `expires_at` 重算剩余，MUST NOT 重新计时。计划过期后（`expired`），卡片 SHALL 渲染为历史态只读：无采纳／落 inbox／执行／整批否决，**只留「重新生成」**；提示文案 SHALL 说明「计划已过期，未执行任何改动；可引用这条消息回复修改意见，或直接重新生成新计划」。过期 MUST NOT 产生任何写入。`plan_id` 在内存不存在（进程结束）时 SHALL 按过期只读态渲染（只留「重新生成」）。

#### Scenario: 倒计时按服务端 deadline

- **WHEN** 卡片含 `expires_at`（绝对时间）并渲染
- **THEN** 倒计时按 `expires_at - now` 显示剩余；客户端不因倒计时归零而自行把计划判为过期（以服务端状态为准）

#### Scenario: 过期只留重新生成

- **WHEN** 计划状态为 `expired`
- **THEN** 卡片只留「重新生成」按钮（以及过期提示文案），没有采纳／落 inbox／执行／整批否决控件

#### Scenario: 重新生成

- **WHEN** 人在过期卡片上点「重新生成」
- **THEN** 壳发出一条消息请求 agent 生成新计划（新 `plan_id`）；旧 `plan_id` 不可复活

#### Scenario: 进程结束后重放为过期态

- **WHEN** 页面刷新后按 `plan_id` 取不到计划正文（`GET` 返回 404）
- **THEN** 卡片按过期只读态渲染（只留「重新生成」），不静默当作已确认

### Requirement: 刷新后按 plan_id 从内存重放，成员会话只读

刷新页面后，壳 SHALL 据会话日志里 `question/asked` 的 `plan_id` 调 `GET /sessions/{session_id}/schedule-plans/{plan_id}` 取回计划正文并从内存重放同一张卡片（行、默认值、状态）；MUST NOT 从会话事件日志读取计划正文（日志不含正文）。成员会话（子代理 / 成员）对计划卡 SHALL 只读：采纳勾选、落 inbox 开关、整批否决、执行、调整时间、撤销均不可操作；MUST NOT 发出应答请求。

#### Scenario: 刷新重放

- **WHEN** 页面刷新（会话事件重新加载）且该 `plan_id` 仍在宿主内存
- **THEN** 壳调 `GET` 取回正文并重放同一张 `mode:'plan'` 卡片；不请求日志里的计划正文

#### Scenario: 成员会话只读

- **WHEN** 成员会话收到同一张计划卡
- **THEN** 卡片只读（全部控件禁用，无执行 / 整批否决 / 调整时间 / 撤销可用）；发出应答会被拒
