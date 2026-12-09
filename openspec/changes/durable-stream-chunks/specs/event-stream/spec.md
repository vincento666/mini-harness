# Spec Delta

## MODIFIED Requirements

### Requirement: serve 把会话日志作为事件流输出

系统 SHALL 提供 `minihns serve --http`：启动一个会话（prompt 来自 `-p/--prompt`，必填非空）并在 `GET /events` 上以 SSE 输出该会话的日志——每条记录一帧，帧的 `id` 是该记录的 `seq`、`event` 是记录的事件类型、`data` 是**该记录整行的 JSON**（信封与 payload 都在里面）。不带 `--stream` 时事件流 MUST NOT 重排、合并、新增或改写日志里没有的事件；既有的 `stream/end` 终止帧（`reason=error` / `session_ended`）不落日志，是唯一例外，两种模式都保留。带 `--stream` 时 SHALL 在 durable 帧之间追加无 `id` 的兼容 `model/delta` / `reasoning/delta` 帧；流式 chunk 本身 SHALL 作为 durable `assistant/chunk` 记录出现在日志与事件流里，MUST NOT 另有 ephemeral `model/chunk` 帧。两种模式都 MUST NOT 把 HTTP 层的事实（连接、断开、状态码）写进日志。

#### Scenario: 一帧对应一条记录

- **WHEN** 一次不带 `--stream` 的 serve 会话跑完一步后正常收尾，客户端从连接开始读到底
- **THEN** 帧数与日志行数相同，每帧的 `id` 与 `event` 分别等于对应记录的 `seq` 与事件类型，`data` 解析后与日志那一行解析出的对象逐字段相等

#### Scenario: 事件流里没有日志里没有的 durable 事实

- **WHEN** 一次 serve 会话跑完，事件流与日志都在手上
- **THEN** 事件流里每个 durable `event` 值都在事件词表里，且日志里没有任何一条记录由连接、断开或 HTTP 请求产生

#### Scenario: 其它路径不给出事件流

- **WHEN** 客户端请求 `GET /`
- **THEN** 响应状态码为 404 且不是事件流，会话照常跑到自己的收尾

### Requirement: serve --stream 输出与 host 等价的帧序列

`serve --stream` SHALL 输出与 host 同一份 fixture 等价的帧序列：durable 帧（含 `assistant/chunk`）逐字段相等，兼容 `model/delta` / `reasoning/delta` 帧按 event 名与 data 逐项相等；比较 SHALL 沿用既有归一化投影（排除 `session/start`、`user/message`、`context/assembled`、`model/request.tools` 与 `seq` / `ts` / `session_id`，并归一化 `model/response.first_token_ms`）。兼容帧无 `id`、不落日志、重连不补。会话收尾时 SHALL 先发 `stream/end`（`reason=session_ended`）再结束响应。不带 `--stream` 时 MUST NOT 发 `model/delta` / `reasoning/delta`，日志与事件流里也没有 `assistant/chunk`；既有的 `stream/end(reason=error, code=LOG_UNREADABLE)` 终止帧在两种模式下都保留。

#### Scenario: 与 host 帧序列相等

- **WHEN** 同一 fixture 分别跑 `serve --stream` 与 host，并从会话开头读到收尾
- **THEN** 两边的 durable 帧（含 `assistant/chunk`）与兼容 delta 帧按 event 名与 data 逐项相等，直到 `stream/end`；比较使用既有归一化投影（排除 `session/start`、`user/message`、`context/assembled`、`model/request.tools` 与 `seq` / `ts` / `session_id`，归一化 `first_token_ms`）

#### Scenario: 收尾发 stream/end

- **WHEN** `serve --stream` 的会话收尾
- **THEN** 客户端收到 `stream/end`（`reason=session_ended`），随后连接结束；日志里没有该帧

#### Scenario: 不带 --stream 没有增量

- **WHEN** 执行 `serve` 不带 `--stream`
- **THEN** 事件流只含 durable 帧与既有的 `stream/end` 终止帧，没有 `model/delta` / `reasoning/delta`，日志里也没有 `assistant/chunk`
