# Spec Delta

## MODIFIED Requirements

### Requirement: serve 把会话日志作为事件流输出

系统 SHALL 提供 `minihns serve --http`：启动一个会话（prompt 来自 `-p/--prompt`，必填非空）并在 `GET /events` 上以 SSE 输出该会话的日志——每条记录一帧，帧的 `id` 是该记录的 `seq`、`event` 是记录的事件类型、`data` 是**该记录整行的 JSON**（信封与 payload 都在里面）。不带 `--stream` 时事件流 MUST NOT 重排、合并、新增或改写日志里没有的事件；既有的 `stream/end` 终止帧（`reason=error` / `session_ended`）不落日志，是唯一例外，两种模式都保留。带 `--stream` 时 SHALL 在 durable 帧之间追加无 `id` 的 ephemeral 帧（兼容 `model/delta` / `reasoning/delta` 与统一 `model/chunk`），这些帧 MUST NOT 落日志。两种模式都 MUST NOT 把 HTTP 层的事实（连接、断开、状态码）写进日志。

#### Scenario: 一帧对应一条记录

- **WHEN** 一次不带 `--stream` 的 serve 会话跑完一步后正常收尾，客户端从连接开始读到底
- **THEN** 帧数与日志行数相同，每帧的 `id` 与 `event` 分别等于对应记录的 `seq` 与事件类型，`data` 解析后与日志那一行解析出的对象逐字段相等

#### Scenario: 事件流里没有日志里没有的事实

- **WHEN** 一次 serve 会话跑完，事件流与日志都在手上
- **THEN** 事件流里每个 durable `event` 值都在事件词表里，且日志里没有任何一条记录由连接、断开或 HTTP 请求产生

#### Scenario: 其它路径不给出事件流

- **WHEN** 客户端请求 `GET /`
- **THEN** 响应状态码为 404 且不是事件流，会话照常跑到自己的收尾

### Requirement: serve 复用一次性入口的装配与参数表

系统 SHALL 让 `serve` 的 flag 表是一次性 `run` 的表减去 `--events`、加上 `--host`、`--port` 与 `--stream`；`serve` MUST NOT 接受 `--events`。`--http` 是装饰：M7 只有 HTTP 这一种传输，带不带它跑的是同一个会话。serve 的会话 SHALL 走与 `run` 同一条装配路（配置层叠、工具白名单、provider 与密钥、窗口预算），配置失败与 `run` 同形。`session/start` 的 payload 里 `entry` SHALL 是 `serve`、`prompt` 是 `-p/--prompt` 的原文。

#### Scenario: serve 的 entry 是 serve

- **WHEN** 执行 `minihns serve --http -p "x"` 带 mock provider 与 fixture
- **THEN** `session/start` 的 payload 里 `entry` 为 `serve`、`prompt` 为 `x`

#### Scenario: 不带 --http 也是同一个会话

- **WHEN** 执行 `minihns serve -p "x"`（不带 `--http`）带 mock provider 与 fixture
- **THEN** 退出码为 0、stdout 只有 session id 一行，`session/start` 的 payload 里 `entry` 为 `serve`

#### Scenario: serve 不接受 --events

- **WHEN** 执行 `minihns serve --http -p "x" --events jsonl`
- **THEN** 退出码为 2、stderr 含 `INVALID_ARGUMENT`，且没有创建 session 日志

#### Scenario: serve 的窗口预算失败与 run 同形

- **WHEN** 执行 `minihns serve --http -p "x"` 带使触发线为 0 的 `--window` 与 `--reserve`
- **THEN** 退出码为 2、stderr 含 `INVALID_ARGUMENT`，且没有创建 session 日志

## ADDED Requirements

### Requirement: serve --stream 输出与 host 等价的帧序列

`serve --stream` SHALL 输出与 host 同一份 fixture 等价的帧序列：durable 帧逐字段相等，兼容 `model/delta` / `reasoning/delta` 帧与 `model/chunk` 帧按 event 名与 data 逐项相等；chunk 帧无 `id`、不落日志。会话收尾时 SHALL 先发 `stream/end`（`reason=session_ended`）再结束响应。不带 `--stream` 时 MUST NOT 发 `model/delta` / `reasoning/delta` / `model/chunk`；既有的 `stream/end(reason=error, code=LOG_UNREADABLE)` 终止帧在两种模式下都保留。

#### Scenario: 与 host 帧序列相等

- **WHEN** 同一 fixture 分别跑 `serve --stream` 与 host，并从会话开头读到收尾
- **THEN** 两边的 durable 帧与 ephemeral 帧按 event 名与 data 逐项相等，直到 `stream/end`；比较时排除 `session/start` 与 `model/response.first_token_ms`

#### Scenario: 收尾发 stream/end

- **WHEN** `serve --stream` 的会话收尾
- **THEN** 客户端收到 `stream/end`（`reason=session_ended`），随后连接结束；日志里没有该帧

#### Scenario: 不带 --stream 没有增量帧

- **WHEN** 执行 `serve` 不带 `--stream`
- **THEN** 事件流只含 durable 帧与既有的 `stream/end` 终止帧，没有 `model/delta` / `reasoning/delta` / `model/chunk`
