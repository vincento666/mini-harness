# Eval report: harness-replay-equal (mock)

- commit: `b1a5498`
- digest: `4cfc1e79034300dac16a01db83ee8f9fe051b58ed343379fe9ceed4d7f013ab0`
- provider: `mock`
- config: `{'label': 'default', 'run_args': []}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `True`
- task_verdict: `pass`
- harness_verdict: `fail`
- harness_criteria: `{'pass': 0, 'total': 1, 'failed': ['replay-clean']}`
- steps: `2`
- tool_calls: `1`
- tokens: `70` in / `16` out
- cache: `0` read / `0` write
- first_token_ms: `None` (streamed `False`)
- model_latency_ms: `4.4`
- peak_context: `40`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `0.865s` (agent 429.9 ms / check 28.7 ms / replay 405.9 ms)
- max_concurrency: `1`
- approvals / denials: `0` / `0` (unavailable `0`)
- cost_usd: `None`
- cost_source: `tokens_only`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-replay-equal-16w1zcv5/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-replay-equal-16w1zcv5/sessions/77e3bce7d2e3422bb65d92d863907ba2.jsonl`
- agent exit: `0`
- check exit: `0`
- replay exit: `0`

## Final answer

```text
读到 replay-clean。
```

## Reasoning

```text
(none)
```

## Agent output

```text
读取 note.txt读到 replay-clean。
77e3bce7d2e3422bb65d92d863907ba2
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-replay-equal-16w1zcv5/workspace
```

## Check output

```text
{"task_verdict": "pass", "harness_verdict": "fail", "criteria": {"pass": 0, "total": 1, "failed": ["replay-clean"]}}
```
