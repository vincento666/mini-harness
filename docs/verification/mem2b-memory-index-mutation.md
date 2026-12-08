# MEM2b 变异测试（2026-12-06）

实现基线：`7928352`。每个变异改坏一处实现，跑 `tests/test_memory_index.py`，记录变红的测试；随后还原并确认
`31 passed` 与工作区干净。

| # | 变异 | 改法 | 变红的测试 | 判定 |
|---|---|---|---|---|
| 1 | marker 只看「出现过」 | `is_index_mode` 改为 `MARKER in text` | `test_a_marker_on_the_second_line_stays_flat` | 杀死 |
| 2 | 不做 BOM / CRLF 归一 | 去掉 `removeprefix("\ufeff").rstrip("\r")` | `test_a_marker_with_bom_or_crlf_still_enables_index_mode` | 杀死 |
| 3 | 索引模式不写 `Memory dir` | 渲染时跳过该行 | `test_index_render_adds_memory_dir_and_never_the_topic_body`、`test_memory_dir_is_escaped_like_the_body` | 杀死 |
| 4 | upsert 总是追加 | 忽略已有同 slug 行，直接 append | `test_write_topic_replaces_same_slug_in_place`、`test_write_topic_merges_duplicate_slug_lines_keeping_first` | 杀死 |
| 5 | 同 slug 多行不合并 | 保留第二行 | `test_write_topic_merges_duplicate_slug_lines_keeping_first` | 杀死 |
| 6 | 先写索引再写 topic | 交换两次落盘顺序 | `test_write_topic_index_failure_says_the_topic_was_written` 等 2 条 | 杀死 |
| 7 | 先删文件再删索引行 | 交换删除顺序 | `test_delete_topic_file_failure_says_the_index_was_updated` 等 2 条 | 杀死 |

**结论**：7/7 杀死，无存活变异；未新增测试。dud mutant 未计入（未改可观察行为）。
