# Spec Delta

## MODIFIED Requirements

### Requirement: 事件流是日志的逐行镜像

`GET /sessions/{id}/events` SHALL 是 SSE：每个 durable 帧的 `id` 是该记录的 `seq`、`event` 是类型、`data` 是整行记录的 JSON；游标来自 `?from=` 或 `Last-Event-ID`，`0` 合法、负数与非整数是 `400`；`?snapshot=1` 时 SHALL 先发一帧 `event: snapshot`（含 `session_id`、`status`、`last_seq` 与折叠后的 `messages`），随后从 `last_seq + 1` 继续送 durable 帧。snapshot MUST NOT 补发 `last_seq` 之前的 `assistant/chunk`，也不承诺当前未完成步骤的过程；要从断点看过程，客户端 SHALL 用 `?from=` / `Last-Event-ID`。流式会话 SHALL 把每个 chunk 写成 `assistant/chunk` 记录并按 durable 帧送出（`id` 是 `seq`、`data` 是整行 JSON、参与游标与重连补帧）。H2 的 `model/delta` / `reasoning/delta` SHALL 继续作为无 `id` 的 live 兼容帧送出：`model/delta` 的 `data` 是 `{step_id, index, text}`，`reasoning/delta` 是 `{step_id, index, text, kind:"reasoning"}`；它们 MUST NOT 落日志、MUST NOT 参与游标、MUST NOT 在重连时重放。P3 起 MUST NOT 再送 `event: model/chunk`。写 durable 记录之前 SHALL 先写完已排队的兼容 delta 帧。

增量的单位是**步**（一次模型往返），不是轮：`step_id` 与同一步 durable `model/response` 载荷里的 `step_id` 同值。旧键 `turn_id` MUST NOT 再出现。

#### Scenario: 帧与日志逐字段相等

- **WHEN** 一次流式 host 会话跑完，客户端从 0 读到收尾
- **THEN** 每个 durable 帧（含 `assistant/chunk`）的 `event` 与 `data` 分别等于对应日志记录的 `type` 与整行 JSON，`id` 等于 `seq`

#### Scenario: chunk 只在日志与 durable 帧里出现一次

- **WHEN** 一次流式 host 会话产生正文增量
- **THEN** 日志里每个 chunk 恰好一条 `assistant/chunk`，SSE 里恰好一个同 `seq` 的 durable 帧，且没有与之重复的 `model/chunk` 帧

#### Scenario: 兼容帧无 id

- **WHEN** 客户端收到 `model/delta` 或 `reasoning/delta`
- **THEN** 帧不带 `id`，日志里没有对应记录

### Requirement: health 报告流式能力

`GET /health` SHALL 保持 `protocol: 1`，并在响应中给出 `features: ["delta", "chunks"]`；未知该字段的客户端 MUST 能继续工作。`chunks` 表示服务端会把流式 chunk 写成 `assistant/chunk` durable 记录并可按 `seq` 回放；只认 `delta` 的客户端可继续读兼容帧。

#### Scenario: health 带 delta 与 chunks 能力

- **WHEN** 请求 `GET /health`
- **THEN** 响应含 `protocol: 1` 与 `features: ["delta", "chunks"]`

#### Scenario: chunks 能力可按 seq 验证

- **WHEN** 客户端看到 `features` 含 `chunks`，并从 0 读到收尾
- **THEN** 事件流里有带 `id` 的 `assistant/chunk` 帧，且与日志里的同名记录逐条对应
