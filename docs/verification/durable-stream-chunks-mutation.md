# durable-stream-chunks 变异测试

**日期**：2026-12-09。基线：`e68fd93` 上全量 **1394 passed / 7 skipped / 0 failed**，覆盖率 `TOTAL 94.65%`。

每个变异都只改一处实现、跑全量 pytest、记录变红的测试，然后用备份还原；还原后 `git diff --stat` 为空（工作区只剩一个与本 change 无关的未跟踪文档）。

| # | 变异 | 改法 | 变红的测试（节选） | 判定 |
|---|---|---|---|---|
| M1 | chunk 不落日志 | `session/stream.py::publish` 的 `if self._durable is not None:` 改成 `if False and …` | `test_run_stream_writes_assistant_chunks_between_request_and_response`、`test_streaming_adds_only_assistant_chunks`、`test_host_emits_durable_assistant_chunks_before_tool_call`、`test_replay_and_fold_ignore_assistant_chunks`、`test_durable_sink_runs_before_consumers_and_queues`、`test_durable_failure_stops_writing_but_keeps_streaming`、`test_step_loop_stops_when_chunk_append_fails` | 杀死 |
| M2 | 兼容 delta 不再发 | `cli/serve.py::DeltaProjection.frames` 的 `if chunk.type == "text-delta":` 改成 `if False and …` | `test_the_event_stream_mixes_durable_and_delta_frames`、`test_reasoning_delta_is_a_separate_ephemeral_frame`、`test_reconnect_does_not_replay_lost_deltas`、`test_delta_projection_reads_legacy_index_from_the_chunk` | 杀死 |
| M3 | 产生 chunk 后仍重试 | `loop/turn_loop.py` 的 `if producer is not None and producer.emitted:` 改成 `if False and …` | `test_overflow_after_a_delta_is_not_retried` | 杀死 |
| M4 | 词表拒收 chunk | `events/vocabulary.py` 删掉 `"assistant/chunk",` | `test_streaming_adds_only_assistant_chunks`、`test_run_stream_writes_assistant_chunks_between_request_and_response`、`test_host_emits_durable_assistant_chunks_before_tool_call`、`test_replay_and_fold_ignore_assistant_chunks`、`test_run_stream_does_not_change_the_durable_log`、`test_durable_sink_runs_before_consumers_and_queues` | 杀死 |
| M5 | host 不挂 durable sink | `session/host.py::create_session` 删掉 `handle.stream.attach_durable(...)` | `test_host_emits_durable_assistant_chunks_before_tool_call`、`test_serve_stream_matches_host_frame_sequence` | 杀死 |

## 结论

- 5/5 全部被至少一条测试杀死，无存活变异。
- 覆盖的关键判据：落盘与否、payload 形状与顺序、词表读写、重试边界、host 接线、兼容帧与重连。
- 未做存储打包 / 保留上限 / 脱敏的变异：本 change 明确不做，见 `verification-contract.md`「不验什么」。
