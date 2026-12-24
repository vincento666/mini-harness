## ADDED Requirements

### Requirement: 记忆证据池只认人类来源的消息

记忆巩固的证据池 SHALL 只把 `source.kind == "user"`（含缺 `source` 的旧日志）的 `user/message` 计入「用户说过的话」；`source.kind == "agent"` 与 `source.kind == "goal"` 的消息 MUST NOT 成为证据，MUST NOT 因此通过证据校验。`tool/result` 的计入口径 MUST NOT 改变。判据 MUST 落在证据池的构建处（代码层），MUST NOT 依赖提示词或模型自觉。

#### Scenario: 队友消息不能当证据

- **WHEN** 一个会话里唯一的文本是 `source.kind == "agent"` 的 `user/message`，模型用它的原文作为 `memory` 的证据
- **THEN** 证据校验失败，写入被整批拒绝，`MEMORY.md` 不变

#### Scenario: 人消息仍是证据

- **WHEN** 会话里有 `source.kind == "user"` 的 `user/message`，模型引用它的原文
- **THEN** 证据校验通过，行为与改动前逐点相同

#### Scenario: 目标轮次消息不是证据

- **WHEN** 会话里只有 `source.kind == "goal"` 的 `user/message`，模型引用它的原文
- **THEN** 证据校验失败，写入被拒绝
