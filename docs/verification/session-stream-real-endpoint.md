# session-stream 真实端点验收

**日期**：2026-12-09。**端点** `https://openrouter.ai/api/v1`、模型 `qwen/qwen3.8-27b`、密钥变量
`OPENROUTER_API_KEY`（本机 `~/.config/minihns/openrouter.env`，跑前 source；不进仓库、不进日志）。

**口径**（ADR-0024）：不进 CI、不替代门禁，只回答「接上真端点后，四入口的 chunk 流、兼容 delta
帧与日志是否仍符合 session-stream 的契约」。

## 场次

| # | 命令 | 要观察的值 | 结果 |
|---|---|---|---|
| 1 | `uv run minihns run --stream --events jsonl --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY --workspace .tmp/verify/session-stream-real/ws --session-dir .tmp/verify/session-stream-real/sessions --sandbox workspace-write --yes -p "请先用 bash 执行 echo SESSION_STREAM_REAL，再回答 done。"` | 退出码；stdout 是否只含 durable 日志；`model/response.streamed`；日志里是否有 chunk；`tool/call` 参数 | **通过**：退出码 0；会话 `bd8dca5907eb440f879a8e607001dbc4`；stdout 16 行与日志逐字节相等；`streamed=true`、`first_token_ms≈2216.8`；日志 16 条事件无 chunk 类型；`tool/call` 参数 `{"command": "echo SESSION_STREAM_REAL"}` |
| 2 | `uv run minihns serve --http --stream --provider openrouter --model qwen/qwen3.8-27b --api-key-env OPENROUTER_API_KEY --workspace .tmp/verify/session-stream-real/ws --sandbox workspace-write --yes -p "请先用 bash 执行 echo SESSION_STREAM_REAL，再回答 done。"`，客户端读 `/events` 到 `stream/end` | 帧数；首帧顺序；`model/chunk` 是否在 `model/request` 之后、`tool/call` 之前；帧是否带 `id`；兼容 delta 是否仍在；收尾帧 | **通过**：会话 `e07019c7442d408d9d5cd3f18e26d37c`，68 帧；`model/request`(第 5) → 首个 `model/chunk`(第 6) → `tool-call-delta`(第 29-33) → `tool/call`(第 36)；所有 `model/chunk` 无 `id`；18 条兼容 delta（`reasoning/delta` 带 `kind:"reasoning"`，`model/delta` 无 `kind`）；收尾 `stream/end{reason:"session_ended"}` |
| 3 | 检查场次 2 的 SSE durable 帧与同会话日志 | 两边是否逐条相等；日志是否有 chunk | **通过**：durable 帧 16 条与日志 16 条逐字段相等；日志无 chunk 记录 |
| 4 | 检查场次 2 的 chunk 形状 | 五类 chunk 是否都出现、`block-start` / `block-end` 是否成对、块号是否按步递增 | **通过**：出现 `block-start` / `reasoning-delta` / `text-delta` / `tool-call-delta` / `block-end`；两步各 2-3 个块，块号从 0 递增；每块有配对 `block-end`；工具块在 `tool/call` 前闭合 |
| 5 | 检查场次 2 的兼容序号 | `model/delta` / `reasoning/delta` 的 `index` 口径 | **通过**：`reasoning/delta` 在同一步内 0..n 递增；`model/delta` 每步正文从 0 起（与既有「该步正文增量序号」口径一致，跨步不累计） |

## 结论

真实端点上：

- `run --stream` 的 stdout 仍只出 durable 日志，`streamed` / `first_token_ms` 为真，日志零 chunk。
- `serve --stream` 在 `model/request` 之后、`tool/call` 之前把思考、正文与工具参数片段按块发出，
  `block-start` / `block-end` 成对；兼容 `model/delta` / `reasoning/delta` 帧继续可用且无 `id`。
- `serve` 的 SSE durable 帧与同会话日志逐条相等；收尾发 `stream/end{reason:"session_ended"}`。
- 日志里没有 chunk 类型，`tool/call` 只带完整 `arguments`。

## 排除项

- `replay` 的逐点不变由门禁用例覆盖（`test_cli_replay.py` 与全量回归），本场次不重复跑。
- host 的 SSE 形状与 serve 共用同一编码/冲刷器，且由 seam ⑥ 的 host 用例与 UAT S3/S4 覆盖；
  本轮真端点只抽 serve 一条链路，避免重复消耗 token。
- 不测 Ctrl-C、tty 观感与多客户端重连：由 UAT 场次与单测覆盖。
- 本轮没有新增运行时依赖、事件类型或 payload 字段。
