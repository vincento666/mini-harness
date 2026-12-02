# e1-budget-cost — 变异测试

**日期**：2026-12-02　**范围**：`scripts/eval/run.py` 的 budget / 价格表 / 每成功成本 / compare cheaper 路径。
**判据**：每个变异必须被至少一条测试杀死；还原后回到基线（全量 `scripts/eval/tests` 通过）。

## 变异记录

| # | 变异 | 改法 | 变红的测试 | 结果 |
|---|---|---|---|---|
| 1 | budget 不信 `session/start` | `budget_for` 的 `max_steps` 固定为 `6` | `test_budget_reflects_effective_run_args`（断言 4，读到 6） | 杀死 |
| 2 | 价格表不生效 | `run_task` 里把 `price` 固定为 `None` | `test_price_table_estimates_cost_and_per_success`（`cost_source` 从 `price_table` 退回 `tokens_only`） | 杀死 |
| 3 | 每成功成本直接除 | summary 的 `denominator = max(successes, 1)` → `successes` | `test_summary_cost_per_success_with_zero_successes`（`ZeroDivisionError`） | 杀死 |
| 4 | 缺 budget 键不报错 | `budget_problem` 的缺失字段元组清空 | `test_budget_problem_detects_missing_keys`（null 检查触发 `KeyError`；等价于检查失效） | 杀死 |

## 基线

- 变异前 `uv run pytest scripts/eval/tests -q`：59 passed。
- 补上 `test_summary_cost_per_success_with_zero_successes` 后：60 passed。
- 每个变异后都先确认目标测试变红，再用 `Edit` 还原；最终 `git status --short -- scripts/eval` 只剩本 change 的预期修改，全量测试回到 60 passed。
