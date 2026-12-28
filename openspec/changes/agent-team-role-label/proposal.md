# agent-team-role-label（角色寻址 1a · 第一件）：proposal

> 基线：apply 时的 `exp/agent-team-0.1.5` tip（2026-12-25 契约复核时为 `3673af1`）。本 change 只做「标签与读面」；按角色投递在 `agent-team-role-delivery`，依赖本 change 归档合入。两件都不改 `protocol`、不写 durable 事实。可执行判据与 UAT 场次骨架见 `verification-contract.md`。

## 术语

- **角色标签**：成员身上的一个短标识（如 `worker`），只表示「这几位干同一类活」，不是 preset、不是模型、不是权限档。
- **实例**：roster 里的一条活成员（`HostState.children` 的活条目），用 `session_id` 标识。
- **角色寻址**：只给角色不给实例，由宿主按固定规则挑一个实例投递（在 `agent-team-role-delivery` 实现）。

## Why

1. **roster 投影里没有职责这一层**：`AgentMember` 只有 `role=lead|member`（结构身份，`tools/team_messaging.py:80-99`）与 `preset`（工具面，ADR-0037）。拿 preset 当职责会把「装配」与「分工」混成一件事。
2. **只能在进程内做标签**：把角色写进 `session/start`、新事件或索引，就是动 `protocol` 1 与 ADR-0060/0071；本阶段的目标是零协议变更。
3. **拆成两件**：标签是投递的前置，两件合在一起改动行数超过单 PR 上限。本 change 单独可验收、可回滚。

## What Changes（三件机制）

1. **`team_spawn` 增可选 `role`**：形状同成员名（`^[a-z][a-z0-9_-]{0,31}$`）；缺省取本次生效的 preset id，无 preset 时缺省 `default`。标签只活在进程内活条目上：不落盘、不进 `session/start`、不进 `GET /sessions`（十键不动）。角色可重复，`name` 的唯一性规则一字不改。
2. **`list_agents` 的成员行加一个加法键 `role_label`**：既有 `AgentMember.role` 的 `lead` / `member` 不动（已裁 F3）。
3. **`default` 是保留角色值**（已裁 F2）：preset 不得与其重名，重名按装配期拒绝（`CONFIG_INVALID_VALUE`）。检查落在两张 preset 表共用的校验器 `_preset_entries` 上，不另起一套。

## 明确不做

- **不做按角色投递**：`send_message` 的 `role` 字段、选择规则、`TEAM_ROLE_UNKNOWN` 都在 `agent-team-role-delivery`。本 change 不新增任何结果词，`ToolOutcome` 仍是 39 词。
- 不扩 `interrupt_agent` / `team_stop` / `wait_agent`。
- 不做 role → preset 映射、不按角色选模型、不做模型分级（BL-10）。
- 不加 durable 角色事实、不改 `protocol`（保持 `1`）、不加事件类型、不改 `GET /sessions` 十键与索引。
- 不改 name 语义与唯一性（`TEAM_NAME_TAKEN` 不变）。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| C-06 roster / C-10 `team_spawn` / C-07 消息 | 已在 exp | 本 change 只读 `roster_of` 与活条目 |
| ADR-0071（进程内活登记、无 durable catalog）、ADR-0072（载体与轮边界） | accepted | 本 change 不改写它们 |
| DSH 一手复核 | **已完成**（`docs/verification/agent-team-role-addressing-dsh-review.md`，上游 `e018ed8`） | 结论 **simplified**：DSH 没有按角色寻址，角色标签是 mini 自有设计。apply 前立 ADR 记代价（tasks 0.2） |
| `agent-team-role-delivery` | 被本 change 阻塞 | 本 change 归档合入后才能 apply |

## ADR 编号

契约里不写死编号。apply 时扫 `exp/agent-team-0.1.5` 上 `docs/adr/` 的现有最大号加一，并避开未合并分支上已占用的号。截至 2026-12-25 的远端状态：

- exp tip 最大号是 `0077`（`0075` 空缺，不回填）。
- `0078` 被 #206（N2，`0078-windows-coverage-gap-…`）与 #201（D1，`0078-preset-double-read-migration-window`）同时占用，两者都未合入 exp。
- `0079` 空闲。

**重新编排**：#206 保留 `0078`；#201 的 `0078` 需要改号，由 #201 的作者在它合入前改成当时的下一个空号，本 change 不动 #206 与 #201。本 change 的 ADR 若在两者合入前 apply，取 `0079`；否则按规则现扫。

## 改动白名单（唯一写者）

apply 阶段的落地面：

- `src/mini_harness/loop/settings.py`（新增进程内字段 `team_member_role`）
- `src/mini_harness/tools/subagent.py`（`_child_settings` 里赋值）
- `src/mini_harness/tools/team_messaging.py`（`TeamSpawnArgs.role`、`AgentMember.role_label`、描述）
- `src/mini_harness/components.py`（`SubagentRequest.role`）
- `src/mini_harness/session/host.py`（`ChildEntry.role`、`MemberView.role`、`register_child_started(role=…)`、`list_agents` 的 `role_label`）
- `src/mini_harness/config/assembly.py`（共用校验器 `_preset_entries` 里的 `default` 保留值）
- `docs/adr/`（新增一份 ADR）
- 测试：新增 `tests/test_team_role_label.py`；`tests/test_subagent_presets.py`、`tests/test_team_presets.py`、`tests/test_team_preset_catalog.py` 各加一条判据

**白名单外不写**。`loop/turn_loop.py`、`tools/dispatch.py`、`cli/host.py`、`session/delegation.py`、`tools/registry.py` 预期不动，若实现发现必须动，停下来上报。

## 可执行验收

见 `verification-contract.md` §2（L1–L10）。

## 回滚

`git revert` 整支 change：`role` 参数与 `role_label` 键消失，`default` 保留值校验消失，preset 重新可以叫 `default`。没有 durable 格式变更、没有迁移。

## 可逆性

代码与语义都可逆：角色标签从不落盘，回滚后没有任何历史记录需要重新解释。代价是回滚后「同一批工位」的分工信息完全消失。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| roster 顺序 = `HostState.children` 插入序（`session/host.py:383-401`） | measured（读码，exp tip `3673af1`） |
| `AgentMember.payload()` 现为六键、`role` 取 `lead` / `member`（`tools/team_messaging.py:80-99`） | measured（读码） |
| 成员身份经子会话 settings 到达宿主：`team_member_name`（`loop/settings.py:162`）在 `tools/subagent.py` 的 `_child_settings` 里赋值，宿主在 `on_child_started` 里读取（`session/host.py:1323-1342`）；`on_child_started` 是四参回调（`session/delegation.py:128`） | measured（读码） |
| `_preset_entries` 是 `[subagent.presets]` 与 `[team.presets]` 的共用校验器（`config/assembly.py:100-131`）；`[team.presets]` 走热重载候选（`:440-475`） | measured（读码） |
| `ToolOutcome` 现为 39 词，被 `tests/test_tool_registry.py:115-118` 钉住 | measured（读码） |
| 无 preset 时缺省 `default`、且 `default` 为保留角色值 | judged（已裁 F2，人裁 2026-12-23） |
| `role_label` 这个键名、`AgentMember.role` 不动 | judged（已裁 F3，人裁 2026-12-23） |
| `default` 检查落共用校验器 | judged（人裁 2026-12-25） |
| 本 change 的 apply 改动不超过 400 行 | inferred（估算：源码约 60 行、测试约 180 行） |

## DSH 对齐

一手复核见 `docs/verification/agent-team-role-addressing-dsh-review.md`（上游 `e018ed8`）。

- **aligned**：名字在兄弟之间唯一、保留值在定义层拒绝（DSH 拒绝保留名 `lead`；mini 在共用校验器里拒绝 preset id `default`）。
- **simplified**：DSH 的成员目录是 durable 的，mini 的角色标签只在进程内（ADR-0071 已记代价）；DSH 没有角色概念，角色标签是 mini 自有设计（本 change 的 ADR 记代价）。
