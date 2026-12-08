# Tasks: E1c 任务集扩充

## 0. 调研与来源

- [x] 0.1 调研三类主流评测集：OfficeBench、MuSiQue / FRAMES / GAIA、τ-bench（含 URL 与评测形态）
- [x] 0.2 写 `docs/reference/eval-task-sources.md`：来源、取用范围、适配差异

## 1. 任务

- [x] 1.1 `office-quarterly-report`：CSV + 口径 → 报告；check 判计算值、读取覆盖、只加 `report.md`
- [x] 1.2 `multi-hop-supply-chain`：四文档跨文件推理；check 判四跳结论、只读、SKU/日期/延误天数
- [x] 1.3 `support-ticket-triage`：政策 + 工单；check 判升级依据、照片要求、拒付风险、不承诺退款

## 2. 验证与报告

- [x] 2.1 三任务 mock 全绿并落 `docs/verification/eval/2026-12-02/mock/`
- [x] 2.2 现有 `scripts/eval/tests` 全绿（`--task all` 覆盖 6 任务）
- [x] 2.3 真实端点跑三任务（2026-12-02 用户授权，qwen3.8；3/3 success，replay 0）

## 3. 收尾四项

- [x] 3.1 真实端点验收（三任务真实报告落 `docs/verification/eval/2026-12-02/<task>/`；多跳任务的日期口径歧义已修正后重跑）
- [x] 3.2 UAT 验收（独立代理跑与判决；2026-12-02 执行 + 判决 + 场 3/4 两轮复判：4 PASS / 6 PASS WITH FINDINGS / 0 FAIL；场 4 以干净 commit `cdc9dca` 重跑 3/3，见 `docs/verification/e1-eval-task-expansion-uat.md`）
- [x] 3.3 变异测试一轮（6 个变异全杀；记录在 `docs/verification/e1-eval-task-expansion-mutation.md`）
- [x] 3.4 Learning Gate（L-112 判据钉语义、L-113 小窗口开销、L-114 verifier 退出码与 argv 判据）

## 4. 强反馈与真实题库（2026-12-02 追加）

- [x] 4.1 `report.md` 单列 Final answer / Reasoning；截断时写 `(no final answer)`；单测覆盖
- [x] 4.2 `--repeat N` 汇总 `summary.json` / `summary.md`（success_rate、mean/std/min/max）
- [x] 4.3 `meta.json` 支持 `run_args` 与 `auto_approve`；报告新增 `approval_unavailable`
- [x] 4.4 四个机制任务 mock 全绿：长上下文压缩、工具失败、工具超时、审批不可用
- [x] 4.5 拉取 Terminal-Bench 2.0（89 题）并落 `scripts/eval/tb2_docker.py`
- [x] 4.6 TB2 真实样本：`fix-git`（reward=1）、`crack-7z-hash`、`cobol-modernization`；报告落 `docs/verification/eval/2026-12-02/tb2/`
- [x] 4.7 四个机制任务真实端点跑一轮（4/4 success；长上下文 12 次压缩；审批 `unavailable=1`；`tool-failure-recovery --repeat 3` 3/3 且方差可读）
