# e1-budget-cost — DSH 对齐复核

**日期**：2026-12-02　**结论口径**：`aligned / simplified / deferred`；无对照记 `deferred` 并注明。

## 一手资料

- `deepseek-ai/deepseek-harness@841f76d3c51966375ebed9b25512ebce4ac02079`
  - [`BENCHMARK.md`](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/BENCHMARK.md)
  - 仓库树检索：`git/trees/841f76d…?recursive=1`，按 `budget|cost|price|usage|limit` 过滤
- 结论沿用 `docs/verification/e1-eval-runner-dsh-review.md`：DSH 没有 eval runner，也没有成本 / 预算报告字段。

## 对照结论

| 项 | DSH 一手 | 本 change | 结论 |
|---|---|---|---|
| 形状 | 无 budget / prices / cost_per_success 数据结构；`session/start` 只有 `max_steps` / `window` 等运行参数 | 报告加 `budget{}`、`cost_per_success`、`tokens_per_success`；`scripts/eval/prices.toml` | `deferred`（无对照；mini 自有报告形状） |
| 机制 | 无价格表加载与成本估算代码 | 运行侧按模型查表估算，provider 账单优先 | `deferred`（无对照） |
| 语义 | 无「价格命中但成本为 null 即失败」的规则 | 缺 budget 键 / 命中价格表却无成本 → 退出非 0 | `deferred`（无对照） |
| 不变量 | 无评测成本相关不变量 | 只读日志与 `session/start`，不碰 A–F | `deferred` |

## 明确不声称对齐 DSH 的部分

1. `budget` 的四个键与 `prices.toml` 是 E1 自建；不能写「对齐 DSH」。
2. `timeout_s = 30`（bash 工具默认）与 `max_concurrency = 8`（tool-pipeline 规格上限）是**运行侧默认上限**，不是命令行回显；`max_steps` 与 `max_context_tokens` 取自 `session/start` 的实际生效值。
3. 价格表只用于 provider 不返回账单时的估算；不做汇率、多币种、账单对账。
