## ADDED Requirements

### Requirement: 会话内权限切换端点

宿主 SHALL 提供 `POST /sessions/{id}/permission`，用于替换会话接下来的围栏两条轴。请求体 SHALL 是 JSON 对象，**必须同时**给出 `sandbox` 与 `approval`，取值分别是 `read-only` / `workspace-write` / `danger-full-access` 与 `ask` / `auto`；缺键、非字符串、词表外取值、出现任何其它键（含 `workspace`、`proxy`、`config`、`os_write_deny`）MUST 返回 `400 INVALID_ARGUMENT`。端点 MUST NOT 接受客户端自报的能力许可或 OS 写拒绝开关。

能力门控 MUST 与创建会话同源：`sandbox == "danger-full-access"` 而宿主启动时没有 `--allow-danger-full-access`，或 `approval == "auto"` 而没有 `--allow-auto-approval`，MUST 返回 `400 PERMISSION_UNAVAILABLE`，`detail` 写明缺哪个启动开关。六种组合都合法（两条轴独立）：`read-only` + `auto` 仍拒绝一切会改动的工具，`danger-full-access` + `ask` 仍逐次问人。

成功 SHALL 返回 `200`，正文为 `{"permission": {"sandbox": ..., "approval": ...}, "applies": "next_turn", "cursor": <int>}`；`permission` 等于解析后的生效值（本端点没有路径与密钥字段），`cursor` 等于当前 `last_seq`。会话不存在或已结束 MUST 返回 `404 SESSION_NOT_FOUND`。任何失败 MUST NOT 改变会话状态、MUST NOT 留下待生效值、MUST NOT 回落或重试。运行中的会话 MUST 接受该请求（下一次轮边界生效），MUST NOT 返回 `SESSION_BUSY`。

该端点 SHALL 与其他变更类请求同受「请求体、SSE 连接与速率上限」约束（计入 120 次/分、1 MiB 体量）；MUST NOT 提供 `GET`：同路径 `GET` 是 `405`，当前权限由 durable 记录派生（见 `event-log`「turn/start 记录当轮权限」）。

#### Scenario: 成功回显两条轴

- **WHEN** 对一个空闲会话发 `POST /sessions/{id}/permission`，体为 `{"sandbox":"read-only","approval":"ask"}`
- **THEN** 返回 200，`permission.sandbox` 是 `"read-only"`、`permission.approval` 是 `"ask"`，`applies` 是 `"next_turn"`，`cursor` 等于当前 `last_seq`

#### Scenario: 缺启动开关是 400

- **WHEN** 宿主没有 `--allow-danger-full-access`，请求体写 `{"sandbox":"danger-full-access","approval":"ask"}`
- **THEN** 返回 400 `PERMISSION_UNAVAILABLE`，`detail` 含 `--allow-danger-full-access`；随后一条消息的 `turn/start.sandbox` 仍是切换前的值

#### Scenario: 自动审批同样受启动开关约束

- **WHEN** 宿主没有 `--allow-auto-approval`，请求体写 `{"sandbox":"workspace-write","approval":"auto"}`
- **THEN** 返回 400 `PERMISSION_UNAVAILABLE`，`detail` 含 `--allow-auto-approval`

#### Scenario: 缺键与词表外取值被拒

- **WHEN** 请求体分别是 `{"sandbox":"read-only"}`、`{"sandbox":"yolo","approval":"ask"}`、`{"sandbox":"read-only","approval":"ask","proxy":"http://x"}`
- **THEN** 三次都是 400 `INVALID_ARGUMENT`，`last_seq` 不变

#### Scenario: 已结束会话是 404

- **WHEN** 对 `status=ended` 的会话发该请求
- **THEN** 返回 404 `SESSION_NOT_FOUND`，日志没有新增记录

#### Scenario: 只接受 POST

- **WHEN** 对同一路径发 `GET`
- **THEN** 返回 405；没有读取当前权限的端点

## MODIFIED Requirements

### Requirement: auto 审批要服务器显式允许

宿主 SHALL 拒绝请求体里 `approval` 为 `auto` 的会话创建，除非启动时给了 `--allow-auto-approval`；拒绝 SHALL 是 `400`、`error.code` 为 `INVALID_ARGUMENT`，且不创建日志；允许后**该会话在 `approval` 为 `auto` 的轮里**，`write` / `edit` MUST NOT 产生 `approval/request` 或 `approval/response`。会话内可以把 `approval` 从 `ask` 切到 `auto` 或反向切回（见「会话内权限切换端点」）；每次切换 MUST 同样受启动开关约束，切回 `ask` 后新轮恢复逐次提问。

#### Scenario: 未允许时拒绝

- **WHEN** 服务器没有 `--allow-auto-approval`，`POST /sessions` 的请求体写 `"approval": "auto"`
- **THEN** 返回 400，会话目录里没有新日志

#### Scenario: 允许后不产生审批记录

- **WHEN** 服务器给了 `--allow-auto-approval`，同一请求创建会话并让它 `write`
- **THEN** `write` 直接 `OK`，日志里没有任何 `approval/*` 记录

#### Scenario: 切回询问后恢复审批

- **WHEN** 一个 `approval=auto` 的会话在会话内切回 `ask`，下一条消息里的 `write` 会改动文件
- **THEN** 该轮出现 `approval/request`，未应答时按既有超时路径收尾；切换前的轮没有新增 `approval/*`

### Requirement: 错误是 JSON 信封

除静态资源与工件路由的 405（正文为空）以及静态资源的 404（正文为空）外，宿主的错误响应 SHALL 是 `{"error": {"code": "...", "detail": "..."}}`，HTTP 状态与 `code` 固定对应：`INVALID_ARGUMENT` 400、`MODEL_UNAVAILABLE` 400、`PERMISSION_UNAVAILABLE` 400、`UNAUTHORIZED` 401、`FORBIDDEN` 403、`SESSION_NOT_FOUND` 404、`ARTIFACT_NOT_FOUND` 404、`WORKSPACE_MISSING` 409、`PAYLOAD_TOO_LARGE` 413、`UNSUPPORTED_MEDIA_TYPE` 415、`TOO_MANY_SESSIONS` 429、`TOO_MANY_STREAMS` 429、`RATE_LIMITED` 429、`INTERNAL` 500；**唯一例外是 `SESSION_BUSY`：`DELETE /sessions/{id}`（轮进行中）是 409、`POST /sessions/{id}/messages`（队列满）是 429**，客户端 MUST 按端点区分。`detail` MUST NOT 含密钥、Authorization 或完整日志行。

#### Scenario: 未知会话是 404

- **WHEN** 请求一个不存在的 32 位 id
- **THEN** 返回 404 与 `SESSION_NOT_FOUND`，stderr 没有 traceback

#### Scenario: 模型选择不可用是 400

- **WHEN** `POST /sessions/{id}/model` 指向未知 provider 或缺失密钥
- **THEN** 返回 400 与 `MODEL_UNAVAILABLE`，形状与其它错误信封相同

#### Scenario: 权限不可用是 400

- **WHEN** `POST /sessions/{id}/permission` 请求宿主未开启动开关的档位
- **THEN** 返回 400 与 `PERMISSION_UNAVAILABLE`，形状与其它错误信封相同

#### Scenario: SESSION_BUSY 按端点区分状态

- **WHEN** 删除一个轮正在进行的会话，或向队列已满的会话再发消息
- **THEN** 前者是 409 `SESSION_BUSY`，后者是 429 `SESSION_BUSY`；两者都是 JSON 错误信封
