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

### Requirement: 每步决策摘要（派生）

`scripts/eval/steps.py` MUST 从现有 session JSONL 派生 `steps.json`，按 `payload.step_id` 聚合每步的模型响应（`finish_reason`、用量合计、内容哈希、`purpose`）、工具调用与结果（按 `tool_call_id` 配对）、压缩摘要、围栏/模型/上下文/中止错误、审批决策与 `stop_reason`。派生 MUST 只读，源 JSONL 的字节不得改变；缺失字段 MUST 留 `null` 而不是丢弃整步或抛异常；同一输入的两份输出 MUST 逐字节相等。

#### Scenario: 工具配对

- **WHEN** 一步里有 `tool/call` 与对应 `tool/result`
- **THEN** `steps.json` 里该步的 `tools[]` 用同一 `tool_call_id` 配对，带 `outcome` 与结果哈希

#### Scenario: 压缩归因

- **WHEN** 某步发生 `compaction/summary`
- **THEN** 该步 `compacted=true`，`compactions[]` 记录 `tokens_before`、`tokens_after`、`tokens_saved`

#### Scenario: 缺失字段容错

- **WHEN** 日志缺少 `step/end`、`usage` 或工具结果
- **THEN** 对应字段为 `null`，该步仍出现在 `steps[]` 且 `complete=false`

#### Scenario: 源日志不变

- **WHEN** 运行 `write_steps` 前后比较源 JSONL
- **THEN** 字节完全一致，`steps.json.source_sha256` 等于源文件哈希
