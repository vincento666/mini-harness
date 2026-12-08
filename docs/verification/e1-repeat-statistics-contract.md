# e1-repeat-statistics 验证契约

**状态**：2026-12-02 propose 时立；实现前冻结下面口径。
**判据分层**：本 change 不进四道门禁（ADR-0034），验收按「`scripts/eval/tests/` 契约测试 + 真实端点 + 独立代理 UAT」三半。

## 被测对象

`scripts/eval/run.py` 的 `write_summary` 与 `compare_reports`（report / summary 两种输入）。

## 必须成立的行为（判据）

1. **summary 带 CI**：`summary.json` 的 `success_ci` 有 `low` / `high` / `method`（`runs < 10` 用 `wilson`，否则 `bootstrap`）；每个指标在 `runs >= 2` 时写 `ci_low` / `ci_high`，否则为 `null`。`success_ci` 与 `samples` 缺失即视为「缺 CI 的 summary」。
2. **pass 指标**：`k = 3`；`pass_at_k` 用无偏估计 `1 − C(n−c,k)/C(n,k)`；`pass_hat_k` = 全过组数 / ⌊n/k⌋；`n < k` 时两者为 `null`。
3. **检验力说明**：summary 写 `power`，钉 `delta_pp = 10`、`runs_per_side = 193`（p=0.5 最坏情形、95% CI 半宽 < 5 pp）。
4. **配对 bootstrap**：两份 summary compare 时按 run 下标配对，对每个指标做 1000 次重采样差值（B − A），给 95% 百分位 CI；`samples_per_side` 写实际配对数；CI 含 0 → `insufficient`，不含 0 才给方向。
5. **拒绝对比缺 CI 的 summary**：任一输入含 `runs` 但缺 `success_ci` / `samples` / `metrics` → 退出非 0，stderr 说明缺哪个字段，且不产出 `compare.json`。
6. **report 对比不回归**：两份 `report.json` 仍走原描述性路径（`samples_per_side = 1`），字段与结论不变。

## 测试策略

- `scripts/eval/tests/test_runner.py`：summary 字段与 Wilson 分支、A=B 差值 CI 含 0、注入 10 pp 差值 CI 不含 0、缺 CI 的 summary 被 CLI 拒绝、report 旧路径不回归。
- 变异（收尾）：bootstrap 差值方向取反、CI 百分位换成 min/max、pass_hat_k 漏算组数、缺 CI 检查失效——每个变异至少被一条测试杀死。
- 真实端点：同一任务两配置各 ≥3 trial，compare 能给出带 CI 的更快 / 更省 / 更稳（或明确 insufficient）。

## 不验证什么

- 不把统计挂进 pre-commit、CI 或四道门禁。
- 不做自动显著性裁决，不引入 Bayesian / 多模型排名。
- 不改变 `report.json` 的单次运行字段语义。

## 外部依赖与风险

- **真实端点**：`qwen/qwen3.8-27b` 经 OpenRouter，密钥只在环境变量；≥3 trial 仍可能 CI 含 0，属预期，不篡改判据。
- **bootstrap 可复现性**：固定 seed（`20261202`）与重采样次数（`1000`），跨机器应一致。
