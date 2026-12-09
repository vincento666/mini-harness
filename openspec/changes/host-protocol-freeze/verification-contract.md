# 验证契约

**日期**：2026-12-09（第一轮 GAPS 修正后）。这是人审的那一页；通过后进入 apply。

## 目标

宿主协议 v1 的**端点/方法与兼容开关**被明确冻结：刻在规格里的清单和实现一致，route-missing 与鉴权边界有可判别的形状；破坏性变化有版本规则可循。

## 可观察行为

1. 冻结清单里的每个（方法, 路径）都存在；未列路径（带合法 Bearer，非 OPTIONS/HEAD）是 route-missing 404（非 JSON 错误信封）；已注册路径的错方法（PUT/PATCH，非 OPTIONS/HEAD）是 405（seam ⑥）
2. 无 Bearer 的非 OPTIONS、非 `/health`、非静态请求是 401 `UNAUTHORIZED`，与路径是否存在无关（seam ⑥）
3. `OPTIONS /protocol`（无 Bearer）是 204；`HEAD /health`、`HEAD /sessions` 是 200（seam ⑥）
4. `POST /sessions` 用非法 body 是 400 `INVALID_ARGUMENT` 且不建会话；`GET /sessions`、`GET /commands` 是 200（seam ⑥）
5. `/health` 顶层键顺序为 `protocol, sessions, features, capabilities`，`protocol` 是 int `1`，`features` 恰为 `["delta","chunks"]`，`sessions` 是 int（seam ⑥）
6. `capabilities` 恰为五键且值只 bool/int（seam ⑥）
7. 规格、design、ADR、proposal 与本节对「加法 / 破坏性」的清单与优先级说法一致（原文对读；ADR 为压缩改写，语义逐条一致）
8. 既有帧词表与错误码映射未被本 change 改动：相关既有测试全绿（回归）

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：测试内**硬编码**字面清单（不从实现/规格派生）。会话路由用 32 位不存在 id + Bearer，断言 404 且 JSON 信封 `error.code` 属于该路由预期码（多为 `SESSION_NOT_FOUND`）——不能只是状态码 404；`GET /protocol` 带 Bearer 断言 404 且正文为 `text/plain`、不含 `"error"`；**先建一个跑过一轮的会话**，再 `GET /sessions/{id}/log` 带 Bearer 断言 404、正文 `text/plain` 且不含该日志内容；对已注册 GET 路由发 `PUT`/`PATCH` 断言 405 且 `Allow` 含 GET。证据等级：跑到 |
| 2 | seam ⑥：`GET /sessions` 与 `GET /protocol` 不带 Bearer 断言 401 JSON `UNAUTHORIZED`。证据等级：跑到 |
| 3 | seam ⑥：`OPTIONS /protocol`（无 Bearer）断言 204；`HEAD /health`、`HEAD /sessions` 断言 200。证据等级：跑到 |
| 4 | seam ⑥：`POST /sessions` body `{"workspace": 123}` 断言 400 `INVALID_ARGUMENT` 且随后 `GET /sessions` 计数不变；`GET /sessions`、`GET /commands` 断言 200。证据等级：跑到 |
| 5 | seam ⑥：`GET /health` 断言 `list(body) == ["protocol","sessions","features","capabilities"]`、`type(protocol) is int and == 1`、`features == ["delta","chunks"]`、`type(sessions) is int`。证据等级：跑到 |
| 6 | seam ⑥：`set(capabilities)` 恰为五键、`all(type(v) in (bool,int))`。证据等级：跑到 |
| 7 | 人工对读 `proposal.md` §2、`design.md` §4、`docs/adr/0060-freeze-host-protocol-v1.md`、`specs/host-protocol/spec.md`「协议版本策略」与本 contract §版本规则，逐条语义无冲突（ADR 为压缩改写；含「同时命中取破坏性」）。证据等级：读到 |
| 8 | 跑 `tests/test_cli_host*.py`、`tests/test_cli_commands.py`、`tests/test_event_*.py`、`tests/test_session_stream*.py`、`tests/test_host_*.py` 全绿（本 change 不碰运行时）。证据等级：跑到 |

## 版本规则（本 contract 的 canonical 摘录，供行为 7 对读）

- **加法兼容（保持 `protocol: 1`）**：新增端点、新增 ephemeral 帧、向 `features` 追加字符串、向 `capabilities` 追加键、新增带通用兜底的错误码。
- **破坏性（`protocol` 加一 + 新 ADR）**：删除或改名端点/帧/字段；改变既有状态码映射；改变 `stream/end` 的 reason 与 code 语义；改变 `protocol` / `features` / `capabilities` 的既有语义（不是追加）；新增 durable 事件类型。
- **优先级**：同时命中时，只要含新 durable 事件类型就按破坏性处理。

## 坏法清单（变异种子）

1. 实现删掉一个已注册端点（测试清单独立硬编码，判据 1 必须红）
2. 把已注册 GET 路由的错方法从 405 改成 404（判据 1）
3. 成功码被改：`DELETE /sessions/{id}` 返回 204、`POST /commands` 恒 202（由既有回归 + 本 change 的端点探针共同暴露）
4. 未知道路返回 JSON 错误信封或 200（判据 1 的 `text/plain` 与状态码断言）
5. `protocol` 改成字符串 `"1"` 或改成 `2`（判据 5）
6. `features` 增删或改顺序、`capabilities` 少键/多键（判据 5、6）
7. 无 Bearer 时先路由后鉴权（未知道路返回 404 而不是 401，判据 2）
8. `OPTIONS` 不再返回 204，或 HEAD 被当成 405（判据 3）
9. `POST /sessions` 非法 body 仍建会话（判据 4）
10. 新增 `/sessions/{id}/log` 按路径读文件的入口（判据 1 用带日志的会话与 `text/plain` 形状杀）

## 不验什么

- `serve --stream` 的 CLI 帧序列（不在冻结面）
- 版本协商、降级、多版本共存（非目标）
- 客户端（壳）的 fail-loud 渲染与未知帧忽略（壳未实现；归壳规格/PRD R1）
- SSE 帧词表与错误码映射的**逐条新判据**（由既有 `event-*` / `host-api` 判据回归；若人裁要求逐条，另立 change）
- 认证/TLS/多用户形态（ADR-0059 与既有 change）
- 静态资源**启用**时的成功路径与空正文 404（既有 `host-api` 场景覆盖；本 change 只判静态关闭时不回落 index）

## 待裁决

见 proposal「人裁项」1–10（重点：OPTIONS/HEAD 例外、静态 404 口径、`SESSION_BUSY` 双映射、冻结范围是否含帧/错误码判据、客户端条款归属）。
