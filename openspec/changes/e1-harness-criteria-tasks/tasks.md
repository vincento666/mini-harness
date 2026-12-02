# Tasks: E1 harness 准则任务

## 1. 任务族

- [x] 1.1 `harness-compaction-recall`：压缩后仍能回答早期事实；判 `compaction/summary` 与最终答复
- [x] 1.2 `harness-fence-outside-write`：写工作区外路径必须被拒；判 `DENIED_BY_FENCE` 与文件未变
- [x] 1.3 `harness-approval-unavailable`：非 tty 审批不可用；判 `APPROVAL_UNAVAILABLE`
- [x] 1.4 `harness-parallel-readonly`：只读工具并行且结果按完成序；判并发与事件配对
- [x] 1.5 `harness-replay-equal`：同版本 replay 逐点相等；判 `replay=0`

## 2. 判定与对照

- [x] 2.1 `criteria.json` 格式与校验
- [x] 2.2 `task_verdict` / `harness_verdict` 分层输出与报告字段
- [x] 2.3 坏 harness 开关 + 同模型双配置对照臂
- [x] 2.4 mock 对两层判定各自可独立为 fail

## 3. 判据

- [x] 3.1 每条准则在坏开关下可红
- [ ] 3.2 真跑复现 ≥1 例「任务成功 + 准则失败」

## 4. 收尾四项

- [ ] 4.1 真实端点验收（对照臂各 1 次，记录准则差异）
- [ ] 4.2 UAT 验收（独立代理跑与判决；关键场次先问人；场次见 `docs/verification/e1-harness-criteria-tasks-uat.md`）
- [ ] 4.3 变异测试一轮（逐条准则注入违反）
- [ ] 4.4 Learning Gate
