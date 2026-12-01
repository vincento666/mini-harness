# 验证契约

**日期**：2026-12-01。本 change 只做两件事：给 `run` 接 opt-in 流式；把首 token 时间写成 durable 的 `model/response` 字段。不改日志词表、不改 delta 的 ephemeral 性质。

## 目标

E1 需要可复算的 `first_token_ms`。当前 `run` 不装 sink，provider 走非流式，日志只有 `model_latency_ms`。本 change 让 `run --stream` 产生真实的流式路径，并把「请求起点到第一个非空 delta」的毫秒数固定进 `model/response.payload`，供 E1 与 replay 读取。

## 可观察行为

1. **默认 run 逐点不变**：不给 `--stream` 时 stdout 只有 session id，`model/response.streamed=false`、`first_token_ms=null`；事件类型序列与键集合与加这个 flag 之前一致。
2. **`--stream` 真的走流式**：正文非空 delta 按序写 stdout，session id 在正文之后另起一行；同一步的 `model/response.streamed=true` 且 `first_token_ms` 是数值。
3. **首 token 是 durable 的可复算数**：`first_token_ms` 从本次 `model/request` 前的请求起点算到第一个非空正文**或**思考 delta；没有 delta 时为 null。它不随 delta 落盘，日志里没有 `model/delta`。
4. **`--events jsonl` 仍只出 durable 日志**：`--stream --events jsonl` 时 stdout 与日志逐行相等，正文增量不写 stdout；但 durable 首 token 仍产生（`streamed=true`）。
5. **压缩与取消路径也带这两个字段**：`purpose=compaction` 的摘要响应固定 `streamed=false` / `first_token_ms=null`；`interrupted: true` 的取消响应带真实 `streamed` 与首 token（若有已交付 delta）。
6. **重试后首 token 属于重试那次请求**：上下文溢出压缩重试前重置 `first_delta_at` / `request_started_at`，最终响应不携带被丢弃那次的读数。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | 黑盒：`run`（无 flag）跑带 `deltas` 的 mock → stdout 恰为 session id；`model/response.streamed is False`、`first_token_ms is None`（`test_run_without_stream_reports_streamed_false`） |
| 2 | 黑盒：`run --stream` 同一 mock → stdout 含正文 `你好`，最后一行是 session id；`streamed is True`，`first_token_ms` 为数值且 `>= 0`（`test_run_stream_writes_deltas_and_records_first_token`） |
| 3 | 黑盒：同上 → 日志没有任何 `model/delta`；`model/response.content == "你好"`（`test_run_stream_writes_deltas_and_records_first_token`） |
| 4 | 黑盒：`run --stream --events jsonl` → stdout 行与日志行逐条相等；`streamed is True`、`first_token_ms is not None`（`test_run_stream_with_events_jsonl_keeps_stdout_to_durable_log`） |
| 5a | 单测：取消且已交付 delta → interrupted `model/response` 带 `streamed=True` 与数值 `first_token_ms`（沿 `_abort_turn(delta_state=...)`）；无 delta 时 `streamed=False` / null |
| 5b | 单测/既有：压缩摘要 `model/response` 为 `streamed=False` / null；`purpose=compaction` 仍被投影过滤 |
| 6 | 单测：溢出重试后最终 `model/response.first_token_ms` 取自重试那次（`delta_state` 在 `_recover_overflowed_request` 重置） |
| 2/3 | 目标 pytest：`tests/test_cli_run.py` streaming 三条 + `tests/test_turn_loop.py` 全绿 |

## 坏法清单（变异种子）

1. **只加 flag 不接 sink**：`_run` 不把 `on_delta` 传给 `_await_session` → 行为 2 红（`streamed=false`）。
2. **首 token 时间取在 delta 之后**：`first_delta_at` 用收到后的时间写 → 数值不真实或恒 0；行为 3 红。
3. **把 delta 落盘**：额外写 `model/delta` → 行为 3 红。
4. **默认也流式**：`--stream` 改成默认开 → 行为 1 红（stdout 出现正文、`streamed=true`）。
5. **`--events jsonl` 漏 no-op sink**：不装 sink 却期望 durable 首 token → 行为 4 红（`first_token_ms=null`）。
6. **重试不重置起点**：`_recover_overflowed_request` 不重置 → 行为 6 红（首 token 来自被丢弃那次）。

## 不验什么

- 不验 delta 的逐字屏幕时序（那是 chat streaming 的既有判据）；本 change 只证明 run 路径有 sink 且 durable 读数正确。
- 不验真实端点的首 token 阈值：那是 E1 的真实基线与 UAT 场 5，不在本 change 的 CI 判据里。
- 不改 host / serve 的 SSE 合流、游标与 `model/delta` 帧。
- 不把 `first_token_ms` 拆成 reasoning / text 两段：第一个非空 delta（任一类型）即首 token。
