# e1-repeat-statistics — DSH 对齐复核

**日期**：2026-12-02　**结论口径**：`aligned / simplified / deferred`；无对照记 `deferred` 并注明。

## 一手资料

- `deepseek-ai/deepseek-harness@841f76d3c51966375ebed9b25512ebce4ac02079`（dsh 0.2.3-alpha.3）
  - [`BENCHMARK.md`](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/BENCHMARK.md)
  - 仓库树检索：`git/trees/841f76d…?recursive=1`，按 `eval|evals|evaluation|benchmark|statistics|bootstrap|confidence` 过滤
- 结论沿用 `docs/verification/e1-eval-runner-dsh-review.md`：DSH 没有 eval runner，也没有重复运行 / 统计推断的任何实现。

## 对照结论

| 项 | DSH 一手 | 本 change | 结论 |
|---|---|---|---|
| 形状 | 无 summary / 重复运行 / CI 的数据结构 | `summary.json` 增加 `success_ci`、`metrics[*].ci_low/ci_high`、`pass_*`、`samples`、`power` | `deferred`（无对照；mini 自有） |
| 机制 | 无 bootstrap / Wilson / 配对比较代码 | 自写 bootstrap + Wilson，不新增依赖 | `deferred`（无对照；可由 `statistics` + 标准库完成） |
| 语义 | 无「样本不足」「CI 含 0」判定 | 缺 CI 字段拒绝 compare；CI 含 0 即不可分辨 | `deferred`（无对照） |
| 不变量 | 无评测相关不变量 | 只读报告/日志，不碰 A–F | `deferred` |

## 明确不声称对齐 DSH 的部分

1. 统计量、显著性口径与检验力说明都是 E1 自建，不能写「对齐 DSH」。
2. 不做自动显著性裁决（proposal Non-goals），只给出 CI 与方向，结论由人读。
3. 若未来 DSH 提供官方评测统计口径，本 change 的字段命名需重新对齐；触发条件写在 proposal「前置与顺序」。
