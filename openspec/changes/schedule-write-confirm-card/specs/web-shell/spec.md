## ADDED Requirements

### Requirement: 壳渲染日程写入计划确认卡

壳 SHALL 在既有 pending 交互位（Composer 上方）渲染 `schedule/plan_asked` 对应的确认卡，MUST NOT 新增独立面板页或新路由。卡片 SHALL 是一张表格：每条日程写入一行，行内两列互相独立的开关「是否采纳」与「是否落 inbox」，两列 SHALL 默认都勾选；每行 SHALL 展示 A-7 四类信息（状态 / schema / 上下文 / 改动理由）。`op` 为 `delete` 的行 SHALL 只呈现「是否采纳」一个开关，并标注「删除无收件箱落点」。卡片底部 SHALL 有意见输入框、「全盘否定」按钮与「提交」按钮；「全盘否定」在意见 trim 后为空时 SHALL 不可提交。提交 SHALL 经 `requestJson` 发 `POST /sessions/{session_id}/schedule-plans/{plan_id}`（宿主路由；壳侧 `http.ts` 自动加 `/api` 前缀），体为 `{rows: [{row_id, adopt, to_inbox}], reject_all, opinion}`。同一时刻 SHALL 只展示队首一张卡片（沿用既有 `pendingInteractions` 语义）。带 `source: "plan_card"` 的 `approval/request` MUST NOT 被渲染成待审批条。`schedule/plan_answered` 到达、或对应 `tool/result` 的 outcome 为 `QUESTION_UNAVAILABLE` / `PLAN_ROUND_LIMIT` 时，卡片 SHALL 收口不再可交互。

#### Scenario: 表格与两列默认勾选

- **WHEN** 会话日志出现一条含两行（`op` 均为 `create` 或 `update`）的 `schedule/plan_asked`
- **THEN** pending 位出现一张表格，两行各有两个开关且初始都处于勾选态；每行可见状态 / schema / 上下文 / 改动理由四类信息；页面没有新增面板页或新路由

#### Scenario: 人改开关后提交

- **WHEN** 人取消第 2 行的「是否采纳」、取消第 1 行的「是否落 inbox」，然后点提交
- **THEN** 壳发出一次 `POST /sessions/{session_id}/schedule-plans/{plan_id}`（壳侧 URL 带 `/api` 前缀），体里第 2 行 `adopt` 为 `false`、第 1 行 `to_inbox` 为 `false`、其余为 `true`，`reject_all` 为 `false`

#### Scenario: 空意见不能全盘否定

- **WHEN** 意见输入框为空（或只有空白），人点「全盘否定」
- **THEN** 不发出请求，卡片保持未决；补写意见后按钮可点

#### Scenario: 全盘否定提交

- **WHEN** 人填意见「全部改到下周」并点「全盘否定」
- **THEN** 壳发出一次请求，`reject_all` 为 `true`、`opinion` 为「全部改到下周」；已勾选的开关值不改变请求语义（整批作废由后端与工具判定）

#### Scenario: delete 行只有一个开关

- **WHEN** 卡片某行 `op` 为 `delete`
- **THEN** 该行只呈现「是否采纳」开关，并显示「删除无收件箱落点」；提交体里该行 `to_inbox` 为 `false`

#### Scenario: 卡片覆盖的审批请求不渲染成审批条

- **WHEN** 会话日志出现一条带 `source: "plan_card"` 的 `approval/request`
- **THEN** 壳不显示待审批条（没有批准 / 拒绝按钮）；`source` 缺省或为其它值的 `approval/request` 行为不变

#### Scenario: 问不到人时卡片收口

- **WHEN** 对应 `tool/result` 的 outcome 为 `QUESTION_UNAVAILABLE`
- **THEN** 卡片从 pending 位消失且不再可交互；壳不把它当作已提交

#### Scenario: 同一时刻只展示队首

- **WHEN** 日志里先后出现两张未应答的确认卡
- **THEN** 壳只展示先出现的那一张；第二张在第一张收口之后才出现
