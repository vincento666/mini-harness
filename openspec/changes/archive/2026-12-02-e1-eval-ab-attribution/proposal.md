# E1b：同任务 A/B 对比与归因

## Why

E2（组件接缝）的前置要求是「E1 能对同一任务做 A/B 并归因」。现状的 runner 只能记录单次运行：`commit` 与 `provider` 有，但**配置身份**（同一代码下的不同参数）没有字段，也没有把两次运行放在一起比较的产物。缺这两样，任何「换配置是否更好」的判断都只能人肉对 JSON。

本 change 只补最小机制：报告记录配置标签与透传参数；新增 `--compare` 产出指标差值与描述性归因。不做统计显著性、不做自动调参、不做模型排名（ADR-0034）。

## What Changes

- **配置身份**：`run.py` 新增 `--config-label`（默认 `default`）与可重复的 `--run-arg`，追加给 `minihns run`；报告的 `config` 字段记录两者。
- **对比**：`run.py` 新增 `--compare A_report.json B_report.json`，写 `compare.json` / `compare.md`：逐指标给出 A、B、差值、百分比；归因分三问——更快（`model_latency_ms`，缺省回退 `wall_clock`）、更省（总 token）、更稳（success 是否不同；同分则声明样本不足）。
- **边界**：`--compare` 要求两侧 `task` / `split` / `mode` 相同，否则非 0；产物显式写 `samples_per_side=1` 与「描述性、非统计显著」；`commit` 不同只加警告，不阻断。
- **文档**：`scripts/eval/README.md` 补 A/B 跑法与 compare 字段。

## Impact

- 代码：只改 `scripts/eval/run.py` 与测试；内核不变。
- 规格：`eval` 能力新增一条 Requirement（A/B 与归因）。
- 测试：`scripts/eval/tests/test_runner.py` 增 `config` 字段与 compare 判据，不进四道门禁。
- 文档：README；验证契约与 UAT 骨架各一份。

## Non-goals

- 统计显著性、置信区间、多轮重复的自动采样。
- 自动搜索配置、模型路由、排行榜。
- 把 A/B 结果作为 change 验收判据（ADR-0034）。
- 改报告既有 30 个字段的口径。

## 人裁与依赖

1. **对比口径**：更快 = `model_latency_ms`（无则 `wall_clock`）；更省 = 未缓存 + cache read + cache write + output 四者之和；更稳 = 只看 success 差异，单次运行不下稳定性结论。人可在实现后调整。
2. **依赖**：本 change 叠加在 `change/e1-terminal-bench-adapter` 之上（两者都改 `scripts/eval/`），合入顺序应先 E1a 后本 change。
3. **真实 A/B**：mock 先跑通机制；真实端点跑 A/B 会花钱，需人明确授权后再执行。
