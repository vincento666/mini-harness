# Spec Delta

## MODIFIED Requirements

### Requirement: 流式不改变日志与 provider 契约

（需求标题是历史名；P3 起流式新增 `assistant/chunk`，其余日志与 provider 契约不变，语义以本段为准。）`--stream` MUST NOT 把 `model/delta`、`reasoning/delta` 或工具参数增量**作为增量帧**写进日志，MUST NOT 改变 `model/response` 的载荷形状。流式入口 SHALL 把每个 chunk 写成一条 `assistant/chunk` durable 记录（`event-log` 的过程记录规则），这是本能力对日志的唯一新增；`model/delta` / `reasoning/delta` 帧本身 MUST NOT 落日志。Provider 仍只经 `generate(messages, tools, signal, on_delta=..., on_reasoning=..., on_tool_delta=...)` 调用；`on_tool_delta` 是可选的，P2 起由会话层 `SessionStream` 统一安装：`chat --stream` 与 `run --stream` 共用同一套终端渲染器与 tool observer，`host` 与 `serve --stream` 由 SSE 消费同一条流。工具参数增量 MUST NOT 写 stdout。

#### Scenario: 成功一轮只多 chunk 记录

- **WHEN** 同一份 fixture 分别用 `--stream` 与 `--no-stream` 跑完一轮成功回复
- **THEN** 两份日志逐条比较 `(type, payload)`、排除 `assistant/chunk`（只在 `--stream` 一侧）与 `model/response.streamed` / `first_token_ms` 后逐点相同；不比较信封 `seq` / `ts` / `session_id`；都不含 `model/delta` / `reasoning/delta` 记录

#### Scenario: replay 不受影响

- **WHEN** 对一份 `--stream` 跑出的日志执行 `minihns replay`
- **THEN** 退出码为 0，折叠结果与 `--no-stream` 的同内容日志一致；`final_context.messages` 相同，`verified` 装配点数量相同（不比 `seq` 数字）

#### Scenario: 工具参数增量只以 chunk 进日志

- **WHEN** `--stream` 下 fixture 声明 `tool_deltas` 并跑完一步
- **THEN** 日志里有对应的 `assistant/chunk`（`tool-call-delta`），stdout 里没有原始参数片段；`tool/call` 的 `arguments` 仍是完整对象

#### Scenario: run --stream 与 chat 共用工具渲染

- **WHEN** 同一份带工具参数片段的 fixture 分别跑 `run --stream` 与 `chat --stream`
- **THEN** 两者的 stderr 都出现同形的 `[tool]` 参数行与结果行；`run --stream` 不再只有正文增量
