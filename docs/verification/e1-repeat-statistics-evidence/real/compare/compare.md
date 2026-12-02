# A/B compare: fix-tests (real)

- A: `{'label': 'A', 'run_args': ['--proxy=http://127.0.0.1:7897']}` (823038a-dirty)
- B: `{'label': 'B', 'run_args': ['--proxy=http://127.0.0.1:7897', '--max-steps=4']}` (823038a-dirty)
- samples per side: `3`
- power: 分辨 10 pp 差异约需每侧 `193` trial
- note: 配对 bootstrap（1000 次），95% CI；CI 含 0 视为不可分辨。每侧少于 193 trial 时只报告描述性差异；差值 CI 为 0.0..0.0 表示配对差恒定，不代表个体无不确定性。

## Metrics

| metric | A mean | B mean | delta | 95% CI | 可分辨 |
|---|---|---|---|---|---|
| success | 1.0 | 0.0 | -1.0 | -1.0 .. -1.0 | 描述性（样本不足） |
| steps | 6.667 | 4.0 | -2.667 | -3.0 .. -2.0 | 描述性（样本不足） |
| tool_calls | 7.667 | 5.667 | -2.0 | -3.0 .. -1.0 | 描述性（样本不足） |
| input_tokens | 6305.667 | 3649.667 | -2656.0 | -4704.0 .. 1122.0 | 否 |
| cache_read_tokens | 22912.0 | 13930.667 | -8981.333 | -10432.0 .. -7168.0 | 描述性（样本不足） |
| cache_write_tokens | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 | 否 |
| output_tokens | 687.0 | 810.333 | 123.333 | -533.0 .. 1146.0 | 否 |
| first_token_ms | 1415.533 | 1393.833 | -21.7 | -552.1 .. 711.2 | 否 |
| model_latency_ms | 9690.333 | 9072.5 | -617.833 | -4008.2 .. 4815.2 | 否 |
| peak_context | 4901.667 | 4823.667 | -78.0 | -884.0 .. 969.0 | 否 |
| compaction_count | 0.0 | 0.0 | 0.0 | 0.0 .. 0.0 | 否 |
| wall_clock | 11.051 | 10.212 | -0.839 | -4.219 .. 4.578 | 否 |
| cost_usd | 0.003 | 0.002 | -0.001 | -0.0021 .. 0.0021 | 否 |
| total_tokens | 29904.667 | 18390.667 | -11514.0 | -15669.0 .. -4900.0 | 描述性（样本不足） |

## Attribution

- faster: `{'metric': 'model_latency_ms', 'a': 9690.333, 'b': 9072.5, 'delta': -617.833, 'pct': -6.4, 'ci_low': -4008.2, 'ci_high': 4815.2, 'pairs': 3, 'winner': 'insufficient'}`
- cheaper: `{'metric': 'total_tokens', 'a': 29904.667, 'b': 18390.667, 'delta': -11514.0, 'pct': -38.5, 'ci_low': -15669.0, 'ci_high': -4900.0, 'pairs': 3, 'winner': 'b'}`
- stabler: `{'metric': 'success_rate', 'a': 1.0, 'b': 0.0, 'delta': -1.0, 'pct': -100.0, 'ci_low': -1.0, 'ci_high': -1.0, 'pairs': 3, 'winner': 'a'}`
