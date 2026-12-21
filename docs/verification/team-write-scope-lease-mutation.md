# team-write-scope-lease：变异测试（code-review W1 判据）

**日期**：2026-12-22。基线 `exp/agent-team-0.1.5@7b8e3eb`。

## 跑法

```bash
# 改一处实现 → 跑 W1 判据 → 记录 → 还原
uv run --frozen pytest tests/test_write_scope_lease.py -q -k approved_write_blocked
```

## 结果

| # | 变异（改坏的样子） | 改法（文件:符号） | 变红的判据 | 退出码 |
|---|---|---|---|---|
| M1 | 租约冲突返回漏掉 approval | `tools/dispatch.py::dispatch_tool_call` 的冲突 `DispatchOutcome` 去掉 `approval=approval` | `test_an_approved_write_blocked_by_a_lease_still_gets_its_response`：`approval/response` 0 条（期望 1 条） | 1 |

还原后同一条判据转绿（`20 passed`），确认这条判据真能杀死「冲突路径漏 approval」。
