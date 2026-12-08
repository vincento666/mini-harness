# provider Specification

## Purpose

定义模型层的对外契约：步循环只依赖一个 Provider 方法，M1 用 JSON fixture 序列驱动的 mock Provider 提供可预期的回复，真实实现之后必须共用同一契约。
## Requirements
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

### Requirement: fixture 不合法是参数错误
系统 SHALL 在 session 开始之前校验 `--fixture` 指向的文件存在、是合法 JSON、且是每条都符合 `AssistantTurn` 形状的数组；不合法 SHALL 以退出码 2 结束，stderr 含 `FIXTURE_INVALID` 与文件路径，且 MUST NOT 创建 session 日志。

#### Scenario: fixture 不是 JSON 数组
- **WHEN** `--fixture` 指向一个内容为 `{}` 的文件
- **THEN** 退出码为 2，stderr 含 `FIXTURE_INVALID`，且没有 session 日志

### Requirement: Provider 返回不合法是结果不是异常
系统 SHALL 校验 Provider 返回值符合 `AssistantTurn`；不符合时 SHALL 写 `error/model`（`code: PROVIDER_SCHEMA_INVALID`）、按 `PROVIDER_ERROR` 结束该步，并以退出码 1 结束 run。真实 provider 收到**状态码合法但响应体形状不合法**的回复时，SHALL 走同一条路径。

#### Scenario: 返回缺少 finish_reason
- **WHEN** Provider 返回一个缺少 `finish_reason` 的对象
- **THEN** 日志写 `error/model`（`code: PROVIDER_SCHEMA_INVALID`），退出码为 1，进程没有未捕获异常

#### Scenario: 200 的响应体不是合法 chat completion
- **WHEN** openai provider 收到 200 但响应体缺少 `choices`
- **THEN** 日志写 `error/model`（`code: PROVIDER_SCHEMA_INVALID`），退出码为 1，且没有重试记录

### Requirement: OpenAI 兼容 provider 按 chat completions 形状请求

系统 SHALL 提供 `openai` provider：向 `<base-url>/chat/completions` 发 POST，请求体含 `model`、`messages`、`tools`（每个工具带参数 JSON Schema）；默认是非流式，调用方给 delta sink 时 SHALL 使用流式请求。成功时 SHALL 把回复转成 `AssistantTurn{content, tool_calls, usage, finish_reason}`。它 MUST 实现与 mock 相同的 `generate` 契约，步循环 MUST NOT 因 provider 不同而改变行为。

#### Scenario: 两种 provider 走同一入口
- **WHEN** 同一个场景分别用 mock fixture 与 openai provider（对着注入的假 HTTP 层）跑
- **THEN** 两条日志的 `model/response`、`tool/call`、`tool/result` 序列一致，且步循环没有 provider 分支

#### Scenario: 一轮多个工具调用
- **WHEN** 响应的 `message.tool_calls` 含两个调用
- **THEN** 该步产生两条 `tool/call` 与两条 `tool/result`，`turn/end` 的 `stop_reason` 为 `TOOL_CALLS`

### Requirement: 工具面带参数 JSON Schema 且由注册表派生
系统 SHALL 在送给模型的工具面里为每个工具带上参数 JSON Schema。该 schema MUST 由该工具在注册表里的参数模型派生，MUST NOT 是手搓的第二份描述。

#### Scenario: 模型看到的参数形状与派发侧同源
- **WHEN** 一次 run 装配工具面并送进 provider
- **THEN** 每个工具的参数 schema 的字段名与必填项与该工具派发侧参数模型的 JSON Schema 一致

### Requirement: 适配器不继承代理环境变量

系统 SHALL 以不读取环境的方式发出请求：`HTTP_PROXY`、`HTTPS_PROXY`、`NO_PROXY`、netrc MUST NOT 影响 provider 的请求。若调用方显式给出代理（`--proxy` / 配置键 `proxy`），系统 SHALL 用该 URL 构造 `httpx.AsyncHTTPTransport(proxy=...)` 并把请求交给它；显式代理 MUST NOT 改变「不读环境」这一条——两者是两条独立来源，环境代理始终无效。

#### Scenario: 主机的 NO_PROXY 里带方括号 IPv6

- **WHEN** 进程环境里 `NO_PROXY` 含 `[::1]`，执行一次 `--provider openai` 的 run
- **THEN** 请求照常发出，进程没有未捕获异常

#### Scenario: 显式代理只从 flag 来

- **WHEN** 进程环境里 `HTTPS_PROXY=http://10.0.0.1:1`，而命令行给的是 `--proxy http://127.0.0.1:7897`
- **THEN** 请求经 `127.0.0.1:7897` 发出，`10.0.0.1:1` 不被使用

#### Scenario: 没有 proxy 时行为不变

- **WHEN** 既没给 `--proxy`，配置文件里也没有 `proxy`
- **THEN** 发出的请求不经过任何代理，与加这个能力之前完全一致

### Requirement: 429 与 5xx 重试一次

系统 SHALL 在收到 HTTP 429 或 5xx 时重试一次，且**只重试一次**；每次重试 SHALL 写一条 `model/retry` 记录。重试后仍失败 SHALL 塌成失败结果。4xx（429 之外）MUST NOT 重试。已经向 delta sink 发出过任何增量的请求 MUST NOT 重试：该次调用 SHALL 塌成 `PROVIDER_ERROR`，避免屏幕上出现两遍开头。

#### Scenario: 429 之后第二次成功
- **WHEN** 第一次请求返回 429、第二次返回 200 且响应合法
- **THEN** 日志含一条 `model/retry`，run 以退出码 0 结束

#### Scenario: 两次都 500
- **WHEN** 两次请求都返回 500
- **THEN** 日志含一条 `model/retry` 与一条 `error/model`（`code: PROVIDER_HTTP_STATUS`），`turn/end` 的 `stop_reason` 为 `PROVIDER_ERROR`，退出码为 1

#### Scenario: 400 不重试
- **WHEN** 请求返回 400
- **THEN** 日志里没有 `model/retry`，`error/model` 的 `code` 为 `PROVIDER_HTTP_STATUS`，退出码为 1

#### Scenario: 缺密钥的 401 不重试
- **WHEN** 密钥环境变量未设因而请求不带鉴权头，服务端返回 401
- **THEN** 日志里没有 `model/retry`，`error/model` 的 `code` 为 `PROVIDER_HTTP_STATUS`，退出码为 1

#### Scenario: 首 delta 之后不重试
- **WHEN** 流式响应已经发出至少一个 delta 后连接中断
- **THEN** 不写 `model/retry`，不重发请求，该步以 `PROVIDER_ERROR` 收尾

### Requirement: 超时、连接失败与取消是失败结果
系统 SHALL 在请求超时、连接层失败或取消信号已置位时停止请求。模型请求的超时 SHALL 是 120 秒（决策 15 锁定的数值；实现常量，MUST NOT 有命令行开关）。超时 SHALL 塌成 `error/model`（`code: PROVIDER_TIMEOUT`）；连接层失败（无法建立请求，例如端点没在监听）SHALL 塌成 `error/model`（`code: PROVIDER_TRANSPORT`）且 MUST NOT 重试；取消信号已置位时 MUST NOT 再发出新的请求，此时 SHALL 返回 `code: PROVIDER_ABORTED` 的失败结果而不是异常。

#### Scenario: 超时不抛异常
- **WHEN** 请求超时
- **THEN** 日志写 `error/model`（`code: PROVIDER_TIMEOUT`）与 `turn/end`（`stop_reason: PROVIDER_ERROR`），退出码为 1，进程没有未捕获异常

#### Scenario: 端点没在监听
- **WHEN** 请求无法建立连接
- **THEN** 日志写 `error/model`（`code: PROVIDER_TRANSPORT`），退出码为 1，且没有 `model/retry`

#### Scenario: 取消之后不再请求
- **WHEN** 取消信号在某一步被置位
- **THEN** 该 session 之后没有任何新的模型请求发出
- **AND** `generate` 返回 `code: PROVIDER_ABORTED` 的失败结果（M3 的取消落在派发段，`generate` 在它之前，因此内核仍没有路径在 `generate` 期间置位该信号；这条只在 provider 侧兜住）

#### Scenario: 超时数值是 120 秒且没有开关
- **WHEN** 检查 provider 的超时配置与 CLI 的参数表
- **THEN** 模型请求的超时是 120 秒，且 `minihns run` 没有任何改变它的参数

### Requirement: 上下文超限的回复是溢出结果
当真实 provider 返回 4xx（429 除外，它走既有的重试）且响应 JSON 里的错误对象指向「提示词装不进上下文」时，系统 SHALL 产出 `code: PROVIDER_CONTEXT_OVERFLOW` 的失败结果：MUST NOT 为它重试（它不是 429 也不是 5xx），MUST NOT 塌成 `PROVIDER_HTTP_STATUS`。指向它有两种形状：错误对象的 `code` 为 `context_length_exceeded`；或错误对象的 `message` 含固定短语表里的某一条（大小写不敏感）。两者都不指向时仍按既有的「状态码不可接受」路径走；塌成溢出只发生在不可重试的 4xx，5xx 与 429 的正文里恰好出现短语表里的话时 MUST NOT 塌成溢出。

#### Scenario: 上下文超限的 400 不重试
- **WHEN** 假端点对一次请求返回 400 且 `error.code` 为 `context_length_exceeded`
- **THEN** `generate` 返回 `code: PROVIDER_CONTEXT_OVERFLOW` 的失败结果，且没有任何 `model/retry` 记录

#### Scenario: 413 报同一个 code 也塌成溢出
- **WHEN** 假端点返回 413 且 `error.code` 为 `context_length_exceeded`
- **THEN** `generate` 返回 `code: PROVIDER_CONTEXT_OVERFLOW` 的失败结果，且没有任何 `model/retry` 记录

#### Scenario: 正文说装不下时也塌成溢出
- **WHEN** 假端点返回 400、错误对象没有 `code`，但 `message` 是 `prompt (222233 tokens) leaves no room to answer in the context (196608); requests are never truncated`
- **THEN** `generate` 返回 `code: PROVIDER_CONTEXT_OVERFLOW` 的失败结果，且没有任何 `model/retry` 记录

#### Scenario: 其它 400 仍走既有路径
- **WHEN** 假端点返回 400 且 `error.code` 是别的值（例如 `invalid_request_error`）、`error.message` 不含固定短语表里的任何一条
- **THEN** `generate` 返回 `code: PROVIDER_HTTP_STATUS` 的失败结果

#### Scenario: 500 的正文里恰好有短语表里的话仍走既有路径
- **WHEN** 假端点两次都返回 500 且 `error.message` 含 `context length exceeded`
- **THEN** `generate` 返回 `code: PROVIDER_HTTP_STATUS` 的失败结果，且恰有一条重试

#### Scenario: 429 的正文里恰好有短语表里的话仍走既有路径
- **WHEN** 假端点两次都返回 429 且 `error.message` 含 `prompt is too long`
- **THEN** `generate` 返回 `code: PROVIDER_HTTP_STATUS` 的失败结果，且恰有一条重试

### Requirement: 失败结果带上提供方说的那句话
当一次模型请求得到 4xx 或 5xx 的回复时，失败结果的 `detail` SHALL 同时含状态码与响应正文的有界摘要：单行（换行压成空格）、整条至多 200 字符、取自响应 JSON 里错误对象的 `message`（取不到时取正文本身），正文为空或读不出时只有状态码。该摘要 SHALL 写进 `error/model` 的 payload，也 SHALL NOT 改变失败结果的 `code`。

#### Scenario: 正文里那句话进 detail
- **WHEN** 假端点返回 400 且响应 JSON 是 `{"error": {"type": "invalid_request_error", "message": "prompt leaves no room to answer"}}`
- **THEN** 失败结果的 `detail` 含 `HTTP 400` 与 `prompt leaves no room to answer`

#### Scenario: 正文不是 JSON 时取正文本身
- **WHEN** 假端点返回 502 且正文是一段以 `<` 开头的 HTML
- **THEN** 失败结果的 `detail` 含 `HTTP 502` 与该正文的开头，且不超过 200 字符

#### Scenario: 空正文不制造空话
- **WHEN** 假端点返回 400 且正文为空
- **THEN** 失败结果的 `detail` 就是 `HTTP 400`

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

### Requirement: 流式读取中断是失败结果

流式响应在 `[DONE]` 之前断开（连接错误、超时、取消）SHALL 塌成失败结果，而不是抛出未捕获异常；已经交给 sink 的增量不补、不改写日志。取消 SHALL 照常由步循环写 `error/abort` / `turn/end(ABORTED)`。

#### Scenario: 流中断
- **WHEN** 假端点在第一个 delta 后关闭连接
- **THEN** `generate` 返回 `PROVIDER_ERROR` 结果，`model/response` 不出现，日志里没有半条 `model/response`

#### Scenario: 流式调用被取消
- **WHEN** 流式读取期间取消事件置位
- **THEN** 适配器停止读流，该步以 `ABORTED` 收尾，不写 `model/response`

### Requirement: 适配器把 reasoning 解析成独立的块与 sink

OpenAI 兼容适配器 SHALL 从响应的 `reasoning_content` / `reasoning` 字段构造 `ReasoningBlock`，与 `TextBlock`、`ToolCallBlock` 按 provider 给出的顺序组成 `blocks`；`AssistantTurn.content` 与 `tool_calls` 仍是投影，`blocks` 是真相。流式时 reasoning 增量 SHALL 走独立的 reasoning sink（`(step_id, index, text)`），MUST NOT 混进正文 sink。

`usage.completion_tokens_details.reasoning_tokens` 或顶层 `reasoning_tokens` SHALL 解析进 `Usage.reasoning_tokens`，它是 `output_tokens` 的子集、不重复计；缺失按 0。

#### Scenario: 非流式响应带 reasoning

- **WHEN** 响应体含 `reasoning_content: "先想"` 与非空 `content`
- **THEN** `blocks` 依次是 reasoning、text；`content` 等于正文；`usage.reasoning_tokens` 取自 details

#### Scenario: 思考与正文分流

- **WHEN** 流式响应交错给出 reasoning 与正文片段
- **THEN** 正文 sink 只收到正文、reasoning sink 只收到 reasoning，两条流都按 step_id 归属

#### Scenario: 流式思考只带 `reasoning` 字段（OpenRouter 归一）

- **WHEN** 流式 delta 里只有 `reasoning`（无 `reasoning_content`），随后才给 `content`
- **THEN** reasoning sink 照常收到增量、`blocks` 里是 reasoning → text，正文流不受影响

