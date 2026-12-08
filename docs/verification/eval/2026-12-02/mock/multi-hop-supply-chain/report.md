# Eval report: multi-hop-supply-chain (mock)

- commit: `d3285a9-dirty`
- provider: `mock`
- config: `{'label': 'default', 'run_args': []}`
- split: `held-in`
- human_review: `None`
- valid: `False`
- success: `True`
- steps: `2`
- tool_calls: `4`
- tokens: `200` in / `76` out
- cache: `0` read / `0` write
- first_token_ms: `1.5` (streamed `True`)
- model_latency_ms: `4.1`
- peak_context: `120`
- compaction_count: `0`
- tokens_saved: `0`
- wall_clock: `0.922s` (agent 457.9 ms / check 26.9 ms / replay 437.0 ms)
- max_concurrency: `4`
- approvals / denials: `0` / `0`
- cost_usd: `None`
- workspace: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-multi-hop-supply-chain-bcnhvw0f/workspace`
- session log: `/var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-multi-hop-supply-chain-bcnhvw0f/sessions/d3209b5434394b3a8bd99ca6f0805799.jsonl`
- agent exit: `0`
- check exit: `0`
- replay exit: `0`

## Agent output

```text
读四份文档不能。预计 2027-01-02 到达，晚 18 天。
d3209b5434394b3a8bd99ca6f0805799
工作区 /var/folders/wm/syp38_0539l6pvs1xjf7r9_w0000gn/T/mini-eval-multi-hop-supply-chain-bcnhvw0f/workspace
[answer]
```

## Check output

```text
(no output)
```
