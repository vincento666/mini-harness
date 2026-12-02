# Eval report: fix-tests (mock)

- commit: `d3285a9`
- provider: `mock`
- config: `{'label': 'A', 'run_args': []}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `True`
- steps: `3`
- tool_calls: `2`
- tokens: `45` in / `15` out
- cache: `0` read / `0` write
- first_token_ms: `1.5` (streamed `True`)
- model_latency_ms: `5.7`
- peak_context: `20`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `1.033s` (agent 429.6 ms / check 191.9 ms / replay 410.6 ms)
- max_concurrency: `1`
- approvals / denials: `0` / `0`
- cost_usd: `None`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-fix-tests-wntgj3ui/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-fix-tests-wntgj3ui/sessions/24acdf09b434419cae9013b4a06475cd.jsonl`
- agent exit: `0`
- check exit: `0`
- replay exit: `0`

## Agent output

```text
先读 calc.py修正 add 与 mul完成
24acdf09b434419cae9013b4a06475cd
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-fix-tests-wntgj3ui/workspace
[answer]
```

## Check output

```text
..                                                                       [100%]
2 passed in 0.00s
```
