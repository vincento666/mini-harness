# 验证契约

**日期**：2026-12-10。这是人审的那一页；通过后进入 apply。

## 目标

让浏览器只连一个新的控制面进程，由它管登录与网页，再把请求转给原来的 host；host 一行代码不改，用户看到的每个行为与直连时一样。

## 可观察行为

1. **入口与启动校验**：`minihns web` 能起能停，缺令牌/坏地址/非 loopback 无 TLS 在占端口前就退出 2（seam ⑥）。
2. **浏览器面判定**：跨站来源、坏令牌、超体量、超速率都由控制面拒绝，且被拒的请求不打上游（seam ⑥）。
3. **上游只见服务端语义**：上游收到的 `Host` 是上游地址、`Authorization` 是服务令牌，没有 `Origin`/`Sec-Fetch-Site`/`X-Forwarded-*`，也没有用户令牌（seam ⑥）。
4. **行为逐点一致**：同一组请求经控制面与直连 host，状态码、正文、选定响应头相同；SSE 帧逐字节相同、首帧不被缓冲、心跳可见、断连即取消上游（seam ⑥）。
5. **边界与零改动**：用户令牌直连 host 必 401；重启控制面不丢会话；既有 host 冻结面判据全绿、`protocol` 仍 `1`；**只起 host、不起控制面时 curl 全套照常可用**（含 `--static-dir` 与直连 SSE）（seam ⑥）。

## 判据（seam 映射）

| 行为 | 判据 | 证据等级 |
|---|---|---|
| 1 | seam ⑥：6 组坏启动各断言退出码 `2` + stderr detail + 端口未监听 + 无日志文件；好启动断言 `/` 或 `/api/health` 可达 | 跑到 |
| 2 | seam ⑥：`cross-site`/`Origin: null`/异 authority Host → 403；错/缺 Bearer → 401；`1 MiB + 1` → 413；变更类第 121 次 → 429 带 `Retry-After`；每条同时断言**上游请求计数不增加** | 跑到 |
| 3 | seam ⑥：记录型上游断言收到的头集合（`Host` == 上游 authority、`Authorization` == 服务令牌、`Origin`/`Sec-Fetch-Site`/`X-Forwarded-*` 全不存在）；再断言用户令牌字符串不出现在上游任何请求的头/查询/正文里 | **跑到（本 change 安全所依赖的事实）** |
| 4 | seam ⑥：表驱动一致性——独立硬编码的端点清单（含 `/health`、`/sessions` CRUD、`messages`、`commands`、`cancel`、`resume`、`approvals`、`questions`、`projections`、`events`、`history/events`、`artifacts`、`/commands`、OPTIONS/HEAD/405/404 例外）逐条比对 `(status, body, 选定头)`；SSE 断言帧序列逐字节相等 + `: keepalive` 可见 + **因果序 `t_recv1 < t_send2`（上游两帧间隔 300 ms）** + 辅助上界 `max(50 ms, 0.5 × t_direct)` + 断连后上游活跃流 5 s 内回落 | 跑到 |
| 5 | seam ⑥：用户令牌打 host `/sessions` → 401、服务令牌 → 200；重启控制面后 `/api/sessions` 的 `status`/`last_seq` 不变；既有 `host-protocol`/`host-api` 判据全绿且 `protocol == 1`、`capabilities` 键集合不变；**独立调试回归**：只起 host 时 curl `/health` 200、带 token `/sessions` 与 `/commands` 200、无 token 401、静态 `/` 200、`OPTIONS` 204、直连 SSE 帧与经控制面相同 | 跑到 |
| 收尾 | 真实端点：经控制面跑一次真实模型会话（OpenRouter），审批 → 工具落盘；UAT 独立跑判；变异一轮 | 真实应用复现 |

## 坏法清单（变异种子）

1. **反代缓冲 SSE**：等整段或攒到阈值再发 → 首帧延迟判据与心跳判据必须红。
2. **原样转发浏览器 `Host`/`Origin`**：host 来源栅栏 403 → 一致性判据必须红；**反向坏法**：为让它通过而放宽 host 栅栏 → 「host 零改动」判据必须红。
3. **透传用户令牌给上游**：服务令牌形同虚设 → 行为 3 的头集合判据必须红。
4. **客户端断连后上游继续**：泄漏连接与轮 → 断连判据必须红。
5. **上游不可达返回 200 空流或裸 500 文本**：破坏错误信封 → 502 信封判据必须红。
6. **把上游 429/404 改写成 502**：错误归属错乱 → 「上游错误不被覆盖」判据必须红。
7. **鉴权豁免面反了**：静态吃 Bearer 或 `/api` 免 Bearer → 静态/鉴权判据必须红。
8. **路径穿越透传**：`/api/%2e%2e/...` 打到上游越界路径 → 400 判据必须红。
9. **给上游加 `X-Forwarded-For` 并按它限流**：违反 `host-api` 明禁 → 头集合判据必须红。
10. **控制面体量上限小于 1 MiB**：合法请求被提前拦掉 → 1 MiB 边界判据必须红。
11. **对 SSE 设读超时**：`--approval-timeout 0` 的长空闲被掐断 → 心跳/长空闲判据必须红。
12. **控制面持有会话状态**：重启后列表空或 `last_seq` 变化 → 无状态判据必须红。
13. **给 SSE 响应加 `Content-Length`**：客户端按定长读、流被截断 → SSE 头判据必须红。
14. **误改 host 让直连调试退化**（删路由/禁静态/改鉴权）：独立调试回归判据（行为 5）必须红。

## 不验什么

- 多租户、账号/IdP、会话归属、每租户 workspace/密钥/记忆隔离、配额审计（C2/C5）。
- PG/Redis、粘性路由、多副本、温池、健康探针、崩溃重拉、进程编排（C3/C4）。
- 100 并发 SSE 压测与吞吐/延迟基准（C3 判据，本片只验「不缓冲」这一条性质）。
- 沙箱强化、容器/microVM/gVisor（C6）；通知与移动审批（OQ17，P1.5）。
- **host 代码删减**：本片不删 host 的鉴权/来源/静态，不升 `protocol`；「更纯粹」只由拓扑达成。
- 控制面自身 TLS 终止之外的公网加固（WAF、mTLS、速率自适应）。
- 壳前端实现（本片只交付控制面进程，UI 构建产物由壳 change 提供）。

## 第一轮复核的闭合（2026-12-10，产物 `docs/verification/web-control-plane-skeleton-dsh-review.md`）

- **M1 首帧上界未钉死 → 已闭合**：主判据改因果序 `t_recv1 < t_send2`（上游两帧间隔 300 ms），不依赖机器速度、缓冲实现必然红；数值上界降为辅助并给死 `max(50 ms, 0.5 × t_direct)` 与取点口径。
- **M2 对齐锚点不足 → 已闭合**：信任栅栏/鉴权准入/断连取消/控制面无状态改记 `aligned` 并锚到 `packages/client/connection`、`packages/api/gateway`、`docs/api-gateway.md`（已独立核实职责表原文含 trust boundary 与 cancellation）；仅两进程拓扑、双令牌、头改写保留 `deferred`。
- **m1–m5 → 已闭合**：启动校验枚举补全（含 port 越界、previous==current、服务令牌、TLS 成对与材料、bind 失败）；限流措辞改「按反代 peer 共享 ≠ host 改全局计数」；两侧计量键显式区分；版本 skew 以 master commit 为锚；坏法补 `Content-Length` 与「误改 host」两条（共 14 条）。
- **用户追加要求 → 已写成 Requirement**：host 独立运行与 curl 直连调试能力不变（含 `--static-dir` 与直连 SSE），本 change 是加法不是减法；实测已过（端口 19411 全套）。

## 待裁决

按建议默认值写入规格，人审可逐条推翻：

1. **新增依赖**：`fastapi` + `uvicorn`（传递引入 starlette/anyio）。建议接受并 pin 上限（`fastapi>=0.115,<1`、`uvicorn>=0.30,<1`）。备选：复用已有 aiohttp 写控制面（零新依赖，但与 ADR-0059 方向分叉）。**用户已指示 FastAPI，此项记为已裁。**
2. **CLI 名**：建议 `minihns web`。备选 `ui` / `control-plane`。
3. **端口缺省**：建议 `19420`（host `19410`）。
4. **令牌变量名**：建议用户面 `MINIHNS_WEB_TOKEN`（+`_PREVIOUS`），服务面复用 `MINIHNS_HOST_TOKEN`。备选：新增 `MINIHNS_HOST_SERVICE_TOKEN` 以免与既有部署语义混淆。
5. **路径前缀**：建议 `/api/*` 剥前缀反代。备选：同路径反代 + 静态另挂子域（壳要改 base URL）。
6. **host 零改动**：建议保留 host 栅栏作纵深，不删代码。若人要求真删，须先裁 `protocol` 升 `2` 并另立 change。
7. **限流归属**：建议控制面承担 per-client 120/min 与 10/min，host 侧退化为全局并写进部署文档。备选：host 侧改按可信转发头计（会改既有规格，不建议）。
8. **上游不可达错误**：建议 `502 UPSTREAM_UNAVAILABLE`，只属本 capability；读超时与连接失败共用该词（不新增 504）。
9. **两项 simplified 欠账的代价确认**：失败降级无 Peer 准入/载体重试（代价＝代理单点、无重连抽象，触发 C2/C3）；资源背压无 per-stream inbox/outbox 闸（触发 C3 的 100 并发压测）。建议接受并记账，不在本片补。