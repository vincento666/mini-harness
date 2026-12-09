# host-protocol-freeze：设计

## 1. 冻结是什么意思

- **规格是规范源**：`openspec/specs/host-protocol/spec.md` 冻结 v1 的可观察面；端点/帧/错误码的**正文**仍以 `host-api`、`host-stream-sync`、`host-event-observer`、`session-stream`、`event-stream`、`event-log`、`session-resume`、`assistant-tools`、`skills` 为准。本规格只做冻结与索引，不复制正文；本 design 的表是**导读**，与规格冲突时以规格为准。
- **判据钉可观察面**：`tests/test_cli_host_protocol_surface.py` 在 seam ⑥ 用真实子进程、**独立硬编码**的端点清单，钉住存在性/方法、route-missing 404 形状、鉴权 401、OPTIONS/HEAD 例外、`/health` 形状与 capabilities。测试清单**不从实现路由或规格派生**：实现删端点会红；规格漏项由 UAT 场 7 的三方对读兜底。
- **变化必须过版本规则**：改冻结面不是禁止，而是必须先改规格与判据，再按 §4 决定 `protocol` 是否加一，破坏性变化另立 ADR。
- **不动运行时**：本 change 不新增/删除端点、帧、错误码；若判据发现实现与既有规格不一致，按既有规格修实现并记账（预期无此类修正）。

## 2. v1 可观察面（导读；规范正文以规格为准）

### 2.1 端点与方法

| 方法 | 路径 | 成功码 | 来源 |
|---|---|---|---|
| GET/HEAD | `/health` | 200（免 Bearer） | `host-api` |
| GET/HEAD | `/sessions` | 200 | `host-api` |
| POST | `/sessions` | 201 | `host-api` |
| GET/HEAD | `/sessions/{id}` | 200 | `host-api` |
| DELETE | `/sessions/{id}` | **200**（JSON 会话视图） | `host-api` |
| POST | `/sessions/{id}/messages` | 202 | `host-api` |
| POST | `/sessions/{id}/commands` | **200（普通命令）/ 202（技能展开）** | `host-api` / `skills` |
| POST | `/sessions/{id}/cancel` | 202 / 200（无可取消） | `host-api` |
| POST | `/sessions/{id}/resume` | 200 | `session-resume` |
| POST | `/sessions/{id}/approvals/{tool_call_id}` | 200 | `host-api` |
| POST | `/sessions/{id}/questions/{question_id}` | 200 | `host-api` |
| GET/HEAD | `/sessions/{id}/projections/{name}` | 200 | `assistant-tools` |
| GET/HEAD | `/sessions/{id}/events` | 200（SSE，仅活句柄） | `host-api` / `host-event-observer` |
| GET/HEAD | `/sessions/{id}/history/events` | 200（SSE，只读回放） | `host-api` |
| GET/HEAD | `/sessions/{id}/artifacts/{path}` | 200 | `host-api` |
| GET/HEAD | `/sessions/{id}/artifacts`、`/sessions/{id}/artifacts/` | 404 `ARTIFACT_NOT_FOUND`（已注册的固定 404） | `host-api` |
| GET/HEAD | `/commands` | 200 | `skills` |
| GET/HEAD | 静态资源（`--static-dir` 启用时） | 200 / 缺失时空正文 404 | `host-api` |
| OPTIONS | 任意路径 | **204**（CORS 预检，中间件直接返回，不进路由） | `host-api` |

**方法口径**：除 OPTIONS 外，未列路径带合法 Bearer 时是 **route-missing 404**（aiohttp 默认，正文 `text/plain`，无 JSON 错误信封）；同一已注册路径的错方法（用 PUT/PATCH 探测）是 **405**（aiohttp 默认 `text/plain` + `Allow`；静态资源例外按 `host-api`，工件缺失是 JSON 404 `ARTIFACT_NOT_FOUND`）。所有 GET 路由同时接受 HEAD（aiohttp `add_get` 默认）；HEAD 不参与「错方法 405」探测。鉴权先于路由：无 Bearer 的非 OPTIONS、非 `/health`、非静态请求是 401，与路径是否存在无关。

### 2.2 SSE 帧

| 类别 | 帧 | 说明 |
|---|---|---|
| durable | `id: <seq>` + `event: <日志类型>` + `data: <整行 JSON>` | 词表见 `event-log`「事件类型只取自当前事件词表」；含 `assistant/chunk` |
| 基线 | `snapshot` | 仅 `GET /events?snapshot=1`；消息基线，不是 UI 全量 |
| 投影 | `session/projection` | 服务端唯一投影（如 todos） |
| 流式 | `model/delta`、`reasoning/delta` | **v1 保留**，live-only、无 `id`、不落日志（ADR-0058 遗留裁决） |
| 终止 | `stream/end` | `reason ∈ {error, session_ended, slow_consumer, history_complete}`；`reason=error` 时 `code` 必填；无 `id`、不落日志；`history_complete` 不触发重连 |

`serve --stream` 的 CLI 帧序列**不冻结**（`session-stream` 已保证与 host 等价）。

### 2.3 状态码与错误码

错误信封 `{"error": {"code", "detail"}}` 与码表沿用 `host-api`「错误是 JSON 信封」。**同一 code 可以对应多个状态、按端点区分**：`SESSION_BUSY` 在 `DELETE /sessions/{id}`（轮进行中）是 409，在 `POST …/messages`（队列满）是 429；其余码与状态的单值映射照 `host-api`。静态资源 404 / 405 空正文例外保留。既有缺口（不在本 change 修）：非静态/非工件的 405 是 `text/plain`，`POST /commands {"name":"help"}` 会 500——两者记为 ADR-0060 的已知例外，触发修复时另立 change。

### 2.4 兼容开关

- `protocol: 1` 是 v1 的唯一版本标识；宿主只报告、不协商。客户端 fail-loud 归壳规格/PRD R1，本规格不冻结客户端行为。
- `features` v1 恰为 `["delta", "chunks"]`，客户端按**包含**判断；新增能力只能向数组追加字符串，并同步更新冻结判据。
- `capabilities` v1 五键：`allow_danger_full_access`、`allow_auto_approval`、`max_sessions`、`queue_depth`、`approval_timeout_seconds`；新增只能追加键，并同步更新冻结判据。`sessions` 计数保留、为 int。

## 3. 机制（判据怎么钉）

`tests/test_cli_host_protocol_surface.py`（seam ⑥，subprocess 起真实 host）：

1. **字面清单**（测试内硬编码）：每行（方法, 路径, 探针, 期望）。会话路由用 32 位不存在 id + Bearer，断言 JSON 错误信封的 `error.code` 属于该路由预期码（`SESSION_NOT_FOUND` 为主），**不是** route-missing 的 `text/plain`。
2. `GET /health` → 200、无 Bearer 也可；`GET /sessions`、`GET /commands` → 200。
3. `POST /sessions` 用非法 body → 400 `INVALID_ARGUMENT`，且 `GET /sessions` 计数不变（不建会话）。
4. `PUT` / `PATCH` 探测已注册的 GET 路由 → 405（`Allow` 含 GET）。
5. `OPTIONS /protocol`（无 Bearer）→ 204；`HEAD /health`、`HEAD /sessions` → 200。
6. 未知道路（带 Bearer）：`GET /protocol`、`GET /sessions/{32hex}/log` → 404，正文是 `text/plain`、**不含** `"error"` 信封、不含日志内容；静态关闭时 `GET /assets/nope.js`（带 Bearer）→ 404 且正文不含 HTML/index。
7. `/health` 形状：键顺序 `protocol, sessions, features, capabilities`、`type(protocol) is int and == 1`、`features == ["delta","chunks"]`、capabilities 恰为五键且值只 bool/int。
8. 无 Bearer 的 `GET /sessions` → 401 `UNAUTHORIZED`（鉴权先于路由）。

**关于「先红」**：本 change 不加运行时，判据落盘后直接绿；红证由 apply 阶段的临时变异提供（删一条路由、把 DELETE 改 204、把 `protocol` 改字符串等，见 §2.3 的变异种子），证明判据不是同义反复。

## 4. 版本规则（canonical 文本；proposal / design / ADR / 规格 / 验证契约五处同口径，ADR 为压缩改写）

| 变化 | 是否破坏 | 处理 |
|---|---|---|
| 新增端点、新增 ephemeral 帧、向 `features` 追加字符串、向 `capabilities` 追加键、新增带通用兜底的错误码 | 否（加法） | 保持 `protocol: 1`，改规格 + 判据 |
| 删除或改名端点/帧/字段；改变既有状态码映射；改变 `stream/end` 的 reason 与 code 语义；改变 `protocol` / `features` / `capabilities` 的既有语义（不是追加）；新增 durable 事件类型 | **是** | `protocol` 加一 + 新 ADR；壳 fail-loud |

**优先级**：一个变化同时新增端点与新 durable 事件类型时，只要含新 durable 类型就按破坏性处理。`protocol` 是**日志/帧形状**的版本，不是功能清单。

## 5. 被否备选

- **只写文档不立判据**：规格与实现会自然漂移，壳期无法发现；否。
- **引入 `PROTOCOL.md` 单一文档替代规格**：与 OpenSpec 的规格-实现对齐机制重复，且没有判据；否。
- **做版本协商/多版本共存**：v1 只有一个消费者，代价大于收益；否（需要时另立 change）。
- **把 `serve --stream` 一起冻结**：它是调试面、随 CLI 演进，冻结会绑住终端渲染；否。
- **把客户端 fail-loud 写进本规格**：本仓库无法验证客户端行为；留在壳规格/PRD R1，本规格只冻结服务端可观察面。
