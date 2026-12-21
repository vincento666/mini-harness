## ADDED Requirements

### Requirement: Team profile 是默认关闭的部署开关

`[team]` SHALL 只接受 `enabled`（bool，缺省 `false`）与 `presets`（表）；`[team.presets.<id>]` SHALL 只接受 `tools`（字符串数组）与 `persona`（字符串）。未知键 SHALL 以 `CONFIG_UNKNOWN_KEY` 失败，类型错 SHALL 以 `CONFIG_INVALID_VALUE` 失败，两者都在会话开始之前以退出码 2 结束且不创建日志。`enabled = false` 时 `team_*` 工具 MUST NOT 出现在任何工具表，行为与不写 `[team]` 的基线逐点等价。

#### Scenario: 缺省关闭

- **WHEN** 配置文件没有 `[team]` 段
- **THEN** 任何会话的工具表里都没有 `team_spawn` / `team_stop`，`protocol=1`、`GET /sessions` 键集与基线逐项相同

#### Scenario: 开了才有团队工具

- **WHEN** 配置 `[team] enabled = true` 并给了两个 preset
- **THEN** 只有带 Team 通道的根会话工具表里出现 `team_spawn` / `team_stop`，普通 `subagent` 的子会话仍看不到它们

#### Scenario: 未知键与类型错都是配置失败

- **WHEN** `[team]` 里写 `max_members = 16`，或 `[team.presets.x]` 的 `tools` 写成字符串
- **THEN** 前者 `CONFIG_UNKNOWN_KEY`、后者 `CONFIG_INVALID_VALUE`，都退出码 2 且不创建日志
