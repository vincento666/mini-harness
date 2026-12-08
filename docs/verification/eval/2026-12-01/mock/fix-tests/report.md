# Eval report: fix-tests (mock)

- commit: `6a34fea`
- provider: `mock`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `True`
- steps: `3`
- tool_calls: `2`
- tokens: `45` in / `15` out
- cache: `0` read / `0` write
- first_token_ms: `1.6` (streamed `True`)
- model_latency_ms: `5.9`
- peak_context: `20`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `1.007s` (agent 421.6 ms / check 188.1 ms / replay 396.7 ms)
- max_concurrency: `1`
- approvals / denials: `0` / `0`
- cost_usd: `None`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-fix-tests-4mb_zkaz/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-fix-tests-4mb_zkaz/sessions/b68f1377b56a4bc59459e6a147bcb57b.jsonl`
- agent exit: `0`
- check exit: `0`
- replay exit: `0`

## Agent output

```text
先读 calc.py修正 add 与 mul完成
b68f1377b56a4bc59459e6a147bcb57b
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-fix-tests-4mb_zkaz/workspace
[answer]
```

## Check output

```text
..                                                                       [100%]
2 passed in 0.00s
```
