# Proposal: run 流式与首 token durable 指标

## 为什么

E1 需要 `first_token_ms` 才能回答「更快」；当前 `minihns run` 没有接 streaming，`model/delta` 按 H2 设计是 ephemeral、不落日志，报告只能拿到 `model_latency_ms`（非流式请求→响应）。这不是 E1 能在 runner 侧补的：缺的是 run 的流式接线与 durable 首 token 读数。

## 做什么

1. `minihns run` 增加 opt-in `--stream`；默认行为、stdout（session id）与 `--events jsonl` 不变。`--stream` 时正文增量写 stdout，session id 仍按现有位置输出；具体输出契约在 spec 固定。
2. provider 只在 `on_delta` / `on_reasoning` 非空时走流式（既有行为）；run 传 sink 后生效。
3. 在 `model/response.payload` 增加两个 durable 字段：
   - `streamed`: bool，本次响应是否收到过非空 delta；
   - `first_token_ms`: float | null，从本次 `model/request` 写出到第一个非空正文或思考 delta 的毫秒数；没有 delta 时为 null。
4. 不落 `model/delta`；`first_token_ms` 只是一个数，delta 仍是 ephemeral。
5. E1 runner 读取 `model/response.payload.first_token_ms` / `streamed`，写入报告；E1 的 `first_token_ms` 不再是恒 null（mock/real 都走 `--stream`）。

## 不做什么

- 不把 `run` 默认改成流式（避免破坏 stdout 契约）。
- 不落 delta、不改 SSE / host 流、不改 chat 渲染。
- 不新增 `model/delta` 事件类型。
- 不做首 token 的 reasoning/text 拆分；第一个非空 delta（正文或思考）即首 token。

## 人裁决（2026-12-01）

- 方案 B：给 `run` 接 streaming，把首 token 写成 durable `model/response` 字段；不改 delta 落盘。
- `run --stream` opt-in；默认不流式。
- 首 token 包含 reasoning delta；没有 delta 为 null。
