# e1-history-dashboard 真实端点验收

**日期**：2026-12-03　**数据源**：`docs/verification/eval/` 下 125 份既有真实运行报告（2026-12-01 至 2026-12-03，provider `openrouter` / `qwen/qwen3.8-27b`）。本 change 只读聚合，不新发真实请求。

## 跑法

```bash
uv run python scripts/eval/history.py \
  --root docs/verification/eval \
  --out docs/verification/e1-history-dashboard-real-endpoint

uv run python scripts/eval/history.py \
  --root docs/verification/eval \
  --out docs/verification/e1-history-dashboard-real-endpoint \
  --baseline docs/verification/eval/2026-12-03/security-injection/report.json
```

## 读数

| 项 | 值 |
|---|---|
| 收录报告 | 103 |
| 跳过 | 22：`missing_config` 20（8 份 2026-12-01 旧报告 + 12 份 tb2 报告）+ `security_subreport` 2（安全 canary 的 clean/attack 子报告） |
| trial | 103（同 `(commit, task, config)` 多次运行已聚合，不按报告份数放大） |
| 成功率 | 76.7%（79/103） |
| 平均成本 | 0.01433 USD（`tokens_only` 报告的成本按 null 排除，不当作 0） |
| 天花板任务 | 12 个（trial ≥ 2 且全过），含 `tau-retail-073` 6 trial、`tool-failure-recovery` 4 trial |
| infra 错误 | 0 / 103 |
| baseline 差分 | 成功率 −23.3 pp、平均成本 +0.01267 USD（+762%），`regressed=true` |
| baseline 退出码 | 0（advisory，未阻断） |
| 分组 | 21 个 task、12 个 commit、9 个 config（label + `break_harness` + `run_args`） |

产物：[history.json](e1-history-dashboard-real-endpoint/history.json) 与 [index.html](e1-history-dashboard-real-endpoint/index.html)。

## 判定

真实报告这一半**通过**：数据来自既有真实端点运行，聚合、跳过计数、trial 去重、天花板与 infra 占比都在真实数据上产出可读读数；baseline 检出回退时仍退出 0。

## 已知限制

- `infra_error` 目前只出现在 tb2 报告，而 tb2 因缺 `config` 被跳过，所以真实数据里 infra 占比恒为 0；字段存在时（合成 fixture）由单测覆盖。
- 同一 commit 的脏工作区运行（`-dirty` 后缀）与干净 commit 分开计组，不做合并。
- 安全 canary 子报告按目录名 `clean/` / `attack/` + 同级合成报告识别；没有合成报告的独立子运行不会被跳过。
