# Spec Delta

## ADDED Requirements

### Requirement: 只读事件回放

`GET /sessions/{id}/history/events` SHALL 是只读 SSE：对任意有日志的会话（活句柄、已结束句柄、跨重启后的磁盘索引条目）按 seq 顺序逐条送 durable 记录，帧的 `id` 是该记录 `seq`、`event` 是类型、`data` 是整行记录 JSON（与 `/events` 的 durable 帧同编码）。**活会话 SHALL 可回放**（读面与订阅面分离：回放只读已落盘 durable 记录，不接管、不续流；未完成步骤的过程不承诺，与 snapshot 口径一致）；该条已由人裁项 4 于 2026-12-09 裁定开放。游标来自 `?from=` 或 `Last-Event-ID`：`?from=N` 从 seq N 起（含 N，`0` 是合法起点，用来拿整份日志）；`Last-Event-ID: N` 是半开续读（只送 seq > N）；负数与非整数 `400 INVALID_ARGUMENT`。送完请求时刻现存记录后 SHALL 发 `stream/end`（`reason=history_complete`）再关闭响应。该端点 MUST NOT 追加日志、MUST NOT 改变会话 status 或 `last_seq`、MUST NOT 注册活句柄、MUST NOT 发 ephemeral 帧或 snapshot、MUST NOT 接受日志路径参数（含查询串、请求体或任何等价的按路径读入口）。鉴权与来源栅栏同既有端点；限流归读类（不进变更类限流），SSE 连接计入既有上限。未知 id SHALL `404 SESSION_NOT_FOUND`；日志读不动 SHALL 发 `stream/end(reason=error, code=LOG_UNREADABLE)` 后关闭。

#### Scenario: 重启后回放已结束会话

- **WHEN** 会话跑完一轮并结束，host 进程重启，客户端 `GET /sessions/{id}/history/events?from=0`
- **THEN** 帧序列与该日志 durable 记录逐字段相等（`id`=seq），末帧为 `stream/end(history_complete)`

#### Scenario: 活会话只读回放

- **WHEN** 会话正在运行（句柄活），客户端 `GET /sessions/{id}/history/events?from=0`
- **THEN** 只送请求时刻已落盘的 durable 记录（含开放轮已落盘部分）后发 `stream/end(history_complete)`；会话 status 与 `last_seq` 不变、不注册新句柄、后续追加不被推送给该连接（跟随走 `/events`）

#### Scenario: 不接受按路径读日志

- **WHEN** 对 `history/events` 传 `?path=` / `?log=` 或请求体带日志路径，或任何等价按路径读入口
- **THEN** 路径参数被忽略且不读该路径（不返回任意文件内容）；非法形状按 `400 INVALID_ARGUMENT`，与「不提供原始日志下载」不变量一致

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

### Requirement: 错误是 JSON 信封

除静态资源与工件路由的 405（正文为空）以及静态资源的 404（正文为空）外，宿主的错误响应 SHALL 是 `{"error": {"code": "...", "detail": "..."}}`，HTTP 状态与 `code` 固定对应：`INVALID_ARGUMENT` 400、`UNAUTHORIZED` 401、`FORBIDDEN` 403、`SESSION_NOT_FOUND` 404、`ARTIFACT_NOT_FOUND` 404、`SESSION_BUSY` 409、`WORKSPACE_MISSING` 409、`PAYLOAD_TOO_LARGE` 413、`UNSUPPORTED_MEDIA_TYPE` 415、`TOO_MANY_SESSIONS` 429、`TOO_MANY_STREAMS` 429、`RATE_LIMITED` 429、`INTERNAL` 500；`detail` MUST NOT 含密钥、Authorization 或完整日志行。

#### Scenario: 未知会话是 404

- **WHEN** 请求一个不存在的 32 位 id
- **THEN** 返回 404 与 `SESSION_NOT_FOUND`，stderr 没有 traceback

#### Scenario: 超限体量是 413

- **WHEN** 请求体超过上限
- **THEN** 返回 413 与 `PAYLOAD_TOO_LARGE`，不解析请求体、不写会话记录

#### Scenario: 静态资源缺失是空正文 404

- **WHEN** 启用静态资源后请求 `GET /assets/nope.js`
- **THEN** 返回 404，正文为空，不回退 `index.html`

#### Scenario: 工作区缺失是 409

- **WHEN** 跨重启 resume 时日志里的工作区目录不存在（loopback-only 模式）
- **THEN** 返回 409 与 `WORKSPACE_MISSING`，不登记活句柄、不写日志