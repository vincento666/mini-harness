# e1-trace-contract — DSH 对齐复核

**日期**：2026-12-03　**结论口径**：`aligned / simplified / deferred`；无对照记 `deferred` 并注明。

## 一手资料

- `deepseek-ai/deepseek-harness@841f76d3c51966375ebed9b25512ebce4ac02079`
  - [`BENCHMARK.md`](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/BENCHMARK.md)
  - 仓库树检索：`git/trees/841f76d…?recursive=1`，按 `trace|otel|span|eval|step` 过滤
- 结论沿用 `docs/verification/e1-eval-runner-dsh-review.md`：DSH 没有 eval runner，也没有每步决策摘要或 OTel 导出。

## 对照结论

| 项 | DSH 一手 | 本 change | 结论 |
|---|---|---|---|
| 1 形状 | 无 `steps.json` 结构；事件日志是内核日志，不是 eval 报告 | 新增派生文件：`schema_version`、`source_sha256`、`steps[]`（模型/工具/压缩/错误） | `deferred`（无对照；mini 自有 eval 形状） |
| 2 机制 | 无“从日志派生每步摘要”的组件 | `scripts/eval/steps.py` 只读解析 session JSONL，`run.py` 跑完落盘 | `deferred`（无对照） |
| 3 语义 | 无派生字段的默认值/缺失规则 | 缺失字段留 `null`、不丢步、不抛异常；`schema_version=1` 演进 | `deferred`（无对照） |
| 4 不变量 | 无 eval 派生不变量 | 不改源 JSONL 字节；不碰内核 A–F；只读转换 | `deferred` |
| 5 面 | 无 eval 面 | 模型/人/日志面不变；新增的只是 eval 产物文件 | `deferred` |
| 6 失败与降级 | 无对照 | 坏行/缺 `step_id` 跳过该记录；无日志（`--mode null`）不写 `steps.json` | `deferred` |
| 7 组合与扩展 | 无对照 | 单文件模块，无插件/作用域；后续组件缝留给 E2 | `deferred` |
| 8 资源与约束 | 无对照 | 只读整份日志，文件量级与 E1 任务相同；不引入预算 | `deferred` |
| 9 信任与授权 | 无对照 | 不扩大权限；只存哈希不存正文，避免密钥进产物 | `deferred` |
| 10 回放与确定性 | DSH 有 replay，但没有“派生步摘要” | 派生只读、确定性、`source_sha256` 固定输入版本 | `deferred`（DSH 无对应产物） |

## 明确不声称对齐 DSH 的部分

1. `steps.json` 的字段与分组口径是 E1 自建，不能写“对齐 DSH”。
2. `tool/call` 与 `tool/result` 的配对、压缩与围栏归因是 mini 事件词表的投影，不是 DSH 的 span 模型。
3. OTel 导出是独立 Requirement（`export_otel.py`），与 `steps.json` 并存；两者都不改内核 JSONL。
