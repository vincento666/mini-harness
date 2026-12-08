# mem3-memory-consolidation — 变异测试

**日期**：2026-12-04 · **基线**：`58512d9`（切片 1–3 与两条守卫测试已提交）· **跑法**：每次改坏一处实现后
跑全量 `uv run pytest -q`，再单独跑 `tests/test_memory_consolidation.py` 取失败测试名；每次还原后确认
`git diff --stat` 为空并回到 33 passed。

| # | 变异 | 改法 | 变红的测试 | 结果 |
|---|---|---|---|---|
| M1 | 证据不与日志比对 | `_evidence_failure` 的 `occurrences = sum(...)` 改成常量 `1` | `test_missing_evidence_rejects_the_whole_batch`、`test_evidence_must_appear_exactly_once`、`test_evidence_split_across_messages_is_not_a_match`、`test_model_response_is_not_evidence`、`test_compaction_summary_is_not_evidence`、`test_envelope_fields_are_not_evidence`、`test_every_tool_outcome_is_reachable`（7 failed） | 杀死 |
| M2 | 与整条 JSON 行比对而非 `content` | `_evidence_texts` 追加 `json.dumps(record.model_dump(...))` | `test_envelope_fields_are_not_evidence`（1 failed） | 杀死 |
| M3 | 把 `model/response` 放进证据池 | 允许集合加 `model/response` | `test_model_response_is_not_evidence`、`test_compaction_summary_is_not_evidence`（2 failed） | 杀死 |
| M4 | 操作失败后仍写前序结果 | `_apply_operations` 的 0 次分支返回 `(current, None)` | `test_replace_target_missing_rejects`、`test_remove_target_missing_rejects`、`test_second_operation_failure_leaves_first_unapplied`（3 failed） | 杀死 |
| M5 | 前后 digest 同源 | `before_digest` 改取 `_digest(updated)` | `test_success_appends_one_audit_line_with_digests`（1 failed） | 杀死 |
| M6 | 逐条动作也读会话日志 | 非 consolidate 分支插入 `read_events(session.log.path)` | `test_default_actions_do_not_read_the_log_at_all`（1 failed） | 杀死 |
| M7 | 把 compaction 摘要当原始流水 | 允许 `purpose == "compaction"` 的 `model/response` | `test_compaction_summary_is_not_evidence`（1 failed） | 杀死 |

**结论**：7 / 7 全杀；无存活变异。M2 的守卫测试是随本轮补的
`test_envelope_fields_are_not_evidence`（task 1.5），M6 的守卫是
`test_default_actions_do_not_read_the_log_at_all`（task 2.4）。
