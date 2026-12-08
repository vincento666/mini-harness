# Tasks

## 0. 调研与契约（完成）

- [x] 0.1 读 roadmap P2、`tool-args-streaming-host-plan.md`、`docs/prd-web-shell.md` F4 与现有
  `host-stream-sync` / `event-stream` / `chat-streaming` / `reasoning` 规格。
- [x] 0.2 盘现状：`SessionEnv` 四条 sink、`_capture_sinks`、`_ChatStreamRenderer`、
  `session/host.py` 的 `publish_delta` / `publish_reasoning`、host/serve SSE 编码。
- [x] 0.3 取舍：兼容双发（旧 delta + `model/chunk`）、provider 契约不动、`serve --stream`
  opt-in、`block-end` 在所有步结束路径发。
- [x] 0.4 UAT 场次骨架：`docs/verification/session-stream-uat.md`。
- [x] 0.5 契约与 DSH 对齐由独立子代理两轮复核，产物
  `docs/verification/session-stream-{dsh-review,proposal-review}.md`。

## 1. StreamChunk 与生产者（seam ①）

- [x] 1.1 判据：`SessionStream` 的记录 consumer 收到 reasoning → text → tool 的 chunk 序列；
  `block_index` 按步递增、`block-start` / `block-end` 成对；空 text/reasoning 片段不开块；
  空 tool 片段在块存在时照发；工具片段不置 `streamed_any` / `first_delta_at`
- [x] 1.2 实现 `session/stream.py` 的 `StreamChunk` / `SessionStream` / `ChunkProducer`；跑绿 1.1
- [x] 1.3 坏法覆盖：空片段开块 / 发兼容帧、工具片段污染 `streamed_any`、块号不递增 / 不配对、
  队列满抛错或影响 durable

## 2. 步循环接线（seam ①）

- [x] 2.1 判据：`SessionEnv.stream` 非空时 provider 收到三条 sink；`stream` 为空时一条都不装；
  取消与 `ProviderFailure` 的步都收到 `block-end`；没有伪造 delta；`--events jsonl --stream` 的
  `streamed` / `first_token_ms` 仍为真；空正文/思考片段不产生 chunk 与兼容 delta 帧
- [x] 2.2 用 `stream` 替换 `on_delta` / `on_reasoning` / `on_tool_delta`，改 `run_session` /
  `_await_session`；跑绿 2.1，并用 `grep -rn "on_delta=\\|on_reasoning=\\|on_tool_delta=" tests`
  枚举、改真正经 `SessionEnv` / `run_session` 的调用点
- [x] 2.3 坏法覆盖：失败/取消不发 `block-end`、`stream` 为空仍装 sink、工具片段算流式、
  空片段发兼容帧

## 3. chat 与 run --stream（seam ⑥）

- [x] 3.1 判据：同一带工具 fixture 的 `run --stream` 与 `chat --stream`，stderr 的 `[tool]` 参数行与
  结果行内容/顺序一致，stdout 正文一致；`run --stream --events jsonl` 的 stdout 仍只有 durable 日志；
  `chat --no-stream` 与 `run` 默认的 `model/response.streamed` 仍为 `false`
- [x] 3.2 `_ChatStreamRenderer` 增加 `chunk()` 消费者；`run --stream` 接同一 renderer 与
  `_tool_observer`；`chat --no-stream` 保持 `env.stream = None`；跑绿 3.1
- [x] 3.3 坏法覆盖：`run --stream` 不装 observer、renderer 不消费 chunk、`chat --no-stream` 被装流

## 4. host chunk 帧与兼容 delta（seam ⑥）

- [x] 4.1 判据：host SSE 在 `tool/call` 前出现 `tool-call-delta` 的 `model/chunk`，`data` 键集与值
  逐项等于 fixture 片段、无 `id`、日志无 chunk；兼容 `model/delta` / `reasoning/delta` 帧仍在且无 `id`
  （`reasoning/delta` 带 `kind:"reasoning"`）；第二个客户端中途连接时 `model/delta.index` 不从头开始；
  `/health.features == ["delta", "chunks"]`
- [x] 4.2 `HostSession` 持有 `SessionStream`；SSE 订阅 chunk 队列；实现 `chunk_frame` /
  `DeltaProjection`（读 chunk 的 `legacy_index`，不自行计数）/ 冲刷顺序；删 `publish_delta` /
  `publish_reasoning`；跑绿 4.1
- [x] 4.3 坏法覆盖：chunk 带 `id`、chunk 落在 `model/response` 之后、删兼容帧、每连接重头编号、
  health 不改

## 5. serve --stream 与共用泵（seam ⑥）

- [x] 5.1 判据：同一 fixture 的 `serve --stream` 与 host 帧序列（durable + 兼容 delta +
  `model/chunk`）逐项相等（排除 `session/start` 与 `first_token_ms`），直到 `stream/end`；
  `serve` 不带 `--stream` 帧数等于日志行数、无增量帧、既有 `stream/end(error)` 仍在
- [x] 5.2 增加 `serve --stream` flag；`ServeServer` 在 `--stream` 时订阅进程内 `EventLog` 并用共用
  编码/冲刷器，收尾发 `stream/end(session_ended)`；默认路径保留 `LogTail`；跑绿 5.1
- [x] 5.3 坏法覆盖：serve 默认发 chunk、收尾不发 `stream/end`、chunk 跑到 `model/request` 之前

## 6. 回归与形状（seam ⑥）

- [x] 6.1 判据：同一 fixture 四份日志排除整条 `session/start`、归一化 `first_token_ms` 后逐字段
  相等；`replay` 与加本能力之前逐点相同；`run` 默认、`serve` 默认、`run --events jsonl` 的 stdout 不变
- [x] 6.2 跑全量受影响用例，修既有断言（seam ① 调用点、health 字典、
  `test_run_stream_does_not_show_tool_argument_fragments` 等新 `[tool]` 行相关用例）
- [x] 6.3 坏法覆盖：chunk 落日志、默认入口多帧、replay 改变

## 7. 收尾

- [x] 7.1 真实端点验收：真实 provider 跑一轮带工具与思考的会话，核对 host / `serve --stream`
  帧序列与日志（产物 `docs/verification/session-stream-real-endpoint.md`）
- [x] 7.2 UAT 验收（独立代理跑与独立判决；场次 `docs/verification/session-stream-uat.md`）
- [x] 7.3 变异测试一轮，记录 `docs/verification/session-stream-mutation.md`
- [x] 7.4（NO-PROMOTION：收件箱仍超 15 条） Learning Gate：可执行项 / 判断项 / 一次性项；没有就 `NO-PROMOTION`
- [x] 7.5 文档收尾：`docs/CURRENT.md` 归档条目、`docs/prd-web-shell.md` F4 落地结论
