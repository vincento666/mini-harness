# mem1b-memory-hygiene — 变异记录（2026-11-30）

**判据基线**：`uv run pytest tests/test_memory.py tests/test_memory_tool.py -q` → **45 passed**。
**注入纪律**：每个变异先断言目标片段存在于当前源码；注入后跑同一组判据；跑完立即还原；最后 `git diff` 为空。**只有死在断言上的才算杀死**。

| # | 变异 | 注入点 | 结果 | 杀它的判据 |
|---|---|---|---|---|
| M1 | 去掉 `search` 的 4096 字节上限 | `tools/memory.py` 的 `limit = MEMORY_SEARCH_LIMIT - …` → `10**9` | **KILLED** | `test_search_is_capped_at_4096_bytes` |
| M2 | `search` 更新 `last_read` | search 分支在返回前写 `state.last_read[scope] = digest` | **KILLED** | `test_search_does_not_satisfy_read_before_write` |
| M3 | 去掉重复检测 | 删除 `append` 前的完整行/块检查 | **KILLED** | `test_duplicate_append_is_rejected`、`test_duplicate_multiline_block_is_rejected` |
| M4 | 80% 阈值改成 100% | `if percent >= 80:` → `>= 100:` | **KILLED** | `test_write_reports_budget_and_warns_at_eighty_percent` |
| M5 | 截断 marker 丢下一步 | `render_memory` 恢复旧的单句 marker | **KILLED** | `test_render_marks_truncation` |

**结论**：5/5 杀死，均死在断言上；没有 TypeError / 收集错误。还原后 `git diff --stat` 为空。

## 未覆盖的坏法

- `search` 的 UTF-8 边界裁剪（单行超过 4096 字节）没有专门判据；当前实现用 `_clip_utf8`，属边界路径，未造这种手改文件。
- `MEMORY_DUPLICATE` 的改述识别只做精确匹配；语义相似不测，已在设计里声明为 MEM3 的 `MERGE`。
