# Design：host-single-user-remote

## 1. 边界

本 change 只动 **HTTP 传输层**：绑定、TLS、Host/Origin 信任、token 轮换、资源上限。它不改：

- 内核、日志、工具、围栏；
- 会话生命周期与事件形状；
- `serve` 的一次性语义与 `run` / `chat` 的 flag 表。

`host` 的 13 个端点与 `session/start.entry` 保持不变；壳仍按 H1/H2 的 header-only 方式消费。`host` 与 `serve` 各自保留 host 校验器：host 拒绝通配、只收具体字面量；`serve` 仍按 `event-stream` 规格接受 `127.0.0.1` / `0.0.0.0`，不因本 change 收窄。

## 2. 启动顺序

1. 解析 flag；`--host` 必须是 loopback 或具体接口字面量，通配地址拒绝。
2. 读 token：`MINIHNS_HOST_TOKEN` 必需，`MINIHNS_HOST_TOKEN_PREVIOUS` 可选；长度与相等校验。
3. 若 `--host` 非 loopback 而 TLS 两项都没给：退出 2（非 loopback 明文拒绝）。
4. 若给了 TLS 任一项：要求两项齐全；构造 `SSLContext(PROTOCOL_TLS_SERVER)`，`load_cert_chain`；失败即退出 2。
5. 若 `--host` 非 loopback **或 `--trusted-host` 非空**：要求 `--os-write-deny` 且写拒绝探针通过（`m15b-write-deny` 的 provider）；同时拒绝 `--allow-danger-full-access`（它会绕过 OS 写拒绝）。
6. 绑定；失败退出 2。启动行打印 `http(s)://host:port`，不打印 token。

任何一步失败都发生在创建会话日志之前。

## 3. 请求处理顺序

中间件按此顺序（与 DSH 的「来源先于身份」一致）：

1. **Host 栅栏**：`Host` 归一化后必须是 loopback、绑定地址字面量或某个 trusted-host；否则 403。
2. **Origin / Fetch Metadata**：有 `Origin` 则其 authority 必须等于 `Host` 的 authority（默认端口按 Origin 的 scheme 归一化）；`Origin: null` 只在 loopback 且无 trusted-host 时放行；`Sec-Fetch-Site: cross-site` 拒绝。
3. **速率限制**：按 peer IP 计数；变更类方法与鉴权失败分别计数；超限 429 + `Retry-After`。
4. **鉴权**：除 `/health` 与合法的 CORS 预检（`OPTIONS` + `Access-Control-Request-Method`）外比对两个 token 之一（常量时间）；失败 401。
5. **会话 id 校验**与路由。

`/health` 与预检只跳过第 4 步；Host/Origin 拒绝在匿名路由同样生效（否则 DNS rebinding 可以探测服务）。

### 3.1 authority 归一化

- trusted-host 条目用 `urllib.parse.urlsplit("//" + entry)` 解析；拒绝 userinfo、路径、query、fragment、空 host；host 小写；解析后再序列化必须与原字符串一致（大小写除外）。**显式拒绝**：任何 `%`（percent-encoding）、zero-padded 端口、未加方括号的 IPv6、`0x`/八进制形式的 IPv4；IP 字面量用 `ipaddress.ip_address` 复核，域名按原样小写比较。
- 无端口条目只匹配 host（任意端口）；带端口条目精确匹配 `host:port`。
- loopback 判定：`127.0.0.0/8`、`::1`、`localhost`、IPv4-mapped 的 `::ffff:127.0.0.1`；IPv6 字面量按带方括号的 authority 比较。
- 绑定地址是具体接口字面量时，`Host` 的 host 部分相等即放行（不限端口）。
- `Host` 缺失按 400。

### 3.2 TLS 与反代

监听器 TLS 用 aiohttp 的 `ssl_context`；证书只在启动时读一次。反代部署：host 绑 `127.0.0.1`，代理保留浏览器可见的 `Host`，TLS 在代理终止；`--trusted-host` 点名该 authority。mini 不解析 `X-Forwarded-*`，因此速率限制按代理的 peer 地址计（同机反代等于全局限流）——这是有意的简化，写进 ADR。

## 4. 资源上限

| 项 | 默认 | 落点 | 超限 |
|---|---|---|---|
| 请求体 | 1 MiB | `Application(client_max_size=...)` + 错误映射 | 413 `PAYLOAD_TOO_LARGE` |
| 活跃 SSE | 全局 8 / 每会话 4 | `HostServer` 计数器，prepare 之前检查 | 429 `TOO_MANY_STREAMS` |
| 慢读者队列 | 1024 条 | `SessionHandle` 的订阅队列 | 断开 + ephemeral `stream/end(reason: slow_consumer)`（不落日志） |
| 变更类请求 | 120 次/分/IP | 令牌桶 | 429 `RATE_LIMITED` + `Retry-After` |
| 鉴权失败 | 10 次/分/IP | 令牌桶 | 429 `RATE_LIMITED` |

aiohttp 自带的 413 响应体不是宿主信封，需要一个错误中间件把 `HTTPRequestEntityTooLarge` 映射成 `{"error":{"code":"PAYLOAD_TOO_LARGE",...}}`。

慢读者：日志追加与会话推进不等待订阅者；队列满时只处置该订阅者，不改变 `handle.status`。

## 5. token 轮换

- 启动时把 current 与 previous 放进 `tuple`，鉴权逐项 `hmac.compare_digest`。
- 轮换操作：设置新 current + 旧 previous → 重启 → 分发新 token → 去掉 previous → 再重启。
- 没有热重载；没有 token 文件。理由：密钥纪律（环境变量）与最小实现。
- token 不进 URL；没有 cookie 交换，所以 `origin` 检查不依赖 cookie。

## 6. 破坏性变更

- `--host 0.0.0.0` 从「允许」变成「启动期拒绝」；需要通配的场景必须给出具体接口地址。
- 非 loopback 明文从「允许但有风险」变成「拒绝」；反代部署必须走 loopback + trusted-host。
- 两个变更都写进 proposal 的「待裁决」与 ADR；迁移说明进 `docs/CURRENT.md`。

## 7. 测试策略（七缝）

- **seam ⑥（CLI 黑盒）**：起真实 `minihns host` 子进程。
  - 绑定/flag 校验：wildcard 拒绝、TLS 半套拒绝、非 loopback 无 TLS 拒绝、非 loopback 无写拒绝拒绝。
  - 信任栅栏：默认 loopback 下陌生 Origin 403；`--trusted-host` 下 Host+Origin 放行、错 Origin 403、`Origin: null` 403、`Sec-Fetch-Site: cross-site` 403；`/health` 也受 Host/Origin 约束。
  - 鉴权：无 token 401、双 token 都 200、相同双 token 启动失败、token 不出现在响应/日志。
  - 限额：1 MiB + 1 字节 → 413 信封；同会话第 5 条 SSE → 429；速率限制用可注入的时钟/上限（或把上限压到很小）断言 429 + `Retry-After`。
- **单元层**：authority 归一化（端口/大小写/IPv6/非法条目）、Origin 比较、令牌桶、慢读者队列满的断开。
- **TLS 握手**：CI 只测证书材料校验（固定 fixture PEM 或临时生成，失败路径）；成功握手与 curl 走真实端点/UAT。
- **不新增缝**：全部落在 ⑥ 与既有单元测试；不开前端缝。

## 8. DSH 十项（一手：commit `841f76d3c51966375ebed9b25512ebce4ac02079`）

一手锚点：`docs/user/guide/public-deployments.zh.md`（https://deepseek-harness.github.io/deepseek-harness/guide/public-deployments）、`packages/client/connection/README.zh.md`（Browser authentication and request trust）、`packages/host/authentication-token/README.zh.md`、`packages/host/webserver/src/index.ts`（Config/TlsConfig）、`packages/client/connection/src/api-request-trust.ts`。

| # | 项 | DSH | mini | 结论 |
|---|---|---|---|---|
| 1 | 形状 | `--tls-cert`/`--tls-key`、`--trusted-host`、`--public-url`；启动 token 换签名 cookie；`packages/client/remote-connection` 另有二维码一次性 ticket（fragment，默认 120s；新设备经 pairing 审批）、HttpOnly/SameSite=Strict 的 Remote cookie（30 天）与 `?token=` 登录链接 | 前两者 + 双 token 环境变量；无 `--public-url`、无 ticket、无 cookie | simplified（代价：多设备只能手工分发 token，不能按设备撤销，也没有 HttpOnly 保护） |
| 2 | 机制 | 来源检查在凭据验证前；TLS 在监听器或代理终止 | 同序；TLS 在监听器或代理终止 | aligned |
| 3 | 语义 | 通配地址（含 IPv4-mapped）加载期拒绝；坏 TLS 不回退；无端口 trusted-host 匹配任意端口；trusted-host 解析后序列化不变（大小写除外）；不采信转发头/Origin 建立身份；带 Origin 必须同 authority，不接受 null；缺 Host 视为不可信（403）（`packages/client/connection/src/api-request-trust.ts`） | 同；`Origin: null` 一律拒绝；缺 Host 定 400 | simplified（代价：H1 的 Electron `file://` null 例外取消，桌面壳需带真实 Origin；缺 Host 状态码不同） |
| 4 | 不变量 | 来源拒绝不建立身份；认证与授权分开 | 同；token 只做身份，审批仍逐次 | aligned |
| 5 | 面 | 浏览器、Host、日志三面；token 不进渲染层（桌面） | 浏览器 header、Host、日志；token 在壳的 localStorage（已知妥协） | simplified（代价：XSS 可读 token；无 HttpOnly） |
| 6 | 失败 | 无 token 401、来源 403、坏 TLS 启动失败；无沙箱 fail closed 属 sandbox 文档，非本页 | 同；新增 413/429 与慢读者断开；无沙箱 fail closed 由 `m15b-write-deny` 负责 | aligned + added（前四项有对照；沙箱项标「无对照」） |
| 7 | 组合 | trustedHosts 在 Connection 行配置；TLS 在 webserver 行 | flag 在 host 入口；无配置行 | simplified（代价：不能用配置文件） |
| 8 | 资源 | `maxRequestBodyBytes` 默认 300 MiB（`packages/client/connection/README.zh.md`「已知限制与暂缓事项」；流式路由绕过）；配对路由有 `requestIntervalMs=1000ms` 的请求间隔与 `maxRequests=32` 的请求池上限，无通用 API 限流；连接靠 closeAllConnections 收尾 | 1 MiB、SSE 8/4、120/10 每分钟、慢读者队列 1024 | simplified + added（mini 更严；代价是可能误伤高频客户端） |
| 9 | 信任 | token + cookie + Origin/Host；loopback/绑定地址/trustedHosts；非 loopback 明文只警告 | header-only token + Host/Origin；非 loopback 或 trusted-host 均强制 OS 写拒绝，非 loopback 还强制 TLS | simplified + added（TLS 与写拒绝门槛无 DSH 对照；代价：部署更受限） |
| 10 | 回放 | 认证与信任不进日志（token 插件与 WebServer 的职责划分，无单独赋值点） | 同；`session/start` 不含 token | simplified（代价：只有 mini 显式判据，DSH 无逐行对照） |

## 9. 风险

- **反代与限流**：不信任 `X-Forwarded-For` 使限流按代理 IP 计，多设备共享一个桶；这是安全优先的默认，若误伤再单立 change。
- **`Origin: null` 的一刀切**：Electron `file://` 只在 loopback 桌面壳用；远程模式拒绝它是正确的，但桌面壳将来若直连远程会受影响（届时由壳带 `Origin`）。
- **token 在 localStorage**：H1 已定；本 change 不解决，ADR 记录残余风险。
- **TLS 只读一次**：证书续期需要重启；与 DSH 一致，记入 ADR。
