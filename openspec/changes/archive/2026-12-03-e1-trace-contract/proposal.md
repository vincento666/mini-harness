# E1-trace：可复现元数据与 trace 契约

## Why

HAL 冻结模型快照，Harness or Model? 加漂移门；OTel GenAI 语义约定给出 invoke_agent / execute_tool / chat 的 span 与事件，已有团队用它做跨 harness 轨迹分析。E1 报告只有 commit / provider / model，没有采样参数、prompt 与工具 schema 哈希、模型快照，JSONL 也只是自有格式，跨时间复现与跨工具分析都缺契约。

## What Changes

- 报告增加 `sampling{temperature,top_p,seed}`（provider 暴露多少写多少）、`prompt_hash`、`tools_hash`、`model_snapshot`（响应里的 model 字段）、`env{python,uv}`。
- 新增 `scripts/eval/steps.py`：从现有 session JSONL 派生 `steps.json` 每步决策摘要（按 `step_id` 聚合模型用量/finish_reason/工具配对/压缩/围栏/审批/停止原因），只读转换，不改源日志。
- 新增 `scripts/eval/export_otel.py`：JSONL → OTel GenAI span（`invoke_agent` / `execute_tool` / `chat`），标注 Development 状态。
- 缺 `model_snapshot` 时报告标 `reproducibility: partial`；prompt/tools 哈希变化时报告可与旧报告区分。
- 不改自有 JSONL 格式，导出是只读转换。

## Impact

- 代码：`scripts/eval/export_otel.py`、`scripts/eval/steps.py` + `run.py` 元数据字段与 `steps.json` 落盘。
- 规格：`eval` 增加「可复现元数据与 trace 契约」Requirement。
- 测试：tool/call 与 execute_tool span 一一对应；缺快照时 partial。
- 文档：`scripts/eval/README.md` 字段与导出用法。

## Non-goals

- 不改事件日志格式，不引入 OTel SDK 到内核；`steps.json` 是 eval 侧只读派生，不是内核事件。
- 不做云端 trace 后端，不承诺 OTel 语义约定已稳定。
- 不做模型快照的自动探测（provider 给多少记多少）。

## 前置与顺序

Wave 3 第二个；依赖 `e1-budget-cost` 的报告字段管线。
