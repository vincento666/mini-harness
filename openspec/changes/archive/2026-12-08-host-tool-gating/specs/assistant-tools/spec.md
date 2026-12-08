# Spec Delta: assistant-tools

## MODIFIED Requirements

### Requirement: `ask_user` 提问

系统 SHALL 在入口声明 `ask_user` 能力时（`chat` 与 `host`）提供 `ask_user(question, options?)`；
其余入口（`run` / `serve` / `subagent`）MUST NOT 注册它。提问与回答 SHALL 分别写
`question/asked` 与 `question/answered`，答案 SHALL 作为工具结果返回。`ask_user` MUST NOT 改变任何
审批状态。问不到人时 SHALL 返回 `QUESTION_UNAVAILABLE`，MUST NOT 伪造答案。任一记录写不进日志时
MUST 返回 `TOOL_IO_FAILED`：问题写不进就不问人，答案写不进就作废。

#### Scenario: 答案进日志并回给模型

- **WHEN** 模型提问「用 A 还是 B」，人回答「A」
- **THEN** 日志有配对事件，工具结果是「A」

#### Scenario: 超时

- **WHEN** 提问无人回答
- **THEN** 工具结果为 `QUESTION_UNAVAILABLE`

#### Scenario: 日志写不进

- **WHEN** `question/asked` 写入失败
- **THEN** 工具结果为 `TOOL_IO_FAILED`，且没有向人提问

#### Scenario: 未声明能力的入口没有这个工具

- **WHEN** 以 `run` / `serve` / `subagent` 启动会话
- **THEN** 工具声明里没有 `ask_user`；调用它得到 `UNKNOWN_TOOL`

### Requirement: `present` 交付产物

系统 SHALL 在入口声明 `present` 能力时（`chat` 与 `host`）提供 `present(path, title)`；其余入口
MUST NOT 注册它。路径 MUST 在工作区内且存在，成功后 SHALL 写 `present/artifact {path, title}`，
CLI SHALL 打印产物路径。越界或不存在 SHALL 返回 `PRESENT_INVALID_PATH`。

#### Scenario: 合法产物

- **WHEN** `present` 指向工作区内已存在的文件
- **THEN** 日志新增 `present/artifact`，终端打印路径

#### Scenario: 越界

- **WHEN** `present` 指向工作区外的路径
- **THEN** 结果为 `PRESENT_INVALID_PATH`，不写事件

#### Scenario: 未声明能力的入口没有这个工具

- **WHEN** 以 `run` / `serve` / `subagent` 启动会话
- **THEN** 工具声明里没有 `present`；调用它得到 `UNKNOWN_TOOL`
