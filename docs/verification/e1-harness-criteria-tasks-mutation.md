# e1-harness-criteria-tasks — 变异测试

**日期**：2026-12-02　**范围**：`scripts/eval/criteria.py` 的规则求值与 `run.py` 的分层判定 / 坏开关。
**判据**：每个变异必须被至少一条测试杀死；还原后全量 `scripts/eval/tests` 回到 73 passed。

## 变异记录

| # | 变异 | 改法 | 变红的测试 | 结果 |
|---|---|---|---|---|
| 1 | `min` 计数失效 | `criteria.py` 的条数判断改成 `< 0` | `test_criteria_event_min_counts_records` | 杀死 |
| 2 | 并发判据恒真 | `max_concurrency_at_least` 改成与 `0` 比较 | `test_criteria_max_concurrency_at_least` | 杀死 |
| 3 | 非法 check JSON 不报错 | `run_task` 的 `invalid_harness` 分支 `return 2` → `return 0` | `test_invalid_check_json_invalidates_report` 等 3 条 | 杀死 |
| 4 | 坏开关不生效 | `run_task` 的 `broken` 固定 `False` | `test_break_harness_turns_only_that_criterion_red` | 杀死 |

## 基线

- 变异前：73 passed（含 `config.break_harness` 可追溯性修复后的回归）。
- 每次变异先确认目标测试变红，再用 `Edit` 还原；最终 `git status --short -- scripts/eval` 只剩本 change 的预期修改，全量测试回到 73 passed。
