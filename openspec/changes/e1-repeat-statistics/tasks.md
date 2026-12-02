# Tasks: E1 重复与统计

## 1. summary 统计量

- [x] 1.1 成功率与关键指标加 95% CI（bootstrap；n 小用 Wilson）
- [x] 1.2 增加 `pass^k` 与 `pass@k`
- [x] 1.3 报告写 `samples_per_side` 与检验力说明

## 2. compare

- [x] 2.1 `--compare` 接受两份 summary，差值做配对 bootstrap
- [x] 2.2 faster / cheaper / stabler 各带 CI 与方向
- [x] 2.3 缺 CI 字段拒绝并退出非 0

## 3. 判据

- [x] 3.1 A=B fixture 差值 CI 含 0
- [x] 3.2 注入 10 pp 差异 CI 不含 0
- [x] 3.3 缺字段、样本数不足时行为可解释

## 4. 收尾四项

- [ ] 4.1 真实端点验收（同一任务两配置各 ≥3 trial）
- [ ] 4.2 UAT 验收（独立代理跑与判决；关键场次先问人；场次见 `docs/verification/e1-repeat-statistics-uat.md`）
- [ ] 4.3 变异测试一轮（CI 公式、pass^k 计数、样本数）
- [ ] 4.4 Learning Gate
