# E1 真实端点验收与首次基线

**日期**：2026-12-01
**分支**：`change/e1-eval-runner`
**报告 commit**：`6a34fea`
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

| 任务 | split | success | steps | tool_calls | tokens in/out | first_token_ms | replay |
|---|---|---|---|---|---|---|---|
| fix-tests | held-in | true | 3 | 2 | 45 / 15 | 数值（毫秒级） | 0 |
| cross-file-answer | held-in | true | 4 | 3 | 50 / 22 | 数值（毫秒级） | 0 |
| small-refactor | held-out | true | 6 | 5 | 80 / 31 | 数值（毫秒级） | 0 |

mock 的 `streamed=true`，`first_token_ms` 是 mock provider 立即吐 delta 的毫秒数（个位数毫秒，仅证明字段接线，不当作性能读数）。

## real 基线

| 任务 | split | success | steps | tool_calls | tokens in/out | cache read/write | first_token_ms | model_latency_ms | peak_context | max_concurrency | wall_clock | replay |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fix-tests | held-in | true | 8 | 9 | 16021 / 706 | 18400 / 0 | 2462.7 | 25660.6 | 4810 | 2 | 26.415s | 0 |
| cross-file-answer | held-in | true | 2 | 3 | 7883 / 521 | 0 / 0 | 2329.8 | 10001.1 | 4127 | 3 | 10.467s | 0 |
| small-refactor | held-out | true | 5 | 8 | 8551 / 715 | 13056 / 0 | 11681.6 | 27775.7 | 4904 | 3 | 28.454s | 0 |

## 结论与边界

- 三任务 mock 与 real 均 `success=true`，`replay=0`；真实报告落在 `docs/verification/eval/2026-12-01/<task>/report.json`。
- 三任务真实运行的 `streamed=true`，`first_token_ms` 分别为 2462.7 / 2329.8 / 11681.6 ms，都小于同任务的 `model_latency_ms`（25660.6 / 10001.1 / 27775.7）；首 token 抢先于整段响应的判据成立。
- `cross-file-answer` 的 `steps=2` 是因为模型在一步里并行读了三个文档；`max_concurrency=3` 来自 `tool/call` → `tool/result` 的真实重叠区间。
- `peak_context` 是单次非压缩请求的 `input_tokens + cache_read_tokens + cache_write_tokens` 最大值；`input_tokens` 只算未缓存输入，缓存读写单列。
- `first_token_ms` 取自 `model/response.payload.first_token_ms`（请求起点到第一个非空正文或思考 delta）；`model_latency_ms` 是 `model/request` → `model/response` 的总延迟。前者不再是 `null`。
- `bytes_saved` 为 `null`（没有字节级读数）；`cost_usd` 为 `null`（未传单价）。
- 真实报告的 `human_review` 为 `null`、`valid=false`：还没有人复核 held-out 泄漏判定，**这不是一份有效基线**，不能当验收结论。
- 本验收只回答「真实端点能跑通、三任务能判定、replay 一致、指标可从日志派生」；不回答 harness 质量、模型排名或公开榜单。
