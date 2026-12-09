# host-protocol-freeze：UAT 场次与观察表（骨架）

**性质**：ADR-0025 / ADR-0050 的第三半验收。执行者与判决者都 MUST 不是实现者；本文件在 propose 时立骨架，apply 后由独立代理填观察表。**观察表没填完不得归档、不得合入 main。**

**环境**：本机 loopback；mock provider；临时目录；静态资源默认关闭。除场 5 是文档/清单对读外，其余都跑真实 host 子进程。

**通用约定**：除 `/health`、`OPTIONS` 与静态豁免外，**每个请求都带** `Authorization: Bearer $MINIHNS_HOST_TOKEN`；会话 id 一律用 32 位十六进制（不存在的用 `00000000000000000000000000000000`）；「错方法」只用 `PUT`/`PATCH`，不把 `OPTIONS`/`HEAD` 当错方法。

## 场 0：夹具与启动

```bash
work=$(mktemp -d)
mkdir -p "$work/ws" "$work/sessions"
printf '[{"content":"收到","finish_reason":"stop"}]' > "$work/fixture.json"
export MINIHNS_HOST_TOKEN="uat-proto-token-$(printf 'x%.0s' {1..32})"
AUTH="Authorization: Bearer $MINIHNS_HOST_TOKEN"
PORT=19593
uv run python -m mini_harness.cli.main host --http --port $PORT \
  --provider mock --fixture "$work/fixture.json" \
  --workspace "$work/ws" --session-dir "$work/sessions" &
# 收尾：kill %1; rm -rf "$work"
```

## 场 1：端点与方法表

带 `$AUTH` 逐条请求冻结清单（不存在的 32 位会话 id）：
`GET /health`、`GET /sessions`、`GET /sessions/000…0`、`DELETE /sessions/000…0`、`POST /sessions/000…0/messages`、`POST …/commands`、`POST …/cancel`、`POST …/resume`、`POST …/approvals/x`、`POST …/questions/x`、`GET …/projections/todos`、`GET …/events`、`GET …/history/events`、`GET …/artifacts/x`、`GET /commands`。
**期望**：每个路径都存在；会话路由是 404 且 JSON `error.code` 属于预期码（多为 `SESSION_NOT_FOUND`），不是 `text/plain` 的 route-missing；对 `GET /sessions`、`GET /health` 发 `PUT`/`PATCH` 是 405 且 `Allow` 含 GET。

## 场 2：鉴权先于路由

不带任何 Authorization：`GET /sessions`、`GET /protocol`。
**期望**：两者都是 401 JSON `UNAUTHORIZED`（不泄漏路径是否存在）。

## 场 3：OPTIONS 与 HEAD 例外

`OPTIONS /protocol`（无 Bearer）；`HEAD /health`、`HEAD /sessions`。
**期望**：OPTIONS 是 204；两个 HEAD 都是 200。

## 场 4：创建与只读入口

`POST /sessions` body `{"workspace": 123}`；随后 `GET /sessions`；`GET /commands`。
**期望**：POST 是 400 `INVALID_ARGUMENT` 且会话计数不变；两个 GET 是 200。

## 场 5：health 形状与 capabilities

`GET /health`（免 Bearer）。
**期望**：键顺序 `protocol, sessions, features, capabilities`；`protocol` 是整数 1；`features == ["delta","chunks"]`；`sessions` 是整数；capabilities 恰五键、值只 bool/int。

## 场 6：未知道路与静态关闭

带 `$AUTH`：`GET /protocol`、`GET /sessions/000…0/log`、`GET /assets/nope.js`。
**期望**：三者都是 404，正文为 `text/plain`、不含 `"error"` 信封、不含日志内容；`/assets/nope.js` 不回退 `index.html`。不带 Bearer 时前两者应是 401（与场 2 同口径）。

## 场 7：规格 ↔ 测试清单 ↔ 路由注册三方对读

对读 `specs/host-protocol/spec.md` 的端点表、`tests/test_cli_host_protocol_surface.py` 的字面清单、`src/mini_harness/cli/host.py` 的 `router.add_*` 注册。
**期望**：三方路径/方法逐条一致；任何一侧多一条或少一条都记 FAIL 并指出位置。

## 场 8：版本规则五处对读

对读 `proposal.md` §2、`design.md` §4、`docs/adr/0060-freeze-host-protocol-v1.md`、`specs/host-protocol/spec.md`「协议版本策略」与 `verification-contract.md` §版本规则。
**期望**：加法/破坏性两栏与「同时命中取破坏性」逐条语义一致（ADR 为压缩改写）；「新增 durable 事件类型 = 破坏性」五处同口径；失败即 FAIL 并指出冲突句。

## 场 9：既有帧与错误码回归

跑 `tests/test_cli_host*.py`、`tests/test_cli_commands.py`、`tests/test_event_*.py`、`tests/test_session_stream*.py`、`tests/test_host_*.py`。
**期望**：全绿；本 change 不改运行时，帧与 health 行为不变。

## 需人场次

无（全部可代跑）。场 7、8 是文档/清单对读，也由独立代理执行。

## 观察表（待填）

| 场 | 执行者 | 判决（PASS / PWF / FAIL / SKIP） | 证据路径 | 备注 |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |
| 6 | | | | |
| 7 | | | | |
| 8 | | | | |
| 9 | | | | |
