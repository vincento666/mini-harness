# A/B compare: fix-tests (mock)

- A: `{'label': 'A', 'run_args': []}` (d3285a9)
- B: `{'label': 'B', 'run_args': ['--max-steps=4']}` (d3285a9)
- samples per side: `1`
- note: 描述性差异，非统计显著；每侧仅 1 次运行。

## Metrics

| metric | A | B | delta | pct |
|---|---|---|---|---|
| success | True | True | 0 | 0.0 |
| steps | 3 | 3 | 0 | 0.0 |
| tool_calls | 2 | 2 | 0 | 0.0 |
| input_tokens | 45 | 45 | 0 | 0.0 |
| cache_read_tokens | 0 | 0 | 0 | None |
| cache_write_tokens | 0 | 0 | 0 | None |
| output_tokens | 15 | 15 | 0 | 0.0 |
| first_token_ms | 1.5 | 1.5 | 0.0 | 0.0 |
| model_latency_ms | 5.7 | 5.8 | 0.1 | 1.8 |
| peak_context | 20 | 20 | 0 | 0.0 |
| compaction_count | 0 | 0 | 0 | None |
| wall_clock | 1.033 | 1.063 | 0.03 | 2.9 |
| cost_usd | None | None | None | None |
| total_tokens | 60 | 60 | 0 | 0.0 |

## Attribution

- faster: `{'metric': 'model_latency_ms', 'a': 5.7, 'b': 5.8, 'delta': 0.1, 'pct': 1.8, 'winner': 'a'}`
- cheaper: `{'metric': 'total_tokens', 'a': 60, 'b': 60, 'delta': 0, 'pct': 0.0, 'winner': 'tie'}`
- stabler: `{'winner': 'insufficient', 'reason': 'success 相同，单次运行不足以判断稳定性'}`
