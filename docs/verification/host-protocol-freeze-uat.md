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
| 1 | independent-agent | PASS | `/tmp/freeze-uat-OuEeZo/ev/scene1/output.txt` | 16 条会话/全局路由 + `artifacts` 与 `artifacts/` 变体全部命中：`/health`、`/sessions`、`/commands` 200；会话路由 404 且为 JSON `SESSION_NOT_FOUND`（artifacts 两条为固定 404 `ARTIFACT_NOT_FOUND`）；PUT/PATCH 对 `/health`、`/sessions` 均 405，`Allow` 含 GET。 |
| 2 | independent-agent | PASS | `/tmp/freeze-uat-OuEeZo/ev/scene2/output.txt` | 无 Bearer 的 `GET /sessions`、`GET /protocol` 均 401 JSON `UNAUTHORIZED`，不泄漏路径存在性。 |
| 3 | independent-agent | PASS | `/tmp/freeze-uat-OuEeZo/ev/scene3/output.txt` | `OPTIONS /protocol`（无 Bearer）204；`HEAD /health` 200；`HEAD /sessions` 200。 |
| 4 | independent-agent | PASS | `/tmp/freeze-uat-OuEeZo/ev/scene4/output.txt` | `POST /sessions {"workspace":123}` → 400 `INVALID_ARGUMENT`；会话计数 0→0 不变；`GET /commands` 200。 |
| 5 | independent-agent | PASS | `/tmp/freeze-uat-OuEeZo/ev/scene5/output.txt` | 键顺序 `protocol,sessions,features,capabilities`；`protocol` 为 int `1`；`features == ["delta","chunks"]`；`sessions` 为 int；`capabilities` 恰五键且值只 bool/int；七项断言全 PASS。 |
| 6 | independent-agent | PASS | `/tmp/freeze-uat-OuEeZo/ev/scene6/` | 先建会话并发消息轮询到 idle（日志 5994 B，含 `session/start`）；带 Bearer 的 `/protocol`、`/sessions/<id>/log`、`/assets/nope.js` 均 404 `text/plain`，无 `"error"` 信封、无日志内容、无 index 回退；无 Bearer 的前两者 401 JSON。 |
| 7 | independent-agent | PASS | `/tmp/freeze-uat-OuEeZo/ev/scene7/{analysis,registrations,test_list,spec_list,head_probe}.txt` | 规格清单（16 组）、测试硬编码清单、`host.py` 注册三方路径/方法无多无少；两条覆盖范围说明（非差异）：`POST /sessions` 未入清单但由非法体 400 探针证明注册；HEAD 仅两条显式判据、黑盒抽检其余 GET 路由均非 405。 |
| 8 | independent-agent | PASS | `/tmp/freeze-uat-OuEeZo/ev/scene8/analysis.txt` | proposal §2、design §4、ADR-0060、规格「协议版本策略」、contract §版本规则 五处：加法/破坏性两栏、「新增 durable 事件类型 = 破坏性」、「同时命中取破坏性」逐条语义一致；ADR 为压缩改写，无冲突句。 |
| 9 | independent-agent | PASS | `/tmp/freeze-uat-OuEeZo/ev/scene9/output-unsandboxed.txt`（沙箱首跑记录 `output.txt`） | 235 passed，退出码 0；沙箱首跑仅 4 个 `test_host_approval` 用例因禁止写 `~/.mini-harness` 失败，关闭沙箱复跑全绿。 |

**总结论**：9 场全部 PASS，`host-protocol-freeze` 的 UAT 验收通过，可进入归档/合入流程。
