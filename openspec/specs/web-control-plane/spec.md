# web-control-plane Specification

## Purpose
TBD - created by archiving change web-control-plane-skeleton. Update Purpose after archive.
## Requirements
### Requirement: 控制面入口与启动校验

`minihns web` SHALL 是独立的常驻控制面入口（FastAPI + uvicorn），与 `host` 分开：它 MUST NOT 创建会话、MUST NOT 拉起 host 子进程、MUST NOT 写会话日志。参数 SHALL 为 `--host`（缺省 `127.0.0.1`）、`--port`（缺省 `19420`）、`--upstream`（必填）、`--static-dir`（可选）、`--tls-cert` / `--tls-key`、`--trusted-host`（可重复）。

启动校验 SHALL 全部在 bind 之前完成，任一失败 SHALL 以退出码 `2` 退出且 MUST NOT 建日志、MUST NOT 占端口：`--port` 非 `1..65535` 整数；`--host` 是通配地址或非字面量；`--upstream` 缺失、非 `http`/`https` scheme、无 host 或带路径/查询/片段；`MINIHNS_WEB_TOKEN` 未设置或短于 `32` 字符；`MINIHNS_WEB_TOKEN_PREVIOUS` 短于 `32` 或与当前相同；`MINIHNS_HOST_TOKEN`（服务令牌）未设置或短于 `32`；`--tls-cert` 与 `--tls-key` 未成对；非 loopback 绑定未给 TLS（MUST NOT 回退明文）；TLS 材料加载失败；`--trusted-host` 条目非法；`--static-dir` 不含 `index.html` 或存在符号链接逃逸。绑定失败 SHALL 退出码 `2`。

#### Scenario: 缺用户令牌不占端口

- **WHEN** 不设 `MINIHNS_WEB_TOKEN` 就跑 `minihns web --upstream http://127.0.0.1:19410`
- **THEN** 退出码 `2`，stderr 是面向人的 detail，端口未被监听，未创建任何日志文件

#### Scenario: 通配地址与非 loopback 无 TLS 被拒

- **WHEN** 分别用 `--host 0.0.0.0` 与 `--host 192.168.1.5`（不给 TLS）启动
- **THEN** 两次都退出码 `2`，且都不进入 bind

#### Scenario: 上游地址形状非法被拒

- **WHEN** `--upstream` 取 `127.0.0.1:19410`（无 scheme）或 `http://127.0.0.1:19410/sessions`（带路径）
- **THEN** 两次都退出码 `2`，detail 指出 `--upstream` 只接受 `scheme://host[:port]`

### Requirement: 浏览器面职责在控制面终结

控制面 SHALL 承担原属 host 的浏览器面判定，判定顺序 SHALL 是：`Host` 头存在性 → 来源栅栏 → 变更类限流 → `OPTIONS` → 鉴权 → 路由。`Host` 缺失 SHALL `400`——HTTP/1.1 缺 `Host` 会在服务器层（h11/uvicorn）被直接拒绝，正文是纯文本而非 JSON 信封；应用层能看到的缺 `Host` 请求 SHALL `400 INVALID_ARGUMENT` 信封。`Host` 不是 loopback、绑定地址字面量或 `--trusted-host` 点名的 authority SHALL `403 FORBIDDEN`；`Sec-Fetch-Site: cross-site` SHALL `403` 且优先于任何 Origin 例外；`Origin` 的 authority 与 `Host` 不同 SHALL `403`；`Origin: null` SHALL 一律拒绝。CORS SHALL 只回显同一个被允许的 origin，MUST NOT 回显通配。带 `Origin` 的 `OPTIONS` SHALL 走同一套来源判定，放行时 `204` 且允许 `Authorization` 与 `Content-Type`；`OPTIONS` MUST NOT 要求 Bearer、MUST NOT 进路由。

同一客户端 IP 的变更类请求超过 `120` 次/分 SHALL `429 RATE_LIMITED` 带 `Retry-After`；鉴权失败超过 `10` 次/分 SHALL 同样 `429`。上限 MUST NOT 依赖 `X-Forwarded-For` 或其它转发头，SHALL 按连接的 peer 地址计——**此处 peer 指真实浏览器客户端**（控制面直接接受浏览器连接）；host 侧同一条规则里的 peer 则是控制面地址，两者计量键不同，MUST NOT 混用。请求体超过 `1 MiB` SHALL `413 PAYLOAD_TOO_LARGE`。

#### Scenario: 跨站来源被控制面拒绝且上游零请求

- **WHEN** 带合法用户 Bearer、`Sec-Fetch-Site: cross-site` 请求 `/api/sessions`
- **THEN** 返回 `403 FORBIDDEN` 信封，且上游 host 未收到任何请求

#### Scenario: null 来源一律拒绝

- **WHEN** 带 `Origin: null` 与合法 Bearer 请求 `/api/health`
- **THEN** 返回 `403`，不因 loopback 而放行

#### Scenario: 预检不要令牌

- **WHEN** 不带 `Authorization`、带被允许的 `Origin` 发 `OPTIONS /api/sessions`
- **THEN** 返回 `204`，允许头含 `Authorization` 与 `Content-Type`，无通配来源

#### Scenario: 体量上限边界

- **WHEN** 向 `/api/sessions/{id}/messages` 发正好 `1 MiB` 与 `1 MiB + 1` 字节的请求体
- **THEN** 前者被转发到上游（由上游决定结果），后者由控制面返回 `413 PAYLOAD_TOO_LARGE` 且上游零请求

### Requirement: 用户鉴权与静态豁免

`/api/*` 的每个非 `OPTIONS` 请求 SHALL 要求 `Authorization: Bearer <token>`，token SHALL 以常数时间比较匹配 `MINIHNS_WEB_TOKEN` 或 `MINIHNS_WEB_TOKEN_PREVIOUS` 之一，否则 `401 UNAUTHORIZED`。鉴权 SHALL 先于路由：无合法 Bearer 的 `/api/*` 请求 SHALL `401`，与上游是否存在该路径无关。

启用 `--static-dir` 时，`GET|HEAD /`、`/index.html`、`/assets/{path}`（含嵌套）、`/favicon.svg`、`/manifest.webmanifest` SHALL 免 Bearer，但 SHALL 仍过来源栅栏。静态路径 SHALL 先 resolve 再要求落在 resolve 后的静态根内，符号链接逃逸同样拒绝；`Content-Type` SHALL 来自与 `host-api` 静态节相同的扩展名白名单，所有静态响应 SHALL 带 `X-Content-Type-Options: nosniff`，`index.html` SHALL 带 `Cache-Control: no-store`。未启用 `--static-dir` 时这些路径 SHALL `404`。静态请求 MUST NOT 进变更类限流、MUST NOT 消耗鉴权失败配额、MUST NOT 触达上游。

#### Scenario: 错令牌不打上游

- **WHEN** 用错误 Bearer 请求 `/api/sessions`
- **THEN** 返回 `401 UNAUTHORIZED` 信封，上游 host 的请求计数不增加

#### Scenario: 静态免令牌但栅栏仍在

- **WHEN** 启用 `--static-dir` 后不带 `Authorization` 取 `/index.html`，再用 `Sec-Fetch-Site: cross-site` 取同一路径
- **THEN** 前者 `200` 且带 `no-store` 与 `nosniff`，后者 `403`

#### Scenario: 鉴权先于路由

- **WHEN** 不带 Bearer 请求 `/api/does-not-exist`
- **THEN** 返回 `401`（不是 `404`）

### Requirement: 上游请求改写

反代 `/api/<rest>` SHALL 把路径剥成 `/<rest>` 后发往 `--upstream`，保留方法、查询串与请求体。发往上游的请求 SHALL 满足：`Authorization` 被替换为 `Bearer <MINIHNS_HOST_TOKEN>`；`Host` 被重写为上游 authority；`Origin`、`Sec-Fetch-Site`、`X-Forwarded-For`、`X-Forwarded-Proto`、`X-Forwarded-Host` MUST NOT 出现；`Content-Type`、`Accept`、`Last-Event-ID` SHALL 原样转发。用户令牌 MUST NOT 以任何形式（含查询串、自定义头、请求体）出现在上游请求中。

`/api` 前缀剥离后 SHALL 拒绝路径穿越：原始路径含 `..` 段（含 `%2e%2e` 等等价编码）SHALL `400 INVALID_ARGUMENT` 且不打上游。`/api` 与 `/api/` 本身 SHALL 是 `404`（上游根路径不是可反代面）。

#### Scenario: 上游只看到服务端语义

- **WHEN** 浏览器带 `Origin: http://127.0.0.1:19420`、`Sec-Fetch-Site: same-origin`、用户 Bearer 请求 `/api/sessions`
- **THEN** 上游收到的 `Host` 是 `127.0.0.1:19410`、`Authorization` 是服务令牌，且不含 `Origin` / `Sec-Fetch-Site` / 任何 `X-Forwarded-*`

#### Scenario: 编码穿越被拒

- **WHEN** 请求 `/api/%2e%2e/sessions`
- **THEN** 返回 `400 INVALID_ARGUMENT`，上游零请求

#### Scenario: 游标头透传

- **WHEN** 带 `Last-Event-ID: 7` 订阅 `/api/sessions/{id}/events`
- **THEN** 上游收到同一个 `Last-Event-ID: 7`，回放从 `seq > 7` 起

### Requirement: 响应透传

控制面 SHALL 把上游响应的状态码与正文**逐字节**回传，MUST NOT 改写状态码、错误码、JSON 信封字段或帧内容。上游的 `Content-Type`、`Cache-Control`、`X-Content-Type-Options`、`Content-Security-Policy`、`Allow`、`Retry-After` SHALL 原样回传；hop-by-hop 头（`Connection`、`Keep-Alive`、`Transfer-Encoding`、`Content-Length` 在流式响应上）MUST NOT 透传。CORS 头 SHALL 由控制面按自己的来源判定添加，MUST NOT 转发上游的 CORS 头。

#### Scenario: 上游限流原样呈现

- **WHEN** 上游对 `/api/sessions/{id}/messages` 返回 `429 SESSION_BUSY`
- **THEN** 控制面回 `429`，正文与上游逐字节相同，MUST NOT 变成 `502`

#### Scenario: 工件响应头不丢

- **WHEN** 经 `/api/sessions/{id}/artifacts/a.md` 取一个 Markdown 工件
- **THEN** `Content-Type` 是 `text/plain; charset=utf-8`，`nosniff`、CSP sandbox、`no-store` 都在，正文与直连相同

#### Scenario: 错方法保留 Allow

- **WHEN** 带合法 Bearer 对 `/api/sessions/{id}/artifacts/a.md` 发 `POST`
- **THEN** 返回上游的 `405`、空正文与 `Allow: GET, HEAD`

### Requirement: SSE 流式反代

`/api/sessions/{id}/events` 与 `/api/sessions/{id}/history/events` SHALL 以流式反代：上游每产生一个可读块 SHALL 立即写向客户端，MUST NOT 等待整段响应、MUST NOT 缓冲到阈值再发、MUST NOT 对 SSE 设读超时。`Content-Type: text/event-stream` SHALL 保留，MUST NOT 添加 `Content-Length`。帧的 `id` / `event` / `data` 与注释心跳 `: keepalive` SHALL 原样透传，控制面 MUST NOT 自造帧、MUST NOT 改 `stream/end` 的 `reason` / `code`。

「不缓冲」的主判据 SHALL 是**因果序**而非时间阈值：上游先写第一帧、间隔 `300 ms` 再写第二帧时，客户端收到第一帧的时刻 SHALL 早于上游写第二帧的时刻（`t_recv1 < t_send2`）。该判据不依赖机器速度，缓冲实现必然失败。辅助数值上界 SHALL 是 `t_cp - t_direct <= max(50 ms, 0.5 × t_direct)`，取点口径固定为「客户端发出订阅请求 → 收到第一个 SSE 字节」（含连接建立），两条路径在同一轮消息触发下测量。

客户端断连时控制面 SHALL 取消对应的上游请求并释放连接，MUST NOT 让上游流继续跑到自然结束。控制面 MUST NOT 自设 SSE 连接数上限（沿用 host 的全局 `8` / 单会话 `4`）。

#### Scenario: 首帧不被缓冲（因果序）

- **WHEN** 上游写出第一帧后停 `300 ms` 再写第二帧，客户端经控制面订阅
- **THEN** 客户端收到第一帧的时刻早于上游写第二帧的时刻，且两帧内容与直连逐字节相同

#### Scenario: 心跳原样可见

- **WHEN** 经控制面订阅一个空闲会话的 `/events` 并等待超过心跳间隔
- **THEN** 客户端收到 `: keepalive` 注释行，且它不带 `id`、不进游标

#### Scenario: 断连即取消上游

- **WHEN** 客户端在流中途关闭连接
- **THEN** 上游对应的活跃流在 `5` 秒内消失（host 的活跃流计数回落）

### Requirement: 上游不可达是控制面自己的错误

上游连接被拒、DNS/连接失败或非 SSE 请求读超时 SHALL 返回 `502` 的 JSON 信封 `{"error": {"code": "UPSTREAM_UNAVAILABLE", "detail": ...}}`。该错误词 SHALL 只属本 capability，MUST NOT 进入 `host-api` 的错误码表。控制面自身产生的其它错误 SHALL 复用既有词与状态码（`INVALID_ARGUMENT` 400、`UNAUTHORIZED` 401、`FORBIDDEN` 403、`PAYLOAD_TOO_LARGE` 413、`RATE_LIMITED` 429），MUST NOT 新造同义词。上游可达但返回错误时 MUST NOT 用 `502` 覆盖。

#### Scenario: 停掉上游得到信封

- **WHEN** 上游 host 未监听时请求 `/api/sessions`
- **THEN** 返回 `502`，正文是 `UPSTREAM_UNAVAILABLE` 的 JSON 信封（不是裸文本、不是 `200` 空流）

#### Scenario: 上游错误不被覆盖

- **WHEN** 上游对未知会话返回 `404 SESSION_NOT_FOUND`
- **THEN** 控制面回 `404 SESSION_NOT_FOUND`，MUST NOT 变成 `502`

### Requirement: 控制面无状态且 host 协议零改动

控制面 MUST NOT 持有会话表、消息队列、审批状态或子进程，MUST NOT 写任何会话日志或改变 `seq`；重启控制面 SHALL 不影响上游会话的存活与可续性。

本 change MUST NOT 修改 `src/mini_harness/cli/host.py`、`src/mini_harness/session/host.py` 或 `host-api` / `host-protocol` 规格；host 的 `/health.protocol` SHALL 仍为 `1`，`capabilities` 键集合 SHALL 不变。host 的来源栅栏与静态路由 SHALL 保留（纵深防御），推荐部署下 host 只绑 loopback 且不传 `--static-dir`。用户令牌 SHALL 无法直接访问 host：拿 `MINIHNS_WEB_TOKEN` 打 host 端口 SHALL `401`。

#### Scenario: 用户令牌打不通数据面

- **WHEN** host 以 `MINIHNS_HOST_TOKEN=S` 启动，用 `Authorization: Bearer <MINIHNS_WEB_TOKEN>` 直连 host 的 `/sessions`
- **THEN** 返回 `401 UNAUTHORIZED`；换成 `S` 才 `200`

#### Scenario: 重启控制面不丢会话

- **WHEN** 有活会话时重启控制面进程，再经控制面取 `/api/sessions`
- **THEN** 会话仍在列表中且 `status` / `last_seq` 不变，上游 host 进程未重启

#### Scenario: 直连行为与改动前一致

- **WHEN** 跑既有 `host-protocol` / `host-api` 的 seam ⑥ 黑盒判据
- **THEN** 全部仍绿，`protocol` 仍 `1`，`capabilities` 键集合不变

### Requirement: host 独立运行与直连调试能力不变

本 change SHALL 是**加法**：只新增控制面进程，MUST NOT 移除、禁用或弱化 host 的任何路由、CLI flag、鉴权路径或静态托管能力。`minihns host --http` SHALL 能在**没有控制面**的情况下单独启动并完成全部既有操作；`--static-dir` SHALL 保持可用；用 `MINIHNS_HOST_TOKEN` 以 curl 或任意 HTTP 客户端直连 host  SHALL 与本 change 之前逐点一致。控制面存在与否 MUST NOT 改变 host 的可观测行为。

「上移」在本规格里 SHALL 理解为**浏览器面职责由控制面额外承担一份**，host 侧同名判定保留为纵深防御，不是从 host 搬走。

#### Scenario: 只起 host 用 curl 完成一轮

- **WHEN** 不设 `MINIHNS_WEB_TOKEN`、不启动 `minihns web`，只起 `minihns host --http --port P --static-dir D`，用 curl 依次请求 `/health`（免 token）、带 `MINIHNS_HOST_TOKEN` 的 `/sessions` 与 `/commands`、无 token 的 `/sessions`、静态 `/`、`OPTIONS /sessions`
- **THEN** 依次得到 `200`（`protocol` 为 `1`）、`200`、`200`、`401`、`200`、`204`，与控制面引入前完全相同

#### Scenario: host 单独挂静态与 SSE 仍可用

- **WHEN** 只起 host 并给 `--static-dir`，直连取 `/index.html` 与 `/sessions/{id}/events`
- **THEN** 静态 `200` 带 `nosniff`/`no-store`，SSE 帧序列与经控制面反代时逐字节相同

#### Scenario: 控制面缺席不影响 host

- **WHEN** host 运行中，控制面从未启动或已停止
- **THEN** host 的 `/health`、会话 CRUD、消息、审批、工件与 SSE 全部照常可用

