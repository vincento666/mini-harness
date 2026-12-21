# C-08 变异测试一轮（2026-12-21）

**判据**：每个变异都必须改变**可观察行为**（日志里的 `stop_reason` / 退出码 / 父结果），跑定向判据
（`tests/test_team_budget.py` + `tests/test_cli_run.py::test_every_stop_reason_maps_to_an_exit_code` +
`tests/test_event_vocabulary.py`）看是否变红。脚本：`.tmp/mutate_c08.py`（一次性工具，不入库）。

**基线**：`change/team-budget-and-limits@9991c85`，定向判据 22 passed；还原后 exit=0、无失败。
**测试命令**：`uv run --frozen pytest <上面三个目标> -q`。

| # | 变异（改法） | 结果 | 变红的判据 |
| --- | --- | --- | --- |
| M1 | `NO_CONTINUE_REASONS` 去掉 `TEAM_BUDGET_EXCEEDED`（`goal_driver.py`） | 杀死 | `test_a_budget_cut_round_does_not_start_another_round`、`test_a_budget_cut_round_starts_no_next_round_even_with_an_active_goal`、`test_settle_turn_disarms_the_goal_without_changing_its_phase` |
| M2 | 去掉 `if settings.team_budget.enabled:` 守卫，改成 `if True:` | **存活（dud）** | 无。语义等价：三个上限都是 0 时 `exceeded()` 的每一条都比较不了（`limits.max_*` 假值），判定结果与不执行一致。已换成 M2b |
| M2b | `exceeded()` 里把 `limits.max_tokens` 的真值判断改成 `is not None`（0 被当成上限） | 杀死 | `test_the_team_step_cap_wins_over_max_steps_at_the_same_step`（同一步在第一步就熔断） |
| M3 | token 只加 `input_tokens + output_tokens`，漏 `cache_read` / `cache_write` 两桶 | 杀死 | `test_the_token_reading_sums_all_four_usage_buckets` |
| M4 | 墙钟 `elapsed = now - self.started_at` 改成 `elapsed = 0.0` | 杀死 | `test_going_over_the_wall_clock_limit_cuts_the_step_with_the_budget_word` |
| M5 | 步数比较 `>=` 改成 `>` | 杀死 | `test_the_team_step_cap_wins_over_max_steps_at_the_same_step` |
| M6 | 预算分支挪到 `not generated.tool_calls`（模型自己收尾）之后 | 杀死 | `test_a_completing_step_still_gets_the_budget_word`、`test_the_token_reading_sums_all_four_usage_buckets` |
| M7 | `_child_outcome` 的预算分支改成 `if False:`（子会话熔断落到成功分支） | 杀死 | `test_a_budget_cut_member_is_not_a_success_in_the_parent_result` |
| M8 | `host._run_turn` 的 `budget_cut = ...` 改成 `False`（熔断只停轮不收尾） | 杀死 | `test_the_host_ends_the_whole_run_with_the_budget_word` |
| M9 | `STOP_REASONS_TO_EXIT_CODES` 把预算词映射成 `EXIT_OK` | 杀死 | `test_the_cli_maps_the_budget_word_to_its_own_exit_code`、`test_a_real_run_process_exits_6_and_writes_the_word`、`test_every_stop_reason_maps_to_an_exit_code` |

**结论**：9 个有效变异全部被杀死，无存活变异；M2 是 dud（语义等价），不计入覆盖缺口。
**补判据记录**：M2b 第一版存活，补「两侧都带用量」的对照组后才杀死——这算一次真实的覆盖缺口，已在本轮内补上（`9991c85` 之后的 `test_the_team_step_cap_wins_over_max_steps_at_the_same_step`）。
**累计覆盖**：`usage` 四桶求和、墙钟单调时钟、步数 `>=`、预算优先于 `MAX_STEPS` 与 `MODEL_COMPLETED`、关闭时零回归、父结果、host 收尾、退出码——每处至少一条判据。
