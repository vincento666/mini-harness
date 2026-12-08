# Spec Delta: eval

## ADDED Requirements

### Requirement: harness 准则任务

任务集 MUST 包含至少 5 个 `harness-*` 准则任务；每个任务 MUST 提供 `criteria.json`（准则 id、JSONL 断言、失败时 expected 事件）。`check.py` MUST 分别输出 `task_verdict` 与 `harness_verdict`，报告 MUST 记录 `harness_criteria{pass,total,failed[]}`。runner MUST 支持一个可注入的「坏 harness」开关，用于证明每条准则可红。

#### Scenario: 两层判定独立

- **WHEN** 任务产物正确但准则违反
- **THEN** `task_verdict` 为 pass 且 `harness_verdict` 为 fail，报告 `failed[]` 指出准则 id

#### Scenario: 坏 harness 开关可红

- **WHEN** 用坏 harness 开关重跑同一准则任务
- **THEN** 对应准则由 pass 变 fail，且失败指向 expected 事件

#### Scenario: 准则不从自报读取

- **WHEN** 模型声称已满足某准则但 JSONL 没有对应事件
- **THEN** 该准则判 fail
