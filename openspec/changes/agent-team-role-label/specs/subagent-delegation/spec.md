## ADDED Requirements

### Requirement: 成员的角色标签是进程内标签

`team_spawn` SHALL 接受可选 `role`，模式 SHALL 是 `^[a-z][a-z0-9_-]{0,31}$`；缺省 SHALL 结算为本次生效的 preset id，本次没有 preset 时结算为 `default`。结算后的标签 SHALL 只存在活条目上，MUST NOT 写入任何日志、`session/start`、`GET /sessions` 的十键或索引，宿主重启后 MUST NOT 存在。角色 MAY 重复，`name` 的唯一性与 `TEAM_NAME_TAKEN` MUST NOT 改变。`list_agents` 的成员行 SHALL 带加法键 `role_label`（结算值），Lead 的 `role_label` SHALL 是 `null`，既有 `AgentMember.role`（`lead` / `member`）MUST NOT 改变。

#### Scenario: 缺省标签取 preset

- **WHEN** Lead 调 `team_spawn(name="scout", task=…, preset="explorer")` 且不传 `role`
- **THEN** `list_agents` 里该成员的 `role_label` 是 `"explorer"`

#### Scenario: 没有 preset 时缺省是 default

- **WHEN** 部署没有可用的 preset，Lead 调 `team_spawn(name="w1", task=…)` 且不传 `role`
- **THEN** 该成员的 `role_label` 是 `"default"`

#### Scenario: 标签不落盘

- **WHEN** 建一个带 `role="worker"` 的成员，读它的 `session/start` 与 `GET /sessions` / `GET /sessions/{id}`
- **THEN** 该成员的 `session/start.payload` 键集不含角色字段，两条读面条目键集仍恰为十键，子日志字节与不传 `role` 时逐字节相同

#### Scenario: 非法标签是既有参数词

- **WHEN** Lead 调 `team_spawn(name="w1", task=…, role="Worker!")`
- **THEN** 结果是 `TOOL_ARGS_INVALID`，不创建子会话、不产生条目、父日志只多这一对 `tool/call` 与 `tool/result`

#### Scenario: 角色可重复而名字不可

- **WHEN** 同一 Lead 先后建 `w1` 与 `w2`，两次都传 `role="worker"`，再建第三个成员仍用 `name="w1"`
- **THEN** 前两次都成功、两条 `role_label` 都是 `"worker"`；第三次是 `TEAM_NAME_TAKEN`

### Requirement: 角色标签沿成员名字的通路传递

角色标签 SHALL 经子会话 settings 上的一个进程内字段（仿 `team_member_name`）从工具传到宿主，宿主登记活条目时读取并结算缺省值。`on_child_started` 回调签名 MUST NOT 改变。

#### Scenario: 标签经子会话设置到达活条目

- **WHEN** Lead 调 `team_spawn(name="w1", task=…, role="worker")`
- **THEN** 子会话设置的进程内角色字段是 `"worker"`，登记后的活条目 `role` 也是 `"worker"`；该字段不出现在 `session/start.payload`

### Requirement: `default` 是保留角色值

`default` SHALL 是保留角色值。两张 preset 表（`[subagent.presets]` 与 `[team.presets]`）共用同一个校验器，id 为 `default` 的条目 SHALL 由该共用校验器在装配期拒绝（`CONFIG_INVALID_VALUE`），MUST NOT 另起第二套校验，MUST NOT 变成工具期结果词，MUST NOT 起会话。`[team.presets]` 热重载时，候选表里出现 id 为 `default` 的条目 SHALL 被同一校验器拒绝，旧表保持不变。角色标签的其它取值 MUST NOT 受此限制。

#### Scenario: 成员表里的保留值被装配期拒绝

- **WHEN** 配置里有 `[team.presets].default` 这一条
- **THEN** 装配失败并给出 `CONFIG_INVALID_VALUE`，不起会话、没有 `list_agents` 可读；错误发生在装配期，与 `send_message` 的任何结果词无关

#### Scenario: 普通 subagent 表里的保留值被装配期拒绝

- **WHEN** 配置里有 `[subagent.presets.default]` 这一条（不论 `[subagent].preset` 缺省是否指向它）
- **THEN** 装配失败并给出 `CONFIG_INVALID_VALUE`，不起会话

#### Scenario: 热重载候选里的保留值被拒绝

- **WHEN** 已装配的 `[team.presets]` 合法，随后重载出的候选表里新增 id 为 `default` 的条目
- **THEN** 候选被拒、旧表继续生效，记录一条 `team.presets.reload` 且 `outcome` 为 `rejected`、`code` 为 `CONFIG_INVALID_VALUE`
