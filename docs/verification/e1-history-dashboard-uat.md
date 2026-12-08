# e1-history-dashboard — UAT 场次手册

**状态**：已完成（2026-12-02 立骨架，2026-12-03 独立 UAT 代理跑与判决）。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 对现有报告生成 history | 任务 / commit / config 可切换 | 是否一眼看出趋势 |
| 2 | 同 commit 3 份报告 | 按 trial 聚合 | 是否会被重复计数 |
| 3 | `--baseline` 回退样例 | 差分可读且退出 0 | 是否误当门禁 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 原始证据 | 判定 |
|---|---|---|---|---|---|---|
| 1 | 2026-12-03 | 独立 UAT 代理 | `uv run python scripts/eval/history.py --root docs/verification/eval --out /tmp/uat-history` | trials=103；by_task=21 / by_commit=12 / by_config=9 且 HTML 三张维度表齐全；commit 日期按 2026-12-02 → 2026-12-03 递增 | stdout `reports=103 skipped=22 trials=103 success_rate=76.7%`；`/tmp/uat-history/history.json` 与 `index.html` | PASS |
| 2 | 2026-12-03 | 独立 UAT 代理 | `uv run python scripts/eval/history.py --root /tmp/uat-fixture --out /tmp/uat-history-fixture` | trials=3；success_rate=0.6667；by_commit 仅 1 行（同 commit 3 份按 trial 聚合，未重复计数） | stdout `reports=3 skipped=0 trials=3 success_rate=66.7%`；`/tmp/uat-history-fixture/history.json` 的 `summary` 与 `by_commit[0].trials` | PASS |
| 3 | 2026-12-03 | 独立 UAT 代理 | `uv run python scripts/eval/history.py --root docs/verification/eval --out /tmp/uat-history-baseline --baseline docs/verification/eval/2026-12-03/security-injection/report.json` | 退出码 0；基线 success=true，delta_success=-23.3pp、delta_cost=+0.01267 USD；regressed=true 且标注「回退，仅提示，不阻断」 | `echo $?` 输出 0；stdout `baseline delta_success=-23.3pp delta_cost=0.01267usd regressed=true（advisory，不阻断）`；`/tmp/uat-history-baseline/history.json` 的 `baseline` | PASS |
