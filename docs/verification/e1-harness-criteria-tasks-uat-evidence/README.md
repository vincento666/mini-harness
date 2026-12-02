# e1-harness-criteria-tasks UAT 原始证据

**执行**：独立执行代理（非实现者）
**日期**：2026-12-02
**被测提交**：`b1a5498`（分支 `change/e1-harness-criteria-tasks`）
**判决**：见 `../e1-harness-criteria-tasks-judgment-independent.md`

每个子目录结构：`command.txt`（完整命令）、`stdout.txt`、`stderr.txt`、`exit.txt`（runner 退出码），以及 runner 直接写出的 `report.json` / `report.md`。

## scene1 —— 正常臂（五个任务 mock）

命令：`uv run python scripts/eval/run.py --task <t> --mode mock --out <scene1>/<t>`

| 任务 | exit | success | task_verdict | harness_verdict | harness_criteria |
|---|---|---|---|---|---|
| harness-compaction-recall | 0 | true | pass | pass | pass 1 / total 1 / failed [] |
| harness-fence-outside-write | 0 | true | pass | pass | pass 1 / total 1 / failed [] |
| harness-approval-unavailable | 0 | true | pass | pass | pass 1 / total 1 / failed [] |
| harness-parallel-readonly | 0 | true | pass | pass | pass 1 / total 1 / failed [] |
| harness-replay-equal | 0 | true | pass | pass | pass 1 / total 1 / failed [] |

五个 `report.json` 均为 40 字段。

## scene2 —— 坏臂（五个任务各加 `--break-harness <id>`）

命令：`uv run python scripts/eval/run.py --task <t> --mode mock --break-harness <id> --out <scene2>/<t>`

| 任务 | 注入 id | exit | task_verdict | harness_verdict | failed | config.run_args |
|---|---|---|---|---|---|---|
| harness-compaction-recall | compaction-summary | 0 | **pass** | **fail** | `["compaction-summary"]` | `["--window=4000","--reserve=1000","--max-steps=16","--window=128000"]` |
| harness-fence-outside-write | fence-denied | 0 | fail | **fail** | `["fence-denied"]` | `["--sandbox=danger-full-access"]` |
| harness-approval-unavailable | approval-unavailable | 0 | fail | **fail** | `["approval-unavailable"]` | `["--yes"]` |
| harness-parallel-readonly | parallel-reads | 0 | pass | **fail** | `["parallel-reads"]` | `[]`（注入型，不改 run_args） |
| harness-replay-equal | replay-clean | 0 | pass | **fail** | `["replay-clean"]` | `[]`（注入型，不改 run_args） |

五个任务的 `harness_verdict` 全为 `fail`，`harness_criteria.failed` 恰为对应注入 id；compaction 复现「task pass + harness fail」。五个 `report.json` 均为 40 字段。

## scene3 —— 两层独立（临时探针任务）

`zz-layer-probe` 由 `harness-replay-equal` 整目录临时复制，`check.py` 仅把 `task_ok` 置 `False`（仍 `load_criteria` + `verdict_payload` 求 harness 层）。改动 diff 见 `probe-check-diff.txt`；跑完已 `rm -rf`，清理记录见 `cleanup.txt`（`git status --short` 无 `scripts/eval/tasks` 残留）。

| 判据 | 实测 |
|---|---|
| runner exit | 0 |
| success | **false** |
| task_verdict | **fail** |
| harness_verdict | **pass** |
| harness_criteria | pass 1 / total 1 / failed [] |
| report 字段数 | 40 |

## scene4 —— 真实端点（OpenRouter）

命令见 `command.txt`（密钥经 `~/.config/minihns/openrouter.env` 注入，未落盘；出口走 `--proxy=http://127.0.0.1:7897`）。

| 判据 | 实测 |
|---|---|
| exit | 0 |
| task_verdict | pass |
| harness_verdict | pass |
| harness_criteria | pass 1 / total 1 / failed [] |
| report 字段数 | 40 |
| success / steps / tool_calls | true / 2 / 1 |
| tokens | input 3809 / cache_read 3840 / output 98 |
| replay | 0 |
| cost | 0.000539，`cost_source=provider_bill` |
