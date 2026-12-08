# Web 壳「事件/帧」盘点核对（DSH 一手实现 × mini 现状）

- 核对对象：mini 侧 SSE / host / chat 的工具相关事件与帧盘点
- DSH 版本：`deepseek-harness` @ `47f943859bef60e4160492346772ded9b24f765a`（本地 checkout，只读）
- mini 侧只读核对：`src/mini_harness/cli/host.py`、`session/host.py`、`cli/main.py`、`tools/command_runner.py`、`openspec/specs/host-api`、`openspec/specs/host-stream-sync`、`docs/prd-web-shell.md`
- 结论口径：`aligned` / `simplified`（有意的弱化，须写代价）/ `deferred`（当前不做，附触发条件）

> **2026-12-07 人裁后注**：v1 定为单用户远程，多用户无限期后置、不排期；本报告的「参数增量可回放」从 simplified 升为壳前欠债 P3 `durable-stream-chunks`，统一 chunk 形状为 P2 `session-stream`（chat/run/serve/host 同一条流）。本报告其余裁决不变。

## 一、结论摘要

盘点的**六条核心结论基本成立**，但其中两处措辞与两处定性需要修正；另有三类 DSH 信号未进入盘点（工具参数增量以外的 chunk 语义、`tool/result` 的 error/meta 形状、后台任务快照）。

最关键的认知差异是：**DSH 没有 durable / ephemeral 之分**。它把每个模型流 chunk（`block-start` / `text-delta` / `reasoning-delta` / `tool-call-delta` / `block-end`）都作为 `assistant/chunk` 写进会话日志并默认打包持久化，客户端收到的 `session/event` 原样转发这些事件；重连时客户端重开 mux 并重拉 history，chunk 会被完整补发。mini 的 `model/delta` / `reasoning/delta` 是纯 live、重连即弃，`tool-call-delta` 则根本没有——这是 mini 有意的简化（host-api 规格已写死），不是遗漏，但必须与「DSH 会把参数增量持久化并回放」分开记录。

另外：**DSH 也不向客户端推送工具执行期间的 stdout 增量**。`bash` 前台执行到结束才产出 `ToolResultView.output`；后台任务只有 `session/jobs` 的状态快照，输出要靠模型调用 job read 工具增量拉取。因此「缺 stdout 增量」不是相对 DSH 的对齐缺口，而是相对 PRD F6（运行时显示「到目前为止的 stdout 增量」）的产品缺口。

## 二、逐项核对表

| 项 | DSH 证据（文件:行） | mini 现状 | 结论 |
|---|---|---|---|
| durable 帧覆盖工具生命周期 | `core/session/src/types.ts:266`（`assistant/chunk`）、`:279`（`tool/call`：`callId/name/arguments`，原始 JSON 串）、`:291`（`tool/result`：`message`、可选 `error{name,code}`、可选 `meta`）；`core/agent-loop/src/tool-calls.ts:167/263`（派发开始即 append `tool/call`）、`:281`（结算时 append `tool/result`） | `cli/host.py:459-462`（backlog 逐条 `sse_frame`）、`:481-504`（live 逐条 `sse_frame`）；`cli/serve.py:47-53` 一记录一帧；词表含 `tool/call` / `tool/result` / `tool/cancelled`（`events/vocabulary.py:21-23`） | **aligned** |
| 工具调用「开始」信号 | 无独立 scheduled 事件；`tool/call` 就是派发开始（`tool-calls.ts:162-167`），并行组内按槽位启动时各写一条 | 与 DSH 同构：派发时写 `tool/call`（`loop/turn_loop.py:350-355`），未派发/围栏拒绝的情形也按既有规则落对 | **aligned**（工具调度开始/结束无需额外帧） |
| 工具取消信号 | 无 `tool/cancelled` 事件名；取消表现为 `tool/result`（`isError` + `error.code` = `TOOL_ABORTED_BEFORE_DISPATCH`，`tool-calls.ts:250`）或崩溃修复补的 interrupted 工具结果（`core/session/src/repair.ts:94-105`），外加 `turn/end{kind:'interrupted'}` | 有 `tool/cancelled`（`turn_loop.py:486-492`，仅 `TOOL_TIMEOUT` / `TOOL_CANCELLED` 两种结果），并在 `tool/result` 里带 `outcome` | **aligned**（mini 名字更直白，语义等价且更细分；不是 DSH 原样） |
| 工具参数增量（生成中逐片可见） | `llm/llm/src/types.ts:291-295`（`tool-call-delta{index,id,name?,argumentsDelta}`）；`llm-deepseek/src/translate.ts:157-168`（首个分片发 `block-start`，之后逐片发 delta，`[DONE]` 时才 `block-end` 带完整块）；客户端折叠：`client/runtime/src/client/sessions/partial.ts:67-80`、`ui-conversation/.../assistant.ts:98-110`、`ui-trajectory/.../trajectory-assistant-definition.ts:134-148` | **无**。ephemeral 只有正文与 reasoning（`session/host.py:252-263`），`_delta_frame` 只映射 `reasoning/delta` 与 `model/delta`（`cli/host.py:148-151`）。但完整参数在 `model/response.blocks` 已有，且它先于 `tool/call` 落盘，壳在工具卡出现时**从不缺参数** | **simplified**（缺的只是单次模型流内的渐进观感，不影响 F6 卡片；规格已写明 delta 不进日志） |
| 参数增量是否持久化 / 重连补发 | **是**。`assistant/chunk` 是会话事件（`types.ts:266`）；`core/agent-loop/src/agent.ts:349` 逐 chunk append；默认打包持久化（`session/session-persistence-jsonl/src/index.ts:37,128`），`tool-call-delta` 连续段打包为 `tool-call-chunks`（`core/session/src/chunk-rows.ts:51-70,192-210`），读取时无条件展开（`:293-310`）；mux 断线语义是「重开流 + 重拉 history」（`host/apiproxy/src/api/events.ts:52-56`），history 直接给 `session.events`（`api-proxy.ts:1571`） | **否**。正文/reasoning delta 无 `id`、不落日志、不参与游标（`host-stream-sync/spec.md:22-40`；`cli/host.py:148-151`）；参数增量完全不存在 | **simplified**（mini 的 `model/response` 回放等价于 DSH 的 chunk 回放结果；代价是断线期间看不到已生成过程，规格已声明「重连即弃」） |
| block 边界（`block-start` / `block-end`） | `types.ts:292,296`；`translate.ts:157`（tool-call 的 block-start）、`[DONE]` 时逐块 `block-end` | 无 chunk 概念，只有折叠后的 `model/response.blocks`（保序） | **simplified**（壳用 `step/start`/`step/end` 做步容器、`model/response` 做定稿，PRD F4 已按此写） |
| 工具执行 stdout 增量 | **没有推送通道**。前台 bash 执行完才产出 `TerminalResultView.output`（`core/tools/src/presentation.ts:160-176`；`shell/tool-bash/src/render.ts:39` 只渲染完整结果）；后台任务仅 `session/jobs` 的 `JobView.status`（`host/apiproxy/src/api/jobs.ts:17-29`、`api/events.ts:98-110`），输出由模型调用 job read 增量取 | 无。`tools/command_runner.py:61-80` 用 `process.communicate()` 一次性收集 stdout/stderr，执行期间无任何事件 | **deferred**（相对 PRD F6:280 是产品缺口；相对 DSH 不是对齐缺口）。触发条件：产品要求「终端实时观感」或引入后台任务；实现需新增执行期增量信号，且要明确它是否落日志（会碰不变量 A / 帧语义） |
| chat `_tool_observer` 与 host `publish_event` 的性质 | （DSH 无对应 CLI 层） | `publish_event` 确是日志 append observer，把 `EventRecord` 推给 SSE 队列（`session/host.py:247-250`，`:359` 订阅）；`_tool_observer` **不产生任何帧**，只把事件打成 stderr 行（`cli/main.py:534-560`） | **simplified / 措辞需修正**：把两者并列为「产生 durable 帧」的观察者不准确，chat 那条只是终端打印 |
| ephemeral 帧集合 | 无 ephemeral 概念；所有 chunk 都是 durable `session/event` | `_delta_frame` 产出 `model/delta` / `reasoning/delta`（`cli/host.py:148-151`），`stream/end` 见 `serve.py:56-62`；但 SSE 还发两种**无 id** 帧：`snapshot`（`cli/host.py:138-139,430-441`）与 `session/projection`（`:142-145,467-475`） | **措辞需修正**：ephemeral 语义帧是三个，但「无 id 帧」不止三个（snapshot 是合成基线，projection 是服务端派生；后者可重算，语义上不是 durable） |
| `/health.features` | — | `cli/host.py:210-217` 返回 `features: ["delta"]`，与 `host-api/spec.md:256-262`、PRD 附录 B 一致 | **aligned** |
| 审批 / 问答状态 | DSH 是 **mux frame，不是日志事件**：`approval/requested{sessionId,approvalId,toolName,callId?,reason?}` / `approval/resolved{outcome: allowed-once\|rejected\|cancelled\|unavailable}`、`question/requested` / `question/resolved`（`api/events.ts:69-79`）；重连时未决审批/问答用稳定 rpcId 重放（`api-proxy.ts:3440-3448`） | mini 把它们做成 **durable 日志事件**：`approval/request`（`turn_loop.py:414-421`）、`approval/response{decision}`（`:451-461`）、`question/asked` / `question/answered`（`tools/assistant.py:34`），重连靠整段日志回放 | **aligned**（mini 更强：断线后从日志重建；DSH 靠 pending 表重放）。盘点未列此项，应补为「已具备」 |
| `tool/result` 的呈现投影（`meta` / `view`） | `tool/result.meta` 是工具私有、JSON 可序列化、随日志回放（`types.ts:281-298`）；`ToolEventView` 是 host 现算、**不持久化**（`api/events.ts:26-33`，`api-proxy.ts:3490-3493`）；工具用 `presentCall/presentResult` 声明渲染意图（`core/tools/src/presentation.ts`） | `tool/result` 可合并工具私有 `meta`（`turn_loop.py:469-470`），无 presenters / `view` 概念；PRD F6 的五 tab 靠既有事件投影，OQ6 的 diff 默认走客户端缓存 read | **simplified**（形状差在 `view` 这一层；不影响 F6 依赖的 `tool/call` + `tool/result` 切片） |
| 后台任务快照（`session/jobs`） | `api/events.ts:98-110`：状态快照，非持久化、订阅基线补发 | mini 的 `bash` 只有前台执行（`command_runner.py` 等 `communicate()`），无 job 概念 | **deferred**（触发条件：引入后台/长跑进程；届时需要与 `tool/result` 的配对规则） |
| 排队快照（`session/queue`） | `api/events.ts:84-93`：入队/claim/取消后的完整快照，非持久化，重连收敛 | mini 只在 `POST /messages` 响应里给 `queued: true`（`cli/host.py:323-330`），无推送 | **deferred**（PRD F5 的 QueueDock 用本地状态可支撑；触发条件：多标签页一致或队列编辑 API） |

## 三、盘点修正清单

1. **「ephemeral 只有 `model/delta`、`reasoning/delta`、`stream/end`」→ 改为**「ephemeral 语义帧是这三个；SSE 另有两种无 `id` 帧：首帧 `snapshot` 与服务端派生的 `session/projection`」。后者可重算，不应与 delta 混为一类。
2. **「chat 的 `_tool_observer` 与 host 的 `publish_event` 都是日志 append observer，产生 durable 帧」→ 改为**「host 的 `publish_event` 是 append observer，负责 durable 帧；chat 的 `_tool_observer` 只是 stderr 渲染，不产生任何帧」。
3. **「缺工具参数增量 ephemeral 帧」→ 补限定**：mini 在 `model/response` 已有完整 `arguments`，且它先于 `tool/call`，工具卡不会缺参数；缺的只是单次模型生成过程中「参数逐片出现」的观感。DSH 该信号是 durable chunk（可回放），不是 ephemeral。
4. **「缺工具执行 stdout 增量通道」→ 改为**「相对 PRD F6 的产品缺口；DSH 也不推执行期输出，只给结算后的 `TerminalResultView.output` 与后台任务状态快照」。避免被误读为「DSH 有、mini 漏」。
5. **补一项「审批 / 问答」**：mini 有等价信号且更耐久（durable 事件），盘点遗漏了这条「已有」结论。
6. **补一项「chunk 语义」**：DSH 的 `block-start` / `block-end`、`usage`、`finish` 都在 `assistant/chunk` 里；mini 只保留折叠后的 `model/response`。这是简化，不是缺口，但应在盘点里写清，否则「durable 覆盖所有日志事件」会被误读为「与 DSH 同构」。
7. **补一项 `tool/result` 形状**：DSH 有可选 `error{name,code}` 与 `meta`，`view` 不落日志；mini 用 `outcome` + 合并进 payload 的 `meta`。结论 `simplified`。

## 四、对「缺」清单的最终裁决

- **真缺口（DSH 有、mini 无）**：工具参数增量（`tool-call-delta` 等价物）与其持久化/回放。判为 `simplified`：mini 的 `model/response` 已给出完整参数，Web 壳功能不因此缺失；若要 DSH 级渐进参数，单独立项，判 `deferred`，触发条件 = 产品明确要求「生成中看到参数 JSON 增长」或做 DSH 视觉对齐。
- **非缺口（mini 已有等价信号，只是名字/位置不同）**：`tool/call`、`tool/result`、工具取消（`tool/cancelled` vs DSH 的 interrupted result）、审批与问答（durable 事件 vs mux frame）、todos 投影。
- **DSH 也没有、属 PRD 期望**：执行期 stdout 增量、后台任务输出推送、排队快照跨端一致。均判 `deferred`，触发条件见上表。
