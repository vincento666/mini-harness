# A/B compare: fix-tests (real)

- A: `{'label': 'default', 'run_args': []}` (49e2c37-dirty)
- B: `{'label': 'max-steps-4', 'run_args': ['--max-steps=4']}` (49e2c37-dirty)
- samples per side: `1`
- note: 描述性差异，非统计显著；每侧仅 1 次运行。

## Metrics

| metric | A | B | delta | pct |
|---|---|---|---|---|
| success | True | False | -1 | -100.0 |
| steps | 6 | 4 | -2 | -33.3 |
| tool_calls | 6 | 6 | 0 | 0.0 |
| input_tokens | 12383 | 8251 | -4132 | -33.4 |
| cache_read_tokens | 12928 | 8000 | -4928 | -38.1 |
| cache_write_tokens | 0 | 0 | 0 | None |
| output_tokens | 492 | 362 | -130 | -26.4 |
| first_token_ms | 4142.0 | 2092.9 | -2049.1 | -49.5 |
| model_latency_ms | 16717.9 | 8731.3 | -7986.6 | -47.8 |
| peak_context | 4562 | 4451 | -111 | -2.4 |
| compaction_count | 0 | 0 | 0 | None |
| wall_clock | 17.667 | 9.3 | -8.367 | -47.4 |
| cost_usd | None | None | None | None |
| total_tokens | 25803 | 16613 | -9190 | -35.6 |

## Attribution

- faster: `{'metric': 'model_latency_ms', 'a': 16717.9, 'b': 8731.3, 'delta': -7986.6, 'pct': -47.8, 'winner': 'b'}`
- cheaper: `{'metric': 'total_tokens', 'a': 25803, 'b': 16613, 'delta': -9190, 'pct': -35.6, 'winner': 'b'}`
- stabler: `{'winner': 'a', 'reason': 'success differs'}`
