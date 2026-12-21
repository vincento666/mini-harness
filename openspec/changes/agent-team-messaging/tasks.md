# agent-team-messaging：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-21）**：apply 已完成并落盘（分支 `change/team-messaging`，基线 `change/team-budget-and-limits@7ff88a3`）；四道门禁全绿、真实端点 PASS；**4.2 UAT 待独立代理执行与判决**，4.5 归档同步未做（不合 main）。`openspec` 不在 PATH，用 `npx -y @fission-ai/openspec@2.4.1` 代跑。

## 0. 开工前置

- [x] 0.1 C-06 已合入：名字与 roster 投影可用（寻址依赖它）
- [x] 0.2 F1–F4 裁定落盘（ADR-0071 的读法、两个结果词、完成通知方式）；ADR-0072 状态已转 `accepted`——裁定见 `design.md` §10 第一张表
- [x] 0.3 归档序复核：本 change 的 delta 在 apply 前按基线 `openspec/specs/{subagent-delegation,goal,memory}/spec.md` 复核过（三条 delta 的目标小节都在基线里存在）

## 1. 来源识别与权威（seam ① 回合循环）

- [x] 1.1 `message_source_of` 认 `agent`：返回含 `from_session_id` / `from_name` 的 dict；未知 kind 仍回落 `user`——`tests/test_team_messaging.py::test_message_source_of_reads_agent_verbatim`
- [x] 1.2 `opened_by_human` 改 `== "user"`：agent 轮 `human_driven == False`、goal 轮仍 False、人轮仍 True——`::test_opened_by_human_only_counts_user_sources`
- [x] 1.3 权威结果：agent 轮里 `create_goal` 返回 `GOAL_AUTHORITY_REQUIRED`、日志无 `goal/updated`；人轮对照组仍 `OK`——`::test_an_agent_opened_turn_has_no_goal_authority`、`::test_a_human_opened_turn_still_has_goal_authority`
  - 偏差：`update_goal` 的 `edit/pause/resume` 走同一个 `human_driven` 闸门，没有单独写判据（同一份实现，一个值）；`complete` / `blocked` 的「不受影响」由 `goal` 主规格的既有判据覆盖

## 2. 载体与投递（seam ④ 日志 / ⑦ 委派）

- [x] 2.1 `Inbox` + 投递：接收方不在跑时只入队、不写日志——`::test_delivery_writes_nothing_until_the_receiver_turns`（断言投递前后日志字节相同）
- [x] 2.2 轮首落账：接收方轮首把队首消息经**自己的** `run_turn(user_message=…, message_source=<agent>)` 写入，`turn/start` 在其之前——`::test_an_agent_message_is_visible_at_the_next_turn_boundary`（含 `replay` 逐点相等）
- [x] 2.3 单写者：接收方日志 `seq` 连续；发送方日志只有自己的 `tool/call` + `tool/result`——`::test_the_receiver_is_the_only_writer`
- [x] 2.4 轮内到达的消息留队到本轮收尾（它是**新轮**的开启输入）——`::test_delivery_writes_nothing_until_the_receiver_turns`（断言 `turn/start` 恰好 2 个）
- [x] 2.5 完成通知：成员收尾给 Lead 发一条 agent 消息，正文含 `status` 与收尾文本——`::test_a_member_finish_notifies_the_lead`
- [x] 成员 → Lead：成员的工具面继承 Team 通道——`::test_a_member_can_message_the_lead`；成员不能建成员——`::test_a_member_cannot_create_another_member`

## 3. 队列、优先权与工具面（seam ② 工具管线 / ⑥ CLI 黑盒）

- [x] 3.1 人优先：人在跑一轮时三条 agent 消息入队，人的下一条仍按 `QUEUE_DEPTH=1` 放行，且排在队友消息之前——`::test_a_human_message_keeps_its_slot_ahead_of_team_messages`
- [x] 3.2 队列满：第 65 条得到 `TEAM_QUEUE_FULL`，不丢已有消息——`::test_the_sixty_fifth_message_is_refused_without_dropping_anything`
- [x] 3.3 未知目标：不存在的名字/id 返回 `TEAM_TARGET_UNKNOWN`，不写任何日志——`::test_an_unknown_target_writes_nothing`、`::test_the_tools_reject_blank_args_and_unknown_targets`
- [x] 3.4 工具面：四个 Team 工具只由 `with_team` 并进会话工具面，且**只有 `[team] enabled` / `team_enabled` 的会话才调 `with_team`**（D2 修正）——`::test_team_tools_appear_only_with_a_channel`、`::test_a_session_without_the_team_preset_has_no_team_tools`、`::test_a_plain_subagent_never_sees_the_team_tools`、`tests/test_team_budget.py::test_the_team_preset_switch_is_a_bool_and_defaults_off`
- [x] 3.5 证据池：`agent` 来源的消息不进记忆证据——`::test_agent_messages_are_not_memory_evidence`（对照组 `::test_human_messages_are_still_memory_evidence`）
- [x] 3.6 冻结面：`protocol=1`、九键、无新端点、事件词表快照不变——`tests/test_event_vocabulary.py`、`tests/test_cli_host_protocol_surface.py` 全绿；`::test_the_catalog_does_not_know_team_tools` 钉住「不进配置目录」
  - 偏差：`ToolOutcome` 词表从 36 增到 38（`TEAM_QUEUE_FULL` / `TEAM_TARGET_UNKNOWN`），因此 `tests/test_tool_registry.py` 的计数与 `tests/test_vocabulary_reachability.py` 的可达性各加了两条——这是 F2/F3 的直接后果，不是事件词表变化

## 4. 收尾

- [x] 4.1 真实端点验收（`docs/verification/agent-team-messaging-real-endpoint.md`）：DeepSeek 下 Lead + 1 成员互发两条消息、成员收尾通知回 Lead、两侧 `replay` 相等、`human_driven=False`
- [x] 4.2 UAT 验收（`docs/verification/agent-team-messaging-uat.md`）：第一轮由独立代理判 **ISSUES**（D1/D2/D6/D7），四条已修并经**复核 PASS**（2026-12-21，测试工程师，独立会话）；观察表按修复后重跑的实测值回填，判决栏为复核终值。场次手册与造场脚本（`agent-team-messaging-uat-scene.py`）可复跑，无人的专场次
  - **已知限制（本轮不修，随任务书裁定）**：**D3** 根会话的系统提示与工具表在 Team preset 打开后仍有漂移（提示词没提四个工具；`session/start.tools` 记 18 项而同一会话 `model/request` 的 `tools` 是 22 项，因为 `start` 在 `_wire_handle` 接上 Team 面之前写出）→ 归 C-10 与提示词收敛；**D5** `goal edit` 走的是与 `pause/resume` 同一个 `human_driven` 闸门，没有独立判据 → 归 C-09
- [x] 4.3 变异测试一轮（`docs/verification/agent-team-messaging-mutation.md`）：design §5 的七个种子逐个改坏，全部被杀死，还原后回到基线
- [x] 4.4 Learning Gate：见 `docs/lessons.md` 收件箱（2026-12-21 那一条）
- [ ] 4.5 归档时 sync delta 进主规格：`subagent-delegation`（三条 ADDED）、`goal`（一条 MODIFIED + 一条 ADDED）、`memory`（一条 ADDED），`openspec validate --all --strict` 全量重跑——按约束本 change **不合 main**，留给归档动作
