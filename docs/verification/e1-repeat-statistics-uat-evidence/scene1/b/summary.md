# Eval summary: fix-tests

- runs: `3`
- successes: `3`
- success_rate: `1.0`
- success 95% CI: `0.4385 .. 1.0` (wilson)
- pass@3: `1.0`
- pass^3: `1.0` (1 组)
- 口径: `pass@3` 是 3 次里至少 1 次通过的无偏估计；`pass^3` 是连续 3 次全过的组占比
- power: 分辨 10 pp 差异约需每侧 `193` trial

## Metrics

| metric | count | mean | std | min | max | 95% CI |
|---|---|---|---|---|---|---|
| steps | 3 | 3.0 | 0.0 | 3.0 | 3.0 | 3.0 .. 3.0 |
| tool_calls | 3 | 2.0 | 0.0 | 2.0 | 2.0 | 2.0 .. 2.0 |
| input_tokens | 3 | 45.0 | 0.0 | 45.0 | 45.0 | 45.0 .. 45.0 |
| cache_read_tokens | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
| cache_write_tokens | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
| output_tokens | 3 | 15.0 | 0.0 | 15.0 | 15.0 | 15.0 .. 15.0 |
| first_token_ms | 3 | 1.5 | 0.0 | 1.5 | 1.5 | 1.5 .. 1.5 |
| model_latency_ms | 3 | 5.967 | 0.115 | 5.9 | 6.1 | 5.9 .. 6.1 |
| peak_context | 3 | 20.0 | 0.0 | 20.0 | 20.0 | 20.0 .. 20.0 |
| compaction_count | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
| tokens_saved | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
| wall_clock | 3 | 1.043 | 0.007 | 1.039 | 1.051 | 1.039 .. 1.051 |
| agent_ms | 3 | 436.3 | 6.35 | 431.5 | 443.5 | 431.5 .. 443.5 |
| cost_usd | 0 | - | - | - | - | - |
| approvals | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
| denials | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
| approval_unavailable | 3 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
