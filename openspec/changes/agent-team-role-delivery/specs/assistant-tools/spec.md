## ADDED Requirements

### Requirement: `send_message` 的 `to` 与 `role` 二选一

`send_message` SHALL 恰接受 `to` 与 `role` 之一：两者同给或都不给 SHALL 是 `TOOL_ARGS_INVALID`，MUST NOT 投递、MUST NOT 写任何日志。`to` SHALL 仍只按 roster 名字或 `session_id` 解析，MUST NOT 支持 `role:` 之类前缀或任何等价魔法串，其可达性结果词 MUST NOT 改变。`role` MUST NOT 触发 preset、模型或权限选择。

#### Scenario: 同给两个字段

- **WHEN** 调 `send_message(to="w1", role="worker", content="…")`
- **THEN** 结果是 `TOOL_ARGS_INVALID`，收发双方日志都不新增记录，两个收件箱都不变

#### Scenario: 两个字段都不给

- **WHEN** 调 `send_message(content="…")`
- **THEN** 结果是 `TOOL_ARGS_INVALID`，不投递

#### Scenario: 魔法串不被解析

- **WHEN** 团队里有 `role_label == "worker"` 的成员，调 `send_message(to="role:worker", content="…")`
- **THEN** 结果词是既有的 `TEAM_TARGET_UNKNOWN`（按名字 / id 都解析不到），不投递

#### Scenario: 按名字的行为逐字不变

- **WHEN** 调 `send_message(to="w1", content="…")`
- **THEN** 结果与实现本 change 之前逐字段相同（`outcome`、正文、`meta`），且 `to` 的可达性词仍是 `TEAM_TARGET_UNKNOWN`

### Requirement: 角色寻址不外溢到等待、打断与停止

`wait_agent`、`interrupt_agent` 与 `team_stop` MUST NOT 接受 `role`：参数模型 `extra="forbid"`，传 `role` SHALL 是 `TOOL_ARGS_INVALID`。三者的工具描述 SHALL 写明「只按名字或会话 id 寻址」。`interrupt_agent` 的单目标语义与 `team_stop` 的收尾语义 MUST NOT 改变，新增的角色标签 MUST NOT 扩大它们的可寻址集合。

#### Scenario: 三个工具的键集不含 role

- **WHEN** 读 `wait_agent` / `interrupt_agent` / `team_stop` 的参数 schema
- **THEN** 键集合与实现本 change 之前相同，都不含 `role`

#### Scenario: 传 role 被参数层拒

- **WHEN** 分别对这三个工具传 `role="worker"`
- **THEN** 每次都是 `TOOL_ARGS_INVALID`，不等、不打断、不停止，目标日志 `last_seq` 不变

#### Scenario: 描述写明寻址面

- **WHEN** 读这三个工具的 `description`
- **THEN** 每条都含「名字」与「会话 id」（或等价的同一句），且都不提角色

#### Scenario: 打断仍只命中一个目标

- **WHEN** 同角色的 `w1`、`w2` 都在跑，`interrupt_agent(to="w1")`
- **THEN** 只有 `w1` 按取消路径收尾；`w2` 的状态与子日志 `last_seq` 都不变
