# team-write-scope-lease：变异测试（code-review W1 / W5 判据）

**日期**：2026-12-22。基线 `exp/agent-team-0.1.5@7b8e3eb`。

## 跑法

每个变异：改一处实现 → **只跑目标判据** → 记录红/绿 → 还原 → 跑整文件确认基线。命令与读数一一对应：

```bash
# 变异期：只跑被杀的那条判据
uv run --frozen pytest tests/test_write_scope_lease.py -q -k approved_write_blocked   # M1
uv run --frozen pytest tests/test_write_scope_lease.py -q -k without_a_session        # M4
uv run --frozen pytest tests/test_write_scope_lease.py -q -k bash_does_not            # M5

# 还原后：整文件基线
uv run --frozen pytest tests/test_write_scope_lease.py -q                             # 20 passed
```

## 结果

| # | 变异（改坏的样子） | 改法（文件:符号） | 变红的判据 | 读数 |
|---|---|---|---|---|
| M1 | 租约冲突返回漏掉 approval | `tools/dispatch.py::dispatch_tool_call` 的冲突 `DispatchOutcome` 去掉 `approval=approval` | `test_an_approved_write_blocked_by_a_lease_still_gets_its_response` | `1 failed, 19 deselected`（`approval/response` 0 条），exit 1 |
| M4 | 无会话也取租 | 同上：条件去掉 `context.session is not None`，owner 兜底 `"anonymous"` | `test_dispatch_without_a_session_takes_no_lease` | `1 failed, 19 deselected`（`DENIED_BY_FENCE != OK`），exit 1 |
| M5 | `bash` 也取租 | 同上：`raw_target = args.target_path() or "."` | `test_bash_does_not_take_a_lease` | `1 failed, 19 deselected`（执行段快照多出工作区根键），exit 1 |

三个变异都被对应判据杀死；还原后整文件 `20 passed`，确认 M1/M4/M5 的读数不是整文件跑法造成的假绿/假红。
