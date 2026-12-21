## ADDED Requirements

### Requirement: 成员 preset 复用部署的 subagent 白名单

`team_spawn` 的 `preset` SHALL 复用既有的 `[subagent].presets` 与 `allowed_presets` 白名单，
MUST NOT 新增 `[team.presets]` 或第二个 preset 表。`[team]` 段 SHALL 继续只接受 `enabled`
（bool）与 `budget`（表）；`presets` 之类的新键 SHALL 以 `CONFIG_UNKNOWN_KEY` 在会话开始前
失败、不创建日志。未知 preset id SHALL 是 `TOOL_ARGS_INVALID` 结果词，不是配置失败。

#### Scenario: preset 来自既有白名单

- **WHEN** 部署在 `[subagent]` 里定义 `allowed_presets = ["explorer"]`，Lead 调
  `team_spawn(name="scout", task="…", preset="explorer")`
- **THEN** 成员的工具面与 persona 与 `subagent` 用同一 preset 时逐项相同

#### Scenario: 不新增 Team preset 表

- **WHEN** 配置里写 `[team.presets.explorer]`
- **THEN** 结果是 `CONFIG_UNKNOWN_KEY`、退出码 2、不创建日志

#### Scenario: 成员额度不是配置项

- **WHEN** 配置里写 `[team] max_members = 2`
- **THEN** 结果是 `CONFIG_UNKNOWN_KEY`、退出码 2、不创建日志（额度只有 `MAX_MEMBERS` 一个来源）
