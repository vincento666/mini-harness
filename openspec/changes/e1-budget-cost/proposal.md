# E1-cost：预算与成本一等字段

## Why

Inspect 把 inference limits 当一等字段随结果报；HAL 用「准确率–成本」帕累托回答贵在哪、值不值；Harness or Model? 直接报 cost per solved task。E1 现在只有传单价时才算 `cost_usd`，`max_steps` / timeout 只是透传在 `run_args` 字符串里，没有 `cost_per_success`，A/B 的 cheaper 无从判断。

## What Changes

- 报告新增 `budget{max_steps, timeout_s, max_context_tokens, max_concurrency}`，取 minihns 实际生效值，不回显命令行。
- 新增 `scripts/eval/prices.toml`（模型 → input / cache-read / output 单价，带日期），`cost_usd` 默认可算。
- 新增 `cost_per_success` 与 `tokens_per_success`；A/B 的 cheaper 改用它。
- 字段完整性检查：缺 budget 任一键，或价格表有该模型而 `cost_usd` 为 null → 退出非 0。

## Impact

- 代码：`scripts/eval/run.py` 的报告块与价格加载；`scripts/eval/prices.toml`。
- 规格：`eval` 增加「预算与成本」Requirement。
- 测试：`scripts/eval/tests/test_runner.py` 增加 budget 完整性、价格表命中、缺字段退出非 0。
- 文档：`scripts/eval/README.md` 成本口径与价格表维护方式。

## Non-goals

- 不做汇率换算、多币种、账单对账。
- 不把价格写死进内核；内核仍只认显式单价。
- 不改变 provider usage 的采集方式。

## 前置与顺序

Wave 1 第三个；`e1-repeat-statistics` 的 cheaper CI 依赖本 change 的成本字段。
