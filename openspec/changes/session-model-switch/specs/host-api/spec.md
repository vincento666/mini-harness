## ADDED Requirements

### Requirement: 会话内模型选择端点

宿主 SHALL 提供 `POST /sessions/{id}/model`，用于替换会话接下来的模型选择。请求体 SHALL 是 JSON 对象，只接受 `provider`、`model`、`base_url`、`api_key_env`、`window`、`reserve`、`fixture` 七个键；出现其它键（含 `proxy`、`workspace`、`session_dir`、`config`）MUST 返回 `400 INVALID_ARGUMENT`。端点 MUST NOT 接受客户端给的代理与服务器路径。

解析 SHALL 逐键取第一个有值者：请求体 → 会话当前选择（仅当 `provider` 与会话当前相同）→ `PROVIDER_PRESETS` 的默认 → 宿主启动 fixture（仅 mock 的 `fixture`）。非 mock 解析后 MUST 有非空 `model`、`base_url`、`api_key_env`，且 `api_key_env` 指向的环境变量在宿主进程里非空；`provider=mock` MUST 有 `fixture`，且 MUST NOT 同时给出非 mock 的端点三项。请求体在 `provider` 不是 mock 时带 `fixture` MUST 返回 `400 INVALID_ARGUMENT`（与创建口径一致）。`window` / `reserve` 缺省时保持会话当前值；给出时 MUST 是正整数且 `window > reserve`。

成功 SHALL 返回 `200`，正文为 `{"selection": {"provider", "model", "base_url", "api_key_env", "window", "reserve"}, "applies": "next_turn", "cursor": <int>}`；`selection` 是解析后的生效值，`api_key_env` 只回显**变量名**，MUST NOT 回显密钥值。会话不存在或已结束 MUST 返回 `404 SESSION_NOT_FOUND`。解析或校验失败 MUST 返回 `400 MODEL_UNAVAILABLE`（未知 provider、非 mock 缺 `model` / `base_url` / `api_key_env`、密钥变量未设置或为空、mock 缺 `fixture`）或 `400 INVALID_ARGUMENT`（请求体非对象、未知键、禁用键、非法 `window` / `reserve`）；失败 MUST NOT 改变会话的任何状态，MUST NOT 回落、MUST NOT 重试。运行中的会话 MUST 接受该请求（下一次请求装配生效），MUST NOT 返回 `SESSION_BUSY`。

该端点 SHALL 与其他变更类请求同受「请求体、SSE 连接与速率上限」约束（计入 120 次/分、1 MiB 体量）；MUST NOT 提供 `GET`：同路径 `GET` 是 `405`，当前选择由 durable 记录派生。

#### Scenario: 成功回显解析后的选择

- **WHEN** 对一个非 mock 会话发 `POST /sessions/{id}/model`，体只含 `provider` 与 `model`
- **THEN** 返回 200，`selection.base_url` / `api_key_env` 取预设或会话当前值，`applies` 为 `"next_turn"`，`cursor` 等于当前 `last_seq`

#### Scenario: 缺密钥是 400

- **WHEN** 请求里 `api_key_env` 指向一个未设置的环境变量
- **THEN** 返回 400 `MODEL_UNAVAILABLE`，`detail` 只出现变量名；随后一条消息仍用切换前的模型

#### Scenario: 禁用键被拒

- **WHEN** 请求体含 `proxy` 或 `workspace`
- **THEN** 返回 400 `INVALID_ARGUMENT`，会话选择与出口都不变

#### Scenario: 坏窗口被拒

- **WHEN** 请求体 `window` 为 0、负数，或 `window <= reserve`
- **THEN** 返回 400 `INVALID_ARGUMENT`，下一条消息的 `model/request.window` 与切换前相同

#### Scenario: 只接受 POST

- **WHEN** 对同一路径发 `GET`
- **THEN** 返回 405；没有读取当前选择的端点

## MODIFIED Requirements

### Requirement: 错误是 JSON 信封

除静态资源与工件路由的 405（正文为空）以及静态资源的 404（正文为空）外，宿主的错误响应 SHALL 是 `{"error": {"code": "...", "detail": "..."}}`，HTTP 状态与 `code` 固定对应：`INVALID_ARGUMENT` 400、`MODEL_UNAVAILABLE` 400、`UNAUTHORIZED` 401、`FORBIDDEN` 403、`SESSION_NOT_FOUND` 404、`ARTIFACT_NOT_FOUND` 404、`WORKSPACE_MISSING` 409、`PAYLOAD_TOO_LARGE` 413、`UNSUPPORTED_MEDIA_TYPE` 415、`TOO_MANY_SESSIONS` 429、`TOO_MANY_STREAMS` 429、`RATE_LIMITED` 429、`INTERNAL` 500；**唯一例外是 `SESSION_BUSY`：`DELETE /sessions/{id}`（轮进行中）是 409，`POST /sessions/{id}/messages`（队列满）是 429**，客户端 MUST 按端点区分。`detail` MUST NOT 含密钥、Authorization 或完整日志行。

#### Scenario: 未知会话是 404

- **WHEN** 请求一个不存在的 32 位 id
- **THEN** 返回 404 与 `SESSION_NOT_FOUND`，stderr 没有 traceback

#### Scenario: 模型选择不可用是 400

- **WHEN** `POST /sessions/{id}/model` 指向未知 provider 或缺失密钥
- **THEN** 返回 400 与 `MODEL_UNAVAILABLE`，形状与其它错误信封相同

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
