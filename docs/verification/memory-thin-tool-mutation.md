# memory-thin-tool — 变异测试记录（2026-12-01）

**判据**：每个变异必须改变可观察行为；每条变异至少被一条测试杀死；存活算覆盖缺口，先补一条能杀死
它的测试（在变异下确认红），再还原。

| # | 变异 / 改法 | 观察到的红 | 结论 |
|---|---|---|---|
| M1 | `memory.py` 的 `PROJECT_CHAR_LIMIT` 2200 → 2201 | 首轮**存活**：`test_project_load_truncates_at_character_limit` 等用常量断言，值变了测试跟着变 | **覆盖缺口**。补 `test_budgets_are_pinned_to_the_spec_values`（断言 2200 / 1375 字面量）；重跑 M1 → `test_budgets_are_pinned_to_the_spec_values` 红，杀死 |
| M2 | `tools/memory.py` 删掉 `replace` 的 `occurrences > 1` 分支 | `test_replace_multiple_occurrences_is_ambiguous`：`OK` ≠ `EDIT_TARGET_AMBIGUOUS` | 杀死 |
| M3 | `turn_loop.py` 把 `if last_seq is not None and not shadowed:` 改成只看 `last_seq` | `test_injection_is_frozen_and_shadow_reemits_current_file`：遮蔽后应两条，实得 1 条 | 杀死 |
| M4 | `tools/memory.py` 删掉 `add` 的完全重复检查 | `test_add_exact_duplicate_is_rejected`：`OK` ≠ `MEMORY_DUPLICATE` | 杀死 |
| M5 | `tools/memory.py` 的 `remove` 也强制预算（`enforce_budget=True`） | `test_remove_can_shrink_an_oversize_file`：`MEMORY_FULL` ≠ `OK` | 杀死 |
| M6 | `turn_loop.py` 删掉 `if scope in state.absent: continue` | `test_a_memory_file_created_mid_session_is_not_injected`：会话中新建的 `MEMORY.md` 被注入 | 杀死 |

## 还原与基线

- 每个变异后按原值改回；未用 `git checkout`，避免把本轮未提交改动一起回滚。
- 还原后 `uv run pytest -q tests/test_memory.py tests/test_memory_tool.py` 全绿；ruff / mypy 全绿。
- M1 的教训：预算这类「规格钉死的值」必须用字面量判据，不能用被测常量自我一致。

## Learning Gate

**NO-PROMOTION**。本轮唯一可复用信号（M1 的字面量判据）已写进本文件；`docs/lessons.md` 的
Candidate Inbox 现有 18 条（> 15），按 AGENTS「收件箱超过 15 条先消化再收」，本轮不再追加，先消化。
