# E1 评测推进：重复运行与统计推断（2026-12-02）

**定位**：本笔记记录 E1 Wave 1 第二件 `e1-repeat-statistics` 的推进过程与结论。§1–§3 是本轮已落地、可复核的事实（代码 / 测试 / 证据路径）；§4 是裁决与教训；§5 是下一步。对外行为以 `openspec/specs/eval/spec.md` 为准。

**一句话**：E1 从「单次分数 + 描述性差异」升级为「重复运行的 95% CI + `pass@k` / `pass^k` + 配对 bootstrap 比较」，并显式区分「统计上可分辨」与「样本量够不够」。

---

## 1. 为什么做

单次运行没有误差棒。`--repeat` 原来只出 count / mean / std / min / max，`--compare` 固定 `samples_per_side=1`，产物自述「非统计显著」。两个配置相差 10 pp 时，凭均值无法判断是真实差异还是抽样噪声；HAL 上 `pass@3` 与 `pass^3` 也能差一倍。

本轮的完成判据（roadmap 钉值）：

1. 同一配置的两份 summary，差值 CI 含 0；
2. 注入 10 pp 差异（n=400）时，差值 CI 不含 0；
3. 缺 CI 字段的旧 summary 被 compare 拒绝并退出非 0。

## 2. 交付了什么

### 2.1 summary 的统计量

| 字段 | 口径 |
|---|---|
| `success_ci` | 成功率的 95% CI；`runs < 10` 用 Wilson，否则用固定种子（`20261202`）的 bootstrap（1000 次） |
| `metrics.<key>.ci_low/ci_high` | 各指标均值的 95% bootstrap CI；`runs < 2` 为 `null` |
| `pass_at_k` | `k = 3`，无偏估计 `1 − C(n−c,k)/C(n,k)` |
| `pass_hat_k` | 连续 3 次全过的组占比，`groups = ⌊n/3⌋` |
| `power` | `delta_pp = 10`、`runs_per_side = 193`（p=0.5 最坏情形、95% CI 半宽 < 5 pp） |
| `samples` | 逐轮原始值，供 compare 做配对 bootstrap |

### 2.2 compare 的两条路径

- **report.json**：保持原描述性路径，`samples_per_side = 1`，不回归。
- **summary.json**：按 run 下标配对，对每个指标做 1000 次 bootstrap 差值（B − A）并给 95% CI；`samples_per_side` 写实际配对数。
- CI 含 0 → `insufficient`；不含 0 才给方向。summary 缺 `success_ci` / `samples` / `metrics` 任一字段 → 退出 2，不产出 `compare.json`。
- 新增 `power` / `underpowered`：每侧少于 193 trial 时，表格的「可分辨」列降级为「描述性（样本不足）」。

### 2.3 关键代码位置

- [run.py](file:///Users/vincento/work/develop/mini-harness/scripts/eval/run.py)：`wilson_interval`、`bootstrap_mean_ci`、`paired_bootstrap_delta`、`pass_metrics`、`power_notes`、`write_summary`、`compare_summaries`。
- [test_runner.py](file:///Users/vincento/work/develop/mini-harness/scripts/eval/tests/test_runner.py)：新增 5 条判据（summary 字段、A=B、10 pp、缺 CI、`pass^k` 计数）。
- [README.md](file:///Users/vincento/work/develop/mini-harness/scripts/eval/README.md)：summary 统计口径与 summary compare 用法。

## 3. 证据

| 判据 | 读数 | 证据 |
|---|---|---|
| A=B 差值含 0 | 成功率差 `0.05`，CI `[-0.175, 0.3]`，winner `insufficient` | `docs/verification/e1-repeat-statistics-evidence/fixtures/equal_compare/` |
| 注入 10 pp 不含 0 | `0.4 vs 0.5`，CI `[0.0325, 0.17]`，winner `b` | `docs/verification/e1-repeat-statistics-evidence/fixtures/tenpp_compare/` |
| 缺 CI 拒绝 | exit 2，stderr 点名 `success_ci, samples`，无 `compare.json` | `docs/verification/e1-repeat-statistics-evidence/fixtures/missing_compare/` |
| 真实端点 | A（default）3/3 成功；B（`--max-steps=4`）0/3；stabler CI `[-1, -1]`；cheaper 判 B 更省但任务失败（L-118 的同类陷阱） | `docs/verification/e1-repeat-statistics-evidence/real/` |
| 单测 | `scripts/eval/tests` **54 passed** | 本地运行 |
| 变异 | 4/4 全杀（方向取反、百分位互换、`pass^k` 漏组、缺 CI 检查失效） | `docs/verification/e1-repeat-statistics-mutation.md` |
| UAT | 独立执行 + 独立判决 **4 PASS / 0 FAIL**（场 4 PWF：F1–F4，修复后复验 F2–F4 消除、F1 降级） | `docs/verification/e1-repeat-statistics-judgment-independent.md` |

真实端点用 OpenRouter `qwen/qwen3.8-27b`，经 `--run-arg=--proxy=http://127.0.0.1:7897`；密钥只从环境变量读取。

## 4. 裁决与教训

1. **统计量进 summary，不进 `meta.json`**。digest 与统计都是运行侧派生值；配置只留人声明的 `version`（L-119 的延伸）。
2. **固定种子与重采样次数**。bootstrap 必须可复现，否则同一份数据两次 compare 会给出不同 CI；本轮钉 `seed=20261202`、1000 次。
3. **CI 不含 0 ≠ 可分辨**。n=3 时 `wall_clock` 的差值 CI 也能不含 0（约 29 ms），UAT 据此提了 F1；修复是把 `power` / `underpowered` 写进 compare，样本不足时把「可分辨」降级为「描述性」。已记 **L-120**。
4. **零宽差值 CI 要解释**。A=B 且逐轮恒定时差值 CI 是 `0.0 .. 0.0`，容易被读成「零不确定性」；compare note 已写明「配对差恒定，不代表个体无不确定性」。
5. **`pass@k` 与 `pass^k` 需要一句口径**。二者与 `success_rate` 可以差很多（0.785 vs 0.4 vs 0.068），summary.md 已补「至少 1 次通过」与「连续 3 次全过」的说明。
6. **更快 / 更省必须与 success 同读**。真实 A/B 里 B 侧 token 更少、延迟更低，但任务失败；compare 的 `cheaper` 仍会判 B 赢，这是描述性口径，读数时必须先看 `success`（延续 L-118）。

## 5. 下一件

Wave 1 第三件：`e1-budget-cost`（G3）。交付物：报告 `budget{}`（实际生效值）、`scripts/eval/prices.toml`、`cost_per_success` / `tokens_per_success`；判据：缺 budget 任一键，或价格表有该模型而 `cost_usd` 为 null → 退出非 0；明确不做汇率 / 多币种。前置：`e1-repeat-statistics` 的 summary 与 compare 已完成并合入 `main`。
