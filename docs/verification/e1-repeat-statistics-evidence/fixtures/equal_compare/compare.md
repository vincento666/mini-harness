# A/B compare: fix-tests (mock)

- A: `{'label': 'fixture', 'run_args': []}` (fixture)
- B: `{'label': 'fixture', 'run_args': []}` (fixture)
- samples per side: `40`
- note: 配对 bootstrap（1000 次），95% CI；CI 含 0 视为不可分辨。

## Metrics

| metric | A mean | B mean | delta | 95% CI | 可分辨 |
|---|---|---|---|---|---|
| success | 0.375 | 0.425 | 0.05 | -0.175 .. 0.3 | False |
| steps | 3.0 | 3.0 | 0.0 | 0.0 .. 0.0 | False |
| tool_calls | 2.0 | 2.0 | 0.0 | 0.0 .. 0.0 | False |
| input_tokens | 10.0 | 10.0 | 0.0 | 0.0 .. 0.0 | False |
| cache_read_tokens | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 | False |
| cache_write_tokens | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 | False |
| output_tokens | 5.0 | 5.0 | 0.0 | 0.0 .. 0.0 | False |
| first_token_ms | None | None | None | None .. None | False |
| model_latency_ms | 100.0 | 100.0 | 0.0 | 0.0 .. 0.0 | False |
| peak_context | None | None | None | None .. None | False |
| compaction_count | None | None | None | None .. None | False |
| wall_clock | 1.0 | 1.0 | 0.0 | 0.0 .. 0.0 | False |
| cost_usd | 0.001 | 0.001 | 0.0 | 0.0 .. 0.0 | False |
| total_tokens | 15.0 | 15.0 | 0.0 | 0.0 .. 0.0 | False |

## Attribution

- faster: `{'metric': 'model_latency_ms', 'a': 100.0, 'b': 100.0, 'delta': 0.0, 'pct': 0.0, 'ci_low': 0.0, 'ci_high': 0.0, 'pairs': 40, 'winner': 'insufficient'}`
- cheaper: `{'metric': 'total_tokens', 'a': 15.0, 'b': 15.0, 'delta': 0.0, 'pct': 0.0, 'ci_low': 0.0, 'ci_high': 0.0, 'pairs': 40, 'winner': 'insufficient'}`
- stabler: `{'metric': 'success_rate', 'a': 0.375, 'b': 0.425, 'delta': 0.05, 'pct': 13.3, 'ci_low': -0.175, 'ci_high': 0.3, 'pairs': 40, 'winner': 'insufficient'}`
