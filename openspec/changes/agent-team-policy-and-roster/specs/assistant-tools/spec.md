## ADDED Requirements

### Requirement: 团队编排工具在计划模式被拒

计划模式 active 时，`team_spawn` 与 `team_stop` SHALL 在派发前被拒绝，结果词 `DENIED_BY_PLAN`、内容以「计划模式：」开头，与 `subagent` 同一处理；`exit_plan_mode` MUST 不受影响，计划复核仍只由真人批准（MUST NOT 由 Lead 模型代答）。

#### Scenario: 计划期建成员被拒

- **WHEN** 计划模式 active，Lead 调 `team_spawn`
- **THEN** 结果是 `DENIED_BY_PLAN` 且以「计划模式：」开头，没有创建子会话日志

#### Scenario: 批准后恢复

- **WHEN** 计划被真人批准、`plan/mode` 变 `false` 之后再调 `team_spawn`
- **THEN** 调用正常执行，返回成功
