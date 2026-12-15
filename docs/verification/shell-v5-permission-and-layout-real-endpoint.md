# shell-v5-permission-and-layout：真实端点验收

- 日期：2026-12-15
- 端点：OpenRouter（`qwen/qwen4-35b-a3b`，真实网络，非 fixture）
- 宿主：`uv run minihns host ... --allow-auto-approval --allow-danger-full-access`，密钥走 `OPENROUTER_API_KEY`
- 驱动：进程外 HTTP 客户端（`POST /sessions` → `POST /sessions/{id}/permission` → `POST /sessions/{id}/messages`），逐轮读 session 日志

## 场次与观察

| 场 | 操作 | 观察 | 判决 |
|---|---|---|---|
| R1 | 建会话（`workspace-write` + `ask`）后立刻切到 `read-only` + `ask`，要求模型调用 `write` 建 `demo.md` | 端点回 `{"sandbox":"read-only","approval":"ask"} applies next_turn`；该轮 `turn/start` 记 `read-only ask`；`tool/result.outcome = DENIED_BY_FENCE`，内容是「read-only 档位不许可会改动的操作：demo.md」 | PASS |
| R2 | 切到 `workspace-write` + `auto`，再要求调用 `write` | `tool/result.outcome = OK`（「写了 demo.md（2 个字符）」），没有审批条、没有 `approval/*` 事件，文件真实落盘 | PASS |
| R3 | 切到 `danger-full-access` + `auto`，要求改写 `demo.md` | 该轮 `turn/start` 记 `danger-full-access auto`；`tool/result.outcome = OK`；本轮没有任何 `approval/*`；文件内容变成 `hi there` | PASS |

原始输出（节选）：

```
switch -> {'sandbox': 'read-only', 'approval': 'ask'} applies next_turn
read-only tool result: {"outcome": "DENIED_BY_FENCE", "content": "read-only 档位不许可会改动的操作：demo.md"}
turn1 axes: read-only ask
switch -> {'sandbox': 'workspace-write', 'approval': 'auto'} applies next_turn
workspace-write+auto tool result: {"outcome": "OK", "content": "写了 demo.md（2 个字符）"}
switch -> {'sandbox': 'danger-full-access', 'approval': 'auto'} applies next_turn
turn3 axes: danger-full-access auto
mode after full: hi there
RESULT {"read_only_denied": true, "wrote_after_switch": true, "full_no_approval": true, "rows": 5}
```

## 观察到的模型波动（不影响判据）

- `qwen/qwen4-35b-a3b` 偶尔只回文本、不调用工具；脚本对每次要求最多重发 5 次，判据只认本轮的 `tool/result`。
- `workspace-write` + `ask` 下无人值守会走到 `DENIED_BY_APPROVAL`（超时拒绝），因此 R2 用 `auto` 演示「审批轴也真的变了」。
- 结论：两条轴在真实端点上各自独立生效——只读拒绝写入、放开沙箱后可写、`auto` 省掉审批。
