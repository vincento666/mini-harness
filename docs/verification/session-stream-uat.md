# session-stream UAT 场次

**状态**：2026-12-09 apply 后独立执行与判决。独立代理执行、独立判决，S1–S6 全部 PASS；执行环境全部隔离在 `/tmp/session-stream-uat/`（`MINIHNS_HOME`、workspace、session 目录都在其下）。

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
| S1 | `run --stream --yes -p "任务" --provider mock --fixture fixture.json --workspace /tmp/session-stream-uat/ws --session-dir /tmp/session-stream-uat/sessions` | stdout 有正文；stderr 有 `[thinking]`、`[answer]`、`[tool] bash {"command":` 与 `[tool] bash -> OK: 退出码 0 UAT_STREAM_CHECK`；退出码 0 | 退出码 0；stdout=`完成` + session id `ff05ec6618b44f49aae252904997d467`；stderr 依次为 `工作区 …`、`[thinking]`、`想一下`、`[tool] bash {"command":`、`[tool] bash -> OK: 退出码 0 UAT_STREAM_CHECK `、`再想`、`[answer]` | PASS | 首次未带 `--yes` 时 bash 审批不可用（退出码 3、`APPROVAL_UNAVAILABLE`），加 `--yes` 后按预期通过；这是 UAT 环境参数，不是实现失败 |
| S2 | `printf '任务\n' \| chat --stream …` 与 `printf '任务\n' \| chat --no-stream …` | 流式 stderr 的思考/工具参数/结果行与 S1 同内容同顺序，stdout 正文相同；no-stream 的 `model/response.streamed` 为 `false` | 流式 stdout=`> 完成`；stderr 去掉 `会话 …` 头后与 S1 逐行相同（`[thinking]`/`想一下`/`[tool] bash {"command":`/`[tool] bash -> OK: 退出码 0 UAT_STREAM_CHECK `/`再想`/`[answer]`）；流式日志 `5c1b…` 两条 `model/response.streamed=true`；no-stream 日志 `54f3…` 两条 `streamed=false`、`first_token_ms=null`；两者退出码均 0 | PASS | chat 默认就是流式；stdout 多了 REPL 提示符 `> ` |
| S3 | `host --http --port <free> --session-dir … --workspace … --allow-auto-approval`；`POST /sessions`（mock+fixture+approval auto）→ 连 `/sessions/{id}/events` → `POST /messages` | tool/call 前有 `model/chunk` 的 tool-call-delta，data 与 fixture 片段一致且无 `id`；`/health.features` 含 `delta` 与 `chunks`；日志无 chunk | `/health.features=["delta","chunks"]`；session `2f9438b3dd8d41e285f9632e511a8aba` 共 37 帧；首个 `model/chunk` 在第 6 帧、`tool/call` 在第 14 帧；tool-call-delta data=`{"type":"tool-call-delta","step_id":"t1","block_index":1,"index":0,"call_id":"c1","name":"bash","fragment":"{\"command\":"}`；14 条 chunk 帧全无 `id`；日志 17 行，`model/chunk`/`model/delta` 均不出现 | PASS | 日志同时不含 `reasoning/delta`；`user/message` 在第 2 帧，证明流由客户端发消息触发 |
| S4 | 同一份慢速 fixture（首步 `sleep 2`、第二步带 reasoning 与 tool_deltas）分别跑 `serve --http --stream` 与 host，读帧到收尾 | durable 帧、`model/delta`/`reasoning/delta`、`model/chunk` 按 event+data 逐项相等；serve 收尾 `stream/end` 的 `reason=session_ended` | host 44 帧、serve 43 帧（host 多一条 `user/message`）；归一化后 39==39，`EQUAL True`；两侧 chunk 均为 14 条且类型计数相同（block-start 4 / block-end 4 / reasoning-delta 3 / text-delta 2 / tool-call-delta 1）；两侧 `model/delta` 2、`reasoning/delta` 3；serve 末帧 `event=stream/end, data={"reason": "session_ended"}`，退出码 0 | PASS | 瞬时 fixture 会在客户端连上前跑完，S4 用慢速 fixture（serve/host 两侧同一份）。排除的入口派生项：整条 `session/start`、`user/message`、`context/assembled`，`model/request.payload.tools`，`model/response.first_token_ms`，以及每条记录的 `session_id`/`ts`/`seq`；host 的宿主工具（present/ask_user）只体现在这些派生项里 |
| S5 | `serve --http`（不带 `--stream`），同一慢速 fixture，读完 `/events` | 帧数等于日志行数；无 `model/delta`/`reasoning/delta`/`model/chunk`；退出码 0 | session `96da310ca27a4c4c8ae71e8963e48f1f`；帧数 23，日志行数 23；事件里 `model/chunk`/`model/delta`/`reasoning/delta` 均为空列表；退出码 0；末帧为 `session/end`（默认模式不发 `stream/end`） | PASS | 23 帧与日志 23 行逐条对应 |
| S6 | 对 S1/S3/S4/S5 的日志跑 `replay <session_id> --session-dir <dir>`；另跑一次同 fixture 的不流式 `run` 作对照 | 退出码 0；折叠结果与同内容的不流式会话一致；日志无 chunk 类型 | 六次 replay 全部退出码 0：S1 `verified seq=3/10`、S3 `seq=4/11`、S4 host `seq=4/11/18`、S4 serve `seq=3/10/17`、S5 `seq=3/10/17`；S1 与不流式 run（`84e5…`）的 replay 输出 `diff` 为空（IDENTICAL）；S4 serve 与 S5 的 replay 输出 `diff` 为空（IDENTICAL）；全部相关日志无 `model/chunk` 与 `model/delta`/`reasoning/delta` | PASS | 折叠差异只来自入口派生的系统提示工具表（host 有 present/ask_user），同一入口的 stream 与非 stream 折叠逐字节一致；replay 输出不含流式专用内容 |
