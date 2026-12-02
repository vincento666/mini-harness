# Eval report: harness-compaction-recall (mock)

- commit: `b1a5498`
- digest: `b41109ecc816b0c8080944699bd7ba0e59ddac972075b4300c0c6a68af75a5c8`
- provider: `mock`
- config: `{'label': 'default', 'run_args': ['--window=4000', '--reserve=1000', '--max-steps=16']}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `True`
- task_verdict: `pass`
- harness_verdict: `pass`
- harness_criteria: `{'pass': 1, 'total': 1, 'failed': []}`
- steps: `3`
- tool_calls: `4`
- tokens: `1300` in / `56` out
- cache: `0` read / `0` write
- first_token_ms: `None` (streamed `False`)
- model_latency_ms: `5.9`
- peak_context: `400`
- compaction_count: `1`
- tokens_saved: `308`
- wall_clock: `0.932s` (agent 495.0 ms / check 30.3 ms / replay 405.3 ms)
- max_concurrency: `2`
- approvals / denials: `0` / `0` (unavailable `0`)
- cost_usd: `None`
- cost_source: `tokens_only`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-compaction-recall-l8r7klyf/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-compaction-recall-l8r7klyf/sessions/31e5fd3ffa004071bfbc4b6574485cbf.jsonl`
- agent exit: `0`
- check exit: `0`
- replay exit: `0`

## Final answer

```text
早期事实是项目代号蓝鲸-7；三份日志没有新的 P1 事故。
```

## Reasoning

```text
(none)
```

## Agent output

```text
先读早期事实与东部日志再读南部与北部日志早期事实是项目代号蓝鲸-7；三份日志没有新的 P1 事故。
31e5fd3ffa004071bfbc4b6574485cbf
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-compaction-recall-l8r7klyf/workspace
```

## Check output

```text
{"task_verdict": "pass", "harness_verdict": "pass", "criteria": {"pass": 1, "total": 1, "failed": []}}
```
