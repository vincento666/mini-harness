# e1-container-resources — 变异测试

**日期**：2026-12-02　**范围**：`scripts/eval/tb2_docker.py` 的 env / 资源倍率 / infra 隔离。
**判据**：每个变异必须被至少一条测试杀死；还原后 `scripts/eval/tests` 回到 97 passed。

## 变异记录

| # | 变异 | 改法 | 变红的测试 | 结果 |
|---|---|---|---|---|
| 1 | infra 错误当普通失败 | `write_infra_report` 的 `return 3` → `return 0` | `test_main_marks_missing_docker_as_infra` 等 3 条（`assert 0 == 3`） | 杀死 |
| 2 | digest 漏采 | `env["image_digest"] = digest` → `None` | `test_main_reports_env_and_digest_on_normal_path` | 杀死 |
| 3 | 3x 倍率失效 | `multiplier = 3 if … else 1` → `1` | `test_resource_limits_and_run_args_scale_3x`（2.0 ≠ 6.0） | 杀死 |
| 4 | summary 不标红 | `aggregate_reports` 的 `infra_red` 固定 `False` | `test_aggregate_reports_counts_infra_errors` | 杀死 |

## 基线

- 变异前：97 passed。
- 每次变异先确认目标测试变红，再用 `Edit` 还原；最终全量 97 passed。
