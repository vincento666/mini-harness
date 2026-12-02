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
- [ ] 3.2 UAT 验收（人跑或授权子代理；场次见 `docs/verification/e1-eval-task-expansion-uat.md`）
- [ ] 3.3 变异测试一轮（至少：check 忽略计算值、只读任务允许写、mock 不确定）
- [ ] 3.4 Learning Gate
