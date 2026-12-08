# Spec Delta: host-stream-sync

## MODIFIED Requirements

### Requirement: Host 主动终止发 stream/end

Host 在主动终止事件流时（业务/持久化错误、会话删除/结束、慢读者被断开等）SHALL 先发一个 ephemeral `stream/end` 帧：

```json
{ "reason": "error" | "session_ended" | "slow_consumer", "code": "<可选>" }
```

`reason=error` 时 `code` 必填；`session_ended` 与 `slow_consumer` 不带 `code`。`stream/end` MUST NOT 带 `id`、MUST NOT 落日志、MUST NOT 参与游标。

#### Scenario: 业务错误终止

- **WHEN** Host 读日志失败并决定终止流
- **THEN** 先发 `stream/end`（reason=error，code=LOG_UNREADABLE），再关闭响应

#### Scenario: 会话结束终止

- **WHEN** 会话被删除而事件流还开着
- **THEN** 先发 `stream/end`（reason=session_ended），再关闭响应

#### Scenario: 慢读者终止

- **WHEN** 订阅者队列积压超过上限
- **THEN** 先发 `stream/end`（reason=slow_consumer），再关闭该响应；其它订阅者与日志不受影响

#### Scenario: stream/end 不落日志与游标

- **WHEN** 客户端收到 `stream/end` 后重连（带或不带 `Last-Event-ID`）
- **THEN** 日志里没有 `stream/end` 记录；重放出来的 durable 帧序列不含它
