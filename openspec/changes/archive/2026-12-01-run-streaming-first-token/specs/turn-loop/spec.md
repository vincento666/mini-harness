# Spec Delta: turn-loop

## ADDED Requirements

### Requirement: 模型响应是唯一 durable 真相

`model/response` SHALL 继续是模型结果的唯一 durable 事件；MUST 不落 delta。响应 payload MUST 增加 `streamed`（bool）与 `first_token_ms`（number | null）：后者是从本次 `model/request` 到第一个非空正文或思考 delta 的毫秒数；没有收到 delta 时 MUST 为 null。该字段只作观测，MUST NOT 改变回合、工具、压缩或 replay 语义。

#### Scenario: 流式首 token

- **WHEN** provider 在流式路径返回第一个非空 delta
- **THEN** 同一步的 `model/response.payload.first_token_ms` 是大于 0 的数，`streamed=true`，日志里没有 `model/delta`

#### Scenario: 非流式

- **WHEN** provider 没有 delta（默认 run 或 `--no-stream`）
- **THEN** `first_token_ms=null`，`streamed=false`
