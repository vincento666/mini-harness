## MODIFIED Requirements

### Requirement: 成员 preset 来自部署的 Team 预设表

`team_spawn` 的 `preset` SHALL 取自 `[team.presets.<name>]`（O1 修正：`team-preset-hot-reload`
按用户裁定把成员 preset 的规范名统一到这张表）。`[team]` 段 SHALL 接受 `enabled`（bool）、
`budget`（表）与 `presets`（表）；其余未知键 SHALL 以 `CONFIG_UNKNOWN_KEY` 在会话开始前失败、
不创建日志。没有 `[team.presets.*]` 时，成员 preset SHALL 按 C-10 落地口径映射
`[subagent].presets` 与 `allowed_presets`（旧键不静默丢弃）。未知 preset id SHALL 是
`TOOL_ARGS_INVALID` 结果词，不是配置失败。

#### Scenario: preset 来自 Team 预设表

- **WHEN** 部署在 `[team.presets.explorer]` 里定义 `tools = ["read"]`，Lead 调
  `team_spawn(name="scout", task="…", preset="explorer")`
- **THEN** 成员的工具面就是那一条 preset 的工具面，子日志 `session/start.preset` 是 `explorer`

#### Scenario: 旧键仍可用但不是规范名

- **WHEN** 配置只有 `[subagent].presets` 与 `allowed_presets`，没有 `[team.presets.*]`
- **THEN** `team_spawn(preset=…)` 仍按 `[subagent]` 那张表派生，与 C-10 落地版逐点相同

#### Scenario: 成员额度不是配置项

- **WHEN** 配置里写 `[team] max_members = 2`
- **THEN** 结果是 `CONFIG_UNKNOWN_KEY`、退出码 2、不创建日志（额度只有 `MAX_MEMBERS` 一个来源）
