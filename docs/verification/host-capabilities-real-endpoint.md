# host-capabilities 真实端点检查

**日期**：2026-12-09。`--provider openrouter --model qwen/qwen4-35b-a3b`，loopback host，
另带 `--allow-auto-approval`、`MINIHNS_TEST_SECRET` 已知值与临时 `--workspace`。

## 观察

| 检查 | 实测 |
|---|---|
| `GET /health` 兼容面 | `protocol=1`、`features=["delta","chunks"]`；`capabilities` 追加在最后 |
| capabilities | `{allow_danger_full_access: false, allow_auto_approval: true, max_sessions: 4, queue_depth: 1, approval_timeout_seconds: 300}` |
| 类型 | 五字段全部 bool/int，`300` 是 int |
| 泄漏扫描 | 响应全文不含注入的 `MINIHNS_TEST_SECRET` 值与工作区绝对路径 |

## 结论

**通过**：真实端点进程下 `/health` 的 capabilities 与启动 flags 逐点相等，只含布尔与整数，
不带密钥、token 或工作区路径；`protocol` 与 `features` 未变。
