# A/B compare: fix-tests (real)

- A: `{'label': 'default', 'run_args': []}` (d3285a9)
- B: `{'label': 'max-steps-4', 'run_args': ['--max-steps=4']}` (d3285a9)
- samples per side: `1`
- note: 描述性差异，非统计显著；每侧仅 1 次运行。

## Metrics

| metric | A | B | delta | pct |
|---|---|---|---|---|
| success | True | False | -1 | -100.0 |
| steps | 5 | 4 | -1 | -20.0 |
| tool_calls | 5 | 6 | 1 | 20.0 |
| input_tokens | 9013 | 4587 | -4426 | -49.1 |
| cache_read_tokens | 12480 | 11904 | -576 | -4.6 |
| cache_write_tokens | 0 | 0 | 0 | None |
| output_tokens | 475 | 359 | -116 | -24.4 |
| first_token_ms | 2287.7 | 2127.6 | -160.1 | -7.0 |
| model_latency_ms | 13804.9 | 10087.9 | -3717.0 | -26.9 |
| peak_context | 4686 | 4443 | -243 | -5.2 |
| compaction_count | 0 | 0 | 0 | None |
| wall_clock | 15.092 | 11.201 | -3.891 | -25.8 |
| cost_usd | None | None | None | None |
| total_tokens | 21968 | 16850 | -5118 | -23.3 |

## Attribution

- faster: `{'metric': 'model_latency_ms', 'a': 13804.9, 'b': 10087.9, 'delta': -3717.0, 'pct': -26.9, 'winner': 'b'}`
- cheaper: `{'metric': 'total_tokens', 'a': 21968, 'b': 16850, 'delta': -5118, 'pct': -23.3, 'winner': 'b'}`
- stabler: `{'winner': 'a', 'reason': 'success differs'}`
