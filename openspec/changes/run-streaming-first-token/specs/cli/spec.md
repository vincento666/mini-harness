# Spec Delta: cli

## ADDED Requirements

### Requirement: `run` 可选流式

`minihns run` SHALL 接受 `--stream`。未给 `--stream` 时行为与 stdout（session id）MUST 与现状逐点一致；给 `--stream` 时 MUST 让 provider 走流式，并把正文增量写到 stdout。`--events jsonl` MUST 仍只输出 durable 日志，MUST NOT 输出 delta。

#### Scenario: 默认不流式

- **WHEN** 运行 `minihns run -p ...` 且不给 `--stream`
- **THEN** stdout 仍只有 session id（或 `--events jsonl` 的日志行），日志 `model/response.streamed=false`

#### Scenario: 流式正文

- **WHEN** 运行 `minihns run --stream -p ...`，mock 或真实 provider 返回正文 delta
- **THEN** delta 写到 stdout，日志 `model/response.streamed=true`
