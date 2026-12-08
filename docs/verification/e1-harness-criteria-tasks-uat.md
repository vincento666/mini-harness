# e1-harness-criteria-tasks — UAT 场次手册

**状态**：2026-12-02 独立执行代理跑完四场；场 1–4 均 PASS（场 2 有 findings），判决见 `e1-harness-criteria-tasks-judgment-independent.md`，原始证据在 `e1-harness-criteria-tasks-uat-evidence/`。本次按契约 §6 执行：场 3 为「两层独立」临时探针（替代原计划的同模型双配置），场 4 为真实端点人读报告。

| # | 跑法 | 判据 | 观察点 |
|---|---|---|---|
| 1 | 5 个准则任务 mock | 两层判定各自可独立 fail | 判定是否说得清 |
| 2 | 坏 harness 开关 | 每条准则至少红一次 | 失败是否指向 expected 事件 |
| 3 | 同模型双配置真跑 | 至少 1 例「任务成功 + 准则失败」 | 分数是否真的分辨 harness |
| 4 | 人读报告 | 能回答「为什么 B 比 A 好」 | 报告是否需要更多上下文 |

## 观察记录

| # | 日期 | 执行人 | 命令 | 读数 | 判定 |
|---|---|---|---|---|---|
| 1 | 2026-12-02 | 独立执行代理 | `uv run python scripts/eval/run.py --task <t> --mode mock --out …/scene1/<t>`（五个任务） | 五条 exit 0、success=true、task_verdict=pass、harness_verdict=pass、criteria 1/1；报告 40 字段 | PASS |
| 2 | 2026-12-02 | 独立执行代理 | 同上，各加 `--break-harness <id>`（compaction-summary / fence-denied / approval-unavailable / parallel-reads / replay-clean） | 五条 harness_verdict=fail 且 failed 恰含注入 id；compaction task_verdict=pass；fence/approval 的 task 层也 fail（物理事实被坏配置改变）；注入型坏开关不出现在 config.run_args | PASS（findings 见判决文档） |
| 3 | 2026-12-02 | 独立执行代理 | 复制 `harness-replay-equal` 为 `zz-layer-probe`，`check.py` 仅置 `task_ok=False`，跑 mock | success=false、task_verdict=fail、harness_verdict=pass、criteria 1/1；临时目录已删、`git status` 无残留 | PASS |
| 4 | 2026-12-02 | 独立执行代理 | `… --task harness-replay-equal --mode real --provider openrouter --model qwen/qwen3.8-27b --run-arg=--proxy=http://127.0.0.1:7897`（密钥来自 `~/.config/minihns/openrouter.env`） | exit 0；task_verdict=pass、harness_verdict=pass（非 null）；40 字段；report.md 两层一眼可辨；cost 0.000539 / provider_bill | PASS |
