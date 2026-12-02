# Tasks: E1 历史与回归

## 1. 聚合

- [ ] 1.1 扫描 report.json，按任务 / commit / config 分组
- [ ] 1.2 同 commit 多 trial 聚合，不重复计数
- [ ] 1.3 输出 history.json 与单页 HTML

## 2. 差分与健壮性

- [ ] 2.1 `--baseline` 成功率与成本差分（advisory）
- [ ] 2.2 缺字段旧报告跳过并计数
- [ ] 2.3 页面显示天花板效应与 infra 错误占比

## 3. 判据

- [ ] 3.1 3 份同 commit 报告按 trial 聚合
- [ ] 3.2 旧报告 skipped 计数正确
- [ ] 3.3 baseline 回退时退出码仍为 0

## 4. 收尾四项

- [ ] 4.1 真实端点验收（用现有真实报告生成一次 history）
- [ ] 4.2 UAT 验收（独立代理跑与判决；关键场次先问人；场次见 `docs/verification/e1-history-dashboard-uat.md`）
- [ ] 4.3 变异测试一轮（重复计数、skipped 漏计、baseline 阻断）
- [ ] 4.4 Learning Gate
