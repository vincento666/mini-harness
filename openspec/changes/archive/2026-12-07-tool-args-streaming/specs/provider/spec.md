# Spec Delta: provider

## MODIFIED Requirements

### Requirement: Provider 只有一个方法

系统 SHALL 通过唯一方法 `generate(messages, tools, signal, on_delta=None, on_reasoning=None, on_tool_delta=None)` 请求模型，返回 `AssistantTurn{content, tool_calls, usage, finish_reason}`；`signal` SHALL 用于传递取消。三个 sink 都是可选的增量回调：`on_delta` 是正文片段，`on_reasoning` 是思考片段 `(step_id, index, text)`，`on_tool_delta` 是工具参数片段 `(step_id, index, call_id, name, arguments_fragment)`。没有 sink 时行为与不流式逐点相同。步循环 MUST NOT 依赖具体 Provider 实现或调用其它方法。

#### Scenario: 循环只经由 generate

- **WHEN** 任意 mock 场景跑完
- **THEN** 循环对 Provider 的全部调用都是 `generate`，没有额外方法

#### Scenario: 没有 delta sink 时行为不变

- **WHEN** 同一个 fixture 分别带与不带 `on_delta` 跑
- **THEN** 两次的 `model/response`、`tool/call`、`tool/result` 序列逐点相同，且不带 sink 时没有任何 `model/delta` 帧

#### Scenario: 工具参数 sink 不改变结果

- **WHEN** 同一份含 `tool_calls` 的响应分别带与不带 `on_tool_delta` 跑
- **THEN** 两次的 `AssistantTurn.tool_calls` 逐字段相同，日志的事件类型与 `payload` 键集合相同，且都不含工具参数片段

### Requirement: mock Provider 按 fixture 序列回复

系统 SHALL 支持由 JSON fixture 文件驱动的 mock Provider：fixture 是一个有序回复序列，第 i 次 `generate` 返回第 i 条条目，条目可声明 `content`、`tool_calls`、`usage`、`finish_reason`，并可声明可选的 `deltas`（字符串数组）、`reasoning_deltas`（字符串数组）与 `tool_deltas`（对象数组）。给了 `deltas` / `reasoning_deltas` / `tool_deltas` 且调用方提供对应 sink 时，mock SHALL 依次发出这些增量、再返回最终条目；没有声明时 mock 不制造对应增量。`mock` 路径 MUST NOT 发起网络请求。

`tool_deltas` 的每项 MUST 是对象，含整数 `index`（指向该条目最终 `tool_calls` 的一个下标）与字符串 `arguments`，可选字符串 `id` / `name`；`index` 越界、缺 `arguments`、类型不对 MUST 在会话开始之前以 `FIXTURE_INVALID` 失败。mock MUST 按数组顺序对每个条目回调一次 `on_tool_delta`：`index` 原样，`id` / `name` 缺省取该 index 最终调用的值（显式 `""` 保留）。`arguments` 为空串时仍回调。

#### Scenario: 逐条回放 fixture

- **WHEN** fixture 含 3 条回复且 run 跑了 3 步
- **THEN** 三条 `model/response` 的 `content` 与 fixture 条目逐一对应

#### Scenario: fixture 声明工具调用

- **WHEN** 某条 fixture 条目含非空 `tool_calls`
- **THEN** 对应的 `model/response` 记录同样的工具调用，且该步产生 `tool/call` 与 `tool/result`

#### Scenario: mock 发出 fixture 的增量

- **WHEN** fixture 条目声明 `deltas: ["你", "好"]` 且调用方提供 delta sink
- **THEN** sink 依次收到 `你`、`好`，最终 `model/response.content` 是 `你好`

#### Scenario: mock 发出工具参数增量

- **WHEN** fixture 条目声明两个 `tool_deltas`（同 index）且调用方提供 `on_tool_delta`
- **THEN** sink 按顺序收到两段 `arguments` 原文，`id` / `name` 等于该 index 最终调用的值

#### Scenario: 工具增量指向不存在的调用

- **WHEN** fixture 的 `tool_deltas` 写了 `index: 1`，但该条目只有一条 `tool_calls`
- **THEN** 退出码为 2，stderr 含 `FIXTURE_INVALID`，且没有创建 session 日志

### Requirement: OpenAI 兼容 provider 解析流式 SSE

给任一 sink 时，适配器 SHALL 发 `stream: true` 请求，解析 `data: {...}` 行直到 `[DONE]`；每个 `choices[].delta.content` 非空片段 SHALL 作为一个增量交给正文 sink，reasoning 片段交给 reasoning sink。它 MAY 带 `stream_options: {"include_usage": true}`；端点不支持时 SHALL 退回不带它，usage 允许缺。MUST NOT 把任何增量写进日志。

#### Scenario: 正文增量拼接等于最终 content

- **WHEN** 假端点依次发 `你`、`好`，然后 `[DONE]`
- **THEN** sink 收到两个增量，最终 `model/response.content` 是 `你好`，日志里没有逐字记录

#### Scenario: usage 缺失

- **WHEN** 流式响应没有 usage 块
- **THEN** `AssistantTurn.usage` 是零值，run 正常收尾，不因缺 usage 失败

### Requirement: 流式工具调用按 index 拼装

流式响应里的 `tool_calls` SHALL 按 `index` 聚合 `id`、`function.name` 与 `function.arguments`，拼成与非流式相同的 `ToolCall` 列表。`delta.tool_calls` 里出现的每个条目 SHALL 在更新聚合之后回调一次 `on_tool_delta`：`call_id` 与 `name` 是该 index 已累积到此刻的值，`arguments_fragment` 是这一段原始 `function.arguments` 字符串；片段缺失或为空时 MUST 仍回调，空串照传。参数片段 MUST NOT 交给正文或 reasoning sink，MUST NOT 写进日志。没有装 `on_tool_delta` 或走非流式路径时 MUST NOT 回调。

#### Scenario: 两个工具调用流式拼装

- **WHEN** 流式响应分片给出两个 `tool_calls` 的 id、name 与 arguments
- **THEN** 最终 `AssistantTurn.tool_calls` 是两条完整调用，`tool/call` 与 `tool/result` 各两条

#### Scenario: 参数片段逐个回调

- **WHEN** 假端点对 index 0 先发 `id`/`name` 与 `{"comm`，再发 `and": "ls"}`，然后 `[DONE]`
- **THEN** `on_tool_delta` 收到两次回调，`call_id` 与 `name` 两次相同，片段依次是 `{"comm` 与 `and": "ls"}`，最终 `ToolCall.arguments` 是 `{"command": "ls"}`

#### Scenario: 空参数片段也回调

- **WHEN** 流式条目的 `function.arguments` 缺失或为空串
- **THEN** `on_tool_delta` 仍收到一次回调，片段是空串

#### Scenario: 没装参数 sink 不回调

- **WHEN** 同一份响应只装正文 sink、不装 `on_tool_delta`
- **THEN** 没有任何工具参数回调，最终 `ToolCall` 与非流式相同

#### Scenario: 只装参数 sink 也走流式

- **WHEN** 调用方只提供 `on_tool_delta`，`on_delta` 与 `on_reasoning` 都是 `None`
- **THEN** 适配器仍发 `stream: true` 请求，并收到参数回调

#### Scenario: 参数片段不混进思考

- **WHEN** 流式响应只有 `tool_calls` 参数片段，没有 reasoning 字段
- **THEN** `on_reasoning` 回调次数为 0，参数片段只出现在 `on_tool_delta`
