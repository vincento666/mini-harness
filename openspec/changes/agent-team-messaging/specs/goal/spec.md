## ADDED Requirements

### Requirement: 团队消息的来源是 agent 且不参与 goal 轮次校验

本要求扩展「轮次是 goal 来源的用户消息」的 `source.kind` 取值域：除 `user` 与 `goal` 之外，`user/message` MAY 带 `{kind: "agent", from_session_id, from_name?}`。`agent` 来源消息 MUST NOT 被要求满足 goal 消息的 `<goal_round>` 正文形状，MUST NOT 带 `goal_id` / `revision` / `round`，MUST NOT 推进 `rounds_started`，MUST NOT 参与「轮号连续 / `revision` 相符」那组 `replay` 校验。缺 `source` 的旧日志 MUST 仍按 `{kind: "user"}` 读。

#### Scenario: 团队消息不参与 goal 轮次校验

- **WHEN** 一条 `source.kind == "agent"` 的消息落在某一轮的首条 `user/message`，载荷没有 `round` 与 `revision`
- **THEN** `replay` 成功，该轮不推进 `rounds_started`，日志不因此被判不自洽

#### Scenario: 团队消息不需要 goal 正文

- **WHEN** 一条 `source.kind == "agent"` 的消息正文是普通句子（不含 `<goal_round>` 块）
- **THEN** `replay` 成功，不产生 goal 相关事件

#### Scenario: 旧日志与 goal 消息不受影响

- **WHEN** 回放一份只含人消息与 goal 消息的旧日志
- **THEN** 行为与改动前逐点相同

### Requirement: 非人类来源开启的轮不具备目标权威

`create_goal`、`update_goal` 的 `edit` / `pause` / `resume` SHALL 只在本轮首条 `user/message` 的 `source.kind == "user"`（含缺 `source` 的旧日志）时成立；由 `agent` 或 `goal` 来源开启的轮 MUST 返回 `GOAL_AUTHORITY_REQUIRED`，MUST NOT 写 `goal/updated`。`complete` 与 `blocked` MUST NOT 受本要求影响：它们本来就允许模型在自己跑的那一轮里判定。该判据 MUST 在工具层按来源判定，MUST NOT 依赖提示词或模型自觉。

#### Scenario: 队友消息开启的轮不能建目标

- **WHEN** Lead 的某一轮由一条 `source.kind == "agent"` 的消息开启，模型调 `create_goal`
- **THEN** 结果是 `GOAL_AUTHORITY_REQUIRED`，日志里没有 `goal/updated`

#### Scenario: 队友消息开启的轮不能改目标

- **WHEN** 同一条件下模型调 `update_goal` 且 `action` 是 `edit`
- **THEN** 结果是 `GOAL_AUTHORITY_REQUIRED`，目标快照与 `revision` 不变

#### Scenario: 收尾动作不受限

- **WHEN** 由 `agent` 消息开启的轮里模型调 `update_goal` 且 `action` 是 `complete` 或 `blocked`
- **THEN** 该动作按既有规则生效，不返回 `GOAL_AUTHORITY_REQUIRED`

#### Scenario: 人轮不受影响

- **WHEN** 某一轮由人消息开启，模型调 `create_goal`
- **THEN** 行为与改动前逐点相同
