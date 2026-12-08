# Tasks

## 1. 实现

- [ ] 1.1 启动参数校验（seam ⑥）：先写判据——通配 `--host` 退出 2、TLS 只给一半退出 2、非法 `--trusted-host` 退出 2、`run` 不认识这些 flag、`serve --host 0.0.0.0` 行为不变；再实现（`serve` 与 `host` 使用各自校验器，不共享收窄后的词表）
- [ ] 1.2 监听器 TLS（seam ⑥ + 单元）：先写判据——非 loopback 无 TLS 退出 2、坏证书/不配对私钥退出 2 且不绑端口、证书只读一次、不出现 HTTP 回退；再实现 `SSLContext` 与 `TCPSite(ssl_context=...)`
- [ ] 1.3 Host/Origin 信任栅栏（seam ⑥ + 单元）：先写判据——陌生 Origin 403、trusted-host 的 Host+Origin 放行、authority 不匹配 403、`Origin: null` 一律 403、`Sec-Fetch-Site: cross-site` 403、陌生 Host 403、缺 Host 400、`/health` 也受 Host/Origin 约束、CORS 不回显通配、绑定字面量不限端口、`localhost`/IPv4-mapped loopback 放行、`%`/zero-padded 端口/未加括号 IPv6 的 trusted-host 启动拒绝；再实现中间件与 authority 归一化
- [ ] 1.4 token 轮换（seam ⑥）：先写判据——双 token 都可认证、相同双 token 启动失败、token 不进响应/日志；再实现 previous token 读取与常量时间比较
- [ ] 1.5 请求体上限（seam ⑥）：先写判据——1 MiB + 1 字节返回 413 且 body 是宿主错误信封、不建日志；再实现 `client_max_size` 与 413 映射
- [ ] 1.6 SSE 连接上限（seam ⑥）：先写判据——同会话第 5 条连接 429 `TOO_MANY_STREAMS`、全局第 9 条 429（3 个会话各 3 条即可触发）、已有关闭后名额释放；再实现计数器
- [ ] 1.7 慢读者（seam ⑥ + 单元）：先写判据——队列积压超过 1024 时该连接收到 `stream/end(reason: slow_consumer)` 并断开、日志继续、另一订阅者不受影响；再实现队列上限与断开
- [ ] 1.8 速率限制（seam ⑥ + 单元）：先写判据——变更类第 121 次 429 + `Retry-After`、鉴权失败第 11 次 429、不同 peer 不互相影响；再实现令牌桶（上限可注入以便测试）
- [ ] 1.9 远程可达门槛（seam ⑥；**前置：`m15b-write-deny` 已合入**）：先写判据——非 loopback 或带 `--trusted-host` 但无 `--os-write-deny` 退出 2、探针失败退出 2、同条件给 `--allow-danger-full-access` 退出 2；再实现启动门槛
- [ ] 1.12 远程固定工作区（seam ⑥）：先写判据——远程可达 + `--workspace X` 时，`POST /sessions` 传别的 workspace 返回 400、不传则用 X、纯 loopback 保持 H1 行为；再实现
- [ ] 1.10 写 ADR（TLS/反代、header-only、不信任转发头、token 轮换、远程门槛含反代与 danger 禁用、Origin null 一律拒绝、远程工作区固定）并更新 `docs/reference/host-security-threat-model.md` 的触发条件状态
- [ ] 1.11 apply 前填好 `openspec/changes/host-single-user-remote/verification-contract.md` 的日期、行为与判据（§0.3）

## 2. 收尾

- [ ] 2.1 真实端点验收：用自签证书起 `host`，`curl -k` 走 HTTPS 完成开会话/发消息/读事件；再用真实模型（`qwen/qwen4-35b-a3b`）经 HTTPS 跑一轮含审批的会话；记录到 `docs/verification/host-single-user-remote-real-endpoint.md`
- [ ] 2.2 UAT 验收（独立代理跑与独立判决，非实现者；**本件是权限与安全面，先问人「代跑还是人跑」**；场次手册 `docs/verification/host-single-user-remote-uat.md`）
- [ ] 2.3 变异测试一轮（记录 `docs/verification/host-single-user-remote-mutation.md`；至少覆盖：Host 栅栏、Origin authority 比较、`Origin: null` 分支、双 token、413/429 阈值、慢读者断开）
- [ ] 2.4 Learning Gate（`docs/lessons.md` 收件箱或 `NO-PROMOTION`）
