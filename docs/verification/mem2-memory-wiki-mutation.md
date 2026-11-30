# mem2-memory-wiki — 变异测试（2026-11-30）

每轮：改坏一处实现 → 全量 `pytest -q` → 记录变红的测试 → `git checkout --` 还原并确认基线
（还原前 `git status --short` 只允许出现被改的那一个文件）。基线：**1145 passed / 6 skipped**。

| # | 变异 | 改法 | 变红的测试（代表） | 结果 |
|---|---|---|---|---|
| M1 | marker 检测去掉 | `_is_index` 恒返回 `False`（索引文件全按扁平处理） | `test_read_topic_returns_the_body_and_records_the_digest`、`test_write_creates_a_topic_without_prior_read`、`test_the_first_turn_injects_index_topics_and_the_memory_dir`（全量 50 red） | 杀死 |
| M2 | digest 不含 topic 元数据 | `_index_digest` 直接 `return _digest(raw)` | `test_index_digest_changes_when_a_topic_changes`、`test_a_topic_change_mid_session_is_reemitted` | 杀死 |
| M3 | 跨 topic 搜索漏 topic | `_search_index` 删掉遍历 `list_topics` 的循环 | `test_search_covers_the_index_and_every_topic`、`test_index_search_is_capped_at_4096_bytes` | 杀死 |
| M4 | 删除先删文件 | `delete_topic` 把 `unlink` 挪到 `write_index` 之前 | `test_delete_index_failure_has_no_side_effects`、`test_delete_file_failure_leaves_an_orphan_and_can_retry` | 杀死 |
| M5 | split 不校验拼接 | `SplitPlan.joined` 丢掉最后一条（`entries[:-1]`） | `test_split_write_rebuilds_the_original_bytes`、`test_split_bullets_rebuilds_the_original_bytes`、`test_split_plain_prose_becomes_a_general_topic` | 杀死 |
| M6 | 索引预算放水 | `write_topic` 的字节上限改成 `INDEX_BUDGET * 2` | `test_write_index_capacity_is_checked_before_topic_write` | 杀死 |
| M7 | 注入块不给 `Memory dir` | `_render_index` 删掉 `Memory dir: …` 一行 | `test_index_render_lists_topics_and_the_memory_dir_without_bodies`、`test_index_render_stays_within_the_injection_budget`、`test_the_first_turn_injects_index_topics_and_the_memory_dir` | 杀死 |
| M8 | split 丢前言 | `_split_sections` / `_split_bullets` 删掉前言进 `general` 的分支 | `test_split_write_rebuilds_the_original_bytes`、`test_split_bullets_rebuilds_the_original_bytes` | 杀死 |
| M9 | 裸 append 放行 | 删掉索引模式不带 `topic` 的 `append` 拒绝 | `test_bare_append_in_index_mode_is_rejected` | 杀死 |
| M10 | 文件工具读算先读 | `_edit_topic` 删掉 `expected is None → WRITE_WITHOUT_READ` | `test_append_to_topic_requires_read_topic`、`test_a_file_tool_read_does_not_satisfy_the_topic_cas` | 杀死 |

## 结论

- **10/10 全部被至少一条测试杀死**，无存活变异，无覆盖缺口需要补判据。
- M1 的 50 条红里包含注入、工具、CLI 黑盒三层，说明 marker 是全局总开关，判据没有集中在单层。
- M5 第一次跑被并行的 `git checkout` 提前还原而误判全绿；重做后确认红，记录保留这条操作教训。
