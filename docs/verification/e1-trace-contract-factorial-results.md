# 9b54f9d9 × compaction：2×2 factorial 实验结果

**日期**：2026-12-03　**状态**：已跑完 12 次
**端点**：OpenRouter `qwen/qwen3.8-27b`（`OPENROUTER_API_KEY`，未用代理）
**设计**：见 `docs/verification/e1-trace-contract-factorial-design.md`

## 跑法

四个 cell 各 `--repeat 3`，产物在 `docs/verification/eval/2026-12-03/factorial/9b54f9d9/<cell>/`：

```bash
set -a; . ~/.config/minihns/openrouter.env; set +a
uv run python scripts/eval/run.py --task 9b54f9d9-35ee-4a14-b62f-d130ea00317f --mode real \
  --tasks-root .tmp/factorial/a24 \
  --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY \
  --run-arg=--config=$PWD/.tmp/factorial/cfg/aggressive.toml \
  --repeat 3 --out docs/verification/eval/2026-12-03/factorial/9b54f9d9/a24-aggressive
```

- 固定 `window=16000`；default = threshold 0.8 / retain 0.16，aggressive = 0.6 / 0.08。
- 任务副本只改 `meta.json` 的 `--max-steps`（24 / 40），因为 runner 会把任务 `run_args` 追加在 CLI `--run-arg` 之后。

## 预检

`a24-aggressive` 单跑一次：13 步、2 次压缩、`success=false`、`peak_context=8785`。压缩确实触发，预检门通过；预检产物留在 `.tmp/factorial/precheck/`，不进入 12 次样本。

## 结果

| cell | success | steps (mean) | compaction_count（三次） | tokens_saved（三次） | peak_context（三次） | cost（三次） |
|---|---|---|---|---|---|---|
| a24-default | 2/3 | 16.0 | 1 / 2 / 1 | 1592 / 0 / 1567 | 15652 / 16741 / 19148 | $0.0291 / $0.0299 / $0.0290 |
| a24-aggressive | 1/3 | 15.0 | 2 / 3 / 4 | 1689 / 11644 / 1733 | 11795 / 10269 / 33518 | $0.0184 / $0.0219 / $0.0759 |
| a40-default | 1/3 | 21.3 | 2 / 2 / 1 | 94 / 1685 / 1329 | 14271 / 13443 / 16811 | $0.0277 / $0.0372 / $0.0305 |
| a40-aggressive | 1/3 | 18.3 | 4 / 4 / 4 | 8611 / 5815 / 7694 | 11989 / 15911 / 15850 | $0.0386 / $0.0391 / $0.0468 |

- 12 次全部 `failure_tags=[]`；失败是答案不对，不是步数截断、提前收尾或上下文超限。
- 12 次都没有出现“压缩后重复读同一文件”（按 `steps.json` 的 `read` + `arguments_hash` 去重检测）。
- 总成本 **$0.424**（比设计估计的 $0.24 高，主要是 40 步格与高 token 轮次）。

## 归因

1. **步预算 A 没有正向效应**：24 步 default 2/3，40 步 default 1/3；本轮的运行步数都在 10–23，40 步上限从未成为约束。此前 24 步下 1/3 的两次截断本轮没有复现，说明该题的 run-to-run 方差大于预算差。Fisher 精确检验 3/6 vs 2/6，`p=1.0`。
2. **压缩激进程度 B 没有成功率效应**：default 合计 3/6，aggressive 合计 2/6，`p=1.0`。但 B 明显改变了过程量：a40 格里 compaction 从 5 次升到 12 次，`tokens_saved` 从约 3.1k 升到约 22.1k，`peak_context` 从 13–17k 降到 12–16k。
3. **失败不是 harness 机制失败**：所有失败 run 都自然结束（`failure_tags=[]`、无 `MAX_STEPS`/`CONTEXT_WINDOW_EXCEEDED`），`steps.json` 里也没有压缩后回读。这支持原判断：`9b54f9d9` 的瓶颈在模型对 zip/Excel/XML 的操作与推理，不在步预算或压缩档位。
4. **aggressive 的代价可见**：更早压缩带来更多压缩次数与更长输出 token（a24-aggressive 有一次 `output_tokens=31261`），但没有换来成功率。

## 结论与下一步

按设计判定表，落在「都无差异 / 方向相反 → 这两颗旋钮不是该题瓶颈」。**不调整默认步预算与压缩参数**；下一步若要改善 `9b54f9d9`，应转去看文件解析/工具能力或提示词，而不是继续调预算与压缩。

## 限制

- 单题、n=3、无 `seed` / `temperature` 控制；只能作方向性证据，不能外推到 GAIA 全量。
- 40 步从未成为约束，A 的“高预算”水平在本轮实际上没有被检验到极端；若要把预算当因子，应先找一道确定会被预算截断的题。
- 与 2026-12-03 的 `gaia-validation-n3`（24 步、a24-default 等价配置）相比，本轮 a24-default 从 1/3 变成 2/3，再次说明单题 n=3 的波动需要更大样本才能分辨。
