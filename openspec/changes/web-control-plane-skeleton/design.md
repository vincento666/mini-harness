# web-control-plane-skeleton：design

## 1. 形状（数据与接口）

**新模块** `src/mini_harness/cli/web.py`：一个 `WebServer` 类（FastAPI app + uvicorn 启动），复用 `cli/host_trust.py` 的 `host_header_allowed` / `origin_matches_host` / `is_loopback_host` / `is_wildcard_host` / `is_bindable_literal` / `parse_trusted_hosts`，复用 `cli/host.py` 已有的 `SlidingWindow`、`MIN_TOKEN_LENGTH`、`REQUEST_BODY_LIMIT`、`MUTATING_RATE_LIMIT`、`AUTH_FAILURE_RATE_LIMIT`、`RATE_WINDOW_SECONDS` 常量与 TLS 构造思路。**不 import `session/`**：控制面不认识会话。

**三个面**：

| 面 | 路径 | 鉴权 | 归属 |
|---|---|---|---|
| 静态 UI | `/`、`/index.html`、`/assets/*`、`/favicon.svg`、`/manifest.webmanifest` | 免 Bearer，过来源栅栏 | 控制面本地 |
| 反代 | `/api/<rest>` → 上游 `/<rest>` | 用户 Bearer | 透传 host |
| 控制面自身错误 | 任意 | — | `502 UPSTREAM_UNAVAILABLE` 等 |

**令牌两个**：`MINIHNS_WEB_TOKEN`（+`_PREVIOUS`）是用户面凭据，只在控制面校验；`MINIHNS_HOST_TOKEN` 是服务面凭据，只出现在控制面→host 的请求里。host 侧环境变量语义完全不变——它一直只认一个 token，本 change 只是把那个 token 的角色从「用户令牌」改称「服务令牌」。

## 2. 机制（谁在何时做什么）

请求链（顺序即规格里的判定顺序）：

1. `Host` 头缺失 → 400；
2. 来源栅栏（Host 白名单 → `Sec-Fetch-Site: cross-site` → Origin authority / `null`）→ 403；
3. 变更类 per-peer 限流 → 429；
4. `OPTIONS` → 204 + CORS，不进路由、不要令牌；
5. 静态路径且 GET/HEAD → 本地文件，免令牌；
6. `/api/*` → 用户 Bearer 校验（失败先扣鉴权失败配额）→ 401；
7. 路径穿越检查 → 400；
8. 剥 `/api`、改写头、以 httpx 流式发上游；
9. 逐块回写响应，客户端断连 → 取消上游任务；
10. 上游连不上 → 502 信封。

**头改写是这一片的核心机制**：host 的 `host_header_allowed` 要求 `Host` 是 loopback / 绑定地址 / trusted-host，`origin_matches_host` 要求 Origin authority 与 Host 相同。若控制面原样转浏览器的 `Host: 127.0.0.1:19420` 与 `Origin: http://127.0.0.1:19420`，host 会 403。所以控制面**必须**把 `Host` 重写为上游 authority，并**剥掉** `Origin` / `Sec-Fetch-Site`——浏览器语义已在第 2 步终结，对上游只发服务端语义。这不是「为绕过栅栏而放宽 host」，host 一行不改。

**SSE**：httpx 的流式响应按块 `aiter_raw()`，每块立即 `write` 并 `drain`；上游请求绑在客户端请求的取消域上，客户端断连即 cancel。MUST NOT 设读超时（`--approval-timeout 0` 时空闲可超小时级，心跳 15 s 一次）。

## 3. 语义（默认值、边界、错误）

- 端口缺省 `19420`（host 是 `19410`，两者可同机共存）；绑定缺省 loopback；非 loopback 强制 TLS，与 host 同规矩。
- 体量上限沿用 `1 MiB`，**控制面不得更小**，否则合法请求被提前拦掉。
- 限流数值沿用 host 的 120/min 与 10/min，但**计量对象不同**：控制面按真实客户端 peer 计，host 按控制面 peer 计。
- 错误词：控制面自身的错误复用既有词；唯一新词 `UPSTREAM_UNAVAILABLE`（502）只写在 `web-control-plane`，不进 `host-api`。
- 未注册路径：`/api/*` 的未知子路径由上游决定（route-missing 404 空正文原样透传）；非 `/api`、非静态的路径由控制面 404。

### 3.1 成本与收益

**收益**：① 浏览器面职责单一归属，壳只连一个 origin；② 用户令牌与数据面凭据解耦，用户令牌泄露不等于 host 令牌泄露；③ host 不再需要面向公网，攻击面收缩到 loopback；④ 为 C2–C6 留出真实接缝（换 upstream 解析即成粘性路由），避免壳建完再返工。

**代价**：① 两个运行时依赖（fastapi、uvicorn，及 starlette/anyio 传递依赖），装包体积与 CVE 面变大；② 多一跳进程与一次内存拷贝，SSE 首帧多一次调度延迟；③ 双令牌 = 两套轮换运维，配错任一个都 401/502；④ host 的 per-peer 限流退化为全局（见 §4），真正的 per-client 限流责任转到控制面，配错就等于没有限流；⑤ 两条命令启动，单机开发体验比现在差一步。

## 4. 与既有规格的关系（必须显式记账）

- **`host-protocol` v1 冻结（ADR-0060）**：删 host 的鉴权/来源/静态属破坏性变化，须 `protocol` 加一 + 壳 fail-loud。本 change 因此**host 零改动**，`protocol` 仍 `1`，`capabilities` 键集合不变。冻结面判据（seam ⑥ 硬编码端点清单）应全部仍绿——这也是「零改动」的判据。
- **`host-api` 上限节明写「MUST NOT 依赖 `X-Forwarded-For`，按连接 peer 地址计」**：反代后 host 看到的 peer 恒为控制面地址，于是**所有浏览器共享同一份 120/min 与 10/min 配额**。措辞要精确：这是「按反代 peer 共享」，**不是 host 改成了全局计数**——host 的计量键仍是连接 peer，代码与规格都没动。单用户下可接受（只有一个 owner），per-client 计量责任在控制面，必须写进部署文档。这条是 ADR-0061 的 Consequences 之一，不是缺陷。
- **两侧计量键不同**：控制面侧 peer = 真实浏览器地址；host 侧 peer = 控制面地址。实现时 MUST NOT 把 host 的常量注释连语义一起抄过来。
- **鉴权失败配额的实际效果变化**：用户令牌错误在控制面就被拒，不会到达 host，所以 host 的 10/min 鉴权失败配额今后只在服务令牌配错时才触发。这是收益（噪声不进数据面），不是回归。
- **SSE 连接上限**：控制面不自设，沿用 host 的 8/4。反代后所有连接来自同一 peer，但 host 的上限本来就不按 peer 分，语义不变。

## 5. seam 边界与测试策略

**只落 seam ⑥（CLI 黑盒，subprocess 跑真实命令）**，不新增缝。装配与组合按既有纪律在 ② 与 ⑥ 判，不为控制面开第八个缝。

- **双进程 fixture**：真起 `minihns host`（loopback、服务令牌）+ 真起 `minihns web`（用户令牌、`--upstream` 指向它），用真实 HTTP 客户端打控制面。既有 host 子进程 fixture 可复用。
- **上游观察**：为了断言「上游零请求」「上游收到的头集合」「活跃流回落」，需要一个**可观察的上游**。两种手段：① 真实 host + `/health.sessions` 与 SSE 连接数间接观察；② 测试内起一个**记录型上游桩**（只为断言头与请求计数，不模拟会话语义）。头改写与「零请求」类判据用 ②，端到端行为一致性用 ①。**桩只服务单元测试，不算完成判据**（ADR-0024）。
- **一致性判据用表驱动**：同一组请求分别打控制面与直连 host，比对 `(status, body, 选定响应头)`。清单必须**独立硬编码**，不从实现的路由表生成（否则实现漂移测不出来，L-001 同型）。
- **首帧延迟判据（复核 M1 已改）**：主判据改为**因果序**，不用时间阈值——上游写第一帧后停 `300 ms` 再写第二帧，断言 `t_recv1 < t_send2`。缓冲实现必然红，且不依赖机器速度，无假绿空间。辅助数值上界 `t_cp - t_direct <= max(50 ms, 0.5 × t_direct)`，取点口径固定为「发出订阅请求 → 收到第一个 SSE 字节」。数值上界只作辅助，MUST NOT 单独当判据。
- **host 独立调试回归**：另有一组判据只起 host、不起控制面，用 curl 走完 `/health`、`/sessions`、`/commands`、静态、OPTIONS、401，证明本 change 是加法。**实测已过**（2026-12-10，端口 19411：`/health` 200 且 `protocol=1`、带 token `/sessions` 200、无 token 401、静态 `/` 200、`/commands` 200、OPTIONS 204）。
- **断连判据**：客户端主动关闭后，轮询上游活跃流计数直到回落，超时 5 s 判红。
- **不测**：多租户、并发压测、进程编排、沙箱。

## 6. 撤回与简化记录

- **撤回**：初稿曾考虑「控制面透传用户 token 给 host」以省一个环境变量——否决，服务令牌会形同虚设（ADR-0061 Considered Options ③）。
- **撤回**：曾考虑删 host 的 `_guard` 浏览器分支让 host 真正变薄——否决，命中协议冻结破坏性面（ADR-0061 ②）。**「host 更纯粹」在本片是拓扑意义上的**，删代码要等协议 v2，此处显式记账避免下一个人误以为漏做。
- **简化**：控制面不拉起 host（编排属 C4），单机要两条命令；代价写在 §3.1。
- **无对照收窄（复核 M2 已改）**：不再整片记无对照。信任栅栏、鉴权准入、断连取消、控制面无状态在 DSH **有一手赋值点**（`packages/client/connection` 的职责表原文含 trust boundary 与 cancellation；`packages/api/gateway` 是 Host dispatcher；`docs/api-gateway.md` 已核）。仍记 `deferred` 的只有**两进程反代拓扑、双令牌角色分离、头改写规则**三项。版本 skew：npm dist-tag 滞后 master，一律以 commit `da0d9842537f` 为锚。