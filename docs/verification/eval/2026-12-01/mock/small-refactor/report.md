# Eval report: small-refactor (mock)

- commit: `6a34fea`
- provider: `mock`
- split: `held-out`
- human_review: `None`
- valid: `False`
- success: `True`
- steps: `6`
- tool_calls: `5`
- tokens: `80` in / `31` out
- cache: `0` read / `0` write
- first_token_ms: `1.6` (streamed `True`)
- model_latency_ms: `10.9`
- peak_context: `20`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `1.214s` (agent 619.2 ms / check 190.3 ms / replay 404.2 ms)
- max_concurrency: `1`
- approvals / denials: `0` / `0`
- cost_usd: `None`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-small-refactor-stnrz0t8/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-small-refactor-stnrz0t8/sessions/b938f11e35c74813be0ec7d8e7734f5c.jsonl`
- agent exit: `0`
- check exit: `0`
- replay exit: `0`

## Agent output

```text
读 maths.py读 strings.py修 maths.py修 strings.py跑测试完成
b938f11e35c74813be0ec7d8e7734f5c
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-small-refactor-stnrz0t8/workspace
[answer]
```

## Check output

```text
..                                                                       [100%]
2 passed in 0.00s
```
