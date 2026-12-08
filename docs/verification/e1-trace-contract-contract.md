# e1-trace-contract 验证契约

**状态**：2026-12-03 propose 时立；实现前冻结下面口径。
**判据分层**：本 change 不进四道门禁（ADR-0034），验收按「`scripts/eval/tests/` 契约测试 + 真实端点 + 独立代理 UAT」三半。

## 被测对象

`scripts/eval/steps.py` 从 session JSONL 派生的 `<out>/steps.json`；本 change 同时保留原有的报告元数据与 OTel 导出范围。

## steps.json 冻结形状

```json
{
  "schema_version": 1,
  "source": "<session_id>.jsonl",
  "source_sha256": "<hex>",
  "session_id": "<id>",
  "entry": "run|chat|serve|host|subagent|null",
  "max_steps": 24,
  "window": 16000,
  "step_count": 2,
  "steps": [
    {
      "step_id": "<id>",
      "index": 0,
      "start_ts": "<iso8601|null>",
      "end_ts": "<iso8601|null>",
      "duration_ms": 1234.5,
      "stop_reason": "TOOL_CALLS",
      "complete": true,
      "model": {
        "responses": [
          {
            "purpose": null,
            "finish_reason": "tool_calls",
            "streamed": true,
            "first_token_ms": 120.0,
            "tool_call_count": 1,
            "content_hash": "sha256:<hex>",
            "usage": {
              "input_tokens": 10,
              "cache_read_tokens": 0,
              "cache_write_tokens": 0,
              "output_tokens": 4
            }
          }
        ],
        "usage_total": {
          "input_tokens": 10,
          "cache_read_tokens": 0,
          "cache_write_tokens": 0,
          "output_tokens": 4
        }
      },
      "tools": [
        {
          "tool_call_id": "c1",
          "name": "read",
          "arguments_hash": "sha256:<hex>",
          "outcome": "OK",
          "result_hash": "sha256:<hex>",
          "approval": null,
          "fence_code": null,
          "cancelled": false
        }
      ],
      "compactions": [],
      "errors": [],
      "tool_call_count": 1,
      "tool_result_count": 1,
      "compacted": false,
      "fenced": false,
      "aborted": false,
      "provider_error": false
    }
  ]
}
```

## 必须成立的行为（判据）

1. **只读派生**：`write_steps` 前后源 JSONL 字节完全一致；`source_sha256` 等于源文件 SHA-256。
2. **按步分组**：记录按 `payload.step_id` 进同一 step，`steps[]` 保持首次出现顺序；无 `step_id` 的记录不建步。
3. **工具配对**：`tool/call` 与 `tool/result`/`tool/cancelled`/`approval/response`/`error/fence` 以 `tool_call_id` 配对；结果带 `outcome` 与结果哈希，围栏带 `fence_code`。
4. **压缩归因**：`compaction/summary` 归到该步，`compacted=true`，`tokens_saved = max(0, before-after)`，保留 `shadowed_range` 与摘要哈希。
5. **缺失容错**：缺 `step/end`、`usage`、工具结果时字段为 `null`，该步仍出现且 `complete=false`；不抛异常、不丢整步。
6. **确定性**：同一输入派生两次，JSON 序列化（排序键）逐字节相等；`schema_version` 固定为 1。

## 报告可复现元数据（判据）

1. `prompt_hash` 是该次实际 prompt 的 SHA-256；改 prompt 后重跑必须变化。
2. `tools_hash` 取 `session/start.payload.tools`（工具名清单，排序后规范化）的 SHA-256；无会话日志时为 `null`。
3. `model_snapshot` 取 `model/response` 里的模型快照字段；当前内核不写该字段，因此实际为 `null`，报告 `reproducibility=partial`。
4. `sampling{temperature,top_p,seed}` 三键必须存在；CLI 不暴露这些旋钮时值为 `null`，不得省略键。
5. `env{python,uv}` 记录运行环境版本；`uv` 不可用时为 `null`。
6. 新增六键后 `report.json` 恒为 **49 个键**；`review_report` 与 compare 的完整性检查必须接受它们。

## OTel 导出（判据）

1. `export_otel.py` 只读 JSONL，源文件字节不变。
2. 产物固定 `schema: mini.eval.otel.v1`，`resource.deployment.environment = development`。
3. 每个 `tool/call` 恰好一个 `execute_tool` span，`gen_ai.tool.call.id` 与 `tool_call_id` 一一对应；没有孤立 span。
4. 每个 `model/response` 一个 `chat` span；整场一个 `invoke_agent` 根 span。
5. 缺 `tool/result` 时 span 仍导出，结束时间回落到开始时间，不丢调用。
6. 导出确定性：同一日志两次导出的 JSON 排序后相等。

## 不验证什么

- 不把 `steps.json` 变成内核事件或改变事件 JSONL 格式。
- 不存模型/工具正文，只存哈希；不做密钥扫描之外的脱敏。
- 不做跨会话合并、不做 OTel span 的替代品；OTel 导出由独立 Requirement 判。
- 不在 `--mode null` 下伪造空摘要（无日志即不写文件）。

## 测试策略

- `scripts/eval/tests/test_steps.py`：分组与顺序、工具配对、压缩归因、错误与审批、缺失字段、确定性、源字节不变、无日志跳过。
- `scripts/eval/tests/test_otel.py`：span 计数与 id 一一对应、缺失结果仍导出、确定性、源字节不变。
- `scripts/eval/tests/test_runner.py`：mock 跑 `fix-tests` 后写出 `steps.json`，`step_count=3`，首步工具配对为 `c1/OK`；报告六项可复现字段齐全且 `reproducibility=partial`。
- 变异（收尾）：漏掉 `tool_call_id` 配对、把 `tokens_saved` 写成 `before`、缺 `step/end` 时丢步、派生时重写源文件、缺快照仍标 `full`、export 跳过 `tool/result`——每个变异至少被一条测试杀死。
- 真实端点：一次真实会话导出 `steps.json`，逐项核对步骤数与报告 `steps` 一致。
- UAT：见 `docs/verification/e1-trace-contract-uat.md` 第 4 场。

## 外部依赖与风险

- **只有哈希没有正文**：归因能定位“哪步、哪个工具、哪次压缩”，但回答“内容是什么”仍需回读源日志；这是有意的体积与泄漏权衡。
- **事件词表演进**：新增事件类型若带 `step_id` 会自动进 `errors` 之外的忽略路径；需要显式支持时升 `schema_version`。
- **审查覆盖**：`scripts/eval` 不在 `mypy --strict src` 与 ruff 门禁范围内，质量靠 `scripts/eval/tests/` 契约测试。
