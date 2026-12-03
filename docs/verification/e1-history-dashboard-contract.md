# e1-history-dashboard — 验证契约

**日期**：2026-12-03

## 目标

把散落在 `docs/verification/eval/**/report.json` 的评测结果聚合成一份可看趋势的 `history.json` 与单页 HTML，并支持一个只提示不阻断的 baseline 差分。

## 可观察行为

1. `history.py --root <dir> --out <dir>` 扫描全部 `report.json`，产出 `history.json` 与 `index.html`，按任务 / commit / 配置三种维度可读。
2. 同一 `(commit, task, config)` 的多次运行按 trial 聚合：成功率 = 成功 trial / trial 数，不按报告份数放大。
3. 缺必需字段（`task` / `commit` / `success` / `config`）的报告被跳过并在 `summary.skipped_reasons` 计数；安全 canary 的合成报告存在时，`clean/` / `attack/` 子报告不再计 trial。
4. `--baseline <report.json>` 输出成功率（pp）与平均成本差分；检出回退时退出码仍为 0。
5. 页面显示天花板效应（trial ≥ 2 且全过）与 infra 错误占比。

## 判据

| 行为 | 判据 | 证据 |
|---|---|---|
| 1 | 真实根目录生成后 `by_task` / `by_commit` / `by_config` 非空，HTML 三张表存在 | `docs/verification/e1-history-dashboard-real-endpoint.md` |
| 2 | 同 commit 3 份报告 → `trials=3`、`success_rate=0.6667`、`by_commit` 1 行 | `test_same_commit_runs_aggregate_as_trials`；UAT 场次 2 |
| 3 | 缺字段 4 份 → `skipped=4` 且原因分组正确；安全子报告 2 份 → `security_subreport=2` | `test_old_reports_without_required_fields_are_skipped_and_counted`、`test_security_subreports_are_not_counted_twice` |
| 4 | 回退样例 `regressed=true` 且进程退出 0，HTML 含「回退，仅提示，不阻断」 | `test_baseline_regression_is_advisory_and_exit_zero`；UAT 场次 3 |
| 5 | `ceiling` 只含 trial ≥ 2 且全过的任务；`infra.rate` 按 trial 数计算 | `test_ceiling_and_infra_are_reported` |

## 坏法清单（变异种子）

1. 按报告路径分组，同 commit 的 3 次运行变成 3 组（重复计数）。
2. `skipped` 只数原因种数、不数报告份数（漏计）。
3. baseline 回退时返回非 0（把 advisory 变成门禁）。
4. 成功率用 `successes` 不除 trial 数（数值放大）。
5. 天花板效应去掉 trial ≥ 2 门槛（把单次运行当饱和）。
6. 合成安全报告与 `clean/`、`attack/` 子报告一起计 trial（同一次运行算 3 次）。
7. 配置只按 `label` 分组，`run_args` 不同的臂被合并。

## 不验什么

- 不新增/修改 `report.json` 格式，不重跑模型。
- 不做公开榜单、跨项目对比、数据库或 Web 服务。
- 不把 baseline 差分接入 CI 或作为归档门禁。
- 不判定 `-dirty` 工作区与干净 commit 的可比性。
