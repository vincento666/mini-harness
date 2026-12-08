# Eval report: fix-tests (mock)

- commit: `d3285a9`
- provider: `mock`
- config: `{'label': 'B', 'run_args': ['--max-steps=4']}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `True`
- steps: `3`
- tool_calls: `2`
- tokens: `45` in / `15` out
- cache: `0` read / `0` write
- first_token_ms: `1.5` (streamed `True`)
- model_latency_ms: `5.8`
- peak_context: `20`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `1.063s` (agent 430.7 ms / check 194.1 ms / replay 437.9 ms)
- max_concurrency: `1`
- approvals / denials: `0` / `0`
- cost_usd: `None`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-fix-tests-knx3s9df/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-fix-tests-knx3s9df/sessions/bcb86bc86c9a40b7b98b0cdaf349c0db.jsonl`
- agent exit: `0`
- check exit: `0`
- replay exit: `0`

## Agent output

```text
先读 calc.py修正 add 与 mul完成
bcb86bc86c9a40b7b98b0cdaf349c0db
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-fix-tests-knx3s9df/workspace
[answer]
```

## Check output

```text
..                                                                       [100%]
2 passed in 0.00s
```
