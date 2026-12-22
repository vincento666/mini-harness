## ADDED Requirements

### Requirement: 成员 preset 的唯一规范源是 Team 预设表

Team 成员派生消费的预设表 SHALL 来自部署配置 `[team.presets.<name>]`；`[team] enabled` 缺省 `false`。没有 `[team.presets.*]` 时，成员 preset SHALL 按 C-10 落地口径映射 `[subagent].presets` 与 `allowed_presets`（旧键不静默丢弃）；一旦写了 `[team.presets.*]`，它就 MUST 是成员 preset 的唯一来源，`[subagent].presets` MUST 只继续服务普通 `subagent`。预设条目的字段是 `tools` / `persona` / `skills`；`model` 属于 D4（`team-model-tiering`），基线没有该字段时写它 SHALL 是 `CONFIG_UNKNOWN_KEY`（MUST NOT 静默忽略）。

#### Scenario: 旧键映射不是静默丢弃

- **WHEN** 部署只写 `[subagent].presets` 与 `allowed_presets`（C-10 落地形态），没有 `[team.presets.*]`
- **THEN** `team_spawn(preset=…)` 仍按 `[subagent]` 那张表派生（与 C-10 逐点相同）；
  一旦配置文件同时写了 `[team.presets.*]`，成员派生只认新表的条目

#### Scenario: 基线没有 model 字段时写它是明确拒绝

- **WHEN** 配置里给 `[team.presets.explorer]` 写 `model = "deepseek-chat"`，而基线没有 D4
- **THEN** 内核的配置码是 `CONFIG_UNKNOWN_KEY`；CLI 启动面按既有映射报 `INVALID_ARGUMENT`、退出码 2、不创建日志；MUST NOT 静默忽略该字段

#### Scenario: 坏工具名在 CLI 启动面是参数错误

- **WHEN** 配置里把 `[team.presets.explorer].tools` 写成未注册的工具名，用这份配置启动 CLI
- **THEN** stderr 是 `INVALID_ARGUMENT`、退出码 2、detail 带 `[team.presets].explorer.tools` 键路径、
  不创建日志；这一层 MUST NOT 用 `CONFIG_INVALID_VALUE` 替它（那是内核 reload 的 `rejected` 行的码）

### Requirement: Team 预设表的热重载是整表校验、整表交换

运行期重载 MUST 先读取并校验整张表（所有条目、装配期可选 id 的覆盖关系、若基线含 D4 则每个 `model` 在装配期白名单内）；任一错误 MUST 保持旧表继续生效、MUST NOT 应用任何一条合法条目，并 MUST 只记录一条错误（同一文件内容版本不重复记录）。校验通过后 MUST 以一次不可变对象的整体替换发布新表，MUST NOT 就地修改旧表。重载 MUST NOT 改变已派生成员的任何事实，也 MUST NOT 替换当前会话的组件实例或工具 schema；它只影响下一次成员派生。重载 MUST NOT 新增 durable 事件、MUST NOT 改 `protocol`、MUST NOT 写 session 日志。

#### Scenario: 合法改一条 preset 只影响下一次派生

- **WHEN** Lead 运行中把 `[team.presets.explorer].tools` 从 `["read"]` 改成 `["read", "grep"]`，随后再 `team_spawn`
- **THEN** 新成员的工具面含 `grep`，旧成员与 Lead 自己的工具面逐字不变，且进程日志只有一行 `applied`

#### Scenario: 一条预设非法时整表都不生效

- **WHEN** 新表把 `explorer.tools` 改合法、同时把 `implementer.tools` 写成未注册的工具名
- **THEN** 整表被拒绝，下一次派生仍用旧表的两条 preset，`explorer` 的合法改动也不生效；进程日志一行 `rejected`，`code` 是 `CONFIG_INVALID_VALUE`

#### Scenario: 同一坏内容只记一条错误

- **WHEN** 同一份非法配置字节连续被三次派生读到
- **THEN** 进程日志只有一行 `rejected`（含 `CONFIG_*` 与键路径），三次派生都按旧表成功

#### Scenario: 文件缺失或 TOML 坏掉保持旧表

- **WHEN** 运行中删除 `mini.config.toml`，或把它写成非法 TOML，再触发一次派生
- **THEN** 旧表继续生效，该次派生按旧表完成；进程日志一行 `rejected`，不产生半套表

#### Scenario: 默认关零回归

- **WHEN** 部署不写 `[team.presets]`（或 `[team] enabled` 缺省）跑既有团队判据
- **THEN** 所有既有行为逐点相同，进程日志没有 preset 重载行，`protocol` 与事件词表不变

#### Scenario: 交换不就地修改旧表

- **WHEN** 一次合法重载发布新表后，再检查重载前已派生的成员
- **THEN** 该成员的工具面、persona、技能层与模型仍是派生时的快照，不随旧表对象被修改

### Requirement: 重载不改变装配期的授权集合

装配期可选的 preset id 集合（记作 `A0`）与模型白名单（记作 `M0`，若基线含 D4）SHALL 是会话级授权事实，本重载 MUST NOT 改变它们。新表 MUST 覆盖 `A0` 的每个 id；缺一个 SHALL 拒绝整表、旧表继续。表里新增的 id MAY 存在，但 MUST NOT 进入当前 Lead 的可选集；它只在新 Lead 会话可选。若基线含 D4，每个 `model` MUST 是非空字符串且在 `M0` 内。重载 MUST NOT 因 `[team] enabled` 在文件中变成 `false` 而关闭当前 Lead 的 Team 通道或清空预设表。

#### Scenario: 删除装配期已授权的 id 被拒绝

- **WHEN** 新表删掉 `A0` 里的 `explorer`，其余条目不变
- **THEN** 整表被拒绝，旧表继续；下一次用 `explorer` 的派生仍按旧内容成功

#### Scenario: 新增 id 当前 Lead 不可选

- **WHEN** 新表新增 `[team.presets.reviewer]`，而装配期 `A0` 只有 `explorer` 与 `implementer`
- **THEN** 当前 Lead 调 `team_spawn(preset="reviewer")` 得到 `TOOL_ARGS_INVALID`；新开的 Lead 会话若把 `reviewer` 纳入白名单则可以选中

#### Scenario: 白名单外的模型整表拒绝

- **WHEN** 基线含 D4 的 `M0 = ["deepseek-chat"]`，新表把某 preset 的 `model` 改成 `deepseek-reasoner`
- **THEN** 整表被拒绝、旧表继续；当前 Lead 不能通过改文件给运行中的团队扩模型权限

#### Scenario: enabled 变化不关闭当前通道

- **WHEN** 新文件把 `[team] enabled` 改成 `false`，但预设表内容不变
- **THEN** 当前 Lead 的 Team 通道与预设表都不变；该改动只在下一次新会话装配时生效
