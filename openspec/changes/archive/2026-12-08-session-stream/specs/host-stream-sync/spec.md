# Spec Delta

## MODIFIED Requirements

### Requirement: 游标边界是明确的半开区间

`GET /events` 不带游标 SHALL 从 seq 0（含）开始；`?from=N` 与 `Last-Event-ID: N` SHALL 只发 `seq > N` 的 durable 帧。只有 durable 帧 SHALL 带 `id=seq`；`model/delta` / `reasoning/delta` / `model/chunk` / `stream/end` MUST NOT 带 `id`，也不参与游标。`model/chunk` 是 ephemeral 的统一 chunk 帧，重连时 MUST NOT 重放。

#### Scenario: 无游标从 0 开始

- **WHEN** 首次连接不传 from/Last-Event-ID
- **THEN** 收到 seq 0 起的全部 durable 记录

#### Scenario: from 是排他的

- **WHEN** 连接传 `from=7`
- **THEN** 第一条 durable 帧是 seq 8，seq 7 不重发

#### Scenario: delta 不移动游标

- **WHEN** 客户端收到 `model/delta`、`reasoning/delta` 或 `model/chunk`
- **THEN** 帧没有 `id`，客户端不更新 last_seq

#### Scenario: chunk 不参与重连补帧

- **WHEN** 客户端断开后带 `Last-Event-ID` 重连
- **THEN** 只补 `seq > 游标` 的 durable 帧；断开期间的 chunk 不重放
