# 壳前流式欠债规划（host 端，v2）

**状态**：2026-12-07 人裁后修订。原 `host-tool-delta-frames`（独立 `tool-call/delta` 帧）**被本版取代**：流在**会话层**统一，host 只是四个入口之一；chat/run/serve/host 消费同一条流。

**人裁结论**：

- **v1 只做单用户远程**（一个 owner，多设备/标签页）；多用户（账号、会话归属、隔离、配额、审计）**无限期后置、不排期**，只有人重新裁决才启动。
- 壳前做 **P2 统一 ephemeral chunk**；中途重连采用 **durable chunks**，不采用 ring buffer。
- **入口对齐**：chunk 与日志事件在会话层产生一次，入口只换渲染器；chat/run 必须能复现 host 的等价事件。

## 目标形态

一条模型流，一个 chunk 信封，四个入口共用：

```text
provider → StreamChunk → 步循环 → SessionStream ─┬─ chat 终端渲染
                                                    ├─ run 终端 / jsonl
                                                    ├─ serve SSE（单会话调试）
                                                    └─ host SSE（多会话生产）
```

- `SessionStream` 同时提供 durable（日志 append，带 `seq`）与 ephemeral（`StreamChunk`）两路。
- chat 与 `run --stream` 共用终端渲染器与 tool observer；serve 与 host 共用 SSE 帧编码（现已复用 `sse_frame`，但装配要一并统一）。
- `run --events jsonl` 输出 durable 记录，逐字段等于 host durable 帧；`serve --stream` 输出与 host 等价的 durable + ephemeral 帧序列，作为 host 的帧级调试面。

## 分阶段

| 阶段 | change | 内容 | 前置 |
|---|---|---|---|
| P1 | `host-single-user-remote` | HTTPS/反代、单 token 头与轮换、Origin/CSRF、限流、连接与体量上限 | 远程暴露前 |
| P1 | `m15b-write-deny` | 绑非 loopback 前的文件写拒绝与路径边界 | PRD C 账 |
| P2 | `session-stream` | 会话层统一 `StreamChunk`；provider/循环只产出一条流；chat/run/serve/host 全部改为消费同一条流；chat 与 `run --stream` 共用终端渲染与 tool observer；`serve --stream` 复用 host 帧编码 | 本件 `tool-args-streaming` 落地 |
| P3 | `durable-stream-chunks` | 增加 chunk 日志事件、保留/折叠/脱敏策略、`seq` 回放；复审 ADR-0032；SSE 可回放 | 上一项；人裁日志协议 |
| 壳前收口 | `host-protocol-freeze` | 冻结宿主协议 v1：端点、帧、状态码、`features` 语义 | `session-stream` + durable 形状定稿后 |
| 不排期 | 多用户套件（若人重新裁决） | 账号、会话归属、每用户 workspace、配额、审计、管理员 | 单用户基线 + durable chunks；**无限期后置** |
| 取消 | `host-tool-delta-frames` / `stream-chunk-envelope` / `host-stream-chunks` | 原独立帧与分步方案 | 合并进 `session-stream` |

## 协议（目标形态）

- durable 帧：`event: assistant/chunk`，`id: <seq>`，`data` 是 chunk 记录；参与 `Last-Event-ID`。
- ephemeral 帧（过渡/低延迟）：`event: model/chunk`，无 `id`；`features` 标记 `chunks`。
- `tool-call-delta` 的 `data`：`{step_id,index,call_id,name,fragment}`，外加 chunk 公共字段。
- `tool/call` durable 仍是执行开始的真相；chunk 里的是生成中的 provisional 参数。
- 工具执行期 stdout 增量仍不在本规划（DSH 也不推；另见 `tool-output-deltas`）。

## 壳侧契约

- 收到 chunk：按 `(step_id,index)` 建 provisional 块/工具行；`tool-call-delta` 累积原始片段。
- `tool/call` durable 到达：按 `tool_call_id` 提升，完整 `arguments` 覆盖 provisional。
- 重连：有 durable chunks 时从游标补；没有时丢弃 provisional，靠 `snapshot` + durable 重建。
- 未知 chunk 类型：忽略并继续；`features` 不含 `chunks` 时退回现有 `model/delta` / `reasoning/delta`。
- 参数显示：v1 可用原始片段；摘要与 `presentCall/presentResult` 是 P4，不在本规划。

## 判据（seam ⑥，P2 阶段）

- SSE 在 `tool/call` 之前出现 chunk 帧，`data` 逐字段等于 provider 片段；日志无记录（P2）。
- `features` 含 `chunks`；旧客户端行为不变。
- 重连（P3）：从游标补到 chunk，durable `tool/call` 仍完整；不产生假工具。
- 流中断：没有 durable `tool/call`，provisional 由壳丢弃。
- 慢读者不反压（ephemeral 阶段队列满丢最旧）；durable 阶段序列不缺。
- **入口对齐**：同一 fixture 下，chat/run/serve/host 的日志事件类型与载荷逐点相同（除 `session/start.entry`）；chunk 序列逐项相同；`run --events jsonl` 与 host durable 帧逐字段相等；`serve --stream` 与 host 同 fixture 的帧序列相等；`run --stream` 与 chat 一样出现 tool 事件行。

## 与 DSH 的差异

DSH 的 `assistant/chunk` 一律 durable 并可回放；mini P2 先做 ephemeral 形状（过渡），P3 再对齐 durable。P2 的代价是重连仍看不到过程；P3 落地后对齐。ADR 0032 在 P3 时复审；本件只记过渡形态。

## v1 单用户远程的前置（与 chunk 独立）

`host-single-user-remote` 必须先于远程暴露：HTTPS/反代、token 只走 `Authorization`、Origin/CSRF、限流与连接上限；绑非 loopback 前完成 `m15b-write-deny`；`host-protocol-freeze` 在 `session-stream` 与 durable 形状定稿后、壳开工前完成。多用户（账号、归属、隔离、配额、审计）**无限期后置、不排期**，只有人重新裁决才启动，不在本规划内。chunk 可回放只解决「过程可见」，不解决「谁能看、能操作谁的工作区」。
