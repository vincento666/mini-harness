# Spec Delta: eval

## ADDED Requirements

### Requirement: 评测历史与回归视图

`history.py` MUST 聚合 `docs/verification/eval/` 下的 `report.json` 为 `history.json` 与单页 HTML；同一 commit 的多次运行 MUST 按 trial 聚合而不是重复计数；缺必需字段（`task` / `commit` / `success` / `config`）的报告 MUST 跳过并计数；`task` / `commit` 为非空字符串，`success` 为布尔，`config` 为对象（`config.label` 缺省 `default`）。该集合独立于 `run.py` 的 `REPORT_FIELDS`（后者只约束复核写入），history 只读聚合、不回写报告。安全 canary 的 `clean/` / `attack/` 子报告在存在同级合成报告时 MUST 跳过并计数；`config.label` 相同但 `break_harness` / `run_args` 不同的运行 MUST 视为不同配置。`--baseline <report>` MUST 输出成功率与成本差分，且 MUST 只作 advisory，不阻断任何流程。

#### Scenario: 同 commit 按 trial 聚合

- **WHEN** 同一 commit 有 3 份同任务报告
- **THEN** history 以 trial 数聚合，成功率不被重复计数放大

#### Scenario: 旧报告跳过并计数

- **WHEN** 历史目录里存在缺字段的旧报告
- **THEN** history 跳过它们并在摘要里给出 skipped 计数

#### Scenario: baseline 只 advisory

- **WHEN** 用 baseline 对比发现回退
- **THEN** 输出差分与提示，但退出码仍为 0
