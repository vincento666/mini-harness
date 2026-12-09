# host-capabilities：UAT 场次与观察表（骨架）

**性质**：ADR-0025 / ADR-0050 的第三半验收。执行者与判决者都 MUST 不是实现者；本文件在 propose 时立骨架，apply 后由独立代理填观察表。**观察表没填完不得归档、不得合入 main。**

**环境**：本机 loopback；mock provider；临时目录；两组启动（默认 flags / 带 `--allow-auto-approval`）；另备改动前基线 host 二进制或基线响应 fixture 用于兼容逐点对比。

## 场 0：夹具与启动

```bash
work=$(mktemp -d)
printf '[{"content":"收到","finish_reason":"stop"}]' > "$work/fixture.json"
export MINIHNS_HOST_TOKEN="uat-cap-token-$(printf 'x%.0s' {1..32})"
export MINIHNS_TEST_SECRET="known-canary-secret-value-001"
PORT=19592
uv run python -m mini_harness.cli.main host --http --port $PORT \
  --provider mock --fixture "$work/fixture.json" \
  --workspace "$work/ws" --session-dir "$work/sessions" &
```

## 场 1：默认 capabilities

`GET /health`（免 Bearer）。
**期望**：`capabilities == {allow_danger_full_access:false, allow_auto_approval:false, max_sessions:4, queue_depth:1, approval_timeout_seconds:300}`；`approval_timeout_seconds` 为整数 300（非 300.0）。

## 场 2：allow 开关正反向

带 `--allow-auto-approval` 重启后 `GET /health`；再回默认 flags 重启。
**期望**：前者 `allow_auto_approval:true` 且 `allow_danger_full_access:false`；后者两布尔均 false；其余三字段不变。

## 场 3：附加兼容

只读 `protocol`/`features`/`sessions` 的客户端流程对改动前后响应做逐点对比。
**期望**：三字段名/值/顺序逐点相等；忽略 capabilities 的旧客户端兼容判断不红。

## 场 4：泄漏扫描

响应全文扫描注入的已知密钥值（`MINIHNS_TEST_SECRET`）、token、`--workspace` 绝对路径形态。
**期望**：三者均不出现；capabilities 值类型仅 bool/int。

## 场 5：陈旧缓存与重读

换配置重启（改 allow flag）后，模拟壳「启动读一次 + 重连重读」：两次 `GET /health`。
**期望**：重读拿到新值；绕过 UI 直接发非法请求仍被服务端 4xx 拒（事前预判不替代强制拒绝）。

## 需人场次

无（全部可代跑）。

## 观察表（待填）

| 场 | 执行者 | 判决（PASS / PWF / FAIL / SKIP） | 证据路径 | 备注 |
|---|---|---|---|---|
| 1 | independent-agent | PASS | `/tmp/a5-uat-run/s1-health.json` | 默认 flags，loopback mock host；`capabilities` 恰为 `{allow_danger_full_access:false, allow_auto_approval:false, max_sessions:4, queue_depth:1, approval_timeout_seconds:300}`；`approval_timeout_seconds` 经 `json.loads` 后 `type is int`（值 300）。 |
| 2 | independent-agent | PASS | `/tmp/a5-uat-run/s2-auto-health.json`、`/tmp/a5-uat-run/s2-danger-health.json` | `--allow-auto-approval`：auto=true、danger=false；`--allow-danger-full-access`：danger=true、auto=false；两次其余三字段均为 4 / 1 / 300。 |
| 3 | independent-agent | PASS | `/tmp/a5-uat-run/s1-health.json` | `protocol == 1`、`features == ["delta","chunks"]`、`sessions` 为 int 0；`list(json.loads(...)) == ["protocol","sessions","features","capabilities"]`，键顺序未变。 |
| 4 | independent-agent | PASS | `/tmp/a5-uat-run/s4-health.json` | 启动前注入 `MINIHNS_TEST_SECRET=known-canary-secret-value-001`；响应全文不含 canary、不含 `MINIHNS_HOST_TOKEN` 值、不含 `--workspace` 绝对路径（原样与 resolve 后均查）；capabilities 值类型仅 bool/int（bool×2、int×3）。 |
| 5 | independent-agent | PASS | `/tmp/a5-uat-run/s5-health-0.json`、`-1.json`、`-2.json`、`/tmp/a5-uat-run/s5-auto-health.json` | 同进程连续 3 次 `/health` capabilities 恒等；SIGTERM 后带 `--allow-auto-approval` 重启，同字段变 true、其余不变；`POST /sessions` 无 Bearer → 401，错误 token → 401，服务端强制拒绝生效。 |
| 6 | independent-agent | SKIP | `/tmp/a5-uat-run/s6-host-help.txt` | 依赖后续 change `host-approval-timeout`；当前 `host --help` 无 `--approval-timeout`，未伪造执行。`approval_timeout_seconds=0` 的字段语义已有单元判据：`tests/test_cli_host_capabilities.py::test_capabilities_report_zero_timeout_as_infinite`（实测 1 passed）。 |

**总结论**：场 1–5 全部 PASS，场 6 因 `--approval-timeout` 未落地记 SKIP（依赖 `host-approval-timeout`）；本 change 的 UAT 观察表已完成，无 FAIL / PWF。

## 场 6：审批超时 0 = 无限（`host-approval-timeout` 落地后启用）

以 `--approval-timeout 0` 启动，取 `/health`，并触发一次需审批的 `write`。
**期望**：`approval_timeout_seconds == 0`；审批接管条显示正计时 + 「无限等待」+ 取消入口；超过 300s 仍不塌 `UNAVAILABLE`；SSE 连接有心跳、不被反代 1h 掐断（本次可缩短 read timeout 复现）；第二条消息 429 `SESSION_BUSY` 且 UI 提示「等待审批中」。
**未落地前**：SKIP，并记明依赖 change。
