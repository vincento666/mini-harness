# 验证契约

**日期**：2026-12-02（归档前补记；内容对应已完成的 19 项任务与 UAT 判决）。

## 目标

让 E1 的小任务集覆盖办公数据、多跳检索、客服决策三类主流评测形态，并且报告能直接区分「模型没有回答」与「模型答错了」；真实题库用 Terminal-Bench 2.0 小样本作难度探针。

## 可观察行为

1. 三个新任务各有 `workspace/`、`check.py` 与 mock fixture；`--task all` 能一条命令跑完十个任务（seam ⑥）。
2. `check.py` 只消费 `EVAL_SESSION_LOG`，按读取覆盖、只读边界、关键事实与计算值判定，失败信息能指出缺哪条事实或哪个工具（seam ②/⑥）。
3. `report.md` 单列 `Final answer` 与 `Reasoning`；截断时写 `(no final answer)`（seam ④/⑥）。
4. `--repeat N` 产出逐次报告与 `summary.json`（success_rate、mean/std/min/max）（seam ⑥）。
5. `scripts/eval/tb2_docker.py` 在本地 Docker 跑 TB2 任务，从 `/logs/verifier/reward.txt` 读 reward（seam ⑥，不进 CI）。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：mock 下 10/10 `success=True`，报告字段完整 |
| 2 | seam ②/⑥：临时日志删一条读取或加一次写入，`check.py` 非 0 且 stderr 可读 |
| 3 | seam ④/⑥：截断运行的 `Final answer` 为 `(no final answer)`，思考不冒充回答 |
| 4 | seam ⑥：`--repeat 3` 的 `summary.json` 含 `successes=3`、`success_rate=1.0` 与逐指标方差 |
| 5 | seam ⑥：TB2 的 reward 与 verifier 输出一致；`tests/test.sh` 退出码不作判据 |

## 坏法清单（变异种子）

1. 答案缺关键事实（ETA、延误天数、SKU、升级依据）但仍判过。
2. 只读任务里出现写操作但仍判过。
3. 把流式思考拼进 `Final answer`。
4. `--repeat` 只跑一次却产出汇总。
5. TB2 把 `tests/test.sh` 的 0 退出码当成 reward。

## 不验什么

- 不验公开榜单分数，不把自建任务说成 GAIA / τ-bench 原始子集。
- 不验 GUI、网页检索、多轮用户模拟器（mini 没有这些能力）。
- 不验真实端点成本是否最优；真实运行只作授权后的难度探针。

## 待裁决

无；任务来源与非目标已在 proposal 的「人裁」与「Non-goals」记录。
