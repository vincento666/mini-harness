# session-stream 变异测试

**日期**：2026-12-09。**基线**：`1387 passed, 7 skipped`（脱沙箱全量）。每轮：改坏一处实现 →
跑 `uv run pytest -q -x`（至少一条测试变红即算杀死）→ 记录首个失败 → 从备份还原并校验
`git diff` 为空。

**判据**：每个变异都必须被至少一条测试杀死；语义等价的 dud mutant 不算。

| # | 变异（改法） | 结果 | 变红的测试（首个失败） |
|---|---|---|---|
| 1 | 空正文片段也开块（删掉 `ChunkProducer.text` 的空串提前返回） | **KILLED** | `test_session_stream.py::test_text_legacy_index_counts_non_empty_deltas_per_step`（`[0,1,2,3] != [0,1,2]`） |
| 2 | `text-delta` / `reasoning-delta` 的 payload 多带 `call_id` | **KILLED** | `test_cli_serve.py::test_delta_projection_reads_legacy_index_from_the_chunk`（payload 键集不等） |
| 3 | 工具片段到达时置 `streamed_any` | **KILLED** | `test_turn_loop.py::test_tool_only_deltas_do_not_mark_the_step_as_streamed`（取消路径直接 StopIteration） |
| 4 | `ChunkProducer` 不在 finally 里 close（失败/取消路径无 `block-end`） | **KILLED** | `test_cli_host.py::test_host_emits_model_chunks_before_tool_call`（`[0,1] != [0]`：块未闭合） |
| 5 | 块号不递增（删掉 `_next_block += 1`） | **KILLED** | 同上（tool-call-delta 的 `block_index` 撞号） |
| 6 | `model/chunk` 帧带 `id` | **KILLED** | `test_cli_host.py::test_host_emits_model_chunks_before_tool_call`（`all("id" not in frame)` 失败） |
| 7 | 兼容 `model/delta` 不再发（text-delta 只投影 chunk） | **KILLED** | `test_cli_host.py::test_the_event_stream_mixes_durable_and_delta_frames`（`model/delta` 计数 `0 != 2`） |
| 8 | `serve` 默认也建流（去掉 `args.stream` 判断） | **KILLED** | `test_cli_serve.py::test_one_frame_per_log_record`（帧数 `17 != 16`） |
| 9 | chunk 队列满时直接 `put_nowait`（抛 `QueueFull`） | **KILLED** | `test_host_approval.py::test_a_slow_chunk_subscriber_drops_old_chunks`（`asyncio.queues.QueueFull`） |
| 10 | 兼容帧忽略 `legacy_index`、每帧写 0 | **KILLED** | `test_cli_serve.py::test_delta_projection_reads_legacy_index_from_the_chunk`（`[0] != [5]`） |
| 11 | `run --stream` 不订阅 `_tool_observer` | **KILLED** | `test_cli_chat.py::test_run_stream_shows_tool_argument_fragments_like_chat`（缺 `[tool] read -> OK`） |
| 12 | `StreamPump` 不等 `model/request` 先冲刷 chunk | **KILLED** | `test_cli_host.py::test_the_event_stream_mixes_durable_and_delta_frames`（chunk 落在 `model/request` 之前，`10 < 1` 失败） |

## 结论

12/12 全杀，没有存活变异，也没有 dud mutant。覆盖到的关键坏法：

- 块生命周期（空片段、块号、失败/取消闭合）由 seam ① 的单测与 host 帧断言双重钉住。
- 帧形状（无 `id`、payload 键集、兼容帧仍在、`legacy_index` 不重头编号）由 `model/chunk`
  黑盒断言与 `DeltaProjection` 单测分别钉住。
- 入口默认值（`serve` 不带 `--stream`、`run --stream` 的 observer）由既有黑盒判据钉住。
- 冲刷顺序（chunk 必须晚于 `model/request`、早于 `model/response`）由 host 帧序断言钉住。
- 丢帧语义（队列满丢最旧、不抛）由 `SessionStream` 单测钉住。

还原后 `git diff -- src tests` 为空；只有本轮文档改动留在工作区。没有需要补判据的覆盖缺口。
