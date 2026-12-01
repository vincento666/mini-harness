# 验证契约

**日期**：2026-12-01。这是人审的那一页；通过后进入 propose。

## 目标

一条命令能在隔离工作区里跑一个评测任务，产出可比较的结构化报告，且不改变内核行为与门禁。

## 可观察行为

1. mock 模式跑通三个任务，写入只落在临时工作区，仓库 `git status` 不变（seam ⑥ + 文件系统）。
2. `report.json` 的 success 来自 `check.py`、计数来自会话 JSONL，不采信模型自报（seam ⑥ / ④）。
3. 未知任务与缺字段报告以非 0 退出并给出可读错误（seam ⑥）。
4. held-out 的 prompt / check 不出现在模型上下文（seam ① 的上下文装配检查）。
5. `scripts/gates.sh` 与 CI 不执行 `scripts/eval/`（脚本与工作流检查）。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：mock 三任务全跑；运行前后 `git status --short` 一致 |
| 2 | seam ⑥ + ④：构造「模型声称通过但 check 失败」的 fixture → `success=false`；计数与 JSONL 逐项相等 |
| 3 | seam ⑥：`--task missing` 退出码非 0 且列出可用任务；删掉报告字段的变体被断言拒绝 |
| 4 | seam ①：held-out 运行时抓取 provider 请求体，断言不含 held-out 文本 |
| 5 | 读 `scripts/gates.sh` 与 `.github/workflows/gates.yml`，断言没有 `scripts/eval` |

## 坏法清单（变异种子）

1. `check.py` 恒返回真，报告仍显示成功。
2. 报告直接抄模型回复里的「已通过」，不跑 check、不读日志。
3. 任务直接在仓库工作区跑，产物污染 `git status`。
4. mock 模式偷偷访问真实 provider，或两次 mock 读数不同。
5. held-out 的 prompt 被拼进 held-in 的上下文，泄漏筛查仍报通过。

## 不验什么

- 模型质量排名、公开榜单、自动调参（ADR-0034）。
- 内核功能正确性；那是七个 seam 与三半验收的事。
- Terminal-Bench / Docker 外部集的实现与接入。
- 把 E1 结果当任何里程碑的验收判据。

## 待裁决

- 报告落点：`docs/verification/eval/<date>/`（建议）还是 `scripts/eval/reports/`。
- 运行入口：子进程 `minihns run`（建议）还是进程内直接调装配。
- held-out 的划分与泄漏筛查由 runner 执行还是人执行。
- 首个真实基线的任务范围：三任务全跑还是先跑子集。
- Terminal-Bench 选型文档是否随本 change 归档，实现另立 change。
