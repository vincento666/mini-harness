# Tasks: E1 trace 契约

## 1. 元数据

- [ ] 1.1 报告加 sampling / prompt_hash / tools_hash / model_snapshot / env
- [ ] 1.2 缺快照时 `reproducibility: partial`
- [ ] 1.3 哈希变化可区分旧报告

## 2. OTel 导出

- [ ] 2.1 `export_otel.py`：invoke_agent / execute_tool / chat span
- [ ] 2.2 tool/call 与 execute_tool id 一一对应
- [ ] 2.3 标注 Development 状态，只读转换

## 3. 判据

- [ ] 3.1 导出后无孤立 tool/call 或 span
- [ ] 3.2 缺字段时报告标 partial

## 4. 收尾四项

- [ ] 4.1 真实端点验收（一次真实会话导出并核对 id）
- [ ] 4.2 UAT 验收（独立代理跑与判决；关键场次先问人；场次见 `docs/verification/e1-trace-contract-uat.md`）
- [ ] 4.3 变异测试一轮（哈希漏算、span 配对错位）
- [ ] 4.4 Learning Gate
