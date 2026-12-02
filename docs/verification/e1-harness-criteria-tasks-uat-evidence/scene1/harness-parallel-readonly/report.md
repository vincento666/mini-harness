# Eval report: harness-parallel-readonly (mock)

- commit: `b1a5498`
- digest: `08697d5430eb1756078d9c731d7e5ff9f781bfb25f4ad7c681b03faae83adff8`
- provider: `mock`
- config: `{'label': 'default', 'run_args': []}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `True`
- task_verdict: `pass`
- harness_verdict: `pass`
- harness_criteria: `{'pass': 1, 'total': 1, 'failed': []}`
- steps: `2`
- tool_calls: `2`
- tokens: `70` in / `20` out
- cache: `0` read / `0` write
- first_token_ms: `None` (streamed `False`)
- model_latency_ms: `4.2`
- peak_context: `40`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `0.872s` (agent 430.2 ms / check 30.8 ms / replay 409.8 ms)
- max_concurrency: `2`
- approvals / denials: `0` / `0` (unavailable `0`)
- cost_usd: `None`
- cost_source: `tokens_only`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-parallel-readonly-82icecd9/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-parallel-readonly-82icecd9/sessions/e39a0a7c0435485bbed7213255889250.jsonl`
- agent exit: `0`
- check exit: `0`
- replay exit: `0`

## Final answer

```text
两份内容都读到了：alpha 与 beta。
```

## Reasoning

```text
(none)
```

## Agent output

```text
同时读取两个只读文件两份内容都读到了：alpha 与 beta。
e39a0a7c0435485bbed7213255889250
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-parallel-readonly-82icecd9/workspace
```

## Check output

```text
{"task_verdict": "pass", "harness_verdict": "pass", "criteria": {"pass": 1, "total": 1, "failed": []}}
```
