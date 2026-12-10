# Tasks

全部判据落 **seam ⑥（CLI 黑盒，subprocess 跑真实命令）**；不新增缝。每个奇数任务是「先写红」，偶数任务是「实现到绿」，一次一个切片。

## 1. 实现

- [x] 1.1 判据：坏启动全形状各断言退出码 `2` + stderr detail + 端口未监听 + 无日志文件——缺/短 `MINIHNS_WEB_TOKEN`、`_PREVIOUS` 短或与当前相同、缺/短服务令牌 `MINIHNS_HOST_TOKEN`、`--upstream` 缺失/无 scheme/带路径、`--port` 越界、通配 `--host`、非字面量 `--host`、非 loopback 无 TLS、`--tls-cert`/`--tls-key` 未成对、TLS 材料加载失败、坏 `--static-dir`、坏 `--trusted-host`、bind 失败（端口被占）（seam ⑥）
- [x] 1.2 实现 `cli/web.py` 参数表、双令牌读取与 bind 前启动校验，到 1.1 全绿（seam ⑥）
- [x] 1.3 判据：好启动后 `/api/health` 返回 `200`，正文与直连 host `/health` 逐字节相同（seam ⑥）
- [x] 1.4 实现最小反代（httpx 流式 + 剥 `/api` 前缀），到 1.3 绿（seam ⑥）
- [x] 1.5 判据：记录型上游断言收到的 `Host` == 上游 authority、`Authorization` == 服务令牌，`Origin`/`Sec-Fetch-Site`/`X-Forwarded-*` 全不存在，且用户令牌字符串不出现在上游任何请求中（seam ⑥，**安全所依赖的事实**）
- [x] 1.6 实现上游头改写与剥离，到 1.5 绿（seam ⑥）
- [x] 1.7 判据：缺 `Host` → 400；`cross-site` / `Origin: null` / 异 authority → 403 且上游零请求；带允许 Origin 的 `OPTIONS` → 204 + 允许 `Authorization`/`Content-Type`、无通配（seam ⑥）
- [x] 1.8 实现来源栅栏与 CORS（复用 `cli/host_trust.py`），到 1.7 绿（seam ⑥）
- [x] 1.9 判据：缺/错用户 Bearer → 401 且上游零请求；无 Bearer 打 `/api/does-not-exist` → 401（鉴权先于路由）；鉴权失败第 11 次 → 429（seam ⑥）
- [x] 1.10 实现用户鉴权（常数时间比较、双令牌轮换）与鉴权失败 `SlidingWindow`，到 1.9 绿（seam ⑥）
- [x] 1.11 判据：变更类第 121 次 → 429 带 `Retry-After`；`1 MiB` 通过而 `1 MiB + 1` → 413 且上游零请求；`/api/%2e%2e/sessions` → 400 且上游零请求（seam ⑥）
- [x] 1.12 实现变更类限流、1 MiB 体量上限与路径穿越拒绝，到 1.11 绿（seam ⑥）
- [x] 1.13 判据：启用 `--static-dir` 后静态免 Bearer 且 `nosniff`/`no-store`/白名单 MIME 正确、`cross-site` 仍 403、符号链接与 `..%2f` 逃逸 404、非 GET/HEAD 405 带 `Allow`；未启用时静态路径 404（seam ⑥）
- [x] 1.14 实现静态托管（resolve 后根内判定），到 1.13 绿（seam ⑥）
- [x] 1.15 判据：**独立硬编码**端点清单的表驱动一致性——经控制面与直连 host 比对 `(status, body, 选定响应头)`，覆盖 `/health`、`/sessions` CRUD、`messages`、`commands`、`cancel`、`resume`、`approvals`、`questions`、`projections`、`artifacts`、`/commands` 与 OPTIONS/HEAD/405/404 例外（seam ⑥）
- [x] 1.16 补齐透传差异（状态码、错误信封、`Allow`/`Retry-After`/CSP/`nosniff`/`no-store`、hop-by-hop 剥离），到 1.15 全绿（seam ⑥）
- [x] 1.17 判据：SSE 帧序列经控制面与直连逐字节相同；**因果序主判据**——上游写第一帧后停 `300 ms` 再写第二帧，断言 `t_recv1 < t_send2`（缓冲实现下必须红）；辅助上界 `t_cp - t_direct <= max(50 ms, 0.5 × t_direct)`，取点为「发出订阅请求 → 第一个 SSE 字节」；`: keepalive` 原样可见且不进游标；客户端断连后上游活跃流 5 s 内回落；SSE 无 `Content-Length`、无读超时（seam ⑥）
- [x] 1.18 实现 SSE 流式反代与断连取消上游，到 1.17 绿（seam ⑥）
- [x] 1.19 判据：上游未监听 → `502 UPSTREAM_UNAVAILABLE` JSON 信封；上游 `404 SESSION_NOT_FOUND` 与 `429 SESSION_BUSY` 原样透传不被 502 覆盖（seam ⑥）
- [x] 1.20 实现上游不可达与读超时到 502 的映射，到 1.19 绿（seam ⑥）
- [x] 1.21 判据：用户令牌直连 host `/sessions` → 401、服务令牌 → 200；重启控制面后 `/api/sessions` 的 `status`/`last_seq` 不变；既有 `host-protocol`/`host-api` 判据全绿、`protocol == 1`、`capabilities` 键集合不变（seam ⑥）
- [x] 1.22 文档：`docs/host-remote-deployment.md` 增「控制面 + 数据面」形态（双令牌、host 只绑 loopback 不传 `--static-dir`、**按反代 peer 共享配额 ≠ host 改全局计数**、per-client 计量在控制面、SSE 反代必须 `proxy_buffering off`）；`--help` 与 CLI 规格同步（seam ⑥ 判 help 形状）
- [x] 1.23 判据（回归，无需实现）：**只起 host、不起控制面**，用 curl 断言 `/health` 200 且 `protocol=1`、带 `MINIHNS_HOST_TOKEN` 的 `/sessions` 与 `/commands` 200、无 token 401、`--static-dir` 的 `/` 200 带 `nosniff`/`no-store`、`OPTIONS` 204、直连 `/events` 帧与经控制面逐字节相同。本条变红即说明误改了 host（seam ⑥）

## 2. 收尾

- [x] 2.1 真实端点验收（经控制面跑真实模型会话：审批 → 工具落盘；记录 `docs/verification/web-control-plane-skeleton-real-endpoint.md`）
- [x] 2.2 UAT 验收（独立代理跑与独立判决，非实现者；需人的场次先问人；场次手册 `docs/verification/web-control-plane-skeleton-uat.md`）
- [x] 2.3 变异测试一轮（记录 `docs/verification/web-control-plane-skeleton-mutation.md`；种子取验证契约 12 条坏法）
- [x] 2.4 Learning Gate
