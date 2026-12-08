# e1-budget-cost UAT 原始证据

执行人：独立执行代理（非实现者）。执行时间 2026-12-02，分支 `change/e1-budget-cost`，commit `e9a62a1`。

## scene1 —— mock + `--run-arg=--max-steps=4`

| 文件 | 内容 |
|---|---|
| `scene1/command.txt` | 实际执行的命令 |
| `scene1/stdout.txt` / `scene1/stderr.txt` | 原始输出（stderr 为空） |
| `scene1/exit.txt` | 退出码 `0` |
| `scene1/out/report.json`、`scene1/report.json` | 报告副本（后者为便于查阅的副本） |
| `scene1/report.md` | 人读报告副本 |

关键读数：`budget={max_steps:4, timeout_s:30, max_context_tokens:128000, max_concurrency:8}`、`tokens_per_success=60`、`cost_usd=null`、`cost_source=tokens_only`、`success=true`。默认 `max_steps` 为 8，报告取 4，说明取自 `session/start` 而非命令行默认值。

## scene2 —— 真实端点（OpenRouter `qwen/qwen3.8-27b`）

| 文件 | 内容 |
|---|---|
| `scene2/command.txt` | 实际执行的命令（密钥从 `~/.config/minihns/openrouter.env` 读，未落盘） |
| `scene2/stdout.txt` / `scene2/stderr.txt` | 原始输出（stderr 为空） |
| `scene2/exit.txt` | 退出码 `0` |
| `scene2/out/report.json`、`scene2/report.json` | 报告副本 |
| `scene2/report.md` | 人读报告副本 |
| `scene2/cost-recompute.txt` | 用 `scripts/eval/prices.toml` 单价重算的成本与偏差 |

关键读数：`success=true`、`budget.max_steps=8`、`max_context_tokens=128000`、`cost_usd=0.003875`、`cost_source=provider_bill`、`cost_per_success=0.003875`、`tokens_per_success=31450`（=9465+21184+0+801）。价格表重算 0.004226，偏差 −8.32%。

## scene3 —— 缺 `budget.max_concurrency`（函数级）

| 文件 | 内容 |
|---|---|
| `scene3/script.py` | 一次性脚本副本（执行时实际路径 `/tmp/e1_budget_scene3.py`，未入库） |
| `scene3/report-scene1-copy.json` | 被删键的报告副本（由 scene1 报告复制） |
| `scene3/stdout.txt` / `scene3/stderr.txt` | 脚本输出（stderr 为空） |
| `scene3/exit.txt` | 脚本退出码 `0` |
| `scene3/guard-context.txt` | `run.py` 中「检查在写报告前 `return 2`」的源码上下文 |

关键读数：`budget_problem` 返回 `budget missing keys: max_concurrency`；`run.py:1160-1163` 在 `write_report` 之前 `return 2`。仅函数级，无 CLI 端到端路径可注入坏报告，判定见独立判决文档。
