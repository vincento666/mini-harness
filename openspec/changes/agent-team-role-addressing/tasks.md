# agent-team-role-addressing：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态**：本轮只落规格与路线（`propose`），未 apply；代码零改动。

## 0. 开工前置

- [ ] 0.1 基线核实：`exp/agent-team-0.1.5@353ad33` 与本分支共同 head、`git status --short` 干净、`scripts/branch-inventory.sh` 盘点记下未归档 change（apply 前重跑）
- [ ] 0.2 **DSH 一手复核（未做完不许 apply）**：用 `re/verified/dsh` 查 `AgentTeam` 的任务分配是按成员 id 还是按角色；结论只用 `aligned / simplified / deferred`，写进 `docs/verification/agent-team-role-addressing-dsh-review.md`。**本项保持「未复核」，不因本分支的命名裁决而改变**。若判为「DSH 无对应机制 / 属 mini 自有设计」，先补 ADR `docs/adr/0077-*`（当前最大 `0076`，落笔前再扫一次最大号）记「角色标签与「排除发送方」是 mini 设计选择」的代价，再 apply
- [x] 0.3 分叉已裁（人裁 2026-12-23，design §6）：F1 结果词 `TEAM_ROLE_UNKNOWN`、F2 无 preset 缺省 `default` 且 `default` 为保留角色值（preset 重名按装配期拒绝）、F3 读面键 `role_label`（`AgentMember.role` 不动）、F4 发送方不入候选（A1 / A2 各带「唯一 idle 恰是发送方」反例）；F5 沿用既有，不另裁
- [ ] 0.4 UAT 场次骨架**本轮留在** `verification-contract.md` §3（本分支白名单只允许 change 目录与路线文档）；apply 时**迁移**到 `docs/verification/agent-team-role-addressing-uat.md`——`scripts/check-change.sh:24` 在归档前就查这个路径，故归档后 UAT 必须在 `docs/verification/` 下，不能留在 change 目录

## 1. 标签与读面（seam ⑦ 委派 / ④ 日志）

- [ ] 1.1 `ChildEntry.role` + `register_child_started(role=…)` + `SubagentRequest.role` 透传：`team_spawn(role="worker")` 后活条目带标签——`::test_a_spawned_member_carries_the_role_label`
- [ ] 1.2 缺省结算：`role` 省略且有 preset → 标签 = preset id；无 preset → `"default"`——`::test_the_default_role_is_the_preset_then_default`
- [ ] 1.3 不落盘：`session/start.payload` 无角色键、`GET /sessions` 与详情仍是十键、子日志字节与不传 `role` 时相同——`::test_the_role_label_never_reaches_the_log_or_the_view`
- [ ] 1.4 读面：`list_agents` 成员行多 `role_label`；Lead 的 `role_label` 是 `null`；既有 `AgentMember.role`（`lead`/`member`）与既有键集不变——`::test_list_agents_shows_role_labels`

## 2. 参数面（seam ② 工具管线）

- [ ] 2.1 `SendMessageArgs` 二选一：同给 / 都不给 → `TOOL_ARGS_INVALID`，不投递、不写日志；`to="role:worker"` → `TEAM_TARGET_UNKNOWN`——`::test_to_and_role_are_mutually_exclusive`
- [ ] 2.2 三工具不加 `role`：schema 键集快照 + 传 `role` → `TOOL_ARGS_INVALID`——`::test_wait_interrupt_stop_take_no_role`
- [ ] 2.3 描述一致性：三个工具的描述写明「只按名字或会话 id」，`send_message` / `team_spawn` 的描述提到角色（并写一句「`role_label` 就是 `send_message` 的 `role`」）——`::test_tool_descriptions_state_the_addressing_surface`
- [ ] 2.4 `default` 保留值（F2）：`[subagent.presets]` 里有 id 为 `default` 的条目 → 装配失败 `CONFIG_INVALID_VALUE`，不起会话——`tests/test_subagent_presets.py::test_a_preset_named_default_is_rejected_at_assembly`

## 3. 选择与投递（seam ⑦ 委派 / ④ 日志）

- [ ] 3.1 `_pick_by_role`：候选 = 同团队活条目同标签**且不含发送方**；顺序 = 插入序；档一 = 首个 `idle` 且收件箱空——`::test_two_idle_members_take_the_first_in_spawn_order`、`::test_a_sender_is_never_picked_as_the_target`（反例：唯一 `idle` 恰是发送方 → 落档二首个非发送方）
- [ ] 3.2 并发双投：同批两次 `send_message(role=…)` 落两个不同实例、各自深度 1、无重复无丢失；**反例**：发送方自己是唯一 `idle` 时两条都不回发送方——`::test_concurrent_double_send_lands_on_two_distinct_instances`、`::test_concurrent_double_send_never_lands_on_the_sender`
- [ ] 3.3 档二：全 `running` 时落同序首个 live，消息在该实例下一边界成为 `user/message(agent)`——`::test_all_busy_falls_back_to_the_first_live_instance`
- [ ] 3.4 无活实例：`TEAM_ROLE_UNKNOWN`，双方日志 `last_seq` 与字节不变，收件箱不变——`::test_a_role_without_a_live_instance_is_a_result_word`
- [ ] 3.5 投递形状：`OK` + `meta{to_session_id,to_name,role}`；按 `to` 投递的 `meta` 不变；队列满仍是 `TEAM_QUEUE_FULL`——`::test_role_delivery_keeps_the_team_delivery_shape`
- [ ] 3.6 单写者与字节：投递前后双方日志 `sha256` 与 `replay` 逐字节相同；接收方落账后 `seq` 连续——`::test_delivery_writes_nothing_until_the_receiver_turns`、`::test_the_receiver_is_the_only_writer`

## 4. 收尾

- [ ] 4.1 真实端点验收（`docs/verification/agent-team-role-addressing-real-endpoint.md`）：真实 provider 下 Lead 建两个同角色成员，按角色发两条消息分别落两个实例，成员回执回 Lead，两侧 `replay` 相等
- [ ] 4.2 UAT 验收（`docs/verification/agent-team-role-addressing-uat.md`）：独立代理执行、独立代理判决（ADR-0050）；只有 tty / 屏幕观感场次才升级问人
- [ ] 4.3 变异测试一轮（`docs/verification/agent-team-role-addressing-mutation.md`）：design §5 的十个种子逐个改坏（含 ⑨ 发送方不剔除、⑩ `presets.default` 放行）、每个都被至少一条测试杀死，还原前先看 `git status`
- [ ] 4.4 Learning Gate：可复用教训先分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱，可执行项带执行器；没有就写 `NO-PROMOTION`
- [ ] 4.5 归档 sync：把两份 delta（`subagent-delegation`、`assistant-tools`）合进主规格，`openspec validate --all --strict` 重跑并与基线失败集合逐项比对（基线 30 红，不得新增）
