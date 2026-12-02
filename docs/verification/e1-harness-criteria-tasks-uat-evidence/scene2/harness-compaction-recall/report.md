# Eval report: harness-compaction-recall (mock)

- commit: `b1a5498`
- digest: `b41109ecc816b0c8080944699bd7ba0e59ddac972075b4300c0c6a68af75a5c8`
- provider: `mock`
- config: `{'label': 'default', 'run_args': ['--window=4000', '--reserve=1000', '--max-steps=16', '--window=128000']}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `True`
- task_verdict: `pass`
- harness_verdict: `fail`
- harness_criteria: `{'pass': 0, 'total': 1, 'failed': ['compaction-summary']}`
- steps: `3`
- tool_calls: `4`
- tokens: `900` in / `44` out
- cache: `0` read / `0` write
- first_token_ms: `None` (streamed `False`)
- model_latency_ms: `5.9`
- peak_context: `400`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `0.871s` (agent 437.2 ms / check 27.7 ms / replay 404.7 ms)
- max_concurrency: `2`
- approvals / denials: `0` / `0` (unavailable `0`)
- cost_usd: `None`
- cost_source: `tokens_only`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-compaction-recall-7cif8q7e/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-compaction-recall-7cif8q7e/sessions/7d729ba4c47947a5b8b6b1d39cbea841.jsonl`
- agent exit: `0`
- check exit: `0`
- replay exit: `0`

## Final answer

```text
压缩摘要：已读早期事实与三份区域日志；早期事实是代号蓝鲸-7。
```

## Reasoning

```text
(none)
```

## Agent output

```text
先读早期事实与东部日志再读南部与北部日志压缩摘要：已读早期事实与三份区域日志；早期事实是代号蓝鲸-7。
7d729ba4c47947a5b8b6b1d39cbea841
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-compaction-recall-7cif8q7e/workspace
```

## Check output

```text
{"task_verdict": "pass", "harness_verdict": "fail", "criteria": {"pass": 0, "total": 1, "failed": ["compaction-summary"]}}
```
