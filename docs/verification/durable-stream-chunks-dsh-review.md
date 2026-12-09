# durable-stream-chunks DSH 十项对齐复核

**日期**：2026-12-09

**复核对象**：`openspec/changes/durable-stream-chunks/` 的 proposal / design / verification-contract / tasks / 六份 spec delta。

**证据口径**：本机**没有 DSH 一手 checkout**，本复核**没有读过 DSH 源码**。下表所有 DSH 行号都只转述 `docs/verification/tool-args-streaming-host-inventory-review.md` 里已核对的二手引用（该文自称对 commit `47f9438` 的本地 checkout 做过核对）；没有落到这组引用的 DSH 机制一律写「无对照」，不升格为 aligned。mini 侧引用的是本仓库当前源码与 change 文件。

**总判定**：**GAPS**。blocker 1 条（重试/溢出恢复路径与 durable chunk 未定义）、high 4 条（块配对不变量、暴露面论述、保留/脱敏无对照、snapshot 回放缺口）、medium 5 条、low 5 条。十项中 4 项 aligned（第 2/4/9/10）、6 项 simplified，没有 deferred；主要问题不在「要不要落盘」，而在落盘后的边界语义没写全。

## 十项表

| # | 项 | DSH 怎样（二手证据） | mini 本 change 怎样 | 结论与依据 |
|---|---|---|---|---|
| 1 | 形状 | `assistant/chunk` 是会话事件（inventory:22，`core/session/src/types.ts:266`）。模型流 chunk 含 `block-start` / `text-delta` / `reasoning-delta` / `tool-call-delta` / `block-end`；`usage` / `finish` 也在 `assistant/chunk` 里（inventory:44）。连续工具参数分片在**存储层**打包成 `tool-call-chunks`（inventory:26，`chunk-rows.ts:51-70,192-210`）。`tool-call-delta` 字段是 `{index,id,name?,argumentsDelta}`（inventory:25）。 | 新增 `assistant/chunk`，`payload` 就是 `StreamChunk.payload()`（design:7-17）：五类 `block-start` / `text-delta` / `reasoning-delta` / `tool-call-delta` / `block-end`；每条一个 chunk，不打包；额外带 `step_id` / `block_index`；`legacy_index` 不进 payload；工具字段是 `{index,call_id,name,fragment}`，`name` 恒为字符串。 | **simplified**。同名同族，但不是逐字段同构：mini 少了 `usage` / `finish` 两类 chunk，工具字段名与缺省也不同（`call_id`/`fragment` vs `id`/`argumentsDelta`，`name` 恒存在 vs 可选）；`step_id` / `block_index` 是一 chunk 一条记录之外的扩展。proposal:44 写「同名、同五类」不足以覆盖这些差异，见 GAP-M1。依据：inventory:22/25/44、design:7-17、session delta:11。 |
| 2 | 机制 | agent loop 逐 chunk append 进会话日志（inventory:26，`core/agent-loop/src/agent.ts:349`）；客户端从会话事件/重拉 history 得到 chunk。 | `SessionStream.publish` 单点先 append durable、再消费者、再 SSE 队列（design:19-36）；入口只负责装 sink；`ChunkProducer` 在步循环里发块边界（design:54-71、`loop/turn_loop.py:1451`）。 | **aligned（单次请求路径）**。append 发生在请求之后、终端记录之前的时序与 DSH 同效，只是所有权从 agent loop 挪到会话层。**但**重试/溢出恢复会再次调用 `generate` 且复用同一 producer，机制未定义，见 GAP-B1。依据：inventory:26、design:19-36。 |
| 3 | 语义 | DSH 的**模型 chunk** 没有 durable / ephemeral 之分，全部写进会话日志（inventory:14）。默认值、非法 chunk、写失败、保留/脱敏策略，所给二手索引未涉及。 | 只有流式入口落 durable：`chat --stream` / `run --stream` / `serve --stream` / `host`；非流式入口不装 sink（proposal:12、design:38-52）。`assistant/chunk` 是过程事实，不表示块成功；未知 chunk 类型客户端忽略；追加失败是 `LOG_WRITE_FAILED`，停写并以退出码 1 收尾（design:74-76、92-100）。原样保留、不脱敏、不截断。 | **simplified**。payload 与「chunk 可 durable」对齐；「只在流式入口落」「LOG_WRITE_FAILED」「`block-end` 不代表成功」「原样保留」都是 mini 自定或人裁项，DSH 无对照。依据：inventory:14、design:38-52/92-100、event-log delta:7。 |
| 4 | 不变量 | 日志是唯一真源，chunk 可进日志（inventory:26）。 | 只追加；`fold` / 上下文装配 / 窗口预算 / `replay` 忽略 chunk，`model/response` 仍是模型上下文唯一真相；A–F 未放宽（design:86-90、session delta:7）。 | **aligned**。A（只追加）没有被放宽，执行点明确在 `fold` 的 `_body_message` 返回 `None`（design:88）。**但** session delta:9 写「每个 `block-start` SHALL 有配对 `block-end`」，与写失败停写、进程骤停冲突，见 GAP-H1。 |
| 5 | 面 | 人机面/宿主面都能看到流式 chunk；日志面持久化；模型上下文是否消费 chunk，所给二手索引未说明。 | 终端消费同一条 `SessionStream`；日志新增 `assistant/chunk`；宿主 `GET /events` 多出 durable chunk 帧；模型面与 `fold` 不消费 chunk；正文/思考仍另有 ephemeral `model/delta` / `reasoning/delta` 投影（design:102-108、session delta:69-88）。 | **simplified**。日志面、宿主面、人机面是同一份 chunk 事实；模型面故意不同（过程事实不进上下文），这一点无 DSH 对照。正文/思考同时有 durable chunk 与 ephemeral delta 两份投影，是 DSH 没有的 mini 过渡层，见 GAP-M3。依据：inventory:14/26、design:102-108、session delta:69-88。 |
| 6 | 失败与降级 | 所给二手索引只覆盖工具结果的 interrupted 修复（inventory:24，`repair.ts:94-105`），不覆盖 chunk 写失败、未知 chunk、带 chunk 的重试。 | 写失败：记录首个 `LogWriteFailure`、停用 sink、不抛异常；步循环在 `producer.close()` 后检查并以 `LOG_WRITE_FAILED` 收尾（design:74-76）。取消/`ProviderFailure` 由 `finally` 收 `block-end`（design:69、`turn_loop.py:1569-1572`）。无崩溃修复、无 chunk 写重试。 | **simplified**。失败结果词与「失败也是结果」是 mini 自定，DSH 无对照。**重试/溢出恢复路径未定义**；一旦第一次 attempt 已吐 chunk，复用 producer 会把两次 attempt 的 chunk 混在同一个块里，见 GAP-B1；写失败与骤停会留下孤儿 `block-start`，见 GAP-H1。依据：design:74-76、`turn_loop.py:1544-1568`、inventory:24。 |
| 7 | 组合与扩展 | adapter/runtime 生产 chunk，上层可订阅会话事件；没有「每会话一条固定管道」的一手证据。 | 每会话一个 `SessionStream`，`add_consumer` / `subscribe` 两个订阅点；durable sink 可选；入口决定装不装；子会话不转发实时流（proposal:30、design:19-52）。 | **simplified**。有了真正的订阅点，但没有 DSH 那种分层/跨会话扩展；子会话实时流留 P4。依据：design:19-52、proposal:30、`session-stream-dsh-review.md` 第 7 项。 |
| 8 | 资源与约束 | 流式片段本身无运行时上限；存储层把连续工具参数分片折叠成 `tool-call-chunks`（`MIN_RUN = 3`，另一份二手核对为 `chunk-rows.ts:72-77`）；按 inventory 的打包范围，逐条事件的压力主要来自工具参数分片。 | 一 chunk 一条记录，不打包、不轮转、不压缩；每连接 chunk 队列 256（沿用 P2）；日志体积随模型输出线性增长，一次长回复约多一到两个数量级（design:110-115、proposal:36）。 | **simplified**。代价写了，但「一到两个数量级」是相对**当前 mini 无 chunk** 的基线，不是相对 DSH；相对 DSH 的差异主要只在连续工具参数分片未打包（文本 chunk DSH 也逐条落）。见 GAP-M2。依据：inventory:26、design:110-115、ADR-0058 Consequences。 |
| 9 | 信任与授权 | chunk 是显示/过程事实，不改审批与沙箱边界；`tool/call` 的 `arguments` 本来就是原始 JSON 串进日志（inventory:22）；保留/脱敏策略二手索引未涉及。 | 无审批、围栏、权限或网络行为改动；chunk 原样保留。proposal:38 称「不新增暴露类别」。 | **aligned（授权面）**。没有新的信任边界或授权点。**但**「不新增暴露类别」对失败/取消/重试路径上的**工具参数片段**不成立：`_StepCapture` 故意不收工具片段（`turn_loop.py:704-728`），`_provider_error` / `_abort_turn` 只落 text/reasoning（`turn_loop.py:688-694`、`:801-815`），因此这些片段在 P2 日志里没有等价物。见 GAP-H2。保留/脱敏的 DSH 侧是「无对照」，不能标 aligned，见 GAP-H3。 |
| 10 | 回放与确定性 | 断线语义是「重开流 + 重拉 history」（inventory:26，`host/apiproxy/src/api/events.ts:52-56`），history 直接给 `session.events`（`api-proxy.ts:1571`）；打包行读取时无条件展开（`chunk-rows.ts:293-310`）。 | `seq` 是唯一游标；`?from=` / `Last-Event-ID` 只发 `seq > N`；`snapshot.last_seq` 包含 chunk；`assistant/chunk` 参与重连补帧；本地 `replay` 忽略 chunk（design:92-100、host-stream-sync delta:7/19-32）。 | **aligned（内容等价）**。两者都能让客户端拿到全部 chunk，只是 DSH 重拉全量 history，mini 用增量游标；没有一手证据表明 DSH 也有游标，属机制差异。**但** `?snapshot=1` 只给折叠后的 `messages`，且 `last_seq` 之前的 chunk 明确不重发（host-stream-sync delta:29-32），所以 snapshot 客户端拿不到当前未完成步骤的 chunk；这与 DSH history 回放不等价，见 GAP-H4。依据：inventory:26、host-stream-sync delta:7/19-32、host-api delta:7。 |

## proposal 中引用与语义核对

| 提案引用 / 语义 | 二手证据 | 核对结论 |
|---|---|---|
| `core/session/src/types.ts:266` 是 `assistant/chunk` | inventory:22 明确同一行号 | **准确**。 |
| `core/agent-loop/src/agent.ts:349` 逐 chunk append | inventory:26 明确同一行号与语义 | **准确**。 |
| `core/session/src/chunk-rows.ts:51-70,192-210` 把连续工具参数分片打包成 `tool-call-chunks`，读取时无条件展开 | inventory:26 给出同一组行号，并另给读取展开 `:293-310` | **转述准确**，但 `tool-args-streaming-dsh-review.md:92` 给的是 `:72-77` / `:96-123` / `:154-180` / `:163-175`，两份二手来源行号不一致；本机无一手 checkout，无法裁决，见 GAP-L1。 |
| 「DSH 没有 durable / ephemeral 之分」 | inventory:14 的原句只针对**模型流 chunk**；同一份 inventory 后面明确 approval/question 是 mux frame 而非日志事件（inventory:32），jobs/queue 快照非持久化（inventory:34/35） | **过度概括**。应写「DSH 的模型 chunk 没有 durable/ephemeral 之分；审批/问答/任务/队列仍有非持久化帧」。见 GAP-M4。 |
| 「保留 / 脱敏 aligned：DSH 原样持久化，mini 同」 | inventory 与 `tool-args-streaming-dsh-review.md` 都没有 DSH 保留/脱敏策略的条目；只能确认 chunk 被写进日志并打包 | **无对照，不能标 aligned**。这是把「chunk 落盘」误当成「原样持久化」；是否脱敏、是否截断、是否有保留上限，二手索引均未说。见 GAP-H3。 |
| 「回放 aligned：DSH history 直接回 chunk；mini 用 `seq` + `/events` 回放」 | inventory:26 确认 history 重拉与 `session.events`；mini 的增量游标是 P2/P3 自定 | **结果等价、机制不同**。DSH 是全量 history，mini 是游标；可记为 aligned（结果），但不要把游标说成 DSH 同构。snapshot 路径另有缺口，见 GAP-H4。 |
| 「`assistant/chunk` 同名、同五类」 | inventory:44 明确 `usage` / `finish` 也在 `assistant/chunk` 里；inventory:25 的工具 delta 字段是 `{index,id,name?,argumentsDelta}` | **不准确**。DSH 的 `assistant/chunk` 不止五类；mini 的 `tool-call-delta` 字段也不是 DSH 的字段名。应改为「同族+五种块/增量类型，mini 未覆盖 `usage` / `finish`，工具字段改名」。见 GAP-M1。 |
| 「一 chunk 一条记录」的代价是日志增大一到两个数量级 | proposal:36 与 design:110-115 确实写了代价；inventory:26 说明 DSH 只打包连续工具分片 | **部分准确**。代价成立，但基线是「当前 mini 无 chunk」；相对 DSH，文本 chunk 同样逐条落，差异集中在工具参数打包。需要把两种基线分开写，见 GAP-M2。 |
| 「删除 ephemeral `model/chunk`，以 durable `assistant/chunk` 取代」 | inventory:14/26：DSH 没有 `model/chunk`，只有 `assistant/chunk` | **方向一致**。删掉的是 mini 的 P2 过渡帧；但 mini 仍保留 `model/delta` / `reasoning/delta` 这一层 ephemeral 投影，所以不能表述成「和 DSH 一样没有 ephemeral」。proposal:39 反对「两者同时发」的理由（双源易漂移）同样适用于正文/思考的 durable chunk + ephemeral delta，需要说明为何可接受。见 GAP-M3。 |
| 「DSH 式存储打包会让 `seq` 语义复杂」 | 二手索引只说 DSH 按 history/session.events 回放，未说明 DSH 是否有与 mini 同义的 `seq` | **无对照**。这是 mini 自己的取舍理由，可以保留，但不要写成 DSH 事实；建议改成「mini 的 `seq` 游标会因此复杂」。 |
| ADR-0032 → ADR-0058 的取代关系 | ADR-0058:7 写「本 ADR 取代 ADR-0032 的『逐字帧不落日志』」；ADR-0032 仍是 `status: proposed`，未被标 `superseded`；ADR-0032 的「重试只允许在首 delta 之前」未被 ADR-0058 重新审视 | **方向正确、机制未完成**。ADR-0058 对「逐字帧不落日志」的取代是准确的（保留了 `model/delta` 仍 ephemeral 的残余规则）；但旧 ADR 的 `superseded` 标记还欠着（tasks 0.3 / contract:61 计划在获批时落），且重试规则与 durable chunk 的冲突没有交代，见 GAP-B1 / GAP-L3。 |
| roadmap:280 要求本件处理「保留 / 折叠 / 脱敏；复审 ADR-0032」 | proposal 人裁项 3 决定「原样保留、不脱敏、不截断」；verification-contract:46 把脱敏列入「不验什么」 | **可接受但要写清**：roadmap 的「脱敏」被解读成「做策略决定」，本件决定为不脱敏；应在 proposal 明引 roadmap:280，并说明该决定的触发条件（安全面变化或日志体积成为真实问题）。当前 proposal 只在人裁项里写，未与 roadmap 的「脱敏」字样对齐。见 GAP-M5。 |
| 「非流式入口日志逐点不变」 | design:38-52 与 session delta:33-36 明确不装 sink；DSH 侧没有「非流式入口不落 chunk」的对照 | **mini 自定**。这是人裁项 2，不是 DSH 对齐项；不要放进「aligned」叙述里。结论应按 simplified/no-compare 记录。 |

## 必须修的 GAPS

### blocker

**B1. 重试 / 溢出恢复路径没有定义，复用 producer 会把两次 attempt 的 chunk 混成一个块**

- 位置：`design.md:54-71`（只画了单次 `model/request` 的序列）、`verification-contract.md:21`（判据假设 `model/request → chunk → model/response`）、`tasks.md:19-21`；实现见 `/Users/vincento/work/develop/mini-harness/src/mini_harness/loop/turn_loop.py:1544-1568`、`:972-984`、`/Users/vincento/work/develop/mini-harness/src/mini_harness/session/stream.py:107-216`。
- 问题：`_recover_overflowed_request` 会为同一个 `step_id` 再调一次 `provider.generate`，并复用同一个 `producer` 与三条 sink。`ChunkProducer` 的 `_linear_kind` / `_tool_blocks` / `_next_block` 不重置；一旦第一次 attempt 已经吐出 chunk（mock 可直接构造；真实 OpenAI-compat 的 `PROVIDER_CONTEXT_OVERFLOW` 目前只在响应头阶段产生，但 `Provider` 契约没有禁止流后返回该码），第二次 attempt 的同 kind 文本会继续追加到第一次的块里（`stream.py:119-140`），同 wire index 的工具片段也会追加到同一个块（`stream.py:163-190`）。日志里没有 attempt 标识，`model/response` 只含最终 attempt，但 durable chunk 可能含两次 attempt 的拼接内容；`tool/call.arguments` 与 chunk 片段也可能不一致。
- 影响：违反「chunk 是过程事实」与确定性回放；`block_index` 的「以步为作用域」虽仍单调，但内容语义被污染。验证契约的单请求判据在带压缩重试的真实 fixture 上不成立。
- 需要：在 design/spec 定义 attempt 边界（chunk 带 `attempt`，或每次 attempt 用独立 producer 并在重试前 `close`，或明确只落最终 attempt 的 chunk），补 seam ①/⑥ 的溢出重试 Scenario 与变异种子；同时复审 ADR-0032 的「重试只允许在首 delta 之前」是否仍成立。

### high

**H1. 「每个 `block-start` 有配对 `block-end`」与写失败 / 进程骤停自相矛盾**

- 位置：`specs/session/spec.md:9`、`:28-31`；`design.md:74-76`（写失败停写、不补写）、`:69`（只有 `producer.close()` 的 `finally` 收块）。
- 问题：durable sink 在首个 `LogWriteFailure` 后停用，后续 `block-end` 也写不出去；设计明确「已写记录保留、不回滚、不补写」。进程被 SIGKILL / 断电时 `finally` 也不会执行。两种情况都会留下孤儿 `block-start`，而规格写的是无条件 SHALL 配对。
- 需要：把不变量改成「日志可写且进程正常收尾时成对；写失败/骤停允许孤儿，客户端按 `model/response` / `error/*` 校正」，或在 spec 定义读取侧修复规则；补写失败路径的 Scenario。

**H2. 「本件不新增暴露类别」对失败/取消/重试路径上的工具参数片段不成立**

- 位置：`proposal.md:38`；`design.md:99`；实现见 `turn_loop.py:704-728`（工具片段不进 `_StepCapture`）、`:688-694`（`_StepCapture.blocks()` 只有 reasoning/text）、`:801-815`（`_provider_error` 只写 `model/attempt.partial_blocks`）、`:733-786`（`_abort_turn` 只写 text/reasoning blocks）。
- 问题：成功路径上工具参数确实已在 `model/response.blocks` / `tool/call` 里；但失败、取消、溢出重试路径上，工具参数片段此前没有任何 durable 载体。P3 把它们写进 `assistant/chunk`，是**新增的持久化类别**，不是「不新增」。
- 影响：人裁项 3 的「原样保留、不脱敏」建立在一个不准确的暴露面判断上；安全评审会据错误前提放行。
- 需要：改正 proposal/design 的暴露面论述，明确「新增的是失败/取消/重试路径上的部分工具参数与部分正文」；由人在准确代价下重新确认「不脱敏」；在 UAT / 真实端点里至少检查一次失败路径的日志内容。

**H3. 「保留 / 脱敏 aligned」没有二手证据，不能标 aligned**

- 位置：`proposal.md:48`、`design.md:163`、`verification-contract.md:54`。
- 问题：所给二手索引只证明 DSH 把 chunk 写进日志并打包，没有说 DSH 是否脱敏、截断、限长；`tool-args-streaming-dsh-review.md` 也没有保留/脱敏条目。把「落盘」等同于「原样持久化」是推断，不是核对。
- 需要：把该项改成 **无对照**，结论只能写 mini 的选择（原样保留）与代价；不要用 aligned 描述 DSH 的保留策略。若人要求更强证据，需要一手 checkout 或官方文档。

**H4. `?snapshot=1` 的游标会跳过当前步骤已产生的 chunk，与 DSH history 回放不等价**

- 位置：`host-api/spec.md` delta:7（snapshot 只含折叠后的 `messages`，随后从 `last_seq + 1` 继续）、`host-stream-sync/spec.md` delta:29-32（`last_seq=42` 是 chunk 时，41/42 都不重发）；对照 inventory:26（DSH 重连重拉 history，chunk 完整补发）。
- 问题：P3 的目标是「重连能看到过程」，但 snapshot 客户端拿不到 snapshot 之前、当前未完成步骤的 `assistant/chunk`；`snapshot.messages` 只含已折叠消息。若壳用 snapshot 做重连基线，就只看到半截过程。
- 需要：二选一并写进 spec/UAT：① snapshot 增补当前未完成块的 provisional 投影（或允许 `?snapshot=1` 时从某个更早 seq 重放 chunk）；② 明确 snapshot 客户端不承诺过程回放，壳必须用 `Last-Event-ID` / `from` 路径。当前 proposal/verification-contract 没有提到这个限制。

### medium

**M1. 形状叙述「同名、同五类」不准确**

- 位置：`proposal.md:44`、`design.md:160`。
- 问题：DSH 的 `assistant/chunk` 还包含 `usage` / `finish`（inventory:44）；mini 的 `tool-call-delta` 字段是 `call_id` / `fragment` / 恒存在 `name`，DSH 是 `id` / `argumentsDelta` / 可选 `name`（inventory:25）。这些都不是「仅命名差异」可以一笔带过的，因为客户端要按字段解析。
- 需要：把形状结论写全：同族五类 + DSH 另有 `usage` / `finish` 未覆盖 + 工具字段改名与缺省差异；若 mini 不打算覆盖 `usage` / `finish`，明确留给后续 change 或写 Non-goal。

**M2. 日志体积代价的基线不清**

- 位置：`proposal.md:36`、`design.md:110-115`。
- 问题：「增大一到两个数量级」是相对当前 mini 无 chunk 的日志；相对 DSH，文本/思考 chunk 也逐条落，差异主要是连续工具参数分片未打包。两种基线混在一起，会让人误以为 DSH 比 mini 小两个数量级。
- 需要：分别写「相对当前 mini」与「相对 DSH」；把 DSH 的打包范围限定为连续 `tool-call-delta`，不要把文本 chunk 算进打包收益。

**M3. 删除 `model/chunk` 后仍保留正文/思考的双投影，需说明为何不是同一「双源」问题**

- 位置：`proposal.md:39`、`design.md:81-84`、session delta:69-88。
- 问题：proposal 反对「`model/chunk` 与 `assistant/chunk` 同时发」的理由是「客户端要去重、双源易漂移」；但本 change 对正文/思考同时发 durable `assistant/chunk` 与 ephemeral `model/delta` / `reasoning/delta`，同样是两份投影。设计说兼容 delta「由 chunk 派生」，这能缓解漂移，但没有写进 proposal 的取舍，也没有说明客户端应忽略哪一份。
- 需要：在 proposal 人裁项 4 或 design 中明确：兼容 delta 是 durable chunk 的投影、不作为独立真源；客户端只认 chunk 或只认 delta；漂移风险由同一派生点消除。否则「双源」批评在选择方案里仍然成立。

**M4. 「DSH 没有 durable / ephemeral 之分」过度概括**

- 位置：`proposal.md:7`、`design.md:164`。
- 问题：inventory:14 的原句限定在模型 chunk；同一份 inventory:32/34/35 明确 approval/question 是 mux frame、jobs/queue 快照非持久化。写成全局判断会误导后续「为什么 mini 还保留 ephemeral delta」的讨论。
- 需要：改成「DSH 的模型 chunk 没有 durable/ephemeral 之分；其它帧仍有非持久化语义」。删除 `model/chunk` 只能说明「模型 chunk 这条线上向 DSH 靠拢」，不能说明整个宿主协议没有 ephemeral。

**M5. 删除 `model/chunk` 后，delta 规格里仍把 `model/chunk` 当现行载荷基准**

- 位置：`specs/session/spec.md:11`（`model/chunk` 的 `data` 与 `assistant/chunk` 的 `payload` 键集 SHALL 按类型固定）、`specs/event-log/spec.md:7`（`payload` 与 ephemeral `model/chunk` 的 `data` 逐键相同）；主规格 `openspec/specs/session/spec.md:114-118`、`:173-205` 与 `host-api/spec.md:218/235/245/516` 也仍以 `model/chunk` 为现行帧；`docs/prd-web-shell.md:18` 仍列 `+ model/chunk`。
- 问题：P3 后 `model/chunk` 已不存在，当前规格却继续用它定义 `assistant/chunk` 的载荷，读规格的人会以为还有这个帧。作为迁移说明可以保留「与 P2 `model/chunk` 同形」，但必须标明它是历史基准，不是现行帧。
- 需要：把 delta 的措辞改成「与 P2 `model/chunk` 的 data 同形（P2 帧在 P3 删除，仅作形状基准）」；确认 sync 后主规格里不残留 `model/chunk` 的现行定义；tasks 6.2 明确列出 `docs/prd-web-shell.md:18`。

### low

**L1. 两份二手来源的 `chunk-rows.ts` 行号不一致，无法独立裁决**

- 位置：`proposal.md:7`、`verification-contract.md:54` 用 inventory 的 `:51-70,192-210`；`tool-args-streaming-dsh-review.md:92` 用 `:72-77` / `:96-123` / `:154-180` / `:163-175`。
- 需要：在 change 里保留「本机无一手 checkout」的限定；若后续能拿到一手，优先核对 `tool-call-chunks` 的打包与读取展开两处行号。当前不应把行号当作强证据。

**L2. 每条 chunk 一次同步文件打开/写入，流式延迟影响未评估**

- 位置：`design.md:112`（每条 chunk 一次 `EventLog.append`，一次文件打开 + 写一行）。
- 问题：durable append 在终端消费者与 SSE 队列之前，逐 token 的磁盘 I/O 会直接进入首 token 后的渲染路径；design 只写了体积代价，没有写延迟代价。
- 需要：在 design 的资源节补一句延迟代价与接受理由，或在实现里评估是否需要批量/缓冲；不需要新增预算。

**L3. ADR-0032 的 `superseded` 标记仍未落，ADR-0058 也没有指向旧 ADR 的 frontmatter**

- 位置：`docs/adr/0032-streaming-deltas-are-ephemeral.md:2`（仍是 `status: proposed`）、`docs/adr/0058-durable-chunks-in-streaming-entries.md:2`（`status: proposed`，正文写取代）。
- 问题：AGENTS 的 ADR 规则要求推翻时在旧份标 `superseded`；tasks 0.3 与 contract:61 计划在获批时落，但归档前必须确认。另 ADR-0058 没有交代 ADR-0032 的重试规则是否仍有效。
- 需要：获批时把 ADR-0032 标 `superseded`（可加 `superseded-by: 0058`），并在 ADR-0058 里补一句重试/溢出恢复的处置。

**L4. 代码与 PRD 的 `model/chunk` 残留不在 tasks 的改名清单里**

- 位置：`src/mini_harness/session/stream.py:46` 的 docstring 仍写「`model/chunk` 帧的 data」；`src/mini_harness/cli/serve.py:73-80`；`docs/prd-web-shell.md:18`。
- 问题：tasks 4.2 / 6.1 覆盖了 serve 与测试断言，tasks 6.2 只写「PRD F4 durable 结论」，没有点名 line 18 的 H2 能力表和 `stream.py` 的 docstring；实现后容易留下过时描述。
- 需要：把 `stream.py` 的 docstring 与 PRD line 18 加进 tasks 6.2（或 6.1）的改名清单；不新增文档结构。

**L5. `schema_version` 不升的前向不兼容只是「已知」，没有进入人裁项**

- 位置：`proposal.md:32`。
- 问题：旧二进制读新日志会因词表外类型失败；proposal 把它写成 Non-goal，但 verification-contract 的「不验什么」也排除了前向兼容。对单用户 v1 可以接受，但这是一个可观察的兼容行为，应与「删除 `model/chunk`」「features 语义变化」一起由人确认。
- 需要：至少在人裁项或 ADR-0058 的 Consequences 里保留这句已知不兼容，并在 `docs/CURRENT.md` 的开放缺口里记账；不要求本件实现迁移。
