# web-control-plane-skeleton — UAT 原始证据

**执行者采集，不做最终判决。** 场 9 按要求只审查已有证据 `docs/verification/web-control-plane-skeleton-real-endpoint.md`，未重跑模型。

- 采集时间：2026-12-10 11:17–11:25（Asia/Shanghai）；HTTP 响应的 `Date` 为同刻 GMT（03:17–03:24）。
- 采集方式：真起子进程 + 真 HTTP（curl / httpx / 原始 socket），只采集原始命令、状态码、头与正文。
- 未修改 `src/`、`tests/`、`openspec/`、手册或任何已有文件。唯一新增文件就是本报告。

## 1. 环境

| 项 | 值 |
|---|---|
| commit | `4e8d8e39047d8120911857e85188a88af25a85ff` |
| branch | `change/web-control-plane-skeleton` |
| Python | 3.13.3（`.venv/bin/python`，CLI 用 `.venv/bin/minihns`） |
| 用户令牌 | `usr-token-uat-0123456789abcdef0123456789`（40 字符，`MINIHNS_WEB_TOKEN`） |
| 服务令牌 | `svc-token-uat-0123456789abcdef0123456789`（40 字符，`MINIHNS_HOST_TOKEN`） |
| 两令牌不同 | 是（长度均 ≥ 32） |
| 模型/provider | 场 0–8、10 用 `--provider mock --fixture /tmp/uat-cp/turns.json`；场 9 审查的已有证据用 OpenRouter `qwen/qwen4-35b-a3b` |
| 临时目录 | `/tmp/uat-cp/{ws,sessions,sessions-idle,ui,empty-static,raw}` |
| 静态 UI 夹具 | `/tmp/uat-cp/ui/index.html`、`/tmp/uat-cp/ui/assets/{app.js,app.css}` |

实际端口（手册 19410/19420 均空闲，19411 被占）：

| 用途 | 端口 |
|---|---|
| 主 host（真 host） | 19410 |
| 主控制面（真 web） | 19420 |
| 场 2/3 记录型上游 + web | 19530 / 19531 |
| 场 5 断连记录型 SSE 上游 + web | 19550 / 19551 |
| 场 5 长空闲 `--approval-timeout 0` host + web | 19570 / 19571 |
| 场 8 死上游 web | 19541（上游 19540 无人监听） |
| 场 8 记录型 429 上游 + web | 19560 / 19561 |
| 场 10 host 独立调试 | 19511（手册 19411 被占，改此端口） |
| 场 10 帧对比临时 web | 19512 |

## 2. 逐场

### 场 0 — 双进程起停与形态确认

**怎么跑**

```bash
env MINIHNS_HOST_TOKEN="$ST" .venv/bin/minihns host --http --port 19410 \
  --workspace /tmp/uat-cp/ws --session-dir /tmp/uat-cp/sessions \
  --provider mock --fixture /tmp/uat-cp/turns.json --sandbox workspace-write --yes

env MINIHNS_WEB_TOKEN="$UT" MINIHNS_HOST_TOKEN="$ST" .venv/bin/minihns web \
  --port 19420 --upstream http://127.0.0.1:19410 --static-dir /tmp/uat-cp/ui
```

**原始观察**

```
$ lsof -nP -iTCP:19410 -sTCP:LISTEN
python3.1 2671 vincento 12u IPv4 ... TCP 127.0.0.1:19410 (LISTEN)
$ lsof -nP -iTCP:19420 -sTCP:LISTEN
python3.1 2711 vincento 12u IPv4 ... TCP 127.0.0.1:19420 (LISTEN)
```

（两个进程都只绑 `127.0.0.1`，未绑 `0.0.0.0`/`::`。）

```
$ curl -i http://127.0.0.1:19410/health
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
{"protocol": 1, "sessions": 0, "features": ["delta", "chunks"], "capabilities": {...}}

$ curl -i http://127.0.0.1:19410/            # 无 token
HTTP/1.1 401 Unauthorized
{"error": {"code": "UNAUTHORIZED", "detail": "缺少或错误的 Bearer token"}}

$ curl -i -H "Authorization: Bearer $ST" http://127.0.0.1:19410/
HTTP/1.1 404 Not Found
Content-Length: 14
404: Not Found

$ curl -i http://127.0.0.1:19420/
HTTP/1.1 200 OK
content-type: text/html; charset=utf-8
x-content-type-options: nosniff
cache-control: no-store
<!doctype html><html><body>uat ui</body></html>

$ curl -i -H "Authorization: Bearer $UT" http://127.0.0.1:19420/api/health
HTTP/1.1 200 OK
content-type: application/json; charset=utf-8
{"protocol": 1, "sessions": 0, ...}

$ curl -i -H "Authorization: Bearer $ST" http://127.0.0.1:19420/api/health
HTTP/1.1 401 Unauthorized
{"error":{"code":"UNAUTHORIZED","detail":"缺少或错误的 Bearer token"}}

$ curl -i -H "Authorization: Bearer $UT" http://127.0.0.1:19410/sessions
HTTP/1.1 401 Unauthorized

$ curl -i -H "Authorization: Bearer $ST" http://127.0.0.1:19410/sessions
HTTP/1.1 200 OK
{"sessions": []}
```

**是否达到手册期望：是（有一处口径需注意）**
host 与 web 都只监听 loopback；host 未挂静态（带服务令牌请求 `/`、`/index.html`、`/assets/app.js` 均 404），web 静态 `/` 200 且带 `nosniff`/`no-store`；两令牌角色不串（用户令牌打 host 401，服务令牌打 web 401）。注意：无 token 打 host `/` 时先被鉴权拦成 401，带服务令牌才是 404；手册“`/` 应 404”在“已通过鉴权”的口径下成立。

### 场 1 — 坏启动不占端口

**怎么跑**（8 次独立进程；每次独立空闲端口 19601–19608；session 目录 `/tmp/uat-cp/sessions`）

```bash
env -u MINIHNS_WEB_TOKEN MINIHNS_HOST_TOKEN=$ST .venv/bin/minihns web --port 19601 --upstream http://127.0.0.1:19410
env MINIHNS_WEB_TOKEN=$UT MINIHNS_HOST_TOKEN=$ST .venv/bin/minihns web --port 19602
env ... .venv/bin/minihns web --port 19603 --upstream 127.0.0.1:19410
env ... .venv/bin/minihns web --port 19604 --upstream http://127.0.0.1:19410/sessions
env ... .venv/bin/minihns web --port 19605 --host 0.0.0.0 --upstream http://127.0.0.1:19410
env ... .venv/bin/minihns web --port 19606 --host 192.168.1.5 --upstream http://127.0.0.1:19410
env ... .venv/bin/minihns web --port 19607 --static-dir /tmp/uat-cp/empty-static --upstream http://127.0.0.1:19410
env ... .venv/bin/minihns web --port 19608 --trusted-host 'bad host' --upstream http://127.0.0.1:19410
```

**原始观察**

```
sessions_files_before=0

===== missing_web_token | port=19601 =====
exit=2
stderr: INVALID_ARGUMENT: MINIHNS_WEB_TOKEN 未设置或短于 32 字符
port: not-listening

===== missing_upstream | port=19602 =====
exit=2
stderr:
usage: minihns web [-h] [--host HOST] [--port PORT] --upstream UPSTREAM ...
INVALID_ARGUMENT: the following arguments are required: --upstream
port: not-listening

===== upstream_no_scheme | port=19603 =====
exit=2
stderr: INVALID_ARGUMENT: --upstream 只接受 scheme://host[:port]，收到 127.0.0.1:19410
port: not-listening

===== upstream_with_path | port=19604 =====
exit=2
stderr: INVALID_ARGUMENT: --upstream 只接受 scheme://host[:port]，收到 http://127.0.0.1:19410/sessions
port: not-listening

===== host_wildcard | port=19605 =====
exit=2
stderr: INVALID_ARGUMENT: --host 不接受通配地址（0.0.0.0）；请给具体接口地址
port: not-listening

===== nonloopback_no_tls | port=19606 =====
exit=2
stderr: INVALID_ARGUMENT: 非 loopback 绑定必须开启 TLS（--tls-cert 与 --tls-key 成对给出，不回退明文）
port: not-listening

===== bad_static_dir | port=19607 =====
exit=2
stderr: INVALID_ARGUMENT: --static-dir 缺少 index.html：/tmp/uat-cp/empty-static
port: not-listening

===== bad_trusted_host | port=19608 =====
exit=2
stderr: INVALID_ARGUMENT: --trusted-host 只接受 host 或 host:port
port: not-listening

sessions_files_after=0
```

**是否达到手册期望：是（一处偏差）**
全部退出码 2、端口未监听、session 目录无新文件。偏差：缺 `--upstream` 这一组的 stderr 细节来自 argparse，是英文 `the following arguments are required: --upstream`（其余各组为中文面向人的 detail）。是否算“面向人的中文 detail”由判决者裁定。

### 场 2 — 浏览器面拒绝且上游零请求

**怎么跑**
记录型上游在 19530（日志 `/tmp/uat-cp/raw/stub-scene2.jsonl`），web 19531 指向上游；用原始 socket 精确控制 Host/Origin/Fetch Metadata/Bearer。

**原始观察**

```
===== missing_host =====
status=400
content-type: text/plain; charset=utf-8
body=b'Invalid HTTP request received.'

===== sec_fetch_cross_site =====
status=403
body={"error":{"code":"FORBIDDEN","detail":"来源不在放行名单里"}}

===== origin_null =====
status=403
body={"error":{"code":"FORBIDDEN","detail":"来源不在放行名单里"}}

===== origin_other_authority =====
status=403
body={"error":{"code":"FORBIDDEN","detail":"来源不在放行名单里"}}

===== host_not_allowed =====
status=403
body={"error":{"code":"FORBIDDEN","detail":"来源不在放行名单里"}}

===== missing_bearer =====
status=401
body={"error":{"code":"UNAUTHORIZED","detail":"缺少或错误的 Bearer token"}}

===== wrong_bearer =====
status=401
body={"error":{"code":"UNAUTHORIZED","detail":"缺少或错误的 Bearer token"}}

===== unknown_path_no_bearer (GET /api/does-not-exist) =====
status=401
body={"error":{"code":"UNAUTHORIZED","detail":"缺少或错误的 Bearer token"}}

===== final stub log =====
stub log absent (0 requests)
```

**是否达到手册期望：是**
六类状态码全部符合（另加 Host 不在放行名单 403）；整组请求结束后上游日志文件仍不存在，即上游零请求。缺 Host 的 400 由 uvicorn 在进入应用前返回，正文是纯文本而非 JSON envelope，但状态码符合手册。

### 场 3 — 上游只见服务端语义（安全核心）

**怎么跑**
同一记录型上游（19530），经 web 19531 发一条带浏览器语义与转发头的 GET，再发一条带正文的 POST。

```bash
curl -H "Authorization: Bearer $UT" \
  -H 'Origin: http://127.0.0.1:19531' -H 'Sec-Fetch-Site: same-origin' \
  -H 'X-Forwarded-For: 203.0.113.9' -H 'X-Forwarded-Proto: https' \
  -H 'X-Forwarded-Host: evil.example' \
  'http://127.0.0.1:19531/api/sessions?from=3&tag=uat'

curl -X POST -H "Authorization: Bearer $UT" -H 'Content-Type: application/json' \
  -H 'Origin: http://127.0.0.1:19531' -H 'Sec-Fetch-Site: same-origin' \
  -d '{"workspace":"/tmp/uat-cp/ws","provider":"mock"}' \
  'http://127.0.0.1:19531/api/sessions'
```

**原始观察**（上游日志全文）

```json
{"kind": "request", "method": "GET", "path": "/sessions?from=3&tag=uat",
 "headers": {"host": "127.0.0.1:19530", "accept-encoding": "gzip, deflate",
 "connection": "keep-alive", "user-agent": "curl/8.7.1", "accept": "*/*",
 "authorization": "Bearer svc-token-uat-0123456789abcdef0123456789"}, "body": ""}
{"kind": "request", "method": "POST", "path": "/sessions",
 "headers": {"host": "127.0.0.1:19530", "accept-encoding": "gzip, deflate",
 "connection": "keep-alive", "user-agent": "curl/8.7.1", "accept": "*/*",
 "authorization": "Bearer svc-token-uat-0123456789abcdef0123456789",
 "content-type": "application/json", "content-length": "48"},
 "body": "{\"workspace\":\"/tmp/uat-cp/ws\",\"provider\":\"mock\"}"}

$ grep -F "usr-token-uat-0123456789abcdef0123456789" stub-scene2.jsonl
user token NOT found
```

**是否达到手册期望：是**
上游收到的 `Host` 被改写为上游 authority（本例记录型上游 `127.0.0.1:19530`；真实 host 场景同一机制改写为 `127.0.0.1:19410`）；`Authorization` 是服务令牌；无 `Origin`、无 `Sec-Fetch-Site`、无 `X-Forwarded-*`；查询与正文原样保留；全文搜索用户令牌字符串未出现。说明：真实 host 不记录请求头，因此本场按手册允许的“记录型上游”取证。

### 场 4 — 一致性对读

**怎么跑**
独立硬编码清单脚本 `/tmp/uat-cp/scene4_compare.py`：同一请求分别打直连 host（19410，服务令牌）与经控制面（19420，用户令牌），逐条比对 `(status, body, 选定头)`。会话 `/tmp/uat-cp/ws` + mock fixture。

**原始观察（摘要；逐条实际 status/头）**

| 用例 | direct | proxied | 结论 |
|---|---|---|---|
| `GET /health` | 200 | 200 | 正文逐字节相同，`content-type` 相同 |
| `GET /sessions` | 200 | 200 | 正文逐字节相同 |
| `POST /sessions`（首次） | 201 | 429 | 环境原因：`max_sessions=4` 已满（见下） |
| `POST /sessions`（清空活动会话后重跑） | 201 | 201 | 状态相同、JSON 键集合相同 |
| `GET /sessions/{id}` | 200 | 200 | 正文逐字节相同 |
| `DELETE /sessions/{id}` | 200 | 200 | 键集合相同（两条会话 id 本就不同） |
| `POST /sessions/{unknown}/messages` | 404 | 404 | 正文逐字节相同 |
| `POST /sessions/{id}/messages`（202） | 202 | 202 | 键集合相同，正文均为 `{"turn_id":"s1","cursor":0,"queued":false}` |
| `POST /sessions/{unknown}/commands` | 404 | 404 | 正文逐字节相同 |
| `GET /commands` | 200 | 200 | 正文逐字节相同 |
| `POST /sessions/{unknown}/cancel` | 404 | 404 | 正文逐字节相同 |
| `POST /sessions/{unknown}/resume` | 404 | 404 | 正文逐字节相同 |
| `POST /sessions/{unknown}/approvals/c1` | 404 | 404 | 正文逐字节相同 |
| `POST /sessions/{unknown}/questions/q1` | 404 | 404 | 正文逐字节相同 |
| `GET /sessions/{id}/projections/todos` | 200 | 200 | 正文逐字节相同 `{"name":"todos","state_version":1,"value":[]}` |
| `GET /sessions/{id}/artifacts/hello.txt` | 200 | 200 | 正文 `hello artifact\n`；`content-type=text/plain; charset=utf-8`、`x-content-type-options=nosniff`、`content-security-policy=sandbox`、`cache-control=no-store` 全同 |
| `GET /sessions/{id}/artifacts/missing.txt` | 404 | 404 | 正文 `ARTIFACT_NOT_FOUND` 逐字节相同 |
| `GET /sessions/{id}/artifacts`（空路径） | 404 | 404 | 正文 `ARTIFACT_NOT_FOUND ... 没有工件路径` 逐字节相同 |
| `OPTIONS /sessions` | 204 | 204 | 状态相同 |
| `HEAD /health` | 200 | 200 | `content-type` 相同；proxied 无 `content-length`（控制面按流式剥掉） |
| `POST /sessions/{id}/artifacts/hello.txt`（错方法） | 405 | 405 | `Allow: GET, HEAD` 相同 |
| `GET /does-not-exist`（未知路径） | 404 | 404 | 正文均为 `404: Not Found` |

首次 `POST /sessions` 的差异原始输出：

```
[DIFF] POST /sessions
    direct_status=201 proxied_status=429
    direct_body='{"session_id": "8810e6d8dbdf4f4783ee2e22cd6513a5", "cursor": 0}'
    proxied_body='{"error": {"code": "TOO_MANY_SESSIONS", "detail": "同时在跑的会话上限是 4"}}'
```

清空活动会话后重跑：

```
POST /sessions direct: 201 {"session_id": "3974468180d644dfb64452d42858fd29", "cursor": 0}
POST /sessions proxied: 201 {"session_id": "f077fa2349d94f5493d26f0a4722bb65", "cursor": 0}
status_equal: True key_equal: True
```

控制面自身的 `/api` 与 `/api/`：

```
control-plane /api:  status=404 body='' content-length=0
control-plane /api/: status=404 body='' content-length=0
```

**是否达到手册期望：是（两处口径说明）**
除 `POST /sessions` 首次被会话上限干扰（重跑后 201/201）外，清单全部 `(status, body, 选定头)` 一致。两处需要判决者注意：① 手册写的“未知路径 404 空正文”在本实现里指控制面自身的 `/api`、`/api/`（空正文）；经反代打上游未知路径时，上游返回 404 正文 `404: Not Found`，两边一致但非空。② `HEAD` 经控制面时 `content-length` 被剥掉，其余选定头一致。

### 场 5 🙋 — SSE 手感与断连

#### 5a 同一会话并发订阅 + 同一条消息

**怎么跑**
脚本 `/tmp/uat-cp/scene5_sse.py`：会话 `823d0c66ac9045f58cf20f204b930096`（mock provider）。直连 `19410/sessions/{id}/events`（服务令牌）与经控制面 `19420/api/sessions/{id}/events`（用户令牌）并发订阅；两条流就绪后经 `/api/.../messages` 发一条消息；记录首帧时刻与全部帧。

**原始观察**

```
streams_ready status_direct=200 status_proxied=200
post_message status=202 body={"turn_id": "s1", "cursor": 0, "queued": false}
direct_status=200 proxied_status=200
direct_content_type='text/event-stream'
proxied_content_type='text/event-stream'
direct_content_length=None
proxied_content_length=None
direct_first_frame_after_post=0.0066s
proxied_first_frame_after_post=0.0066s
first_frame_delta=0.0001s
direct_frame_count=15 proxied_frame_count=15
frames_equal=True
frame_types=["session/start","turn/start","user/message","step/start","context/assembled",
 "model/request","None","None","assistant/chunk","assistant/chunk","assistant/chunk",
 "assistant/chunk","model/response","step/end","turn/end"]
```

**是否达到手册期望：是**
首帧几乎同时（0.0066 s vs 0.0066 s，差 0.0001 s）；15 帧逐字节相同；响应无 `Content-Length`；`content-type` 均为 `text/event-stream`。两个 `None` 是 `model/chunk` 类瞬态帧（实时流有、日志回放没有），两侧一致。

#### 5b 空闲 >15 s 的 keepalive（`--approval-timeout 0` 的 host）

**怎么跑**
host 19570 带 `--approval-timeout 0`（`/health` 实测 `approval_timeout_seconds: 0`），web 19571；建空闲会话后经控制面订阅 `/events`，静置 20 s。

**原始观察**

```
create_session status=201 body={"session_id": "3e73fa5b5e2a4984b71b9536e2ec518e", "cursor": 0}
host_health approval_timeout_seconds=0
status=200 content_type='text/event-stream' content_length=None
t=0.00s line='id: 0'
t=0.00s line='event: session/start'
t=0.00s line='data: {"schema_version": 2, "type": "session/start", ...}'   # 原文很长，此处截断
t=15.01s line=': keepalive'
stream_still_open_3s_after_keepalive=True
keepalive_seen=True
host_health_after=200
```

**是否达到手册期望：是**
15.01 s 出现 `: keepalive`；此后继续保留 3 s（累计约 18 s）连接仍打开，未被读超时掐断；host 仍健康。

#### 5c 客户端断连后上游活跃流回落

**怎么跑**
手册期望观察“上游活跃流 5 s 内回落”。真实 host 未暴露活跃流计数（`/health` 只有 `protocol/sessions/features/capabilities`，无 active streams 字段），故按手册允许的替代证据：记录型 SSE 上游 19550 + 真 web 19551。客户端经控制面读一帧后关闭，记录上游 `stream_open/stream_close`。

**原始观察**

```
status=200 content_type='text/event-stream' content_length=None
client_line='data: one'
client_closed_after=0.050s lines=['data: one']
stub_log=[
 {"kind":"request","path":"/sessions/s1/events","headers":{...,"authorization":"Bearer svc-token-uat-..."}},
 {"kind":"stream_open","time":1796872979.966,"active":1},
 {"kind":"stream_close","time":1796872979.967,"active":0}
]
stream_close_seen_after=0.000s active_after=0
```

**是否达到手册期望：是（替代证据）**
客户端关闭后上游 `active` 立即回落到 0（日志时间差 0.001 s，远小于 5 s）。局限：这是控制面对记录型上游的取消传播证据；host 自身没有暴露活跃流计数，无法直接量到 host 内部计数回落。

#### 5d 补充：两个 SSE 相关单测

```
$ .venv/bin/python -m pytest -q \
  tests/test_cli_web.py::test_sse_frames_match_direct_and_keepalive_is_visible \
  tests/test_cli_web.py::test_client_disconnect_cancels_upstream_stream
..                                                                       [100%]
2 passed in 3.56s
```

### 场 6 — 双令牌边界

**原始观察**

```
=== user token -> host /sessions ===
HTTP/1.1 401 Unauthorized
{"error": {"code": "UNAUTHORIZED", "detail": "缺少或错误的 Bearer token"}}

=== service token -> host /sessions ===
HTTP/1.1 200 OK
{"sessions": [...]}

=== service token -> web /api/sessions ===
HTTP/1.1 401 Unauthorized
{"error":{"code":"UNAUTHORIZED","detail":"缺少或错误的 Bearer token"}}

=== user token -> web /api/sessions ===
HTTP/1.1 200 OK
{"sessions": [...]}
```

**是否达到手册期望：是**
两个方向都成立：用户令牌直连 host 401、服务令牌直连 host 200；服务令牌打控制面 401、用户令牌打控制面 200。

### 场 7 — 重启控制面不丢会话

**怎么跑**
经控制面创建会话 `c8911fbfaf794d2f947bdf22836dca5f`（mock provider），记录基线；停止 web（19420），host 保持；重起 web，再取 `/api/sessions`。

**原始观察**

```
view 200 {"session_id":"c8911fbfaf794d2f947bdf22836dca5f", ..., "status":"idle", "last_seq":0, ...}

# 重启前
host pid: 2671
session log: -rw-r--r-- 1728 bytes  Dec 10 11:19
lines_before=1
mtime_before=2026-12-10T11:19:08

# 重启后
new web pid: 3216
host pid:     2671
GET /api/sessions:
{"sessions":[..., {"session_id":"c8911fbfaf794d2f947bdf22836dca5f", "status":"idle", "last_seq":0, ...}]}
session log: -rw-r--r-- 1728 bytes  Dec 10 11:19
lines_after=1
mtime_after=2026-12-10T11:19:08
```

**是否达到手册期望：是**
会话仍在、`status=idle`、`last_seq=0` 不变；host 进程 2671 未重启；会话日志行数 1、mtime 均未变（控制面未写日志）。

### 场 8 — 上游不可达是信封

**原始观察**

```
=== dead upstream /api/sessions ===
HTTP/1.1 502 Bad Gateway
content-type: application/json
{"error":{"code":"UPSTREAM_UNAVAILABLE","detail":"上游不可达：All connection attempts failed"}}

=== real host 404 SESSION_NOT_FOUND via main web ===
HTTP/1.1 404 Not Found
{"error": {"code": "SESSION_NOT_FOUND", "detail": "没有会话 00000000000000000000000000000000"}}

=== stub 429 SESSION_BUSY via web 19561 ===
HTTP/1.1 429 Too Many Requests
{"error": {"code": "SESSION_BUSY", "detail": "会话正忙"}}
```

429 上游日志：

```json
{"kind":"request","method":"GET","path":"/sessions/s1",
 "headers":{"host":"127.0.0.1:19560","authorization":"Bearer svc-token-uat-..."}}
```

**是否达到手册期望：是（429 用替代上游）**
502 是 JSON envelope（非裸文本、非 200 空流）；真实 host 的 404 `SESSION_NOT_FOUND` 原样透传；429 `SESSION_BUSY` 原样透传、未被 502 覆盖。局限：真实 host 的 429 需要把 `queue_depth=1` 的队列打满，mock provider 轮次太快、未能稳定制造；429 透传用记录型上游模拟（手册允许记录型上游取证）。

### 场 9 🙋 — 真实模型会话经控制面（只审查已有证据，未重跑）

审查对象：`docs/verification/web-control-plane-skeleton-real-endpoint.md`（2026-12-10，结论 PASS）。

**已有证据的环境**

- 模型 OpenRouter `qwen/qwen4-35b-a3b`（`--provider openrouter`）。
- host 19471（loopback），web 19472；用户/服务令牌分离，均 40 字符。
- 驱动脚本 `/tmp/web_real_endpoint.py`，起两进程 → 经 `/api` 建会话 → 发消息 → 读 `/api/.../events` → 审批 → 校验落盘。

**已有证据的原始结果表**

| 观察点 | 已有证据中的实测 |
|---|---|
| 会话 | `336e676d2fd84f24809bfec050ed8691`（经 `/api/sessions` 创建，`201`） |
| 消息 | `/api/sessions/{id}/messages` → `202`，`cursor=0` |
| 审批 | `/api/.../events` 收到 `approval/request`（`chatcmpl-tool-a769716db8240534`），经 `/api/.../approvals/{id}` 批准 |
| 工具 | `tool/result outcome=OK`，正文「写了 hello.txt（2 个字符）」 |
| 落盘 | `/tmp/web-real-endpoint/ws/hello.txt` 存在，内容 `ok` |
| 收尾 | `turn/end stop_reason=MODEL_COMPLETED` |
| 日志 | `sessions/336e676d….jsonl` 51 行；控制面未写任何会话日志 |

**本次只读复核（未跑模型）**

```
$ ls -l /tmp/web-real-endpoint/ws/hello.txt && cat ...
-rw-r--r-- 2 bytes  Dec 10 10:41
ok

$ ls -l /tmp/web-real-endpoint/sessions/336e676d2fd84f24809bfec050ed8691.jsonl
-rw-r--r-- 20960 bytes  Dec 10 10:41

# 日志中的关键记录（逐条解析 JSONL）
tool/call  {"step_id":"t1","tool_call_id":"chatcmpl-tool-a769716db8240534","name":"write",
            "arguments":{"file_path":"hello.txt","content":"ok"}}
approval/request  {"step_id":"t1","tool_call_id":"chatcmpl-tool-a769716db8240534","name":"write", ...}
approval/response {"step_id":"t1","tool_call_id":"chatcmpl-tool-a769716db8240534","decision":"APPROVED"}
tool/result {"step_id":"t1","tool_call_id":"chatcmpl-tool-a769716db8240534",
             "outcome":"OK","content":"写了 hello.txt（2 个字符）"}
turn/end {"turn_id":"s1","stop_reason":"MODEL_COMPLETED","steps":2,"tool_calls":1}

$ ls -l /tmp/web-real-endpoint/sessions
-rw-r--r-- ... 336e676d2fd84f24809bfec050ed8691.jsonl   # 只有这一份，控制面未写会话日志
```

**是否达到手册期望：证据覆盖场 9 的每一步；细节粒度需判决者注意**
逐步对应见第 3 节。关键闭环（审批 → `OK` → 落盘 `ok`）在已有证据与本次只读复核中都能对上；不足是已有证据是汇总表，没有逐条列出每一步的 curl 命令、请求体与审批 HTTP 响应状态码，也没有驱动脚本的逐请求日志。

### 场 10 — host 独立调试回归（只起 host）

**怎么跑**
手册 19411 被占，改用 19511。只起 host，不设 `MINIHNS_WEB_TOKEN`，不启动 `minihns web`：

```bash
env MINIHNS_HOST_TOKEN="$ST" .venv/bin/minihns host --http --port 19511 \
  --workspace /tmp/uat-cp/ws --session-dir /tmp/uat-cp/sessions \
  --provider mock --fixture /tmp/uat-cp/turns.json --sandbox workspace-write --yes \
  --static-dir /tmp/uat-cp/ui
```

**原始观察**

```
=== /health 免 token ===
HTTP/1.1 200 OK
{"protocol": 1, "sessions": 0, "features": ["delta", "chunks"], "capabilities": {...}}

=== /sessions 带 MINIHNS_HOST_TOKEN ===
HTTP/1.1 200 OK
{"sessions": [...]}

=== /commands 带 MINIHNS_HOST_TOKEN ===
HTTP/1.1 200 OK
{"commands": [...]}

=== /sessions 无 token ===
HTTP/1.1 401 Unauthorized
{"error": {"code": "UNAUTHORIZED", "detail": "缺少或错误的 Bearer token"}}

=== / 静态 ===
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
Cache-Control: no-store
<!doctype html><html><body>uat ui</body></html>

=== OPTIONS /sessions ===
HTTP/1.1 204 No Content
```

直连 SSE 与经控制面逐字节比较：在 standalone host 19511 上建会话 `60bee3422e90404fb1899370ddda2040`、发一条消息、等 `turn/end`，直连 `/sessions/{id}/events?from=0` 抓 12 帧；随后起一个**临时** web 19512（仅用于取得“经控制面”的另一侧）抓同一会话同路径 12 帧：

```
-rw-r--r-- 5631 bytes  sse-standalone-direct.bin
-rw-r--r-- 5631 bytes  sse-standalone-proxied.bin
5e4ba553597879dd29ef4f09d18b60c0301947c5d0253e6d013974c967fb5714  sse-standalone-direct.bin
5e4ba553597879dd29ef4f09d18b60c0301947c5d0253e6d013974c967fb5714  sse-standalone-proxied.bin
BYTE_IDENTICAL=yes
```

**是否达到手册期望：是（有一处执行口径说明）**
`/health` 免 token 200 且 `protocol=1`；带服务令牌的 `/sessions`、`/commands` 200；无 token 401；静态 `/` 200 带 `nosniff`/`no-store`；`OPTIONS /sessions` 204；直连 `/events` 帧与经控制面帧逐字节相同（同 sha256）。说明：host 独立调试的全部 curl 检查都在“只起 host、无 `MINIHNS_WEB_TOKEN`、无 web”状态下完成；为取得“经控制面”的另一侧，在检查完成后临时起了 19512 指向同一 host，抓完即停。若严格要求整场全程不起控制面，则这一步需要换成“引用场 5 的同会话直连/经控制面比较”作为证据。

## 3. 场 9：已有证据与手册步骤的对应关系

| 手册场 9 步骤 | 已有证据中的对应内容 | 本次只读复核补充 | 覆盖判断 |
|---|---|---|---|
| 1. 经 `/api/sessions` 建会话 | 「会话 `336e676d…`（经 `/api/sessions` 创建，`201`）」 | 会话日志与该会话 id 存在 | 覆盖 |
| 2. `/api/sessions/{id}/messages` 发一条会触发写文件的请求 | 「`/api/sessions/{id}/messages` → `202`，`cursor=0`」；后文工具调用为 `write hello.txt` | 日志含 `user/message`、`tool/call {name:"write"}` | 覆盖（未见请求正文原文） |
| 3. 经 `/api/.../events` 看到审批帧 | 「`/api/.../events` 收到 `approval/request`（`chatcmpl-tool-a769716db8240534`）」 | 日志含 `approval/request` | 覆盖 |
| 4. `/api/.../approvals/{tool_call_id}` 批准 | 「经 `/api/.../approvals/{id}` 批准」 | 日志含 `approval/response {decision:"APPROVED"}` | 覆盖（未见审批 HTTP 响应状态码） |
| 5. 工具结果 `OK` 且文件真的落盘 | 「`tool/result outcome=OK`，正文『写了 hello.txt（2 个字符）』」；「`hello.txt` 存在，内容 `ok`」 | 文件仍存在、2 字节、内容 `ok`；日志 `tool/result outcome=OK` | 覆盖 |
| 6. 全程只经控制面，不直连 host | 「全程只经控制面（`minihns web`），不直连 host」；「控制面未写任何会话日志」 | `/tmp/web-real-endpoint/sessions` 只有 host 写的那一份日志 | 覆盖（依据是声明 + 目录实况，未见驱动脚本逐请求日志） |

**结论依据**：已有证据的汇总表覆盖了 6 个步骤的“形状与结果”；本次只读复核把关键产物（文件、日志记录、目录）逐项对上。缺的是每一步的原始命令/请求体/审批响应状态码，属于证据粒度问题，不是闭环缺失。

## 4. 附录

### 4.1 上游头集合（场 3 原始记录）

```
host: 127.0.0.1:19530
authorization: Bearer svc-token-uat-0123456789abcdef0123456789
accept-encoding: gzip, deflate
connection: keep-alive
user-agent: curl/8.7.1
accept: */*
content-type: application/json        # 仅 POST
content-length: 48                    # 仅 POST
```

不存在：`origin`、`sec-fetch-site`、`x-forwarded-for`、`x-forwarded-proto`、`x-forwarded-host`。用户令牌字符串在整份上游日志（头 + 查询 + 正文）中未出现。

### 4.2 上游零请求（场 2）

整组拒绝请求结束后，`/tmp/uat-cp/raw/stub-scene2.jsonl` 不存在（0 行）。随后场 3 才产生 2 条请求记录。

### 4.3 异常与局限

1. **场 1 缺 `--upstream` 的 detail 是英文**（argparse 默认消息），其余组为中文 detail。
2. **场 0 host `/` 无 token 先 401、带服务令牌才 404**；手册“`/` 应 404”需限定在“已通过鉴权”口径。
3. **场 4 首次 `POST /sessions` 出现 429 `TOO_MANY_SESSIONS`**，原因是之前已创建 3 个活动会话、host 上限 4；清空活动会话后重跑为 201/201，键集合相同。这是环境干扰，不是反代差异。
4. **场 4 未知路径正文**：经反代打上游未知路径返回 `404: Not Found`（非空）；控制面自身的 `/api`、`/api/` 才是 404 空正文（`content-length: 0`）。
5. **`HEAD` 经控制面时 `content-length` 被剥掉**（流式响应统一去 Content-Length），`content-type` 仍一致；清单按选定头比较。
6. **反代响应出现重复 `server`/`date` 头**：例如 `server: uvicorn` 与 `server: Python/3.13 aiohttp/3.14.5` 同时出现，`date` 也各一份。原因是控制面只剥 hop-by-hop 与 CORS 头，不剥上游的 `server`/`date`。手册清单未列这两个头，未判为差异，但记录为观察。
7. **场 5 活跃流回落无法直接量 host 内部计数**：host `/health` 不暴露 active streams，改用记录型 SSE 上游观察控制面的取消传播。
8. **场 8 的 429 用记录型上游模拟**：真实 host 的 `queue_depth=1`，mock provider 轮次过快，未能稳定制造 `SESSION_BUSY`；404 则用真实 host 验证。
9. **场 10 端口**：19411 被占用，实际用 19511；帧对比为取得“经控制面”一侧，在 standalone 检查完成后临时起了 19512，抓完即停。
10. **UAT 辅助脚本自身问题**：记录型上游最初在 `stream_open/stream_close` 处嵌套获取同一把 `threading.Lock` 导致自锁；修正后重跑，断连证据来自修正后的桩。该问题只在 `/tmp` 辅助脚本，不涉及产品代码。
11. **未跑全量测试**；仅跑了两个 SSE 相关单测作为补充（2 passed）。

### 4.4 清理

采集结束后停止所有 UAT 子进程（主 host/web、场景 2/3、5、7、8、10 的 host/web 与记录型上游），并删除 `/tmp/uat-cp` 临时目录；本证据文件除外。仓库只新增本文件。

## 5. 场 1 复核补记（commit c680490）

实现者已修掉首次场 1 中“缺 `--upstream` 的 stderr 为英文 argparse 消息”的偏差（commit `c680490`）。本节只重跑这一组，环境同前：两个令牌齐备、端口取空闲、临时 cwd 在 `/tmp`。

**怎么跑**

```bash
mkdir -p /tmp/uat-cp-recheck && cd /tmp/uat-cp-recheck
PORT=$(python3 -c "import socket;s=socket.socket();s.bind(('127.0.0.1',0));print(s.getsockname()[1]);s.close()")
env MINIHNS_WEB_TOKEN=usr-token-uat-0123456789abcdef0123456789 \
    MINIHNS_HOST_TOKEN=svc-token-uat-0123456789abcdef0123456789 \
    /Users/vincento/work/develop/mini-harness/.venv/bin/minihns web --port $PORT
```

**原始观察**

```
port=63959
exit=2
--- stdout ---
（空）
--- stderr ---
INVALID_ARGUMENT: --upstream 未给出；数据面地址形如 http://127.0.0.1:19410
--- port listen check ---
not-listening
--- jsonl files in temp cwd ---
（无输出）
jsonl_count=0
```

**是否达到手册期望：是**
退出码 2、stderr 是面向人的中文 detail、端口未监听、临时 cwd 内 `.jsonl` 数为 0。首次记录中的英文 argparse 偏差在 `c680490` 上已不复现。
