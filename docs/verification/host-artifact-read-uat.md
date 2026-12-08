# host-artifact-read：UAT 场次与观察表

**性质**：ADR-0025 / ADR-0050 的第三半验收。执行者与判决者都 MUST 不是实现者；本文件只给场次。

**环境**：本机 loopback；`MINIHNS_HOST_TOKEN` ≥32 字符；不需要真实模型端点（会话用 mock
provider 创建）。所有文件写进临时目录，不写仓库。

## 场 0：夹具与启动

```bash
work=$(mktemp -d)
mkdir -p "$work/ws/docs" "$work/ws/img" "$work/ws/.sessions" "$work/static"
printf '<html>static-fixture</html>' > "$work/static/index.html"
printf '[{"content":"收到","finish_reason":"stop"}]' > "$work/fixture.json"
printf '<html><script>alert(1)</script></html>' > "$work/ws/page.html"
printf '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>' > "$work/ws/pic.svg"
printf 'PNGDATA' > "$work/ws/img/x.png"
printf 'BINARY' > "$work/ws/raw.bin"
printf '# 标题\n正文\n' > "$work/ws/docs/a.md"
printf 'TOPSECRET' > "$work/secret.txt"
printf 'SECRET=1\n' > "$work/ws/.env"
printf 'all:\n' > "$work/ws/Makefile"
ln -s "$work/secret.txt" "$work/ws/leak.txt"
export MINIHNS_HOST_TOKEN="uat-artifact-token-$(printf 'x%.0s' {1..32})"
AUTH="Authorization: Bearer $MINIHNS_HOST_TOKEN"
PORT=19571
```

启动（注意 `--session-dir` 故意放在工作区内，用于验证日志拒绝）：

```bash
uv run python -m mini_harness.cli.main host --http --port $PORT \
  --provider mock --fixture "$work/fixture.json" \
  --workspace "$work/ws" --session-dir "$work/ws/.sessions" \
  --static-dir "$work/static" &
```

创建会话并记下 id：

```bash
SID=$(curl -s -X POST -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" \
  -H 'Content-Type: application/json' -d '{}' \
  http://127.0.0.1:$PORT/sessions | python3 -c 'import json,sys; print(json.load(sys.stdin)["session_id"])')
echo "$SID"
```

## 场 1：鉴权与会话解析

```bash
curl -i http://127.0.0.1:$PORT/sessions/$SID/artifacts/docs/a.md
curl -i -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" \
  http://127.0.0.1:$PORT/sessions/$SID/artifacts/docs/a.md
curl -i -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" \
  http://127.0.0.1:$PORT/sessions/00000000000000000000000000000000/artifacts/docs/a.md
curl -i --path-as-is -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" \
  'http://127.0.0.1:'$PORT'/sessions/../artifacts/docs/a.md'
```

**期望**：401；200；404 `SESSION_NOT_FOUND`；400 `INVALID_ARGUMENT`。

## 场 2：类型与响应头

带 token（`AUTH="Authorization: Bearer $MINIHNS_HOST_TOKEN"`）：

- `curl -i -H "$AUTH" .../artifacts/docs/a.md`
- `curl -i -H "$AUTH" .../artifacts/page.html`
- `curl -i -H "$AUTH" .../artifacts/pic.svg`
- `curl -i -H "$AUTH" .../artifacts/img/x.png`
- `curl -i -H "$AUTH" .../artifacts/.env`
- `curl -i -H "$AUTH" .../artifacts/Makefile`
- `curl -I -H "$AUTH" .../artifacts/docs/a.md`（HEAD）

**期望**：md / html / svg / `.env` / `Makefile` 都是 `text/plain; charset=utf-8`，png 是
`image/png`；都带 `X-Content-Type-Options: nosniff`、`Content-Security-Policy: sandbox`、
`Cache-Control: no-store`；HEAD 200 且 `Content-Length` 与文件长度一致。

## 场 3：路径围栏与会话日志

带 token（`AUTH` 已在场 0 定义）：

- `curl -i --path-as-is -H "$AUTH" '.../artifacts/..%2f..%2fsecret.txt'`
- `curl -i -H "$AUTH" .../artifacts/leak.txt`
- `curl -i --path-as-is -H "$AUTH" '.../artifacts//x'`
- `curl -i --path-as-is -H "$AUTH" '.../artifacts/a.md/'`
- `curl -i --path-as-is -H "$AUTH" '.../artifacts/a%00b.md'`
- `curl -i -H "$AUTH" .../artifacts/a-missing.md`
- `curl -i -H "$AUTH" .../artifacts/docs`（目录）
- `curl -i -H "$AUTH" .../artifacts/.sessions/$SID.jsonl`（会话日志）

**期望**：前五条 400 `INVALID_ARGUMENT`；缺失与目录 404 `ARTIFACT_NOT_FOUND`；日志 403
`FORBIDDEN`；任何正文都没有 `TOPSECRET`，也没有日志内容。

## 场 4：空路径、类型不支持与方法

- `curl -i -H "$AUTH" .../sessions/$SID/artifacts`
- `curl -i -H "$AUTH" .../sessions/$SID/artifacts/`
- `curl -i -H "$AUTH" .../artifacts/raw.bin`
- `curl -i -X POST .../artifacts/docs/a.md`（无 token）
- `curl -i -X POST -H "$AUTH" .../artifacts/docs/a.md`

**期望**：前两条 404 `ARTIFACT_NOT_FOUND`（JSON）；415 `UNSUPPORTED_MEDIA_TYPE`；401；
405 + 空正文 + `Allow: GET, HEAD`。

## 场 5：已结束会话

```bash
mkdir -p "$work/ws2" "$work/other" "$work/ended-sessions"
uv run python -m mini_harness.cli.main run -p 任务 --provider mock \
  --fixture "$work/fixture.json" --workspace "$work/ws2" \
  --session-dir "$work/ended-sessions"
printf 'done\n' > "$work/ws2/out.md"
```

用**独立的** `--session-dir`、且**不同的** `--workspace "$work/other"` 起第二个 host（新端口）：

```bash
PORT2=19572
uv run python -m mini_harness.cli.main host --http --port $PORT2 \
  --workspace "$work/other" --session-dir "$work/ended-sessions" &
ENDED=$(curl -s -H "$AUTH" http://127.0.0.1:$PORT2/sessions | \
  python3 -c 'import json,sys; print(json.load(sys.stdin)["sessions"][0]["session_id"])')
curl -s -H "$AUTH" http://127.0.0.1:$PORT2/sessions/$ENDED/artifacts/out.md
```

**期望**：列表里有该已结束会话（`status=ended`）；工件返回 `done`。用不同 workspace 是因为
按 host 默认 workspace 解析的实现会读不到 `ws2`；独立 session-dir 避免第一个 host 的会话
在收尾后也变成 ended，干扰选择。

## 场 6：工作区根是符号链接

```bash
mkdir -p "$work/real-ws"
printf 'via-link\n' > "$work/real-ws/link.md"
ln -s "$work/real-ws" "$work/link-ws"
PORT3=19573
uv run python -m mini_harness.cli.main host --http --port $PORT3 \
  --provider mock --fixture "$work/fixture.json" \
  --workspace "$work/link-ws" --session-dir "$work/ws/.sessions2" &
LINK_SID=$(curl -s -X POST -H "Authorization: Bearer $MINIHNS_HOST_TOKEN" \
  -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:$PORT3/sessions | \
  python3 -c 'import json,sys; print(json.load(sys.stdin)["session_id"])')
curl -s -H "$AUTH" http://127.0.0.1:$PORT3/sessions/$LINK_SID/artifacts/link.md
```

**期望**：返回 `via-link`（工作区根在请求内被 resolve）。

## 场 7：零写入与静态回归

读若干工件前后比较：

- `find "$work/ws/.sessions" -type f | wc -l`
- 带 token `GET /sessions` 的 `last_seq`
- 无 token `GET /`（静态夹具）

**期望**：文件数与 `last_seq` 不变；`GET /` 返回 200 与 `static-fixture`。

## 观察表

| 场 | 判据 | 实测 | 判决（PASS/FAIL） | 证据 |
|---|---|---|---|---|
| 1 | 401 / 200 / 404 / 400 | 无 token 401 `UNAUTHORIZED`；有 token 200 `text/plain; charset=utf-8`、16 字节、正文 `# 标题`＋`正文`；不存在会话 404 `SESSION_NOT_FOUND`；`/sessions/../artifacts/...` 400 `INVALID_ARGUMENT`（detail：session_id 只接受 32 位小写十六进制） | PASS | 执行记录 §1 |
| 2 | 文本与图片类型、三个头、HEAD 长度 | md / html / svg / `.env` / `Makefile` 均 `text/plain; charset=utf-8`；png `image/png`；六条均带 `X-Content-Type-Options: nosniff`、`Content-Security-Policy: sandbox`、`Cache-Control: no-store`；HEAD 200，`Content-Length: 16` 与 a.md 的 16 字节一致 | PASS | 执行记录 §2 |
| 3 | 五条 400、缺失/目录 404、日志 403、不泄漏 | `..%2f..%2fsecret.txt`、`leak.txt`（符号链接）、`//x`、`a.md/`、`a%00b.md` 五条均 400 `INVALID_ARGUMENT`；`a-missing.md` 与目录 `docs` 均 404 `ARTIFACT_NOT_FOUND`；`.sessions/$SID.jsonl` 403 `FORBIDDEN`；全部正文无 `TOPSECRET`、无日志事件内容 | PASS | 执行记录 §3 |
| 4 | 空路径 JSON 404 / 415 / 401 / 405 + Allow | `GET .../artifacts` 与 `.../artifacts/` 均 404 JSON `ARTIFACT_NOT_FOUND`；`raw.bin` 415 `UNSUPPORTED_MEDIA_TYPE`（detail：`.bin`）；POST 无 token 401；POST 有 token 405、`Allow: GET, HEAD`、`Content-Length: 0`、正文 0 字节 | PASS | 执行记录 §4 |
| 5 | 已结束会话（不同 workspace）可列出且工件可读 | `GET /sessions` 列出 `status=ended`、workspace `/private/tmp/host-artifact-uat/ws2` 的会话；`out.md` 200 `text/plain; charset=utf-8`、5 字节、正文 `done` | PASS | 执行记录 §5 |
| 6 | 符号链接工作区根可读 | 会话 workspace 解析为 `/private/tmp/host-artifact-uat/real-ws`；`link.md` 200 `text/plain; charset=utf-8`、9 字节、正文 `via-link` | PASS | 执行记录 §6 |
| 7 | 读工件零写入、静态回归 | 读 6 个工件前后 `find ws/.sessions -type f` 均为 7；该会话 `last_seq` 均为 0；无 token `GET /` 200 `text/html; charset=utf-8`、正文 `<html>static-fixture</html>` | PASS | 执行记录 §7 |

## 判决规则

- 任一场 FAIL：本 change 不得归档、不得合入 `main`。
- 观察表必须由执行者填完；只写结论不写证据视为未完成。
- 需要人判断的只有壳内实际渲染观感；本 change 没有壳，**不需要人专场**。

## 执行记录

**执行环境**：2026-12-08，macOS，仓库根 `/Users/vincento/work/develop/mini-harness`，
`uv run python -m mini_harness.cli.main ...`。夹具根 `/tmp/host-artifact-uat`（场 0 建，
后续场复用）。`MINIHNS_HOST_TOKEN` 由场 0 导出（51 字符，未在任何输出中打印）。为避免占用，
各场端口由 `socket.bind(("127.0.0.1", 0))` 取空闲端口（实测 53807 / 53817 / 53830 / 53846 /
53862 / 53876 / 53890 / 53900 / 53912），未使用手册里的 19571–19573。每条命令均带
`--noproxy '*'`。每个场在单次 shell 调用内完成「启动 host → 探测 → kill」，夹具目录保留。

### §0 夹具与启动

- 夹具与场 0 脚本一致：`ws/{docs/a.md,img/x.png,page.html,pic.svg,raw.bin,.env,Makefile,leak.txt→../secret.txt}`、
  `ws/.sessions/`、`static/index.html`、`fixture.json`、`secret.txt` 均创建成功。
- host 监听 `http://127.0.0.1:<port>`，`GET /health` 返回
  `{"protocol": 1, "sessions": 0, "features": ["delta"]}`。
- `POST /sessions` 201，会话 workspace 解析为 `/private/tmp/host-artifact-uat/ws`，
  场 0 的 SID `8875dcda59de4ab08d3308f3da08e333`，日志写入 `ws/.sessions/<sid>.jsonl`。
- 各场重启 host 时因夹具目录保留，`.sessions/` 里已有前几场创建的日志，属预期。

### §1 鉴权与会话解析

| 请求 | 实测 |
|---|---|
| 无 token `GET .../artifacts/docs/a.md` | 401，`{"error":{"code":"UNAUTHORIZED",...}}` |
| 有 token 同路径 | 200，`Content-Type: text/plain; charset=utf-8`，`Content-Length: 16`，正文 `# 标题` / `正文` |
| token + 全零 session id | 404，`{"error":{"code":"SESSION_NOT_FOUND",...}}` |
| `--path-as-is` `.../sessions/../artifacts/docs/a.md` | 400，`{"error":{"code":"INVALID_ARGUMENT","detail":"session_id 只接受 32 位小写十六进制"}}` |

### §2 类型与响应头

六次 GET 全部 200。`docs/a.md`、`page.html`、`pic.svg`、`.env`、`Makefile` 的
`Content-Type` 均为 `text/plain; charset=utf-8`；`img/x.png` 为 `image/png`。六条响应都带
`X-Content-Type-Options: nosniff`、`Content-Security-Policy: sandbox`、`Cache-Control: no-store`。
`HEAD /artifacts/docs/a.md` 200，`Content-Length: 16`；`stat` 实测文件 16 字节，一致。

### §3 路径围栏与会话日志

| 请求 | 实测 |
|---|---|
| `..%2f..%2fsecret.txt` | 400 `INVALID_ARGUMENT` |
| `leak.txt`（指向工作区外 `secret.txt` 的符号链接） | 400 `INVALID_ARGUMENT` |
| `//x` | 400 `INVALID_ARGUMENT` |
| `a.md/` | 400 `INVALID_ARGUMENT` |
| `a%00b.md` | 400 `INVALID_ARGUMENT` |
| `a-missing.md` | 404 `ARTIFACT_NOT_FOUND` |
| `docs`（目录） | 404 `ARTIFACT_NOT_FOUND` |
| `.sessions/<sid>.jsonl`（会话日志） | 403 `FORBIDDEN` |

把八条正文汇总后 grep：无 `TOPSECRET`，也无 `turn/start` / `session/created` /
`model/response` 等日志内容。

### §4 空路径、类型不支持与方法

- `GET .../artifacts` → 404 JSON `ARTIFACT_NOT_FOUND`（detail：没有工件路径）。
- `GET .../artifacts/` → 404 JSON `ARTIFACT_NOT_FOUND`（同上）。
- `GET .../artifacts/raw.bin` → 415 `UNSUPPORTED_MEDIA_TYPE`（detail：`.bin`）。
- `POST .../artifacts/docs/a.md`（无 token）→ 401 `UNAUTHORIZED`。
- `POST .../artifacts/docs/a.md`（有 token）→ 405，`Allow: GET, HEAD`，
  `Content-Length: 0`，`size_download=0`（正文空）。该条首次执行时因 macOS `cat -A`
  不可用未取到证据，已用 `od -An -tx1` 重跑，结果如上。

### §5 已结束会话

`run -p 任务 --provider mock ...` 退出码 0，创建 ended 会话
`a0fe2e66156d4e81af73ce47723cebab`，随后写 `ws2/out.md`。用
`--workspace /tmp/host-artifact-uat/other --session-dir /tmp/host-artifact-uat/ended-sessions`
起第二个 host，`GET /sessions` 返回该会话：`status=ended`、`workspace=/private/tmp/host-artifact-uat/ws2`、
`last_seq=8`、`turns=1`。`GET .../artifacts/out.md` 200，5 字节，正文 `done`。

### §6 工作区根是符号链接

`--workspace /tmp/host-artifact-uat/link-ws`（→ `real-ws`）建会话
`a10c53ec7645418f9ac2cc0b6c501120`，会话 workspace 解析为
`/private/tmp/host-artifact-uat/real-ws`。`GET .../artifacts/link.md` 200，9 字节，正文
`via-link`。

### §7 零写入与静态回归

建会话后基线：`find ws/.sessions -type f` = 7，该会话 `last_seq` = 0。依次读取
`docs/a.md`、`page.html`、`img/x.png`、`Makefile`、`.env`、`pic.svg`（全部 200，类型与场 2
一致）后：文件数仍为 7，`last_seq` 仍为 0。无 token `GET /` 返回 200
`text/html; charset=utf-8`，正文 `<html>static-fixture</html>`（27 字节）。

## 总判定

**全部 PASS（场 1–7）**。无 FAIL、无 BLOCKED；与场次手册的期望值无偏离。本 change 的 UAT
那一半验收通过，可进入归档 / 合入流程（其余门禁另行判定）。
