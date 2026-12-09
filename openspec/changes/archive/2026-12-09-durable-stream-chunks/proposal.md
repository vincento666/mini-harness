# durable-stream-chunks：durable chunk 落日志与 seq 回放（P3）

## Why

P2 的 `StreamChunk` 只在进程内广播：`chat --stream` / `run --stream` 的终端、host / `serve --stream` 的 SSE 都能实时看到正文、思考与工具参数增量，但**重连或事后 replay 看不到过程**。壳的远端重连、以及「参数增量可回放」这条 P3 欠账都要求过程事实能按 `seq` 补齐；`docs/roadmap.md:280` 明写本件要「同一信封落日志、支持 `seq` 回放；保留/折叠/脱敏；复审 ADR-0032」，且属于「人裁日志协议」。

DSH 的对照（二手索引：`core/session/src/types.ts:266`、`core/agent-loop/src/agent.ts:349`、`core/session/src/chunk-rows.ts:51-70,192-210`）：每个模型 `assistant/chunk` 都写进会话日志；连续的工具参数分片在**存储层**打包成 `tool-call-chunks`，读取时无条件展开。DSH 的**模型 chunk** 没有 durable / ephemeral 之分；审批/问答/任务/队列仍是 mux frame 或非持久化快照，不在本件范围。mini 的 `model/delta` / `reasoning/delta` 是 H2 的过渡形态。

## What Changes

- 新增 durable 事件类型 **`assistant/chunk`**，payload 与 ephemeral `model/chunk` 的 data **逐键相同**（`StreamChunk.payload()`）。它带 `seq`、进 `Last-Event-ID` 游标、可被 `GET /events` 原样回放。
- `SessionStream` 增加可选的 durable sink：流式入口（`chat --stream`、`run --stream`、`serve --stream`、`host`）在 `publish` 时先把 chunk 追加进日志，再喂终端消费者与 SSE 队列。非流式入口（`chat --no-stream`、`run` 默认、`serve` 默认）不装 sink，日志逐点不变。
- chunk 记录只作**过程事实**：`fold` / 上下文装配 / 窗口预算 / `replay` 的重算 MUST 忽略它们；`model/response` 仍是模型上下文的唯一真相。`replay` 的退出码与 `verified` 输出不变。
- host / `serve --stream` 不再发 ephemeral `model/chunk` 帧；chunk 以 durable `assistant/chunk` 帧出现（`id=seq`）。既有的 `model/delta` / `reasoning/delta` 兼容帧保留（无 `id`、只在 live 时发、不参与重连补帧）。
- 重试边界：溢出恢复只允许在本次 attempt **没有产生任何 chunk** 时重试；已产生 chunk（含工具参数片段）后 provider 再报溢出，按失败收尾、不再重试。重试前不复用 producer，因此日志里不会出现两次 attempt 混进同一个块。
- 保留策略：chunk 原样保留、不截断、不脱敏（理由与代价见「人裁项」）。`assistant/chunk` 追加失败视为 `LOG_WRITE_FAILED`：停写；`run` / `chat` / `serve` 以退出码 1 收尾，`host` 会话按既有错误路径收尾，不静默丢弃。
- `?snapshot=1` 仍是消息基线，不补当前步骤的过程 chunk；要从断点看过程，客户端用 `?from=` / `Last-Event-ID`。
- 规格：新增 `assistant/chunk` 到事件词表；修改 `session`、`host-stream-sync`、`host-api`、`event-stream`、`chat-streaming`、`event-log`。
- 记账：新 ADR 取代 ADR-0032（后者标 `superseded`）。

## Impact

- 代码：`session/stream.py`（durable sink 与写失败位）、`loop/turn_loop.py`（把 sink 接到日志、步内检查写失败）、`cli/main.py`（chat / run / serve 接线）、`session/host.py`（host 接线）、`events/vocabulary.py`、`cli/serve.py`（去掉 `model/chunk` 帧、保留兼容 delta 与冲刷顺序）。
- 规格：`event-log`、`session`、`host-stream-sync`、`host-api`、`event-stream`、`chat-streaming`。
- 测试：seam ①（durable sink 的顺序、失败与取消）、seam ⑥（四入口日志 / 帧 / 重连 / replay）；不新增 seam。
- 文档：`docs/CURRENT.md`、`docs/prd-web-shell.md` F4 的 durable 结论、`docs/verification/durable-stream-chunks-*`。

## Non-goals

- 不做 DSH 式存储打包（`tool-call-chunks` / `MIN_RUN`）、不合并连续 chunk；一 chunk 一条记录是本次的显式简化。
- 不做保留上限、轮转、压缩或任何脱敏；不新增「chunk 已停落」标记。
- 不做工具执行期 stdout 增量（`tool-output-deltas`）、不做子会话实时流、不做工具摘要 / presenters（P4）。
- 不冻结宿主协议（`host-protocol-freeze` 在 durable 形状定稿后另做）；不删兼容 delta 帧。
- 不覆盖 DSH `assistant/chunk` 里的 `usage` / `finish` 两类；本件只落五类块与增量。
- 不升 `schema_version`（加事件类型不是信封结构变化；旧版本二进制读新日志会因词表外类型失败，这是已知前向不兼容，记入 `docs/CURRENT.md` 开放缺口）。

## 人裁项（P3 日志协议，apply 前由人确认）

1. **落盘粒度 = 一 chunk 一条 `assistant/chunk`**。优点：`seq` 直接、逐帧可回放、实现最简；代价：相对当前 mini 的日志可增大一到两个数量级（相对 DSH，文本/思考 chunk 也逐条落，差别主要在连续工具参数没有打包）。备选是 DSH 式存储打包（体积小、mini 的 `seq` 游标语义复杂）与按块折叠（丢逐字回放）。
2. **只在流式入口落盘**。`chat --stream` / `run --stream`（含 `--events jsonl --stream`）/ `serve --stream` / host 落；`chat --no-stream` / `run` 默认 / `run --events jsonl`（无 `--stream`）/ `serve` 默认 / 子会话不落，日志与 `streamed=false` 逐点不变。备选是所有会话无条件流式并落盘（日志与入口无关，但非流式语义与体积都变）。
3. **原样保留、不脱敏、不截断**。成功路径上正文/思考/工具参数已经以 `model/response.blocks` 与 `tool/call` 的原始形态进日志；**新增的是失败、取消与重试前 attempt 的部分正文与部分工具参数**（此前没有 durable 载体）。`event-log` 的「不写密钥」仍只约束环境/认证凭据。备选是写入时按 recall 六类正则脱敏（更安全，但与 `model/response` 不一致、回放看到 `[REDACTED]`）或加每会话上限（有界，但过程不完整）。
4. **删除 ephemeral `model/chunk` 帧**，以 durable `assistant/chunk` 取代；兼容 `model/delta` / `reasoning/delta` 保留。兼容帧由同一个 chunk 派生、不是独立真源，客户端只认其中一份即可；备选是两者同时发（低延迟余量，但客户端要去重、双源易漂移）。
5. **ADR-0032 由新 ADR 取代**。它原写「逐字帧不落日志」；本件把「流式入口的 chunk」改成 durable，属于有意的方向反转，并保留它的「重试只在首 delta 之前」口径（本件加强为「产生任何 chunk 之后不重试」）。
6. **`?snapshot=1` 不承诺过程回放**。snapshot 仍是消息基线；要看断点之前/当前步骤的 chunk，客户端用 `?from=` / `Last-Event-ID`。备选是让 snapshot 增补 provisional 块（更完整，但把投影塞进同步基线，超出 v1 需要）。
7. **不升 `schema_version`**。加事件类型不动信封结构；旧版本二进制读新日志会因词表外类型失败，属于已知前向不兼容，记入 `docs/CURRENT.md`。

## DSH 对齐（propose 阶段结论）

- 形状：`assistant/chunk` 同族；DSH 另有 `usage` / `finish`，mini 只落五类块与增量，工具字段用 `call_id` / `fragment` / 恒存在 `name`（DSH 是 `id` / `argumentsDelta` / 可选 `name`）；`step_id` / `block_index` 与「一 chunk 一条记录」是扩展。**simplified**。
- 机制：DSH 在 agent loop 里逐 chunk append；mini 在 `SessionStream.publish` 单点 append，入口只接线；重试前 attempt 边界由「无 chunk 才重试」保证。**simplified**（二手索引只到 append 点，重试边界无对照）。
- 存储：DSH 连续工具分片打包为 `tool-call-chunks`；mini 不打包。**simplified**（代价：体积；DSH 文本 chunk 同样逐条落）。
- 回放：DSH 重连重拉全量 history；mini 用 `seq` + `GET /events` 增量游标，snapshot 不补过程。**simplified**（结果都能拿到 chunk，机制不同）。
- 模型上下文：DSH 的 chunk 参与 history；mini 明确让 `fold` / 上下文忽略 chunk、以 `model/response` 为唯一上下文真相。**simplified**（有意的语义差异）。
- 保留 / 脱敏：二手索引没有 DSH 的保留与脱敏策略，**无对照**；mini 的选择是原样保留，代价见人裁项 3。
- 过渡帧：DSH 的模型 chunk 没有 ephemeral 层；mini 保留兼容 delta 帧。**simplified**（已知债务，`host-protocol-freeze` 时复审是否删）。
