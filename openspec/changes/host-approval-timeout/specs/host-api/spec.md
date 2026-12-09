# Spec Delta

## MODIFIED Requirements

### Requirement: 审批应答是 HTTP 回程

`POST /sessions/{id}/approvals/{tool_call_id}` SHALL 用请求体的 `decision`（`approve` 或 `deny`）回答该会话里正在等待的审批，并让内核写 `approval/response`（`APPROVED` / `DENIED`；超时路径写 `UNAVAILABLE`）；未知或已失效的 `tool_call_id` SHALL 是 `404`；等待超过宿主配置的审批超时 SHALL 以 `APPROVAL_UNAVAILABLE` 塌成拒绝结果（`approval/response.decision` 为 `UNAVAILABLE`、工具结果为 `DENIED_BY_APPROVAL`、`error/fence.code` 为 `APPROVAL_UNAVAILABLE`）。超时 SHALL 来自启动配置 `--approval-timeout`：缺省 `300` 秒；`0` 表示无限等待（MUST NOT 在 300 秒或任何固定时刻自动塌成拒绝）；`> 0` 时按该秒数超时。host 的审批 MUST NOT 读 stdin。

问答门 `POST /sessions/{id}/questions/{question_id}` SHALL 使用同一启动配置：超时塌成 `None`（未决问题），`0` 表示无限等待。

#### Scenario: 批准一次写

- **WHEN** 轮因 `write` 停在审批上，POST 该 `tool_call_id` 且 `decision` 为 `approve`
- **THEN** 返回 200，日志写 `approval/response(APPROVED)`，随后该 `tool/result` 为 `OK`

#### Scenario: 拒绝一次写

- **WHEN** 同一形状的请求 `decision` 为 `deny`
- **THEN** 日志写 `approval/response(DENIED)`，该调用是 `DENIED_BY_APPROVAL`，轮以 `FENCE_DENIED` 收尾

#### Scenario: 有界超时不自动批准

- **WHEN** 以 `--approval-timeout 5` 启动 host，轮因 `write` 停在审批上且无人应答
- **THEN** 约 5 秒后日志写 `approval/response(decision: UNAVAILABLE)`，该调用是 `DENIED_BY_APPROVAL`，`error/fence.code` 为 `APPROVAL_UNAVAILABLE`，日志没有 `approval/response(APPROVED)`

#### Scenario: 零表示无限等待

- **WHEN** 以 `--approval-timeout 0` 启动 host，轮因 `write` 停在审批上，超过 300 秒仍无人应答
- **THEN** 该轮仍在等审批；等待期间第一条额外消息返回 `202` 且 `queued` 为 true，第二条额外消息返回 429 `SESSION_BUSY`；随后 POST `cancel` 让等待塌成 `UNAVAILABLE`，已排队的消息在轮收尾后开新轮

#### Scenario: 零配置下应答仍然生效

- **WHEN** 以 `--approval-timeout 0` 启动 host，轮停在审批上，稍后 POST `decision` 为 `approve`
- **THEN** 返回 200，`approval/response(APPROVED)`，工具结果为 `OK`，不因超时先塌成 `UNAVAILABLE`

## ADDED Requirements

### Requirement: 事件流空闲心跳

`GET /sessions/{id}/events` SHALL 在连接空闲超过服务端固定间隔（`15 s`）时发送 SSE 注释心跳帧：以 `:` 开头的行加一个空行（例 `: keepalive\n\n`）。心跳 MUST NOT 带 `id` / `event` / `data`，MUST NOT 落日志，MUST NOT 参与 `Last-Event-ID` 游标或改变重连补帧语义；按 SSE 规范客户端 MUST 忽略注释行。心跳不属于 durable 帧，MUST NOT 破坏「事件流是日志的逐行镜像」的逐条对应。`/history/events` 是有界回放，MUST NOT 发心跳；`serve --http` 的帧序列不变。

#### Scenario: 空闲连接收到心跳

- **WHEN** 客户端订阅一个空闲会话的 `/events` 并保持不发送任何帧超过一个心跳间隔
- **THEN** 收到至少一个 `: keepalive` 注释帧，且该帧没有 `id` / `event` / `data` 字段

#### Scenario: 心跳不改变日志与游标

- **WHEN** 一个连接收到若干心跳后断开，再用 `Last-Event-ID` 重连
- **THEN** 日志没有新增记录，重连补帧与没有心跳时逐条相同

#### Scenario: 历史回放不发心跳

- **WHEN** 客户端请求 `/sessions/{id}/history/events?from=0`
- **THEN** 响应里没有任何注释心跳帧，送完记录后照常发 `stream/end(history_complete)`
