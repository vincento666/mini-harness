# team-write-scope-lease：变异测试

**日期**：2026-12-22。基线 `exp/agent-team-0.1.5@7b8e3eb`。

## 跑法

每个变异：改一处实现 → **只跑目标判据** → 记录红/绿 → 还原 → 跑整文件确认基线。命令与读数一一对应：

```bash
# 变异期：只跑被杀的那条判据
uv run --frozen pytest tests/test_write_scope_lease.py -q -k approved_write_blocked   # M1
uv run --frozen pytest tests/test_write_scope_lease.py -q -k "same_session or cancelled_write"  # M2
uv run --frozen pytest tests/test_write_scope_lease.py -q -k two_spellings            # M3
uv run --frozen pytest tests/test_write_scope_lease.py -q -k without_a_session        # M4
uv run --frozen pytest tests/test_write_scope_lease.py -q -k bash_does_not            # M5
uv run --frozen pytest tests/test_write_scope_lease.py -q -k conflict_is_a_result_word  # M6
uv run --frozen pytest tests/test_subagent.py -q -k child_write_sees                   # M7
uv run --frozen pytest tests/test_write_scope_lease.py -q -k waiting_write_runs        # M8
uv run --frozen pytest tests/test_write_scope_lease.py -q -k read_does_not_wait        # M9
uv run --frozen pytest tests/test_write_scope_lease.py -q -k queued_waiter             # M10
uv run --frozen pytest tests/test_write_scope_lease.py -q -k releasing_someone_elses   # M11
uv run --frozen pytest tests/test_write_scope_lease.py -q -k descendant_does_not_preempt  # M12
uv run --frozen pytest tests/test_write_scope_lease.py -q -k zero_wait_limit           # M13

# 还原后：整文件基线
uv run --frozen pytest tests/test_write_scope_lease.py tests/test_subagent.py -q       # 84 passed
```

## 结果

| # | 变异（改坏的样子） | 改法（文件:符号） | 变红的判据 | 变异期读数 |
|---|---|---|---|---|
| M1 | 租约冲突返回漏掉 approval | `tools/dispatch.py::dispatch_tool_call` 的冲突 `DispatchOutcome` 去掉 `approval=approval` | `test_an_approved_write_blocked_by_a_lease_still_gets_its_response` | `1 failed, 19 deselected`（`approval/response` 0 条） |
| M2 | 释放变 no-op | `session/delegation.py::WriteLeaseTable.release` 的 `if lease is not None and lease.owner == owner:` → `if False:` | `test_a_cancelled_write_still_releases_the_lease` | `1 failed, 1 passed, 18 deselected`（取消后第二次写被拒；同会话重写因 owner 匹配不受影响） |
| M3 | 键不做路径归一 | `tools/dispatch.py`：`lease_path = path_key(context.workspace, raw_target)` → `= raw_target` | `test_two_spellings_of_one_file_share_one_lock` | `1 failed, 19 deselected`（两种写法各拿一把锁，第二次 OK） |
| M4 | 无会话也取租 | 同上：条件去掉 `context.session is not None`，owner 兜底 `"anonymous"` | `test_dispatch_without_a_session_takes_no_lease` | `1 failed, 19 deselected`（`DENIED_BY_FENCE != OK`） |
| M5 | `bash` 也取租 | 同上：`raw_target = args.target_path() or "."` | `test_bash_does_not_take_a_lease` | `1 failed, 19 deselected`（第二路 bash 等满短上限被拒；判据已改为只看结果词） |
| M6 | 冲突写成围栏拒绝 | 同上：冲突 `DispatchOutcome` 加 `fence_code="SANDBOX_UNAVAILABLE"` | `test_a_conflict_is_a_result_word_and_the_turn_continues` | `1 failed, 19 deselected`（出现 `error/fence`，`stop_reason=FENCE_DENIED`） |
| M7 | 子会话拿新表 | `tools/subagent.py::_prepare`：`DelegationState(leases=parent.delegation.leases)` → `DelegationState()` | `test_a_child_write_sees_the_parents_lease_table` | `1 failed, 63 deselected`（子写 OK） |
| M8 | 有界等待变立即冲突 | `session/delegation.py::acquire` 的 `wait_for` 分片块 → 直接 `return LeaseConflict(...)` | `test_a_waiting_write_runs_after_the_holder_releases` | `1 failed, 19 deselected`（释放后仍被拒） |
| M9 | 读也取租 | `tools/dispatch.py`：条件去掉 `mutates and` | `test_a_read_does_not_wait_for_a_write` | `1 failed, 19 deselected`（读等待后被拒） |
| M10 | 过期不接管 | `session/delegation.py::acquire` 的 `if lease.expires_at <= now:` → `if False:` | `test_a_queued_waiter_takes_over_an_expired_lease_immediately` | `1 failed, 19 deselected`（等待者 1 s 超时未接管） |
| M11 | 释放不看 owner | `WriteLeaseTable.release`：`if lease is not None and lease.owner == owner:` → `if lease is not None:` | `test_releasing_someone_elses_lease_does_not_release_it` | `1 failed, 19 deselected`（别人的释放生效，随后获准） |
| M12 | 子抢占直接父 | `acquire` 在等待分支前加 `if lease.owner == parent:` 的抢占 | `test_a_descendant_does_not_preempt_an_ancestor` | `1 failed, 19 deselected`（子得到 `OK` 而非被拒） |
| M13 | 无界等待 | `acquire`：`deadline = time.monotonic() + LEASE_WAIT_SECONDS` → `float("inf")` | `test_a_zero_wait_limit_conflicts_without_waiting` | `1 failed, 19 deselected`（1 s 兜底 `wait_for` 触发，未产出结果词） |

**配对读数**：13 个变异退出码均为 1；逐一 `git checkout --` 还原后工作区干净，整文件 `tests/test_write_scope_lease.py` 为 `20 passed in 7.48s`，`tests/test_write_scope_lease.py tests/test_subagent.py` 为 `84 passed in 11.04s`。覆盖释放（含误放）、键归一、approval 配对、树内共享、有界等待、无界等待、读不取租、过期接管、父子抢占方向、冲突语义与 bash 不取租；无存活变异。

## Learning Gate（2026-12-22）

**结论：NO-PROMOTION。**

- 可执行类：分片轮询/过期接管、冲突路径的 approval 配对都已有执行器（上表 M1/M4/M5/M10 对应的判据与测试），规则不需要再写进 AGENTS。
- 判断类：本轮信号与 Active L-181（判据要能指认「删哪行会红」）、L-182（一条判据一个旋钮）同族，没有新增的常驻判断。
- 收件箱 15/15、全文 259/260 行，按「超 15 条先消化」的规矩本轮不硬塞新条目。
- 一次性：真实端点的模型名以 `/models` 为准、必须显式 `--proxy`（环境变量代理对 harness 无效），属环境细节，已记进 `team-write-scope-lease-real-endpoint.md`。

