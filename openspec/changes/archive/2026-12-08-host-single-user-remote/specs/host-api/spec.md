# Spec Delta: host-api

## MODIFIED Requirements

### Requirement: 鉴权是 Bearer token

除 `GET /health` 与合法的 CORS 预检（`OPTIONS` 且带 `Access-Control-Request-Method`）外，所有端点 SHALL 要求 `Authorization: Bearer <token>`；当前 token 从 `MINIHNS_HOST_TOKEN` 读，可选的前一 token 从 `MINIHNS_HOST_TOKEN_PREVIOUS` 读，两者都至少 32 字符；任一缺失长度要求或两者相等 SHALL 让启动以退出码 2 结束且不建日志。两个 token 在轮换窗口内都 SHALL 被接受，比较 MUST 使用常量时间。token MUST NOT 进日志、错误 detail、`session/start` 或 URL；缺 token 或 token 不符 SHALL 返回 `401` 且不写会话记录。

#### Scenario: 无 token 被拒

- **WHEN** 不带 Authorization 请求 `GET /sessions`
- **THEN** 返回 401，`error.code` 为 `UNAUTHORIZED`，没有新日志

#### Scenario: health 免鉴权

- **WHEN** 不带 token 请求 `GET /health`
- **THEN** 返回 200 与 `{protocol: 1, sessions: <n>, features: ["delta"]}`，不因缺少 token 被拒

#### Scenario: 轮换窗口内旧 token 仍可用

- **WHEN** 启动时同时设置 current 与 previous，分别用两者请求 `GET /sessions`
- **THEN** 两次都返回 200

#### Scenario: 相同的双 token 是启动错误

- **WHEN** `MINIHNS_HOST_TOKEN` 与 `MINIHNS_HOST_TOKEN_PREVIOUS` 取相同值
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，不建日志

### Requirement: 来源与绑定

`host` SHALL 默认只绑 `127.0.0.1`；`--host` 只接受 loopback 或本机具体接口地址字面量，通配地址（`0.0.0.0`、`::`、`::ffff:0.0.0.0` 等 IPv4-mapped 形式）SHALL 在启动期以退出码 2 拒绝。每个请求的 `Host` SHALL 被校验为 loopback、监听器绑定地址字面量或 `--trusted-host` 点名的 authority 之一，否则返回 `403`；`Host` 缺失返回 `400`。绑定地址字面量匹配时不限端口；`localhost` 按 loopback 处理；IPv4-mapped 的 loopback（如 `::ffff:127.0.0.1`）按 loopback 处理。trusted-host 条目 SHALL 在解析后再序列化回原字符串时保持一致（大小写除外）；解析后改变写法（zero-padded 端口、percent-encoding、未加方括号的 IPv6 等）的条目 SHALL 视为非法并在启动期拒绝。请求带 `Origin` 时，其 authority MUST 与 `Host` 相同（默认端口按 Origin 的 scheme 归一化），否则 `403`；`Origin: null` SHALL 一律拒绝（不设 loopback 例外；完全没有 `Origin` 的 curl/fetch 仍放行）。`Sec-Fetch-Site: cross-site` SHALL 被拒绝，且该判定优先于任何 Origin 例外（本规格已无例外）。CORS 只 SHALL 回显同一个允许来源，MUST NOT 回显通配。带 `Origin` 的 `OPTIONS` 预检 SHALL 走同一套 Host/Origin 判定，放行时允许 `Authorization` 与 `Content-Type`。

#### Scenario: 陌生 Origin 被拒

- **WHEN** 带 `Origin: https://example.com` 与正确 token 请求 `POST /sessions`
- **THEN** 返回 403，不创建日志

#### Scenario: 陌生 Host 被拒

- **WHEN** 以 loopback 启动，请求带 `Host: evil.example`（不在 trusted-host 里）与正确 token
- **THEN** 返回 403，不写会话记录

#### Scenario: 缺 Host 是 400

- **WHEN** 请求不带 `Host`
- **THEN** 返回 400 与 `INVALID_ARGUMENT`

#### Scenario: trusted-host 放行反代来源

- **WHEN** 以 `--trusted-host app.example` 启动，请求带 `Host: app.example` 与 `Origin: https://app.example`
- **THEN** 信任栅栏放行，请求继续进入鉴权

#### Scenario: 跨站请求被拒

- **WHEN** 请求带 `Sec-Fetch-Site: cross-site` 与正确 token
- **THEN** 返回 403，不写会话记录

#### Scenario: null 来源一律拒绝

- **WHEN** 无论 loopback 还是远程模式，请求带 `Origin: null`
- **THEN** 返回 403

#### Scenario: 同源预检放行

- **WHEN** 同源页面发 `OPTIONS /sessions`，带 `Access-Control-Request-Headers: authorization,content-type`
- **THEN** 返回 2xx，允许头里含 `Authorization` 与 `Content-Type`，且没有通配来源

### Requirement: 错误是 JSON 信封

宿主的错误响应 SHALL 是 `{"error": {"code": "...", "detail": "..."}}`，HTTP 状态与 `code` 固定对应：`INVALID_ARGUMENT` 400、`UNAUTHORIZED` 401、`FORBIDDEN` 403、`SESSION_NOT_FOUND` 404、`SESSION_BUSY` 409、`PAYLOAD_TOO_LARGE` 413、`TOO_MANY_SESSIONS` 429、`TOO_MANY_STREAMS` 429、`RATE_LIMITED` 429、`INTERNAL` 500；`detail` MUST NOT 含密钥、Authorization 或完整日志行。

#### Scenario: 未知会话是 404

- **WHEN** 请求一个不存在的 32 位 id
- **THEN** 返回 404 与 `SESSION_NOT_FOUND`，stderr 没有 traceback

#### Scenario: 超限体量是 413

- **WHEN** 请求体超过上限
- **THEN** 返回 413 与 `PAYLOAD_TOO_LARGE`，不解析请求体、不写会话记录

### Requirement: Host 主动终止发 stream/end

Host 在主动终止事件流时（日志读不动等持久化错误、会话删除/结束、慢读者被断开等）SHALL 先发一个 ephemeral `stream/end` 帧：

```json
{ "reason": "error" | "session_ended" | "slow_consumer", "code": "<可选>" }
```

`reason=error` 时 `code` 必填；`session_ended` 与 `slow_consumer` 不带 `code`。`stream/end` MUST NOT 带 `id`、MUST NOT 落日志、MUST NOT 参与游标。

#### Scenario: 业务错误终止

- **WHEN** Host 读日志失败并决定终止流
- **THEN** 先发 `stream/end`（reason=error，code=LOG_UNREADABLE），再关闭响应

#### Scenario: 会话结束终止

- **WHEN** 会话被删除而事件流还开着
- **THEN** 先发 `stream/end`（reason=session_ended），再关闭响应

#### Scenario: 慢读者终止

- **WHEN** 订阅者队列积压超过上限
- **THEN** 先发 `stream/end`（reason=slow_consumer），再关闭该响应；其它订阅者与日志不受影响

#### Scenario: stream/end 不落日志与游标

- **WHEN** 客户端收到 `stream/end` 后重连（带或不带 `Last-Event-ID`）
- **THEN** 日志里没有 `stream/end` 记录；重放出来的 durable 帧序列不含它

## ADDED Requirements

### Requirement: 远程绑定必须 TLS，且启动不回退明文

当 `--host` 不是 loopback 时，`host` SHALL 要求同时给出 `--tls-cert` 与 `--tls-key`；缺任一项 SHALL 以退出码 2 结束且不建日志。证书链与不带口令的私钥 SHALL 在 bind 之前读一次；文件缺失、为空、PEM 非法或二者不配对 SHALL 让启动失败，MUST NOT 回退到 HTTP。监听器提供 TLS 时，启动行与 `/health` 之外的可观察输出 SHALL 使用 `https` scheme；启动行 MUST NOT 打印 token。

#### Scenario: 非 loopback 明文被拒

- **WHEN** 以 `--host 192.168.1.10 --os-write-deny` 启动且不给 TLS 材料（写拒绝后端可用，排除写拒绝门槛的干扰）
- **THEN** 退出码为 2，stderr 含 `INVALID_ARGUMENT`，不建日志

#### Scenario: 坏证书不回退

- **WHEN** 给出不存在的证书路径或与私钥不配对的证书
- **THEN** 启动失败，退出码为 2，端口没有被绑定

#### Scenario: 反代部署保持 loopback 明文

- **WHEN** 以 `--host 127.0.0.1 --trusted-host app.example --os-write-deny` 启动
- **THEN** 监听器可用 HTTP（TLS 由反代终止），trusted-host 的 Host/Origin 请求被放行，写拒绝门槛也已被满足

### Requirement: 请求体、SSE 连接与速率上限

`host` SHALL 对请求体、事件流连接与请求速率设上限：请求体超过 `1 MiB` SHALL 返回 `413 PAYLOAD_TOO_LARGE`；活跃 SSE 连接全局超过 `8` 或单会话超过 `4` SHALL 返回 `429 TOO_MANY_STREAMS`；同一客户端 IP 的变更类请求超过 `120` 次/分 SHALL 返回 `429 RATE_LIMITED` 与 `Retry-After`，鉴权失败超过 `10` 次/分 SHALL 同样返回 `429`。上限 MUST NOT 依赖 `X-Forwarded-For` 或其它转发头；它们按连接的 peer 地址计。

#### Scenario: 超量请求体

- **WHEN** `POST /sessions` 的请求体超过 1 MiB
- **THEN** 返回 413 与 `PAYLOAD_TOO_LARGE`

#### Scenario: SSE 连接上限

- **WHEN** 同一会话已有 4 条活跃 `/events` 连接，再开第 5 条
- **THEN** 返回 429，`error.code` 为 `TOO_MANY_STREAMS`，已有连接不受影响

#### Scenario: 速率限制带 Retry-After

- **WHEN** 同一客户端 IP 在一分钟内发第 121 条变更类请求
- **THEN** 返回 429、`error.code` 为 `RATE_LIMITED`，响应带 `Retry-After`

### Requirement: 慢读者不反压 durable 序列

事件流订阅者的待发队列 SHALL 有上限（`1024` 条）。队列超过上限时，系统 SHALL 断开该订阅者并先发一个 ephemeral `stream/end`（`reason` 为 `slow_consumer`，不带 `code`）；该帧 MUST NOT 落日志；该断开 MUST NOT 阻塞日志追加、MUST NOT 影响其它订阅者、MUST NOT 让会话进入错误状态。

#### Scenario: 慢读者被断开而日志继续

- **WHEN** 一个 SSE 订阅者停止读取，积压超过 1024 条事件
- **THEN** 该连接收到 `stream/end(reason: slow_consumer)` 并断开；日志继续追加；另一个正常订阅者仍能收到后续帧

### Requirement: 远程会话工作区由启动期固定

当远程可达时，`host` SHALL 在启动期固定一个工作区根（`--workspace PATH`，缺省为启动目录），并把它用于所有会话；`POST /sessions` 携带与该根不同的 `workspace` SHALL 返回 `400 INVALID_ARGUMENT`。该根就是 OS 写拒绝的可写根，MUST NOT 被请求参数、模型或其它客户端输入扩大。loopback-only 模式 MUST 保持 H1 的每会话 `workspace` 行为不变。

#### Scenario: 远程会话不能换工作区

- **WHEN** 以 `--workspace /srv/project` 与远程可达方式启动，`POST /sessions` 传 `workspace: "/"`
- **THEN** 返回 400 `INVALID_ARGUMENT`，不建会话、不建日志

#### Scenario: 远程会话用固定根

- **WHEN** 以 `--workspace /srv/project` 与远程可达方式启动，`POST /sessions` 不传 `workspace`
- **THEN** 会话的 `settings.workspace` 是 `/srv/project`，`bash` 的可写根也是它

#### Scenario: loopback 保持原行为

- **WHEN** 纯 loopback 启动，`POST /sessions` 传一个自定义 `workspace`
- **THEN** 行为与 H1 一致，不因本要求被拒

### Requirement: 远程可达时必须启用 OS 写拒绝

当 `--host` 不是 loopback **或**给出了至少一个 `--trusted-host`（即服务可被非本机客户端经反代访问）时，`host` SHALL 要求 `--os-write-deny` 生效且写拒绝后端探针通过；未开启或探针失败 SHALL 以退出码 2 结束且不建日志。同一条件下 `--allow-danger-full-access` SHALL 被拒绝（退出码 2），因为该档位会绕过 OS 写拒绝。该要求 MUST NOT 提供绕过开关。

#### Scenario: 远程无写拒绝拒绝启动

- **WHEN** 以非 loopback 地址与 TLS 材料启动，但没有 `--os-write-deny`
- **THEN** 退出码为 2，stderr 说明远程绑定需要 OS 写拒绝，不建日志

#### Scenario: 反代可达也算远程

- **WHEN** 以 `--host 127.0.0.1 --trusted-host app.example` 启动，但没有 `--os-write-deny`
- **THEN** 退出码为 2，不建日志（反代形态不因监听器是 loopback 而跳过写拒绝）

#### Scenario: 远程禁止最高档位

- **WHEN** 以非 loopback 或带 trusted-host 的方式启动，并给出 `--allow-danger-full-access`
- **THEN** 退出码为 2，stderr 说明远程可达时不允许最高档位

#### Scenario: 写拒绝后端不可用拒绝启动

- **WHEN** 远程可达 + `--os-write-deny`，但写拒绝探针失败
- **THEN** 退出码为 2，stderr 含 `SANDBOX_UNAVAILABLE`，不建日志
