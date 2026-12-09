# Spec Delta

## MODIFIED Requirements

### Requirement: 会话层产生统一的 ephemeral chunk

系统 SHALL 提供 `StreamChunk`，类型为 `block-start` / `text-delta` / `reasoning-delta` / `tool-call-delta` / `block-end`，公共字段含 `step_id` 与 `block_index`。chunk SHALL 在步循环里由 provider 的正文、思考、工具参数三条 sink 统一产生；非流式入口（`chat --no-stream`、`run` 默认、`run --events jsonl` 不带 `--stream`、`serve` 默认、子会话及其它未安装 sink 的入口）MUST NOT 写进事件日志、MUST NOT 改变 `model/response` 的载荷或 `fold` / `replay` 的结果。流式入口（`chat --stream`、`run --stream` 含 `--events jsonl --stream`、`serve --stream`、`host`）SHALL 在同一个 `SessionStream` 上把每个 chunk 额外写成一条 `assistant/chunk` durable 记录（见 `event-log`）；chunk 的语义、块生命周期与 `payload()` 键集不因落盘而改变。溢出恢复只允许在本次 attempt 没有产生任何 chunk 时重试；已产生 chunk（含工具参数片段）后仍报溢出 SHALL 按失败收尾、MUST NOT 发起第二次 `generate`。

`block_index` SHALL 以步为作用域从 0 单调递增；正常收尾（成功、失败、取消）且日志可写时，每个 `block-start` SHALL 有配对的 `block-end`；chunk 追加失败或进程被硬杀时允许孤儿 `block-start`，客户端 MUST 以 `model/response` / `error/*` 校正。`block-start.kind` SHALL 是 `reasoning` / `text` / `tool-call` 之一；`tool-call-delta` 另带 wire 的 `tool_calls[].index`、`call_id`、`name` 与 `fragment`，`block_index` 与 wire `index` MUST NOT 混用。空正文/思考片段 MUST NOT 开块；空工具片段在块已存在时 SHALL 照发。

`assistant/chunk` 的 `payload` 键集 SHALL 按类型固定（与 P2 `model/chunk` 的 `data` 同形；`model/chunk` 帧在 P3 删除，仅作形状基准）：`block-start` 是 `{type, step_id, block_index, kind}`，`kind == "tool-call"` 时另带 `call_id` 与 `name`；`text-delta` / `reasoning-delta` 是 `{type, step_id, block_index, text}`；`tool-call-delta` 是 `{type, step_id, block_index, index, call_id, name, fragment}`；`block-end` 是 `{type, step_id, block_index}`。MUST NOT 出现该类型以外的空占位键；`legacy_index` MUST NOT 进 payload。

#### Scenario: 正文与思考各自成块

- **WHEN** provider 依次产生 reasoning 片段 `想` 与正文片段 `答`
- **THEN** chunk 序列是 `block-start(kind=reasoning)`、`reasoning-delta(想)`、`block-end`、`block-start(kind=text)`、`text-delta(答)`、`block-end`，`block_index` 依次递增

#### Scenario: 工具片段在正文之后

- **WHEN** provider 先产生正文片段，再产生 wire index 0 的工具参数片段
- **THEN** 先有关闭 text 块的 `block-end`，再有 `block-start(kind="tool-call", block_index=N, call_id=..., name=...)` 与随后 `tool-call-delta(index=0, ...)`；该步的 `assistant/chunk` 记录按同一序列出现

#### Scenario: 空片段不开块

- **WHEN** provider 只发送空的正文或思考片段
- **THEN** 没有对应的 `block-start`、`text-delta` / `reasoning-delta`，也没有兼容 `model/delta` / `reasoning/delta` 帧，日志里没有该 chunk；`model/response.streamed` 仍为 `false`

#### Scenario: 取消或失败也收块

- **WHEN** 一步在 provider 返回失败或用户取消时结束，且日志可写
- **THEN** 已经开过的块都收到 `block-end`（流式入口另有对应的 durable 记录）；没有为未到的内容补发 delta

#### Scenario: 产生 chunk 后不重试

- **WHEN** 一次 `provider.generate` 已经产生至少一个 chunk（正文、思考或工具参数），随后返回上下文溢出
- **THEN** 该步不再发起第二次 `generate`，按失败收尾；日志里没有两次 attempt 混进同一个块

#### Scenario: 写失败允许孤儿块

- **WHEN** chunk 追加在某个 `block-start` 之后失败，或进程被硬杀
- **THEN** 允许该块没有 durable `block-end`；客户端以 `model/response` / `error/*` 校正，不把孤儿块当成功

#### Scenario: 非流式入口的日志逐点不变

- **WHEN** `chat --no-stream`、`run` 默认或 `serve` 默认跑完一步
- **THEN** 日志里没有任何 `assistant/chunk` 记录，事件类型与载荷与加本能力之前逐点相同

### Requirement: 四个入口消费同一条流

`chat --stream`、`run --stream`、`serve --stream` 与 `host` SHALL 消费同一个 `SessionStream`；入口 MUST NOT 各自安装 `on_delta` / `on_reasoning` / `on_tool_delta`。`chat --stream` 与 `run --stream` SHALL 共用同一套终端渲染器与 tool observer：正文写 stdout，思考与工具行写 stderr，`run --stream` MUST 出现与 `chat --stream` 同形的 `[tool]` 行。流式入口 SHALL 用同一套 durable sink 把 chunk 写进日志；host 与 `serve --stream` SHALL 共用同一套 SSE 帧编码与冲刷顺序。

`chat --no-stream`、`run` 不带 `--stream`、`serve` 不带 `--stream`、以及 `run --events jsonl`（不带 `--stream`）的 stdout MUST 与加本能力之前逐点相同；`run --events jsonl --stream` 的 stdout 仍只出 durable 日志（现在包含 `assistant/chunk`）。`chat --no-stream` MUST 保持 `model/response.streamed == false` 且日志里没有 chunk。

#### Scenario: run 与 chat 的工具行一致

- **WHEN** 同一份带工具调用片段的 fixture 分别跑 `run --stream` 与 `chat --stream`
- **THEN** 两者的 stderr 都出现 `[tool]` 参数行与结果行，内容与顺序一致；stdout 正文一致

#### Scenario: 默认入口不变

- **WHEN** `chat` 带 `--no-stream`、`run` 不带 `--stream`、`serve` 不带 `--stream`
- **THEN** 日志、stdout 与帧序列与加本能力之前逐点相同，没有 `assistant/chunk` 记录，`model/response.streamed` 仍为 `false`

#### Scenario: 工具片段不污染流式事实

- **WHEN** 一步只收到工具参数片段
- **THEN** `model/response.streamed` 仍为 `false`、`first_token_ms` 仍为 `null`；工具片段不算正文或思考增量

#### Scenario: 工具 call_id 晚到

- **WHEN** 某工具 index 的首个片段没有 `call_id`，后续片段才带上
- **THEN** `block-start` 与首个 `tool-call-delta` 的 `call_id` 是空串，后续 delta 带累积值；块仍按 `(step_id, block_index)` 可关联，`tool/call` 到达后按 `tool_call_id` 覆盖

#### Scenario: 丢帧不影响 durable

- **WHEN** chunk 队列满且订阅者很慢
- **THEN** 服务端丢最旧的 chunk 队列项、队列不超过上限且不抛错；已写的 `assistant/chunk` 记录、durable 日志、`tool/call`、`model/response` 与后续 chunk 不受影响

### Requirement: host 与 serve 的 ephemeral chunk 帧

（需求标题是历史名；P3 起 chunk 是 durable 记录，语义以本段为准。）host 与 `serve --stream` SHALL 把流式 chunk 作为 durable `assistant/chunk` 帧输出：`event` 是 `assistant/chunk`、`id` 是该记录的 `seq`、`data` 是整行记录的 JSON，参与 `?from=` / `Last-Event-ID` 游标。写一条 durable 记录之前 SHALL 先写掉已排队的兼容 delta 帧，保证正文/思考增量出现在最终 `model/response` 之前。`serve --stream` 在会话收尾时 SHALL 先发 `stream/end`（`reason=session_ended`）再结束响应。

host SHALL 继续发既有的 `model/delta` / `reasoning/delta` 兼容帧，并由 chunk 派生：`model/delta` 的 `data` 是 `{step_id, index, text}`，`reasoning/delta` 是 `{step_id, index, text, kind:"reasoning"}`（`kind` 是既有字段）。这些兼容帧 MUST NOT 带 `id`、MUST NOT 落日志、MUST NOT 在重连时重放。P3 起 MUST NOT 再发 `model/chunk` 帧。`/health` 的 `features` SHALL 仍为 `["delta", "chunks"]`，但 `chunks` 的含义是「日志有 `assistant/chunk`、可按 `seq` 回放」。`serve` 不带 `--stream` 时 MUST NOT 发 `model/delta` / `reasoning/delta`，也 MUST NOT 有 `assistant/chunk` 记录；既有的 `stream/end(reason=error, code=LOG_UNREADABLE)` 终止帧不变。

#### Scenario: host 在 tool/call 之前回放工具片段

- **WHEN** 同一 fixture 产生工具参数片段并最终落盘 `tool/call`
- **THEN** SSE 在 `tool/call` 之前出现 `assistant/chunk`（`tool-call-delta`），`data` 的键集与值逐项等于 provider 片段；该帧带 `id`

#### Scenario: serve --stream 与 host 帧序列相等

- **WHEN** 同一 fixture 分别跑 `serve --stream` 与 host，并从会话开头读到收尾
- **THEN** 两边的 durable 帧（含 `assistant/chunk`）与兼容 delta 帧按 event 名与 data 逐项相等，直到 `stream/end`；比较使用既有归一化投影（排除 `session/start`、`user/message`、`context/assembled`、`model/request.tools` 与 `seq` / `ts` / `session_id`，归一化 `first_token_ms`）

#### Scenario: 兼容帧仍在且无 id

- **WHEN** 客户端只认 `model/delta` / `reasoning/delta`
- **THEN** 这些帧仍按原载荷出现（`reasoning/delta` 带 `kind:"reasoning"`），且都没有 `id`；只认 chunk 的客户端可忽略它们

#### Scenario: 第二个客户端不重头编号

- **WHEN** 第一个客户端已收到若干 `model/delta` 后，第二个客户端中途连接
- **THEN** 第二个客户端后续看到的是会话级 `index`（如 5、6），不是从 0 重来

#### Scenario: chunk 走游标

- **WHEN** 客户端收到 `assistant/chunk` 后带 `Last-Event-ID: n` 重连
- **THEN** 重连补发 `seq > n` 的记录，包括断开期间的 `assistant/chunk`，且每条恰好一次；兼容 delta 帧不重放

#### Scenario: 不再发 model/chunk

- **WHEN** 一次 host 或 `serve --stream` 会话产生增量
- **THEN** 事件流里没有 `event: model/chunk`；chunk 只以 `assistant/chunk` 的 durable 帧出现

### Requirement: 入口对齐

同一份 fixture 下，四个流式入口 SHALL 产生相同的日志事件类型与载荷；比较时 SHALL 逐条比 `(type, payload)`，不比较信封 `seq` / `ts` / `session_id`，并 SHALL 排除入口派生差异：整条 `session/start`（`entry` / `prompt` / `capabilities` / `components` / `tools` 天然不同）、`user/message`（host 由人发消息、run/serve 的 prompt 在 `session/start` 里）、`context/assembled` 的系统提示与 `header_fingerprint`、`model/request.tools`（host 多挂 `present` / `ask_user` 两个宿主工具）；并把 `model/response.first_token_ms` 归一化（它是每 run 的单调时钟值）。除这些入口派生项外，durable 事件（含 `assistant/chunk`）SHALL 逐项相同。`run --events jsonl --stream` 的记录 SHALL 与 host 的 durable 帧逐字段相等（同样归一化上述项）。`serve --stream` 与 host 的帧序列 SHALL 相等（允许 host 的 `snapshot` / `session/projection` 仅在对应请求下出现）。非流式入口不在「四入口对齐」的范围内：它们没有 chunk，其余事件仍与同一 fixture 的流式日志排除 chunk 后一致。

#### Scenario: 四个流式入口的日志一致

- **WHEN** 同一 fixture 分别经 `run --stream --events jsonl`、`chat --stream`、`serve --stream`、`host` 跑完同样的一轮
- **THEN** 四份日志的事件类型与载荷排除上述入口派生项后逐点相同，且 `assistant/chunk` 序列逐项相同

#### Scenario: 非流式日志没有 chunk

- **WHEN** 同一 fixture 经 `chat --no-stream` 或 `run` 默认跑完
- **THEN** 日志里没有 `assistant/chunk`，其余事件与同 fixture 的流式日志排除 chunk 后逐点相同
