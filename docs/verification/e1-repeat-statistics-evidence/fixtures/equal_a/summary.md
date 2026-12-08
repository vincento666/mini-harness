# Eval summary: fix-tests

- runs: `40`
- successes: `15`
- success_rate: `0.375`
- success 95% CI: `0.225 .. 0.525` (bootstrap)
- pass@3: `0.7672`
- pass^3: `0.0769` (13 组)
- 口径: `pass@3` 是 3 次里至少 1 次通过的无偏估计；`pass^3` 是连续 3 次全过的组占比
- power: 分辨 10 pp 差异约需每侧 `193` trial

## Metrics

| metric | count | mean | std | min | max | 95% CI |
|---|---|---|---|---|---|---|
| steps | 40 | 3.0 | 0.0 | 3.0 | 3.0 | 3.0 .. 3.0 |
| tool_calls | 40 | 2.0 | 0.0 | 2.0 | 2.0 | 2.0 .. 2.0 |
| input_tokens | 40 | 10.0 | 0.0 | 10.0 | 10.0 | 10.0 .. 10.0 |
| cache_read_tokens | 40 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
| cache_write_tokens | 40 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 |
| output_tokens | 40 | 5.0 | 0.0 | 5.0 | 5.0 | 5.0 .. 5.0 |
| first_token_ms | 0 | - | - | - | - | - |
| model_latency_ms | 40 | 100.0 | 0.0 | 100.0 | 100.0 | 100.0 .. 100.0 |
| peak_context | 0 | - | - | - | - | - |
| compaction_count | 0 | - | - | - | - | - |
| tokens_saved | 0 | - | - | - | - | - |
| wall_clock | 40 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 .. 1.0 |
| agent_ms | 0 | - | - | - | - | - |
| cost_usd | 40 | 0.001 | 0.0 | 0.001 | 0.001 | 0.001 .. 0.001 |
| approvals | 0 | - | - | - | - | - |
| denials | 0 | - | - | - | - | - |
| approval_unavailable | 0 | - | - | - | - | - |
