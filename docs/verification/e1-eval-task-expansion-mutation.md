# e1-eval-task-expansion — 变异测试（2026-12-02）

- 基线：`uv run pytest scripts/eval/tests -q` → **34 passed**。
- 方法：每次只改坏一处实现，跑全量 eval 测试，记录哪些测试变红；还原后确认回到基线。
- 结论：**6 个变异全部被杀**；无存活变异。发现的测试缺口见文末。

| # | 变异 | 改法 | 哪些测试变红 | 结论 |
|---|---|---|---|---|
| M1 | 思考块不进 Reasoning | `block.get("type") != "reasoning"` → `!= "text"` | `test_report_separates_final_answer_from_reasoning` | 杀死 |
| M2 | 无人值守也自动批准 | `run_command` 无条件追加 `--yes` | `test_task_meta_auto_approve_false_records_unavailable`、`test_new_feedback_tasks_mock` | 杀死 |
| M3 | 审批不可用计成拒绝 | `UNAVAILABLE` 分支改为 `denials += 1` | 同上两条 | 杀死 |
| M4 | success_rate 不除以样本数 | `round(successes / len(reports), 3)` → `round(successes, 3)` | `test_repeat_writes_summary_with_variance`（`assert 3 == 1.0`） | 杀死 |
| M5 | 压缩摘要的 usage 计入峰值上下文 | 去掉 `and not payload.get("purpose")` | `test_summarize_log_counts_usage_and_ignores_compaction_provider_call`（`assert 10029 == 30`） | 杀死 |
| M6 | meta 的 `run_args` 不传给 CLI | `command += list(meta.get("run_args") or [])` → `command += []` | `test_new_feedback_tasks_mock`（`long-context-audit` 无压缩，`compaction_count=0`） | 杀死 |

## 测试缺口（已记入 lessons）

- M6 没有被 `test_task_meta_run_args_are_appended` 杀死：那条测试只核报告里的 `config.run_args` 回显，没有验证实际 argv。真正兜住它的是长上下文任务的压缩判据。后续 change 里 meta 参数类判据应至少断言一次「实际生效值」而不只是回显。
- M2/M3 的失败信息里曾出现 check.py 的 `NameError`，说明审批任务在「意外通过」时 check 的报错不够可读；不影响杀死结论，但后续可把 check 的断言顺序调成先判文件、再判事件。

## 还原确认

- `git diff -- scripts/eval` 为空；`uv run pytest scripts/eval/tests -q` → **34 passed**。
