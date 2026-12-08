# E1c：按公开评测集格式扩充小任务集

## Why

E1 现有三个任务只覆盖「修测试 / 跨文件回答 / 小重构」，缺日常办公、多步知识检索、智能客服三类业界主评测形态。用户要求在公开主流评测集里取小范围真实任务做评测并出报告。mini 只有文件与 bash 工具，没有 GUI、网页检索与用户模拟器，因此不能直接跑 OfficeBench / GAIA / τ-bench 原始任务；本 change 按它们的公开任务形状自建少量可执行任务，并在文档里注明来源与适配差异。

## What Changes

- **三个新任务**（`scripts/eval/tasks/`）：
  - `office-quarterly-report`：CSV + 口径说明 → 汇总报告；对齐 OfficeBench 的办公数据处理形态。
  - `multi-hop-supply-chain`：四份文档跨文件推理（订单→SKU→供应商→运输）算交付结论；对齐 MuSiQue / FRAMES / GAIA 的多跳检索形态。
  - `support-ticket-triage`：政策 + 工单 → 判定升级/退款并起草回复；对齐 τ-bench 的「政策约束 + 客服决策」形态。
- **判定**：每个任务 `check.py` 校验读取覆盖、只读/写入边界、关键事实与计算值；mock fixture 供日常自检。
- **来源文档**：`docs/reference/eval-task-sources.md` 记录三类的代表数据集、URL、取用范围与适配差异。
- **mock 报告**：`docs/verification/eval/2026-12-02/mock/` 落三任务结果；真实运行等用户授权后另出报告。

## Impact

- 代码：只新增任务目录；`run.py` 不变。
- 规格：`eval` 能力新增一条 Requirement（公开格式任务集的来源与边界）。
- 测试：新增任务不写进 `tests/`；现有 runner 测试的 `--task all` 会覆盖到 6 个任务。
- 文档：`scripts/eval/README.md` 任务清单与来源文档。

## 强反馈与真实题库（2026-12-02 追加）

- **报告可读性**：`report.md` 单列 `Final answer` 与 `Reasoning`，不再把流式 `[thinking]` 当回答；步数截断时明确 `(no final answer)`。
- **强反馈信号**：`--repeat N` 产出 `summary.json`（success_rate 与各指标 mean/std/min/max）；`meta.json` 支持 `run_args`（压窗口触发 compaction）与 `auto_approve=false`（无人值守审批门）；报告新增 `approval_unavailable`。
- **机制任务**：新增 `long-context-audit`、`tool-failure-recovery`、`tool-timeout-recovery`、`approval-required-write` 四个 held-in 任务，分别把压缩、工具失败、工具超时、审批不可用变成可判定的产物。
- **真实题库**：拉取 Terminal-Bench 2.0（89 题原始内容），新增 `scripts/eval/tb2_docker.py` 在本地 Docker 跑 `minihns` 并读 `/logs/verifier/reward.txt`；不再只靠自建 mock 任务。

## Non-goals

- 不下载或复制公开数据集的原始题目；不复现榜单分数。
- 不实现 GUI / 网页检索 / 多轮用户模拟器。
- 不把新任务标成 held-out 或当作泛化结论。
- 真实运行不自动执行：花钱、需人明确授权（此前约定）。

## 人裁

1. **任务来源**：OfficeBench、MuSiQue / FRAMES / GAIA、τ-bench 作为形状参照；mini 任务为自建，不是原集子集。
2. **真实运行**：mock 全绿后，是否花钱跑真实端点由人决定。
