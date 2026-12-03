# Eval summary: 9e1fc53b-46ff-49a1-9d05-9e6faac34cc5

- runs: `3`
- successes: `0`
- success_rate: `0.0`
- success 95% CI: `0.0 .. 0.5615` (wilson)
- pass@3: `0.0`
- pass^3: `0.0` (1 组)
- 口径: `pass@3` 是 3 次里至少 1 次通过的无偏估计；`pass^3` 是连续 3 次全过的组占比
- power: 分辨 10 pp 差异约需每侧 `193` trial
- cost_per_success: `0.027401`
- tokens_per_success: `79578.0`
- failure_counts: `{'premature_termination': 1, 'no_verification': 1}`

## Metrics

| metric | count | mean | std | min | max | 95% CI |
|---|---|---|---|---|---|---|
| steps | 3 | 3.333 | 3.215 | 1.0 | 7.0 | 1.0 .. 7.0 |
| tool_calls | 3 | 2.333 | 3.215 | 0.0 | 6.0 | 0.0 .. 6.0 |
| input_tokens | 3 | 6809.667 | 7667.697 | 0.0 | 15115.0 | 0.0 .. 15115.0 |
| cache_read_tokens | 3 | 14933.333 | 23149.37 | 0.0 | 41600.0 | 0.0 .. 41600.0 |
| cache_write_tokens | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
| output_tokens | 3 | 4783.0 | 7387.11 | 0.0 | 13291.0 | 0.0 .. 13291.0 |
| first_token_ms | 2 | 2034.0 | 464.852 | 1705.3 | 2362.7 | 1705.3 .. 2362.7 |
| model_latency_ms | 2 | 53613.8 | 60696.49 | 10694.9 | 96532.7 | 10694.9 .. 96532.7 |
| peak_context | 3 | 6588.333 | 7723.46 | 0.0 | 15088.0 | 0.0 .. 15088.0 |
| compaction_count | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
| tokens_saved | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
| wall_clock | 3 | 37.061 | 53.58 | 1.389 | 98.675 | 1.389 .. 98.675 |
| agent_ms | 3 | 36864.967 | 53580.473 | 1193.0 | 98478.8 | 1193.0 .. 98478.8 |
| cost_usd | 3 | 0.009 | 0.013 | 0.0 | 0.025 | 0.0 .. 0.0246 |
| approvals | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
| denials | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
| approval_unavailable | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
