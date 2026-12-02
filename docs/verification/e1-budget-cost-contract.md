# e1-budget-cost 验证契约

**状态**：2026-12-02 propose 时立；实现前冻结下面口径。
**判据分层**：本 change 不进四道门禁（ADR-0034），验收按「`scripts/eval/tests/` 契约测试 + 真实端点 + 独立代理 UAT」三半。

## 被测对象

`scripts/eval/run.py` 的报告 budget / 成本块与 compare 的 cheaper 归因；`scripts/eval/prices.toml`。

## 必须成立的行为（判据）

1. **budget 取实际生效值**：`budget.max_steps` 取该次运行 `session/start.max_steps`（受 `--run-arg` 与任务 `meta.json` 的 `run_args` 影响）；`budget.max_context_tokens` 取 `session/start.window`；`budget.timeout_s = 30`（bash 工具默认上限）；`budget.max_concurrency = 8`（tool-pipeline 并行上限）。镜像 `--mode null` 没有会话日志，四键为 `null` 但键必须存在。
2. **字段完整性**：`report.json` 固定 35 字段；缺 `budget` 任一键，或非 null 模式下 budget 有 `null` 值 → 退出非 0 并指出缺哪个键。
3. **价格表**：`prices.toml` 按模型名加载；优先级为 provider 账单 > 显式单价 flag > 价格表；命中价格表时 `cost_source = "price_table"` 且 `cost_usd` 非 null。价格表命中而 `cost_usd` 仍为 null → 退出非 0。
4. **每成功成本**：`cost_per_success = cost_usd / max(successes, 1)`，`tokens_per_success = total_tokens / max(successes, 1)`；report 用本次运行的 success（0/1），summary 用汇总 successes。
5. **cheaper 改用每成功成本**：compare 两侧 `cost_per_success` 都非 null 时用它，否则回退 `total_tokens`；产物中的 `attribution.cheaper.metric` 必须注明实际用了哪个。
6. **不回归**：`report.json` 原有 32 字段语义不变；`--compare` 的 report / summary 两条路径都仍可跑。

## 价格表口径

- 位置 `scripts/eval/prices.toml`；每个模型一张表：`input_per_mtok` / `cache_read_per_mtok` / `output_per_mtok` / `as_of`。
- 单价是估算值，不是账单；provider 返回 `cost_usd` 时一律以账单为准。
- 当前只登记真实端点用到的 `qwen/qwen3.8-27b`；新增模型必须同时写 `as_of` 与来源注释。

## 测试策略

- `scripts/eval/tests/test_runner.py`：budget 生效值（`--run-arg=--max-steps=4`）、价格表命中、缺 budget 键的完整性检查、summary 的 `cost_per_success`、compare cheaper 选 `cost_per_success`。
- 变异（收尾）：budget 读命令行默认值而非 `session/start`、价格表命中不生效、`max(successes,1)` 改成直接除、缺键检查失效——每个变异至少被一条测试杀死。
- 真实端点：一次运行，报告 budget 与 `session/start` 一致，`cost_usd` / `cost_per_success` 可解释。

## 不验证什么

- 不做汇率、多币种、账单对账。
- 不把价格写死进内核；内核仍只认显式单价。
- 不改变 provider usage 采集方式。

## 外部依赖与风险

- **价格失真**：`prices.toml` 是人工快照，只能用于相对比较；provider 账单优先。
- **timeout / concurrency 是上限**：单次 bash 可以用更小的 `timeout_seconds`，实际并发也可能低于 8；budget 记的是运行侧上限，不是观测值。
