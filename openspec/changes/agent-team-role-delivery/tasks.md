# agent-team-role-delivery：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态**：只落规格（`propose`），未 apply；代码零改动。**实现排期**：`agent-team-role-label` 归档合入之后，最早 2026-12-26 晚开工。

## 0. 开工前置

- [x] 0.1 DSH 一手复核已完成：`docs/verification/agent-team-role-addressing-dsh-review.md`，结论 simplified
- [x] 0.2 分叉已裁：F1（`TEAM_ROLE_UNKNOWN`）、F4（发送方不入候选），人裁 2026-12-23
- [ ] 0.3 前置核实：`agent-team-role-label` 已归档合入；以 apply 时的 `exp/agent-team-0.1.5` tip 为基线，`git status --short` 干净，`scripts/branch-inventory.sh` 记下未归档 change
- [ ] 0.4 在 apply 时的基线上重跑 `openspec validate --all --strict`，记下失败集合（2026-12-25 在 `3673af1` 实测：23 过 / 30 败，共 53 项；失败集合见 `agent-team-role-label/verification-contract.md` §2 末）
- [ ] 0.5 UAT 场次骨架从 `verification-contract.md` §3 迁到 `docs/verification/agent-team-role-delivery-uat.md`——`scripts/check-change.sh` 归档前查的是这个路径

## 1. 参数面（seam ② 工具管线）

- [ ] 1.1 `SendMessageArgs` 二选一：同给 / 都不给 → `TOOL_ARGS_INVALID`，不投递、不写日志；`to="role:worker"` → `TEAM_TARGET_UNKNOWN`；按名字投递的结果与实现前逐字段相同——`::test_to_and_role_are_mutually_exclusive`
- [ ] 1.2 三工具不加 `role`：schema 键集快照 + 传 `role` → `TOOL_ARGS_INVALID`——`::test_wait_interrupt_stop_take_no_role`
- [ ] 1.3 描述一致性：三个工具的描述写明「只按名字或会话 id」，`send_message` 的描述提到角色——`::test_tool_descriptions_state_the_addressing_surface`
- [ ] 1.4 词表：`ToolOutcome` 恰 40 词，必备词含 `TEAM_ROLE_UNKNOWN`——`tests/test_tool_registry.py::test_the_outcome_vocabulary_has_forty_values_and_no_not_implemented`
- [ ] 1.5 非法标签：`send_message(role="Worker!", content=…)` → `TOOL_ARGS_INVALID`，不投递、不写日志——`::test_an_invalid_role_is_the_existing_args_word`

## 2. 选择与投递（seam ⑦ 委派 / ④ 日志）

- [ ] 2.1 `_pick_by_role`：候选 = 同团队活条目同标签**且不含发送方**；顺序 = 插入序；档一 = 首个 `idle` 且收件箱空——`::test_two_idle_members_take_the_first_in_spawn_order`、`::test_a_sender_is_never_picked_as_the_target`
- [ ] 2.2 并发双投：同批两次 `send_message(role=…)` 落两个不同实例、各自深度 1、无重复无丢失；发送方自己是唯一 `idle` 时两条都不回发送方——`::test_concurrent_double_send_lands_on_two_distinct_instances`、`::test_concurrent_double_send_never_lands_on_the_sender`
- [ ] 2.3 档二：全 `running` 时落同序首个 live，消息在该实例下一边界成为 `user/message(agent)`——`::test_all_busy_falls_back_to_the_first_live_instance`
- [ ] 2.4 无活实例：`TEAM_ROLE_UNKNOWN`，双方日志 `last_seq` 与字节不变，收件箱不变——`::test_a_role_without_a_live_instance_is_a_result_word`
- [ ] 2.5 缺省标签可寻址：不传 `role` 建的成员，按其生效 preset id 寻址命中——`::test_a_default_role_label_is_addressable`
- [ ] 2.6 投递形状：`OK` + `meta{to_session_id,to_name,role}`；按 `to` 投递的 `meta` 不变；队列满仍是 `TEAM_QUEUE_FULL`——`::test_role_delivery_keeps_the_team_delivery_shape`
- [ ] 2.7 单写者与字节：投递前后双方日志 `sha256` 与 `replay` 逐字节相同；接收方落账后 `seq` 连续——`::test_delivery_writes_nothing_until_the_receiver_turns`、`::test_the_receiver_is_the_only_writer`
- [ ] 2.8 新词可达：`tests/test_vocabulary_reachability.py::test_every_tool_outcome_is_reachable` 里补一次产出 `TEAM_ROLE_UNKNOWN` 的调用，断言仍全等——改坏验证：删掉这次调用，该测试必须变红

## 3. 收尾

- [ ] 3.1 真实端点验收（`docs/verification/agent-team-role-delivery-real-endpoint.md`）：真实 provider 下 Lead 建两个同角色成员，按角色发两条消息分别落两个实例，成员回执回 Lead，两侧 `replay` 相等
- [ ] 3.2 UAT 验收（`docs/verification/agent-team-role-delivery-uat.md`）：独立代理执行、独立代理判决（ADR-0050）
- [ ] 3.3 变异测试一轮（`docs/verification/agent-team-role-delivery-mutation.md`）：design §5 的十个种子逐个改坏，每个都被至少一条测试杀死；还原前先看 `git status`
- [ ] 3.4 Learning Gate：可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱；没有就写 `NO-PROMOTION`
- [ ] 3.5 归档 sync：把两份 delta（`subagent-delegation`、`assistant-tools`）合进主规格，`openspec validate --all --strict` 重跑并与 0.4 记下的失败集合逐项比对，不得新增
