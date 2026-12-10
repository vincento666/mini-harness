# web-control-plane-skeleton：proposal

## Why

- 浏览器面职责与协议语义现在混写在同一个中间件里：`src/mini_harness/cli/host.py:432` 的 `_guard` 依次做 Host 头校验、`_source_allowed`（Host/Origin/`Sec-Fetch-Site`）、变更类限流、OPTIONS 204、Bearer 鉴权、鉴权失败限流、`session_id` 正则、413/405 映射、CORS 回显；静态资源也由同一个类托管（`_static_response`，`host.py:483`）。壳 v1 一旦成为第二个消费者，「谁面向浏览器」就没有单一归属。
- ADR-0059 已裁控制面/数据面分离但**不排期**；2026-12-10 人裁把 **C1 提前到单用户阶段**并放行新增运行时依赖，落 ADR-0061（ADR-0059 的「v1 单用户仍走 host 单源」条款被部分取代）。
- `host-protocol` v1 已冻结（ADR-0060）：删 host 的鉴权/来源/静态命中破坏性面，须 `protocol` 加一。因此本 change **host 侧零代码改动**，「更纯粹」由拓扑达成，不靠删代码。
- 壳前前置已全满（A①–A⑤、`session-stream`、`durable-stream-chunks`、`host-protocol-freeze`、单用户远程安全、M15b），`main` 无在飞 change。

## What Changes

- 新增 CLI 子命令 `minihns web`（新模块 `src/mini_harness/cli/web.py`，FastAPI + uvicorn）：`--host`（缺省 `127.0.0.1`）、`--port`（缺省 `19420`）、`--upstream`（必填，形如 `http://127.0.0.1:19410`）、`--static-dir`（可选）、`--tls-cert`/`--tls-key`、`--trusted-host`（可重复）。全部启动校验在 bind 之前，失败退出码 2、不建日志、不占端口。
- **双令牌**：用户面 `MINIHNS_WEB_TOKEN`（+ `_PREVIOUS`，长度与轮换规则同 host）；服务面复用 `MINIHNS_HOST_TOKEN` 作为调上游的凭据。用户令牌 MUST NOT 出现在发往上游的请求里。
- 控制面终结浏览器语义：Host/Origin/`Sec-Fetch-Site` 栅栏、CORS 回显、OPTIONS 204、per-client 变更类与鉴权失败限流、1 MiB 体量上限，复用 `cli/host_trust.py` 与 `SlidingWindow`。
- 静态 UI 由控制面托管（路径与白名单同 `host-api` 静态节）；`/api/*` 剥前缀后反代到 host，`Host` 重写为上游 authority，剥掉 `Origin`/`Sec-Fetch-Site`/`X-Forwarded-*`。
- 响应透传：状态码、错误信封正文、`Content-Type`/`Cache-Control`/`nosniff`/CSP/`Allow`/`Retry-After` 逐点不改；SSE 逐块流式转发、`: keepalive` 原样透传、客户端断连即取消上游、MUST NOT 设读超时。
- 上游不可达是控制面自己的 `502 UPSTREAM_UNAVAILABLE`（JSON 信封），**只属本 capability**，不进 `host-api` 词表，`protocol` 仍 `1`。
- 部署形态：host 只绑 loopback、**不传 `--static-dir`**；两条命令分别启动。

## 明确不做

- **不做多租户**：账号/IdP、租户表、会话归属、每租户 workspace/密钥/记忆隔离、配额审计（C2/C5，仍不排期）。
- 不引入 PG/Redis；不做粘性路由、多副本、温池、健康探针、崩溃重拉、进程编排（C3/C4）；控制面不拉起 host 子进程。
- **不改 host 一行代码**：不删鉴权/来源/静态，不改 `_guard`，不升 `protocol`，不新增 durable 事件类型，不碰 A–F。**host 单独启动 + curl 直连调试的能力逐点保留**（含 `--static-dir`），本 change 是加法不是减法。
- 不做 100 并发压测（C3 判据）、不做沙箱强化（C6）、不做通知/移动审批（OQ17，P1.5）。
- 不做 WebSocket mux、不做控制面侧会话缓存或状态。

## DSH 对齐（一手：master `da0d9842537f`；npm dist-tag 滞后 master，本轮不用旧 npm 包描述现状）

**分两笔记账，不整片记无对照**（复核 M2 纠正）：

- **aligned（有一手赋值点）**：浏览器面信任栅栏、鉴权准入与断连取消 → `packages/client/connection`（`@deepseek-ai/dsh-client-connection` 的职责表原文：「Provides the RPC carrier, request correlation, **trust boundary**, **cancellation**, response envelope, and the `/api` HTTP bridge」，一手 `docs/api-gateway.md`，已核）；控制面不持会话状态、状态留数据面 → `packages/api/gateway`（Gateway 是 Host dispatcher，Peer 取消经 `AbortSignal`）；非 owner Peer 的角色策略 → `@deepseek-ai/dsh-api-remote-access`。
- **deferred（确无对照，mini 自定增强）**：**两进程 HTTP 反代拓扑**（DSH 的 Gateway/Connection 跑在同一 Host 环境内、经共享 Connection 与 `/api/remote.mux` WebSocket 调度，未找到「独立进程反代到另一 host 守护进程」的赋值点）、**双令牌角色分离**（DSH 是单令牌/Cookie Peer 准入）、**头改写规则**（DSH 不向独立上游转发）。
- **simplified（待人裁确认代价）**：失败降级无 Peer 准入/载体重试（代价＝代理单点、无重连抽象，触发 C2/C3）；资源背压无 per-stream inbox/outbox 闸（触发 C3 的 100 并发压测切片）。

DSH 的「读面与订阅面分离」由 A④ 已对齐，本片不重复。

## 人裁（2026-12-10 已放行）

新增依赖 FastAPI/uvicorn、C1 提前、单用户范围、host 零改动四项已由用户明确指示；其余 8 项分叉见 `verification-contract.md`「待裁决」，按建议默认值写入规格，人审可推翻。