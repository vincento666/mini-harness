# e1-history-dashboard — 变异测试

**日期**：2026-12-03　**范围**：`scripts/eval/history.py`。
**全量口径**：本 change 的实现全在 `scripts/eval`，不被 `tests/` 覆盖，因此每个变异的“全量测试”指 `uv run pytest scripts/eval/tests -q`（四道门禁只覆盖 `src` / `tests`，不适用）。

## 结果

| # | 变异 | 改法 | 变红的测试 | 判定 |
|---|---|---|---|---|
| 1 | 重复计数 | `by_commit` 按 `path` 分组（每份报告一组） | `test_same_commit_runs_aggregate_as_trials`（`3 != 1`） | 杀死 |
| 2 | skipped 漏计 | `sum(skipped.values())` → `len(skipped)`（只数原因种数） | `test_old_reports_without_required_fields_are_skipped_and_counted`（`3 != 4`）、`test_security_subreports_are_not_counted_twice`（`1 != 2`） | 杀死 |
| 3 | baseline 变成门禁 | 回退时 `main` 返回 1 | `test_baseline_regression_is_advisory_and_exit_zero`（`1 != 0`） | 杀死 |
| 4 | 成功率重复放大 | `successes / trials` → `successes` | 同 commit 聚合、天花板两个测试（`2 != 0.6667` 等） | 杀死 |
| 5 | 天花板漏 trial 门槛 | 去掉 `trials >= 2` | `test_ceiling_and_infra_are_reported` | 杀死 |

## 还原确认

每个变异后都已用 Edit 还原到原文；跑 `uv run pytest scripts/eval/tests -q` 回到基线（132 passed）。评审后补了「安全子报告去重」「run_args 区分配置」「HTML 文案」三条判据，五个变异在 7 条 history 判据上全部重跑确认仍被杀死。`git status` 只包含本 change 的预期改动，无变异残留。

## 未覆盖的语义等价改法（dud mutant）

- 把 `by_task` / `by_config` 的排序从字典序换成插入序：输出集合相同，只在多值并列时改变行序，不构成可观察语义差异。
- 把 `round(..., 4)` 的小数位从 4 改成 6：只改显示精度，不改判据表达的成功/失败。
