# Tasks

## 0. 调研与契约

- [x] 0.1 读 roadmap P3、`docs/verification/tool-args-streaming-host-plan.md`、`docs/verification/tool-args-streaming-host-inventory-review.md`、ADR-0032，以及 `event-log` / `session` / `host-stream-sync` / `host-api` / `event-stream` / `chat-streaming` 主规格。
- [x] 0.2 盘现状：`session/stream.py` 的 `publish` 与队列、`loop/turn_loop.py` 的 producer 生命周期与 `_turn_failure`、`cli/main.py` 三入口接线、`session/host.py::create_session`、`cli/serve.py` 的 `StreamPump` / `DeltaProjection`。
- [x] 0.3 人裁日志协议：落盘粒度（一 chunk 一条）、落盘入口（仅流式）、保留/脱敏（原样）、删除 `model/chunk`；确认后把 ADR-0032 标 `superseded`。
- [x] 0.4 UAT 场次骨架：`docs/verification/durable-stream-chunks-uat.md`。
- [x] 0.5 契约与 DSH 对齐由独立子代理两轮复核，产物 `docs/verification/durable-stream-chunks-{dsh-review,proposal-review}.md`；GAPS 先改契约。

## 1. durable sink（seam ①）

- [x] 1.1 判据：`SessionStream(durable=…)` 的 `publish` 先追加、再消费者、再队列；同一 chunk 的 durable record payload 与 `payload()` 逐键相等；`durable=None` 时行为与 P2 逐点相同；`LogWriteFailure` 置位 `write_failure`、停用 sink、不抛异常
- [x] 1.2 实现 `session/stream.py` 的可选 sink 与 `write_failure`；`ChunkProducer` 暴露只读 `emitted`（供重试边界用）；跑绿 1.1
- [x] 1.3 坏法覆盖：payload 改形、失败后继续调用 sink、durable 先于消费者/队列之外的重排

## 2. 步循环接线与失败收尾（seam ①）

- [x] 2.1 判据：流式入口的 chunk 记录顺序在 `model/request` 之后、`model/response` / `error/*` 之前；成功、取消、`ProviderFailure` 都有配对 `block-end`（写失败/硬杀除外）；`write_failure` 在步内被检查并返回 `_turn_failure`；已产生 chunk 的 attempt 不再触发溢出重试
- [x] 2.2 `loop/turn_loop.py` 在 `producer.close()` 之后检查 `env.stream.write_failure`，有失败按 `LOG_WRITE_FAILED` 收尾；溢出恢复入口检查 `producer.emitted`；跑绿 2.1
- [x] 2.3 坏法覆盖：失败/取消缺 `block-end`、chunk 落在 response 之后、写失败被忽略、产生 chunk 后仍重试

## 3. 入口接线（seam ⑥）

- [x] 3.1 判据：`chat --stream`、`run --stream`（含 `--events jsonl --stream`）、`serve --stream`、host 的日志都有 `assistant/chunk`；`chat --no-stream`、`run` 默认、`run --events jsonl`（无 `--stream`）、`serve` 默认没有；`chat --stream` 与 `--no-stream` 按 `(type, payload)` 投影（排除 chunk 与 `streamed` / `first_token_ms`，不比 `seq` / `ts` / `session_id`）逐点相同
- [x] 3.2 在 `cli/main.py` 与 `session/host.py` 的 `SessionStream(...)` 构造点接入 `log.append("assistant/chunk", …)`；非流式路径保持 `stream=None`；跑绿 3.1
- [x] 3.3 坏法覆盖：非流式入口落 chunk、host 不落、`run --events jsonl --stream` stdout 缺 chunk

## 4. host 与 serve 帧（seam ⑥）

- [x] 4.1 判据：host / `serve --stream` 不再有 `model/chunk`；`assistant/chunk` 帧带 `id=seq`、`data` 等于日志整行；`?from` 重连按序补发每条一次；兼容 delta 仍无 `id` 且不重放、在本步 `model/response` 之前；`serve` 默认帧数等于日志行数；`?snapshot=1` 不补当前步骤 chunk
- [x] 4.2 改 `cli/serve.py` 的 `chunk_frame` / `DeltaProjection` / `StreamPump`：去掉 chunk 帧，保留兼容 delta 与冲刷顺序；host 走既有 durable 事件队列；跑绿 4.1
- [x] 4.3 坏法覆盖：host 双发、重连丢 chunk、兼容 delta 被重放、默认 serve 出现 chunk

## 5. 词表与折叠回归（seam ① + ⑥）

- [x] 5.1 判据：`assistant/chunk` 通过词表校验并原样读回；`fold` 对含 chunk 的日志返回与去掉 chunk 相同；`replay` 退出码与 `verified` 行不变；`context/assembled` 重算一致
- [x] 5.2 把 `assistant/chunk` 加进 `events/vocabulary.py` 与 `event-log` 主规格；补/改 `test_event_vocabulary.py`、`test_event_schema_v2.py`、`test_context_fold.py`、`test_cli_replay.py`；跑绿 5.1
- [x] 5.3 坏法覆盖：chunk 被折成消息、replay 改变、词表拒绝

## 6. 回归与文档

- [x] 6.1 改既有断言：P2 的「日志无 chunk」「四入口无 chunk」「`model/chunk` 帧」类用例按流式/非流式与 durable 帧重写
- [x] 6.2 文档：`docs/CURRENT.md` 归档条目与「旧二进制读新日志」开放缺口、`docs/prd-web-shell.md` F4 durable 结论与 line 18 的 `model/chunk` 清理、ADR-0032 `superseded` 与新 ADR、`session/stream.py` docstring 的 `model/chunk` 措辞
- [x] 6.3 坏法覆盖：旧断言被删而不是按新语义改写、文档仍写 `model/chunk`

## 7. 收尾（四项）

- [x] 7.1 真实端点：真实 provider 跑一轮带思考与工具的 `run --stream` 与 host，核对 chunk 记录顺序、host 重连补发、日志无 delta 帧（产物 `docs/verification/durable-stream-chunks-real-endpoint.md`）
- [x] 7.2 UAT（独立代理跑与独立判决；关键场次先问人）：`docs/verification/durable-stream-chunks-uat.md`
- [x] 7.3 变异测试一轮，记录 `docs/verification/durable-stream-chunks-mutation.md`
- [x] 7.4 Learning Gate：`NO-PROMOTION`（收件箱仍超 15 条，先消化）。判断类候选：给日志加 durable 事件会占用 `seq`，所有「整行相等 / verified 行相同」判据必须改成投影；本次已落到 `test_cli_run.py`、`test_cli_chat.py`、`test_cli_replay.py`，下一 change 再评估是否晋升。
