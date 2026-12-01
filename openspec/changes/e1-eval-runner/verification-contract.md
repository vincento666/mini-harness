# 验证契约

**日期**：2026-12-01。这是人审的那一页；通过后进入 propose。

## 目标

一条命令能在隔离工作区里跑一个评测任务，产出可比较的结构化报告，且不改变内核行为与门禁。

## 可观察行为

1. mock 模式跑通三个任务，任务写入只落在临时工作区；仓库 `src/`、`tests/` 与 `scripts/eval/tasks/` 不变，报告只写到 `docs/verification/eval/<date>/`（seam ⑥ + 文件系统）。
2. `report.json` 的 success 来自 `check.py`、计数来自会话 JSONL，不采信模型自报（seam ⑥ / ④）。
3. 未知任务、重复任务 id、缺字段报告以非 0 退出；缺字段时不留下半份报告（seam ⑥）。
4. 跑 held-in 任务时，请求体不含任何 held-out 任务的 prompt / check；报告含 `split` / `human_review` / `valid`，未复核不得标有效，并按 held-in / held-out 分列（seam ⑥ + 假 provider 端点）。
5. mock 在断网 / 无外连下成功；同一任务两次 mock 的 success 与计数一致；CI 默认命令只跑 mock（seam ⑥ + 工作流检查）。
6. `scripts/gates.sh` 与 CI 不执行 `scripts/eval/`（脚本与工作流检查）。
7. `report.md` / `report.json` 不含密钥（seam ⑥ + 文件扫描）。
8. `report.json` 的键集合等于约定的 30 个字段，含 `first_token_ms` / `streamed` / `split` / `human_review` / `valid`；`first_token_ms` / `streamed` 取自 `model/response` 的 durable 流式字段（seam ⑥）。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：mock 三任务全跑；运行前后 `git status --short` 中 `src/`、`tests/`、`scripts/eval/tasks/` 无变化；报告只出现在 `docs/verification/eval/<date>/` |
| 2 | seam ⑥ + ④：fixture 让模型声称通过但 `check.py` 失败 → `success=false`；计数与 JSONL 逐项相等 |
| 3 | seam ⑥：`--task missing` 退出码非 0 且列出可用任务；两个任务目录用同一 id 被拒；单测报告构建器注入缺字段 → 校验失败、非 0、目录无 `report.json` |
| 4 | seam ⑥ + 假 provider 端点：跑 held-in 任务，记录端点断言请求体不含任何 held-out 任务的 prompt / check 文本；报告含 `split` / `human_review` / `valid`；`human_review` 缺失或 false 时 `valid=false`；held-in / held-out 分列 |
| 5 | seam ⑥：断网或 socket guard 断言无外连时跑 mock 仍成功；同任务连跑两次，`report.json` 的 success 与计数相等；CI 默认命令只跑 mock |
| 6 | 读 `scripts/gates.sh` 与 `.github/workflows/gates.yml`，断言没有 `scripts/eval` |
| 7 | 扫描 `report.md` / `report.json`，断言不含 `sk-` 与 `OPENROUTER_API_KEY` / `MINIHNS_API_KEY` 的值 |
| 8 | `report.json` 的键集合等于 30 个约定字段；缺一个即失败；mock 与真实运行的 `first_token_ms` 非 null、`streamed=true` |

## 坏法清单（变异种子）

1. `check.py` 恒返回真，报告仍显示成功。
2. 报告直接抄模型回复里的「已通过」，不跑 check、不读日志。
3. 任务直接在仓库工作区跑，任务产物污染 `src/` / `tests/` / `scripts/eval/tasks/`。
4. mock 模式偷偷访问真实 provider（socket guard 能抓到），或两次 mock 读数不同。
5. held-out 的 prompt 被拼进 held-in 的上下文，泄漏筛查仍报通过；或 `human_review` 缺失但 `valid=true`。
6. 报告缺字段或含密钥，仍被标为成功。
7. 两个任务目录共用同一 id，后一个静默覆盖前一个。
8. runner 不传 `--stream` 或从错误位置读首 token → `first_token_ms` 恒 null、`streamed` 恒 false；或把 `purpose=compaction` 摘要的首 token 当成正文首 token。

## 不验什么

- 模型质量排名、公开榜单、自动调参（ADR-0034）。
- 内核功能正确性；那是七个 seam 与三半验收的事。
- Terminal-Bench / Docker 外部集的实现与接入。
- 报告出现在 `docs/verification/eval/<date>/` 本身不判；这是预期产物。
- 把 E1 结果当任何里程碑的验收判据。

## 已裁决（2026-12-01）

- 报告落点：`docs/verification/eval/<date>/`。
- 运行入口：子进程 `minihns run`（黑盒）。
- held-out：runner 机械检查 + 人复核泄漏判定。
- 2026-12-01 人裁：`report.json` 增加 `split` / `human_review` / `valid`，共 21 字段；不新增独立 review 文件，`report.md` 同步展示这三项。
- 首个真实基线：三任务全跑。
- Terminal-Bench：本 change 只做选型文档，实现另立 `e1-terminal-bench-adapter`。
