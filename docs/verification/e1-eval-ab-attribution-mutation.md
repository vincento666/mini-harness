# e1-eval-ab-attribution 变异测试

- 日期：2026-12-02
- 基线：`d3285a9`（A/B 对比与归因实现），工作区 `src/` 与 `scripts/eval/` 干净
- 命令：`uv run python -m pytest scripts/eval/tests/test_runner.py -q`（基线 20 passed）
- 判据：每个变异至少被一条测试杀死；还原后回到 20 passed

## 变异与结果

| # | 变异 | 改法 | 哪些测试变红 | 结果 |
|---|---|---|---|---|
| 1 | 配置不落报告 | `run_task` 里把 `config` 硬编码成 `{"label": "default", "run_args": []}` | `test_config_label_and_run_args_are_recorded`、`test_compare_reports_attribution`（2 failed / 18 passed） | 杀死 |
| 2 | 不可比不拒 | `compare_reports` 的 `task/split/mode` 校验条件改成 `if False:` | `test_compare_rejects_mismatched_reports`（1 failed / 19 passed） | 杀死 |
| 3 | 归因方向反转 | `pick_winner` 的返回从 `"a" if left < right else "b"` 改成 `"b" if left < right else "a"` | `test_compare_attribution_direction`（1 failed / 19 passed） | 杀死 |

## 还原确认

三个变异逐个还原后 `git diff -- scripts/eval/run.py` 为空，`pytest scripts/eval/tests/test_runner.py -q` 回到 20 passed。

## 观察

- 变异 1 同时被「字段值」判据与「compare 读取 config」判据杀死，说明配置身份在单跑与对比两条路径都有守。
- 变异 2 只被一条测试守；该测试同时断言非 0、stderr 含 `task`、无产物，属于契约三条都钉住的判据。
- 变异 3 只被方向判据杀死，未发现存活变异；本轮无「覆盖缺口需补测试」的情况。
