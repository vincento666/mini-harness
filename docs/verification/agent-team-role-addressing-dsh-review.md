# agent-team-role-addressing：DSH 一手复核（角色寻址 1a）

**日期**：2026-12-25。**性质**：只读复核，无 `src/**` 改动。**覆盖**：`agent-team-role-label` 与 `agent-team-role-delivery` 两个 change（1a 的全部范围）。

## 1. 一手来源

- 上游：`deepseek-ai/deepseek-harness`，commit **`e018ed8b99eca2bef24dcd5299146e4e9ab002c4`**（2026-12-23，`main` 克隆时的 HEAD）。
- 取得方式：`git clone --depth 1 --filter=blob:none --sparse` 后 `git sparse-checkout set packages/team packages/subagent`，直接读 `src` 源码。
- 与既有复核的差别：本仓此前的复核钉的是 `fcc0ad46`。本次没有回看 `fcc0ad46`，结论只对 `e018ed8` 成立。
- 路径简写：`U` = `https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4`。

## 2. 结论

**总体：simplified。** DSH 没有「按角色寻址」的机制：任务归属与消息目标都是具体的 `SessionId`，由 `lead`、完整名字路径或 `SessionId` 解析得到。mini 的角色标签、按角色挑选、排除发送方都是自有设计，按仓库规矩用一份 ADR 记代价（编号在 apply 时按规则取，见 `agent-team-role-label` 的 proposal）。

## 3. 逐条对照

| # | 核对项 | DSH 的做法（一手） | mini 1a 的做法 | 结论 |
| --- | --- | --- | --- | --- |
| 1 | 任务分给谁 | `resolveAssignee(root, target: SessionId)`：`target === root.id` 即 Lead，否则在 `listDescendants(root.id)` 里找 `entry.id === target` 的 `continuable` 后代，找不到抛 `TEAM_MEMBER_NOT_FOUND`（`U/packages/team/agent-team/src/task-board.ts#L236-L242`）。任务快照记 `ownerId: SessionId` 与不可变的 `ownerName`（`U/packages/team/agent-team/src/types.ts#L70-L72`）。 | 由宿主按「同标签 + 剔除发送方 + 插入序 + 空闲优先」挑一个实例。 | **simplified**。DSH 是「点名」，mini 多了一层「按职责挑人」；DSH 没有等价物。 |
| 2 | 名字怎么解析成 id | `resolveName(caller, name)`：`name === 'lead'` 返回根；否则按路径 `resolveAgentPath`；路径里带 `/` 且解析不到抛 `AGENT_NAME_NOT_FOUND`；不带 `/` 的当作 `SessionId`（`U/packages/subagent/subagent/src/index.ts#L320-L333`）。团队工具的 `owner` 都先过它（`U/packages/team/tool-agent-team/src/index.ts#L191`、`#L253`）。 | `send_message` 的 `to` 仍按名字或 `session_id` 解析；`role` 是独立字段，不解析魔法串。 | **aligned**。`to` 的解析口径与 DSH 的「名字或 id」一致；`role` 是新增的独立轴。 |
| 3 | 有没有「角色」这个概念 | `packages/team/*/src` 与 `packages/subagent/*/src` 的源码里没有 `role` 这个概念。最接近的是子会话目录条目上的 `label`（创建时冻结、按 mode 区分的标签）与 `name`（`U/packages/subagent/subagent/src/catalog.ts#L146-L162`）。 | 活条目上新增 `role`，可重复，不是身份。 | **simplified**。DSH 的 `label` 是创建描述，不做寻址；mini 的 `role` 专用于寻址。 |
| 4 | 成员名的唯一性 | `isAgentName` 拒绝保留名 `lead`，名字在兄弟之间唯一（`SiblingNameReservations`，`U/packages/subagent/subagent/src/names.ts#L13-L25`、`#L60-L67`）。 | `name` 唯一性与 `TEAM_NAME_TAKEN` 一字不改；`role` 可重复。 | **aligned**。名字唯一这条与 DSH 一致。 |
| 5 | 保留值 | 保留名 `lead` 在名字的定义层被拒（同上）。 | `default` 是保留角色值：preset 表里 id 为 `default` 的条目在装配期被共用校验器 `_preset_entries` 拒绝。 | **aligned**。同一种手法：保留值在定义层拒绝，不留给工具期。 |
| 6 | 成员目录是否 durable | 子会话目录是 durable 的：目录事件带版本号，v3 起带 `name`（`U/packages/subagent/subagent/src/catalog.ts#L22-L45`）。 | 标签只活在进程内活条目上，重启即消失（ADR-0071）。 | **simplified**。代价已由 ADR-0071 记录，本次不新增；durable 化排在路线阶段二。 |
| 7 | 消息怎么记 | 历史邮箱记录 `TeamMessageSnapshot`：`senderId`、`senderName`、`targetId`，都是 `SessionId`（`U/packages/team/agent-team/src/types.ts#L111-L118`）。 | 消息只在进程内收件箱里，由接收方在自己的轮边界写成 `user/message`（ADR-0072）。 | **aligned**（沿用 ADR-0072 已有的结论，本次不重新裁决）。 |
| 8 | 发送方会不会被选中 | DSH 显式点名，不存在「挑选」，也没有排除发送方的规则。 | 候选集先剔除发送方，两档都在剔除后判定。 | **simplified**。mini 自有设计，ADR 要写明代价。 |
| 9 | 工具面 | 团队工具是 `team_task_create` / `team_task_list` / `team_task_get` / `team_task_update` 四个（`U/packages/team/tool-agent-team/src/index.ts#L84`）。 | 只给 `send_message` 与 `team_spawn` 加角色；`wait_agent` / `interrupt_agent` / `team_stop` 不加。 | 无对应项，不构成对齐或偏差。 |

## 4. 要落的 ADR

`agent-team-role-label` 的 apply 前立一份 ADR，正文覆盖三点代价：① 角色标签只在进程内，重启后按角色寻址一律 `TEAM_ROLE_UNKNOWN`；② 按角色挑选只看顺序与空闲，不做能力或负载判断；③ 发送方不入候选，团队里只有它一个带该标签时无法给自己派活。三条判据（难回退 / 无上下文会困惑 / 真实取舍）都成立。

编号按规则取，不在契约里写死：apply 时扫 `exp/agent-team-0.1.5` 上 `docs/adr/` 的最大号加一，并避开未合并分支上已占用的号。截至 2026-12-25：exp tip 最大号是 `0077`；`0078` 被 #206 与 #201 两份不同的 ADR 同时占用；`0079` 空闲。

## 5. 未核对

- `fcc0ad46` 与 `e018ed8` 之间上游在团队寻址上有没有改动，本次没有比对。
- 上游的测试与文档没有读，只读了源码。
