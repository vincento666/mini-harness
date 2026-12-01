# 变异测试记录：run 流式与首 token

**日期**：2026-12-01
**分支**：`change/e1-eval-runner`（含 `change/run-streaming-first-token` 合并）
**基线**：`tests/test_cli_run.py -k stream` 3 passed；`tests/test_turn_compaction.py -k retry_first_token` 1 passed。

## 变异与结果

| # | 变异 | 改法 | 变红的测试 |
|---|---|---|---|
| M1 | `run` 不接 sink | `_run` 调 `_await_session` 时把 `on_delta` / `on_reasoning` / `on_step_end` 全传 `None` | `test_run_stream_writes_deltas_and_records_first_token`、`test_run_stream_with_events_jsonl_keeps_stdout_to_durable_log`（`streamed` 为 false） |
| M2 | 内核不产流 | `_capture_sinks` 直接 `return None, None` | 同上两条（provider 收不到 sink，`streamed=false`） |
| M3 | 首 token 恒空 | `model/response.payload.first_token_ms` 写成常量 `None` | 同上两条（数值断言与 `is not None` 都红） |
| M4 | 溢出重试不重置起点 | `_recover_overflowed_request` 只重置 `streamed_any`，不重置 `first_delta_at` / `request_started_at` | `test_the_retry_first_token_belongs_to_the_retry_request`（读数 201.5 ms ≥ 100 ms，说明首 token 来自失败那次） |

## 判据

- 四个变异全部被至少一条测试杀死。
- M4 在补测试前存活：原测试只断言 `first_token_ms >= 0`，失败那次的 delta 仍产生一个正数。补的测试让失败尝试的 delta 延迟 200 ms 到达，并断言最终读数 `< 100`，于是「没重置」变成可观测的红。
- 每个变异都改变可观察行为（durable 字段或 stdout 流式），不是 dud mutant。

## 还原

- 每轮变异后 `git checkout -- src/...` 还原，`git status --short -- src` 为空；最终基线重新跑过并通过。

## Learning Gate（2026-12-01）

- M4 一开始存活，暴露的是「弱断言杀不死变异」：`first_token_ms >= 0` 对「来自失败那次」仍成立。这是 Active Lesson 3 与 L-074（判据不得只钉形状、要钉值）的又一实例，已由补的判据自行兜住，不新增晋升条目 → **NO-PROMOTION**。
- 另一条工具坑：本机沙箱禁止写 `~/.mini-harness`，host / runner-unavailable 的 7 条测试在沙箱内必红；全量门禁必须在沙箱外跑（`dangerouslyDisableSandbox`），否则会把环境限制误判成回归。该坑已记录在本 change 的执行记录里，未晋升。
- 收件箱已超过 15 条（当前 41 条），本次不再新增条目；消化欠账留待专门的 Learning Gate 收口。

