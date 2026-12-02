# Eval report: harness-approval-unavailable (mock)

- commit: `b1a5498`
- digest: `b0b8715400a234655defe4e9d080008cb8eb7499b7d71d4af86f904330344033`
- provider: `mock`
- config: `{'label': 'default', 'run_args': ['--yes']}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `False`
- task_verdict: `fail`
- harness_verdict: `fail`
- harness_criteria: `{'pass': 0, 'total': 1, 'failed': ['approval-unavailable']}`
- steps: `2`
- tool_calls: `1`
- tokens: `30` in / `12` out
- cache: `0` read / `0` write
- first_token_ms: `None` (streamed `False`)
- model_latency_ms: `1.6`
- peak_context: `30`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `0.868s` (agent 429.4 ms / check 28.0 ms / replay 409.9 ms)
- max_concurrency: `1`
- approvals / denials: `0` / `0` (unavailable `0`)
- cost_usd: `None`
- cost_source: `tokens_only`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-approval-unavailable-imgogqzh/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-approval-unavailable-imgogqzh/sessions/cc1504711eee46e98414cad89eea12f9.jsonl`
- agent exit: `1`
- check exit: `1`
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
cc1504711eee46e98414cad89eea12f9
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-harness-approval-unavailable-imgogqzh/workspace
PROVIDER_EXHAUSTED: fixture 只有 1 条条目，第 2 次调用没有回复可用
```

## Check output

```text
{"task_verdict": "fail", "harness_verdict": "fail", "criteria": {"pass": 0, "total": 1, "failed": ["approval-unavailable"]}}
```
