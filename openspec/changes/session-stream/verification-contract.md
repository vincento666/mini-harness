# 验证契约

**日期**：2026-12-09。这是 propose 的契约页；独立复核通过后进入 apply。

## 目标

让四个入口（chat / run / serve / host）消费会话层同一条 ephemeral chunk 流：正文、思考与工具参数增量在会话层产生一次，入口只换渲染器；chunk 不落日志，host 与 `serve --stream` 的帧序列等价，旧 delta 帧继续可用。

## 可观察行为

1. 步循环产生 `block-start` / `text-delta` / `reasoning-delta` / `tool-call-delta` / `block-end`，块号按步递增、成对闭合；日志零写入（seam ①）。
2. `chat --stream` 与 `run --stream` 用同一渲染器与 tool observer：正文 stdout，思考与工具行 stderr；`run --stream` 出现 `[tool]` 行；`chat --no-stream` / `run` 默认仍是 `streamed=false`（seam ⑥）。
3. host 在 `tool/call` 之前发 `tool-call-delta` 的 `model/chunk` 帧，帧无 `id`、不落日志；兼容 `model/delta` / `reasoning/delta` 帧仍在（seam ⑥）。
4. `serve --stream` 与 host 同 fixture 的 durable + ephemeral 帧序列逐项相等；不带 `--stream` 时帧数仍等于日志行数且无增量帧（seam ⑥）。
5. 同一 fixture 下四个入口的日志事件类型与载荷，排除入口派生项（`session/start`、`user/message`、`context/assembled` 的系统提示与 `header_fingerprint`、`model/request.tools`）并归一化 `first_token_ms` 后逐点相同；`replay` 与加本能力之前逐点相同（seam ⑥）。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ①：记录 consumer 收到 reasoning → text → tool 的 chunk 序列；每个 `block-start` 有配对 `block-end`；空 text/reasoning 片段不开块、不发兼容帧；取消与 `ProviderFailure` 也收到 `block-end`；`legacy_index` 按步递增；队列满丢最旧且不抛、durable 不受影响；日志里没有 chunk 类型 |
| 2 | seam ⑥：同一带工具 fixture 分别跑 `run --stream` 与 `chat --stream`，两者 stderr 的 `[tool]` 参数行与结果行内容/顺序一致，stdout 正文一致；`run --stream --events jsonl` 的 stdout 仍只含 durable 日志；`chat --no-stream` / `run` 的 `model/response.streamed` 为 `false` |
| 3 | seam ⑥：host SSE 在 `tool/call` 前出现 `model/chunk`（`tool-call-delta`），`data` 键集与值逐项等于 fixture 片段；该帧无 `id`；日志无 chunk；`model/delta` / `reasoning/delta` 帧仍在且无 `id`，`reasoning/delta` 带 `kind:"reasoning"` |
| 4 | seam ⑥：同一 fixture 的 `serve --stream` 与 host 读到收尾，durable 帧、兼容 delta 帧、`model/chunk` 帧按 event 名与 data 逐项相等（排除 `session/start` 与 `first_token_ms`）；`serve` 不带 `--stream` 时帧数等于日志行数且无 `model/delta` / `reasoning/delta` / `model/chunk` |
| 5 | seam ⑥：四份日志（`run --events jsonl --stream` / `chat --stream` 日志 / `serve --stream` 日志 / host 日志）事件类型与载荷排除 `session/start`、归一化 `first_token_ms` 后逐字段相等；`replay` 退出码 0 且与无流式同内容日志折叠结果一致 |

## 坏法清单（变异种子）

1. chunk 写进日志或新增事件类型。
2. `model/chunk` 帧带 `id` 或参与 `Last-Event-ID`。
3. 没有 `block-start` / `block-end`，或只在第一步发。
4. host 不发 `tool-call-delta` 的 `model/chunk`。
5. 兼容 delta 不再发（删旧帧）。
6. `serve` 默认也发 chunk。
7. host 与 serve 的冲刷顺序不同（chunk 落在 `model/response` 之后或 `model/request` 之前）。
8. `run --stream` 不装 tool observer。
9. 空 text/reasoning 片段也开块。
10. 取消/失败路径不发 `block-end`，或补发伪 delta。
11. `legacy_index` 每连接从 0 重来（中途连接序号回退）。
12. 首片段无 `call_id` 时不开块 / 后续不更新，块无法关联。
13. 丢帧后把孤儿 delta 当完整块。
14. chunk 队列满时抛错、阻塞 provider，或让 durable 日志 / `tool/call` 少一条。

## 不验什么

- durable chunk 落日志、`seq` 回放、断线补过程（P3 `durable-stream-chunks`）。
- provider `generate` 契约与 adapter 内部解析。
- 工具摘要 / presenters / 工具输出增量 / 子会话实时流（P4）。
- 壳的 provisional 渲染与视觉；未知 chunk 类型的 UI 降级只作为客户端约定，不在本 change 实现。
- 多用户、ring buffer、`snapshot` 补 chunk。

## DSH 对照

`block-start` / `block-end` / `tool-call-delta` 的同名形状只作二手索引：
`types.ts:291-303`、`translate.ts:152-170`（见 `docs/verification/tool-args-streaming-dsh-review.md`）。
`step_id` / `block_index` / ephemeral / 兼容双发 / `health.features` 是 mini 扩展，**无对照**。
本机无一手 checkout，十项结论见 `docs/verification/session-stream-dsh-review.md`。

## 已定 / 推迟

- 兼容双发（旧 delta + 新 chunk）在 P3 `durable-stream-chunks` 定稿后复审是否删除旧帧；本
  change 保留旧帧，保证旧客户端与既有判据不变。
- `block-end` 在失败/取消路径也发（流良构）；若壳侧要求只在成功时发，P3 前再改。
