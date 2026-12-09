# 验证契约

**日期**：2026-12-09。这是 propose 的契约页；独立复核通过、人裁日志协议后进入 apply。

## 目标

让流式入口把每个 `StreamChunk` 按同一信封写成 `assistant/chunk` durable 记录，重连与事后都能按 `seq` 回放过程；非流式入口的日志逐点不变，`fold` / 预算 / `replay` 不受 chunk 影响，`model/response` 仍是定稿真相。

## 可观察行为

1. 流式入口（`chat --stream`、`run --stream`、`run --events jsonl --stream`、`serve --stream`、host）的日志在 `model/request` 之后、本步终端记录之前出现 `assistant/chunk`；非流式入口（`chat --no-stream`、`run` 默认、`run --events jsonl`、`serve` 默认、子会话）没有 chunk（seam ⑥）。
2. `assistant/chunk` 的 `payload` 与 P2 `model/chunk` 的 `data`（仅作形状基准，P3 已删除该帧）逐键相等，且带 `id=seq`、参与游标；重连按序补发，每条恰好一次（seam ⑥）。
3. host / `serve --stream` 不再发 `model/chunk`，只发 `assistant/chunk` durable 帧与无 `id` 的兼容 delta；`serve --stream` 与 host 同 fixture 的帧序列按归一化投影逐项相等（seam ⑥）。
4. `fold` / 上下文装配 / 窗口预算 / `replay` 忽略 chunk：与同一 fixture 的非流式日志比较，折叠消息列表、预算读数、`final_context.messages` 相同；正文在该步的折叠消息里恰好出现一次（seam ① + ⑥）。
5. chunk 追加失败是 `LOG_WRITE_FAILED`：步循环消费失败结果、该步不写成功形态的 `model/response`；CLI 退出码映射仍为 1，host 按既有错误路径收尾；取消、provider 失败与溢出重试路径有明确边界（seam ①）。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | seam ⑥：八种组合逐一点名——`chat --stream` 有、`chat --no-stream` 无、`run --stream` 有、`run` 默认无、`run --events jsonl`（无 `--stream`）无、`run --events jsonl --stream` 有、`serve --stream` 有、`serve` 默认无；`run --stream --events jsonl` 的日志顺序为 `model/request` → chunk → `model/response`；取消与 `ProviderFailure` 的流式 fixture 有配对的 `block-end`（写失败/硬杀除外） |
| 2 | seam ⑥：host SSE 的每条 `assistant/chunk` 帧有 `id`，`data` 等于日志整行；`?from=<chunk 前>` 重连后 chunk 按序出现且每条一次；`payload` 与同一 fixture 的 `StreamChunk.payload()` 逐键相等；日志内 `seq` 全局唯一且严格 +1（含 chunk） |
| 3 | seam ⑥：host 与 `serve --stream` 的事件流没有 `event: model/chunk`；两边帧序列按 `_normalized_frames` 投影（排除 `session/start`、`user/message`、`context/assembled`、`model/request.tools` 与 `seq` / `ts` / `session_id`，归一化 `first_token_ms`）逐项相等；兼容 delta 在本步 `model/response` 之前；`serve` 默认无 chunk、帧数等于日志行数 |
| 4 | seam ①：`fold` 对含 chunk 的日志返回与去掉 chunk 后相同的消息列表，正文在该 `step_id` 的消息里恰好一次；含/不含 chunk 的 `budget_reading` 相同；seam ⑥：与非流式同内容日志比较，`replay` 退出码 0、无 `REPLAY_MISMATCH`、`final_context.messages` 相同、`verified` 装配点数量相同（不比 `seq` 数字与 `ts` / `session_id`） |
| 5 | seam ①：注入一个只对 `assistant/chunk` 返回 `LogWriteFailure`、其余追加成功的 `EventLog`（或等价 fake），断言 `TurnOutcome.failure_code == "LOG_WRITE_FAILED"`、该步没有成功形态的 `model/response`、已写 chunk 保留；`SessionStream.write_failure` 置位后不再调用 sink、不抛异常；溢出恢复在已产生 chunk 后不发起第二次 `generate`；seam ⑥：CLI 退出码映射仍为 1（不声称确定性卡在 chunk 上） |

## 坏法清单（变异种子 → 判据）

| # | 坏法 | 对应判据 |
|---|---|---|
| 1 | chunk 不落日志，或非流式入口也落 | 行为 1 |
| 2 | chunk 落在 `model/response` 之后或 `model/request` 之前 | 行为 1 |
| 3 | durable payload 与 `StreamChunk.payload()` 不同（缺键、改名、写入 `legacy_index`） | 行为 2 |
| 4 | `fold` 把 chunk 折成消息，模型上下文重复正文 | 行为 4 |
| 5 | `replay` 因 chunk 改变退出码、多打印或重算不一致 | 行为 4 |
| 6 | chunk 不推进 `seq`，或多条共用 `seq` | 行为 2（`seq` 严格 +1） |
| 7 | 取消 / 失败缺 `block-end` | 行为 1 |
| 8 | host 仍发 ephemeral `model/chunk` | 行为 3 |
| 9 | `serve --stream` 不回放 chunk，或默认 serve 回放 chunk | 行为 1、3 |
| 10 | 重连丢 chunk，或重放兼容 delta | 行为 2、3 |
| 11 | chunk 追加失败被静默忽略 | 行为 5 |
| 12 | `assistant/chunk` 被词表拒绝并改写成 `error/internal` | 行为 2（读回类型） |
| 13 | 写入时脱敏/截断导致 chunk 与 `model/response` 不一致 | 行为 2、4 |
| 14 | 空 text/reasoning 片段也落 chunk | 行为 1（fixture 空片段） |
| 15 | 已产生 chunk 的 attempt 仍重试，两次 attempt 混块 | 行为 5（重试边界） |

## 不验什么

- DSH 式存储打包（`tool-call-chunks`）、保留上限、轮转、压缩、脱敏。
- 工具执行期 stdout 增量、子会话实时流、工具摘要 / presenters（P4）。
- 宿主协议冻结（`host-protocol-freeze`）；兼容 delta 帧的删除。
- `schema_version` 迁移；旧版本二进制读新日志的前向兼容。
- `?snapshot=1` 的过程回放：snapshot 只给消息基线，过程要用 `?from=` / `Last-Event-ID`。
- host 的进程退出码（host 是常驻服务，失败按既有错误路径上报）。
- 确定性触发「chunk 追加失败」的黑盒场景；该路径由 seam ① 的 fake 覆盖，seam ⑥ 只回归退出码映射。
- UI 的 provisional 渲染与视觉。

## DSH 对照

- `assistant/chunk` 同名、持久化：二手索引 `types.ts:266`、`agent.ts:349`、`chunk-rows.ts`（行号两份二手来源不一致，不能当强证据）。本机无一手 checkout，十项结论见 `docs/verification/durable-stream-chunks-dsh-review.md`。
- 形状 / 机制 / 存储 / 回放 / 模型上下文 / 过渡帧均标 `simplified`，并写明代价；保留与脱敏**无对照**。
- mini 扩展：`step_id` / `block_index`、一 chunk 一条记录、兼容 delta 帧、「无 chunk 才重试」，均无对照。

## 已定 / 推迟

- 落盘粒度、落盘入口、原样保留、删除 `model/chunk`、snapshot 不补过程：见 proposal「人裁项」；人确认后才 apply。
- 保留上限 / 脱敏 / 存储打包：推迟；触发条件是日志体积成为真实问题或安全面要求变化。
- ADR-0032 的 `superseded` 标记在 proposal 获批时落；ADR-0058 保留「重试只在首 delta 之前」并加强为「产生任何 chunk 之后不重试」。
