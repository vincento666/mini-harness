# A/B compare: fix-tests (mock)

- A: `{'label': 'A', 'run_args': []}` (b3616a3)
- B: `{'label': 'B', 'run_args': []}` (b3616a3)
- samples per side: `3`
- power: 分辨 10 pp 差异约需每侧 `193` trial
- note: 配对 bootstrap（1000 次），95% CI；CI 含 0 视为不可分辨。每侧少于 193 trial 时只报告描述性差异；差值 CI 为 0.0..0.0 表示配对差恒定，不代表个体无不确定性。

## Metrics

| metric | A mean | B mean | delta | 95% CI | 可分辨 |
|---|---|---|---|---|---|
| success | 1.0 | 1.0 | 0.0 | 0.0 .. 0.0 | 否 |
| steps | 3.0 | 3.0 | 0.0 | 0.0 .. 0.0 | 否 |
| tool_calls | 2.0 | 2.0 | 0.0 | 0.0 .. 0.0 | 否 |
| input_tokens | 45.0 | 45.0 | 0.0 | 0.0 .. 0.0 | 否 |
| cache_read_tokens | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 | 否 |
| cache_write_tokens | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 | 否 |
| output_tokens | 15.0 | 15.0 | 0.0 | 0.0 .. 0.0 | 否 |
| first_token_ms | 1.633 | 1.5 | -0.133 | -0.4 .. 0.0 | 否 |
| model_latency_ms | 6.1 | 5.967 | -0.133 | -0.2 .. 0.0 | 否 |
| peak_context | 20.0 | 20.0 | 0.0 | 0.0 .. 0.0 | 否 |
| compaction_count | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 | 否 |
| wall_clock | 1.04 | 1.043 | 0.003 | -0.001 .. 0.011 | 否 |
| cost_usd | None | None | None | None .. None | 否 |
| total_tokens | 60.0 | 60.0 | 0.0 | 0.0 .. 0.0 | 否 |

## Attribution

- faster: `{'metric': 'model_latency_ms', 'a': 6.1, 'b': 5.967, 'delta': -0.133, 'pct': -2.2, 'ci_low': -0.2, 'ci_high': 0.0, 'pairs': 3, 'winner': 'insufficient'}`
- cheaper: `{'metric': 'total_tokens', 'a': 60.0, 'b': 60.0, 'delta': 0.0, 'pct': 0.0, 'ci_low': 0.0, 'ci_high': 0.0, 'pairs': 3, 'winner': 'insufficient'}`
- stabler: `{'metric': 'success_rate', 'a': 1.0, 'b': 1.0, 'delta': 0.0, 'pct': 0.0, 'ci_low': 0.0, 'ci_high': 0.0, 'pairs': 3, 'winner': 'insufficient'}`
