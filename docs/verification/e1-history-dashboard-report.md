# e1-history-dashboard — Gate Report

**日期**：2026-12-03　**分支**：`change/e1-history-dashboard`

## 四道门禁（退出码 0）

| 门禁 | 命令 | 实测 |
|---|---|---|
| 格式 | `uv run ruff format --diff src tests` | 131 files already formatted |
| 静态检查 | `uv run ruff check src tests` | All checks passed |
| 类型 | `uv run mypy --strict src` | no issues in 52 source files |
| 测试 + 覆盖率 | `coverage run -m pytest` → `combine` → `report --fail-under=94` | 1045 passed / 6 skipped；TOTAL 94.59% |

本 change 的实现不在 `src` / `tests` 覆盖面内，另有独立测试套件：`uv run pytest scripts/eval/tests -q` → 132 passed。

## 三半验收

- **mock / 门禁**：上表四道全绿。
- **真实端点**：用 `docs/verification/eval/` 既有 125 份真实报告生成 history；103 收录、22 跳过、成功率 76.7%、9 个 config、baseline 回退退出 0。见 [e1-history-dashboard-real-endpoint.md](e1-history-dashboard-real-endpoint.md)。
- **UAT**：独立代理跑与判决 3/3 PASS（真实报告生成、同 commit trial 聚合、baseline advisory）。见 [e1-history-dashboard-uat.md](e1-history-dashboard-uat.md)。

## 复核与变异

- 契约对齐复核：两轮，blocker 关闭；DSH 结论「无对照」。见 [e1-history-dashboard-dsh-review.md](e1-history-dashboard-dsh-review.md)。
- 两轴代码复核：`PASS WITH FINDINGS`，3 条全部接受并修复。见 [e1-history-dashboard-code-review.md](e1-history-dashboard-code-review.md)。
- 变异：5 个变异全部被杀死，无存活。见 [e1-history-dashboard-mutation.md](e1-history-dashboard-mutation.md)。

## 记账清单

- **blocker**：无。
- **debt**：
  - `infra_error` 仅存在于 tb2 报告，而 tb2 因缺 `config` 被跳过，真实数据 infra 占比恒为 0；字段存在时由单测覆盖。触发条件：tb2 报告纳入聚合时补真实样本。
  - 安全子报告靠目录名 `clean/` / `attack/` + 同级合成报告识别；无合成报告的独立子运行不跳过。触发条件：报告契约增加运行类型字段时改为字段判定。
  - `-dirty` commit 与干净 commit 分开计组。触发条件：需要跨脏工作区趋势时再合并。
- **nit**：无。

## 未决项

无。
