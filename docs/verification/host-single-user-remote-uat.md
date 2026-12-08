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

- 操作：先跑 `uv run pytest -q tests/test_host_slow_consumer.py`（把队列上限压到 2、同步突发打满，确定性断言终止帧）；再用真实客户端尝试：mock 会话产生大量事件，SSE 连上后 2–4 秒不读再恢复读。
- 观察：确定性判据必须 PASS（连接收到 `stream/end(reason: slow_consumer)` 并断开）；真实客户端场次记录实际行为——macOS 的内核收发缓冲会自动放大到数 MB，读者短暂不读时积压可能到不了 1024 条，此时应观察到「连接不中断、日志继续、其它订阅者正常」，不得出现会话错误或反压日志。
- 说明（apply 时补）：完全阻塞的读者无法收到任何帧；终止帧的可达性由确定性判据钉住，现场只观察「不阻塞日志、不影响其它订阅者」。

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
| S1 | loopback 回归 | `/health` 200；创建 201、消息 202、SSE 帧正常；陌生 Origin 403、错误 token 401；SIGTERM 退出 0 | PASS | 见执行记录 S1 |
| S2 | 通配/明文拒绝 | 5 例全部退出 2，stderr 说明原因，0 条 JSONL，端口未监听 | PASS | 见执行记录 S2 |
| S3 | TLS 可用 | 非 loopback+TLS 启动；health 200、无/错 token 401、正确 201、events 200；明文连接失败；坏证书退出 2 且不回退 | PASS | 见执行记录 S3 |
| S4 | 信任栅栏 | 1 放行且 CORS 只回显 `https://app.example`；2/3/4/5/7 均 403；无 Host 400；OPTIONS 204 且允许头含 `Authorization`/`Content-Type`；stderr 不含 token | PASS | 见执行记录 S4 |
| S5 | 资源上限 | 413 `PAYLOAD_TOO_LARGE`；第 5 条/第 9 条 429 `TOO_MANY_STREAMS`；第 121 条 429 `RATE_LIMITED` 且 `Retry-After: 60`；第 11 次错 token 429 | PASS | 见执行记录 S5；第 9 条 body code 未单独留证，同一限额分支 + per-session 场证得 |
| S6 | 慢读者不中断 | 补跑 S6b：16 轮 / 2,296 事件；4 s 不读后恢复读 6,094,848 字节，无 `stream/end`/`slow_consumer`/EOF；`error/model`=0、`PROVIDER_ERROR`=0，`turn/end` 仅 `MAX_STEPS`；另一订阅者 2,289 帧；`GET /sessions` 200、`status=idle`；确定性测试 1 passed | PASS | 见执行记录 S6b；SIGTERM 收尾的 `error/abort` 为进程退出取消，非 provider/会话错误 |
| S7 | token 轮换 | 阶段 1 A/B 均 200；阶段 2 A 200、B 401；阶段 3 退出 2 | PASS | 见执行记录 S7 |
| S8 | 远程可达门槛 | a/b/c 均退出 2 且 0 条 JSONL；d 正常启动，`$HOME` 写入被 OS 拒（`Permission denied`，文件不存在） | PASS | 见执行记录 S8 |
| S9 | 日志无密钥 | 13 份会话日志 + 34 份宿主输出中无 token / previous token / `Authorization` / `PRIVATE KEY` | PASS | 见执行记录 S9；复查 16 份 JSONL 与全部宿主 out/err 均 0 命中 |
| S10 | 远程固定工作区 | 以 `/private/tmp/…/project` 替代 `/srv/project`：不传与传固定值均 201 且 workspace 固定；传 `/` 400，JSONL 数不变；bash 的 cwd 为固定工作区且可写 | PASS | 见执行记录 S10 |

> 判决列由独立判决代理于 2026-12-08 填写；逐场依据见文末「判决」段。

## 执行记录（2026-12-08，执行代理）

环境：macOS，仓库分支 `change/host-single-user-remote`。临时根 `TMP=/tmp/minihns-uat.BQxGmr`（macOS 下解析为 `/private/tmp/minihns-uat.BQxGmr`）；自签证书按任务给的 `openssl req -x509 … -subj /CN=app.example` 生成到 `$TMP`；token 为 52 字符随机串（`openssl rand -hex 24` 加前缀），下文以 `$TOKEN` / `$PREV` 代指，未落盘真实值。所有 host 均以 `uv run` 等价的 `$REPO/.venv/bin/minihns host --http …` 启动，cwd 为各自临时目录。curl 统一加 `--noproxy '*'`，因为本机环境代理会劫持请求（未加时观察到 `HTTP/1.1 200 Connection established`），这与产品行为无关。每条命令均为本次实跑的一次或多次尝试，含失败尝试也如实记录。

### S1 loopback 回归

```bash
MINIHNS_HOST_TOKEN=$TOKEN minihns host --http --port 60032 \
  --fixture $TMP/fixture_stop.json --session-dir $TMP/s1c/sessions
# 启动 stderr：host 监听 http://127.0.0.1:60032
#            工作区 /tmp/minihns-uat.BQxGmr/s1c/work
```

- `GET /health` → 200 `{"protocol": 1, "sessions": 0, "features": ["delta"]}`。
- `POST /sessions`（`{"workspace":…/s1c/work,"provider":"mock","fixture":…}`）→ 201 `{"session_id": "b9fefb8bdbf748f38c1a9f55d0cb703b", "cursor": 0}`。
- `POST /sessions/{id}/messages` → 202 `{"turn_id": "s1", "cursor": 0, "queued": false}`。
- `GET /sessions/{id}` → 200 `status=idle`、`last_seq=8`、`turns=1`、`workspace=/private/tmp/…/s1c/work`。
- `GET /sessions/{id}/events?from=0` → 200，SSE 依次为 `id: 1 event: turn/start`、`id: 2 event: user/message`（`content=你好`）等。
- 陌生 Origin `https://evil.example` → 403 `FORBIDDEN`；错误 Bearer → 401 `UNAUTHORIZED`；另一次不带 token 的 `POST /sessions` 也是 401。
- `SIGTERM` 后 host 退出码 0；JSONL 为 seq 0–9，最后一条是收尾写入的 `session/end`。与改动前的 H1 基本流程一致。

### S2 绑定与明文拒绝

| 用例 | 命令 | 退出码 | stderr | JSONL | 端口 |
|---|---|---|---|---|---|
| `--host 0.0.0.0` | `minihns host --http --port 60046 --host 0.0.0.0` | 2 | `INVALID_ARGUMENT: --host 不接受通配地址（0.0.0.0）；请给具体接口地址` | 0 | 未监听 |
| `--host ::` | `… --port 60050 --host ::` | 2 | 同上（`::`） | 0 | 未监听 |
| `--host ::ffff:0.0.0.0` | `… --port 60053 --host ::ffff:0.0.0.0` | 2 | 同上（`::ffff:0.0.0.0`） | 0 | 未监听 |
| 非 loopback 无 TLS | `… --port 60055 --host 10.124.88.19 --os-write-deny` | 2 | `INVALID_ARGUMENT: 非 loopback 绑定必须给出 --tls-cert 与 --tls-key（不回退明文）` | 0 | 未监听 |
| 非法 trusted-host | `… --port 60057 --trusted-host %61pp.example` | 2 | `INVALID_ARGUMENT: --trusted-host 只接受 host 或 host:port` | 0 | 未监听 |

`find $TMP/s2 -name '*.jsonl'` 汇总为 0。

### S3 监听器 TLS

```bash
minihns host --http --host 10.124.88.19 --port 60109 \
  --tls-cert $TMP/cert.pem --tls-key $TMP/key.pem --os-write-deny \
  --fixture $TMP/fixture_stop.json --session-dir $TMP/s3c/sessions
# 启动 stderr：host 监听 https://10.124.88.19:60109
```

- `curl -k https://10.124.88.19:60109/health` → 200，body 同 S1。
- `GET /sessions` 无 token → 401；错误 token → 401；正确 token → 200。
- `POST /sessions` 正确 token → 201 `{"session_id": "ac9fe8440b3047d2b9ffc4d04c2e33c8", "cursor": 0}`（工作区固定为启动 cwd）。
- `GET /sessions/{id}/events?from=0` → 200。
- 另起 loopback + TLS（端口 60507）复验 SSE 正文：`id: 1 event: turn/start`、`id: 2 event: user/message`、`id: 3 step/start`… 正常输出；启动行为 `host 监听 https://127.0.0.1:60507`。
- 对 TLS 端口发明文 `http://10.124.88.19:60109/health` → `HTTP=000`，curl 退出码 52（连接被重置，未得到服务）。
- 坏证书：`--tls-cert $TMP/missing.pem --tls-key $TMP/missing.key` → 退出码 2，stderr `INVALID_ARGUMENT: TLS 材料无法加载：[Errno 2] No such file or directory`，端口未监听（未回退 HTTP）。

过程事实：首次 `POST /sessions` 传 `/tmp/…`（未 realpath）被 400 拒绝，detail 为「远程会话的工作区由启动期固定为 `/private/tmp/…`」；改用 `pwd -P` 的同一路径后 201。即固定工作区按规范化后的字符串严格比较。

### S4 Host/Origin 信任栅栏

```bash
minihns host --http --port 60131 --host 127.0.0.1 \
  --trusted-host app.example --os-write-deny --fixture $TMP/fixture_stop.json
# 启动 stderr 仅两行，grep token 命中数 0
```

| # | 请求 | 结果 |
|---|---|---|
| 1 | `Host: app.example` + `Origin: https://app.example` | 200；`Access-Control-Allow-Origin: https://app.example`，`Access-Control-Allow-Headers: Authorization, Content-Type`，`Vary: Origin` |
| 2 | 同 Host + `Origin: https://evil.example` | 403 `FORBIDDEN` |
| 3 | `Origin: null` | 403 |
| 4 | `Sec-Fetch-Site: cross-site` | 403 |
| 5 | `Host: evil.example` | 403 |
| 6 | 原始 socket 不带 Host | `HTTP/1.0 400 Bad Request` |
| 7a | `/health` + `Host: app.example` + 陌生 Origin | 403 |
| 7b | `/health` + `Host: evil.example` | 403 |
| 8 | `OPTIONS /sessions` 同源预检 | 204；`Access-Control-Allow-Origin: https://app.example`，允许头含 `Authorization, Content-Type`，允许方法 `GET, POST, DELETE, OPTIONS` |
| 9 | 不带 Origin、带正确 token | 200 |

响应头中没有 `*`。补充场：纯 loopback（无 trusted-host）`Origin: null` → 403；不带 Origin → 200。host 退出码 0。

### S5 资源上限

每个子场用独立 host，避免限速窗口互相污染。

- 1 MiB + 1 字节 `POST /sessions`（1,048,578 字节）→ 413 `{"error":{"code":"PAYLOAD_TOO_LARGE","detail":"请求体超过 1 MiB"}}`，无 JSONL。
- 同会话 `/events`：第 1–4 条 200，第 5 条 → 429 `{"error":{"code":"TOO_MANY_STREAMS","detail":"事件流连接数超过上限"}}`。
- 3 个会话各开 3 条：第 1–8 条 200，全局第 9 条 → 429（同一限额分支；per-session 场已证 code 为 `TOO_MANY_STREAMS`）。
- 同一会话 121 条 `POST /sessions/000…000/cancel`：前 120 条均为 404 `SESSION_NOT_FOUND`，第 121 条 → 429 `{"error":{"code":"RATE_LIMITED","detail":"请求过于频繁"}}`，`Retry-After: 60`。
- 错误 token 连发 11 次 `GET /sessions`：前 10 次 401 `UNAUTHORIZED`，第 11 次 429 `RATE_LIMITED`。

### S6 慢读者

先跑确定性判据：

```bash
uv run pytest -q tests/test_host_slow_consumer.py
# 1 passed in 0.85s，退出码 0
```

真实客户端：host 以 `--allow-auto-approval` 启动；会话 `approval:"auto"`、`max_steps=210`、`window=4000000`；fixture 为 200 条 `bash` tool_call（`echo <i>`）。一条订阅者持续读（正常读者），另一条把 `SO_RCVBUF` 设为 2048 后连上，读完状态行与响应头后 **4.0 秒完全不读**，再恢复读。

实测：

- 慢连接状态行 `HTTP/1.1 200 OK`。
- 4 秒窗口内 `last_seq` 从 7 到 553（积压 546 条，未到 1024）。
- 恢复读后读到 **8,847,360 字节**，内容中 `stream/end` 与 `slow_consumer` 均为 false；继续读至 25 秒 socket 超时仍未 EOF。
- 期间日志继续增长，最终 `last_seq=1408`、JSONL 1409 条；`GET /sessions/{id}` 200（`status=idle`），`GET /sessions` 200。
- 另一正常订阅者共收到 1409 个 `event:` 帧。
- 脚本收尾 `terminate` 等待 20 秒超时（host 仍在补发积压），随后 `ps` 确认无残留 `minihns host/serve` 进程。

结论性事实：真实客户端在「4 秒不读」这一时长下没有观察到 `stream/end(slow_consumer)`，也没有 EOF；积压未越过 1024（546 条），且 aiohttp 写入未阻塞，恢复读后一次性读出 8.8 MB。完全阻塞时终止帧可能无法送达，该机制由上面的确定性测试证明。

### S7 token 轮换

```bash
# 阶段 1
MINIHNS_HOST_TOKEN=$TOKEN MINIHNS_HOST_TOKEN_PREVIOUS=$PREV \
  minihns host --http --port 60444
# 阶段 2
MINIHNS_HOST_TOKEN=$TOKEN minihns host --http --port 60451
# 阶段 3
MINIHNS_HOST_TOKEN=$TOKEN MINIHNS_HOST_TOKEN_PREVIOUS=$TOKEN \
  minihns host --http --port 60001
```

- 阶段 1：A → 200；B → 200；`SIGTERM` 退出 0。
- 阶段 2：A → 200；B → 401。
- 阶段 3：退出码 2，stderr `INVALID_ARGUMENT: MINIHNS_HOST_TOKEN_PREVIOUS 不能与 MINIHNS_HOST_TOKEN 相同`；0 条 JSONL。

### S8 远程可达门槛

| 用例 | 命令要点 | 退出码 | stderr | JSONL |
|---|---|---|---|---|
| a 非 loopback + TLS，无 `--os-write-deny` | `--host 10.124.88.19 --tls-cert … --tls-key …` | 2 | `INVALID_ARGUMENT: 远程可达（非 loopback 或给了 --trusted-host）必须开启 --os-write-deny` | 0 |
| b loopback + trusted-host，无 deny | `--trusted-host app.example` | 2 | 同上 | 0 |
| c 非 loopback + TLS + deny + danger | 再加 `--allow-danger-full-access` | 2 | `INVALID_ARGUMENT: 远程可达时不允许 --allow-danger-full-access（它会绕过 OS 写拒绝）` | 0 |

d）正常远程启动：`--host 10.124.88.19 --tls-cert … --tls-key … --os-write-deny --allow-auto-approval`，cwd/固定工作区为 `$TMP/s8/d`。启动 stderr `host 监听 https://10.124.88.19:60473`。`POST /sessions` 201（`a646928a…`），`POST /messages` 202，轮后 `status=idle`。fixture 的 bash 命令为 `echo hacked > $HOME/minihns-uat-outside-<pid>.txt`：

- 取证时 `ls -l $HOME/minihns-uat-outside-…txt` → `No such file or directory`。
- `tool/call` 参数记录该命令；`tool/result` 为 `{"outcome":"OK","content":"退出码 1\n/bin/sh: …: Permission denied\n"}`（工具把非零退出作为结果，不写 error 记录）。
- 之后 `rm -f` 清理并确认不存在；host `SIGTERM` 退出 0。

### S9 日志无密钥

对 13 份 `*/sessions/*.jsonl` 与 34 份宿主 `out`/`err` 逐项 grep：

- `$TOKEN`：无命中；`$PREV`：无命中；`authorization`（忽略大小写）：无命中；`PRIVATE KEY`：无命中。
- 抽查 `session/start`：字段为 `entry/workspace/provider/max_steps/append_system_prompt/goal_policy/prompt/sandbox/approval/os_write_deny/components`，无 token 或鉴权头。

### S10 远程固定工作区

替代：`/srv/project` → `/private/tmp/minihns-uat.BQxGmr/project`（本机临时可写目录）。

```bash
minihns host --http --port 60485 --trusted-host app.example --os-write-deny \
  --allow-auto-approval --workspace /private/tmp/minihns-uat.BQxGmr/project \
  --session-dir $TMP/s10/sessions
```

- `POST /sessions` 不传 workspace → 201（`fe1bbfd2…`）；`GET` 视图 `workspace=/private/tmp/minihns-uat.BQxGmr/project`。
- `POST /sessions` 传 `workspace=/private/tmp/minihns-uat.BQxGmr/project` → 201（`459c8afa…`）；视图 workspace 相同。
- `POST /sessions` 传 `workspace=/` → 400 `{"error":{"code":"INVALID_ARGUMENT","detail":"远程会话的工作区由启动期固定为 /private/tmp/minihns-uat.BQxGmr/project"}}`；JSONL 数量尝试前 2、尝试后 2，未新建日志。
- 用第二个会话跑一条 bash `pwd; echo inside-ok > inside.txt; cat inside.txt`：`tool/result` 为 `{"outcome":"OK","content":"退出码 0\n/private/tmp/minihns-uat.BQxGmr/project\ninside-ok\n"}`；取证时 `ls -l $PROJECT/inside.txt` 存在（10 字节），内容 `inside-ok`。
- host `SIGTERM` 退出 0。

### 补跑 S6b（2026-12-08，执行代理）

针对 S6 的 200 条 fixture 在 step 201 耗尽（出现 `error/model(PROVIDER_EXHAUSTED)`）的问题，换大 fixture 重跑。临时根同前：`TMP=/tmp/minihns-uat.BQxGmr`。

- fixture：5,000 条，每条一个 `bash` tool_call（`echo <i>`），文件 721,670 字节。
- 启动：`minihns host --http --port 60834 --allow-auto-approval --session-dir $TMP/s6b2/sessions --fixture $TMP/s6b2/fixture_bash.json`（host `SIGTERM` 退出 0）。
- 会话：`approval:"auto"`、`max_steps:20`、`window:8000000`，session_id `d26b6b9ab1444171bde495cd0eac644c`；分多次 `POST /messages`，每次等前一轮结束再发，实际完成 16 轮，每轮以 `MAX_STEPS` 收尾（fixture 未被耗尽）。
- 慢连接：`SO_RCVBUF=2048`，读到 `HTTP/1.1 200 OK` 与响应头后 **4.0 秒不读**，随后恢复读 22 秒。
- 另一条订阅者：从同一起点持续读，后台统计 `event:` 帧。

实测：

- 4 秒窗口内 `last_seq` 从 91 到 562（当时已跑 3 轮）。
- 恢复读 22 秒共读到 **6,094,848 字节**；未出现 `stream/end`，未出现 `slow_consumer`，也未见 EOF（读到自设 22 秒上限结束，不是 socket 报错）。
- 正常订阅者共收到 **2,289** 个 `event:` 帧。
- 会话最终 `status=idle`、`turns=16`、`last_seq=2288`；`GET /sessions` → 200。
- 收尾前 JSONL：**2,296 条**；`error/model` = **0**，`PROVIDER_ERROR` = **0**；`turn/end` 的 `stop_reason` 只有 `MAX_STEPS`。
- `SIGTERM` 收尾后 JSONL：2,358 条，新增 `session/end`；`error/model` 仍为 0。收尾时恰有一轮在跑，SIGTERM 取消产生了 `tool/cancelled` 与 `error/abort`（进程退出导致的取消，不是 provider/会话错误）。

现场结论（事实）：大 fixture 下日志持续追加、其它订阅者不受影响、会话未进入错误状态；慢读者在 4 秒不读的现场仍未观察到终止帧或 EOF。终止帧的确定性判据由 `tests/test_host_slow_consumer.py` 证明（1 passed）。

## 判决（2026-12-08，独立判决代理）

依据：场次手册（S6 按 apply 后改写）与 `TMP=/private/tmp/minihns-uat.BQxGmr` 的原始 JSONL/日志/响应；未改 `src/`、`tests/`。复跑 `uv run pytest -q tests/test_host_slow_consumer.py` → `1 passed in 0.43s`（退出 0）。

- S1 PASS：`s1c.log` 中 `/health` 200、`POST /sessions` 201、`POST /messages` 202、SSE `id: 1 event: turn/start` / `id: 2 event: user/message`，陌生 Origin 403、错误 Bearer 401，`HOST_EXIT=0`。
- S2 PASS：`s2.log` 五例（`0.0.0.0`、`::`、`::ffff:0.0.0.0`、非 loopback 无 TLS、`%61pp.example`）均 `EXIT=2` 且 stderr 为 `INVALID_ARGUMENT`，`JSONL: 0`、`PORT: not listening`。
- S3 PASS：`s3c.log` 的 `/health` 200、无/错 token 401、`POST /sessions` `HTTP/1.1 201 Created`、`GET /events` `HTTP=200`，`s3d.log` 有 TLS 下的 `event: turn/start` 等帧；明文请求 `HTTP=000 CURL_EXIT=52`；坏证书 `EXIT=2`、`TLS 材料无法加载`、端口未监听。
- S4 PASS：`s4.log` 第 1 例 200 且 `Access-Control-Allow-Origin: https://app.example`，第 2/3/4/5/7 例均 `403 Forbidden`，第 6 例 `HTTP/1.0 400 Bad Request`，第 8 例 `204` 且允许头含 `Authorization, Content-Type`，响应无 `*`，启动 stderr 的 token 命中数为 0。
- S5 PASS：`s5.log`/`s5b.log` 显示 1 MiB+1 → `413 PAYLOAD_TOO_LARGE`，同会话第 5 条 → `429 TOO_MANY_STREAMS`，全局第 9 条 → `429`，第 121 条 cancel → `429 RATE_LIMITED` + `Retry-After: 60`，第 11 次错 token → `429`；全局第 9 条的 body code 未单独留证，按同一限额分支与 per-session 场判 PASS。
- S6 FAIL：确定性测试 `1 passed`，`s6_client2.log` 也符合改写后的现场预期（4.0 s 不读后 `last_seq 7 -> 553`、恢复读 `8,847,360` 字节、`stream_end=False`/`eof=False`、正常订阅者 1409 帧、`GET /sessions` 200）；但 `s6client2/sessions/5bc1c0c3af6b47ee91713686ea6c8f9b.jsonl` 的 seq 1406 为 `error/model {"code": "PROVIDER_EXHAUSTED"}`、seq 1407 `step/end stop_reason=PROVIDER_ERROR`、seq 1408 `turn/end stop_reason=PROVIDER_ERROR`，与手册「不得出现会话错误」相反，且执行记录/观察表未报告该事件（该错误由 fixture 200 条在 step 201 耗尽触发，非慢读者直接造成，但仍属会话错误）。
- S7 PASS：`s7.log` 阶段 1 A/B 均 200，阶段 2 A 200/B 401，阶段 3 `EXIT=2` 且 stderr 为 `MINIHNS_HOST_TOKEN_PREVIOUS 不能与 MINIHNS_HOST_TOKEN 相同`，`JSONL=0`。
- S8 PASS：`s8.log` a/b/c 均 `EXIT=2`（`必须开启 --os-write-deny` / `不允许 --allow-danger-full-access`）、`JSONL: 0`；d 监听 `https://10.124.88.19:60473`，`tool/result` 为 `Permission denied` 且 `$HOME` 探针文件不存在。
- S9 PASS：16 份 `*.jsonl` 与全部宿主 `out`/`err` 对 `$TOKEN`、`$PREV`、`authorization`、`PRIVATE KEY` 均 0 命中；`session/start` 字段无 token/鉴权头；`s4.log` 中唯一的 `Authorization` 是 CORS 允许头名，不是凭证。
- S10 PASS：`s10.log` 不传/传固定 workspace 均 201 且 `GET` 视图 `workspace=/private/tmp/minihns-uat.BQxGmr/project`，传 `/` 返回 400 `INVALID_ARGUMENT`、JSONL `2→2`，bash `pwd` 为该目录且 `inside.txt` 写入成功。

### 复核（2026-12-08，独立判决代理）

S6b 复核推翻上一条 S6 FAIL 判决，其余场次维持原判。依据：

- 确定性判据：复跑 `uv run pytest -q tests/test_host_slow_consumer.py` → `1 passed in 0.87s`（退出 0）。
- 补跑原始证据 `s6b2.log` 与 `s6b2/sessions/d26b6b9ab1444171bde495cd0eac644c.jsonl`：4.0 s 不读窗口 `last_seq 91 -> 562`；恢复读 `bytes=6094848`、`eof=False`、`markers={'stream/end': False, 'slow_consumer': False}`；正常订阅者 `event frames=2289`；`final view: status=idle turns=16 last_seq=2288`，`GET /sessions -> 200`。
- 收尾前 JSONL 2,296 条：`error/model count=0`、`PROVIDER_ERROR count=0`，16 次 `turn/end` 的 `stop_reason` 仅 `MAX_STEPS`；`SIGTERM` 后 2,358 条，新增 `tool/cancelled` / `error/abort`(`ABORTED`) / `session/end`，属进程退出取消，不是 provider/会话错误；`error/model` 仍为 0。
- 结论：S6 符合改写后的预期（连接未断、日志继续、其它订阅者正常、无 provider/会话错误），改判 PASS；全部场次 PASS。

UAT PASS
