# Spec Delta

## ADDED Requirements

### Requirement: 已结束会话只读事件回放

`GET /sessions/{id}/history/events` SHALL 是只读 SSE：对任意有日志的会话（活句柄、已结束句柄、跨重启后的磁盘索引条目）按 seq 顺序逐条送 durable 记录，帧的 `id` 是该记录 `seq`、`event` 是类型、`data` 是整行记录 JSON（与 `/events` 的 durable 帧同编码）。游标来自 `?from=` 或 `Last-Event-ID`（半开区间，`0` 合法，负数与非整数 `400 INVALID_ARGUMENT`）。送完请求时刻现存记录后 SHALL 发 `stream/end`（`reason=history_complete`）再关闭响应。该端点 MUST NOT 追加日志、MUST NOT 改变会话 status 或 `last_seq`、MUST NOT 注册活句柄、MUST NOT 发 ephemeral 帧或 snapshot、MUST NOT 接受日志路径参数。鉴权与来源栅栏同既有端点；限流归读类（不进变更类限流），SSE 连接计入既有上限。未知 id SHALL `404 SESSION_NOT_FOUND`；日志读不动 SHALL 发 `stream/end(reason=error, code=LOG_UNREADABLE)` 后关闭。

#### Scenario: 重启后回放已结束会话

- **WHEN** 会话跑完一轮并结束，host 进程重启，客户端 `GET /sessions/{id}/history/events?from=0`
- **THEN** 帧序列与该日志 durable 记录逐字段相等（`id`=seq），末帧为 `stream/end(history_complete)`

#### Scenario: 只读回放零写入

- **WHEN** 对同一会话连续两次全量回放
- **THEN** 日志字节与 mtime 不变、索引不新增记录、`GET /sessions` 的 status 与 last_seq 不变

#### Scenario: 游标续读与坏游标

- **WHEN** 带 `Last-Event-ID: N` 重连
- **THEN** 只送 seq > N 的记录；`from=-1` 或 `from=abc` 是 400

#### Scenario: 终止帧不触发重连

- **WHEN** 壳收到 `stream/end(history_complete)`
- **THEN** 不发起重连（F14 状态机把该 reason 视同业务终止）

## MODIFIED Requirements

### Requirement: 不提供原始日志下载

Host MUST NOT 暴露按路径读取原始 JSONL 的接口，MUST NOT 提供整文件批量导出。远端 UI 只能通过 snapshot + durable SSE 读取日志投影——**包括已结束会话经 `history/events` 的逐条、按游标只读回放**；审计与 `replay` CLI 留在 Host 本机。逐条 durable SSE 不等于批量下载：`history/events` MUST NOT 一次返回整文件字节、MUST NOT 接受路径参数、MUST NOT 绕过游标语义。

#### Scenario: 没有 log 路径接口

- **WHEN** 远端请求任意 `/log?path=...` 或等价路径
- **THEN** 不是合法路由；不能读取 Host 文件系统

#### Scenario: 历史回放是投影不是下载

- **WHEN** 远端回放一个已结束会话
- **THEN** 只能经 `history/events` 逐条 durable 帧读取；不存在返回整份 JSONL 字节的响应

### Requirement: Host 主动终止发 stream/end

Host 在主动终止事件流时（日志读不动等持久化错误、会话删除/结束、慢读者被断开、只读回放送完等）SHALL 先发一个 ephemeral `stream/end` 帧：

```json
{ "reason": "error" | "session_ended" | "slow_consumer" | "history_complete", "code": "<可选>" }
```

`reason=error` 时 `code` 必填；`session_ended`、`slow_consumer` 与 `history_complete` 不带 `code`。`stream/end` MUST NOT 带 `id`、MUST NOT 落日志、MUST NOT 参与游标。

#### Scenario: 业务错误终止

- **WHEN** Host 读日志失败并决定终止流
- **THEN** 先发 `stream/end`（reason=error，code=LOG_UNREADABLE），再关闭响应

#### Scenario: 会话结束终止

- **WHEN** 会话被删除而事件流还开着
- **THEN** 先发 `stream/end`（reason=session_ended），再关闭响应

#### Scenario: 慢读者终止

- **WHEN** 订阅者队列积压超过上限
- **THEN** 先发 `stream/end`（reason=slow_consumer），再关闭该响应；其它订阅者与日志不受影响

#### Scenario: 只读回放终止

- **WHEN** `history/events` 送完现存记录
- **THEN** 先发 `stream/end`（reason=history_complete），再关闭响应；该帧不落日志

#### Scenario: stream/end 不落日志与游标

- **WHEN** 客户端收到 `stream/end` 后重连（带或不带 `Last-Event-ID`）
- **THEN** 日志里没有 `stream/end` 记录；重放出来的 durable 帧序列不含它