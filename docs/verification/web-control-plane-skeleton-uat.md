# web-control-plane-skeleton — UAT 场次手册

**状态**：**骨架，未跑**（2026-12-10 propose 时立，ADR-0025/0050）。执行者与判决者都不得是实现者。标 🙋 的场次涉及 UX 手感或真实成本，**必须先问人「继续代跑还是人来跑」**，人未确认不得记为通过。

本 change 只交付控制面进程，**不含壳前端**；静态场次用一个最小 `index.html` + `assets/` 夹具即可，不需要真实 UI 构建产物。

## 跑之前的准备

```bash
cd /Users/vincento/work/develop/mini-harness
set -a && . ~/.config/minihns/openrouter.env && set +a

# 两个令牌必须不同，且都 >= 32 字符
export MINIHNS_HOST_TOKEN="svc-token-0123456789abcdef0123456789"   # 服务面：控制面 → host
export MINIHNS_WEB_TOKEN="usr-token-0123456789abcdef0123456789"    # 用户面：浏览器 → 控制面

# 数据面：只绑 loopback，不传 --static-dir
uv run minihns host --http --port 19410 \
  --provider openrouter --model qwen/qwen4-35b-a3b \
  --workspace .tmp/uat-cp --session-dir .tmp/uat-cp/sessions \
  --sandbox workspace-write --yes &

# 控制面：浏览器唯一入口
uv run minihns web --port 19420 --upstream http://127.0.0.1:19410 \
  --static-dir .tmp/uat-cp/ui &
```

对读基线：同一组请求分别打 `http://127.0.0.1:19420/api/...`（带用户令牌）与 `http://127.0.0.1:19410/...`（带服务令牌）。

## 场次

### 场 0 — 双进程起停与形态确认

确认 host 只在 loopback 监听、未挂静态路由（`/` 应 404）；控制面挂静态（`/` 应 200）。确认两个进程各自的令牌角色不串。

### 场 1 — 坏启动不占端口

六组：缺 `MINIHNS_WEB_TOKEN`；`--upstream` 缺失 / 无 scheme / 带路径；`--host 0.0.0.0`；非 loopback 无 TLS；坏 `--static-dir`；坏 `--trusted-host`。每组断言退出码 `2`、stderr 是面向人的中文 detail、端口未监听、`.tmp/uat-cp/sessions` 无新文件。

### 场 2 — 浏览器面拒绝且上游零请求

`Sec-Fetch-Site: cross-site` → 403；`Origin: null` → 403；异 authority `Origin` → 403；缺 `Host` → 400；缺/错 Bearer → 401；无 Bearer 打 `/api/does-not-exist` → 401（不是 404）。**每条都要证明上游没收到请求**（host 侧连接/请求计数或日志无新增）。

### 场 3 — 上游只见服务端语义（安全核心）

用记录型上游或 host 侧取证，确认上游收到的：`Host` 是 `127.0.0.1:19410`、`Authorization` 是**服务令牌**、无 `Origin`、无 `Sec-Fetch-Site`、无任何 `X-Forwarded-*`。再全局搜一遍上游收到的头/查询/正文，**用户令牌字符串不得出现**。

### 场 4 — 一致性对读

按独立硬编码清单逐条比对 `(status, body, 选定头)`：`/health`、`GET|POST /sessions`、`GET|DELETE /sessions/{id}`、`messages`、`commands`（含 `GET /commands`）、`cancel`、`resume`、`approvals`、`questions`、`projections/{name}`、`artifacts/{path}`（MIME/nosniff/CSP/no-store）、`artifacts` 空路径 404、OPTIONS 204、HEAD、错方法 405 带 `Allow`、未知路径 404 空正文。**清单不得从实现路由表生成。**

### 场 5 🙋 — SSE 手感与断连（UX，先问人）

同一会话分别经控制面与直连订阅 `/events` 并发同一条消息：首帧是否几乎同时出现（不卡顿、不整段跳出）；帧序列逐字节相同；空闲超过 15 s 能看到 `: keepalive`；关闭客户端后上游活跃流 5 s 内回落；响应无 `Content-Length`。长空闲场景另配 `--approval-timeout 0` 的 host 验证不被读超时掐断。

### 场 6 — 双令牌边界

拿**用户令牌**直连 host `19410/sessions` → 必须 401；换服务令牌 → 200。反向：拿服务令牌打控制面 `/api/sessions` → 必须 401（控制面只认用户令牌）。

### 场 7 — 重启控制面不丢会话

有活会话时 kill 控制面并重起，再取 `/api/sessions`：会话仍在、`status`/`last_seq` 不变、host 进程未重启、日志无新增写入。

### 场 8 — 上游不可达是信封

停掉 host 后请求 `/api/sessions` → `502` 且正文是 `UPSTREAM_UNAVAILABLE` 的 JSON 信封（不是裸文本、不是 200 空流）。再起 host，确认上游自己的 `404 SESSION_NOT_FOUND` 与 `429 SESSION_BUSY` 原样透传、未被 502 覆盖。

### 场 9 🙋 — 真实模型会话经控制面（有成本，先问人）

经 `/api/sessions` 建会话 → `/api/sessions/{id}/messages` 发一条会触发写文件的请求 → 经 `/api/.../events` 看到审批帧 → `/api/.../approvals/{tool_call_id}` 批准 → 工具结果 `OK` 且文件真的落盘。全程只经控制面，不直连 host。

### 场 10 — host 独立调试回归（不起控制面）

**只起 host**（`minihns host --http --port 19411 --static-dir .tmp/solo/ui`，不设 `MINIHNS_WEB_TOKEN`、不启动 `minihns web`），用 curl 依次验：`/health` 免 token 200 且 `protocol=1`、带 `MINIHNS_HOST_TOKEN` 的 `/sessions` 与 `/commands` 200、无 token 401、静态 `/` 200 带 `nosniff`/`no-store`、`OPTIONS /sessions` 204、直连 `/sessions/{id}/events` 帧与经控制面时逐字节相同。

**这一场是「加法不是减法」的证明**：任一项退化即说明误改了 host，本 change 不得归档。

## 观察表（待填）

| 场 | 观察点 | 期望 | 实测 | 判决 | 证据 |
|---|---|---|---|---|---|
| 0 | 两进程形态与令牌角色 | host loopback 无静态；控制面有静态 | | | |
| 1 | 六组坏启动 | 全部退出 2、不占端口、无日志 | | | |
| 2 | 六类浏览器面拒绝 | 状态码正确且上游零请求 | | | |
| 3 | 上游头集合与令牌隔离 | Host 重写、服务令牌、无 Origin/XFF、用户令牌不外泄 | | | |
| 4 | 清单逐条对读 | `(status, body, 头)` 全等 | | | |
| 5 🙋 | 首帧/心跳/断连/长空闲 | 不缓冲、心跳可见、5 s 内取消、不掐断 | | | |
| 6 | 双令牌互不通用 | 两个方向都 401 | | | |
| 7 | 重启控制面 | 会话与 `last_seq` 不变 | | | |
| 8 | 上游不可达与错误归属 | 502 信封；上游错误不被覆盖 | | | |
| 9 🙋 | 真实会话经控制面闭环 | 审批 → `OK` → 文件落盘 | | | |
| 10 | host 独立 curl 调试 | 全套照常，含静态与直连 SSE | | | |

**判决口径**：`PASS` / `PASS WITH FINDINGS`（记 F 编号与是否需改契约）/ `FAIL`（先补判据再改实现）/ `SKIP`（写明环境不满足的原因）。任一场未填完，本 change 不得归档、不得合入 `main`。