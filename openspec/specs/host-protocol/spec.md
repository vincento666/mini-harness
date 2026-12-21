# host-protocol Specification

## Purpose
TBD - created by archiving change host-protocol-freeze. Update Purpose after archive.
## Requirements
### Requirement: 宿主协议 v1 冻结的会话与写入端点

宿主协议 v1 SHALL 由本规格冻结下列可观察面，细节以被引用的规格为准，本规格不复制其正文。会话与写入端点 SHALL 恰为：`GET|HEAD /health`、`GET|HEAD|POST /sessions`、`GET|HEAD|DELETE /sessions/{id}`、`POST /sessions/{id}/messages`、`POST /sessions/{id}/model`、`POST /sessions/{id}/permission`、`POST /sessions/{id}/commands`、`POST /sessions/{id}/cancel`、`POST /sessions/{id}/resume`、`POST /sessions/{id}/approvals/{tool_call_id}`、`POST /sessions/{id}/questions/{question_id}`。

#### Scenario: 端点面可探测

- **WHEN** 客户端用冻结清单里的（方法, 路径）带合法 Bearer 请求宿主
- **THEN** 每个路径都存在且方法匹配；清单外的路径是 route-missing 404，同路径错方法（非 OPTIONS/HEAD）是 405

#### Scenario: 模型切换端点只接受 POST

- **WHEN** 客户端对 `/sessions/{id}/model` 发 `POST` 与 `GET`
- **THEN** `POST` 进入会话内模型选择路径（200 / 400 / 404 由参数与会话状态决定），`GET` 是 405；冻结清单里没有该路径的 `GET`

#### Scenario: 权限切换端点只接受 POST

- **WHEN** 客户端对 `/sessions/{id}/permission` 发 `POST` 与 `GET`
- **THEN** `POST` 进入会话内权限切换路径（200 / 400 / 404 由参数与会话状态决定），`GET` 是 405；冻结清单里没有该路径的 `GET`

### Requirement: 宿主协议 v1 冻结的读面端点

读面端点 SHALL 恰为：`GET|HEAD /sessions/{id}/projections/{name}`、`GET|HEAD /sessions/{id}/events`、`GET|HEAD /sessions/{id}/history/events`、`GET|HEAD /sessions/{id}/artifacts/{path}`（与带尾斜杠的变体，已注册的固定 404 `ARTIFACT_NOT_FOUND`）、`GET|HEAD /sessions/{id}/artifacts`、`GET|HEAD /commands`；启用 `--static-dir` 时宿主 SHALL 另外提供静态 `GET|HEAD`。

#### Scenario: 工件缺失是 JSON 404

- **WHEN** 客户端带合法 Bearer 请求 `GET /sessions/{id}/artifacts/{path}`，其中 `path` 不存在（含带尾斜杠的变体）
- **THEN** 两处都是 404，正文是 JSON 错误信封且 `code` 为 `ARTIFACT_NOT_FOUND`，不是 route-missing 的空正文

### Requirement: 方法口径与 GET/HEAD 例外

`OPTIONS` 对所有路径 SHALL 返回 204（CORS 预检，不进路由），不适用 404/405 规则，也不要求 Bearer。除 `OPTIONS` 外，未列路径在带合法 Bearer 时 SHALL 是 route-missing 404（正文不是 JSON 错误信封）；已注册路径的错方法（非 `OPTIONS` / `HEAD`）SHALL 是 405。所有 `GET` 路由 SHALL 同时接受 `HEAD`。静态资源的 404/405 空正文例外按 `host-api`；工件缺失是 JSON 404 `ARTIFACT_NOT_FOUND`，不属于空正文例外。鉴权 SHALL 先于路由：无 Bearer 的非 `OPTIONS`、非 `/health`、非静态请求是 401，与路径是否存在无关。

#### Scenario: OPTIONS 与 HEAD 例外

- **WHEN** 客户端 `OPTIONS /protocol`（不带 Bearer），或 `HEAD /sessions`
- **THEN** 前者是 204，后者是 200；两者都不按「未列路径 404 / 错方法 405」处理

#### Scenario: 鉴权先于路由

- **WHEN** 不带 Bearer 请求 `GET /sessions` 或任意未列路径（非 OPTIONS）
- **THEN** 都是 401 `UNAUTHORIZED`，不泄漏路径是否存在

### Requirement: SSE 帧面

宿主 SHALL 在事件流上发出下列帧：durable 帧（`id`=seq、`event`=日志类型、`data`=整行 JSON，词表见 `event-log`）、`snapshot`（仅 `?snapshot=1`）、`session/projection`、live-only `model/delta` / `reasoning/delta`、`stream/end`（`reason` 取 `error` / `session_ended` / `slow_consumer` / `history_complete`；`reason=error` 时 `code` 必填），以及空闲期 SSE 注释心跳（以 `:` 开头，无 `id` / `event` / `data`，不落日志、不参与游标）。注释心跳 SHALL 是加法帧，`protocol` MUST 保持 `1`。`serve --stream` 的 CLI 帧序列 MUST NOT 属于冻结面。

#### Scenario: 注释心跳不改变版本

- **WHEN** 客户端在空闲 `/events` 上收到 `: keepalive` 注释帧
- **THEN** 该帧没有 `id` / `event` / `data`，`protocol` 仍为 `1`，既有 reducer/游标行为不变

### Requirement: 状态码与错误码按端点区分

错误响应 SHALL 沿用 `host-api`「错误是 JSON 信封」。**同一 code SHALL 可对应多个状态、按端点区分**：`SESSION_BUSY` 在 `DELETE /sessions/{id}`（轮进行中）是 409、在 `POST /sessions/{id}/messages`（队列满）是 429；其余码与状态的对应 SHALL 照 `host-api`。`MODEL_UNAVAILABLE`（会话内模型选择不可用）与 `PERMISSION_UNAVAILABLE`（会话内权限切换不可用）SHALL 是加法错误码，按通用兜底处理：未识别它们的客户端 SHALL 按 `INVALID_ARGUMENT` 的同一形状呈现。

#### Scenario: 同一 code 按端点给不同状态

- **WHEN** 一条会话在轮进行中被 `DELETE /sessions/{id}`，另一条会话在队列满时被 `POST /sessions/{id}/messages`
- **THEN** 前者是 409、后者是 429，两处正文的 `code` 同为 `SESSION_BUSY`

### Requirement: 兼容开关与客户端义务边界

`protocol` SHALL 取整数 `1`、`features` SHALL 为 `["delta", "chunks"]`、`capabilities` SHALL 恰含五键（`allow_danger_full_access` / `allow_auto_approval` / `max_sessions` / `queue_depth` / `approval_timeout_seconds`），类型与语义见 `host-api`「health 报告流式能力」；`sessions` SHALL 保留、为整数。本规格 MUST NOT 冻结客户端行为：宿主 SHALL 只报告 `protocol`、MUST NOT 与客户端协商；`protocol != 1` 时壳 fail-loud 拒绝渲染 SHALL 归壳规格/PRD R1。

#### Scenario: 兼容开关形状固定

- **WHEN** 请求 `GET /health`
- **THEN** `protocol` 为整数 `1`、`features` 为 `["delta","chunks"]`、`capabilities` 恰为五键且值只含布尔与整数、`sessions` 为整数

### Requirement: 协议版本策略

`protocol` SHALL 是宿主可观察形状的版本标识，v1 取整数 `1`。**加法兼容**的变化 SHALL 保持 `1`：新增端点、新增 ephemeral 帧、**向既有 durable 事件的 payload 追加字段**、向 `features` 追加字符串、向 `capabilities` 追加键、新增带通用兜底的错误码。追加 payload 字段时旧记录 MUST 仍是合法历史：读取方 MUST 把缺字段当作「该字段在写入时还不存在」，MUST NOT 视为损坏。**破坏性**变化 MUST 把 `protocol` 加一（`2` 起）并新立 ADR：删除或改名端点/帧/字段；改变既有字段的语义或类型；改变既有状态码映射；改变 `stream/end` 的 reason 与 code 语义；改变 `protocol` / `features` / `capabilities` 的既有语义（不是追加）；**新增 durable 事件类型**（旧二进制读新日志会因词表外类型失败，ADR-0058 已记录该前向不兼容）。一个变化同时新增端点与新 durable 事件类型时，只要含新 durable 类型就按破坏性处理。

#### Scenario: 新增 durable 事件类型要加版本

- **WHEN** 提议给日志词表新增一个 durable 事件类型
- **THEN** 该变化必须把 `protocol` 从 `1` 加到 `2` 并新立 ADR；只改规格不改版本不算通过

#### Scenario: 加法变化保持 v1

- **WHEN** 新增一个端点、一个 live-only ephemeral 帧，或向 `model/request.payload` 追加一个字段
- **THEN** `protocol` 仍为 `1`，旧客户端按未知道路/未知帧忽略、旧日志仍可读

#### Scenario: 同时命中取破坏性

- **WHEN** 一个变化既新增端点，又引入新的 durable 事件类型
- **THEN** 按破坏性处理：`protocol` 加一并新立 ADR

#### Scenario: 追加字段不改旧记录语义

- **WHEN** 读取一份 `model/request.payload` 只有 `{step_id, tools}` 的旧日志
- **THEN** `fold` / `replay` / 预算照常工作，缺的选择字段按 `session/start.payload` 解释，不报损坏

### Requirement: 冻结面的变更流程

任何对冻结面的改动 SHALL 先改规格与判据，再改实现；破坏性改动 MUST 先经人裁并落 ADR。判据 MUST 在 seam ⑥ 以真实 host 子进程、**独立硬编码**的端点清单钉住端点/方法、route-missing 404 形状、鉴权 401、OPTIONS/HEAD 例外、`/health` 形状与 `capabilities` 键集合，使实现侧漂移在门禁内可见；规格侧的漏项由 UAT 的三方对读（规格清单 ↔ 测试清单 ↔ 路由注册）兜底。

#### Scenario: 实现侧漂移会红

- **WHEN** 实现新增、删除或改名了冻结面里的任一端点/方法，而未同步改判据
- **THEN** `tests/test_cli_host_protocol_surface.py` 至少一条判据变红

#### Scenario: 规格侧漏项由对读兜底

- **WHEN** 规格清单漏掉一个已注册端点而测试清单也照抄
- **THEN** UAT 的三方对读必须能指出「规格 ↔ 测试清单」不一致，记 FAIL

