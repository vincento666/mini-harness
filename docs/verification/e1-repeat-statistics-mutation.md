# e1-repeat-statistics — 变异测试

**日期**：2026-12-02　**范围**：`scripts/eval/run.py` 的统计与 summary compare 路径。
**判据**：每个变异必须被至少一条测试杀死；存活即覆盖缺口。还原后回到基线（全量 `scripts/eval/tests` 通过）。

## 变异记录

| # | 变异 | 改法 | 变红的测试 | 结果 |
|---|---|---|---|---|
| 1 | 配对差值方向取反 | `paired_bootstrap_delta` 里 `b - a` → `a - b` | `test_compare_summaries_detects_ten_point_difference`（`ci_low` 变成 -0.1675，不再 > 0） | 杀死 |
| 2 | CI 百分位上下界互换 | `low` 取 0.975、`high` 取 0.025 | `test_compare_summaries_a_equals_b_ci_contains_zero`（读到 `ci_low=0.3 > 0`） | 杀死 |
| 3 | `pass^k` 漏算「全过」组 | `all(...)` → `any(...)` | `test_pass_metrics_counts_full_groups`（0.5 变成 1.0） | 杀死 |
| 4 | 缺 CI 的 summary 不再被拒 | 缺失字段检查的字段元组清空 | `test_compare_rejects_summary_without_ci`（退出码 0，仍产出 compare.json） | 杀死 |

## 基线

- 变异前 `uv run pytest scripts/eval/tests -q`：53 passed。
- 补上 `test_pass_metrics_counts_full_groups` 后：54 passed。
- 每个变异后都先确认目标测试变红，再用 `Edit` 还原；最终 `git status --short -- scripts/eval` 只剩本 change 的三个预期修改（`run.py`、`tests/test_runner.py`、`README.md`），全量测试回到 54 passed。
