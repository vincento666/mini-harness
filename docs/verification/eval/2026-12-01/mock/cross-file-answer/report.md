# Eval report: cross-file-answer (mock)

- commit: `6a34fea`
- provider: `mock`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `True`
- steps: `4`
- tool_calls: `3`
- tokens: `50` in / `22` out
- cache: `0` read / `0` write
- first_token_ms: `1.5` (streamed `True`)
- model_latency_ms: `7.2`
- peak_context: `20`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `0.842s` (agent 423.3 ms / check 25.2 ms / replay 393.2 ms)
- max_concurrency: `1`
- approvals / denials: `0` / `0`
- cost_usd: `None`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-cross-file-answer-5xxxpq32/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-cross-file-answer-5xxxpq32/sessions/7e41ce660c6b41e08ee93913390e9afe.jsonl`
- agent exit: `0`
- check exit: `0`
- replay exit: `0`

## Agent output

```text
读日志文档读重试文档读围栏文档日志是只追加的 event log；重试只在首个 delta 之前，429/5xx 重试一次；写文件前必须先读（read-before-write CAS）。
7e41ce660c6b41e08ee93913390e9afe
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-cross-file-answer-5xxxpq32/workspace
[answer]
```

## Check output

```text
(no output)
```
