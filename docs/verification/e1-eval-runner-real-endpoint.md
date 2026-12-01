# E1 真实端点验收与首次基线

**日期**：2026-12-01
**分支**：`change/e1-eval-runner`
**报告 commit**：`a30e618`
**provider / model**：`openrouter` / `qwen/qwen3.8-27b`
**输出目录**：`docs/verification/eval/2026-12-01/`

## 命令

```bash
# mock
uv run python scripts/eval/run.py --task all --mode mock \
  --out docs/verification/eval/2026-12-01/mock

# real
set -a && . ~/.config/minihns/openrouter.env && set +a
uv run python scripts/eval/run.py --task all --mode real \
  --provider openrouter --model qwen/qwen3.8-27b \
  --api-key-env OPENROUTER_API_KEY \
  --out docs/verification/eval/2026-12-01
```

## mock 基线

| 任务 | split | success | steps | tool_calls | tokens in/out | replay |
|---|---|---|---|---|---|---|
| fix-tests | held-in | true | 3 | 2 | 45 / 15 | 0 |
| cross-file-answer | held-in | true | 4 | 3 | 50 / 22 | 0 |
| small-refactor | held-out | true | 6 | 5 | 80 / 31 | 0 |

## real 基线

| 任务 | split | success | steps | tool_calls | tokens in/out | cache read/write | model_latency_ms | peak_context | max_concurrency | wall_clock | replay |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fix-tests | held-in | true | 7 | 8 | 5232 / 680 | 24736 / 0 | 28255.8 | 4913 | 2 | 29.550s | 0 |
| cross-file-answer | held-in | true | 2 | 3 | 3977 / 691 | 3904 / 0 | 7749.9 | 4125 | 3 | 8.630s | 0 |
| small-refactor | held-out | true | 4 | 5 | 8107 / 365 | 8192 / 0 | 8132.3 | 4326 | 2 | 9.389s | 0 |

## 结论与边界

- 三任务 mock 与 real 均 `success=true`，`replay=0`；真实报告落在 `docs/verification/eval/2026-12-01/<task>/report.json`，mock 报告在同目录的 `mock/` 下。
- `cross-file-answer` 的 `steps=2` 是因为模型在一步里并行读了三个文档；`max_concurrency=3` 来自 `tool/call` → `tool/result` 的真实重叠区间。
- `peak_context` 是单次非压缩请求的 `input_tokens + cache_read_tokens + cache_write_tokens` 最大值；`input_tokens` 只算未缓存输入，缓存读写单列。
- `model_latency_ms` 是 `model/request` → `model/response` 的非流式总延迟，不是首 token；`first_token_ms` 仍为 `null`（流式接入前）。
- `bytes_saved` 为 `null`（没有字节级读数）；`cost_usd` 为 `null`（未传单价）。
- 真实报告的 `human_review` 为 `null`、`valid=false`：还没有人复核 held-out 泄漏判定，**这不是一份有效基线**，不能当验收结论。
- 本验收只回答「真实端点能跑通、三任务能判定、replay 一致、指标可从日志派生」；不回答 harness 质量、模型排名或公开榜单。
