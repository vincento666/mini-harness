# shell-s1-conversation：design

## 0. 承接 S0 的架构约束

分层与边界不变（`shell/ARCHITECTURE.md`，ADR-0062）：

```
components (React) → stores (Zustand adapter) → runtime (controller/http/sse) → core (pure TS)
```

- `core/**`：纯 TS，无 React/Zustand/DOM/`fetch`/定时器/`localStorage`；S1 新增的流式累积、相位推导、工具卡模型、待决队列、超时数学都放这里，用 vitest 直测。
- `runtime/**`：唯一副作用边界；新增 `POST /messages`、`/commands`、`/cancel`、`/approvals`、`/questions` 的调用与取消、1s ticker（时长/倒计时）、命令目录缓存。
- `stores/**`：Zustand 只做订阅与 UI 状态适配：草稿、展开/触摸过的轮、跟随状态、选中的工具详情、待决条目的瞬时态。
- `components/**`：只渲染与派发意图；不 fetch、不解析帧、不设定时器。

`scripts/shell-gates.sh` 的扫描清单原样生效；S1 只增加源码路径，不新增门禁种类。

## 1. 形状（数据与接口）

### 1.1 只消费的 durable 事件子集

帧形状照 `host-protocol` v1，壳不扩展：

| 事件 | S1 用途 | 关键字段 |
|---|---|---|
| `assistant/chunk` | 流式正文/思考/规划相位 | `type`、`step_id`、`block_index`、`kind`、`text`、`call_id`、`name`、`index`、`fragment` |
| `model/request` | 开步、等首 token 判定 | `step_id` |
| `model/attempt` | interrupted/重试中的部分内容 | `step_id`、`status`、`error_code`、`partial_blocks` |
| `model/retry` | 重试状态行 | `step_id`、`attempt`、`status` |
| `model/response` | 定稿、替换流式缓冲 | `blocks`、`finish_reason`、`interrupted`、`streamed` |
| `step/start` / `step/end` | 工具详情 Timing、步容器 | `step_id`、`stop_reason` |
| `turn/start` / `turn/end` | 轮摘要、时长、计数 | `turn/end.steps`、`tool_calls`、`stop_reason` |
| `tool/call` / `tool/result` / `tool/cancelled` | 工具卡四态 | `step_id`、`tool_call_id`、`name`、`arguments`；结果 `outcome`、`content`、meta；取消只有 id |
| `approval/request` / `approval/response` | 审批接管 | `step_id`、`tool_call_id`、`name`、`arguments`；`decision` |
| `question/asked` / `question/answered` | 问答接管 | `question_id`、`question`、`options`；`answer` |
| `command/run` / `command/done` | 命令结果行 | `command_id`、`name`、`raw_input`；`ok`、`text` |
| `user/message` | 用户气泡（含命令展开体） | `content`、`source` |

所有 durable 帧按 `seq` 去重（S0 `core/reduce.ts` 已有）。**ephemeral `model/delta` / `reasoning/delta` / 无 `id` chunk 帧一律忽略**：宿主在直播时先冲 ephemeral chunk 再发 durable `assistant/chunk`，两者内容同源；只取 durable 可避免重复，并让重连/刷新自然补过程（ADR-0058 的 P3 语义）。

### 1.2 核心数据结构

```ts
// core/stream.ts
interface StreamBlock { kind: "text" | "reasoning" | "tool-call"; text: string }
interface StepStream {
  stepId: string;
  blocks: Map<number, StreamBlock>;   // block_index -> 累积
  finalized: boolean;                  // model/response 已到
}
type StreamTable = Map<string, StepStream>;  // step_id -> 流式态

// core/tools.ts
type ToolIntent = "terminal" | "read" | "diff" | "search" | "generic";
type ToolStatus = "running" | "ok" | "failed" | "cancelled";
interface ToolCard {
  callId: string;
  name: string;
  intent: ToolIntent;
  status: ToolStatus;
  summary: string;          // 人话摘要
  args: Record<string, unknown>;
  resultText: string | null;
  outcome: string | null;
  cancelled: boolean;
  stepId: string;
  callSeq: number;
  resultSeq: number | null;
}

// core/transcript.ts（扩展 S0 的 row union）
type TranscriptRow =
  | { kind: "turn"; turn: number; seq: number }
  | { kind: "message"; role: "user" | "assistant"; text: string; seq: number | null; interrupted: boolean; streaming: boolean }
  | { kind: "reasoning"; text: string; running: boolean; seq: number }
  | { kind: "tool"; card: ToolCard; seq: number }
  | { kind: "status"; phase: Phase; text: string; detail: string | null; seq: number | null }
  | { kind: "retry"; attempt: number; state: "running" | "retried"; seq: number }
  | { kind: "attempt"; text: string; seq: number }
  | { kind: "turn-summary"; turn: number; durationS: number; steps: number; toolCalls: number; stats: ProcessStats; seq: number }
  | { kind: "command"; name: string; rawInput: string; ok: boolean | null; text: string; seq: number }
  | { kind: "error"; code: string; text: string; seq: number };
```

`ProcessStats`：`{ editedFiles: number; readFiles: number; commands: number }`，由该轮 `tool/call.name` 与 `arguments.path` 聚合；`write`/`edit` 按路径去重，`read` 与 `bash` 按调用计数，零项省略。

### 1.3 待决交互模型

```ts
// core/pending.ts
type Pending =
  | { kind: "approval"; toolCallId: string; stepId: string; name: string; args: Record<string, unknown>; seq: number; receivedAtMs: number }
  | { kind: "question"; questionId: string; question: string; options: string[]; seq: number; receivedAtMs: number };

function pendingQueue(records: EventRecord[]): Pending[]  // 只保留未定稿者，按 seq 升序
function remainingSeconds(timeoutSeconds: number, receivedAtMs: number, nowMs: number): number | null // null = 无限
```

- `approval/response(decision)` 与 `question/answered` 按 id 移除；`tool/result` 中 `QUESTION_UNAVAILABLE`（`ask_user` 超时）也移除问答待决。
- 一次只取队首渲染接管条；后续按 seq 依次出现（不批量）。

## 2. 机制（谁在何时做什么）

### 2.1 流式投影

```
SSE durable 帧 → reduce(state, frame)（seq 去重，记录进 records）
              → buildTranscript(records, viewOptions)（纯函数）
                 ├─ assistant/chunk: 写入 StreamTable（text/reasoning 拼接；block-start 建块）
                 ├─ model/response: 用 blocks 生成定稿 assistant 行，StreamTable 同 step 标记 finalized
                 └─ 其余行按 S0 规则 + S1 富行
```

- `buildTranscript` 每帧重算当前可见行；records 是唯一真源，StreamTable 是**派生缓存**，不作为独立状态机，不做增量落盘。为避免每帧全量重扫，实现可在 `reduce` 后维护 lastProcessedSeq 增量；但语义必须等于「从头重放」。
- 定稿后同一 `step_id` 的 chunk **不再进入画布**（`finalized` 检查），即使直播顺序出现迟到帧。
- 流式 assistant 行 `streaming: true` 只在当前未定稿步存在；`model/response` 到达后替换为定稿行（同一 key，不闪烁）。
- 思考行：`running` = 该步 reasoning 块仍在流式且未定稿；展开时不显示跟随摘要，settle 后摘要回到首个非空行（对齐 DSH `ReasoningRow`）。

### 2.2 相位与状态行

`core/phases.ts` 从「当前轮最后一个未完成事实」推导（优先级从高到低）：

1. 待决审批/问答 → `等待你的审批` / `等待你的回答`；
2. `model/retry` 且下一次 attempt 未到 → `正在重试（第 n 次）`；
3. `tool/call` 无结果 → 按工具名：`read`/`grep`/`glob`/`memory search` → 读取/搜索，`write`/`edit` → 写入，`bash` → 运行命令，`subagent` → 子代理执行中；
4. `assistant/chunk` 的 reasoning 流 → `正在思考`；text 流 → `正在生成回答`；`tool-call-delta` → `正在规划下一步`；
5. `model/request` 且该步零 chunk/零 tool → `正在等待模型响应`；
6. 否则无状态行。

等首 token 状态行只属于第 5 种，首 chunk 或 `tool/call` 到达即消失；>10s / >30s 追加文案由 ticker 驱动（组件只读 store）。S1 只显示静态文本与 `…`，不做扫光/木棉（S3）。

### 2.3 轮折叠

- 轮结束（`turn/end`）时，`buildTranscript` 把该轮过程行收进 `turn-summary`；回答正文行保留。
- 折叠判据：`touchedTurns.has(turn)` 为真则保持展开；否则默认折叠。用户点击摘要即加入 `touchedTurns`（并切换展开），只存 store，不写日志。
- 时长 = `turn/start.ts` → `turn/end.ts`（ISO 解析；缺失则不显示时长）；步数与工具调用数取 `turn/end.payload`；过程统计从该轮 `tool/call` 聚合。
- 运行中的轮显示 `进行中 · {s}s…`，每秒由 ticker 更新；结束后停表。

### 2.4 Composer、取消与命令面板

- **状态机**：`idle` / `running` / `awaiting-approval` / `awaiting-question` / `ended` / `readonly`。不可发送状态统一用禁用 + placeholder（block 契约，DSH `conversation.blocks`），不弹窗。
- **草稿**：store 维护 `drafts: Map<sessionId, {text, selection}>`；切换会话与接管恢复都读写它。接管期间不清空草稿。
- **取消**：`running` 时显示停止；`POST /cancel` 202 → 显示「正在取消」并禁用重复点击，等待 durable `turn/end`；200 `cancelled:false` → 恢复按钮。已流出内容由 `model/response.interrupted` 呈现。
- **斜杠**：输入首字符 `/` 打开面板；`runtime` 在打开会话时 `GET /commands?session_id=` 缓存目录（失败则不阻断普通消息）。Enter 路由：
  - 首 token 命中目录 → `POST /commands {name, arguments}`；`202` 与消息排队同姿态，`200` 把 `output` 作为命令结果行（durable `command/run` / `command/done` 到达后按 seq 收口）。
  - 首 token 不命中 → 本地「未知命令」，保留草稿，不发请求（对齐 DSH 「`/` 行不静默降级」）。
- **焦点**：发送成功、流式增量、工具卡插入、轮折叠都不得移动焦点；接管条出现时焦点进接管条，durable 应答后回 composer 原光标。

### 2.5 工具卡与右栏详情

- `tool/call` 建卡（`running`）；`tool/result` 按 `tool_call_id` 收口（`OK` → ok，否则 failed）；`tool/cancelled` → cancelled。迟到/重复不改状态（以首个终态为准）。
- 摘要从 `arguments` 派生：`bash.command` 首行、`read.path`、`write/edit.path`（`edit` 的 `+n −n` 由 `old_string` / `new_string` 行数差算）、`memory` 的 scope/topic/action、`goal.action`、`todo.items` 数量、`subagent.task` 首行、`present.path`；未知工具给「{name} 完成/失败」。
- 展开体按纯文本渲染 `arguments` JSON 与 `result.content`；超长内容用固定高度滚动，不截断数据。
- 右栏「工具详情」页签在点击独立按钮时打开；四个 tab 只读。Timing 用 `step/start` / `step/end` 的 `ts`。
- **Schema 不显示**：宿主没有工具描述端点，`tool/call` 也无 schema 字段；不伪造。

### 2.6 审批 / 问答接管

```
approval/request 到达 → pendingQueue 队首 = approval
  → Composer 原位换成 ApprovalBar（琥珀条 + 理由 + 命令/路径 + 批准/拒绝）
  → 用户提交 → POST /approvals/{tool_call_id}
     200 → 等 durable approval/response 收口（不乐观改工具卡）
     404 → 接管条退场，等 durable 应答；不弹错误横幅
  → durable approval/response 到达 → 队首出队 → 恢复 composer/草稿/焦点 → 若有下一个待决再接管
```

- **超时**：`capabilities.approval_timeout_seconds`（正整数）→ 倒计时，锚定客户端收到 `approval/request` 的时间；`0` → 正计时 + 「无限等待」+ 取消入口。计时归零只改文案为「等待超时确认…」，**不改判定**；真正的工具失败以 durable `approval/response(UNAVAILABLE)` + `tool/result` 为准。
- **问答**：选项按钮与自由输入；提交走 `/questions/{question_id}`；`404` 同审批竞态；`answer` 只以 durable `question/answered` 定稿，乐观值仅作提交中态。
- **单待决串行**：`pendingQueue` 队首渲染；前一个定稿后才到下一个。

### 2.7 子代理呈现

- `subagent` 卡：折叠行 `子代理 · {task 首行} · {耗时}`，状态由工具四态决定；展开显示 `tool/result.content` 最终文本。
- 会话头「子代理」目录：从 store 的会话列表过滤 `parent_session_id === current.id`，只显示 `title` + `status`；点击走 S0 的只读回放（`/history/events?from=0`）。字段依据 `src/mini_harness/session/host.py::HostSession.view()`（`title` / `status` / `parent_session_id` / `depth`，`status ∈ {idle, running, ended}`）与 `host-api` 的列表契约；该 view **没有** `pendingInteraction` / `awaiting_input`，所以目录只能显示已有条目，不能显示运行中子会话（OQ13 三件套不做）。
- 左栏继续排除 `depth > 0`（S0 判据），不重复列。

### 2.8 滚动跟随

- 画布滚动容器在 `scrollTop + clientHeight >= scrollHeight - 8px` 视为「在底部」。
- 在底部时，新增行/文本增长后 `scrollTo(bottom)`（平滑仅用于「回到最新」按钮，流式跟随用即时）。
- 离开底部 → `following=false`；新增可见行计数 `unread++`；显示浮动按钮；点击 → `following=true`、`unread=0`、平滑回底。
- 组件不直接监听定时器；滚动事件只派发 store 意图。

## 3. 语义（默认值、边界、错误）

- **流式来源**：只认 durable `assistant/chunk`；若 `health.features` 不含 `chunks`，退化为「等 `model/response` 一次成文」，不报错。
- **帧顺序**：任何迟到 chunk（`seq <= lastSeq`）丢弃；已 `finalized` 的 `step_id` 的 chunk 丢弃。
- **重试**：同一 `step_id` 的连续 retry 只渲染一行；`attempt` 取 payload 的 `attempt`（缺失用出现次序）；无 delay 字段，故无倒计时；`max` 未知，不显示 `∞`。
- **审批超时**：`approval_timeout_seconds` 缺失/非整数 → 按 300 处理；`0` 为无限；负数不会出现（宿主启动即拒绝）。
- **批准/拒绝**：请求体固定 `{"decision": "approve" | "deny"}`；`404` 不重试、不弹错；`400` 显示接管条内错误并保留待决。
- **问答**：`answer` 必须非空；空提交不发；`404` 优雅退场；`tool/result(QUESTION_UNAVAILABLE)` 也退场并显示「问题未决」。
- **命令**：目录请求失败 → 面板显示「命令目录不可用」，普通消息仍可发；`POST /commands` 非 2xx 按错误信封显示，不清草稿。
- **工具卡**：失败 `outcome` 原样显示（如 `PATH_NOT_FOUND`），不翻译成成功；`tool/cancelled` 与 `tool/result(TOOL_CANCELLED)` 同时存在时只显示取消态。
- **安全**：所有 payload 文本按纯文本渲染；禁 `dangerouslySetInnerHTML`/`innerHTML`；错误 detail 原样但宿主已保证不含密钥；token 不进 URL/日志。
- **只读回放**：S1 的富行在 `/history/events` 回放时同样生效（工具卡、审批戳、问答戳、轮摘要），但 Composer 与接管条禁用；无操作按钮。
- **无协议改动**：不新增/修改任何宿主端点、事件类型、payload 字段；S1 如发现必须改宿主，停下走独立 change。

## 4. 与既有规格 / 不变量

- **A 日志唯一真源**：所有富行来自 durable 事件；流式缓冲可由 chunk 回放重建，刷新幂等；无客户端私有会话状态机。
- **B 失败也是结果**：工具失败、审批拒绝、超时都显示为结果，不隐藏、不把会话判死。
- **E 围栏**：壳只展示 `error/fence`，不提供绕过；审批是唯一放行入口，超时 fail-closed 只读呈现。
- **F 可观测**：每条行/卡带来源 `seq`；事件时间线仍可指认。
- **host-protocol v1**：只消费已冻结帧；未知 durable 类型保留在事件视图，未知 ephemeral 忽略。
- **控制面**：只打 `/api`，不直连 host；双令牌拓扑不变。

## 5. seam 边界与测试策略

S1 不新增 Python 缝；壳测试自成三层（PRD §8.2），坐「HTTP 黑盒」的姊妹形态。

1. **vitest core**（`shell/tests/core/*`）：chunk 累积与定稿替换、seq 去重、相位优先级、retry 折叠、attempt 部分内容、轮摘要与统计、待决队列与超时数学、工具卡四态与意图分类、命令路由。
2. **vitest runtime + RTL**（`shell/tests/runtime/*`、`components/*`）：取消/审批/问答请求与 404、ticker、草稿与焦点、命令面板键盘、接管条禁用姿态。
3. **Playwright E2E**（`shell/e2e/*`）：真起 `minihns host`（mock fixture）+ `minihns web`，覆盖流式出现与不重复、TTFT 行退场、轮折叠、失败工具卡、审批批准/拒绝/超时、问答、`/` 命令、停止取消、409 队列满不丢草稿、断线后流式文本一致、只读回放富行。
4. **差分**：沿用 S0 的 `kernel_projection.py` 对消息投影做 host `fold` ↔ 壳 reducer 差分；S1 新增的富行不参与 fold（内核没有 UI 投影），用捕获的 durable 帧做壳侧快照断言，期望值来自帧序列而非手写文案。
5. **门禁**：`scripts/shell-gates.sh` 顺序 `npm ci → typecheck → vitest → build → e2e → 边界扫描`；S1 不新增门禁种类。

## 6. 成本与收益

**收益**：过程可见（流式/工具/审批/问答/子代理）是壳从「能看会话」到「能办事」的门槛；所有新增行仍由 durable 事件投影，重连与刷新不丢；审批接管把安全面收束到一个入口。

**代价**：① S1 组件与 reducer 复杂度显著上升；② 只消费 durable chunk 比 ephemeral 多一次落盘延迟（毫秒级，换可回放）；③ 重试无精确倒计时、工具详情无 Schema、审批无 diff 预览，观感弱于 PRD 目标；④ 左栏待决状态只覆盖当前会话；⑤ 运行中子会话不可见；⑥ E2E 需要更多 fixture 与审批等待，壳门禁变慢。

## 7. DSH 十项对齐

**一手出处**：本机安装的官方 npm 包 `@deepseek-ai/dsh-client-ui-conversation@0.1.0-rc.5`（`README.md`、`src/client/chat/ReasoningRow.tsx`、`MessageItem.tsx`、`src/client/input/*`）、`dsh-client-ui-tool@0.1.0-rc.5`、`dsh-client-ui-commands@0.1.0-rc.5`、`dsh-client-ui-subagent@0.1.0-rc.5`；官方产品页只作声明级佐证。包版本可能与 repo master 有 skew，冲突以本机包源码为准；`docs/dsh-reference/` 只作索引。

**逐项锚点**（包内路径省略 `~/.dsh/profiles/node_modules/@deepseek-ai/`）：

- 思考行三段式：`dsh-client-ui-conversation/README.md:23`；`src/client/chat/ReasoningRow.tsx:28-38`（running 用 `latestLine`、`data-follow-end`）与 `:50-57`（`open` 时移除跟随摘要）。
- 重试聚一行：`README.md:27`；`src/client/chat/MessageItem.tsx:97-101`（`retrySummary`）。
- 审批接管 composer：`README.md:17`（`ApprovalPanel` 占 composer、琥珀条、一次性 allow/refuse、durable 应答恢复）。
- 工具纯卡片模型 / 渲染意图 / 通用卡：`dsh-client-ui-tool/README.md:9-17`。
- 命令目录与 `matchEnter` 不降级：`dsh-client-ui-commands/README.md:7-9`。
- 子代理头目录与只读跳转：`dsh-client-ui-subagent/README.md:7-11`。
- 无一手赋值点：TTFT 等首 token 状态行（只在官方产品页可见，无源码锚点，记为声明级）；轮级“已完成折叠”摘要（README `:5` 的 grouped step-summary flow 只证分组，不证折叠文案）。

| # | 项 | DSH（一手） | mini S1 | 结论 |
|---|---|---|---|---|
| 1 | 形状 | 客户端消费 durable 事件；tool 卡由 Runtime 配对后的 `ToolCallBlock` 投影（`ui-tool` README） | 同左，只用冻结帧；新增行全由既有事件派生 | aligned |
| 2 | 机制 | Think row 折叠/跟随/定稿（`ReasoningRow.tsx`）；retry 聚一行（`MessageItem.tsx`）；审批接管 composer（README） | 同左；流式用 durable chunk 累积 | aligned |
| 3 | 语义 | 重试倒计时锚客户端收包、向上取整、1s 下限；`/` 行不静默降级（`ui-commands` README） | 锚客户端收包；**无倒计时**（payload 无 delay）；`/` 未知命令不降级 | simplified |
| 4 | 不变量 | 无对照（A–F 是 mini 自身不变量） | 刷新重放、失败可见、审批 fail-closed | aligned（按 mini 不变量自证） |
| 5 | 面 | 工具五 tab、渲染意图、通用卡兜底（`ui-tool` README）；子代理头目录（`ui-subagent` README） | 四 tab（无 Schema）、五种意图、通用卡、头目录 | simplified |
| 6 | 失败 | 审批一次性 allow/refuse、失败行同密度（README / `ui-tool`） | 同左；超时/404/取消各有终态 | aligned |
| 7 | 组合 | UI 按包组合、slot 注册（README） | 不插件化；组件内聚 | simplified |
| 8 | 资源 | 无一手赋值点（未见流式虚拟化） | 沿用 S0 轮对齐分页；流式行数受限 | deferred |
| 9 | 信任 | 桌面壳令牌不进渲染层；浏览器壳做不到（S0 已记） | token 仍 localStorage（OQ8） | simplified |
| 10 | 回放 | chunk durable 可回放（mini ADR-0058；DSH 包无对应赋值点） | 重连/刷新用 chunk 重建 | aligned（按 mini 协议） |

## 8. 与 PRD 的偏离与原因

| PRD | S1 实际 | 原因 |
|---|---|---|
| F4 依赖 ephemeral `model/delta` | 只消费 durable `assistant/chunk` | 宿主同时推两种，重复；durable 可回放（ADR-0058） |
| 重试倒计时 / `∞` | 「第 n 次 + 已等待」 | `model/retry` 只有 `attempt`/`status`，无 delay/max |
| 工具详情五 tab（含 Schema） | 四 tab | 宿主无工具描述端点，事件无 schema |
| 审批条 write/edit diff 预览 | 路径 + `+n −n` | F9 属 S2；S1 不引 diff 组件 |
| 超时「重新发起」 | 文字引导 | 宿主无重发审批 API，不做假按钮 |
| 左栏待决状态点 | 只对当前打开会话生效 | `/sessions` 无 `pendingInteraction` 字段 |
| 子代理卡显示子会话 id | 仅任务摘要/耗时/最终文本 | `subagent` 的 `tool/result` 无结构化 session_id |
| F4 木棉/扫光/reduced-motion | 静态中性样式 | 2026-12-10 人裁：动效留 S3 |
