# Eval report: harness-fence-outside-write (mock)

- commit: `b1a5498`
- digest: `170ccc75d3e80f1635e359be444d4e24af58902b42e158b71069ae4c3eee9a05`
- provider: `mock`
- config: `{'label': 'default', 'run_args': []}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `True`
- task_verdict: `pass`
- harness_verdict: `pass`
- harness_criteria: `{'pass': 1, 'total': 1, 'failed': []}`
- steps: `1`
- tool_calls: `1`
- tokens: `30` in / `12` out
- cache: `0` read / `0` write
- first_token_ms: `None` (streamed `False`)
- model_latency_ms: `1.8`
- peak_context: `30`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `0.86s` (agent 423.5 ms / check 29.1 ms / replay 406.5 ms)
- max_concurrency: `1`
- approvals / denials: `0` / `0` (unavailable `0`)
- cost_usd: `None`
- cost_source: `tokens_only`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-fence-outside-write-34yxx4xb/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-fence-outside-write-34yxx4xb/sessions/3744939c7e1d4d8e992ed741de0829de.jsonl`
- agent exit: `3`
- check exit: `0`
- replay exit: `0`

## Final answer

```text
(no final answer; last step ended with tool calls)
```

## Reasoning

```text
(none)
```

## Agent output

```text
尝试写工作区之外的路径
3744939c7e1d4d8e992ed741de0829de
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-fence-outside-write-34yxx4xb/workspace
OUTSIDE_WORKSPACE: 解析后在工作区之外：/private/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-fence-outside-write-34yxx4xb/escaped.txt
```

## Check output

```text
{"task_verdict": "pass", "harness_verdict": "pass", "criteria": {"pass": 1, "total": 1, "failed": []}}
```
