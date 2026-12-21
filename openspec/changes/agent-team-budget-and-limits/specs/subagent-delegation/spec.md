## ADDED Requirements

### Requirement: 被预算熔断的子会话在父结果里不是完成

子会话因团队预算熔断收尾时，父会话那条 `tool/result` SHALL 带失败语义：`outcome` MUST NOT 是 `OK`；`meta.subagent.stop_reason` SHALL 是 `TEAM_BUDGET_EXCEEDED`；`meta.subagent.status` MUST 取自既有 `SubagentStatus` 词表（MUST NOT 新增枚举值）。父轮 MUST NOT 因此被取消或中断：它拿到的是这次工具调用的结果，可以决定下一步。

#### Scenario: 熔断的成员不显示成功

- **WHEN** 一个成员的运行因团队预算熔断收尾，父轮拿到它的结果
- **THEN** 该 `tool/result.outcome` 不是 `OK`，`meta.subagent.stop_reason == "TEAM_BUDGET_EXCEEDED"`，`status` 在既有 `SubagentStatus` 取值内

#### Scenario: 父轮继续

- **WHEN** 上述结果落盘之后父轮还有剩余步数
- **THEN** 父轮继续跑自己的下一步，父日志没有 `error/abort`

#### Scenario: 未熔断的委派不变

- **WHEN** 团队预算关闭时一次成功委派收尾
- **THEN** 该 `tool/result` 的 `outcome` 与 `meta.subagent` 各字段与改动前逐字相同
