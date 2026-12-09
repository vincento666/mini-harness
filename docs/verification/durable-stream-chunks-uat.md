# durable-stream-chunks UAT 场次

**状态**：已由独立代理执行并判决（2026-12-09；执行者与判决者均非实现者）。
**前置**：按 `docs/reference/verification-endpoint.md` 准备真实端点；mock fixture 用于 S1–S4、S6，S5 / S7 用真实 provider。

## 观察表

| 场 | 目标 | 操作 | 期望 | 判决 | 证据 |
|---|---|---|---|---|---|
| S1 | 流式入口落 chunk | `run --provider mock --fixture … --stream --events jsonl --yes -p "…"`（两步：tool_calls + 正文） | 日志在 `model/request` 后、`model/response` 前有 `assistant/chunk`；`block-start` / `block-end` 成对；无 `model/chunk` / `model/delta` 记录 | PASS | 会话 `fa47e84155944234be94b5a6136f43a4`，28 条记录、12 个 chunk；t1（`model/request` seq 4）→ chunk seq 5–12（reasoning ×2 + tool-call-delta ×2）→ `model/response` seq 13；t2（request 19）→ chunk 20–23 → response 24；`block-start`/`end` 三对（t1 的 0、1 与 t2 的 0）全配对；无 `model/chunk` / `model/delta` / `reasoning/delta`；`seq` 0–27 连续；stdout 逐行等于日志 |
| S2 | 非流式不动 | 同一 fixture 跑 `run`（不带 `--stream`），与 S1 的流式日志比较 | 日志无 `assistant/chunk`；按 `(type, payload)` 投影（不比 `seq` / `ts` / `session_id`）与 S1 相同；`replay` 退出码 0、`final_context.messages` 相同、`verified` 装配点数量相同 | PASS | 流式 `f01582b8594c424eba4138a8e40ed59b`（12 chunk）/ 非流式 `d072e10861d34535880bbe68461db7e1`（0 chunk）；投影逐项相等（排除 chunk 与 `streamed` / `first_token_ms`）；两边 `replay` 均退出 0，`verified` 各 2 点（流式 seq 3/18、非流式 3/10），`final_context` 的 messages 与 `header_fingerprint` 逐字相同 |
| S3 | 重连补过程 | 起 host，`GET /sessions/<id>/events` 读到第 2 个 chunk 断开，再带 `Last-Event-ID` 重连；另用 `?snapshot=1` 在 t3 的 chunk 已落盘、bash 仍睡眠时取基线 | 重连后 `assistant/chunk` 按 `seq` 补发、每条恰好一次；兼容 delta 不补；日志行与帧逐条对应；`?snapshot=1` 只给消息基线、不补当前步骤 chunk | PASS | 会话 `e044e8552ee3482dbd27dec6ee28051b`；首连在第 2 个 chunk 后断开（`last_id=14`），重连首帧 `id=15`，两连接 durable id 合起来恰为日志 0–20、无重复；chunk `[13,14,15,16,17]` 每条一次；重连序列无 `model/delta` / `reasoning/delta`（首连有 3 条 live delta）；每帧 `data` 与日志行逐条相等；无 `model/chunk`；`?snapshot=1` 首帧为 `snapshot`，`last_seq=31` 覆盖 t3 已落的 4 个 chunk，`messages` 等于该前缀 fold 结果，随后只出现 seq 37–40 的 t4 新 chunk（全部 > 基线），没有补历史 chunk |
| S4 | serve 与 host 等价 | 同一 fixture 分别跑 `serve --stream` 与 host（bash 睡 2 秒留连接窗口），另跑一次默认 `serve` | durable 帧（含 chunk）与兼容 delta 帧按归一化投影逐项相等；无 `model/chunk`；`serve` 默认帧数等于日志行数 | PASS | `serve --stream` 会话 `6cbf8d561e6844c3b80acdc7568e7c9a`（24 行、8 chunk），host 会话 `a577f0a999ea40d5b0b5c607d7d70619`；归一化后帧序列逐项相等（两边都是 `reasoning/delta`×2 → `model/delta`×2 → 8 个 `assistant/chunk` → … → `session/end` → `stream/end`）；两边均无 `model/chunk`；默认 `serve` 会话 `d6699151cc0d43a19eb855fec879e73d`：SSE 帧 16 = 日志 16 行、无 chunk |
| S5 | 取消收块 | 真实 provider（OpenRouter `qwen/qwen4-35b-a3b`）跑长回复，观察到 15 个 chunk 后发 SIGINT | 已开块有 `block-end`；没有伪 delta；`replay` 绿；会话按取消退出码收尾 | PASS | 会话 `fe10719147ac48aba3538b55e0c3f2b4`；26 条记录、16 个 chunk（1 `block-start` + 14 `reasoning-delta` + 1 `block-end`，唯一块配对）；退出码 5，stderr 末行 `ABORTED`；`model/response` 为 `finish_reason=interrupted` 的部分 reasoning，随后 `error/abort(ABORTED)`、`step/end` / `turn/end` / `session/end` 均 `ABORTED`；日志无 `model/delta` / `reasoning/delta` / `model/chunk`；`replay` 退出 0（`verified seq=3`） |
| S6 | 折叠不重复 | 两步流式会话（t1：正文 + `read` 工具；t2：收尾正文），对比流式与非流式的第二步装配 | 上一步 chunk 正文没有重复进入模型上下文；含/不含 chunk 的预算读数相同 | PASS | 流式 `3509185718d9424480da0efb3af24d73`（13 chunk）与非流式 `0a7df3a34d6c4c7cbc06c12583d1e445`；第二步 `context/assembled` 的 assistant 消息恰为 `["第一段正文"]`，全文出现次数 1；`budget_reading` 两边都是 233，`fold` 后的 final messages 逐条相同（`model/request` 的 payload 只有 `step_id` / `tools`，没有消息体，装配真相看 `context/assembled`） |
| S7 | 失败路径的暴露面 | 真实 provider 中途取消「带工具参数的调用」：写入 3000 字文章的 `write` 参数流式中途 SIGINT（另跑一次取消在 `glob` 派发前作对照） | 日志里新增的部分工具参数/正文只以 `assistant/chunk` 出现；与失败终态记录并列，客户端能从 `error/*` / `model/response` 判断失败 | PASS | 主证据 `30c8fbeb0d8e47eba2a4cb07c3c35b9e`：120 条记录、110 chunk（t1 两个块，75 reasoning-delta + 31 tool-call-delta）；31 个 `tool-call-delta.fragment` 拼成 120 字符的半截 `write` 参数，**没有** `tool/call` 记录，`model/response` 只有 reasoning 块（无 tool-call 块），该半截参数不出现在任何非 chunk 记录里；随后 `error/abort(ABORTED)`、`step/end` / `turn/end` / `session/end` 均 `ABORTED`，退出码 5，`replay` 退出 0；块边界 2 对全配对，无 `model/chunk` / delta 记录。对照 `a2cf554ff9dd40ea8ff21f4ed474a3ad`：取消落在 `glob` 已完整、派发之前，`tool/result` 为 `ABORTED_BEFORE_DISPATCH`，终态同为 `ABORTED` |

## 判决口径

- `PASS`：七场全部符合期望，证据可复核。
- `PASS WITH FINDINGS`：有非阻塞偏差，记录位置与影响。
- `FAIL`：任一条期望不成立，或出现未捕获异常 / 日志损坏。

## 不验什么

- 日志体积上限、存储打包、脱敏（本 change 明确不做）。
- UI 渲染与手感（没有壳）。
- 宿主协议冻结（后续 change）。

## 执行环境与复现

- 每条命令都以 `MINIHNS_HOME=/tmp/minihns-uat-<场>`、工作区与 `--session-dir` 都在 `/tmp/minihns-uat-<场>` 下跑；S1–S4、S6 用 `--provider mock --fixture`，S5 / S7 用 `set -a; . ~/.config/minihns/openrouter.env; set +a` + `--provider openrouter`（模型 `qwen/qwen4-35b-a3b`）。
- S3 / S4 的 host 用 `python -m mini_harness.cli.main host --http --port <空闲端口> --session-dir <dir> --allow-auto-approval`，`Authorization: Bearer $MINIHNS_HOST_TOKEN`；S4 的 serve 用同一条 CLI 的 `serve --http [--stream] -p … --yes`。
- S3 的 `?from=0` 语义是「seq > 0」，第一帧从 1 开始；要从含 `session/start` 的完整历史读起，不传游标（本次首连即如此）。
- S4 里被 SIGTERM 收掉的 serve 进程退出码是 -15，那是采集脚本收尾，不是会话失败；会话本身日志末尾是 `session/end(MODEL_COMPLETED)`。

## 总结论

**七场全 PASS**，无 `FAIL` / `SKIP`。durable chunk 的顺序（`model/request` → chunk → `model/response`）、`seq` 连续、`block-start`/`block-end` 配对、取消/失败路径的收块、`GET /events` 按 `seq` 重连补发且每条一次、兼容 delta 只 live 不重放、`?snapshot=1` 不补过程、`fold` / 预算 / `replay` 忽略 chunk、serve 与 host 帧等价、默认 serve 帧数等于日志行数，均在真实 CLI / SSE 与真实端点上成立。

## 遗留与附注（非阻塞）

1. S7 的措辞「部分工具参数/正文只以 `assistant/chunk` 出现」需要按两类事实读：**工具参数半截片段**只存在于 chunk（本次 31 个 fragment 拼成半截 `write` 参数，无 `tool/call`、`model/response` 无 tool-call 块，且拼串不出现在其它记录）；**已交付的思考/正文前缀**在取消时仍会进入 `interrupted` 的 `model/response`——这是 P2 既有行为（本次 diff 未改 `_abort_turn` / `_streamed_prefix`），不是本 change 新增的重复载体。若后续要求「正文前缀也只落 chunk」，那是新决策，需另立判据与 ADR。
2. S6 没有 `context/budget` 事件（全仓库无此类型）；预算读数用 `budget_reading(events, fold(events).messages)` 直接从两份日志算出并比较（233 = 233），不依赖日志里新增记录。
3. S5 的取消落在 reasoning 流；S7 主证据落在 tool 参数流、对照落在工具派发前。三类取消位置都验证了 `block-end` 与 `ABORTED` 终态，但**未**制造 provider 5xx / 网络中断类失败（真实端点下不可控）；该分支由 seam ① 的 `ProviderFailure` 单测覆盖，本 UAT 不声称覆盖。
4. 本 change 明确不做日志体积上限与脱敏；本次真实端点一次取消产生了 998 个 chunk（约 1000 行），与 design D5 的线性增长判断一致，但未做体积门禁。
