# session-stream DSH 十项对齐复核

**日期**：2026-12-09

**复核对象**：`openspec/changes/session-stream/` 的 proposal / design / 四份 spec delta / 契约页。

**证据口径（重要）**：本机**没有 DSH 一手 checkout**，我**没有读过 DSH 源码**。下表里出现的 `types.ts` / `translate.ts` / `chunk-rows.ts` / `trajectory-assistant-definition.ts` 行号，全部是 `docs/verification/tool-args-streaming-dsh-review.md` 第二轮核对表里已核对过的**二手索引**（该表声称与 commit `47f9438` 对过）。凡没有落到这组已核对行号的机制，一律记 `deferred`，不声称已对齐。

## 十项表

| # | 项 | DSH 怎样（证据等级） | mini 本 change 怎样 | 结论 |
|---|---|---|---|---|
| 1 | 形状 | `StreamChunk` 联合含 `tool-call-delta {index, id, name?, argumentsDelta}`，另有 `block-start` / `block-end`（二手：`types.ts:291-303`、`translate.ts:153-157`/`:163-169`）。 | 同样五类：`block-start` / `text-delta` / `reasoning-delta` / `tool-call-delta` / `block-end`；额外带 `step_id` / `block_index` / `kind` / `fragment`；只有 ephemeral，没有 `assistant/chunk` 持久兄弟（`design.md:5-26`）。 | **simplified**。同族命名，但字段集与持久化对不上；`step_id`/`block_index` 为 mini 扩展（无对照）。 |
| 2 | 机制 | adapter 在 wire delta 处直接发 `StreamChunk`，session/runtime 消费并落 `assistant/chunk`，trajectory 再累积 `argsRaw`（二手：`translate.ts:152-170`、`trajectory-assistant-definition.ts:134-146`）。 | provider 仍三条 sink，步循环用 `ChunkProducer` 适配成 chunk；没有 adapter→统一 chunk→事件层管道（`design.md:41-51`、`:148-157`）。 | **simplified**。proposal 已记 simplified（`proposal.md:37`），代价是块边界由适配器推断。 |
| 3 | 语义 | 空 fragment 也发（`arguments ?? ''`）、`name` 可选（二手：`translate.ts:161-169`）。 | 空工具片段在块已存在时照发；空正文/思考不开块；`block-end` 在成功/`ProviderFailure`/取消都发（`design.md:51`、`:58-60`）。 | **simplified**。空片段与 name 缺省可对上；「失败/取消也发 `block-end`」没有一手对照，是 mini 自定。 |
| 4 | 不变量 | DSH 以日志为真源，但 chunk 本身可落盘（`chunk-rows.ts:163-175`，二手）。 | chunk ephemeral，日志零写入；A–F 未触碰（`specs/session/spec.md:11`、`design.md:92-99`）。 | **aligned**。A（只追加、日志唯一真源）没有被放宽，反而比 DSH 更严；差异计入第 10 项。 |
| 5 | 面 | UI 从部分 args 派生工具摘要，日志面落 chunks（二手：`tool-call-model.ts:211-239`、`chunk-rows.ts:163-175`）。 | 四个入口消费同一流：chat/run 终端、host/serve SSE；显示原始片段，不做摘要/presenters（P4）（`design.md:101-106`、`proposal.md:30`）。 | **simplified**。人机面与日志面的投影一致，但少了 DSH 的工具专属摘要。 |
| 6 | 失败与降级 | adapter 异常被 runtime 归一化成 terminal error/aborted（二手：`types.ts:287-289`）。 | 不新增归一化层：sink 异常仍逃出 `generate`；失败词走 `ProviderFailure`；`close()` 在 `finally` 收块；慢读者丢最旧不反压（`design.md:51`、`:97`）。 | **simplified**。失败结果词不变，但缺少 DSH 的 runtime 归一化；丢最旧是 mini 自定（无对照）。 |
| 7 | 组合 | 任何消费层都可订阅 wire→chunk 管道。 | 每会话一个 `SessionStream`，`add_consumer` / `subscribe` 两个订阅点；不跨会话、不转发子会话（`design.md:28-31`、`:96`）。 | **simplified**。有了真正的订阅点，但没有 DSH 那种分层扩展；子会话实时流留 P4。 |
| 8 | 资源与约束 | 流式片段本身不设运行时上限；`MIN_RUN = 3` 只是存储折叠，不是截断（二手：`chunk-rows.ts:72-77`）。 | chunk 队列 256（沿用 `DELTA_QUEUE_MAX`）满则丢最旧；durable 队列 1024 满则 `slow_consumer` 断开（`design.md:106-111`、`session/host.py:57-60`）。 | **simplified**。新增了 DSH 没有的 256 上限；代价是可能丢掉块边界（见 proposal-review G11）。 |
| 9 | 信任与授权 | 工具参数增量只是显示事实，不改审批/沙箱边界。 | 无审批、沙箱、权限或网络行为改动（`proposal.md:30-32`、`design.md:105`）。 | **aligned**。没有新的信任边界或授权点。 |
| 10 | 回放与确定性 | `assistant/chunk` durable、可按 `seq` 回放（二手：`chunk-rows.ts:96-175`）。 | P2 ephemeral，重连不补；P3 `durable-stream-chunks` 才落日志与 `seq`（`proposal.md:27`、`docs/roadmap.md:280`）。 | **deferred**。触发条件：P3 + 人裁日志协议；P3 落地前 `host-protocol-freeze` 不得冻结帧形状。 |

## 需要人裁的 simplified / deferred 清单

> 结论只用 `aligned / simplified / deferred`；`simplified`/`deferred` 是建议，由人裁决。下面只列**有真实代价、需要人拍板**的项。

1. **形状 simplified（第 1 项）**：chunk 带 `step_id`/`block_index`，且没有 DSH 的 durable 兄弟。建议接受为 P2 过渡；代价是 P3 前帧形状不能冻结，`host-protocol-freeze` 必须排在 P3 之后（roadmap L281 已这么排）。
2. **机制 simplified（第 2 项）**：provider 三 sink 保留、会话层适配块边界。proposal 已记 simplified，建议接受；代价是块边界在重试/交错流下依赖适配器推断。
3. **语义 simplified（第 3 项）**：失败与取消也发 `block-end`，无一手对照。**需人裁**：这会让壳把被取消的块渲染成「有始有终」，是否要在 reason 上区分（或只在成功时闭合）。
4. **面 simplified（第 5 项）**：不做工具摘要/presenters。已由 P4 `tool-args-summary` 承接，建议维持 deferred。
5. **失败 simplified（第 6 项）**：慢读者丢最旧可能丢掉 `block-start`/`block-end`。**需人裁**：丢整块还是允许孤儿块；选定后写进 spec 并补判据。
6. **组合 simplified（第 7 项）**：子会话不转发实时流。已由 P4「子会话实时流」承接，建议维持 deferred。
7. **资源 simplified（第 8 项）**：256 队列上限沿用现有常量。建议接受；若第 5 条的裁决要求「整块丢」，上限的含义要一并写清。
8. **回放 deferred（第 10 项）**：P2 重连看不到过程。触发条件：P3 `durable-stream-chunks` 与日志协议人裁；在此之前 `features` 里的 `chunks` 只承诺 ephemeral，不承诺可回放。

## 与 roadmap / PRD 的口径注记

- roadmap L262 与 host-plan L22 写「`SessionStream` 同时提供 durable 与 ephemeral 两路」；本 change 只做 ephemeral。这不是 DSH 差异，是 P2/P3 分期，建议在 design 里明写扩展点（见 proposal-review G13）。
- PRD F4（L356）把「有 chunk 时规划相位可在 `model/response` 前进入」列为目标，但本 change 的交期只发 chunk、不改壳的相位推导；属 P3/P4 依赖，不构成本 change 的判据。
- PRD 附录 A（L684–685）已把 `model/chunk`（P2 ephemeral）与 `assistant/chunk`（P3 durable）分开，与本 change 一致。

## 第二轮 DSH 结论（2026-12-09）

只列有变化的项；结论与第一轮相同，仍无一手 checkout。

| # | 项 | 变化 | 结论 |
|---|---|---|---|
| 1 | 形状 | chunk 增加 `legacy_index`（不进 `model/chunk` 的 `data`）；`payload()` 逐类型固定键集已写死（`design.md:20`、`:29-35`；`specs/session/spec.md:15`）。 | 仍 **simplified**：同名五类，但字段集仍与 DSH 不同，且无 durable 兄弟。 |
| 3 | 语义 | 明确 `block-end` 只表示「不再增长」，不代表成功（`design.md:71`）；call_id 晚到已定义（`design.md:110`）。 | 仍 **simplified**：「失败/取消也收块」仍是 mini 自定，需要人裁壳侧是否把 `block-end` 当成功定稿。 |
| 6 | 失败与降级 | 慢读者丢帧改为显式客户端契约：无 `block-start` 的 delta 忽略、`model/response` 是最终真相（`design.md:111`、`:127`）。 | 仍 **simplified**：没有 DSH 的 runtime 归一化；丢帧策略是 mini 自定。 |
| 8 | 资源与约束 | 256 上限不变，补了「服务端不修补、不回放」的后果说明（`design.md:126-128`）。 | 仍 **simplified**：上限本身无 DSH 对照。 |

第 2/5/7 项仍为 simplified、第 4/9 项仍为 aligned、第 10 项仍为 deferred（P3 人裁日志协议），证据未变。
