# C-10 变异测试（2026-12-21）

**做法**：design §5 的八个种子逐个改坏 → 跑该 seam 的判据文件 →
`tests/test_team_policy_roster.py` + `tests/test_team_messaging.py`（M4–M8 另附
`tests/test_team_budget.py`）→ 还原并核对 sha256 与改坏前一致。

**范围说明（2026-12-21 收口已改正）**：首轮只跑了 seam 的三个判据文件（约 41 条），
不符合纪律要求的「每个变异跑全量」。收口日已在同一 exp 代码（`6c8bd91`）上补跑**全量**
（每个变异一次完整 `uv run --frozen pytest -q`，8 × 约 13 分钟），结果见文末
「全量复跑」。下表保留首轮的 seam 读数，供对照「少跑时漏了哪几条」。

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

## 全量复跑（2026-12-21 收口）

**代码**：`exp/agent-team-0.1.5@6c8bd91`（与本 change 合并后的代码一致）；**做法**：八个种子
逐个改坏 → 跑**全量** `uv run --frozen pytest -q`（无覆盖率，省时间）→ 解析 `FAILED` 行 →
还原并核对 sha256。**结果：8/8 被杀死，无存活。**

| # | 变异 | 全量失败数 | 耗时 | 变红的判据（全量） |
| --- | --- | --- | --- | --- |
| M1 | 去掉登记返回值消费 | 3 | 791 s | `test_a_duplicate_member_name_is_refused_without_a_child_log`、`test_a_refused_registration_leaves_no_half_registered_child`、`test_every_tool_outcome_is_reachable` |
| M2 | 重名后不回滚空日志 | 2 | 793 s | 同 M1 前两条 |
| M3 | 成员额度抄成字面量 16 | 7 | 806 s | `test_a_dispatch_rejected_before_spawn_carries_an_empty_receipt`、`test_activation_limit_is_a_result`、`test_every_tool_outcome_is_reachable`、`test_max_members_is_the_delegation_limit`、`test_max_members_is_the_same_account_as_the_delegation_limit`、`test_the_member_cap_is_still_eight_even_with_a_budget`、`test_the_ninth_member_is_refused_without_an_entry` |
| M4 | 预算词被存活循环吞掉 | 1 | 796 s | `test_a_budget_cut_member_does_not_wait_for_more_messages` |
| M5 | Team 工具无条件注册 | 3 | 791 s | `test_a_plain_subagent_never_sees_the_team_tools`、`test_a_session_without_the_team_preset_has_no_team_tools`、`test_the_member_tools_are_team_only` |
| M6 | 根收尾不回收成员 | 1 | 791 s | `test_the_root_close_reclaims_every_member` |
| M7 | plan 表漏 `team_spawn` | 1 | 796 s | `test_plan_mode_denies_team_spawn_without_a_child_log` |
| M8 | 成员轮收尾直接收会话 | 3 | 800 s | `test_a_duplicate_member_name_is_refused_without_a_child_log`、`test_a_member_idles_between_turns_and_a_message_wakes_it`、`test_the_root_close_reclaims_every_member` |

**首轮漏杀的条目**：M1 的 `test_every_tool_outcome_is_reachable`、M3 的 4 条（回执、两处额度、
预算下的成员上限）只在全量里出现——seam 子集确实会漏「跨文件的词表可达性/额度同源」判据。
**还原核对**：每个变异还原后 sha256 与改坏前一致（`subagent.py` `ecd8af27…`、
`turn_loop.py` `f282eb6c…`、`host.py` `fd7f67cc…`、`dispatch.py` `a4e6f57f…`）；
复跑前 `git diff -- src tests` 为空，复跑后仍为空。

**仍未覆盖**（与首轮相同，读代码核对）：三处 `stop_members` 调用点、`member_tasks` 强引用、
`team_stop` 的 `TOOL_TIMEOUT` 分支。**独立代理未复跑**本轮全量变异。

