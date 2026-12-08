# Spec Delta: eval

## ADDED Requirements

### Requirement: 预算与成本

报告 MUST 记录本次运行实际生效的 `budget{max_steps, timeout_s, max_context_tokens, max_concurrency}`，并 MUST 在价格表命中模型时给出 `cost_usd`、`cost_per_success` 与 `tokens_per_success`。缺失 budget 任一键，或价格表命中而成本为 null 时，runner MUST 以非 0 退出。

#### Scenario: budget 取实际生效值

- **WHEN** 任务通过 `run_args` 改 `max_steps` 或窗口
- **THEN** 报告 budget 反映实际生效值而不是命令行默认值

#### Scenario: 价格表默认可算

- **WHEN** 模型在 `prices.toml` 中且未显式传单价
- **THEN** `cost_usd` 非 null，且 `cost_per_success = cost_usd / max(successes, 1)`

#### Scenario: 缺字段退出非 0

- **WHEN** budget 缺键或价格表命中但 `cost_usd` 为 null
- **THEN** runner 退出非 0 并指出缺哪个字段
