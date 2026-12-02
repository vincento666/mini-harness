# Spec Delta: eval

## ADDED Requirements

### Requirement: 可复现元数据与 trace 契约

报告 MUST 记录 `sampling`（provider 暴露的采样参数）、`prompt_hash`、`tools_hash`、`model_snapshot` 与 `env{python,uv}`；缺失 `model_snapshot` 时 MUST 标 `reproducibility: partial`。`export_otel.py` MUST 把 JSONL 转成 OTel GenAI span，使每个 `tool/call` 都有对应 `execute_tool` span 且 `gen_ai.tool.call.id` 一一对应；MUST NOT 改动原 JSONL。

#### Scenario: tool span 一一对应

- **WHEN** 导出一次含多次工具调用的会话
- **THEN** 每个 `tool/call` 都有 execute_tool span，id 完全对应

#### Scenario: 缺快照标 partial

- **WHEN** provider 响应没有 model 快照字段
- **THEN** 报告 `reproducibility` 为 `partial` 并注明原因

#### Scenario: 哈希可区分版本

- **WHEN** 修改 prompt 或工具 schema 后重跑
- **THEN** 报告 `prompt_hash` / `tools_hash` 与旧报告不同
