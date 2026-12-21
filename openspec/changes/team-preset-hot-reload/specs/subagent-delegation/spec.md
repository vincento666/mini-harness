## ADDED Requirements

### Requirement: 成员派生对预设表取一次快照，运行中不回读

成员派生 SHALL 在深度与额度判定之后、preset 解析之前取一次不可变快照；子会话的工具面、persona、技能层与模型 MUST 全部由该快照派生。快照之后发生的任何重载 MUST NOT 改变该成员的任何事实，包括它 `idle` 后被消息唤醒开的新轮。子会话的 `session/start.payload.components[subagent].config_hash` MUST 由该快照派生，MUST NOT 在子会话起跑时回读当前表。并发派生 MUST 各自看到一个完整的旧表或完整的新表，MUST NOT 出现「工具面来自新表、persona 来自旧表」的混合。preset 在快照里解析不到时 SHALL 是 `TOOL_ARGS_INVALID`，MUST NOT 回落到旧条目、父模型或内置默认；此时 MUST NOT 创建子日志或 roster 条目。

#### Scenario: 下一次派生用新表

- **WHEN** 一次合法重载后 Lead 再调 `team_spawn(preset="explorer")`
- **THEN** 新成员的工具表与 persona 来自新表，`session/start.payload.components[subagent].config_hash` 是新 revision

#### Scenario: 已派生成员不动

- **WHEN** 成员已派生后连续发生两次合法重载
- **THEN** 该成员的工具面、persona、技能层与 `model/request.model` 仍与第一次派生时相同

#### Scenario: idle 唤醒不回读

- **WHEN** 一个 `idle` 成员在两次重载之后收到团队消息并开新轮
- **THEN** 新轮仍使用派生时的工具面与模型，不出现第二个模型或新工具

#### Scenario: 并发派生跨交换不混合

- **WHEN** 一次重载把两条 preset 同时改掉，两个 `team_spawn` 的 `_prepare` 分别落在交换前后
- **THEN** 一个成员的两条 preset 事实全来自旧表，另一个全来自新表；没有成员同时含新旧字段

#### Scenario: 快照 hash 不随后续重载变化

- **WHEN** 一次派生完成、子会话尚未写 `session/start` 时又发生一次合法重载
- **THEN** 子会话 `session/start` 记录的 `config_hash` 仍是派生时快照的 revision

#### Scenario: 解析不到不回落

- **WHEN** 请求的 preset id 在快照里不存在（异常/竞态路径）
- **THEN** 结果是 `TOOL_ARGS_INVALID`，不建子日志、不留 roster 条目，也不改用父模型或默认 preset

### Requirement: 热重载不引入模型入口、fallback 或升降级

本 change MUST NOT 让 `team_spawn` / `subagent` 的入参 schema 出现 `model` / `tier` / `auto` 或等价字段，MUST NOT 新增模型选择函数、按任务难度分类、失败换模型重试、预算熔断后降档或负载均衡。重载 MUST 只由配置内容版本变化触发，MUST NOT 由 `PROVIDER_ERROR`、`NETWORK_ERROR` 或 `TEAM_BUDGET_EXCEEDED` 触发。`model/request` 仍是每次调用的唯一模型真相；本 change MUST NOT 新增 `model/*` 事件。普通 `subagent` 的 preset 表 MUST NOT 参与本重载。

#### Scenario: 工具面没有模型字段

- **WHEN** 递归扫描 `team_spawn` 与 `subagent` 的入参 JSON schema
- **THEN** 键名里没有 `model` / `tier` / `auto`，也没有等价的嵌套字段

#### Scenario: 失败与熔断不触发重载

- **WHEN** 成员的 provider 调用失败，或团队预算熔断
- **THEN** active revision 不变，没有新的 `applied` 日志，也没有第二个模型的 `model/request`

#### Scenario: 成员模型只有一个取值

- **WHEN** 成员被派生后配置文件把同一 preset 的模型改掉，成员继续跑到收尾
- **THEN** 该成员日志里的 `model/request.model` 只有一个取值，仍是派生时的模型

#### Scenario: 普通 subagent 不受影响

- **WHEN** 改 `[team.presets.*]` 后普通 `subagent` 仍按 `[subagent].presets` 的装配期表派生
- **THEN** 它的 `agent_preset` 枚举、工具面与 `model/request` 与重载前逐点相同
