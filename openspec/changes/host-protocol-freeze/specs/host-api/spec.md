# Spec Delta

## MODIFIED Requirements

### Requirement: health 报告流式能力

`GET /health` SHALL 保持 `protocol: 1`，并在响应中给出 `features: ["delta", "chunks"]`（`features` 保持顶层）；未知该字段的客户端 MUST 能继续工作。`chunks` 表示服务端会把流式 chunk 写成 `assistant/chunk` durable 记录并可按 `seq` 回放；只认 `delta` 的客户端可继续读兼容帧。既有 `sessions` 字段 SHALL 保留为整数计数。

`GET /health` SHALL 另给 `capabilities` 对象（附加字段，忽略它的客户端 MUST 能继续工作）：`allow_danger_full_access` 与 `allow_auto_approval`（bool，等于启动 flags）、`max_sessions`（int，活跃会话上限）、`queue_depth`（int，每会话排队深度）、`approval_timeout_seconds`（int，审批门超时；源常量为 float 时 SHALL 显式转整数后序列化；`0` SHALL 表示无限等待，MUST NOT 被当作非法值或被夹到最小值）。capabilities 是启动期快照，运行中 MUST NOT 改变；MUST NOT 含密钥值、环境变量值、token 或工作区绝对路径；`protocol` MUST NOT 因本字段改变。

`protocol: 1` 是**冻结的 v1 版本标识**；`features` 与 `capabilities` 只允许追加，且都按 `protocol` 的版本策略处理（见 `host-protocol`「协议版本策略」）。宿主只报告版本、不做协商；`protocol != 1` 时的客户端 fail-loud 归壳规格/PRD R1。

#### Scenario: health 带 delta 与 chunks 能力

- **WHEN** 请求 `GET /health`
- **THEN** 响应含 `protocol: 1` 与 `features: ["delta", "chunks"]`

#### Scenario: chunks 能力可按 seq 验证

- **WHEN** 客户端看到 `features` 含 `chunks`，并从 0 读到收尾
- **THEN** 事件流里有带 `id` 的 `assistant/chunk` 帧，且与日志里的同名记录逐条对应

#### Scenario: capabilities 与启动 flags 相等

- **WHEN** 以 `--allow-auto-approval` 起 host 后请求 `GET /health`
- **THEN** `capabilities.allow_auto_approval` 为 true、`allow_danger_full_access` 为 false，其余字段等于默认值表

#### Scenario: 默认 capabilities

- **WHEN** 不带 allow flags 起 host 后请求 `GET /health`
- **THEN** `capabilities` 为 `{allow_danger_full_access: false, allow_auto_approval: false, max_sessions: 4, queue_depth: 1, approval_timeout_seconds: 300}`，且 `approval_timeout_seconds` 为整数 `300`（非 `300.0`）

#### Scenario: 附加字段不破坏旧客户端

- **WHEN** 只读 `protocol` 与 `features` 的客户端请求 `GET /health`
- **THEN** 其兼容判断与改动前逐点相同（字段名、值、顺序）；capabilities 不含密钥值、环境变量值、token 或工作区绝对路径

#### Scenario: 审批超时为零表示无限

- **WHEN** 宿主以无限等待配置启动（`--approval-timeout 0`，由 `host-approval-timeout` 落地）
- **THEN** `capabilities.approval_timeout_seconds` 为整数 `0`，客户端据此渲染「无限等待」而不是「已超时」

### Requirement: 错误是 JSON 信封

除静态资源与工件路由的 405（正文为空）以及静态资源的 404（正文为空）外，宿主的错误响应 SHALL 是 `{"error": {"code": "...", "detail": "..."}}`，HTTP 状态与 `code` 固定对应：`INVALID_ARGUMENT` 400、`UNAUTHORIZED` 401、`FORBIDDEN` 403、`SESSION_NOT_FOUND` 404、`ARTIFACT_NOT_FOUND` 404、`WORKSPACE_MISSING` 409、`PAYLOAD_TOO_LARGE` 413、`UNSUPPORTED_MEDIA_TYPE` 415、`TOO_MANY_SESSIONS` 429、`TOO_MANY_STREAMS` 429、`RATE_LIMITED` 429、`INTERNAL` 500；**唯一例外是 `SESSION_BUSY`：`DELETE /sessions/{id}`（轮进行中）是 409，`POST /sessions/{id}/messages`（队列满）是 429**，客户端 MUST 按端点区分。`detail` MUST NOT 含密钥、Authorization 或完整日志行。

#### Scenario: 未知会话是 404

- **WHEN** 请求一个不存在的 32 位 id
- **THEN** 返回 404 与 `SESSION_NOT_FOUND`，stderr 没有 traceback

#### Scenario: SESSION_BUSY 按端点区分状态

- **WHEN** 删除一个轮正在进行的会话，或向队列已满的会话再发消息
- **THEN** 前者是 409 `SESSION_BUSY`，后者是 429 `SESSION_BUSY`；两者都是 JSON 错误信封

#### Scenario: 静态资源缺失是空正文 404

- **WHEN** 启用静态资源后请求 `GET /assets/nope.js`
- **THEN** 返回 404，正文为空，不回退 `index.html`

#### Scenario: 超限体量是 413

- **WHEN** 请求体超过上限
- **THEN** 返回 413 与 `PAYLOAD_TOO_LARGE`，不解析请求体、不写会话记录

#### Scenario: 工作区缺失是 409

- **WHEN** 跨重启 resume 时日志里的工作区目录不存在（loopback-only 模式）
- **THEN** 返回 409 与 `WORKSPACE_MISSING`，不登记活句柄、不写日志
