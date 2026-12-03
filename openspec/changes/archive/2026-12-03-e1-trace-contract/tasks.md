# Tasks: E1 trace 契约

## 1. 元数据

- [x] 1.1 报告加 sampling / prompt_hash / tools_hash / model_snapshot / env
- [x] 1.2 缺快照时 `reproducibility: partial`
- [x] 1.3 哈希变化可区分旧报告

## 1b. 每步决策摘要（派生）

- [x] 1.4 `steps.py`：按 `step_id` 聚合模型响应/用量/工具配对/压缩/围栏/审批/停止原因
- [x] 1.5 `steps.py` 契约测试：分组、工具配对、压缩归因、缺失字段、源字节不变
- [x] 1.6 `run.py` 跑完写 `<out>/steps.json`，`README.md` 记字段与只读口径

## 2. OTel 导出

- [x] 2.1 `export_otel.py`：invoke_agent / execute_tool / chat span
- [x] 2.2 tool/call 与 execute_tool id 一一对应
- [x] 2.3 标注 Development 状态，只读转换

## 3. 判据

- [x] 3.1 导出后无孤立 tool/call 或 span
- [x] 3.2 缺字段时报告标 partial
- [x] 3.3 每步都有 `step_id` 分组与工具配对；源 JSONL 字节不变

## 4. 收尾四项

- [x] 4.1 真实端点验收（一次真实会话导出并核对 id）
- [x] 4.2 UAT 验收（独立代理跑与判决；关键场次先问人；场次见 `docs/verification/e1-trace-contract-uat.md`）
- [x] 4.3 变异测试一轮（哈希漏算、span 配对错位）
- [x] 4.4 Learning Gate
