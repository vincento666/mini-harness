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
mkdir -p "$work/ws2" "$work/other"
uv run python -m mini_harness.cli.main run -p 任务 --provider mock \
  --fixture "$work/fixture.json" --workspace "$work/ws2" \
  --session-dir "$work/ws/.sessions"
printf 'done\n' > "$work/ws2/out.md"
```

用同一个 `--session-dir`、但**不同的** `--workspace "$work/other"` 起第二个 host（新端口）：

```bash
PORT2=19572
uv run python -m mini_harness.cli.main host --http --port $PORT2 \
  --workspace "$work/other" --session-dir "$work/ws/.sessions" &
ENDED=$(curl -s -H "$AUTH" http://127.0.0.1:$PORT2/sessions | \
  python3 -c 'import json,sys; print([s["session_id"] for s in json.load(sys.stdin)["sessions"] if s["status"]=="ended"][0])')
curl -s -H "$AUTH" http://127.0.0.1:$PORT2/sessions/$ENDED/artifacts/out.md
```

**期望**：列表里有该已结束会话（`status=ended`）；工件返回 `done`。用不同 workspace 是因为
按 host 默认 workspace 解析的实现会读不到 `ws2`。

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
| 1 | 401 / 200 / 404 / 400 | | | |
| 2 | 文本与图片类型、三个头、HEAD 长度 | | | |
| 3 | 五条 400、缺失/目录 404、日志 403、不泄漏 | | | |
| 4 | 空路径 JSON 404 / 415 / 401 / 405 + Allow | | | |
| 5 | 已结束会话（不同 workspace）可列出且工件可读 | | | |
| 6 | 符号链接工作区根可读 | | | |
| 7 | 读工件零写入、静态回归 | | | |

## 判决规则

- 任一场 FAIL：本 change 不得归档、不得合入 `main`。
- 观察表必须由执行者填完；只写结论不写证据视为未完成。
- 需要人判断的只有壳内实际渲染观感；本 change 没有壳，**不需要人专场**。
