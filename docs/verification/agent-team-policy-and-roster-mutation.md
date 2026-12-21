# C-10 变异测试（2026-12-21）

**做法**：design §5 的八个种子逐个改坏 → 跑该 seam 的判据文件 →
`tests/test_team_policy_roster.py` + `tests/test_team_messaging.py`（M4–M8 另附
`tests/test_team_budget.py`）→ 还原并核对 sha256 与改坏前一致。

**范围说明（与纪律的偏差）**：纪律要求每个变异跑全量测试。本轮对每个变异只跑该 seam 的
三个判据文件（约 41 条），把全量留给干净树那一次（见 `docs/CURRENT.md` 的门禁读数）；
理由：本轮八个变异都只改一条判据链上的一个点，而全量一次约 13 分钟。干净树全量见交付报告。

| # | 变异（改法） | 结果 | 变红的判据 |
| --- | --- | --- | --- |
| M1 | 去掉登记返回值消费：`registered = True`，仍调用登记 | 2 failed / 39 passed | `test_a_duplicate_member_name_is_refused_without_a_child_log`、`test_a_refused_registration_leaves_no_half_registered_child` |
| M2 | 重名后不回滚空日志：`unlink` 换成 `pass` | 2 failed / 39 passed | 同上两条 |
| M3 | 成员额度抄成字面量：`max_active = 16` | 2 failed / 39 passed | `test_max_members_is_the_same_account_as_the_delegation_limit`、`test_the_ninth_member_is_refused_without_an_entry` |
| M4 | 预算词被存活循环吞掉：删掉 `TEAM_BUDGET_EXCEEDED` 的 `break` | 1 failed / 40 passed（6.6 s） | `test_a_budget_cut_member_does_not_wait_for_more_messages`（`TimeoutError`） |
| M5 | Team 工具无条件注册：`with_team` 恒执行 | 3 failed / 38 passed | `test_the_member_tools_are_team_only`、`test_a_session_without_the_team_preset_has_no_team_tools`、`test_a_plain_subagent_never_sees_the_team_tools` |
| M6 | 根收尾不回收成员：`stop_members` 首行 `return` | 1 failed / 40 passed | `test_the_root_close_reclaims_every_member` |
| M7 | plan 表漏 `team_spawn` | 1 failed / 40 passed | `test_plan_mode_denies_team_spawn_without_a_child_log` |
| M8 | 成员轮收尾直接收会话：`member = False` | 3 failed / 38 passed（16.5 s） | `test_a_member_idles_between_turns_and_a_message_wakes_it`、`test_the_root_close_reclaims_every_member`、`test_a_duplicate_member_name_is_refused_without_a_child_log`（超时连锁） |

**存活变异**：无。八个都至少被一条判据杀死。

**还原核对**：每个变异还原后 sha256 与改坏前一致（`restored=OK`）：
`subagent.py` `ecd8af2783c07595…`、`host.py` `fd7f67cc7a146585…`、
`turn_loop.py` `f282eb6cd468fa03…`、`dispatch.py` `a4e6f57f4d2d120f…`。

**未覆盖的接线**（读代码可核对，但本轮没有判据能因它变红）：

1. `_run_turn` 的 `SESSION_ENDED` 分支、`DELETE /sessions/{id}` 与 `shutdown` 对
   `stop_members` 的三处调用——判据只覆盖了 `stop_members` 本身。
2. `DelegationState.member_tasks` 的强引用（若删掉，任务是「可能被 GC」而非确定失败）。
3. `team_stop` 的 `TOOL_TIMEOUT` 分支（要卡死 provider 才可达）。
