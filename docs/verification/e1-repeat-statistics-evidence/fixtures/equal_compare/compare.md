# A/B compare: fix-tests (mock)

- A: `{'label': 'fixture', 'run_args': []}` (fixture)
- B: `{'label': 'fixture', 'run_args': []}` (fixture)
- samples per side: `40`
- power: 分辨 10 pp 差异约需每侧 `193` trial
- note: 配对 bootstrap（1000 次），95% CI；CI 含 0 视为不可分辨。每侧少于 193 trial 时只报告描述性差异；差值 CI 为 0.0..0.0 表示配对差恒定，不代表个体无不确定性。

## Metrics

| metric | A mean | B mean | delta | 95% CI | 可分辨 |
|---|---|---|---|---|---|
| success | 0.375 | 0.425 | 0.05 | -0.175 .. 0.3 | 否 |
| steps | 3.0 | 3.0 | 0.0 | 0.0 .. 0.0 | 否 |
| tool_calls | 2.0 | 2.0 | 0.0 | 0.0 .. 0.0 | 否 |
| input_tokens | 10.0 | 10.0 | 0.0 | 0.0 .. 0.0 | 否 |
| cache_read_tokens | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 | 否 |
| cache_write_tokens | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 | 否 |
| output_tokens | 5.0 | 5.0 | 0.0 | 0.0 .. 0.0 | 否 |
| first_token_ms | None | None | None | None .. None | 否 |
| model_latency_ms | 100.0 | 100.0 | 0.0 | 0.0 .. 0.0 | 否 |
| peak_context | None | None | None | None .. None | 否 |
| compaction_count | None | None | None | None .. None | 否 |
| wall_clock | 1.0 | 1.0 | 0.0 | 0.0 .. 0.0 | 否 |
| cost_usd | 0.001 | 0.001 | 0.0 | 0.0 .. 0.0 | 否 |
| total_tokens | 15.0 | 15.0 | 0.0 | 0.0 .. 0.0 | 否 |

## Attribution

- faster: `{'metric': 'model_latency_ms', 'a': 100.0, 'b': 100.0, 'delta': 0.0, 'pct': 0.0, 'ci_low': 0.0, 'ci_high': 0.0, 'pairs': 40, 'winner': 'insufficient'}`
- cheaper: `{'metric': 'total_tokens', 'a': 15.0, 'b': 15.0, 'delta': 0.0, 'pct': 0.0, 'ci_low': 0.0, 'ci_high': 0.0, 'pairs': 40, 'winner': 'insufficient'}`
- stabler: `{'metric': 'success_rate', 'a': 0.375, 'b': 0.425, 'delta': 0.05, 'pct': 13.3, 'ci_low': -0.175, 'ci_high': 0.3, 'pairs': 40, 'winner': 'insufficient'}`
