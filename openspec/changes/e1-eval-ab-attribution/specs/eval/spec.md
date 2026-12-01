# Spec Delta: eval

## ADDED Requirements

### Requirement: 同任务 A/B 与描述性归因

runner SHALL 让每次运行记录配置身份：`--config-label`（默认 `default`）与可重复的 `--run-arg`（原样追加给 `minihns run`）MUST 进入报告的 `config` 字段。runner SHALL 提供 `--compare A B`，读取两份报告并写出 `compare.json` / `compare.md`；产物 MUST 逐指标给出两侧值与差值，并给出更快、更省、更稳三项归因。`--compare` MUST 要求两侧 `task` / `split` / `mode` 相同，否则以非 0 退出；产物 MUST 标记 `samples_per_side=1` 且 MUST 声明归因是描述性的、非统计显著。

#### Scenario: 配置写进报告

- **WHEN** 以 `--config-label B --run-arg=--max-steps=4` 跑一次 mock
- **THEN** `report.json.config.label` 为 `B`，`config.run_args` 含 `--max-steps=4`

#### Scenario: 对比产出归因

- **WHEN** 对同一任务、同一模式的两份报告运行 `--compare`
- **THEN** `compare.json` 含逐指标差值与 `faster` / `cheaper` / `stabler` 三项归因，`samples_per_side` 为 1

#### Scenario: 不可比被拒

- **WHEN** 两份报告的 `task` 或 `mode` 不同
- **THEN** `--compare` 以非 0 退出并说明哪一项不一致，不写对比产物
