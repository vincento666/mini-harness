# Spec Delta

## MODIFIED Requirements

### Requirement: 流式不改变日志与 provider 契约

`--stream` MUST NOT 把 `model/delta`、`reasoning/delta` 或工具参数增量写进日志，MUST NOT 新增事件类型，MUST NOT 改变 `model/response` 的载荷形状。Provider 仍只经 `generate(messages, tools, signal, on_delta=..., on_reasoning=..., on_tool_delta=...)` 调用；`on_tool_delta` 是可选的，P2 起由会话层 `SessionStream` 统一安装：`chat --stream` 与 `run --stream` 共用同一套终端渲染器与 tool observer，`host` 与 `serve --stream` 由 SSE 消费同一条流。工具参数增量 MUST NOT 写 stdout。

#### Scenario: 成功一轮的事件类型集合相同

- **WHEN** 同一份 fixture 分别用 `--stream` 与 `--no-stream` 跑完一轮成功回复
- **THEN** 两份日志的事件类型序列相同，`model/response` 的键集合相同，且都不含 `model/delta`

#### Scenario: replay 不受影响

- **WHEN** 对一份 `--stream` 跑出的日志执行 `minihns replay`
- **THEN** 退出码为 0，折叠结果与 `--no-stream` 的同内容日志一致

#### Scenario: 工具参数增量不进日志与 stdout

- **WHEN** `--stream` 下 fixture 声明 `tool_deltas` 并跑完一步
- **THEN** 日志里没有这些片段，stdout 里也没有；`tool/call` 的 `arguments` 仍是完整对象

#### Scenario: run --stream 与 chat 共用工具渲染

- **WHEN** 同一份带工具参数片段的 fixture 分别跑 `run --stream` 与 `chat --stream`
- **THEN** 两者的 stderr 都出现同形的 `[tool]` 参数行与结果行；`run --stream` 不再只有正文增量
