# 9b54f9d9 × compaction：2×2 factorial 实验方案

**日期**：2026-12-03　**状态**：已跑完，结果见 `docs/verification/e1-trace-contract-factorial-results.md`
**定位**：探索性实验，不进四道门禁、不进完成判据；目的是验证 `steps.json` 能否把“预算 / 压缩”两个模块的边际效应分开，而不是给单题下统计定论。

## 问题

GAIA validation `9b54f9d9-35ee-4a14-b62f-d130ea00317f`（L3，zip + Excel + XML）在 24 步预算、n=3 下只有 1/3 成功，两次在 24/24 被截断，失败标签是“预算用尽 + 未验证”。两个可调模块可能同时作用：

- **步预算**：成功那次 14 步，失败两次 24 步截断；多给预算是否能让模型走完？
- **压缩策略**：文件解析会累积大量工具输出；更早/更狠地压缩是否减少上下文压力，还是让模型丢失已读事实、反而更差？

## 设计

| 因子 | 水平 | 取值 |
|---|---|---|
| A 步预算 | 24 / 40 | `meta.json` 的 `--max-steps` |
| B 压缩策略 | default / aggressive | `mini.config.toml` 的 `compaction_threshold_ratio` / `compaction_retain_ratio` |

- default：`threshold=0.8`、`retain=0.16`（当前 `src/mini_harness/context/budget.py` 默认）。
- aggressive：`threshold=0.6`、`retain=0.08`（更早触发、保留更少尾部）。
- 固定 `window=16000`（两份配置都写），让压缩在该题上确实可能触发；这是背景常量，不作为因子。
- 固定 provider `openrouter`、模型 `qwen/qwen3.8-27b`、`--api-key-env OPENROUTER_API_KEY`、默认审批与沙箱。
- 每格 n=3，共 12 次；`--repeat 3` 写 `run-1..3` 与 `summary.json`。

### 为什么不能直接 `--run-arg=--max-steps=40`

`run.py` 的 `run_command` 追加顺序是：`args.run_arg` → 任务 `meta.json` 的 `run_args` → `bad_args`（见 [run.py L585-L587](file:///Users/vincento/work/develop/mini-harness/scripts/eval/run.py#L585-L587)）。argparse 后者覆盖前者，所以生成的 GAIA 任务里 `--max-steps=24` 会压掉 `--run-arg=--max-steps=40`。必须准备两份任务副本，只改 `meta.json`。

## 准备

```bash
GEN=$HOME/.mini-harness/eval-cache/generated/gaia-validation
TASK=9b54f9d9-35ee-4a14-b62f-d130ea00317f
mkdir -p .tmp/factorial/{a24,a40,cfg}
cp -R "$GEN/$TASK" .tmp/factorial/a24/
cp -R "$GEN/$TASK" .tmp/factorial/a40/

python - <<'PY'
import json
from pathlib import Path
for root, steps in (("a24", 24), ("a40", 40)):
    meta_path = Path(".tmp/factorial") / root / "9b54f9d9-35ee-4a14-b62f-d130ea00317f" / "meta.json"
    meta = json.loads(meta_path.read_text())
    meta["run_args"] = [f"--max-steps={steps}"]
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
PY
```

两份配置：

```bash
cat > .tmp/factorial/cfg/default.toml <<'TOML'
window = 16000
compaction_threshold_ratio = 0.8
compaction_retain_ratio = 0.16
TOML
cat > .tmp/factorial/cfg/aggressive.toml <<'TOML'
window = 16000
compaction_threshold_ratio = 0.6
compaction_retain_ratio = 0.08
TOML
```

## 跑法

四个 cell 各一条命令；先跑 `a24-aggressive` 做预检。

```bash
TASK=9b54f9d9-35ee-4a14-b62f-d130ea00317f
OUT=docs/verification/eval/2026-12-03/factorial/9b54f9d9

uv run python scripts/eval/run.py --task "$TASK" --mode real \
  --tasks-root .tmp/factorial/a24 \
  --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY \
  --run-arg=--config="$PWD/.tmp/factorial/cfg/aggressive.toml" \
  --repeat 3 --out "$OUT/a24-aggressive"

# 预检通过后，其余三格同理：
#   a24-default   : --tasks-root .tmp/factorial/a24 --config default.toml
#   a40-default   : --tasks-root .tmp/factorial/a40 --config default.toml
#   a40-aggressive: --tasks-root .tmp/factorial/a40 --config aggressive.toml
```

### 预检门（必须先过）

```bash
python - <<'PY'
import glob, json
files = glob.glob("docs/verification/eval/2026-12-03/factorial/9b54f9d9/a24-aggressive/run-*/steps.json")
counts = [sum(len(step["compactions"]) for step in json.load(open(f))["steps"]) for f in files]
print("runs:", len(files), "compactions:", counts)
assert files and any(counts), "压缩未触发：先改 B 的口径再继续"
PY
```

若三次都 `compactions=[]`：B 改为“窗口压力”两水平（`window=12000` vs `8000`，其余默认），仍用同一 2×2；**不静默把 B 换成未实现的功能**（如工具输出截断），要改口径就回来改本文档。

## 指标（逐 run）

来自 `report.json`：

- `success`、`steps`、`peak_context`、`compaction_count`、`tokens_saved`、`cost_usd`、`failure_tags`。

来自 `steps.json`（本次新增的归因面）：

- 每步 `stop_reason` 分布、`compacted` 的步数、压缩前后 token、`tools[].outcome`（失败/超时/围栏）、`model.responses[].finish_reason`。
- 关键判据：24 步格子里失败 run 的最后一步是否 `stop_reason=MAX_STEPS`；压缩后是否出现“重新读已读文件”（由 `tools[].name`/`arguments_hash` 重复检测）。

## 分析

- 二值结果：报告 4 个 cell 的 `k/n`、Wilson 95% CI；边际比较用 Fisher 精确检验（A 的 6 vs 6、B 的 6 vs 6）。n=3/格，任何检验都只有方向性，不写“显著”。
- 连续量（steps、tokens、compaction 次数）：报告中位数与 bootstrap（10k 次）差值 95% CI；可附 Mann-Whitney，但 n=3 的最小 p≈0.1，不当结论。
- **不做配对检验**：CLI 没有 `seed` / `temperature` 开关（`grep seed|temperature src/mini_harness` 为空），无法固定随机性；`run-1..3` 只是重复，不是配对样本。不使用 McNemar/Wilcoxon。
- 交互：12 个观测不足以稳定拟合 logistic 回归；只做 cell 均值/计数对比，结论标“探索性”。

## 判定表

| 观察 | 解释 | 下一步 |
|---|---|---|
| 只有 A 主效应（40 步更好，两档压缩差不多） | 瓶颈是步预算，不是上下文 | 优先做预算/计划模块；压缩保持默认 |
| 只有 B 主效应（aggressive 更好/更差） | 压缩策略直接作用于该题 | 用 `steps.json` 定位压缩步，再决定改策略还是改工具输出 |
| 交互：aggressive 只在 24 步有帮助、40 步拖累 | 压缩收益取决于剩余预算 | 做“按剩余预算切换压缩档”的自适应策略 |
| 都无差异，失败仍是 `MAX_STEPS` | 模型在文件操作上打转，不是这两颗旋钮 | 转去看工具/解析能力，别继续调预算与压缩 |
| 压缩后重复读同一文件 | 摘要丢了事实，模型被迫回读 | 压缩保留策略或摘要提示词是候选改动 |

## 成本与风险

- 12 次；24 步约 $0.015/次、40 步约 $0.025/次，合计约 **$0.24**（上界），失败重跑另计。
- provider 403 / 额度事故：整批作废并记录，不把 `steps=1`、token 0 的 run 当样本（沿用 `e1-real-benchmark-subsets-real-endpoint.md` 的处置）。
- 单题、n=3、无随机性控制：结论只用于**排序候选改动**，不能外推到 GAIA 全量或公开榜单。
- 产物在 `docs/verification/eval/2026-12-03/factorial/9b54f9d9/`；本实验不改变 `main` 的默认值。
