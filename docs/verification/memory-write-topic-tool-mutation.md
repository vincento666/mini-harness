# memory-write-topic-tool — 变异记录

**日期**：2026-12-08 · **执行人**：实现代理
**判据测试**：`uv run pytest tests/test_memory_index.py -q`（38 条；基线绿）
**还原前检查**：每轮先看 `git status --short`，只撤销本轮那一处编辑，保留未提交的实现改动。

| # | 变异 | 改法 | 哪些测试变红 | 结论 |
|---|---|---|---|---|
| M1 | 必填信号消失 | `WriteTopicArgs.content` 加 `default=""` | `test_write_topic_schema_requires_all_five_fields` | 杀死 |
| M2 | 旧入口残留 | `MemoryArgs.action` 的 `Literal` 重新包含 `write_topic` | `test_memory_no_longer_accepts_write_topic` | 杀死 |
| M3 | 计划模式漏拦 | `PLAN_BLOCKED_TOOLS` 去掉 `memory_write_topic` | `test_write_topic_is_blocked_in_plan_mode` | 杀死 |
| M4 | 两笔写入顺序反转 | 先写索引、再写 topic | `test_write_topic_index_failure_says_the_topic_was_written`、`test_write_topic_fails_before_writing_when_the_topic_path_is_blocked` | 杀死 |
| M5 | 索引不再原位替换 | `_upsert_index` 的 slug 命中分支改为 `if False:` | `test_write_topic_replaces_same_slug_in_place`、`test_write_topic_merges_duplicate_slug_lines_keeping_first` | 杀死 |
| M6 | 模式前提消失 | `_write_topic` 去掉 `is_index_mode` 检查 | `test_write_topic_requires_index_mode` | 杀死 |

**结论**：6/6 全杀，无存活变异。每个变异都改变可观察行为（schema `required`、结果词、计划拒绝、
半写文案与落盘副作用、索引行位置、flat 拒绝），不是 dud mutant。

**还原确认**：M1–M6 依次撤销后 `tests/test_memory_index.py` + `test_memory_tool.py` +
`test_memory_consolidation.py` + `test_tool_registry.py` 共 **109 passed**，回到基线。
