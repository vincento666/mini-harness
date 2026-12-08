# session-stream：设计

## 1. 形状（D1）

新增 `src/mini_harness/session/stream.py`：

```python
ChunkType = Literal[
    "block-start", "text-delta", "reasoning-delta", "tool-call-delta", "block-end"
]

@dataclass(frozen=True)
class StreamChunk:
    type: ChunkType
    step_id: str
    block_index: int
    kind: str = ""          # block-start: "reasoning" | "text" | "tool-call"
    text: str = ""
    index: int = 0          # tool-call-delta: wire tool_calls[].index
    legacy_index: int = 0   # text/reasoning-delta: 兼容 delta 帧的每步序号
    call_id: str = ""
    name: str = ""
    fragment: str = ""

    def payload(self) -> dict[str, object]:
        """按类型只带该类型的键；ephemeral 帧的 data。"""
```

`payload()` 的键集（固定，不出现空占位键）：

- `block-start`：`{type, step_id, block_index, kind}`；`kind == "tool-call"` 时另带
  `call_id`、`name`（首见值，可能为空串）。
- `text-delta` / `reasoning-delta`：`{type, step_id, block_index, text}`。
- `tool-call-delta`：`{type, step_id, block_index, index, call_id, name, fragment}`。
- `block-end`：`{type, step_id, block_index}`。

`legacy_index` 只给 SSE 编码层派生 `model/delta` / `reasoning/delta` 用，不写进
`model/chunk` 的 `data`。它由生产者按步计数（正文用本地计数器，思考沿用 provider 传来的
`reasoning_index`），因此所有订阅者看到同一序号，中途连接的客户端不会从 0 重来。

- `SessionStream`：
  - `add_consumer(consumer)`：终端渲染器这类进程内消费者，`publish` 时逐个 `await`。
  - `subscribe()` / `unsubscribe(queue)`：给 SSE 连接用的 `asyncio.Queue[StreamChunk]`，上限 256；满则丢最旧，不反压 provider。
  - `async publish(chunk)`：先 `await` 进程内消费者，再向所有队列 `put_nowait`。
- `ChunkProducer(stream, step_id)`：把 provider 的三条 sink 收敛成 chunk。
  - 每步一个，块号从 0 起；`close()` 幂等。
  - `async text(text)` / `async reasoning(index, text)` / `async tool(index, call_id, name, fragment)` / `async close()`。
- `SessionEnv`：删 `on_delta` / `on_reasoning` / `on_tool_delta`，加 `stream: SessionStream | None = None`；`on_step_end` 保留。
- `run_session(...)` 与 `_await_session(...)`：三个 sink 参数换成 `stream`。
- 不新增错误 code、事件类型或日志字段。

## 2. 机制（D2）

### 2.1 生产者

步循环在 `provider.generate(...)` 之前建 `ChunkProducer`，把三条 provider sink 包成：

- `text`：记 `capture.text`、置 `DeltaState.streamed_any` / `first_delta_at`、转发 `producer.text`；
- `reasoning`：记 `capture.reasoning`、置同样的 streaming 事实、转发 `producer.reasoning`；
- `tool`：只转发 `producer.tool`，不写 `_StepCapture`、不置 `streamed_any`、不写 `first_delta_at`（与 tool-args-streaming 的既有语义一致）。

`env.stream is None` 时仍保持现在的「不装 sink」，provider 走非流式路径。`env.stream` 非空但无消费者（`run --events jsonl --stream`）时仍装 sink，保留 durable 的首 token 事实。

`producer.close()` 放在「provider 调用 + 溢出重试」的 `finally` 里：成功、`ProviderFailure`、取消提前返回都会关块；关块只发 `block-end`，不补任何 delta。

### 2.2 块生命周期

- `text-delta`：当前块不是 text → 先关当前 text/reasoning 块（若有），开新 text 块并发 `block-start(kind=text)`；再发 `text-delta`。
- `reasoning-delta`：同理，kind 为 `reasoning`。
- `tool-call-delta`：该 wire `index` 首次出现 → 关当前 text/reasoning 块，分配新块并发 `block-start(kind=tool-call, call_id, name)`；之后同一 index 的片段都进这个块。工具块彼此可同时开着，直到 `close()`。
- `close()`：按分配顺序给所有未关块发 `block-end`；幂等。正常、失败、取消三条路都走它。`block-end` 只表示该块不再增长，不表示成功；失败与取消由 durable `error/abort` 或 interrupted `model/response` 区分，壳 MUST NOT 仅凭 `block-end` 把块当成功定稿。
- 空 text / reasoning 片段：不开块、不发 chunk，也不发兼容 delta 帧（空增量没有可显示的内容；`streamed_any` / `first_delta_at` 仍只在非空片段时置位）。空 tool 片段在块已存在时照发（DSH 的空片段语义）。
- 没流过任何 delta 的步没有 chunk；步末回退仍由 `on_step_end` 负责，不伪造 chunk。

### 2.3 入口接线

- `chat --stream`：`stream = SessionStream()`，`stream.add_consumer(renderer.chunk)`；`env.stream = stream`；保留 `env.on_step_end = renderer.on_step_end` 与 `log.subscribe(_tool_observer(renderer))`。`chat --no-stream` MUST 保持 `env.stream = None`（不装 sink），日志形状与现在逐点相同。
- `run --stream`：与 chat 同一份 renderer / consumer / tool observer；会话收尾后 `renderer.finish_turn()`。`run --stream --events jsonl` 只建空 `SessionStream()`，不装 renderer / observer，stdout 仍只有 durable 日志。
- `run`（不带 `--stream`）：`env.stream = None`，行为逐点不变。
- `host`：`HostSession` 新增 `stream: SessionStream`（`create_session` 创建）；`env.stream = handle.stream`；删 `publish_delta` / `publish_reasoning` / `delta_indexes` / `reasoning_indexes`。SSE 连接同时订阅 durable 事件队列与 chunk 队列。
- `serve --stream`：创建 `SessionStream` 并交给 `ServeServer`；`ServeServer` 改为像 host 一样订阅**进程内 `EventLog`**（`prepared.log.subscribe`），不再只靠文件轮询，从而保证「先写 `model/request` 再冲刷 chunk、再写 `model/response`」的因果顺序。先到的客户端仍从文件 backlog 补 durable 帧。不带 `--stream` 时 `env.stream = None`，`ServeServer` 保留现有 `LogTail` 轮询路径，帧序列与现在逐点相同。

### 2.4 帧编码与冲刷（host / serve 共用）

`cli/serve.py` 里提供共用的：

```python
def chunk_frame(chunk: StreamChunk) -> bytes: ...       # event: model/chunk，无 id
class DeltaProjection:                                   # 兼容帧编码，不持有计数
    def frames(self, chunk: StreamChunk) -> list[bytes]  # 0-2 帧：旧 delta + chunk
class StreamPump:
    def drain_chunks(self) -> list[bytes]
    def frames_before(self, record: EventRecord) -> list[bytes]
```

- `text-delta`：先 `model/delta {step_id, index, text}`（`index` 取 chunk 的 `legacy_index`），再 `model/chunk {type:"text-delta", step_id, block_index, text}`。
- `reasoning-delta`：先 `reasoning/delta {step_id, index, text, kind:"reasoning"}`（`kind` 是既有字段；`index` 取 chunk 的 `legacy_index`），再 `model/chunk` 同形。
- `tool-call-delta` / `block-start` / `block-end`：只有 `model/chunk`。
- 冲刷顺序：pump 只在某一步的 durable `model/request` 写出之后才冲刷该步的 chunk；写 `model/response` 之前先把队列里所有 chunk 写掉。因为 chunk 是 provider 调用期间产生的，而 `model/request` 在其之前落盘，进程内订阅保证 chunk 不会跑到 `model/request` 之前。
- `stream/end` 不变：host 在主动终止时发；`serve --stream` 在会话收尾时发 `{reason:"session_ended"}`，再结束响应；`serve` 的 `stream/end(reason=error, code=LOG_UNREADABLE)` 在两种模式下都保留。
- `model/chunk` 无 `id`、不落日志、不参与游标；`snapshot` 不补 chunk。

## 3. 语义（D3）

- chunk 是 ephemeral：日志零写入，`replay` / `fold` / `snapshot` 逐点不变。
- `block_index` 以步为作用域，从 0 单调递增；`block-start` 与 `block-end` 一一配对。
- `text-delta` / `reasoning-delta` 的 `block_index` 是块号；`tool-call-delta` 另有 `index`（wire `tool_calls[].index`），两者不同。
- 兼容帧的 `index` 口径与今天相同：`model/delta` 是该步正文增量序号，`reasoning/delta` 是该步思考增量序号；两者由生产者在会话级计数（`legacy_index`），中途连接的客户端不会从 0 重来。
- 同一会话的 chunk 广播给该会话所有 SSE 订阅者；不跨会话、不跨子会话。
- **工具 `call_id` 晚到**：`block-start` 与首个 `tool-call-delta` 用当时已知的 `call_id` / `name`（可能为空串）；后续 delta 带该 index 到此刻的累积值。客户端 MUST 按 `(step_id, block_index)` 关联块，`tool/call` 到达后按 `tool_call_id` 覆盖。首片段无 `call_id` 时终端渲染器沿用既有规则（不开行，`tool/call` 打完整规范行）。
- **丢帧**：chunk 队列满时丢最旧。客户端 MUST 忽略没有对应 `block-start` 的 delta，并以 `model/response` 为最终真相；丢帧 MUST NOT 影响 durable 日志、`replay` 或 `tool/call`。
- `/health.features` 变为 `["delta", "chunks"]`；只认 `delta` 的旧客户端继续读兼容帧，新客户端读 `model/chunk` 并忽略兼容帧。
- 未知 chunk 类型客户端应忽略；本 change 只发五种。
- `SessionStream` 在 P2 只承载 ephemeral 路；P3 `durable-stream-chunks` 在同一订阅点上追加 durable 路，类名与入口接线不变（本 change 不预埋 durable 字段）。

## 4. 面（D4）

- 人机面：chat/run 终端由同一 renderer 消费 chunk；host/serve 由 SSE 消费。
- 日志面：零新增、零改写；`model/response.blocks` 仍是唯一 durable 真相。
- 模型面：provider 协议不变；adapter 不改。
- 壳面：收到 chunk 可按 `(step_id, block_index)` 建 provisional 块，`tool/call` 到达时按 `tool_call_id` 覆盖。

## 5. 资源与约束（D5）

- 每条正文/思考/工具片段最多产生一条 chunk（外加块边界的 1-2 条）；与现有增量同阶。
- chunk 队列上限 256（沿用 `DELTA_QUEUE_MAX`），满则丢最旧；不反压 provider、不影响 durable。
- 丢帧的可见后果由客户端契约收口：没有 `block-start` 的 delta 忽略，`model/response` 定稿；
  服务端不修补、不回放。durable 队列满仍按 `slow_consumer` 断开。
- 不新增预算、超时、并发或截断。

## 6. Seam 与测试策略（D6）

- **seam ①（回合循环）**：用测试内 `SessionStream` + 记录 consumer 断言 chunk 序列与块生命周期；覆盖 text / reasoning / tool 交错、空片段、取消与 `ProviderFailure` 的 `block-end`、`streamed_any` 不被工具片段污染、`legacy_index` 按步递增。
- **seam ⑥（CLI 黑盒）**：
  1. 同一 fixture：`run --events jsonl --stream`、`serve`、`host` 的日志事件类型/载荷相等；比较时排除整条 `session/start`（`prompt` / `capabilities` / `components` 天然不同）并把 `model/response.first_token_ms` 归一化。
  2. `host` SSE 在 `tool/call` 之前出现 `model/chunk`（`tool-call-delta`），`data` 键集与值逐项等于 fixture 片段；日志无 chunk。
  3. `serve --stream` 与 host 同 fixture 的帧序列（event 名 + data）相等，直到 `stream/end`；同样排除 `session/start` 与 `first_token_ms`。
  4. `serve` 不带 `--stream` 的帧数与日志行数仍相等、无 `model/delta` / `reasoning/delta` / `model/chunk`；`stream/end(error)` 既有行为不变。
  5. `run --stream` 与 `chat --stream` 同 fixture 的 stderr 工具行/思考行与 stdout 正文一致；`run --stream` 出现 `[tool]` 行；`chat --no-stream` 的 `model/response.streamed` 仍为 `false`。
  6. 旧客户端：`model/delta` / `reasoning/delta` 帧仍在、无 `id`；第二个客户端中途连接时 `model/delta.index` 不从头开始。
  7. `replay` 与不带流式的同内容日志逐点相同；日志里没有 chunk。
- 不新增 seam。

## 7. 坏法清单（变异种子）

1. chunk 写进日志或新增事件类型。
2. `model/chunk` 帧带 `id`，或参与 `Last-Event-ID`。
3. 没有 `block-start` / `block-end`，或只在第一步发。
4. host 不发 `tool-call-delta` 的 `model/chunk`。
5. 兼容 delta 不再发（直接删旧帧）。
6. `serve` 默认也发 chunk。
7. host 与 serve 的冲刷顺序不同（chunk 落在 `model/response` 之后，或跑到 `model/request` 之前）。
8. `run --stream` 不装 tool observer。
9. 空 text/reasoning 片段也开块。
10. 取消/失败路径不发 `block-end`，或补发伪 delta。
11. 兼容帧的 `legacy_index` 每连接从 0 重来（第二个客户端中途连接时序号回退）。
12. 首片段无 `call_id` 时不开块 / 后续不更新，导致块与 `tool/call` 无法关联。
13. 丢帧后客户端把孤儿 delta 当完整块（服务端契约未写、测试未钉）。
14. chunk 队列满时抛错、阻塞 provider，或让 durable 日志/`tool/call` 少一条。

## 8. 已知会变红的断言

- `SessionEnv(... on_delta=... / on_reasoning=... / on_tool_delta=...)` 与 `run_session(...)`
  的调用点：改成 `stream=` + 记录 consumer。用 `grep -rn "on_delta=\\|on_reasoning=\\|on_tool_delta=" tests`
  枚举（含 provider 测试；只改真正经 `SessionEnv` / `run_session` 的那些）。
- `test_cli_host.py` 的 health 精确字典 `features: ["delta"]`：改 `["delta", "chunks"]`。
- `tests/test_cli_chat.py:1878 test_run_stream_does_not_show_tool_argument_fragments`：本
  change 让 `run --stream` 显示工具片段，这条要按新语义改（或删掉并换成「run 与 chat 一致」）。
- 其它断言 `run --stream` stderr 只有 `[answer]` / `[thinking]` 的用例：带工具的 fixture 会新增
  `[tool]` 行。
- `serve` 的既有「帧数 = 日志行数」判据只在默认（不带 `--stream`）下继续成立。
- `chat --no-stream` 的 `model/response.streamed == false` 判据必须保持绿。

## 9. DSH 对齐

本机无一手 checkout；沿用 `docs/verification/tool-args-streaming-dsh-review.md` 里已核对过的
`types.ts:291-303` / `translate.ts:152-170` 作为二手索引，不声称已对齐。十项结论见
`docs/verification/session-stream-dsh-review.md`：

- 形状：`simplified`（同名五类，但字段集与 durable 兄弟不同；`step_id` / `block_index` 为 mini 扩展）。
- 机制：`simplified`（provider 三 sink + 会话层适配，块边界由适配器推断）。
- 语义：`simplified`（空片段与 `name` 缺省可对上；失败/取消也发 `block-end` 是 mini 自定）。
- 不变量 / 信任：`aligned`（日志唯一真源未被放宽；无新授权点）。
- 面 / 失败 / 组合 / 资源：`simplified`（无工具摘要、无 runtime 归一化、订阅点更简单、256 队列上限）。
- 回放：`deferred`（P3 durable；此前 `features.chunks` 只承诺 ephemeral，不承诺可回放）。
