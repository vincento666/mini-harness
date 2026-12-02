# e1-budget-cost — UAT 场次手册

**状态**：2026-12-02 独立执行代理跑完三场；场 1 PASS、场 2 PASS、场 3 PASS WITH FINDINGS，判决见 `e1-budget-cost-judgment-independent.md`，原始证据在 `e1-budget-cost-uat-evidence/`。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 用 `run_args` 改 max_steps 后跑 mock | budget 反映生效值 | 是否还会信命令行回显 |
| 2 | 价格表命中的模型跑真实端点 | cost_usd / cost_per_success 可解释 | 成本口径是否看得懂 |
| 3 | 删 budget 键的 fixture | 退出非 0 并指出字段 | 错误是否可操作 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | 2026-12-02 | 独立执行代理 | `uv run python scripts/eval/run.py --task fix-tests --mode mock --run-arg=--max-steps=4 --out docs/verification/e1-budget-cost-uat-evidence/scene1/out` | exit 0；budget.max_steps=4（默认 8）、timeout_s=30、max_concurrency=8、max_context_tokens=128000；tokens_per_success=60；cost_usd=null / tokens_only | PASS |
| 2 | 2026-12-02 | 独立执行代理 | `… --mode real --provider openrouter --model qwen/qwen3.8-27b --run-arg=--proxy=… --run-arg=--max-steps=8`（密钥来自 `~/.config/minihns/openrouter.env`） | exit 0；success=true；budget.max_steps=8、max_context_tokens=128000；cost_usd=0.003875、cost_source=provider_bill、cost_per_success=0.003875；tokens_per_success=31450；价格表重算 0.004226（偏差 −8.32%，快照高估，可解释） | PASS |
| 3 | 2026-12-02 | 独立执行代理 | `/tmp/e1_budget_scene3.py`（importlib 载入 `scripts/eval/run.py`，删 `budget.max_concurrency` 后调用 `budget_problem`） | 返回 `budget missing keys: max_concurrency`；`run.py:1160-1163` 在 `write_report` 前 `return 2`。仅函数级，未走 CLI 端到端 | PASS WITH FINDINGS（见判决文档场 3 缺口） |
