# Tasks: E1 失败归因

## 1. 规则标注

- [x] 1.1 五类规则的 JSONL 判据与优先级
- [x] 1.2 `attribute.py` 产出 `failure_tags[]`
- [x] 1.3 报告与 compare attribution 接入

## 2. judge（可选）

- [x] 2.1 50 条人标子集与 κ 计算
- [x] 2.2 κ<0.7 时字段 null 并标注原因
- [x] 2.3 judge 与规则并列输出

## 3. 判据

- [x] 3.1 fixture 逐类精确命中
- [x] 3.2 compare 能指出差异来自哪类失败

## 4. 收尾四项

- [ ] 4.1 真实端点验收（至少 1 例失败轨迹被正确归类）
- [ ] 4.2 UAT 验收（独立代理跑与判决；关键场次先问人；场次见 `docs/verification/e1-failure-attribution-uat.md`）
- [ ] 4.3 变异测试一轮（每类规则各注入一次违反）
- [ ] 4.4 Learning Gate
