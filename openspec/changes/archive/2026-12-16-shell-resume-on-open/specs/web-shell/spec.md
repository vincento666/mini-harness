## ADDED Requirements

### Requirement: 已结束会话打开即自动恢复

打开 `status === "ended"` 且 `depth === 0` 的顶层会话时，壳 SHALL 自动发起一次 `POST /api/sessions/{id}/resume`（无请求体），MUST NOT 等待用户点击任何按钮；成功后以响应中的 `SessionEntry` 替换列表条目（状态转 `idle`）并**按与打开 idle 会话完全相同的路径重开连接**（snapshot 基线 → 无游标全量 durable 回放），MUST NOT 为 resume 特化连接逻辑，MUST NOT 在成功路径上先走或继续走 `/history/events`。打开已结束会话 SHALL NOT 渲染 `readonly-badge`「只读回放」徽标、`composer-ended` 只读说明条与 `composer-resume`「继续此会话」按钮。恢复在途时 composer SHALL 保持禁用、placeholder 为「正在恢复会话…」；恢复成功后恢复可输入；恢复失败 SHALL 显示 `resume-error` 与 `resume-retry`（文案「重试」，`resuming` 时 `disabled`，且恢复中的重试保留 `resume-error` 可见），并尝试用 `GET /api/sessions/{id}/history/events?from=0` 回退加载历史记录（只喂投影，不置 `history_complete` 终态、不显示「回放完成」）；该回退端点也失败时（如 `SESSION_NOT_FOUND` 时宿主同样 404）壳 SHALL 忽略回退错误、画布保持为空，只显示 `resume-error` 与 `resume-retry`，不得抛错或改错文案。失败态 composer 保持禁用、placeholder 为「会话已结束」。`depth > 0` 的子代理子会话 MUST NOT 自动 `/resume`（见「子代理呈现与父会话目录」）。恢复错误分类、并发去重与切换会话的清场见「历史会话续聊（resume）」。

#### Scenario: 顶层已结束会话打开即恢复

- **WHEN** 点击列表里一个 `status === "ended"`、`depth === 0` 的会话，宿主 `/resume` 返回 200 `{status: "idle"}`
- **THEN** 壳自动发出恰一次 `POST /api/sessions/{id}/resume`；条目的 `status` 转 `idle`；壳随后只走活会话两段式（`?snapshot=1` 与无游标 `/events`），不再请求 `/history/events`；`readonly-badge`、`composer-ended`、`composer-resume` 均不存在；`composer-input` 可用，发送的消息经活流到达画布

#### Scenario: 恢复失败仍有历史且可重试

- **WHEN** 自动恢复返回 `409 WORKSPACE_MISSING`，宿主仍保有该会话历史
- **THEN** `resume-error` 显示 `WORKSPACE_MISSING: <detail>`；画布经 `/history/events?from=0` 显示历史消息且没有 `stream-end[data-reason="history_complete"]`；`composer-input` 仍禁用、placeholder 为「会话已结束」；`readonly-badge` / `composer-ended` / `composer-resume` 均不存在；`resume-retry` 可点，重试成功后该会话恢复可输入且 `resume-error` 消失

#### Scenario: 恢复失败且没有历史可回退

- **WHEN** 自动恢复返回 `SESSION_NOT_FOUND`（`/history/events?from=0` 同样 404）
- **THEN** `resume-error` 显示「宿主里找不到这个会话」；画布为空但不崩溃，无 `readonly-badge` / `composer-ended` / `composer-resume`；`composer-input` 禁用、placeholder 为「会话已结束」；`resume-retry` 可点

#### Scenario: 恢复期间不重复提交

- **WHEN** 一次恢复请求尚未返回时，用户再次选中该会话（或尝试点击处于 `disabled` 的 `resume-retry`）
- **THEN** 壳不发起第二个 `POST /resume`，不改变列表条目状态；处于恢复中的 `resume-retry` 为 `disabled`（若 `resume-error` 正在显示）

#### Scenario: 子代理子会话不自动恢复

- **WHEN** 点击 `depth > 0` 的子会话（无论 `status`）
- **THEN** 壳不发 `POST /resume`，只走 `/history/events?from=0` 的只读查看（见「子代理呈现与父会话目录」）；`resumeSession` 对该会话也返回 `no-session` 且不发请求

## MODIFIED Requirements

### Requirement: 会话头

中栏画布顶部、视图 tab 之上 SHALL 常驻当前会话的会话头，取代既有「会话 <title>」那一行；标题元素 SHALL 继续带 `data-testid="canvas-current"`；`status === "ended"` 时 MUST NOT 渲染 `readonly-badge`「只读回放」徽标（顶层已结束会话打开即自动恢复，子代理只读查看也不显示该徽标）。`currentSessionId === null` 时 MUST NOT 渲染会话头（空态仍只由 `canvas-empty` 表达）。会话头数据只来自 `projection.records`（MUST NOT 用按回放游标裁剪的记录）与 `GET /api/sessions` 条目，MUST NOT 因渲染会话头发起任何网络请求。

会话头 SHALL 显示：标题（会话条目 `title` → `session_id` 前 8 位 → 「会话」）、`session_id` 短形（前 8 位，等宽，`title` 给完整 id）、工作区（`session/start.payload.workspace` → 会话条目 `workspace` → 「宿主默认目录」）、模型组合（最后一条带 `provider` 的 `model/request` 的 `provider` / `model` → `session/start.payload` 的 `provider` / `model`；`model` 非空显示 `provider/model`，为空时只显示 `provider`）、权限（**最后一条带 `approval` 的 `turn/start`** 的 `sandbox` / `approval` → `session/start.payload` 的同名字段；审批显示 `ask`→「询问」/`auto`→「自动」，沙箱三值照原文）、状态徽标（与左栏同一 `SessionBadge` 分类，传同一 `decidedApprovals` 乐观集合）。字段缺失 SHALL 渲染 `—`（工作区缺失渲染「宿主默认目录」），MUST NOT 用默认值、当前设置或其它会话的值补齐。**同上来源**的 `sandbox === "danger-full-access"` 时 SHALL 另渲染常驻红色「完全访问」徽标（与状态徽标分离，`data-testid="session-header-danger"`）；权限切回非危险档后该徽标 SHALL 消失。每个字段的 `title` SHALL 给出原始值或全文（标题、路径、`approval=` / `sandbox=` 原文），保证界面可追溯到日志。子代理只读查看与恢复失败的已结束会话 SHALL 同样按历史投影里最后一条带选择的 `model/request`、最后一条带 `approval` 的 `turn/start` → `session/start` 渲染；这些记录不在已加载窗口内时按缺失处理。切换会话时头部 SHALL 随会话重算，MUST NOT 重建画布与 composer 的 DOM 身份。

#### Scenario: 会话头显示会话事实

- **WHEN** 打开一个 `session/start.payload` 含 `provider:"mock"`、`model:"mock"`、`sandbox:"workspace-write"`、`approval:"ask"`、`workspace:"/tmp/ws"` 的会话
- **THEN** 头部依次显示标题、`id` 前 8 位、`/tmp/ws`、`mock/mock`、审批「询问」、沙箱「工作区可写」与状态徽标；`title` 分别含完整 id、完整路径与 `approval=ask` / `sandbox=workspace-write`

#### Scenario: 切换后会话头与 composer 一致

- **WHEN** 会话从模型 A 切到 B 并跑完一轮
- **THEN** 头部的模型组合显示 B，与 composer 的模型控件相同；MUST NOT 仍显示 `session/start` 的 A

#### Scenario: 权限切换后头部同步

- **WHEN** 会话从 `workspace-write` + `ask` 切到 `read-only` + `ask` 并跑完一轮
- **THEN** 头部的审批仍是「询问」、沙箱变为「只读」，与 composer 的权限控件同一来源；MUST NOT 仍显示创建时的 `workspace-write`

#### Scenario: 缺字段不猜

- **WHEN** 会话日志的已加载窗口里没有 `session/start`，只有消息与工具事件
- **THEN** 头部仍显示会话条目里的标题与状态，工作区按条目 `workspace` 或「宿主默认目录」，模型/审批/沙箱显示 `—`，不发起补拉请求

#### Scenario: 状态徽标与侧栏同源

- **WHEN** 当前会话存在未闭合的 `approval/request`
- **THEN** 头部徽标为琥珀「等待审批」，与左栏该行状态文案一致；收到 `approval/response` 后转为「运行中」或「空闲」

#### Scenario: 回放不影响会话头

- **WHEN** 在轨迹页回放历史事件
- **THEN** 会话头仍显示当前会话的事实与 live 状态，不随回放游标改变

#### Scenario: 危险档位常驻红徽标

- **WHEN** 最后一条带 `approval` 的 `turn/start`（没有时取 `session/start.payload`）的 `sandbox` 为 `danger-full-access`
- **THEN** 头部出现红色「完全访问」徽标（`session-header-danger`），状态徽标仍按 `pending/running/idle/ended` 独立着色

#### Scenario: 切回非危险档后徽标消失

- **WHEN** 会话从 `danger-full-access` + `auto` 切回 `workspace-write` + `ask` 并跑完一轮
- **THEN** 头部不再出现 `session-header-danger`，沙箱显示「工作区可写」

#### Scenario: 空态不渲染会话头

- **WHEN** 删除当前会话或未选中任何会话
- **THEN** 页面只显示 `canvas-empty`，不渲染 `session-header`，也不出现只有 `—` 的空头部

#### Scenario: 已结束会话不显示只读徽标

- **WHEN** 打开任一 `status === "ended"` 的会话（顶层或子代理子会话）
- **THEN** 会话头不出现 `readonly-badge`；状态徽标仍按 `ended` 显示「已结束」

### Requirement: 活会话发送与排队

Composer SHALL 在输入为空时拒绝发送（MUST NOT 发 `POST /api/sessions/{id}/messages` 或 `/commands`）。非空普通发送 SHALL 走 `POST /api/sessions/{id}/messages`：`202` 且无 `queued` 时立即显示乐观用户气泡；`202` 且 `queued: true` 时 SHALL 显示「已排队」并保留草稿可见性；`409 SESSION_BUSY` 时 SHALL 显示「上一条还在跑」并保留草稿，MUST NOT 清空输入。durable `user/message` 到达后 SHALL 按 `seq` 收口，乐观气泡不得最终重复。Enter SHALL 发送、Shift+Enter SHALL 换行、Cmd/Ctrl+Enter SHALL 与 Enter 等价。草稿 SHALL 按会话保留并在切换会话、审批/问答接管后恢复。会话 `ended`（自动恢复中、恢复失败）、子代理子会话（`depth > 0`，只读查看）或轨迹回放时 Composer SHALL 禁用并把原因写进 placeholder（自动恢复中「正在恢复会话…」、恢复失败「会话已结束」、子代理只读查看「子代理会话（只读查看）」、轨迹回放「回放中」）；审批/问答接管期间 SHALL 复用禁用姿态并把原因写进 placeholder，MUST NOT 用弹窗报错。已结束会话的自动恢复与错误提示见「已结束会话打开即自动恢复」。会话 `running` 时 SHALL 显示停止按钮（语义见「取消、跨会话草稿与命令面板」）。

#### Scenario: 空白不发

- **WHEN** 输入只有空白并按下 Enter
- **THEN** 不发请求，输入保持原样

#### Scenario: 排队不丢草稿

- **WHEN** 一轮正在跑时发送第二条消息且服务端返回 `202, queued: true`
- **THEN** 显示「已排队」，随后 durable `user/message` 到达时该消息只出现一次

#### Scenario: 队列满保留草稿

- **WHEN** 服务端返回 `409 SESSION_BUSY`
- **THEN** 显示「上一条还在跑」，输入内容仍在 Composer 中

#### Scenario: 只读与失败态占位说明禁用原因

- **WHEN** 当前会话为子代理子会话（`depth > 0`，无论 `status`），或自动恢复在途 / 恢复失败的顶层已结束会话
- **THEN** `composer-input` 禁用且 placeholder 分别为「子代理会话（只读查看）」「正在恢复会话…」「会话已结束」；不出现 `composer-ended` 只读条或 `composer-resume` 按钮；无选中会话时不渲染 Composer（空态由 `canvas-empty` 表达）

### Requirement: 子代理呈现与父会话目录

`subagent` 工具调用 SHALL 渲染为专用工具卡：折叠行显示任务摘要（`tool/call.arguments.task` 首行）、耗时与状态；展开显示 `tool/result.content`（子会话最终文本）或失败原因。子代理会话 MUST NOT 出现在左栏（S0 已定），父会话头 SHALL 提供「子代理」目录：数据来自 `GET /api/sessions` 中 `parent_session_id` 等于当前会话 id 的条目，显示标题与状态，点击 SHALL 打开该子会话的只读查看：只走 `GET /api/sessions/{id}/history/events?from=0`，MUST NOT 对其自动 `POST /resume`、MUST NOT 对其发 `/messages`、`/cancel` 或变更类请求；只读查看只按 `depth > 0` 判定（不依赖 `status`），即使列表条目非 `ended` 也 MUST NOT 走活流或放开发送；只读查看不渲染 `readonly-badge`、`composer-ended` 或 `composer-resume`，composer SHALL 禁用且 placeholder 为「子代理会话（只读查看）」，模型与权限控件同样禁用并给出只读原因。运行中的子会话不在 `/sessions` 中（宿主收尾才登记），目录 MUST NOT 伪造运行中条目；S1 MUST NOT 提供父画布内嵌实时流，也 MUST NOT 从工具事件推断子会话 id。

#### Scenario: 子代理卡显示最终文本

- **WHEN** 回放一次成功的 `subagent` 调用
- **THEN** 卡片折叠行显示任务首行，展开显示 `tool/result.content` 的最终文本

#### Scenario: 目录列出收尾后的子会话

- **WHEN** 当前父会话有两个已收尾子会话
- **THEN** 会话头目录显示两条，点击进入只读查看（只发 `/history/events?from=0`、不发 `/resume`），且左栏仍不列它们

#### Scenario: 运行中子会话不伪造

- **WHEN** 子会话正在运行、尚未登记
- **THEN** 目录不显示它，也不出现「加载中」假行

### Requirement: 轨迹导航与回放

壳 SHALL 在会话体提供「轨迹」视图页签（保留既有「对话 / 事件」）。轨迹 SHALL 按 durable 事件把记录分为 Turn 与 Step 两层：`turn/start` 开新 Turn，`turn/end` 收口；非 compaction 的 `model/request` 开新 Step；该步的 `model/response`、`tool/call`、`tool/result` 归入对应 Step。事务性 `model/request(purpose="compaction")` SHALL 不新增 Step。轨迹 SHALL 显示指标 chips：总时长（首末 durable `ts` 差）、轮数、步数、工具调用数，计数 SHALL 与回放口径一致。每条记录 SHALL 带可见角色标签：`session/start` 为 SYSTEM，注入类用户消息（`memory/loaded`、`workspace-instructions`、`skill-catalog`）为 CONTEXT，普通用户消息为 USER，`model/response` 为 ASSISTANT，工具事件为 TOOL；不同角色 SHALL 有可见的颜色或底纹区分（PRD 点名的 SYSTEM/CONTEXT/USER/ASSISTANT/TOOL 着色流）。工具行 SHALL 内联 `tool/call` 参数 JSON 与 `tool/result` 摘要，点击 SHALL 打开右栏工具详情。未知或畸形 payload MUST NOT 使轨迹崩溃。

轨迹 SHALL 提供「重放」：按 `seq` 前缀在画布上动画重演已加载的 durable 记录，速度可选 1x / 2x / 4x；节拍 SHALL 落在非 chunk 记录上，`assistant/chunk` 随所在前缀一起显示。回放 MUST 只做客户端重投影，MUST NOT 发请求、MUST NOT 移动连接游标、MUST NOT 写日志。回放期间 composer SHALL 禁用并说明原因；切换会话或离开视图 SHALL 先停止回放并清除定时器。停止或结束后 SHALL 立即恢复完整投影与实时尾部，期间到达的 live 帧 MUST NOT 丢失。

#### Scenario: 轮与步分组

- **WHEN** 回放一个含 2 轮、每轮 2 个模型步与 3 次工具调用的会话
- **THEN** 轨迹显示 2 个 Turn、4 个 Step、工具调用 chip 为 3，总时长等于首末记录时间差

#### Scenario: 角色着色

- **WHEN** 轨迹同时含 `session/start`、`memory/loaded`、普通 `user/message`、`model/response` 与 `tool/call`
- **THEN** 五行分别显示 SYSTEM / CONTEXT / USER / ASSISTANT / TOOL 标签，且标签样式互不相同

#### Scenario: 工具参数到结果

- **WHEN** 点击轨迹中一次 `tool/call(bash)` 行
- **THEN** 右栏打开该 `tool_call_id` 的工具详情，轨迹内联显示参数 JSON 与结果摘要

#### Scenario: 回放前缀推进

- **WHEN** 点击「重放」并选择 2x
- **THEN** 画布按 seq 逐段增加已显示记录，不一次性跳到末尾，且期间零新增网络请求

#### Scenario: 回放恢复不丢 live

- **WHEN** 回放进行中到达新的 durable 帧，随后停止回放
- **THEN** 画布恢复到包含该新帧的最新尾部，记录无丢失、无重复

#### Scenario: 切换会话停回放

- **WHEN** 回放进行中切换会话或离开轨迹视图
- **THEN** 回放停止，之后不再有待触发的回放 tick，也不影响新会话

#### Scenario: 只读查看的会话可回放

- **WHEN** 打开一个子代理只读查看的已结束子会话（或自动恢复失败的会话）并进入轨迹页
- **THEN** 轨迹与重放可用；进入重放期间零新增请求，只读查看也不发送 `/messages`、`/cancel` 或审批问答请求

### Requirement: 历史会话续聊（resume）

壳 SHALL 在打开 `status === "ended"` 且 `depth === 0` 的会话时自动发起 `POST /sessions/{id}/resume`（无请求体；触发时机与只读态移除见「已结束会话打开即自动恢复」），成功时以响应中的 `SessionEntry` 替换列表条目、状态转 `idle`，并**按与打开 idle 会话完全相同的路径重开连接**（snapshot 基线 → 无游标全量 durable 回放）。壳 MUST NOT 为 resume 特化连接逻辑，MUST NOT 在 resume 成功后继续走 `/history/events`。resume 失败 SHALL 在 `resume-error` 显示明确原因且不得静默：`SESSION_BUSY` → 「会话仍在运行，无法恢复」；`SESSION_NOT_FOUND` → 「宿主里找不到这个会话」；其余 → `${code}: ${detail}`（按 `code` 不按 HTTP 状态码分类）。同一次恢复只能有一个在途请求：`resuming` 期间重入（含连点 `resume-retry`）MUST NOT 发出第二个请求、MUST NOT 改变列表条目状态；`resume-retry` 在 `resuming` 时 `disabled`。切换会话 SHALL 清空上一次的恢复错误与进行中状态。恢复请求的响应到达时，若当前会话已切换到其它会话：成功 SHALL 仍更新列表条目但 MUST NOT 把旧会话的流接回当前画布、MUST NOT 覆盖新会话的 `resuming`；失败 MUST NOT 把 `resumeError` 或 `resuming` 写到新会话。自动恢复失败且当前会话未切走时，壳 SHALL 回退用 `/history/events?from=0` 加载历史（见「已结束会话打开即自动恢复」）；此时壳 MUST NOT 发送 `/messages`、`/cancel`、审批或问答请求。

#### Scenario: 同进程已结束会话续聊

- **WHEN** 用户打开一个 `ended` 顶层会话，宿主返回 200 `{status: "idle"}`
- **THEN** 该列表项转 `idle`，composer 恢复可输入，随后发送的消息经活流到达画布

#### Scenario: 跨重启索引会话续聊

- **WHEN** 宿主重启后打开一个尾部闭合的磁盘索引会话（重装配成功返回 200）
- **THEN** 壳同上进入活会话；壳不区分「同进程/重装配」

#### Scenario: 续聊后不再只读回放

- **WHEN** resume 返回 200 且壳已重开连接
- **THEN** 壳不再请求 `/history/events`，后续帧来自活会话 `/events`

#### Scenario: 会话仍在运行

- **WHEN** resume 返回 `SESSION_BUSY`
- **THEN** `resume-error` 显示「会话仍在运行，无法恢复」，`resume-retry` 恢复可点；壳不发起活流连接（无 `/events`、无 `/messages`），若该会话历史可用则回退显示历史（见「已结束会话打开即自动恢复」）

#### Scenario: 找不到会话

- **WHEN** resume 返回 `SESSION_NOT_FOUND`
- **THEN** `resume-error` 显示「宿主里找不到这个会话」，不静默；回退历史同样失败时画布为空

#### Scenario: 其它失败码不被误读

- **WHEN** resume 返回 `WORKSPACE_MISSING`（同为 HTTP 409）或未知 code
- **THEN** `resume-error` 显示 `${code}: ${detail}`，MUST NOT 显示「会话仍在运行，无法恢复」；壳按 `code` 而非状态码分类

#### Scenario: 恢复中不重复提交

- **WHEN** 一次 resume 尚未返回时用户再次选中该会话（或尝试点击处于 `disabled` 的 `resume-retry`）
- **THEN** 壳不发起第二个请求、不改变列表条目状态；处于恢复中的 `resume-retry` 保持禁用

#### Scenario: 恢复失败态不越权

- **WHEN** 会话自动恢复失败且未重试成功
- **THEN** composer 不可输入、不出现发送/停止按钮，壳不发送任何变更类请求

#### Scenario: 等待期间切走会话

- **WHEN** 自动恢复在途时用户切换到另一个会话，随后旧请求返回
- **THEN** 成功时仍以响应 `SessionEntry` 更新列表条目，但 MUST NOT 把旧会话的流接回当前画布、MUST NOT 改写新会话的 `resuming`；失败时 MUST NOT 把 `resumeError` / `resuming` 写到新会话

### Requirement: 历史回放与列表呈现

壳 MUST NOT 在会话头显示「只读回放」徽标（会话头规则见「会话头」）。左栏会话项 SHALL 显示状态点、标题与相对创建时间，MUST NOT 渲染 `turns` 徽标（`session-turns-*` 锚点移除；轮 / 步计数只在打开会话后的 composer 卡下统计行展示，见「会话列表、新建与关闭」）；标题 SHALL 带完整文本的 `title`。首次加载会话列表期间 SHALL 显示加载文案；刷新失败 SHALL 保留已渲染列表（现有行为）。状态点 SHALL 按「会话列表、新建与关闭」的分类（待决交互 ＞ 运行中 ＞ 空闲/已结束）呈现：当前会话可由 durable 投影判待决，非当前会话 MUST NOT 伪造或推断待决态。

#### Scenario: 不渲染只读徽标

- **WHEN** 选中一个 `status === "ended"` 的会话
- **THEN** 会话头不出现 `readonly-badge`；选中 `idle` 或 `running` 会话时也不出现

#### Scenario: 左栏会话项无轮次徽标

- **WHEN** 列表项含 `turns = 3` 的会话与 `turns = 0` 的新会话
- **THEN** 两项都显示状态点、标题与相对时间，不出现「3 轮」或任何轮次徽标；`session-turns-*` 数量为 0

#### Scenario: 加载态

- **WHEN** 首次请求 `GET /sessions` 尚未返回
- **THEN** 左栏显示「正在加载会话…」，不显示「暂无会话」

### Requirement: 桌面通知（页面存活）

壳 SHALL 在当前会话出现关注事件且用户不在页面前台时发送浏览器通知。关注事件只有三类：新出现且未闭合的 `approval/request`、新出现且未闭合的 `question/asked`、新落盘的 `turn/end`。通知 SHALL 只在同时满足以下条件时发出：设置里的通知开关为开、`Notification.permission === "granted"`、页面不在最前（`document.hidden === true || document.hasFocus() === false`）、且不在回放模式。页面在前台且聚焦时 MUST NOT 发出通知。

通知 SHALL 以会话标题为标题（条目标题为空时回退 `session_id` 前 8 位），正文说明事件类型（需要审批的工具名或「计划复核」、需要回答的问题首行、本轮已完成或本轮停止原因），MUST NOT 包含工具参数、文件路径或密钥。同一事件 MUST 只通知一次（以 `approval` 的 `tool_call_id`、`question` 的 `question_id`、`turn/end` 的 `seq` 去重）；批量生成的通知 MUST 保持到达顺序（待决按 seq 升序，轮尾在末尾）。同一会话同一类事件 SHALL 共用一个通知替换键，后到者替换前一条（MUST NOT 在多轮任务里堆叠）。点击通知 SHALL 聚焦窗口并选中对应会话。

打开会话时 SHALL 建立静默基线：以 `?snapshot=1` 返回的 `last_seq` 为界，seq 不大于该值的 durable 帧 MUST NOT 触发通知；历史回放（子代理只读查看或自动恢复失败后回退加载的已结束会话）MUST NOT 触发通知；打开已结束顶层会话自动恢复成功后按活会话静默基线处理，回放的旧帧（seq 不大于快照 `last_seq`）MUST NOT 通知。快照不可得时该次连接 MUST 保持静默。刷新与首屏全量回放 MUST NOT 把历史事件重放成新通知；断线期间新落盘的关注事件在重连后 SHALL 提醒一次（视为「错过但仍在等」），MUST NOT 借此补发更早的历史。

浏览器通知权限 MUST 只在用户手势（设置面板的通知开关或「请求权限」按钮）内请求，MUST NOT 在页面加载或事件到达时自动弹出。权限被拒绝或浏览器不支持时，壳 SHALL 在设置面板显示明确状态，MUST NOT 把通知标记为已开启，MUST NOT 抛错或阻塞会话。持久化的开关为开但浏览器权限已被撤销（`denied` / `unsupported`）时，设置面板 SHALL 把开关显示为关闭，MUST NOT 改写持久值（恢复权限后仍按原开关生效）。通知设置 SHALL 持久化在壳侧偏好中，**缺省为开启**；权限未授予时 SHALL 显示「待授权」提示，且实际发送仍以浏览器权限为准。

通知 MUST NOT 新增网络请求、MUST NOT 改变事件流或日志、MUST NOT 依赖宿主协议新增字段；跨会话待决检测不在本 Requirement 内（宿主 `GET /sessions` 没有 `pendingInteraction` 时壳 MUST NOT 伪造）。

#### Scenario: 后台收到审批请求

- **WHEN** 通知已开启且已授权，页面切到其它标签页，当前会话落一条 `approval/request`
- **THEN** 壳发出一条通知，标题为会话标题，正文含「需要审批」与该工具名；同一 `tool_call_id` 不重复通知

#### Scenario: 页面在前台不提醒

- **WHEN** 页面可见且窗口聚焦，当前会话落一条 `approval/request` 或 `turn/end`
- **THEN** 壳不发出任何通知（接管条与轮尾照常渲染）

#### Scenario: 轮结束通知

- **WHEN** 页面不在最前，当前会话落一条 `turn/end`（`stop_reason` 为 `MODEL_COMPLETED`）
- **THEN** 发出「本轮已完成」通知；`stop_reason` 为失败或取消时正文给出对应停止原因

#### Scenario: 计划复核按审批通知

- **WHEN** 页面不在最前，内核为 `exit_plan_mode` 落一条 `purpose="plan-review"` 的 `approval/request`
- **THEN** 发出审批通知，正文为「需要审批：计划复核」，不新增独立事件类型

#### Scenario: 多轮任务不堆叠通知

- **WHEN** 目标自动续跑连续完成七轮，页面始终不在最前
- **THEN** 每轮各触发一次通知构造，但同一会话同一类的通知替换键相同（后到者替换前一条）

#### Scenario: 断线期间的新事件

- **WHEN** 连接中断期间落了一条新的 `approval/request`，随后续读重连
- **THEN** 该审批在重连后提醒一次；断线前已读过的历史事件不补发

#### Scenario: 点击通知回到会话

- **WHEN** 用户点击一条通知
- **THEN** 窗口被聚焦，壳选中该通知对应的会话

#### Scenario: 静默基线

- **WHEN** 打开一个日志里已有 `turn/end` 与未闭合 `approval/request` 的会话，且页面不在最前
- **THEN** 加载与首屏回放期间零通知；只有 seq 大于快照 `last_seq` 的新帧才可能触发

#### Scenario: 权限只在手势内申请

- **WHEN** 页面首次加载，或事件到达时权限仍为 `default`
- **THEN** 壳不弹权限提示；只有用户点击通知开关或「请求权限」时才请求

#### Scenario: 权限被拒

- **WHEN** 浏览器拒绝通知权限，用户再次打开设置面板
- **THEN** 面板显示「已被浏览器拒绝」，开关显示为关闭（即使持久值仍为开），会话与审批不受影响；恢复权限后重新打开面板即按原设置生效

#### Scenario: 不伪造跨会话提醒

- **WHEN** 另一个未选中的会话在等审批（它的 durable 投影未加载）
- **THEN** 壳不发出该会话的通知，也不读取它的事件

### Requirement: composer 模型选择与会话内切换

composer SHALL 显示当前会话的模型选择，并提供切换入口。显示与切换的唯一事实源是 durable 投影：**最后一条带 `provider` 的 `model/request`** 的选择字段；没有这样的记录时回落 `session/start.payload` 的 `provider` / `model`；两者都没有时显示 `—`。显示规则与会话头相同：`model` 非空显示 `provider/model`，为空时只显示 `provider`（mock 显示 `mock`）。MUST NOT 只信本地状态或 POST 响应，刷新后 SHALL 从日志重建。

切换入口 SHALL 是 composer 工具行里的模型控件（`data-testid="model-select"`），下拉项来自 `Settings.profiles`；当前选择命中某条档案（`provider` 与 `model` 相等）时该项高亮。没有任何档案时，下拉 SHALL 只显示当前模型并给出「到设置里添加模型配置」的提示，MUST NOT 伪造候选或回落到宿主默认。选中档案后壳 SHALL 发 `POST /api/sessions/{id}/model`，请求体带该档案的 `provider` / `model` / `base_url` / `api_key_env` / `window` / `reserve`，空值 MUST NOT 出现，`proxy` MUST NOT 出现（出口是宿主启动期事实）。切换 MUST NOT 发 `POST /api/sessions`、MUST NOT 新建或重建会话、MUST NOT 清空画布、草稿或回放状态、MUST NOT 改写工作区默认值。

请求成功（2xx）后，控件 SHALL 显示「<新模型> · 待生效」（`data-testid="model-pending"`），直到该会话出现一条带新 `provider` 与 `model` 的 `model/request` 才去掉；MUST NOT 在请求返回时把新模型当作已生效。请求失败（`MODEL_UNAVAILABLE` / `INVALID_ARGUMENT`）SHALL 显示人话错误、保留原选择，MUST NOT 回落、MUST NOT 自动重试、MUST NOT 修改本地档案。`status === "ended"` 的会话（自动恢复中、恢复失败）或子代理子会话（`depth > 0`，只读查看）SHALL 禁用该控件；顶层已结束会话 `title` 写「会话已结束：无法切换模型（模型：<全名>）」，子代理子会话 `title` 写「子代理会话（只读查看）：无法切换模型（模型：<全名>）」。会话 `running` 时控件 SHALL 保持可用（切换在下一轮生效），MUST NOT 因此取消当前轮。

#### Scenario: 切换后下一轮生效

- **WHEN** 会话当前为档案 A，用户在下拉里选档案 B，随后发送一条消息
- **THEN** 壳发出一次 `POST /api/sessions/{id}/model`（请求体含 B 的 provider/model/base_url/api_key_env/window，不含 proxy 与空值）；控件先显示「待生效」，B 的 `model/request` 到达后显示 B；该消息的回答来自 B

#### Scenario: 运行中可切换

- **WHEN** 会话 `status=running` 时用户选择另一条档案
- **THEN** 控件可用且发出一次 `POST .../model`；当前轮不停、画布不重置；下一轮生效

#### Scenario: 已结束会话禁用

- **WHEN** 当前会话 `status=ended`（自动恢复中、恢复失败）或子代理子会话（`depth > 0`，只读查看）
- **THEN** 模型控件禁用，`title` 含「会话已结束」/「子代理会话（只读查看）」与模型全名；点击不发出任何请求

#### Scenario: 刷新后从日志重建

- **WHEN** 会话切换到 B 并跑完一轮后刷新页面
- **THEN** 控件显示 B（来自日志里的 `model/request`），不依赖本地偏好或内存状态

#### Scenario: 失败不回落

- **WHEN** 选中一条缺密钥的档案，宿主返回 400 `MODEL_UNAVAILABLE`
- **THEN** 壳显示人话错误，控件仍是切换前的模型，网络里只有一次 `POST .../model`，没有第二次请求，也没有 `POST /api/sessions`

#### Scenario: 没有档案时只显示当前模型

- **WHEN** `Settings.profiles` 为空
- **THEN** 下拉只有当前模型与「到设置里添加模型配置」的提示，不显示伪造候选，也不自动发请求

### Requirement: composer 权限选择与会话内切换

composer SHALL 在输入卡底行左侧提供权限控件（`data-testid="permission-select"`），其右侧是模型控件与发送 / 停止按钮。显示的唯一事实源是 durable 投影：**最后一条带 `approval` 的 `turn/start`** 的 `sandbox` / `approval`；没有这样的记录时回落 `session/start.payload` 的同名字段；两者都没有时显示 `—`。MUST NOT 只信本地状态或 POST 响应，刷新后 SHALL 从日志重建。模式 SHALL 由两条轴反查：`read-only` + `ask` → 「只读」，`workspace-write` + `ask` → 「工作区可写」，`danger-full-access` + `auto` → 「完全访问」；其它组合 SHALL 显示两轴文案「<档位名> · <审批名>」（如 `read-only` + `auto` 显示「只读 · 自动」），MUST NOT 归入三种标准模式之一。

控件 SHALL 与模型控件共用同一个 chip 形态（28px 高、无边框、圆角、hover `surface-hover`、16px 图标、13px/500 文案、chevron 打开时旋转、`prefers-reduced-motion: reduce` 下不旋转），聚焦 SHALL 用全局 2px 焦点环（MUST NOT `outline-none` 而无替代），MUST NOT 一个带描边一个无描边。`.composer-tools` 容器宽度 ≤460px 时 SHALL 只保留图标、隐藏文案，`aria-label` 与 `title` 仍给模式全名；宽度 >460px 时文案 SHALL 重新出现。触发器 SHALL 带 `aria-haspopup="menu"` 与 `aria-expanded`（打开为 `true`，关闭为 `false`）。

下拉 SHALL 是锚定在触发器上的浮层（`role="menu"`、`position: fixed`），恰有三项且顺序为「只读」「工作区可写」「完全访问」；候选是壳侧常量，MUST NOT 读 `Settings.profiles`、MUST NOT 因设置里没有档案而减少选项、MUST NOT 出现第四项（没有「自动审查」）。当前模式对应的项 SHALL 高亮并带 `data-active="true"`，其余项 `data-active="false"`；`custom` 组合时三项都是 `data-active="false"`。不可用的项 SHALL `disabled` 并给出 `title` 与行内原因。菜单项 SHALL 是 `role="menuitem"`，命中区高度 ≥ 24px。点击当前模式对应的项 SHALL 只关闭下拉，MUST NOT 发请求、MUST NOT 弹确认。Esc、点击浮层与触发器之外的区域 SHALL 关闭下拉且不改变任何状态；composer 不在侧栏滚动容器内，侧栏滚动 MUST NOT 关闭这个下拉。

选择「只读」SHALL 发 `POST /api/sessions/{id}/permission`，请求体恰为 `{"sandbox":"read-only","approval":"ask"}`；「工作区可写」→ `{"sandbox":"workspace-write","approval":"ask"}`；两者 MUST NOT 出现第三个键。「完全访问」SHALL 先打开风险确认浮窗（`role="dialog"` + `aria-modal="true"`，正文说明会绕过工作区边界与审批，含复选「我已了解这些风险，并愿意继续」），确认按钮在勾选前 SHALL `disabled`；取消、Esc、点遮罩 SHALL 关闭浮窗且 MUST NOT 发出请求；勾选并确认后 SHALL 发 `{"sandbox":"danger-full-access","approval":"auto"}`。切换 MUST NOT 发 `POST /api/sessions`、MUST NOT 新建或重建会话、MUST NOT 清空画布、草稿或回放状态、MUST NOT 改写工作区（分组）默认值。

响应 2xx 后控件 SHALL 显示「待生效」（`data-testid="permission-pending"`），直到该会话出现一条 `seq` 大于响应 `cursor` 的 `turn/start` 才去掉；MUST NOT 在响应返回时把新模式当作已生效。响应失败（`PERMISSION_UNAVAILABLE` / `INVALID_ARGUMENT` / `SESSION_NOT_FOUND`）SHALL 显示人话错误、保留切换前的模式、MUST NOT 渲染「待生效」、MUST NOT 回落、MUST NOT 自动重试（同一次操作只发一次请求）。

「完全访问」项 SHALL 只在 `GET /health` 的 `capabilities.allow_danger_full_access` 与 `allow_auto_approval` 同时为 `true` 时可选；任一为 `false` 或缺失时该项 SHALL `disabled` 并给出 `title` 与行内说明指出缺哪个启动开关，点击 MUST NOT 发请求。`status === "ended"` 的会话（自动恢复中、恢复失败）或子代理子会话（`depth > 0`，只读查看）SHALL 禁用触发器；顶层已结束会话 `title` 写「会话已结束：无法切换权限（权限：<全名>）」，子代理子会话 `title` 写「子代理会话（只读查看）：无法切换权限（权限：<全名>）」，点击 MUST NOT 展开下拉或发请求。会话 `running` 时控件 SHALL 保持可用（切换在下一轮生效），MUST NOT 因此取消当前轮。

本控件及其下拉、风险确认浮窗 SHALL 只用语义 token（`surface` / `surface-raised` / `surface-hover` / `line` / `line-strong` / `fg` / `fg-secondary` / `fg-muted`）与既有 CSS 变量取色，与「语义 token 与字体基线」同一口径，MUST NOT 引入一次性色值或新增 CSS 变量；危险项与风险提示 SHALL 用既有语义色阶（red），MUST NOT 硬编码十六进制色值。

#### Scenario: 显示最后一条 `turn/start` 的模式

- **WHEN** 会话日志里先有一条 `turn/start` 带 `sandbox:"workspace-write"` / `approval:"ask"`，后有一条带 `sandbox:"read-only"` / `approval:"ask"`，而 `session/start` 写的是 `workspace-write` / `ask`
- **THEN** 控件文案是「只读」；下拉里「只读」项 `data-active="true"`，「工作区可写」与「完全访问」项 `data-active="false"`

#### Scenario: 没有 `turn/start` 时回落 `session/start`

- **WHEN** 会话只有 `session/start.payload` 的 `sandbox: "danger-full-access"` / `approval: "auto"`，没有任何 `turn/start`
- **THEN** 控件文案是「完全访问」，「完全访问」项 `data-active="true"`

#### Scenario: 两轴非标准组合显示两轴

- **WHEN** 最后一条带 `approval` 的 `turn/start` 是 `{sandbox:"read-only", approval:"auto"}`
- **THEN** 控件文案是「只读 · 自动」，下拉三项都是 `data-active="false"`

#### Scenario: 两样记录都没有时显示 `—`

- **WHEN** 会话日志里既没有 `session/start` 也没有 `turn/start`
- **THEN** 控件文案是 `—`，不猜任何一种模式，也不发请求

#### Scenario: 切到只读后下一轮生效

- **WHEN** 控件当前是「工作区可写」，用户在下拉里选「只读」，随后发送一条会写文件的消息
- **THEN** 网络里只有一次 `POST /api/sessions/{id}/permission`，请求体恰为 `{"sandbox":"read-only","approval":"ask"}`；控件先显示「待生效」（`permission-pending`）；出现一条 `seq` 大于响应 `cursor` 的 `turn/start` 后「待生效」消失、文案变成「只读」；该消息里的 `write` 被判为围栏拒绝

#### Scenario: 运行中可切换

- **WHEN** 会话 `status=running` 时用户选「只读」
- **THEN** 触发器可用且发出一次 `POST .../permission`；当前轮不取消、画布不重置；下一轮 `turn/start.sandbox` 是 `"read-only"`

#### Scenario: 已结束会话禁用

- **WHEN** 当前会话 `status=ended`（自动恢复中、恢复失败）或子代理子会话（`depth > 0`，只读查看）
- **THEN** 触发器 `disabled`、`title` 含「会话已结束」/「子代理会话（只读查看）」与权限全名；点击不展开下拉、不发任何请求

#### Scenario: 完全访问要勾选后才能确认

- **WHEN** 用户在「工作区可写」下选「完全访问」
- **THEN** 出现带复选「我已了解这些风险，并愿意继续」的确认浮窗，确认按钮 `disabled`，此时网络里没有 `POST .../permission`；勾选后确认按钮可用，点确认后请求体恰为 `{"sandbox":"danger-full-access","approval":"auto"}`

#### Scenario: 取消风险确认不发请求

- **WHEN** 风险确认浮窗打开后用户按 Esc（或点「取消」）
- **THEN** 浮窗关闭，网络里没有 `POST .../permission`，控件文案仍是「工作区可写」

#### Scenario: 未双开时完全访问禁用

- **WHEN** `GET /health` 的 `capabilities` 里 `allow_danger_full_access` 为 `true`、`allow_auto_approval` 为 `false`
- **THEN**「完全访问」项 `disabled`，`title` 与行内说明指出缺 `--allow-auto-approval`；点击不发请求，控件文案不变

#### Scenario: 失败保留原值不重试

- **WHEN** 控件在「工作区可写」时选「只读」，宿主返回 400 `PERMISSION_UNAVAILABLE`
- **THEN** 显示人话错误；控件文案仍是「工作区可写」；`permission-pending` 不存在；网络里只有一次 `POST .../permission`，没有 `POST /api/sessions`

#### Scenario: 窄容器只留图标

- **WHEN** 会话当前模式是「工作区可写」，composer 工具行（`.composer-tools`）容器宽度为 460px，随后变宽到 461px
- **THEN** 460px 时控件内没有可见文案节点、图标仍在、`aria-label` 与 `title` 都是「工作区可写」；461px 时文案重新出现

#### Scenario: 刷新后不回到创建值

- **WHEN** 切到「只读」并跑完一轮后刷新页面
- **THEN** 控件文案仍是「只读」（取自最后一条 `turn/start`），刷新过程中没有发出 permission 请求

#### Scenario: 切换不动会话与草稿

- **WHEN** 会话里有一段未发送的草稿，用户切换模式
- **THEN** 草稿文本不变、`session_id` 不变、`GET /api/sessions` 的条目数与分组归属不变、`localStorage["shell:workspaces:1"]` 的内容不变

#### Scenario: 只有三个候选

- **WHEN** 打开权限下拉
- **THEN** 恰有三项且顺序为「只读」「工作区可写」「完全访问」，没有第四项；`Settings.profiles` 为空时项数仍是 3

### Requirement: 取消、跨会话草稿与命令面板

Composer SHALL 在会话 `running` 时显示停止按钮，点击走 `POST /api/sessions/{id}/cancel`：`202 {cancelled: true}` 后显示取消中，`200 {cancelled: false}` 时恢复空闲姿态；MUST NOT 在会话 `ended` / 轨迹回放 / 审批或问答接管期间提供发送（`ended` 的自动恢复与只读查看见「已结束会话打开即自动恢复」）。草稿 SHALL 按会话保存在客户端 store，切换会话或审批/问答接管后恢复原文本与光标；发送成功后焦点留在 composer（清空但不 blur）。

输入以 `/` 开头且不是空白时 SHALL 打开命令面板，数据源为 `GET /api/commands?session_id=<id>`，只列宿主目录中的命令（名称 + 描述）。选中命令 SHALL 在 composer 插入 `/<name> ` 并保持焦点；按 Enter 时，若首 token 命中目录内命令，壳 SHALL 走 `POST /api/sessions/{id}/commands`（`name` + 剩余文本作 `arguments`），`202` 按排队消息处理、`200` 显示命令输出；若首 token 不在目录内，壳 MUST NOT 发送该行，SHALL 显示「未知命令」并保留草稿。普通文本 Enter 仍走 `POST /messages`；Shift+Enter 换行。

#### Scenario: 取消在跑的一轮

- **WHEN** 会话运行中点击停止
- **THEN** 发出 `POST /cancel`，返回 202 后显示「正在取消」，durable `turn/end` 到达后恢复空闲

#### Scenario: 草稿跨会话保留

- **WHEN** 在会话 A 输入草稿后切到 B 再切回 A
- **THEN** A 的草稿仍在，光标位置不重置

#### Scenario: 审批接管后恢复

- **WHEN** composer 有草稿时 `approval/request` 接管，随后批准
- **THEN** durable `approval/response` 到达后 composer 恢复原草稿与焦点

#### Scenario: 命令面板执行

- **WHEN** 输入 `/`，选中目录中的 `help` 并回车
- **THEN** 壳发出 `POST /api/sessions/{id}/commands`（`name: "help"`），不发出 `POST /messages`，并显示命令输出

#### Scenario: 未知斜杠不静默降级

- **WHEN** 输入 `/not-a-command` 并回车
- **THEN** 不发任何请求，显示「未知命令」，草稿仍在

#### Scenario: 空白与排队不丢草稿

- **WHEN** 输入只有空白按 Enter，或发送时收到 `409 SESSION_BUSY`
- **THEN** 空白不发；409 时显示「上一条还在跑」且草稿保留

### Requirement: 记忆注入徽标

壳 SHALL 在会话头显示「记忆」徽标，唯一数据源是 durable `memory/loaded`：**每个 scope 取最新一条**（`removed: true` 表示该 scope 已移除），与内核 `MemoryState` 的可见口径一致，MUST NOT 以「最近一次 `turn/start` 之后」过滤。索引模式（`payload.kind == "index"`）SHALL 从 `payload.content` 中的 `topics/<slug>.md` 链接去重计数 topic 并列出；非索引模式 SHALL 只显示记忆文件名，不显示 topic 数。无可见记录时徽标 MUST NOT 占 DOM；`payload.truncated == true` 时 SHALL 标注「已截断」。同一 scope 被压缩遮蔽后重发的新记录 SHALL 替换旧记录，不累加。壳 MUST NOT 读取当前磁盘记忆文件、MUST NOT 为徽标发起任何新增网络请求（含 `/artifacts` 与 `/projections`）。畸形 payload SHALL 降级为只显示 `scope`，MUST NOT 使画布崩溃。子代理只读查看与恢复失败回退历史（`/history/events`）的徽标结果 SHALL 与直播一致。

#### Scenario: 零注入隐藏

- **WHEN** 会话没有任何 `memory/loaded`
- **THEN** 会话头不出现记忆徽标

#### Scenario: 每 scope 取最新

- **WHEN** 同一 `scope="project"` 先后有两条 `memory/loaded`（第二条是压缩后重发）
- **THEN** 徽标只按第二条计数，不把两条的 topic 相加

#### Scenario: 移除 scope

- **WHEN** 最新 `memory/loaded` 对该 `scope` 带 `removed: true`
- **THEN** 徽标不再列出该 scope

#### Scenario: 多 scope

- **WHEN** 同一会话有 `scope="project"` 与 `scope="user"` 的 `memory/loaded`
- **THEN** 徽标同时列出两个 scope，topic 按各自最新 `content` 计数

#### Scenario: 非索引模式

- **WHEN** `memory/loaded` 没有 `kind="index"`
- **THEN** 徽标显示记忆文件名，不显示 topic 计数

#### Scenario: 坏 payload 不崩溃

- **WHEN** `content` 不是字符串或 `scope` 缺失
- **THEN** 徽标降级显示可用的 scope 或隐藏，画布其余部分正常渲染

## REMOVED Requirements

### Requirement: 已结束会话只读回放

**Reason**: 顶层已结束会话打开即自动 `POST /resume` 续聊（按 proposal 记录的推荐默认实施），不再有单独成态的「只读回放」；子代理子会话只读查看与恢复失败回退历史分别由「子代理呈现与父会话目录」「已结束会话打开即自动恢复」规定。

**Migration**: 顶层已结束会话点击即自动恢复（成功走活会话两段式，失败显示 `resume-error` 并回退 `/history/events?from=0` 历史）；子会话点击只读查看（只走 `/history/events?from=0`、不自动 `/resume`）；`readonly-badge` / `composer-ended` / `composer-resume` 移除。
