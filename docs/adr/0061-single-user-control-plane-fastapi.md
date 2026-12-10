---
Status: accepted
---

# 单用户先上 FastAPI 控制面，host 协议 v1 零改动

把 ADR-0059 的控制面**提前到单用户阶段**落地：新增 `minihns web`（FastAPI + uvicorn，**新增运行时依赖**，2026-12-10 人裁放行）作为唯一面向浏览器的入口，承担静态 UI、用户 Bearer、来源栅栏、CORS 与 per-client 限流，再以**独立服务令牌**把 `/api/*` 流式反代到只绑 loopback 的 `minihns host`；**host 侧零代码改动**（协议 v1 已冻结，ADR-0060），它的 Host/Origin/静态栅栏保留为纵深防御但不再面向浏览器。理由是浏览器面职责需要单一归属，而会话表、队列与子进程状态必须留在数据面；**多租户、账号、会话归属、配额审计仍无限期后置**，本片只做单用户。

**Considered Options**：① 复用已有 aiohttp 写控制面（零新依赖，但与 ADR-0059 的 FastAPI 方向分叉、上多用户时要重写，否）；② 删掉 host 的鉴权/来源/静态代码让 host「变纯粹」（命中 ADR-0060 破坏性面，须 `protocol` 加一 + 壳 fail-loud 配合，代价远大于收益，否）；③ 控制面把用户 token 原样透传给 host（服务令牌形同虚设，用户令牌泄露即等于 host 令牌，否）；④ 控制面拉起 host 子进程（进程编排属 C4，本片不做，两条命令启动）。

**Consequences**：「host 更纯粹」在这一步是**拓扑意义上的，不是删代码**——想删 host 的薄层要等协议 v2；双令牌 `MINIHNS_WEB_TOKEN`（用户面）与 `MINIHNS_HOST_TOKEN`（服务面）各自轮换；控制面必须把 `Host` 重写为上游 authority 并剥掉 `Origin` / `Sec-Fetch-Site` / `X-Forwarded-*`，否则 host 来源栅栏直接 403；host 的 per-peer 限流在反代后**退化为全局**（`host-api` 明禁按转发头计），per-client 限流因此必须由控制面承担；SSE 反代必须流式不缓冲、客户端断连即取消上游；上游不可达是控制面自己的 `502 UPSTREAM_UNAVAILABLE`，不进 `host-api` 词表、`protocol` 仍 `1`。