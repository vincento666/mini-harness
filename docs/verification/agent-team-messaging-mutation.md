# agent-team-messaging（C-07）变异记录

**基线**：`change/team-messaging`，代码提交 `04bdf77`（规格提交 `2950ffd`）；D2 修正后补跑 M8，基线提交 `8f46921`。
**做法**：一次只改坏一处实现 → 跑 `tests/test_team_messaging.py`（27 条）→ 记下哪些测试变红 → `git checkout -- <文件>` 还原 → 确认回到基线（27 passed）。**还原前先看 `git status`**，本轮只动 `src/`，未提交的 docs 改动没有一起回滚。

| # | 变异（改法） | 改在哪 | 变红的测试 | 结论 |
| --- | --- | --- | --- | --- |
| M1 | `message_source_of` 不认 `agent`：`kind in {"goal","agent"}` → `kind == "goal"` | `goals.py` | `test_message_source_of_reads_agent_verbatim`、`test_opened_by_human_only_counts_user_sources`、`test_an_agent_opened_turn_has_no_goal_authority`、`test_agent_messages_are_not_memory_evidence` | 杀死（4 条） |
| M2 | `opened_by_human` 退回 `!= "goal"` | `goals.py` | `test_opened_by_human_only_counts_user_sources`、`test_an_agent_opened_turn_has_no_goal_authority` | 杀死（2 条） |
| M3 | 投递即写接收方日志（不等轮边界） | `session/host.py::deliver_to_session` | `test_an_agent_message_is_visible_at_the_next_turn_boundary`、`test_delivery_writes_nothing_until_the_receiver_turns`、`test_the_receiver_is_the_only_writer`、`test_the_sixty_fifth_message_is_refused_without_dropping_anything`、`test_interrupt_stops_a_member_without_leaving_an_orphan` | 杀死（5 条） |
| M4 | 成员不在轮边界取件（`message = None`） | `loop/turn_loop.py::run_session_env` | `test_an_agent_message_is_visible_at_the_next_turn_boundary`、`test_delivery_writes_nothing_until_the_receiver_turns`、`test_the_receiver_is_the_only_writer` | 杀死（3 条） |
| M5 | 队列满时静默丢最旧、照收新的 | `session/host.py::deliver_to_session` | `test_the_sixty_fifth_message_is_refused_without_dropping_anything` | 杀死（1 条） |
| M6 | 证据池不按来源过滤（`continue` → `pass`） | `tools/memory.py::_evidence_texts` | `test_agent_messages_are_not_memory_evidence` | 杀死（1 条） |
| M7 | 人优先被翻转：队友消息先于人的队列 | `session/host.py::_run_turn` 的 finally | `test_a_human_message_keeps_its_slot_ahead_of_team_messages` | 杀死（1 条） |

| M8 | Team 面不再 opt-in：`with_team` 无条件执行（D2 的回归变异） | `session/host.py::_wire_handle` | `test_a_session_without_the_team_preset_has_no_team_tools`、`test_a_plain_subagent_never_sees_the_team_tools`，以及另外 9 条需要 Team 面的判据（共 11 条） | 杀死（11 条） |

**一颗 dud mutant（不算数，记录在此）**：M7 的第一版写成「在人的分支前插一个 `elif False`」，语义等价，27 条全绿——按判据这是 dud mutant，不是覆盖缺口，换成真正换序的版本后立刻变红。**只改写法不改可观察行为的变异不构成判据**。

## 覆盖缺口与处置

无存活变异。M1–M7 是第一轮的七个种子；M8 是 D2 修正后的回归变异（新增代码必须有自己的变异，否则「门禁没接在工具面上」这类回归不会被抓到）。两处「改坏了也不红」的等价路径是设计使然，不进变异表：

- `_channel` 里 `session is None` 的分支：由 `test_the_four_tools_say_so_when_there_is_no_channel` 用 `session=None` 直接钉住（不进本轮变异，因为它不是「改坏实现」而是防御回落）。
- `derive_member_status` 的三态：C-06 的既有判据守，本 change 未改它。
