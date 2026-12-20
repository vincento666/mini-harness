# agent-team-budget-and-limits：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-21）**：1.1–3.3 已 apply（分支 `change/team-budget-and-limits`，基线 `change/team-member-surface@bc98637`）；4.1 / 4.3 已跑，4.2 交独立代理，4.4 已落，4.5 属归档。`openspec` 不在 PATH，用 `npx -y @fission-ai/openspec@2.4.1` 代跑。

## 0. 开工前置

- [x] 0.1 C-06 已合入（成员上限 8 的口径在，本 change 只在其上装预算）—— 基线 `bc98637` 的 `MAX_MEMBERS == MAX_ACTIVE_SUBAGENTS == 8` 与 `DefaultSubagentPolicy.max_active` 同源
- [x] 0.2 F1–F4 裁定落盘 —— 取 design 的推荐值（三维都做 / `io_failed` / 一个词 / 只在步末），理由与代价记在 design §6、§7；`docs/agent-team/03-decisions-and-risks.md` 的 D11 在 propose 分支上，本分支白名单不含它
- [x] 0.3 归档序复核 —— 主规格 `turn-loop` 的「停止判定写在 step/end」仍是七词表（缺 `NETWORK_ERROR`，落后代码一个词）；delta 已按实况补成九词表并在 design 顶部记明

## 1. 词表与配置（seam ① 回合循环）

- [x] 1.1 `StopReason` 加 `TEAM_BUDGET_EXCEEDED`，`STOP_REASONS` 同源跟随；`NO_CONTINUE_REASONS` 加同词 —— 判据 `tests/test_team_budget.py::test_the_stop_reason_vocabulary_gains_exactly_one_value`（九词表逐字钉死）、`::test_a_budget_cut_round_does_not_start_another_round`
- [x] 1.2 `[team.budget]` 三个字段与装配期校验 —— 判据 `::test_a_bad_budget_value_is_a_config_failure_before_the_session_starts`（负数 / `bool` / 字符串 / 小数 / 未知键）、`::test_the_config_file_accepts_the_team_section`、`::test_the_budget_defaults_are_closed_in_the_layer_stack`
- [x] 1.3 关闭时零回归：未配置预算时预算检查整段跳过 —— 判据 `::test_the_team_step_cap_wins_over_max_steps_at_the_same_step` 的对照组（预算关掉时收尾词仍是 `MAX_STEPS`）+ 全量既有判据一行未改、全绿

## 2. 熔断（seam ①）

- [x] 2.1 token 维度 —— 判据 `::test_going_over_the_token_limit_cuts_the_step_with_the_budget_word`（第一步 60 不超 100、第二步累到 120 熔断；`step/end` / `turn/end` / `session/end` 三处同词、无第三步）
- [x] 2.2 墙钟维度 —— 判据 `::test_going_over_the_wall_clock_limit_cuts_the_step_with_the_budget_word`（慢的一步 1.1s > 1s 收尾）；`::test_the_wall_clock_comes_from_the_run_not_from_the_log_timestamps`（把 `session/start.ts` 改成两年前不误熔断：读的是单调时钟）
- [x] 2.3 步数维度优先于 `MAX_STEPS` —— 判据 `::test_the_team_step_cap_wins_over_max_steps_at_the_same_step`
- [x] 2.4 不续轮 —— 判据 `::test_a_budget_cut_round_starts_no_next_round_even_with_an_active_goal`（有 active 目标 + 已武装，仍只有 1 个 `turn/start`、`rounds_started` 不动、`phase` 仍 `active`）、`::test_settle_turn_disarms_the_goal_without_changing_its_phase`
- [x] 2.5 不串轴 —— 判据 `::test_a_budget_cut_does_not_touch_the_other_axes`（无 `error/fence`、无 `error/context`、无 `error/abort`；`turn/start` 的 `sandbox`/`approval` 不变；事件类型集不越界）

## 3. 父结果与冻结面（seam ⑦ / ⑥）

- [x] 3.1 子会话熔断的父结果 —— 判据 `::test_a_budget_cut_member_is_not_a_success_in_the_parent_result`（`outcome == TOOL_IO_FAILED`、`subagent.stop_reason == TEAM_BUDGET_EXCEEDED`、`status == io_failed` 在旧词表内；父轮照常跑第二步）
- [x] 3.2 普通 subagent 零回归 —— 既有 `tests/test_subagent.py` 全绿，一行未改
- [x] 3.3 冻结面 —— `protocol` 仍 `1`、读面九键未动、无新端点、无新事件类型（`::test_a_budget_cut_does_not_touch_the_other_axes` 的事件类型集 + `tests/test_event_vocabulary.py` 全绿）；成员数上限仍是 8（`::test_the_member_cap_is_still_eight_even_with_a_budget`）
- [x] 3.4 运行级收尾（proposal 没编号，属 2.3 之后发现的落地面）—— 判据 `::test_the_host_ends_the_whole_run_with_the_budget_word`（`status == ended`、`session/end` 同词、再投消息是 404 语义）；`::test_the_cli_maps_the_budget_word_to_its_own_exit_code`（退出码 6，不复用 3/4）；`::test_a_real_run_process_exits_6_and_writes_the_word` 与 `::test_a_real_chat_process_ends_the_session_on_the_budget_word`（真子进程）
- [x] 3.5 壳投影为失败态（A7；proposal 已同步成「只加两行映射」，不再写「不改壳」）—— `shell/src/core/groups.ts` 的 `STOP_LABEL` 与 `shell/src/core/notify.ts` 的 `STOP_REASON_TEXT` 各加一条；判据 `shell/tests/groups.test.ts::熔断轮显示失败态，不是已完成` 与 `shell/tests/core/notify.test.ts` 文案表的该行；`tsc` + 壳 `vitest` 全绿

## 4. 收尾

- [x] 4.1 真实端点验收 —— `docs/verification/agent-team-budget-and-limits-real-endpoint.md`（R1 token / R2 父结果 / R3 零回归 / R4 墙钟 2.9s>1s，四条都带会话 id 与字段原文；**misses 三条**也写在同一份文件里：日志未归档、`chat` 无真实端点、成员 8 未跑真实 9 并发）
- [x] 4.2 UAT 验收 —— 场次与观察表已填实测值（`docs/verification/agent-team-budget-and-limits-uat.md`）；**独立验收 2026-12-21 判 PASS**，判决不在本分支
- [x] 4.3 变异测试一轮 —— `docs/verification/agent-team-budget-and-limits-mutation.md`
- [x] 4.4 Learning Gate —— 收件箱当时已满 15/15（行预算 260/260），按「先消化」并进既有条目：可执行两条进 L-183（两条独立守卫时各改一次）与 L-184（真实端点必须显式 `--proxy`），判断一条进 L-181（真源优先级：spec scenario > design 散文）；`scripts/check-lessons.py` 通过
- [ ] 4.5 归档时 sync delta 进主规格：`turn-loop`（一条 MODIFIED + 一条 ADDED）、`subagent-delegation`（一条 ADDED），`openspec validate --all --strict` 全量重跑；不手改主规格假绿 —— **属归档，本任务书不做**
