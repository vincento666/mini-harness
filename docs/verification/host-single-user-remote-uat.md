# UAT：host-single-user-remote

**状态**：骨架（propose 阶段）。实现完成后再填「执行记录」与「判决」。本件触碰权限与安全面，按 ADR-0050 先问人：**继续由独立代理代跑，还是人来跑**；人未确认前不得把任何场次记为通过。

**环境**：macOS；自签证书由 `openssl` 临时生成（不进仓库）。真实浏览器场次可用 `curl` 等价替代，但 S4 若判「浏览器边界」，至少要有一场真实浏览器（桌面 Chrome/Safari）打开 HTTPS 页面并观察到请求被放行/拒绝。

## 场次

### S1 loopback 回归

- 操作：默认 `--host 127.0.0.1` 启动，无 TLS；按 H1 的方式开会话、发消息、读事件。
- 观察：与改动前逐点一致；`/health` 可用；陌生 Origin 仍被拒。

### S2 绑定与明文拒绝

- 操作：分别用 `--host 0.0.0.0`、`--host ::`、`--host ::ffff:0.0.0.0`、`--host <本机非 loopback IP>`（不给 TLS）启动；再试一个带非法字符的 `--trusted-host`。
- 观察：都以退出码 2 结束；stderr 说明原因；没有会话日志；端口未被监听。

### S3 监听器 TLS

- 操作：自签证书 + 非 loopback（或 loopback + TLS）启动；`curl -k` 请求 `/health`、`POST /sessions`、`GET /events`。
- 观察：HTTPS 可用；无 token 401；错误 token 401；正确 token 201/200；HTTP 明文请求不能得到服务；坏证书启动失败且不回退。

### S4 Host/Origin 信任栅栏

- 操作：`--host 127.0.0.1 --trusted-host app.example --os-write-deny` 启动；用 curl 分别发：
  1. `Host: app.example` + `Origin: https://app.example`；
  2. `Host: app.example` + `Origin: https://evil.example`；
  3. `Origin: null`；
  4. `Sec-Fetch-Site: cross-site`；
  5. `Host: evil.example`（不在 trusted-host）；
  6. 不带 `Host`；
  7. 对 `/health` 带陌生 `Origin`；
  8. 同源 `OPTIONS /sessions` 预检。
- 观察：1 放行到鉴权；2/3/4/5/7 均为 403；6 为 400；8 返回 2xx 且允许头含 `Authorization`/`Content-Type`；响应 CORS 只回显 `https://app.example`，没有 `*`；启动行不打印 token。
- 补一场：纯 loopback（无 trusted-host）带 `Origin: null` 请求也应 403；不带 `Origin` 的 curl 请求放行。

### S5 资源上限

- 操作：发一个 1 MiB + 1 字节的 `POST /sessions`；对同一会话开第 5 条 `/events`；开 3 个会话各 3 条 `/events` 触发全局第 9 条；一分钟内对同一会话发 121 条 `POST /sessions/{id}/cancel`；再用错误 token 连发 11 次。
- 观察：413 `PAYLOAD_TOO_LARGE`（宿主信封）；同会话第 5 条与全局第 9 条都是 429 `TOO_MANY_STREAMS`；第 121 条 429 `RATE_LIMITED` 且带 `Retry-After`；第 11 次错误 token 也是 429。

### S6 慢读者

- 操作：用 mock Provider 的脚本会话产生 1100 条 durable 事件（不调真模型）；开一条 `/events` 后停止读取，等积压超过 1024 条。
- 观察：该连接收到 `stream/end(reason: slow_consumer)` 并断开；日志继续；另一条正常订阅者仍收到后续帧。

### S7 token 轮换

- 操作：以 current=A、previous=B 启动；分别用 A、B 请求；然后只设 current=A 重启，再用 B 请求；另起一次让 current=previous，观察启动。
- 观察：第一阶段两者都 200；第二阶段 B 变 401、A 仍 200；相等的双 token 启动退出 2。

### S8 远程可达门槛

- 操作：分别试（a）非 loopback + TLS 但不开 `--os-write-deny`；（b）loopback + `--trusted-host` 但不开 `--os-write-deny`；（c）非 loopback + TLS + `--os-write-deny` + `--allow-danger-full-access`；（d）开后端后的正常远程启动。
- 观察：a/b/c 都退出 2、不建日志；d 能启动，且一次工作区外写被 OS 拒。

### S9 日志无密钥

- 操作：跑完 S3–S7 后 grep 宿主日志与 `session/start`。
- 观察：没有 token、`Authorization`、证书私钥内容。

### S10 远程固定工作区

- 操作：远程可达方式 + `--workspace /srv/project` 启动；`POST /sessions` 分别不传 workspace、传 `/srv/project`、传 `/`。
- 观察：前两者成功且 `settings.workspace` 为 `/srv/project`；传 `/` 返回 400 `INVALID_ARGUMENT`，不建日志；`bash` 的可写根是 `/srv/project`。

## 观察表

| 场次 | 预期 | 实际 | 判决 | 备注 |
|---|---|---|---|---|
| S1 | loopback 回归 | | | |
| S2 | 通配/明文拒绝 | | | |
| S3 | TLS 可用 | | | |
| S4 | 信任栅栏 | | | |
| S5 | 资源上限 | | | |
| S6 | 慢读者断开 | | | |
| S7 | token 轮换 | | | |
| S8 | 远程可达门槛 | | | |
| S9 | 日志无密钥 | | | |
| S10 | 远程固定工作区 | | | |
