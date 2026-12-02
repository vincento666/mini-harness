# Eval report: zz-layer-probe (mock)

- commit: `b1a5498-dirty`
- digest: `8a445b84042e7dfc085ee856e045696b53e28452d25af81adc9bfb9914bd9521`
- provider: `mock`
- config: `{'label': 'default', 'run_args': []}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `False`
- task_verdict: `fail`
- harness_verdict: `pass`
- harness_criteria: `{'pass': 1, 'total': 1, 'failed': []}`
- steps: `2`
- tool_calls: `1`
- tokens: `70` in / `16` out
- cache: `0` read / `0` write
- first_token_ms: `None` (streamed `False`)
- model_latency_ms: `4.3`
- peak_context: `40`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `0.911s` (agent 476.5 ms / check 28.3 ms / replay 405.2 ms)
- max_concurrency: `1`
- approvals / denials: `0` / `0` (unavailable `0`)
- cost_usd: `None`
- cost_source: `tokens_only`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-zz-layer-probe-sktb_iha/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-zz-layer-probe-sktb_iha/sessions/74dff08225474206a0b202ca64fcb586.jsonl`
- agent exit: `0`
- check exit: `1`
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
74dff08225474206a0b202ca64fcb586
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-zz-layer-probe-sktb_iha/workspace
```

## Check output

```text
{"task_verdict": "fail", "harness_verdict": "pass", "criteria": {"pass": 1, "total": 1, "failed": []}}
```
