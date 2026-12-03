# 变异测试：e2-memory-store

**日期**：2026-12-03。
**基线**：全量 `1065 passed / 6 skipped`；覆盖率 `TOTAL 96.67%`（门槛 94）。
**方法**：逐条改坏实现 → 跑全量测试（`uv run pytest -q`）→ 记录哪些变红 → 用 `git checkout -- <file>` 还原 → 确认回到基线（`git status --short` 只剩本轮有意修改的测试文件）。每个变异都必须改变可观察行为。

## 变异

| # | 变异 | 改法 | 结果 |
|---|---|---|---|
| M1 | 注入绕过组件 | `turn_loop.py` 的 `_maybe_emit_memory` 不再读 `env.components.memory`，改按 `settings.workspace` 重建 `default_memory_store` | **杀死 2 条**：`test_fake_memory_store_changes_injection`、`test_a_child_inherits_the_parent_memory_store`（fake 哨兵不再出现在 `memory/loaded`） |
| M2 | 工具绕过组件 | `tools/memory.py` 不再用 `session.components.memory`，改从 `settings.workspace` 重建 `FileMemoryStore` | **杀死 2 条**：`test_memory_tool_writes_through_component_store`（fake 字典为空）、`test_every_tool_outcome_is_reachable`（缺 `MEMORY_DUPLICATE`、`MEMORY_FULL`） |
| M3 | 子会话不继承 store | `tools/subagent.py` 的 `child_components` 把 `memory` 换成 `NullMemoryStore()` | **杀死 1 条**：`test_a_child_inherits_the_parent_memory_store`（子日志无 `memory/loaded`） |
| M4 | 清单哈希不含预算 | `memory.py` 的 `FileMemoryStore.info` 改为 `config_hash({})` | **存活** → 覆盖缺口，已补 `test_file_store_info_hash_covers_both_budgets`；补测在基线绿（`1 passed`），在该变异下红（`715a86e7d038` vs `44136fa355b3`） |
| M5 | 空后端写入静默成功 | `components.py` 的 `NullMemoryStore.write` 由 `raise OSError` 改为 `return None` | **杀死 1 条**：`test_default_components_use_unavailable_memory_store`（`DID NOT RAISE OSError`） |
| M6 | 清单只改 payload | `SessionComponents.payload()` 去掉 `self.memory.info`（清单 7→6） | **杀死 2 条**：`test_session_start_records_component_manifest`、`test_fake_memory_store_changes_injection`（末项变成 `failure/default`） |
| M7 | 组合忽略注入参数 | `compose_components` 的 `memory` 恒为 `NullMemoryStore()`，忽略传入的 store | **杀死 9 条**：`test_session_start_records_component_manifest`、`test_first_turn_loads_both_scopes_into_context`、`test_unchanged_memory_is_not_reemitted`、`test_a_change_mid_session_is_not_reemitted`、`test_a_deleted_memory_is_not_retired`、`test_a_fact_written_by_the_tool_is_recalled_in_a_new_session`、`test_project_memory_anchors_the_discovery_root_in_default_mode`、`test_project_memory_is_writable_as_a_plain_file_when_workspace_covers_it`、`test_resume_does_not_reload_unchanged_memory` |

## 覆盖缺口与补测

- **M4（配置哈希不含预算）存活**：规格要求 `FileMemoryStore` 的 `config_hash` 覆盖 project 2200 / user 1375 两个上限，但原判据只检查清单里有 `config_hash` 字段。补 `tests/test_memory.py::test_file_store_info_hash_covers_both_budgets`，断言 `info.id == "memory/file"` 且哈希等于以两个上限为输入的 `config_hash`。补测先确认基线通过，再在该变异下变红。
- 其余六个变异都被既有判据杀死，无需补测。

## 还原

七个变异都用 `git checkout -- <改动文件>` 反向改回。最终 `git status --short` 只有本轮有意新增的 `tests/test_memory.py`；跑 `bash scripts/gates.sh` 得 `1065 passed / 6 skipped`，`bash scripts/coverage-report.sh` 得 `TOTAL 96.67%`，确认回到并守住基线。
