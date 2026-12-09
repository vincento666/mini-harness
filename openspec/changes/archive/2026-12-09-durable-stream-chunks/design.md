# durable-stream-chunks：设计

## 1. 形状（D1）

### 1.1 durable 记录

新增事件类型 `assistant/chunk`。每条记录的 `payload` **就是** `StreamChunk.payload()` 的返回值：

```json
{"schema_version":2,"type":"assistant/chunk","session_id":"…","seq":17,"ts":"…",
 "payload":{"type":"text-delta","step_id":"t3","block_index":1,"text":"你"}}
```

- 公共信封沿用 `EventRecord`（`schema_version` / `type` / `session_id` / `seq` / `ts` / `payload`）。
- `payload.type` 是 chunk 类型（`block-start` / `text-delta` / `reasoning-delta` / `tool-call-delta` / `block-end`）；外层 `type` 恒为 `assistant/chunk`。
- 键集与 P2 的 `model/chunk` data **逐键相同**；`legacy_index` 仍不进 payload。
- 一条记录一个 chunk；不打包、不合并、不截断。

### 1.2 `SessionStream` 的 durable sink

```python
ChunkSink = Callable[[StreamChunk], EventRecord | LogWriteFailure]

class SessionStream:
    def __init__(self, durable: ChunkSink | None = None) -> None: ...
    @property
    def write_failure(self) -> LogWriteFailure | None: ...
    async def publish(self, chunk: StreamChunk) -> None:
        # 1) durable 追加（若有）；失败则记住首个失败并停用 sink
        # 2) 依次 await 进程内消费者
        # 3) 向每条 SSE 连接队列 put_nowait（满丢最旧）
```

- `durable=None` 时行为与 P2 逐点相同（非流式入口、纯内存测试）。
- 第一个 `LogWriteFailure` 存进 `write_failure`，并把 `_durable` 置空（后续 chunk 不再尝试写）；**不抛异常**（不变量 B）。
- 追加在消费者与队列之前：SSE 的 durable 记录由 `EventLog` observer 同步推入，顺序天然在 `model/request` 之后。

### 1.3 入口接线

| 入口 | `SessionStream` | durable sink |
|---|---|---|
| `chat --stream` | 建 | `prepared.log.append("assistant/chunk", …)` |
| `chat --no-stream` | `None` | 无 |
| `run --stream`（含 `--events jsonl --stream`） | 建 | 同上 |
| `run` 默认 | `None` | 无 |
| `run --events jsonl`（无 `--stream`） | `None` | 无 |
| `serve --stream` | 建 | 同上 |
| `serve` 默认 | `None` | 无 |
| `host` | 建 | 同上（host 始终流式） |
| 子会话 / 测试辅助 | `None` 或显式传入 | 显式传入才落 |

- 日志在装配时已存在，sink 直接闭包 `prepared.log`；不新增参数到 `run_session`。
- `host` 的 `HostSession.stream` 在 `create_session` 里用 `SessionStream(durable=…)` 构造。

## 2. 机制（D2）

### 2.1 顺序

一步之内：

```text
step/start → context/assembled → model/request
  ├─ assistant/chunk(block-start …)      ← provider 调用期间
  ├─ assistant/chunk(delta …)
  ├─ assistant/chunk(block-end …)        ← producer.close() 的 finally
model/response（或 error/*、interrupted model/response）→ …
```

- `model/request` 在 `provider.generate` 之前落盘；chunk 只可能在它之后。
- `producer.close()` 在 `finally` 里发 `block-end`，因此成功、`ProviderFailure`、取消三条路都在最终记录之前。
- `model/response` 没有变化；chunk 不是它的替代，也不改变 `blocks`。

### 2.1a 重试与 attempt 边界

- 溢出恢复（`_recover_overflowed_request`）只允许在本次 attempt **没有产生任何 chunk** 时发生；`ChunkProducer` 暴露一个只读的 `emitted` 标志（含工具参数片段）。
- 已产生 chunk 后 provider 再报溢出：按失败收尾，不再重试；`finally` 照常关块。日志里因此没有两次 attempt 的 chunk 混块。
- 没有 chunk 的重试不改变已写日志的形状，也不需要 attempt 字段；本件不给 chunk 增加 `attempt`。

### 2.2 写失败

- `publish` 拿到 `LogWriteFailure` 后记下并停写；步循环在 `finally` 收块之后、处理 `generated` 之前检查 `env.stream.write_failure`。
- 有失败时直接返回 `_turn_failure(failure, steps)`：不写本步的 `model/response`；`run` / `chat` / `serve` 按既有 `LOG_WRITE_FAILED` 路径以退出码 1 收尾，`host` 会话以 `LOG_WRITE_FAILED` 结束并按宿主既有错误路径上报（host 没有进程退出码这回事）。
- 已写记录保留；不尝试回滚或补写（不变量 A）。

### 2.3 SSE

- host / `serve --stream` 的 durable 帧现在自然包含 `event: assistant/chunk`，`id=<seq>`，参与 `?from=` / `Last-Event-ID`；`snapshot.last_seq` 也把它们算进去。
- **不再发 `event: model/chunk`**；`StreamPump` / `DeltaProjection` 只保留兼容 `model/delta` / `reasoning/delta` 的 live 派生，无 `id`、不重放。
- 冲刷顺序不变：写任何 durable 记录之前，先把已排队的兼容 delta 帧写掉；chunk 记录本身走 durable 队列。
- `/health.features` 仍是 `["delta","chunks"]`；P3 起 `chunks` 的含义是「日志里有 `assistant/chunk`、可按 `seq` 回放」，不再是 `model/chunk` 帧。
- 默认 `serve`（不带 `--stream`）继续走 `LogTail`，帧数等于日志行数，且没有 chunk 记录。
- `?snapshot=1` 只给折叠后的 `messages` 与 `last_seq`，**不补**当前步骤已产生的 chunk；要从断点看过程，客户端用 `?from=` / `Last-Event-ID`。这是明确的限制，不把 provisional 投影塞进同步基线。

### 2.4 fold / 预算 / replay

- `assistant/chunk` 加入事件词表后，`EventRecord` 才能读回；`fold` 的 `_body_message` 对它返回 `None`，不产生消息、不参与工具配对、不参与遮蔽与预算。
- `replay` 的 `assembly_points` 只认 `context/assembled`，`fold` 的结果与加 chunk 之前逐点相同；`replay` 不打印 chunk 记录。
- `usage` / `context/budget` 的读数只看 `model/response.usage`，不看 chunk。

## 3. 语义（D3）

- `assistant/chunk` 是**过程事实**：它记录模型当时吐出了什么，不表示块成功；成功与否仍由 `model/response` / `error/*` 决定。
- 正常收尾（成功、失败、取消）且日志可写时，每个 `block-start` 都有配对的 `block-end`；chunk 追加失败或进程被硬杀时允许出现孤儿 `block-start`，客户端 MUST 以 `model/response` / `error/*` 校正，不得把孤儿块当成功。
- `seq` 是唯一游标；chunk 记录与其它 durable 记录共用同一条 `seq` 序列，不跳号、不单独编号。
- 重连时，`Last-Event-ID: n` 之后的所有 `assistant/chunk` 按原顺序补发；客户端按 `(step_id, block_index)` 重建 provisional 块，`tool/call` 到达后按 `tool_call_id` 覆盖。
- 兼容 delta 帧仍是 live-only：重连不补，客户端以 durable chunk（新）或 `model/response`（旧）为准；两者都由同一个 chunk 派生，不构成独立真源。
- **相等类判据的比较投影**：比较两份日志时逐条比 `(type, payload)`，并排除 `assistant/chunk`、`model/response.streamed` / `first_token_ms`；信封 `seq` / `ts` / `session_id` 不参与（chunk 占 `seq` 号，跨 run 的 `ts` / `session_id` 本来不同）。
- 非流式入口没有 chunk 记录；同一 prompt 的 `chat --stream` 与 `chat --no-stream` 日志**因 chunk 记录不同**，但按上面的投影比较时载荷逐点相同。
- 原样保留：不截断、不脱敏、不轮转。成功路径的正文/思考/参数已经以 `model/response.blocks` / `tool/call` 的原始形态落盘；本件**新增**的是失败、取消与重试前 attempt 的部分正文与部分工具参数（这些此前没有 durable 载体）。`event-log` 的「不写密钥」仍只约束环境与认证凭据。
- 未知 chunk 类型：客户端忽略；本件只发五种。

## 4. 面（D4）

- 人机面：chat/run 终端仍消费同一条 `SessionStream`；durable 追加对渲染不可见。
- 日志面：新增 `assistant/chunk`，只追加；`fold` / 预算 / `replay` 忽略。
- 宿主面：`GET /events` 多出 `assistant/chunk` 帧；`model/chunk` 帧消失；兼容 delta 帧保留。
- 模型面：`generate` 契约与 adapter 不变。
- 壳面：从 `seq` 回放重建过程；`model/response` 仍是定稿真相。

## 5. 资源与约束（D5）

- 每条 chunk 一次 `EventLog.append`（一次文件打开 + 写一行）；不新增队列、预算或超时。
- 日志体积随模型输出线性增长：相对当前 mini 的基线，一次 2k token 回复约多 2k 行；相对 DSH，文本/思考 chunk 也逐条落，差别集中在连续工具参数未打包。上限/轮转不在本件。
- 延迟代价：durable append 在终端消费者与 SSE 队列之前，逐 token 的同步磁盘 I/O 会进入首 token 后的渲染路径；本件接受这一点（单用户本地、文件系统缓存），不在本件加批量/缓冲。
- chunk 队列仍是每连接 256、满丢最旧；durable 记录不受队列影响。
- 追加失败即停写并以 `LOG_WRITE_FAILED` 收尾；不重试。

## 6. Seam 与测试策略（D6）

- **seam ①（回合循环）**：
  1. `SessionStream(durable=记录函数)` 下 `publish` 的顺序：先 durable、再消费者、再队列；同一 chunk 的 payload 与 durable record 的 payload 逐键相等。
  2. 空片段、取消、`ProviderFailure`：durable 序列仍有配对的 `block-end`，且都在本步终端记录之前。
  3. durable sink 返回 `LogWriteFailure` 时：`write_failure` 被置位、后续 chunk 不再调用 sink、不抛异常。
  4. 注入一个只对 `assistant/chunk` 返回 `LogWriteFailure`、其余追加成功的 `EventLog`（或等价 fake）：`TurnOutcome.failure_code == "LOG_WRITE_FAILED"`，该步没有成功形态的 `model/response`，已写入的 chunk 记录保留。
  5. 溢出重试：attempt 1 已产生 chunk 后 provider 再报溢出 → 不发起第二次 `generate`，按失败收尾；没有 chunk 时才允许重试。
- **seam ⑥（CLI 黑盒）**：
  1. 八种组合逐一点名有无 chunk：`chat --stream` 有、`chat --no-stream` 无、`run --stream` 有、`run` 默认无、`run --events jsonl`（无 `--stream`）无、`run --events jsonl --stream` 有、`serve --stream` 有、`serve` 默认无。
  2. `run --stream --events jsonl` 的日志顺序为 `model/request` → chunk 序列 → `model/response`。
  3. `chat --stream` 与 `chat --no-stream`：按 design §3 的比较投影（逐条 `(type, payload)`，排除 chunk 与 `streamed` / `first_token_ms`，不比 `seq` / `ts` / `session_id`）逐点相同；`replay` 两边退出码 0、`verified` 装配点数量相同、`final_context.messages` 相同（不比 `verified` 行里的 `seq` 数字）。
  4. host SSE：`assistant/chunk` 帧带 `id`；`?from=<chunk 之前>` 重连后按序补发且每条恰好一次；没有 `model/chunk` 帧；`model/delta` / `reasoning/delta` 仍无 `id` 且重连不补；兼容 delta 在本步 `model/response` 之前。
  5. `serve --stream` 与 host 同 fixture 的帧序列（durable + 兼容 delta）逐项相等，按既有 `_normalized_frames` 投影排除 `session/start`、`user/message`、`context/assembled`、`model/request.tools` 与 `seq` / `ts` / `session_id`，并归一化 `first_token_ms`；`serve` 默认帧数仍等于日志行数且无 chunk。
  6. 四入口对齐：`run --stream --events jsonl` / `chat --stream` / `serve --stream` / host 的 chunk 记录序列（`type`、`step_id`、`block_index` 与类型字段）逐项相同；日志内 `seq` 全局唯一且跨记录严格 +1（含 chunk）。
  7. 坏日志：手动把一条 `assistant/chunk` 的 payload 改坏 → `replay` 以 `LOG_UNREADABLE` 失败（与其它记录同规则）。
  8. chunk 追加失败：seam ① 的 fake 已证明步循环消费；seam ⑥ 只回归「CLI 退出码映射仍为 1」，不声称能确定性卡在 chunk 上（见 `不验什么`）。
- 不新增 seam。

## 7. 坏法清单（变异种子）

1. chunk 不落日志，或非流式入口也落。
2. chunk 记录落在 `model/response` 之后，或跑到 `model/request` 之前。
3. durable payload 与 `StreamChunk.payload()` 键集/值不同（重命名、少字段、把 `legacy_index` 写进去）。
4. `fold` 把 `assistant/chunk` 折成消息（上下文重复正文）。
5. `replay` 因 chunk 记录改变退出码、多打印或重算不一致。
6. chunk 记录不推进 `seq`，或多条共用一个 `seq`。
7. 取消 / 失败路径缺 `block-end`，或补发伪 delta。
8. host 仍发 ephemeral `model/chunk`（同一 chunk 双份）。
9. `serve --stream` 不回放 chunk，或默认 `serve` 也回放 chunk。
10. `Last-Event-ID` 重连丢 chunk，或把兼容 delta 也重放。
11. chunk 追加失败被静默忽略，会话继续跑。
12. `assistant/chunk` 不在词表里，被改写成 `error/internal`。
13. 为了「安全」在写入时脱敏或截断，导致 chunk 与 `model/response` 不一致。
14. 空 text/reasoning 片段也落 chunk。
15. 已产生 chunk 的 attempt 仍发起溢出重试，导致两次 attempt 的 chunk 混进同一个块。

## 8. 已知会变红的断言

- P2 的「日志里没有 chunk 类型」「四入口日志都不含 chunk」类断言：按流式/非流式分别改写。
- `/health.features` 与 `model/chunk` 帧相关的 host / serve 用例：改成 `assistant/chunk` durable 帧断言。
- `test_cli_chat.py` 里「`chat --stream` 的日志与 `--no-stream` 相同」：改为「按比较投影（`(type, payload)`，排除 chunk 与 `streamed` / `first_token_ms`）相同」。
- `serve --stream` 与 host 帧序列相等：现在包含 `assistant/chunk` 且不含 `model/chunk`；比较沿用 `_normalized_frames` 的排除项。
- `test_event_vocabulary.py` / `test_event_schema_v2.py` 的固定词表集合：加 `assistant/chunk`。

## 9. DSH 对齐

- 形状 `simplified`：同族五类，但 DSH 的 `assistant/chunk` 还含 `usage` / `finish`，mini 不覆盖；工具字段是 `call_id` / `fragment` / 恒存在 `name`，DSH 是 `id` / `argumentsDelta` / 可选 `name`；`step_id` / `block_index` 与「一 chunk 一条记录」是扩展。
- 机制 `simplified`：DSH 在 agent loop 逐 chunk append（二手索引 `agent.ts:349`），mini 在 `SessionStream.publish` 单点 append；重试边界（无 chunk 才重试）是本件自定，无对照。
- 存储 `simplified`：DSH 连续工具分片打包（`chunk-rows.ts`，二手索引行号两份来源不一致，见 DSH 复核 L1），mini 不打包；文本 chunk 两边都逐条落。
- 回放 `simplified`：DSH 重连重拉全量 history；mini 用 `seq` 增量游标，snapshot 不补过程。
- 模型上下文 `simplified`：DSH chunk 参与 history；mini 让 `fold` 忽略、以 `model/response` 为唯一上下文真相。
- 保留 / 脱敏 **无对照**：二手索引没有 DSH 的保留与脱敏策略；原样保留是 mini 的选择。
- 过渡帧 `simplified`：DSH 的模型 chunk 没有 ephemeral 层；mini 保留兼容 delta，留给 `host-protocol-freeze` 复审。
- 本机无一手 checkout；引用均为 `docs/verification/tool-args-streaming-host-inventory-review.md` 已核对过的二手索引，不声称 `aligned`。
