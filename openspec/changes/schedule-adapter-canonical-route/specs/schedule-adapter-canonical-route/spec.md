## ADDED Requirements

### Requirement: 适配进程同时接受 canonical 与兼容前缀

适配进程 SHALL 同时接受 canonical 上游路径 `/api/*` 与兼容路径 `/schedule/*`，两条前缀 SHALL 剥去前缀后落到**同一张路由表**（同一份实现），MUST NOT 为其中一条另写一份分支。端点集合 MUST NOT 随前缀变化：canonical 前缀下 MUST NOT 出现契约面外端点。SSE 端点 SHALL 在两条前缀下都可连接。

#### Scenario: 两条前缀命中同一实现

- **WHEN** 分别请求 `GET /api/state` 与 `GET /schedule/state`
- **THEN** 两者都返回 200，响应体逐字段相等，`X-Schedule-Epoch` 与 `X-Schedule-Revision` 相同

#### Scenario: 跨前缀读写同源

- **WHEN** 经 `POST /api/items` 创建一条 item，再经 `GET /schedule/items/{id}` 读取；再经 `PUT /schedule/items/{id}` 更新后经 `GET /api/items/{id}` 读取
- **THEN** 两次读取都命中同一条 item，且更新后的字段可见

#### Scenario: 兼容路径不回归

- **WHEN** 请求既有的 `/schedule/*` 端点（state / items / projects / stages / workspace / timer / export / import / undo / redo / events）
- **THEN** 行为与本轮改动前一致

#### Scenario: 前缀之外不暴露端点

- **WHEN** 请求 `/api/proposals`、`/schedule/proposals`、`/api/clear-workspace`、`/schedule/clear-workspace`
- **THEN** 全部返回 404，且响应带错误信封

### Requirement: canonical 端点面完整且缺端点即启动失败

适配进程 SHALL 暴露 11 契约 §2 的 canonical 端点面（含 `GET /api/items/{id}`，去前缀键 `GET /items/:id`）。单条目读 SHALL 由适配进程用 core 副本自读（NOT 代理冻结源 workbench——该仓只读且没有单条目读端点）；id 不存在时 SHALL 返回 404 `SCHEDULE_ITEM_NOT_FOUND` 与结构化错误信封，MUST NOT 返回 405（无路由）或 500。适配进程 SHALL 在启动时把路由表与 canonical 端点面逐条对账，MUST NOT 在缺端点的情况下继续启动。

#### Scenario: canonical 单条目读读出条目

- **WHEN** 请求 `GET /api/items/{id}`（该 id 存在）
- **THEN** 返回 200，响应体为 `{item: …}`，并带 `X-Schedule-Epoch` 与 `X-Schedule-Revision` 头；同一 id 经 `GET /schedule/items/{id}` 读取逐字同体

#### Scenario: 单条目读缺项是结构化 404

- **WHEN** 请求 `GET /api/items/{id}`（该 id 不存在）
- **THEN** 返回 404 且错误信封为 `{error, errorDetail{code: "SCHEDULE_ITEM_NOT_FOUND", detail, retryable: false, …}}`；MUST NOT 是 405 或 500

#### Scenario: 端点面缺一条即启动失败

- **WHEN** 路由表缺少任一条 canonical 端点
- **THEN** 适配进程启动即报错并指出缺哪几条，MUST NOT 起进程后让该端点在请求时落成 404／405

### Requirement: mini 侧日程工具不再有 includePending 入参

`schedule_get_state` 的入参模型 SHALL NOT 含 `includePending`；该工具 MUST NOT 请求 `/api/proposals`，也 MUST NOT 回填 `pendingProposals`（`/api/proposals` 路由在 workbench 与适配进程上都不存在）。`schedule_get_state` 的工具契约描述 MUST NOT 再提到 `includePending`。

#### Scenario: includePending 不存在

- **WHEN** 取 `schedule_get_state` 的入参模型 JSON Schema
- **THEN** `properties` 里没有 `includePending`；再以 `{"includePending": true}` 校验该模型则报非法入参

#### Scenario: 只打 canonical state

- **WHEN** 调用 `schedule_get_state` 并记录全部出站请求
- **THEN** 出站请求恰为一条 `GET /api/state`，没有任何指向 `/api/proposals` 的请求；返回体里有 `state`、没有 `pendingProposals`
