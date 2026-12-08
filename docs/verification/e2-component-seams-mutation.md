# e2-component-seams — 变异测试

**日期**：2026-12-03　**范围**：`src/mini_harness/components.py` + `loop/turn_loop.py` 的组件调用点。
**全量口径**：`uv run pytest tests/test_components.py -q`（9 条判据）；四道门禁另跑一次全量。

## 结果

| # | 变异 | 改法 | 变红的测试 | 判定 |
|---|---|---|---|---|
| 1 | 伪替换：首装配绕过组件 | `env.components.context.assemble(events)` → `DefaultContextPolicy().assemble(events)` | `test_fake_context_policy_changes_assembly_without_turn_loop_branch`、`test_two_sessions_keep_their_own_components` | 杀死 |
| 2 | 漏改压缩后重装配 | 第二处装配改成默认策略 | `test_fake_context_policy_applies_after_compaction`（第三个 provider 调用缺哨兵） | 杀死 |
| 3 | 漏改溢出重试重折 | `components.context.assemble(reread)` → 默认策略 | `test_fake_context_policy_applies_on_overflow_retry` | 杀死 |
| 4 | 清单漏项 | `SessionComponents.payload()` 去掉 failure | `test_session_start_records_component_manifest` | 杀死 |
| 5 | 清单写路径 | 清单项追加 `path=/tmp/leak` | 同上（字段集合断言） | 杀死 |
| 6 | FailurePolicy 绕过 | overflow 判定改回直接比较 code | `test_fake_failure_policy_skips_retry_with_history`、`test_fake_failure_policy_disables_overflow_retry` | 杀死 |
| 7 | CompactionPolicy 绕过 | `summary_messages` 改调默认实现 | `test_fake_compaction_policy_controls_summary_request`（summary 请求里没有 FAKE-SUMMARY） | 杀死 |

## 语义等价改法（dud mutant，不计）

- 只把 `shadowed_range` 的调用改回默认实现：fake 与默认在该 fixture 上返回同一区间，摘要文本仍由注入的 `summary_messages` 生成，行为不变，属语义等价改法。真正的摘要接缝由 #7 覆盖。

## 还原确认

每个变异后都已还原；`uv run pytest tests/test_components.py -q` 回到 9 passed，`ruff` / `mypy` 回到基线。`git status` 无变异残留。

## 已知覆盖缺口

- 「两个会话共用模块级可变状态」无法用当前结构直接变异（默认策略是无状态 frozen dataclass）；若后续引入带缓存的策略，需补一条并发/顺序污染判据。
