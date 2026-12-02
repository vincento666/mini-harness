# A/B compare: fix-tests (real)

- A: `{'label': 'default', 'break_harness': [], 'run_args': ['--proxy=http://127.0.0.1:7897', '--max-steps=1']}` (2cd0ce2-dirty)
- B: `{'label': 'default', 'break_harness': [], 'run_args': ['--proxy=http://127.0.0.1:7897', '--max-steps=1']}` (2cd0ce2-dirty)
- samples per side: `1`
- note: 描述性差异，非统计显著；每侧仅 1 次运行。

## Metrics

| metric | A | B | delta | pct |
|---|---|---|---|---|
| success | False | False | 0 | None |
| steps | 1 | 1 | 0 | 0.0 |
| tool_calls | 2 | 2 | 0 | 0.0 |
| input_tokens | 3696 | 3696 | 0 | 0.0 |
| cache_read_tokens | 0 | 0 | 0 | None |
| cache_write_tokens | 0 | 0 | 0 | None |
| output_tokens | 69 | 69 | 0 | 0.0 |
| first_token_ms | 1432.4 | 1432.4 | 0.0 | 0.0 |
| model_latency_ms | 1667.0 | 1667.0 | 0.0 | 0.0 |
| peak_context | 3696 | 3696 | 0 | 0.0 |
| compaction_count | 0 | 0 | 0 | None |
| wall_clock | 2.774 | 2.774 | 0.0 | 0.0 |
| cost_usd | 0.000843 | 0.000843 | 0.0 | 0.0 |
| total_tokens | 3765 | 3765 | 0 | 0.0 |

## Attribution

- faster: `{'metric': 'model_latency_ms', 'a': 1667.0, 'b': 1667.0, 'delta': 0.0, 'pct': 0.0, 'winner': 'tie'}`
- cheaper: `{'metric': 'cost_per_success', 'a': 0.000843, 'b': 0.000843, 'delta': 0.0, 'pct': 0.0, 'winner': 'tie'}`
- stabler: `{'winner': 'insufficient', 'reason': 'success 相同，单次运行不足以判断稳定性'}`

## Failure

| tag | A | B | delta |
|---|---|---|---|
| premature_termination | 1 | 0 | -1 |
| no_verification | 0 | 1 | 1 |
| step_repetition | 0 | 1 | 1 |

- primary: `no_verification`
