# e1-real-benchmark-subsets 真实端点验收

**日期**：2026-12-03　**端点**：OpenRouter `qwen/qwen3.8-27b`（`https://openrouter.ai/api/v1`，`OPENROUTER_API_KEY` 取自仓库外 `~/.config/minihns/openrouter.env`；未使用 `--proxy`）。**模型**：`qwen/qwen3.8-27b`，温度与其余参数走默认。

## 跑法

```bash
GEN=$HOME/.mini-harness/eval-cache/generated
uv run python scripts/eval/run.py --task all --mode real \
  --tasks-root $GEN/tau-bench-retail --provider openrouter --model qwen/qwen3.8-27b \
  --api-key-env OPENROUTER_API_KEY --repeat 3 \
  --out docs/verification/eval/2026-12-02/tau-bench-retail-n3
uv run python scripts/eval/run.py --task all --mode real \
  --tasks-root $GEN/gaia-validation --provider openrouter --model qwen/qwen3.8-27b \
  --api-key-env OPENROUTER_API_KEY --repeat 3 \
  --out docs/verification/eval/2026-12-03/gaia-validation-n3
```

两套任务都先通过 `--validate-tasks`：τ-bench 6/6 oracle 通过且 null 全部失败；GAIA 6/6 标 `oracle: absent`、null 全部失败。

## τ-bench retail（6 题 × 3 trial，16 步预算）

| task | success | pass@3 | pass^3 | steps (mean/min/max) | cost/run |
|---|---|---|---|---|---|
| tau-retail-017 | 3/3 | 1.0 | 1.0 | 5.0 / 5 / 5 | $0.008 |
| tau-retail-061 | 3/3 | 1.0 | 1.0 | 7.0 / 6 / 9 | $0.009 |
| tau-retail-073 | 3/3 | 1.0 | 1.0 | 6.3 / 6 / 7 | $0.016 |
| tau-retail-075 | 3/3 | 1.0 | 1.0 | 7.3 / 6 / 9 | $0.018 |
| tau-retail-086 | 3/3 | 1.0 | 1.0 | 10.3 / 9 / 13 | $0.014 |
| tau-retail-088 | 3/3 | 1.0 | 1.0 | 7.3 / 7 / 8 | $0.009 |

**合计 18/18 成功、pass^3 全 1.0、总成本约 $0.222。**

## GAIA validation（6 题 × 3 trial，24 步预算）

| task | level | success | pass@3 | pass^3 | steps (mean/min/max) | 失败标签 |
|---|---|---|---|---|---|---|
| f918266a | 1 | 3/3 | 1.0 | 1.0 | 4.0 / 4 / 4 | — |
| 389793a7 | 1 | 3/3 | 1.0 | 1.0 | 8.3 / 6 / 10 | — |
| 7cc4acfa | 2 | 3/3 | 1.0 | 1.0 | 9.3 / 7 / 14 | — |
| 076c8171 | 2 | 3/3 | 1.0 | 1.0 | 7.0 / 4 / 10 | — |
| 9b54f9d9 | 3 | 1/3 | 1.0 | 0.0 | 20.7 / 14 / 24 | 2× 24 步预算用尽 + 未验证 |
| 9e1fc53b | 3 | 0/3 | 0.0 | 0.0 | 3.0 / 2 / 5 | 3× 提前收尾 + 未验证 |

**合计 13/18 成功、4 题 pass^3 = 1.0、总成本约 $0.270。**

## 发现

1. **默认 8 步会截断多变更题**：τ-086 在 8 步下 0/3 且标 `premature_termination`，16 步下 3/3（实际 9–13 步）。已把 τ-bench 生成任务固定为 16 步，8 步原始结果留在 `docs/verification/eval/2026-12-02/tau-bench-retail-n3-budget8/` 作对照。
2. **文件解析题需要更多步**：GAIA `9b54f9d9`（zip + Excel + XML）16 步 1/3，24 步仍 1/3，两次在 24/24 步被截断；成功那次 14 步。24 步结果留在 `docs/verification/eval/2026-12-03/gaia-validation-n3/`，16 步旧结果在 `.../2026-12-02/gaia-validation-n3-budget16/`。这是模型在长文件操作上打转，不是判据错误。
3. **`9e1fc53b` 是真实模型失败**：WoW 五人队逻辑题，3 次都在 2–5 步提前收尾且答案错误（一次把答案写进对话而没写 `answer.txt`）；不属于预算或基础设施问题。
4. **provider 额度事故不计入验收**：GAIA 首轮批次中途遇到 OpenRouter `403 Key limit exceeded ($3/$3)`，受影响运行 `steps=1`、token 0、agent output 带 `PROVIDER_HTTP_STATUS: HTTP 403`，已整体作废并在额度恢复后用 24 步重跑；τ-bench 18 次在事故前完成，保留有效。
5. **不可比性**：两套都是本 harness 的单轮适配，τ-bench 不接官方用户模拟器、GAIA 只取本地可解 6 题，结果不能与公开榜单直接比较。

## 结论

真实端点这一半**通过**：两套任务均可生成、可判分、`oracle: absent` 与 null 基线成立，n=3 汇总可读且失败可归因。τ-bench 6/6 题全过；GAIA 4/6 题全过，两个 L3 题分别暴露了文件操作打转与逻辑题提前收尾。
