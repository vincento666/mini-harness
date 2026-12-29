# agent-team-role-delivery（角色寻址 1a · 第二件）：proposal

> 基线：apply 时的 `exp/agent-team-0.1.5` tip，且 `agent-team-role-label` 已归档合入。本 change 依赖它提供的角色标签。可执行判据与 UAT 场次骨架见 `verification-contract.md`。

## 术语

沿用 `agent-team-role-label` 的 proposal：角色标签、实例、角色寻址。

## Why

1. **队友之间只能按名字或 id 寻址**（`session/host.py:430-448`）：Lead 必须先记住「谁叫什么」，成员想找「另一个做同一类活的工位」也只能记住别人名字。弱模型在这种「记名字」的任务上会编造名字，得到 `TEAM_TARGET_UNKNOWN`，然后把失败当成工具坏掉。
2. **只有标签不够**：`agent-team-role-label` 让成员带上了职责，但要真正「按职责把消息交给一个活实例」，还需要 `send_message` 的 `role` 字段与一条选择规则。
3. **不改协议**：角色寻址只影响「选谁」，不影响「怎么写」。消息仍由接收方在自己的轮边界落账（ADR-0072）。

## What Changes（三件机制）

1. **`send_message` 增独立 `role` 字段**：与 `to` 二选一；同给或都不给是 `TOOL_ARGS_INVALID`（既有词）。**不引入** `to="role:worker"` 这类魔法串——`to` 仍按名字 / session id 解析，解析不到仍是 `TEAM_TARGET_UNKNOWN`。
2. **选择规则钉死**（唯一实现点，宿主拥有）：
   - 候选集 = 发送方**同一团队**内、活条目、角色标签等于该值的成员，并**排除发送方自己**（已裁 F4）；Lead 没有角色，永不入选。
   - 顺序 = 活登记表的插入序（= spawn 成功顺序），与状态、轮询先后无关。
   - 第一档：序里第一个「`status == idle` **且 Inbox 为空**」的实例。
   - 第二档（第一档无候选）：同序第一个 live 实例（`running`，或 `idle` 但收件箱已有未取件消息），消息按既有语义排队到它的轮边界。
   - 无候选（含「剔除发送方后为空」）：返回**唯一新增的 1 个结果词** `TEAM_ROLE_UNKNOWN`（已裁 F1），不写任何日志。
   - 命中实例后沿用 `TeamDelivery` 既有形状：`OK` + `meta`（`to_session_id` / `to_name` / `role`）。
3. **词表与可达性**：`ToolOutcome` 从 39 词变 40 词。`tests/test_tool_registry.py` 的词数断言与必备词集合、`tests/test_vocabulary_reachability.py` 的「每个结果词都被产出」判据随之更新。

## 明确不做

- **不扩 `interrupt_agent` / `team_stop` / `wait_agent`**：三者仍只按名字或 session id，schema 无 `role`，工具描述与规格里同句写死。
- 不做 role → preset 映射、不按角色选模型、不做模型分级（BL-10）。
- 不加 durable 角色事实、不改 `protocol`（保持 `1`）、不加事件类型、不改 `GET /sessions` 十键与索引。
- 不改 name 语义与唯一性（`TEAM_NAME_TAKEN` 不变）、不改单写者纪律（ADR-0072）。
- 不改角色标签本身（属于 `agent-team-role-label`）。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| `agent-team-role-label`（`ChildEntry.role`、`MemberView.role`） | **未合入** | **硬前置**：它归档合入后本 change 才能 apply |
| C-06 roster / C-07 消息 | 已在 exp | 选择消费 `roster_of` 与活条目，不另存名册 |
| ADR-0071、ADR-0072 | accepted | 本 change 不改写它们 |
| DSH 一手复核 | 已完成（`docs/verification/agent-team-role-addressing-dsh-review.md`） | 结论 simplified：「排除发送方」与「按角色挑选」是 mini 自有设计，代价记在 `agent-team-role-label` 的 ADR 里，本 change 不另立 |

## 改动白名单（唯一写者）

apply 阶段的落地面：

- `src/mini_harness/tools/team_messaging.py`（`SendMessageArgs`、`TeamChannel.deliver_to_role`、六个工具的描述）
- `src/mini_harness/session/host.py`（`_pick_by_role`、`HostTeamChannel.deliver_to_role`）
- `src/mini_harness/tools/registry.py`（`ToolOutcome` 加 `TEAM_ROLE_UNKNOWN`）
- 测试：新增 `tests/test_team_role_delivery.py`；`tests/test_tool_registry.py`（词数与必备词）；`tests/test_vocabulary_reachability.py`（新词可达）

**白名单外不写**。`loop/turn_loop.py`、`tools/dispatch.py`、`cli/host.py`、`session/delegation.py`、`config/assembly.py` 预期不动，若实现发现必须动，停下来上报。

## 可执行验收

见 `verification-contract.md` §2（D1–D12）。

## 回滚

`git revert` 整支 change：`role` 字段与 `deliver_to_role` 消失，`send_message` 回到只有 `to`（必填），`TEAM_ROLE_UNKNOWN` 从 `ToolOutcome` 词表移除，词数回到 39。没有 durable 格式变更、没有迁移；已发出过的角色消息在日志里本来就是普通 `user/message(agent)`，回滚后无历史解释漂移。

## 可逆性

**代码与语义都可逆**。代价是回滚后 Lead 与成员只能回到按名字寻址。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| 现在只能按名字 / session id 寻址（`session/host.py:430-448`） | measured（读码，exp tip `3673af1`） |
| roster 顺序 = `HostState.children` 插入序（`session/host.py:383-401`） | measured（读码） |
| `ToolOutcome` 现为 39 词；`tests/test_tool_registry.py:115-118` 断言 `len == 39`；`tests/test_vocabulary_reachability.py:242` 断言观察到的结果词等于全词表 | measured（读码） |
| `TEAM_TARGET_UNKNOWN`、`TEAM_QUEUE_FULL`、`TOOL_ARGS_INVALID`、`TOOL_IO_FAILED` 都已是既有词（`tools/registry.py`） | measured（读码） |
| 两个 idle 成员时「先 spawn 者优先」 | inferred（由 D1 钉住） |
| 并发双投能稳定分开落两个实例 | inferred（由 D2 钉住） |
| 无活实例的结果词形（`TEAM_ROLE_UNKNOWN`） | judged（已裁 F1，人裁 2026-12-23） |
| 发送方不入候选 | judged（已裁 F4，人裁 2026-12-23） |
| 本 change 的 apply 改动不超过 400 行 | inferred（估算：源码约 110 行、测试约 230 行） |

## DSH 对齐

一手复核见 `docs/verification/agent-team-role-addressing-dsh-review.md`（上游 `e018ed8`）。

- **aligned**：`to` 的解析口径（名字或 id）与 DSH 的 `resolveName` 一致；消息由接收方落账沿用 ADR-0072 已有的结论。
- **simplified**：DSH 的任务归属与消息目标都是具体的 `SessionId`，没有「按角色挑一个实例」的机制，也没有排除发送方的规则。这两点是 mini 自有设计，代价记在 `agent-team-role-label` 的 ADR 里。
