# E1-subsets：GAIA / τ-bench 真实子集适配

## Why

现有 E1 只有 Terminal-Bench 2.0 是原始题目；多跳、客服、办公三个任务只是按 MuSiQue / τ-bench / OfficeBench 的**形状自建**，不能回答「在行业主流评测集的真实样本上，这个 harness 表现如何」。用户要求给 GAIA 与 τ-bench 做真实子集适配，且样本量 n≥3，用分布而不是单次分数说话。

## What Changes

- 新增 `scripts/eval/external/`：`fetch_gaia.py`、`fetch_tau.py` 与两份 subset manifest（task id、split、难度、附件、ground truth 的哈希）。
- GAIA：从官方 validation split 选 6 题（Level 1/2/3 各 2），只选**本地附件 + 推理**可解的题，不选必须联网的题；答案按官方 normalization 做精确匹配。
- τ-bench：取 retail 域 6 个场景，工作区放 `policy.md`、`db.json`、`request.md` 与本地 `db.py` 工具；agent 通过 bash 执行 `db.py` 改库，check 比对最终 DB 状态与政策约束。**单轮**输入，不接官方多轮用户模拟器。
- 数据不进仓库：原始题目与附件下载到 `$MINIHNS_HOME/eval-cache/`，仓库只提交 manifest、哈希、适配脚本与结果报告；每次运行前校验哈希。
- 每类任务跑 n≥3，报告写 success_rate / pass^k / 步数分布 / 成本，并与自建任务分开标注「不可与公开榜单直接比较」。
- 任务无效性验证：GAIA 无公开 oracle 的题在 `meta.json` 标 `oracle: absent` 并写明原因，仍必须通过 `--mode null`；τ-bench 用 DB 初始状态作 null 基线。

## Impact

- 代码：`scripts/eval/external/` + 生成到缓存的任务目录；`.gitignore` 排除缓存。
- 规格：`eval` 增加「真实子集适配」Requirement。
- 测试：manifest 哈希校验、答案 normalization、τ-bench DB 终态比对、离线 fixture 不触网。
- 文档：`docs/reference/eval-task-sources.md` 增 GAIA / τ-bench 的版本、split、许可证与适配差异。

## Non-goals

- 不做 GAIA 联网检索题；不做 τ-bench 多轮用户模拟器与完整 API 环境（Phase 2 再议，需新 ADR）。
- 不把子集分数与官方榜单排名比较；不宣称 held-out 泛化。
- 不在 CI 下载数据或跑真实端点。

## 前置与顺序

依赖 `e1-task-validity` 的 digest 与 `--mode null`、`e1-budget-cost` 的成本字段；与 `e1-container-resources` 可并行。许可证与再分发条款必须在下载前记录；不满足的题直接不选。
