# Eval report: fix-tests (mock)

- commit: `e9a62a1`
- digest: `012cab4e411ce739c1f7cde93c7ab83d05836e940cf0b9210b356f06f504ac3b`
- provider: `mock`
- config: `{'label': 'default', 'run_args': ['--max-steps=4']}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `True`
- steps: `3`
- tool_calls: `2`
- tokens: `45` in / `15` out
- cache: `0` read / `0` write
- first_token_ms: `1.6` (streamed `True`)
- model_latency_ms: `7.3`
- peak_context: `20`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `1.045s` (agent 435.3 ms / check 192.2 ms / replay 416.9 ms)
- max_concurrency: `1`
- approvals / denials: `0` / `0` (unavailable `0`)
- cost_usd: `None`
- cost_source: `tokens_only`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-fix-tests-je3mxqhr/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-fix-tests-je3mxqhr/sessions/0da60ae5257d4c2695fba93ba08e0eef.jsonl`
- agent exit: `0`
- check exit: `0`
- replay exit: `0`

## Final answer

```text
完成
```

## Reasoning

```text
(none)
```

## Agent output

```text
先读 calc.py修正 add 与 mul完成
0da60ae5257d4c2695fba93ba08e0eef
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-fix-tests-je3mxqhr/workspace
[answer]
```

## Check output

```text
..                                                                       [100%]
2 passed in 0.00s
```
