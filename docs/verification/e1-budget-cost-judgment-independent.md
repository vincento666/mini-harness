# e1-budget-cost UAT 独立判决

**执行与判决**：独立执行代理（非实现者）
**日期**：2026-12-02
**被测对象**：`scripts/eval/run.py`（commit `e9a62a1`，分支 `change/e1-budget-cost`）、`scripts/eval/prices.toml`
**判据来源**：`docs/verification/e1-budget-cost-uat.md`、`docs/verification/e1-budget-cost-contract.md`
**原始证据**：`docs/verification/e1-budget-cost-uat-evidence/`（清单见其 `README.md`）

## 总判定

| # | 场次 | 判定 |
|---|---|---|
| 1 | mock + `--run-arg=--max-steps=4` | **PASS** |
| 2 | 真实端点 OpenRouter `qwen/qwen3.8-27b` | **PASS** |
| 3 | 缺 `budget.max_concurrency` | **PASS WITH FINDINGS** |

无 FAIL。

## 场 1：mock 下 budget 反映生效值 —— PASS

命令与产物：`e1-budget-cost-uat-evidence/scene1/`（`command.txt`、`stdout.txt`、`exit.txt`、`out/report.json`）。

| 判据 | 实测 | 结论 |
|---|---|---|
| exit 0 | `0` | 通过 |
| `budget.max_steps == 4` | `4` | 通过 |
| 不是命令行默认值 | CLI 默认 `DEFAULT_MAX_STEPS = 8`（`src/mini_harness/loop/settings.py:36`），实际 3 步、报告 4 | 通过 |
| `budget.timeout_s == 30` | `30` | 通过 |
| `budget.max_concurrency == 8` | `8` | 通过 |
| `budget.max_context_tokens > 0` | `128000` | 通过 |
| `tokens_per_success == 60` | `45+0+0+15 = 60` | 通过 |
| `cost_usd` 为 null | `null`，`cost_source=tokens_only` | 通过 |

观察：`success=true`、`steps=3`，mock 行为正常。报告 `config.run_args=["--max-steps=4"]` 与命令一致。

## 场 2：真实端点成本可解释 —— PASS

命令与产物：`e1-budget-cost-uat-evidence/scene2/`（含 `cost-recompute.txt`）。密钥来自 `~/.config/minihns/openrouter.env`，未写入证据。

| 判据 | 实测 | 结论 |
|---|---|---|
| exit 0 | `0` | 通过 |
| `success` | `true` | 通过 |
| `budget.max_steps == 8` | `8` | 通过 |
| `budget.max_context_tokens > 0` | `128000` | 通过 |
| `cost_usd` 非 null | `0.003875` | 通过 |
| `cost_source` | `provider_bill` | 通过 |
| `cost_per_success == cost_usd` | `0.003875 == 0.003875` | 通过 |
| `tokens_per_success` == 四项 token 之和 | `31450 == 9465+21184+0+801` | 通过 |
| 价格表重算 vs 账单 | 表算 `0.004226`（input 0.00236625 + cache_read 0.00105920 + output 0.00080100），账单 `0.003875`，偏差 `−8.32%` | 可解释 |

偏差解释：`cost_source=provider_bill`，按契约 provider 账单优先于价格表；价格表是人工快照（`prices.toml` 自述「估算值，不是账单」）。本偏差方向与幅度和本 change 早先一次真实运行一致：`docs/verification/e1-budget-cost-evidence/real/report.json` 账单 `0.002586`、表算 `0.00276055`、偏差 `−6.32%`。反解本次缓存读单价约 `0.0334 USD/Mtok`（表为 0.05），说明表略高估、账单实际更低，偏差属快照失真而非口径错误。

## 场 3：缺 budget 键要指出字段 —— PASS WITH FINDINGS

方法：在 `/tmp/e1_budget_scene3.py` 用 `importlib` 载入 `scripts/eval/run.py`（先注册 `sys.modules`，否则 `dataclass` 解析失败），取场 1 报告副本删除 `budget.max_concurrency` 后调用 `budget_problem`。脚本副本与输出在 `e1-budget-cost-uat-evidence/scene3/`。

| 判据 | 实测 | 结论 |
|---|---|---|
| 字符串指出缺 `max_concurrency` | `budget missing keys: max_concurrency` | 通过 |
| 写报告前 `return 2` | `scripts/eval/run.py:1160-1163`：`problem = budget_problem(report)` → 非空则打印并 `return 2`，位于 `write_report` 之前 | 通过 |

**缺口（findings）**：

1. **只有函数级、未做到 CLI 端到端。** `budget_for` 恒生成四键，正常 CLI 流程无法产出一份缺键报告；仓库也没有「喂入坏报告给 runner」的入口，因此本场只能用函数级注入验证。
2. **`--review-report` 不复用该检查。** `review_report`（`run.py:541-549`）只校验顶层 `REPORT_FIELDS`，不递归校验 `budget` 四键；对一份手改后缺 `budget.max_concurrency` 的报告执行 `--review-report` 会照常写入复核结果并退出 0。这不是本 change 判据（判据针对报告生成路径），但说明完整性检查的覆盖面只到生成侧。

## 其它观察（不影响判定）

- 场 2 的 `budget.max_steps=8` 恰好等于 CLI 默认值 8，单看场 2 无法区分「取自 `session/start`」与「命令行默认」；区分力由场 1（4 ≠ 8）提供。
- 场 2 报告顶层 `max_concurrency=2`（观测值）而 `budget.max_concurrency=8`（运行侧上限），与契约「budget 记上限、不是观测值」一致。

## 结论

三场判据全部满足，无 FAIL。change 的 UAT 一半可视为通过，遗留项仅为场 3 的方法学缺口与 `--review-report` 的检查覆盖面观察，均不阻断归档。
