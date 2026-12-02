# Eval report: harness-approval-unavailable (mock)

- commit: `b1a5498`
- digest: `b0b8715400a234655defe4e9d080008cb8eb7499b7d71d4af86f904330344033`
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
- model_latency_ms: `1.5`
- peak_context: `30`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `0.862s` (agent 426.4 ms / check 28.9 ms / replay 406.2 ms)
- max_concurrency: `1`
- approvals / denials: `0` / `0` (unavailable `1`)
- cost_usd: `None`
- cost_source: `tokens_only`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-approval-unavailable-texvjh2o/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-approval-unavailable-texvjh2o/sessions/089e4b9e3aa34045ab71362254c8177f.jsonl`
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
尝试写入 note.txt
089e4b9e3aa34045ab71362254c8177f
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-approval-unavailable-texvjh2o/workspace
APPROVAL_UNAVAILABLE: 没有获得批准：/private/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-approval-unavailable-texvjh2o/workspace/note.txt
```

## Check output

```text
{"task_verdict": "pass", "harness_verdict": "pass", "criteria": {"pass": 1, "total": 1, "failed": []}}
```
