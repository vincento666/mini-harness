# agent-team-role-addressing（角色寻址 1a）：proposal

> 基线 `exp/agent-team-0.1.5@353ad33`。**本轮只出规格与路线，代码零改动**；apply 另立分支。可执行判据与 UAT 场次骨架见 `verification-contract.md`。

## 术语

- **角色标签**：成员身上的一个短标识（如 `worker`），只表示「这几位干同一类活」，不是 preset、不是模型、不是权限档。
- **实例**：roster 里的一条活成员（`HostState.children` 的活条目），用 `session_id` 标识。
- **角色寻址**：只给角色不给实例，由宿主按固定规则挑一个实例投递。

## Why

1. **队友之间只能按名字或 id 寻址**（`session/host.py:430-448`）：Lead 必须先记住「谁叫什么」，成员想找「另一个做同一类活的工位」也只能记住别人名字。弱模型在这种「记名字」的任务上会编造名字，得到 `TEAM_TARGET_UNKNOWN`，然后把失败当成工具坏掉。
2. **roster 投影里没有职责这一层**：`AgentMember` 只有 `role=lead|member`（结构身份，`tools/team_messaging.py:79-99`）与 `preset`（工具面，ADR-0037）。拿 preset 当职责会把「装配」与「分工」混成一件事。
3. **只能在进程内做标签**：把角色写进 `session/start`、新事件或索引，就是动 `protocol` 1 与 ADR-0060/0071；本阶段的目标是零协议变更。

## What Changes（三件机制）

1. **`team_spawn` 增可选 `role`**：形状同成员名（`^[a-z][a-z0-9_-]{0,31}$`）；缺省取本次生效的 preset id，无 preset 时缺省 `default`（**已裁 F2**：`default` 是保留角色值，preset 不得与其重名，重名按装配期拒绝——`config/assembly.py` 的 `CONFIG_INVALID_VALUE`）。标签只活在进程内活条目上：不落盘、不进 `session/start`、不进 `GET /sessions`（十键不动）、`list_agents` 的成员行加一个加法键 `role_label`（既有 `AgentMember.role` 的 `lead`/`member` 不动，**已裁 F3**）。角色可重复，`name` 的唯一性规则一字不改。
2. **`send_message` 增独立 `role` 字段**：与 `to` 二选一；同给或都不给是 `TOOL_ARGS_INVALID`（既有词）。**不引入** `to="role:worker"` 这类魔法串——`to` 仍按名字 / session id 解析，解析不到仍是 `TEAM_TARGET_UNKNOWN`。
3. **选择规则钉死**（唯一实现点，宿主拥有）：
   - 候选集 = 发送方**同一团队**内、活条目、角色标签等于该值的成员，并**排除发送方自己**（`from_session_id` 不入候选，**已裁 F4**）；Lead 没有角色，永不入选。
   - 顺序 = 活登记表的插入序（= spawn 成功顺序），与状态、轮询先后无关。
   - 第一档：序里第一个「`status == idle` **且 Inbox 为空**」的实例。
   - 第二档（第一档无候选）：同序第一个 live 实例（`running`，或 `idle` 但收件箱已有未取件消息），消息按既有语义排队到它的轮边界。
   - 无候选（含「剔除发送方后为空」）：返回**唯一新增的 1 个结果词** `TEAM_ROLE_UNKNOWN`（**已裁 F1**），不写任何日志。
   - 命中实例后沿用 `TeamDelivery` 既有形状：`OK` + `meta`（`to_session_id` / `to_name` / `role`）。

## 明确不做

- **不扩 `interrupt_agent` / `team_stop` / `wait_agent`**：三者仍只按名字或 session id，schema 无 `role`，工具描述与规格里同句写死（弱模型靠契约一致，不靠提示词）。
- 不做 role → preset 映射、不按角色选模型、不做模型分级（BL-10）。
- 不加 durable 角色事实、不改 `protocol`（保持 `1`）、不加事件类型、不改 `GET /sessions` 十键与索引。
- 不改 name 语义与唯一性（`TEAM_NAME_TAKEN` 不变）、不改单写者纪律（消息仍只由接收方在自己的轮边界落账，ADR-0072）。
- **不塞进阶段一**：C-11 壳面板归 `shell-agent-team-mvp`；SSE 预算归 UI 相位；团队预算归 BL-02；快照 `status` 写死 `running` 归独立小 change（见 `docs/agent-team/01-roadmap.md` 阶段一）。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| C-06 roster / C-10 `team_spawn` / C-07 消息 | 已在 `353ad33` | 角色选择消费 `roster_of` 与活条目，不另存名册 |
| ADR-0071（进程内活登记、无 durable catalog）、ADR-0072（载体与轮边界） | accepted | 本 change 不改写它们；它们的 supersede 是**阶段二**（protocol 2）的事 |
| DSH 的角色寻址是否有对应机制 | **未复核**（`re/verified/dsh` 不在本沙箱），留作 apply 前置 | apply 前补一次一手复核（tasks 0.2）；若判为「无对应机制 / 属 mini 自有设计」，按 mini 设计选择补一份 ADR 记代价：`docs/adr/` 扫最大号 +1，当前最大 `0076`，故下一号为 **`0077`**（落笔前再扫一次） |

## 改动白名单（唯一写者）

本分支只写两个路径：`openspec/changes/agent-team-role-addressing/**` 与 `docs/agent-team/01-roadmap.md`。

apply 阶段的落地面（另立分支）：`tools/team_messaging.py`（`TeamSpawnArgs` / `SendMessageArgs` / 两处描述）、`session/host.py`（`ChildEntry.role`、登记透传、按角色选择、剔除发送方）、`components.py`（`SubagentRequest.role`）、`config/assembly.py`（`default` 保留值：preset id 校验）、`tools/registry.py`（`TEAM_ROLE_UNKNOWN`）、新增 `tests/test_team_role_addressing.py` 与 `tests/test_subagent_presets.py` 的一条判据。**白名单外不写**；`loop/turn_loop.py` 与 `dispatch.py` 预期不动，若实现发现必须动，停下来上报。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | 两个 `worker` 都 `idle` 且收件箱空时，`send_message(role="worker")` 落 `to_session_id` = 先 spawn 的那个；两个收件箱深度分别是 1 与 0。**反例**：唯一 `idle` 的那个 `worker` 恰是发送方时，消息落同序下一个 live 实例，发送方收件箱为 0 | `pytest tests/test_team_role_addressing.py -k "two_idle_members_take_the_first or sender_is_never_picked"` |
| A2 | 同批两次 `send_message(role="worker")`：两条消息落在**两个不同**实例，各自深度 1，没有一条收两条。**反例**：发送方自己是唯一 `idle` 时，两条都不回发送方（都按档二排到同序首个 live），无丢失 | 同上 `-k concurrent_double_send` |
| A3 | 两个 `worker` 都 `running`：消息落同序第一个，`OK`，且它本轮收尾后在自己的轮边界看到该消息 | 同上 `-k all_busy` |
| A4 | 没有任何 `role="ghost"` 的活实例：结果词恰为 `TEAM_ROLE_UNKNOWN`，收发双方日志 `last_seq` 与字节不变 | 同上 `-k without_a_live_instance` |
| A5 | `to` 与 `role` 同给 / 都不给 → `TOOL_ARGS_INVALID`，不投递、不写日志；`to="role:worker"` → `TEAM_TARGET_UNKNOWN` | 同上 `-k mutually_exclusive` |
| A6 | 冻结面：`interrupt_agent` / `team_stop` / `wait_agent` 的 schema 键集不含 `role`（传 `role` → `TOOL_ARGS_INVALID`）；`protocol == 1`；事件词表与 `GET /sessions` 十键不变；`session/start` 无角色字段 | `pytest tests/test_event_vocabulary.py tests/test_cli_host_protocol_surface.py tests/test_team_role_addressing.py -k "take_no_role or never_reaches"` |
| A7 | 投递前后双方日志的 `sha256` 与 `replay` 输出逐字节相同；接收方在轮边界落账后 `seq` 连续、发送方日志只有自己的 `tool/call` + `tool/result` | 同上 `-k "writes_nothing or only_writer"` |
| A8 | `team_spawn(name="scout", task=…, preset="explorer")` 不传 `role` → `list_agents` 里该成员 `role_label == "explorer"`，`send_message(role="explorer")` 命中它 | 同上 `-k default_role_is_the_preset` |

## 回滚

`git revert` 整支 change：`role` 参数与 `role_label` 键消失，`send_message` 回到只有 `to`，`TEAM_ROLE_UNKNOWN` 从 `ToolOutcome` 词表移除。没有 durable 格式变更、没有迁移；回滚后已发出过的角色消息本来就不在日志里（只在收件箱/接收方轮边界落成普通 `user/message(agent)`），因此无历史解释漂移。

## 可逆性

**代码与语义都可逆**：角色标签从不落盘，回滚后没有任何历史记录需要重新解释。代价是回滚后「同一批工位」的分工信息完全消失，Lead 必须回到按名字寻址。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| 现在只能按名字 / session id 寻址（`session/host.py:430-448`） | measured（读码，基线 `353ad33`） |
| roster 顺序 = `HostState.children` 插入序（`session/host.py:383-401`） | measured（读码） |
| `AgentMember.payload()` 现为六键、`role` 取 `lead`/`member`（`tools/team_messaging.py:91-99`） | measured（读码） |
| 收件箱深度上限 64、`deliver` 的 `meta` 现为 `None`（`host.py:469-490`、`:1198-1208`） | measured（读码） |
| 两个 idle 成员时「先 spawn 者优先」 | inferred（由 A1 钉住；顺序依赖插入序这一条是 measured） |
| 并发双投能稳定分开落两个实例 | inferred（由 A2 钉住） |
| 无活实例的结果词形（`TEAM_ROLE_UNKNOWN`） | judged（**已裁 F1**，人裁 2026-12-23，design §6） |
| 无 preset 时缺省 `default`、且 `default` 为保留角色值 | judged（**已裁 F2**，人裁 2026-12-23，design §6） |
| `role_label` 这个键名、`AgentMember.role` 不动 | judged（**已裁 F3**，人裁 2026-12-23，design §6） |
| 发送方不入候选 | judged（**已裁 F4**，人裁 2026-12-23，design §6；A1 / A2 各带一条反例） |
| `[subagent.presets]` 里出现 `default` 会被装配期拒绝 | inferred（由 `config/assembly.py:119-121` 的现有校验路径推出；A12 钉住） |

## DSH 对齐

一手资料（`re/verified/dsh`）不在本沙箱，本轮**不做新的 DSH 复核**，只引用本仓已复核的结论：

- **aligned（沿用已复核）**：DSH 的成员名册由 subagent 目录派生、没有独立名册，`maxMembers` 已移除（`docs/verification/agent-team-dsh-parity-review.md` §3，一手 `fcc0ad46`）。因此 mini 把角色标签放在活条目上、不另存名册，方向一致。
- **未复核**：DSH 是否有「按角色寻址」的等价机制（`AgentTeam` 的任务分配是否按角色而非成员 id）。本 change 不把它写成 aligned；apply 前置项见 tasks 0.2。
