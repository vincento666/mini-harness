# e1-trace-contract — 变异测试

**日期**：2026-12-03　**范围**：`scripts/eval/steps.py`、`scripts/eval/export_otel.py`、`scripts/eval/run.py`。
**全量口径**：本 change 的实现全在 `scripts/eval`，不被 `tests/` 覆盖，因此每个变异的“全量测试”指 `uv run pytest scripts/eval/tests -q`（四道门禁只覆盖 `src` / `tests`，不适用）。

## 结果

| # | 变异 | 改法 | 变红的测试 | 判定 |
|---|---|---|---|---|
| 1 | `tokens_saved` 算错 | `max(0, before-after)` → `before` | `test_compaction_fence_and_errors_are_attributed`（`1000 != 800`） | 杀死 |
| 2 | 步完成标记丢失 | 删掉 `step["complete"] = True` | `test_groups_steps_and_pairs_tools`（`False is not True`） | 杀死 |
| 3 | span 配对错位 | `gen_ai.tool.call.id` 写工具名而非 `tool_call_id` | `test_each_tool_call_has_one_execute_tool_span`、`test_missing_result_still_exports_span` | 杀死 |
| 4 | 缺快照仍标可复现 | `reproducibility` 恒为 `full` | `test_report_records_reproducibility_metadata`（`full != partial`） | 杀死 |
| 5 | 不落 steps.json | 删掉 `write_steps(...)` 调用 | `test_mock_run_writes_steps_json`（`FileNotFoundError`） | 杀死 |

## 还原确认

每个变异后都已用 Edit 还原到原文；跑 `uv run pytest scripts/eval/tests -q` 回到基线（125 passed）。`git status` 只包含本 change 的预期改动，无变异残留。

## 未覆盖的语义等价改法（dud mutant）

- 把 `hashlib.sha256` 换成同长度的其他哈希：改变的是值但不可观察为失败，测试只断言前缀/长度，不作为 meaningful mutant。
- 调换 `steps[]` 内字典键顺序：JSON 序列化后不影响语义，不测。
