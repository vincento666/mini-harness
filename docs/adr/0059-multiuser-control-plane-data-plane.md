---
Status: accepted（「v1 单用户仍走 host 单源」这一条由 ADR-0061 部分取代，2026-12-10；多租户不排期仍然有效）
---

# 多用户宿主采用控制面/数据面分离

多用户并发时单个 aiohttp host 进程只有一张会话表、一份内存队列与一个 token，无法靠多 worker 水平扩；决定采用**无状态 FastAPI 控制面**（账号/令牌、租户→host 粘性路由、静态 UI、HTTP+SSE 流式反代、限流；共享状态进 Redis/PG，可多副本）加**每租户一个 aiohttp host 数据面进程**（会话/队列/子进程/SSE 自有，只绑 loopback 或 unix socket，由 systemd/容器/k8s 管理，绝不 gunicorn 多 worker），因为 host 是有状态的而控制面必须无状态可扩。方向已于 2026-12-09 经人裁但**不排期**：启动多用户仍须人重新裁决会话归属、工作区/密钥/记忆隔离、审批归属、配额审计与 ADR-0046 env 清理；组件、并发模型、瓶颈与扩容、沙箱分级见 `docs/analysis-web-shell-multiuser-2026-12-09.md` §3–§4。

**Considered Options**：A host 单源（缺控制面，只能每用户一进程但无人路由/鉴权）、B 壳单源+反代（方向对但未写死无状态约束）、C 壳内嵌 host（故障域合并、状态重复、不可水平扩）均否；gunicorn 多 worker 跑有状态 host 明确禁止。

**Consequences**：控制面反代 SSE 必须流式不缓冲、客户端断连即取消上游；数据面进程数=租户数，温池+调度器是冷启动扩容前提；v1 单用户仍走 host 单源（`--static-dir` 可选），上控制面时 host 不传该 flag，静态路由保留但关闭，不算返工。