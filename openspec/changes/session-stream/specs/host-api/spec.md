# Spec Delta

## MODIFIED Requirements

### Requirement: 事件流是日志的逐行镜像

`GET /sessions/{id}/events` SHALL 是 SSE：每个 durable 帧的 `id` 是该记录的 `seq`、`event` 是类型、`data` 是整行记录的 JSON；游标来自 `?from=` 或 `Last-Event-ID`，`0` 合法、负数与非整数是 `400`；`?snapshot=1` 时 SHALL 先发一帧 `event: snapshot`（含 `session_id`、`status`、`last_seq` 与折叠后的 `messages`），随后从 `last_seq + 1` 继续送 durable 帧。H2 还 SHALL 在 durable 帧之间送 `event: model/delta` / `reasoning/delta` 的 ephemeral 兼容帧：无 `id`、不落日志、不参与游标；`model/delta` 的 `data` 是 `{step_id, index, text}`，`reasoning/delta` 是 `{step_id, index, text, kind:"reasoning"}`（`kind` 是既有字段）。P2 起 SHALL 另送 `event: model/chunk` 的统一 chunk 帧，`data` 是 `StreamChunk` 载荷，同样无 `id`、不落日志、不参与游标；写 durable 记录之前 SHALL 先写完已排队的 chunk 帧。

增量的单位是**步**（一次模型往返），不是轮：`step_id` 与同一步 durable `model/response` 载荷里的 `step_id` 同值。旧键 `turn_id` MUST NOT 再出现。

#### Scenario: 帧与日志逐字段相等

- **WHEN** 跑完一个会话后从 0 读事件流
- **THEN** durable 帧数等于日志行数，逐帧的 `data` 解析后与对应记录相等

#### Scenario: snapshot 后只送新帧

- **WHEN** 会话已有 10 条记录时带 `snapshot=1` 连接
- **THEN** 第一帧是 `snapshot` 且 `last_seq` 为 9，之后只送 `seq > 9` 的 durable 帧

#### Scenario: delta 是 ephemeral 帧

- **WHEN** 一次流式模型调用正在生成正文
- **THEN** 客户端收到若干无 `id` 的 `model/delta` 帧与 `model/chunk` 帧，随后收到一条 durable `model/response`；日志里没有这些记录，重连后也不补

#### Scenario: delta 带步 id 而不是轮 id

- **WHEN** 一轮里跑了两步，只有第二步在流式输出
- **THEN** 这些 `model/delta` 帧的 `step_id` 都是第二步的 id，与那条 `model/response` 的载荷一致

#### Scenario: chunk 在 tool/call 之前

- **WHEN** 模型流式产生工具参数后落盘 `tool/call`
- **THEN** SSE 在 `tool/call` 之前出现 `tool-call-delta` 的 `model/chunk` 帧，且该帧没有 `id`

### Requirement: health 报告流式能力

`GET /health` SHALL 保持 `protocol: 1`，并在响应中给出 `features: ["delta", "chunks"]`；未知该字段的客户端 MUST 能继续工作。`chunks` 表示服务端会发 `event: model/chunk`；只认 `delta` 的客户端可继续读兼容帧。

#### Scenario: health 带 delta 与 chunks 能力

- **WHEN** 请求 `GET /health`
- **THEN** 响应含 `protocol: 1` 与 `features: ["delta", "chunks"]`

### Requirement: 鉴权是 Bearer token

除 `GET /health`、合法的 CORS 预检（`OPTIONS` 且带 `Access-Control-Request-Method`）以及启用静态资源时的静态 `GET|HEAD` 外，所有端点 SHALL 要求 `Authorization: Bearer <token>`；当前 token 从 `MINIHNS_HOST_TOKEN` 读，可选的前一 token 从 `MINIHNS_HOST_TOKEN_PREVIOUS` 读，两者都至少 32 字符；任一缺失长度要求或两者相等 SHALL 让启动以退出码 2 结束且不建日志。两个 token 在轮换窗口内都 SHALL 被接受，比较 MUST 使用常量时间。token MUST NOT 进日志、错误 detail、`session/start` 或 URL；缺 token 或 token 不符 SHALL 返回 `401` 且不写会话记录。静态 `GET|HEAD` 的豁免范围严格等于「静态资源只读路由」里列出的路径；MUST NOT 扩展到其它 GET 或任何变更方法。

#### Scenario: 无 token 被拒

- **WHEN** 不带 Authorization 请求 `GET /sessions`
- **THEN** 返回 401，`error.code` 为 `UNAUTHORIZED`，没有新日志

#### Scenario: health 免鉴权

- **WHEN** 不带 token 请求 `GET /health`
- **THEN** 返回 200 与 `{protocol: 1, sessions: <n>, features: ["delta", "chunks"]}`，不因缺少 token 被拒

#### Scenario: 轮换窗口内旧 token 仍可用

- **WHEN** 启动时同时设置 current 与 previous，分别用两者请求 `GET /sessions`
- **THEN** 两次都返回 200
