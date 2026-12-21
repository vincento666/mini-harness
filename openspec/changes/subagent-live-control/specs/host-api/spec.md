## MODIFIED Requirements

### Requirement: 取消只结束当前轮

`POST /sessions/{id}/cancel` SHALL 只取消当前正在跑的轮：日志写 `error/abort`、`step/end(ABORTED)`、`turn/end(ABORTED)`，会话回到空闲并返回 `202`；本次进程内持有句柄但没在跑的根会话 SHALL 是 `200` 且不写任何记录；根会话 MUST NOT 因此结束。取消 MUST NOT 清空队列：队列里的下一条在轮收尾后照常开新轮。

`{id}` SHALL 也接受**运行中的子会话** id；子会话的响应形状、收尾方式与边界口径见「子会话取消句柄的登记时机」「取消子会话接受即返回」与「取消子会话的响应与口径」。「会话 MUST NOT 因此结束」这一句只约束根会话——子会话本来就是 one-shot，取消后按既有收尾路径写 `session/end` 并结束。

#### Scenario: 取消后会话还能继续

- **WHEN** 轮进行中 POST cancel，等它收尾后再 POST 一条消息
- **THEN** 取消轮以 `ABORTED` 收尾，第二条消息正常开新轮并跑完

#### Scenario: 取消不清空已排队的消息

- **WHEN** 轮进行中已经排了一条消息，然后 cancel
- **THEN** 当前轮以 `ABORTED` 收尾，排队的那条随后开新轮，日志里两条 `user/message` 都在

#### Scenario: 根会话的口径一个字不变

- **WHEN** 一个空闲的根会话收到 `POST /sessions/{id}/cancel`
- **THEN** 返回 `200 {"cancelled": false}`，不写任何记录，会话不结束

## ADDED Requirements

### Requirement: 子会话取消句柄的登记时机

宿主 SHALL 在子会话**起跑之前**取得它的取消句柄，且与活登记**同一次调用**完成：从子会话以 `status == "running"` 出现在 `GET /sessions` 的那一刻起，`POST /sessions/{id}/cancel` MUST 能命中它，MUST NOT 存在「读面可见、取消面 404」的窗口。句柄 SHALL 是子会话自己正在等的那个取消信号，MUST NOT 是副本或代理。

#### Scenario: 取消只动那一个子会话

- **WHEN** 一个根会话派发了两个并行子会话，对其中一个 `POST /sessions/{child_a}/cancel`
- **THEN** `child_a` 按 `ABORTED` 收尾，`child_b` 照常跑完，父轮最后以 `MODEL_COMPLETED` 收尾、父日志没有 `error/abort`

#### Scenario: 派发后立刻取消也留下闭合日志

- **WHEN** 子会话刚被派发、还没写出 `session/start` 就收到取消
- **THEN** 它仍然写出 `session/start` 与 `session/end(ABORTED)`，列表里没有该 `session_id` 的 `running` 残留，`on_child_started` 与 `on_child_finished` 各一次

### Requirement: 取消子会话接受即返回

取消请求 SHALL 在**被接受时**返回，MUST NOT 等待子会话静止。被取消的子会话 SHALL 以自己的既有取消收尾路径收尾：`error/abort` → `step/end(ABORTED)` → `turn/end(ABORTED)` → `session/end`（`stop_reason == "ABORTED"`）。

取消动作本身 MUST NOT 写父日志、MUST NOT 追加 durable 记录、MUST NOT 新增事件类型、MUST NOT 新增端点路径；子会话的读面条目 SHALL 仍是九键，`protocol` SHALL 保持 `1`。

#### Scenario: 接受即返回

- **WHEN** 子会话的模型调用还挂在 provider 上时收到取消
- **THEN** 响应先回来（`202`），子日志稍后才出现 `session/end(ABORTED)`；响应体不包含子会话的收尾原因

#### Scenario: 取消不留痕到父日志

- **WHEN** 子会话被取消、父轮跑完之后检查父日志
- **THEN** 父日志只有那一对 `subagent` 的 `tool/call` 与 `tool/result`，没有 `error/abort`、没有新事件类型，`protocol` 仍是 `1`、`capabilities` 仍五键

### Requirement: 取消子会话的响应与口径

运行中子会话被取消 SHALL 返回 `202` 与 `{"cancelled": true}`，其形状 MUST 与根会话逐字相同、MUST NOT 新增响应字段。索引里已收尾且 `parent_session_id` 非空的子会话 SHALL 返回 `200 {"cancelled": false}`：读面认得它（`GET /sessions/{id}` 是 `200`），取消面 MUST NOT 说它不存在。从未出现过的 id SHALL 仍是 `404 SESSION_NOT_FOUND`。以上三条都 MUST NOT 写任何记录；重复取消同一个仍在跑的子会话 SHALL 仍是 `202` 且 MUST NOT 因此多写记录。

#### Scenario: 已收尾的子会话再取消不是 404

- **WHEN** 一个已经收尾（列表里 `status == "ended"`、`parent_session_id` 非空）的子会话收到 `POST /sessions/{child_id}/cancel`
- **THEN** 返回 `200 {"cancelled": false}`，不写任何记录，不改变该会话的任何日志

#### Scenario: 未知 id 仍是 404

- **WHEN** 用一个从未出现过的 id `POST /sessions/{id}/cancel`
- **THEN** 返回 `404 SESSION_NOT_FOUND`，不写任何记录

#### Scenario: 重复取消是幂等的

- **WHEN** 对一个仍在跑的子会话连续两次 `POST /cancel`
- **THEN** 两次都是 `202 {"cancelled": true}`，子日志里不因此多出任何记录
