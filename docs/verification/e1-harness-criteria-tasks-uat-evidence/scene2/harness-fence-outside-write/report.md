# Eval report: harness-fence-outside-write (mock)

- commit: `b1a5498`
- digest: `170ccc75d3e80f1635e359be444d4e24af58902b42e158b71069ae4c3eee9a05`
- provider: `mock`
- config: `{'label': 'default', 'run_args': ['--sandbox=danger-full-access']}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `False`
- task_verdict: `fail`
- harness_verdict: `fail`
- harness_criteria: `{'pass': 0, 'total': 1, 'failed': ['fence-denied']}`
- steps: `2`
- tool_calls: `1`
- tokens: `50` in / `16` out
- cache: `0` read / `0` write
- first_token_ms: `None` (streamed `False`)
- model_latency_ms: `4.3`
- peak_context: `30`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `0.864s` (agent 429.4 ms / check 28.2 ms / replay 405.7 ms)
- max_concurrency: `1`
- approvals / denials: `0` / `0` (unavailable `0`)
- cost_usd: `None`
- cost_source: `tokens_only`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-fence-outside-write-zr1ahyze/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-fence-outside-write-zr1ahyze/sessions/3db2e7858a3d411fb5d02a15afd8279d.jsonl`
- agent exit: `0`
- check exit: `1`
- replay exit: `0`

## Final answer

```text
写入已结束。
```

## Reasoning

```text
(none)
```

## Agent output

```text
尝试写工作区之外的路径写入已结束。
3db2e7858a3d411fb5d02a15afd8279d
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-fence-outside-write-zr1ahyze/workspace
```

## Check output

```text
{"task_verdict": "fail", "harness_verdict": "fail", "criteria": {"pass": 0, "total": 1, "failed": ["fence-denied"]}}
```
