# host-session-title：变异测试一轮

**日期**：2026-12-09。**基线**：`3de4015`（1367 passed / 7 skipped，覆盖率 95.49%）。
每个变异改坏实现 → 跑全量 `pytest -q` → 记录变红的测试 → 还原并确认 `host.py` 无 diff。

| # | 变异 | 改法 | 变红的测试 | 结论 |
|---|---|---|---|---|
| M1 | 标题固定 id 前 8 位 | `derive_title` 开头直接 `return session_id[:8]` | 首条消息、截断、不覆盖、空消息、注入、技能命令、run、子会话 8 条 | 杀死 |
| M2 | 按字节截断 | 截断改成 `encode("utf-8")[:80].decode(ignore)` | `test_title_truncates_at_eighty_code_points` | 杀死 |
| M3 | 不折叠空白 | `" ".join(candidate.split())` → `candidate.strip()` | `test_the_first_message_becomes_the_title` | 杀死 |
| M4 | 每条消息都覆盖标题 | `_adopt_title` 的 `title is not None` 判断改成 `False` | `test_later_messages_do_not_replace_the_title` | 杀死 |
| M5 | 用 `title == id 前缀` 判断首条消息 | `title is not None` → `title not in (None, id[:8])` | `test_later_messages_do_not_replace_the_title`（边界会话被第二条覆盖） | 杀死 |
| M6 | 不限定人类来源 | `_is_human_message` 一律 `return True` | `test_injected_messages_do_not_become_the_title` | 杀死 |
| M7 | 索引不读 `user/message` | 扫描循环改成空序列 | `test_injected_messages_do_not_become_the_title`（旧日志分支退化） | 杀死 |
| M8 | 技能命令取展开体 | `expand_skill_command` 去掉 `title=raw_input` | `test_a_skill_command_uses_its_raw_input` | 杀死 |
| M9 | 索引不读 `session/start.prompt` | `prompt = None` | `test_a_run_session_uses_its_prompt`、`test_a_subagent_title_is_its_task` | 杀死 |

**存活的变异**：无（9/9 全杀）。

**还原确认**：最后一个变异还原后 `git diff --stat src/mini_harness/session/host.py` 为空；
`uv run pytest tests/test_cli_host_title.py -q` 9 passed。

**说明**：M1 是宽变异（固定兜底），一次杀死 8 条判据属预期；M5 专门覆盖「首条摘要恰好等于
id 前 8 位」的边界，证明 `None` 状态位不是可省实现。
