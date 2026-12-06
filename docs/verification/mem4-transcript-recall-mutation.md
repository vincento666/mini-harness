# MEM4 变异测试记录

**日期**：2026-12-06 · **基线**：`tests/test_recall.py` 36 passed；`tests/test_cli_config.py` 31 passed。
**做法**：每次只改一处实现（`cp` 备份 → `Edit` 改坏 → 跑目标测试 → `cp` 还原 → `cmp` 确认字节一致）。
**目标测试**：项目过滤 / 当前会话 / 脱敏相关用 `tests/test_recall.py`；开关门禁用 `tests/test_recall.py tests/test_cli_config.py`。

| # | 变异 | 改法 | 变红的测试 | 判定 |
|---|---|---|---|---|
| M1 | 去掉项目过滤 | `if not _same_path(anchor, project_root)` → `if False` | `test_hits_only_the_current_project`、`test_tool_renders_every_skip_reason` | 杀死 |
| M2 | 去掉当前会话排除 | `if path.stem == current_session_id` → `if False` | `test_hits_only_the_current_project`、`test_tool_renders_every_skip_reason` | 杀死 |
| M3 | 去掉脱敏 | `redact()` 直接 `return text` | `test_snippet_is_capped_and_redacted`、`test_a_secret_only_query_returns_nothing`、`test_a_secret_crossing_the_window_is_still_redacted`、`test_a_long_pem_block_is_redacted_before_windowing` | 杀死 |
| M4 | 去掉 `limit` 校验 | `if not 1 <= limit <= MAX_LIMIT` → `if False` | `test_query_boundaries` | 杀死 |
| M5 | 去掉默认关闭 | `_catalog` 无条件追加 `recall_tool_definitions()` | `test_memory_recall_is_off_by_default`、`test_recall_in_the_whitelist_requires_the_switch`、`test_recall_in_a_preset_requires_the_switch`、`test_no_config_file_means_builtin_defaults`、`test_the_same_cli_under_two_config_files_yields_different_payloads` | 杀死 |
| M6 | 去掉片段上限 | `if len(body) > budget` → `if False` | `test_truncation_does_not_cut_the_redaction_marker`（长度 203 > 200） | 杀死 |
| M7 | 去掉扫描份数上限 | `MAX_SESSION_FILES = 200` → `1000` | `test_scan_cap_skips_the_oldest_logs` | 杀死 |
| M8 | 去掉窗口边界残片清理 | `_trim_partial_marker(...)` → `body.strip()` | `test_window_boundaries_do_not_leave_a_partial_marker`（片段以 `CTED]` 开头） | 杀死 |

**结论**：8/8 全杀，无存活变异。**还原后基线**：两文件与备份 `cmp` 字节一致；67 个目标测试全绿。

**未纳入变异的等义改法**：把 `sk-` 正则前后 `\b` 换成否定环视、把两次稳定排序合并成元组键——可观察行为等价，属 dud mutant，不计。
