# E1 真实端点验收与首次基线

**日期**：2026-12-01
**分支**：`change/e1-eval-runner`
**报告 commit**：`f0afe6a`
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

| 任务 | split | success | steps | tool_calls | tokens in/out | wall_clock | replay |
|---|---|---|---|---|---|---|---|
| fix-tests | held-in | true | 5 | 5 | 8324 / 484 | 10.306s | 0 |
| cross-file-answer | held-in | true | 2 | 3 | 4131 / 481 | 6.121s | 0 |
| small-refactor | held-out | true | 5 | 7 | 998 / 520 | 10.303s | 0 |

## 结论与边界

- 三任务 mock 与 real 均 `success=true`，`replay=0`；真实报告落在 `docs/verification/eval/2026-12-01/<task>/report.json`，mock 报告在同目录的 `mock/` 下。
- `cross-file-answer` 的 `steps=2` 是因为模型在一步里并行读了三个文档，`tool_calls=3` 仍覆盖三份文档。
- 真实报告的 `human_review` 为 `null`、`valid=false`：还没有人复核 held-out 泄漏判定，**这不是一份有效基线**，不能当验收结论。
- `first_token_ms` 仍为 `null`（流式首 token 尚未接入）；`peak_context` / `compaction_count` / `bytes_saved` / `max_concurrency` / `approvals` / `denials` 目前是占位 0，不代表真实读数。
- 本验收只回答「真实端点能跑通、三任务能判定、replay 一致」；不回答 harness 质量、模型排名或公开榜单。
