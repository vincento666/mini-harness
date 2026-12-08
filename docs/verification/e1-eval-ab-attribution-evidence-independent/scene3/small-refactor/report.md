# Eval report: small-refactor (mock)

- commit: `d3285a9`
- provider: `mock`
- config: `{'label': 'A', 'run_args': []}`
- split: `held-out`
- human_review: `None`
- valid: `False`
- success: `True`
- steps: `6`
- tool_calls: `5`
- tokens: `80` in / `31` out
- cache: `0` read / `0` write
- first_token_ms: `1.5` (streamed `True`)
- model_latency_ms: `11.1`
- peak_context: `20`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `1.216s` (agent 620.9 ms / check 192.0 ms / replay 402.1 ms)
- max_concurrency: `1`
- approvals / denials: `0` / `0`
- cost_usd: `None`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-small-refactor-zj9lyadk/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-small-refactor-zj9lyadk/sessions/72fbd58c5bba477e8f23cf4e101e0b48.jsonl`
- agent exit: `0`
- check exit: `0`
- replay exit: `0`

## Agent output

```text
读 maths.py读 strings.py修 maths.py修 strings.py跑测试完成
72fbd58c5bba477e8f23cf4e101e0b48
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-small-refactor-zj9lyadk/workspace
[answer]
```

## Check output

```text
..                                                                       [100%]
2 passed in 0.00s
```
