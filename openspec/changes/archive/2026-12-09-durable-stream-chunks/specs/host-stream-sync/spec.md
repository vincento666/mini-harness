# Spec Delta

## MODIFIED Requirements

### Requirement: 游标边界是明确的半开区间

`GET /events` 不带游标 SHALL 从 seq 0（含）开始；`?from=N` 与 `Last-Event-ID: N` SHALL 只发 `seq > N` 的 durable 帧。只有 durable 帧 SHALL 带 `id=seq`；`assistant/chunk` 是 durable 帧，带 `id=seq`、参与游标、重连时 SHALL 按序补发。`model/delta` / `reasoning/delta` / `stream/end` MUST NOT 带 `id`，也不参与游标；兼容 delta 帧 MUST NOT 在重连时重放。P3 起 MUST NOT 有 `model/chunk` 帧。`snapshot` 的 `last_seq` SHALL 包含已经写出的 `assistant/chunk` 记录，后续 durable 帧从 `last_seq + 1` 继续。

#### Scenario: 无游标从 0 开始

- **WHEN** 首次连接不传 from/Last-Event-ID
- **THEN** 收到 seq 0 起的全部 durable 记录

#### Scenario: from 是排他的

- **WHEN** 连接传 `from=7`
- **THEN** 第一条 durable 帧是 seq 8，seq 7 不重发

#### Scenario: chunk 参与重连补帧

- **WHEN** 客户端断开后带 `Last-Event-ID` 重连
- **THEN** 断开期间的 `assistant/chunk` 按 `seq` 补发，每条恰好一次；兼容 delta 帧不补

#### Scenario: delta 不移动游标

- **WHEN** 客户端收到 `model/delta` 或 `reasoning/delta`
- **THEN** 帧没有 `id`，客户端不更新 last_seq

#### Scenario: snapshot 之后不重发 chunk

- **WHEN** snapshot 返回 `last_seq=42`，其中 42 是一条 `assistant/chunk`
- **THEN** 后续 durable 帧的 seq 从 43 起，41 与 42 都不重发；snapshot 不补当前未完成步骤的 chunk，过程要用 `?from=` / `Last-Event-ID`
