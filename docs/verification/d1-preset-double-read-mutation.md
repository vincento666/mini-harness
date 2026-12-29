# D1 preset 双读：变异记录（收尾证据，不是产品代码）

本文件证据来自 2026-12-25 对 head `a0ba103` 的复跑，不在本次 `/tmp` 回收后的重建批次内；原始日志留存状态：原始日志未留存，结论按当轮记录。

对象 `change/d1-preset-double-read`，head `a0ba103`（base `exp/agent-team-0.1.5@1ccbb6e`）。判据：`tests/test_team_presets.py`（seam ②/⑦）、`tests/test_cli_config.py`（seam ⑥）。

| # | 变异（改坏一处实现） | 被哪些判据杀死 |
| --- | --- | --- |
| M1 | `_legacy_fallback` 去掉 `preset_id in permitted` 这道白名单过滤 | `test_a_legacy_id_outside_allowed_presets_is_not_selectable`（`invalid_args → ok`） |
| M2 | 合并时让 v1 覆盖 v2（v1 条目在 v2 之后写入） | `test_a_preset_defined_in_both_tables_warns_and_the_new_table_wins`、`test_a_broken_new_table_keeps_the_last_good_table` |
| M3 | 删掉 `config.preset_conflict` 告警 | 同名冲突单测 + seam ⑥ `test_the_legacy_preset_table_warns_on_stderr` |
| M4 | 删掉 `config.preset_deprecated` 告警 | `test_the_legacy_table_warns_deprecated_with_its_ids`、`test_a_legacy_only_config_still_warns_but_keeps_the_old_path`、seam ⑥ |

结果：**4/4 被杀死**（实现方本地复跑 + 2026-12-25 独立验收复跑，结论一致）。每条还原后 `git status --short` 为空，全量 `1763 passed / 31 skipped`、`TOTAL 94.38%` 回到基线。
