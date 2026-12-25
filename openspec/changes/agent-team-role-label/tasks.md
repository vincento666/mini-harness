# agent-team-role-label：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态**：只落规格（`propose`），未 apply；代码零改动。**实现排期**：最早 2026-12-26 晚开工。

## 0. 开工前置

- [x] 0.1 DSH 一手复核已完成：`docs/verification/agent-team-role-addressing-dsh-review.md`（上游 `e018ed8`），结论 simplified
- [x] 0.2 分叉已裁：F2（`default` 缺省与保留值，2026-12-23）、F3（`role_label`，2026-12-23）、`default` 检查落共用校验器与角色经 settings 传递（2026-12-25）
- [ ] 0.3 基线核实：以 apply 时的 `exp/agent-team-0.1.5` tip 为基线，`git status --short` 干净，`scripts/branch-inventory.sh` 记下未归档 change；读 `docs/CURRENT.md` 的「现在」与 `docs/lessons.md` 的 Active
- [ ] 0.4 立 ADR（apply 前置）：扫 exp tip 上 `docs/adr/` 最大号加一，避开未合并分支已占用的号（见 proposal「ADR 编号」）；记 design §8 的三条代价
- [ ] 0.5 在 apply 时的基线上重跑 `openspec validate --all --strict`，记下失败集合（2026-12-25 在 `3673af1` 实测：23 过 / 30 败，共 53 项，失败集合见 `verification-contract.md` §2 末）

## 1. 标签与读面（seam ⑦ 委派）

- [ ] 1.1 `SubagentRequest.role` → `team_member_role` → `register_child_started(role=…)` → `ChildEntry.role`：`team_spawn(role="worker")` 后活条目带标签——`::test_a_spawned_member_carries_the_role_label`
- [ ] 1.2 缺省结算：`role` 省略且有生效 preset → 标签 = 该 preset id；无 preset → `"default"`——`::test_the_default_role_is_the_preset_then_default`
- [ ] 1.3 不落盘：`session/start.payload` 无角色键、`GET /sessions` 与详情仍是十键、子日志字节与不传 `role` 时相同——`::test_the_role_label_never_reaches_the_log_or_the_view`
- [ ] 1.4 读面：`list_agents` 成员行多 `role_label`；Lead 的 `role_label` 是 `null`；既有 `AgentMember.role` 与既有键集不变——`::test_list_agents_shows_role_labels`
- [ ] 1.5 角色可重复、名字不可：两个成员同 `role="worker"` 都成功，重名仍是 `TEAM_NAME_TAKEN`——`::test_roles_may_repeat_while_names_may_not`

## 2. 参数面与保留值（seam ② 工具管线 / 装配）

- [ ] 2.1 非法标签：`team_spawn(role="Worker!")` → `TOOL_ARGS_INVALID`，不创建子会话、不写日志——`::test_an_invalid_role_is_the_existing_args_word`
- [ ] 2.2 `default` 保留值，成员表：`[team.presets]` 里有 id 为 `default` 的条目 → 装配失败 `CONFIG_INVALID_VALUE`——`tests/test_team_presets.py::test_a_team_preset_named_default_is_rejected_at_assembly`
- [ ] 2.3 `default` 保留值，普通 subagent 表：`[subagent.presets]` 里有 id 为 `default` 的条目 → 装配失败 `CONFIG_INVALID_VALUE`——`tests/test_subagent_presets.py::test_a_preset_named_default_is_rejected_at_assembly`
- [ ] 2.4 `default` 保留值，热重载：候选表里新增 `default` → 候选被拒、旧表保留、记 rejected——`tests/test_team_preset_catalog.py::test_a_reload_candidate_with_default_is_rejected_and_keeps_the_old_table`
- [ ] 2.5 描述一致性：`team_spawn` 的描述提到角色，并写一句「`role_label` 就是成员的角色标签」——`::test_team_spawn_description_mentions_the_role_label`

## 3. 收尾

- [ ] 3.1 真实端点验收（`docs/verification/agent-team-role-label-real-endpoint.md`）：真实 provider 下 Lead 建两个成员（一个传 `role`、一个不传），`list_agents` 的 `role_label` 分别是传入值与生效的 preset id
- [ ] 3.2 UAT 验收（`docs/verification/agent-team-role-label-uat.md`）：独立代理执行、独立代理判决；场次骨架在 `verification-contract.md` §3，apply 时迁过去
- [ ] 3.3 变异测试一轮（`docs/verification/agent-team-role-label-mutation.md`）：design §5 的九个种子逐个改坏，每个都被至少一条测试杀死；还原前先看 `git status`
- [ ] 3.4 Learning Gate：可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱；没有就写 `NO-PROMOTION`
- [ ] 3.5 归档 sync：把 `subagent-delegation` 的 delta 合进主规格，`openspec validate --all --strict` 重跑并与 0.5 记下的失败集合逐项比对，不得新增
