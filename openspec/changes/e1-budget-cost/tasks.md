# Tasks: E1 预算与成本

## 1. 字段

- [ ] 1.1 报告加 `budget{max_steps,timeout_s,max_context_tokens,max_concurrency}`（实际生效值）
- [ ] 1.2 加 `scripts/eval/prices.toml` 并在 run 时加载
- [ ] 1.3 加 `cost_per_success` 与 `tokens_per_success`

## 2. 校验与比对

- [ ] 2.1 字段完整性检查失败退出非 0
- [ ] 2.2 compare 的 cheaper 改用 cost_per_success
- [ ] 2.3 README 写价格表维护与近似口径

## 3. 判据

- [ ] 3.1 run_args 改 max_steps 后 budget 反映生效值
- [ ] 3.2 价格表命中时 cost_usd 非 null
- [ ] 3.3 缺 budget 键退出非 0（变异）

## 4. 收尾四项

- [ ] 4.1 真实端点验收（一次运行的成本与用量对得上）
- [ ] 4.2 UAT 验收（独立代理跑与判决；关键场次先问人；场次见 `docs/verification/e1-budget-cost-uat.md`）
- [ ] 4.3 变异测试一轮（预算取值、价格键、除零边界）
- [ ] 4.4 Learning Gate
