# session-stream UAT 场次

**状态**：propose 骨架（2026-12-09）。apply 后由独立代理执行并独立判决；需要人现场判断的场次先问人。

**前置**：分支 `change/session-stream` 的门禁已绿；准备一份带 reasoning、正文与工具参数片段的 mock fixture；host 用 `MINIHNS_HOST_TOKEN` 起在本机 loopback。

## 场次

### S1 `run --stream` 的终端语义

- 操作：用同一 fixture 跑 `minihns run --stream -p "任务" --provider mock --fixture <f>`。
- 预期：stdout 出现正文；stderr 有 `[thinking]`、`[answer]`、`[tool] <name> <参数片段>` 与
  `[tool] <name> -> <结果>`；退出码 0。

### S2 `chat` 与 `run --stream` 一致

- 操作：同一 fixture 跑 `minihns chat --provider mock --fixture <f>`，输入一行触发一轮。
- 预期：stderr 的思考行、工具参数行与结果行内容/顺序与 S1 相同；stdout 正文相同；另跑
  `chat --no-stream`，`model/response.streamed` 仍为 `false`。

### S3 host 的 chunk 先于 `tool/call`

- 操作：起 `minihns host --http`，创建会话、发消息，用客户端读 `/sessions/{id}/events`。
- 预期：`tool/call` 帧之前出现 `event: model/chunk` 的 `tool-call-delta`，`data` 与 fixture
  片段一致、无 `id`；`/health.features` 含 `delta` 与 `chunks`；日志文件里没有 chunk 记录。

### S4 `serve --stream` 与 host 帧序列相等

- 操作：同一 fixture 分别跑 `serve --stream` 与 host，记录帧序列到收尾。
- 预期：durable 帧、`model/delta` / `reasoning/delta`、`model/chunk` 按 event 名与 data 逐项
  相等（排除整条 `session/start` 并把 `model/response.first_token_ms` 归一化）；`serve` 收尾发
  `stream/end`（`reason=session_ended`）。

### S5 `serve` 默认不变

- 操作：同一 fixture 跑 `minihns serve`（不带 `--stream`），读完 `/events`。
- 预期：帧数等于日志行数；没有 `model/delta` / `reasoning/delta` / `model/chunk`；退出码 0。

### S6 日志与 replay 不变

- 操作：对 S1/S3/S4 的日志执行 `minihns replay <session_id>`。
- 预期：退出码 0；折叠结果与同内容的不流式会话一致；日志里没有 chunk 类型。

## 观察表

| 场次 | 操作 | 预期 | 实测 | 判决 | 备注 |
|---|---|---|---|---|---|
| S1 | | | | | |
| S2 | | | | | |
| S3 | | | | | |
| S4 | | | | | |
| S5 | | | | | |
| S6 | | | | | |
