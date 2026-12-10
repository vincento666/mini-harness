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
- **`host-api` 上限节明写「MUST NOT 依赖 `X-Forwarded-For`，按连接 peer 地址计」**：反代后 host 看到的 peer 恒为控制面地址，于是 host 的 120/min 与 10/min **退化为全局配额**。单用户下可接受（只有一个 owner），但必须写进部署文档；控制面承担 per-client 计量。这条是 ADR-0061 的 Consequences 之一，不是缺陷。
- **鉴权失败配额的实际效果变化**：用户令牌错误在控制面就被拒，不会到达 host，所以 host 的 10/min 鉴权失败配额今后只在服务令牌配错时才触发。这是收益（噪声不进数据面），不是回归。
- **SSE 连接上限**：控制面不自设，沿用 host 的 8/4。反代后所有连接来自同一 peer，但 host 的上限本来就不按 peer 分，语义不变。

## 5. seam 边界与测试策略

**只落 seam ⑥（CLI 黑盒，subprocess 跑真实命令）**，不新增缝。装配与组合按既有纪律在 ② 与 ⑥ 判，不为控制面开第八个缝。

- **双进程 fixture**：真起 `minihns host`（loopback、服务令牌）+ 真起 `minihns web`（用户令牌、`--upstream` 指向它），用真实 HTTP 客户端打控制面。既有 host 子进程 fixture 可复用。
- **上游观察**：为了断言「上游零请求」「上游收到的头集合」「活跃流回落」，需要一个**可观察的上游**。两种手段：① 真实 host + `/health.sessions` 与 SSE 连接数间接观察；② 测试内起一个**记录型上游桩**（只为断言头与请求计数，不模拟会话语义）。头改写与「零请求」类判据用 ②，端到端行为一致性用 ①。**桩只服务单元测试，不算完成判据**（ADR-0024）。
- **一致性判据用表驱动**：同一组请求分别打控制面与直连 host，比对 `(status, body, 选定响应头)`。清单必须**独立硬编码**，不从实现的路由表生成（否则实现漂移测不出来，L-001 同型）。
- **首帧延迟判据**：同进程内测两条路径的首帧到达时间，断言控制面额外开销在同一数量级内；MUST NOT 用固定毫秒阈值当唯一判据（机器抖动会假红/假绿），改为「控制面首帧不晚于直连首帧 + 一个宽松上界」且**必须能在缓冲实现下变红**（变异种子）。
- **断连判据**：客户端主动关闭后，轮询上游活跃流计数直到回落，超时 5 s 判红。
- **不测**：多租户、并发压测、进程编排、沙箱。

## 6. 撤回与简化记录

- **撤回**：初稿曾考虑「控制面透传用户 token 给 host」以省一个环境变量——否决，服务令牌会形同虚设（ADR-0061 Considered Options ③）。
- **撤回**：曾考虑删 host 的 `_guard` 浏览器分支让 host 真正变薄——否决，命中协议冻结破坏性面（ADR-0061 ②）。**「host 更纯粹」在本片是拓扑意义上的**，删代码要等协议 v2，此处显式记账避免下一个人误以为漏做。
- **简化**：控制面不拉起 host（编排属 C4），单机要两条命令；代价写在 §3.1。
- **无对照**：DSH 一手资料未找到独立控制面/反代层的赋值点，本拓扑记 `deferred`（mini 自定增强），不当成已对齐。