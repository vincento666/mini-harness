# Spec Delta

## ADDED Requirements

### Requirement: 流式正文与思考投影

壳 SHALL 只把 durable `assistant/chunk`（带 `seq`）作为流式增量来源，MUST NOT 渲染 ephemeral `model/delta` / `reasoning/delta` 或无 `id` 的 chunk 帧。`text-delta` / `reasoning-delta` SHALL 按 `(step_id, block_index)` 分别累积到正文缓冲与思考缓冲；`block-start` SHALL 为该 block 建立空缓冲，`block-end` SHALL 结束该 block 的流式态；`tool-call-delta` SHALL 只用于「规划中」相位判断，MUST NOT 生成工具卡。`model/response` 到达时，壳 SHALL 用其 `blocks` 的文本原子替换同一步的流式缓冲，并 MUST 保证同一段文字最终只出现一次（流式缓冲与定稿消息不得并存）。`model/response.interrupted === true` SHALL 把该条 assistant 消息标记为「被打断」并保留已定稿内容。`model/attempt` 的 `partial_blocks` SHALL 作为临时 interrupted 内容显示；同一 `step_id` 的下一次 `model/attempt` 或定稿到达时 SHALL 移除该临时内容。重连或刷新后，壳 SHALL 能仅凭 durable 回放重建相同正文与思考，MUST NOT 依赖 ephemeral 帧。

#### Scenario: 流式增量逐段出现

- **WHEN** 同一 `step_id` 依次收到 `block-start(kind=text)`、两条 `text-delta` 与 `block-end`
- **THEN** 画布正文在 `model/response` 前显示两段拼接文本，且不出现第二份副本

#### Scenario: 定稿替换而非追加

- **WHEN** 流式缓冲为「你好，世」后收到含「你好，世界」的 `model/response`
- **THEN** 画布只显示一条「你好，世界」，不出现「你好，世你好，世界」

#### Scenario: 重连补过程

- **WHEN** 直播在收到若干 `assistant/chunk` 后断开并按游标重连
- **THEN** 重连回放的 chunk 让正文恢复到断线前的文本，刷新后仍相同

#### Scenario: 取消保留已流出内容

- **WHEN** 一轮已流出部分正文后 `POST /cancel` 成功，日志写入 `model/response(interrupted: true)`
- **THEN** 画布保留该部分正文并显示「被打断」，不清空该轮

#### Scenario: attempt 的部分内容

- **WHEN** 某步写入 `model/attempt(status="error", partial_blocks=[...])` 后重试
- **THEN** 重试前显示带 interrupted 标记的部分内容，下一次尝试到达时不与最终回答重复

### Requirement: 过程状态行与轮完成折叠

壳 SHALL 在「已见 `model/request` 且该步尚无任何 `assistant/chunk` / `tool/call`」时显示一行等首 token 状态行；首个 chunk 或 `tool/call` 到达后 SHALL 立即移除，MUST NOT 与思考行/正文并存。等首 token 超过 10s SHALL 追加「仍在等待模型响应」，超过 30s SHALL 提示检查端点与连接。连续 `model/retry` SHALL 折叠为一行状态行，显示「正在重试（第 n 次）」与已等待时长；后续尝试成功后 SHALL 保留静态「已重试」，MUST NOT 残留多个重试行。S1 MUST NOT 显示重试倒计时（`model/retry` 无 delay 字段）。

`turn/end` 到达后，壳 SHALL 把该轮过程区（思考行、工具卡、状态行）折叠为一行摘要：`已完成 · 用时 {s}s · {steps} 步 · {tool_calls} 次工具调用`；运行中的轮 SHALL 显示 `进行中 · {s}s…`；回答正文 MUST NOT 折叠。摘要右侧 SHALL 按该轮 `tool/call` 聚合人话统计（已编辑 N 个文件 / 已读取 N 个文件 / 已执行 N 条命令，零项省略；编辑按路径去重）。用户手动展开过的轮 SHALL 保持展开，且不再被后续自动折叠；展开状态只存客户端，不写日志。折叠/展开 MUST NOT 改变事件时间线或来源 `seq`。

#### Scenario: 首 chunk 退场

- **WHEN** 收到 `model/request` 后 5 秒内收到第一条 `reasoning-delta`
- **THEN** 等首 token 状态行出现后由思考行接管并消失，两者不同时显示

#### Scenario: 重试折叠为一行

- **WHEN** 同一步连续收到两条 `model/retry` 后成功
- **THEN** 画布只有一行重试状态，成功后变为静态「已重试」

#### Scenario: 轮结束折叠过程不折叠回答

- **WHEN** 一轮含 3 步、5 次工具调用并收到 `turn/end`
- **THEN** 思考行与工具卡收起为一行摘要，回答正文仍完整可见；摘要数字取 `steps` / `tool_calls`

#### Scenario: 手动展开不再自动折叠

- **WHEN** 用户在轮结束后展开该轮过程，随后新轮结束
- **THEN** 已手动展开的轮保持展开，新轮按默认折叠

#### Scenario: 过程统计去重

- **WHEN** 同一轮对同一路径调用两次 `write`
- **THEN** 摘要显示「已编辑 1 个文件」，读取与命令按调用次数计

### Requirement: 滚动跟随与回到最新

壳 SHALL 在用户位于画布底部时跟随新的流式增量、工具行与轮摘要；用户向上滚动离开底部后 MUST NOT 抢滚动条，暂停跟随。暂停且有屏外新内容时 SHALL 在右下显示「↓ 回到最新」与未读计数；点击 SHALL 平滑回到底部并恢复跟随。流式结束 MUST NOT 强制拉回。未读计数以「暂停后新增的可见行」计，回底后清零。

#### Scenario: 上滚不被抢

- **WHEN** 用户向上滚动后新的 `text-delta` 到达
- **THEN** 视口保持不动，出现「↓ 回到最新」与未读计数

#### Scenario: 回底恢复跟随

- **WHEN** 用户点击「↓ 回到最新」
- **THEN** 画布平滑滚到底部，未读计数清零，后续增量继续跟随

### Requirement: 取消、跨会话草稿与命令面板

Composer SHALL 在会话 `running` 时显示停止按钮，点击走 `POST /api/sessions/{id}/cancel`：`202 {cancelled: true}` 后显示取消中，`200 {cancelled: false}` 时恢复空闲姿态；MUST NOT 在会话 `ended` / 只读回放 / 审批或问答接管期间提供发送。草稿 SHALL 按会话保存在客户端 store，切换会话或审批/问答接管后恢复原文本与光标；发送成功后焦点留在 composer（清空但不 blur）。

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

### Requirement: 工具卡片与详情

壳 SHALL 从 `tool/call` + `tool/result` + `tool/cancelled` 投影工具卡，生命周期四态（运行中 / 成功 / 失败 / 取消）只来自这三类 durable 事件。卡片 SHALL 使用统一纯模型并归入渲染意图：`bash` → terminal、`read` → read、`write` / `edit` → diff、`memory`/`grep`/`glob` → search、未注册工具名 → generic。折叠行 SHALL 给图标、工具名与人话摘要：成功 `bash` = 「命令已执行 {首行}」、`read` = 「已读取 {路径}」、`write`/`edit` = 「已编辑 N 个文件」；失败 = 「命令执行失败」/「编辑失败 N 个文件」，失败卡与成功卡同高同密度。展开 SHALL 显示 `tool/call.arguments` 全文与 `tool/result.content` 全文；`tool/result.outcome !== "OK"` SHALL 显示失败色，`tool/cancelled` SHALL 显示取消戳。工具名 MUST NOT 从卡片中消失（详情与来源仍可指认）。

每张卡 SHALL 有一个独立的「详情」按钮，点击在右栏打开工具详情，含四个 tab：Summary（人话摘要）、Payload（`tool/call.arguments`）、Result（`tool/result.outcome` + `content` + meta）、Timing（该 `step_id` 的 `step/start.ts` → `step/end.ts` 时长；未结束显示「进行中」）。S1 MUST NOT 显示 Schema tab（无工具描述协议来源）。右栏由独立按钮打开，点击摘要/chevron 只做行内展开。

#### Scenario: 每种工具都有渲染样例

- **WHEN** 依次回放 `bash`、`read`、`write`、`edit`、`grep`、`memory`、`goal`、`todo`、`ask_user`、`subagent`、未注册工具的 `tool/call` + `tool/result`
- **THEN** 每种至少渲染一张卡，未注册工具落通用卡，均不崩溃

#### Scenario: 失败同等可见

- **WHEN** `tool/result.outcome` 为非 `OK`（如 `PATH_NOT_FOUND`）
- **THEN** 卡片显示失败文案与失败色，高度与成功卡一致，结果全文可展开

#### Scenario: 取消戳

- **WHEN** 同一 `tool_call_id` 先有 `tool/call` 后有 `tool/cancelled`
- **THEN** 卡片显示取消态，不显示为成功

#### Scenario: 详情四 tab

- **WHEN** 点击某工具卡的「详情」按钮
- **THEN** 右栏显示 Summary / Payload / Result / Timing 四个 tab，且没有可编辑控件

### Requirement: 审批与问答接管 composer

`approval/request` 到达时，壳 SHALL 用审批条原位替换 composer 输入区（不新增画布占位卡）：显示被审工具名、命令或路径参数、理由标题与一次性 [批准] / [拒绝]；画布内对应工具卡 SHALL 只盖状态戳。点批准/拒绝 SHALL 走 `POST /api/sessions/{id}/approvals/{tool_call_id}`（`decision: "approve" | "deny"`）；durable `approval/response` 到达后 SHALL 恢复 composer 与原草稿、焦点。提交返回 `404`（其它客户端已裁决）时 MUST NOT 弹错误横幅，SHALL 让接管条优雅退场并以 durable 应答为准。审批期间 MUST NOT 允许发送普通消息。

审批条 SHALL 按 `health.capabilities.approval_timeout_seconds` 显示剩余时间：正整数倒计时，`0` 时正计时并显示「无限等待」与取消入口（`POST /cancel`）。倒计时归零 MUST NOT 视为批准；壳 SHALL 等待 durable `approval/response(UNAVAILABLE)` 并把工具卡标为「审批已超时，工具被拒」，同时显示「可再次发消息让模型重试」的文字引导（宿主无重发审批 API，S1 MUST NOT 提供假按钮）。`question/asked` 到达时 SHALL 用同款接管条显示问题与选项（或自由输入），提交走 `POST /api/sessions/{id}/questions/{question_id}`；`question/answered` 到达后答案 SHALL 以人类消息/结果定稿呈现。审批与问答的接管条一次只显示一个待决，按 `seq` 串行；前一个定稿后才显示下一个。

#### Scenario: 批准后恢复 composer

- **WHEN** 审批条显示时点击批准
- **THEN** 发出 `POST /approvals/{tool_call_id}`，`approval/response(APPROVED)` 到达后 composer 恢复先前草稿与焦点

#### Scenario: 拒绝不终止会话

- **WHEN** 点击拒绝
- **THEN** 工具卡标为被拒（`tool/result` 为 `DENIED_BY_APPROVAL`），该轮按宿主围栏以 `FENCE_DENIED` 收尾，会话仍可继续发消息

#### Scenario: 超时不是自动批准

- **WHEN** `approval_timeout_seconds` 为 5 且无人应答
- **THEN** 倒计时结束后不显示「已批准」；`approval/response(UNAVAILABLE)` 到达后工具卡显示「审批已超时，工具被拒」

#### Scenario: 无限等待有出口

- **WHEN** `approval_timeout_seconds` 为 0
- **THEN** 审批条显示正计时与「无限等待」，提供取消入口，不显示倒计时归零

#### Scenario: 竞态优雅退场

- **WHEN** 两个客户端同时批准同一 `tool_call_id`，本端提交收到 404
- **THEN** 接管条退场，不弹错误横幅，结果以 durable `approval/response` 为准

#### Scenario: 问答提交

- **WHEN** 收到 `question/asked` 并提交非空答案
- **THEN** 发出 `POST /questions/{question_id}`，`question/answered` 到达后答案只出现一次

### Requirement: 子代理呈现与父会话目录

`subagent` 工具调用 SHALL 渲染为专用工具卡：折叠行显示任务摘要（`tool/call.arguments.task` 首行）、耗时与状态；展开显示 `tool/result.content`（子会话最终文本）或失败原因。子代理会话 MUST NOT 出现在左栏（S0 已定），父会话头 SHALL 提供「子代理」目录：数据来自 `GET /api/sessions` 中 `parent_session_id` 等于当前会话 id 的条目，显示标题与状态，点击 SHALL 打开该子会话的只读回放（`/history/events`）。运行中的子会话不在 `/sessions` 中（宿主收尾才登记），目录 MUST NOT 伪造运行中条目；S1 MUST NOT 提供父画布内嵌实时流，也 MUST NOT 从工具事件推断子会话 id。

#### Scenario: 子代理卡显示最终文本

- **WHEN** 回放一次成功的 `subagent` 调用
- **THEN** 卡片折叠行显示任务首行，展开显示 `tool/result.content` 的最终文本

#### Scenario: 目录列出收尾后的子会话

- **WHEN** 当前父会话有两个已收尾子会话
- **THEN** 会话头目录显示两条，点击进入只读回放，且左栏仍不列它们

#### Scenario: 运行中子会话不伪造

- **WHEN** 子会话正在运行、尚未登记
- **THEN** 目录不显示它，也不出现「加载中」假行

## MODIFIED Requirements

### Requirement: 活会话发送与排队

Composer SHALL 在输入为空时拒绝发送（MUST NOT 发 `POST /api/sessions/{id}/messages` 或 `/commands`）。非空普通发送 SHALL 走 `POST /api/sessions/{id}/messages`：`202` 且无 `queued` 时立即显示乐观用户气泡；`202` 且 `queued: true` 时 SHALL 显示「已排队」并保留草稿可见性；`409 SESSION_BUSY` 时 SHALL 显示「上一条还在跑」并保留草稿，MUST NOT 清空输入。durable `user/message` 到达后 SHALL 按 `seq` 收口，乐观气泡不得最终重复。Enter SHALL 发送、Shift+Enter SHALL 换行、Cmd/Ctrl+Enter SHALL 与 Enter 等价。草稿 SHALL 按会话保留并在切换会话、审批/问答接管后恢复。会话 `ended` 或只读回放时 Composer SHALL 禁用并说明原因；审批/问答接管期间 SHALL 复用禁用姿态并把原因写进 placeholder，MUST NOT 用弹窗报错。会话 `running` 时 SHALL 显示停止按钮（语义见「取消、跨会话草稿与命令面板」）。

#### Scenario: 空白不发

- **WHEN** 输入只有空白并按下 Enter
- **THEN** 不发请求，输入保持原样

#### Scenario: 排队不丢草稿

- **WHEN** 一轮正在跑时发送第二条消息且服务端返回 `202, queued: true`
- **THEN** 显示「已排队」，随后 durable `user/message` 到达时该消息只出现一次

#### Scenario: 队列满保留草稿

- **WHEN** 服务端返回 `409 SESSION_BUSY`
- **THEN** 显示「上一条还在跑」，输入内容仍在 Composer 中

#### Scenario: 不可发送用 placeholder

- **WHEN** 当前没有选中会话
- **THEN** 输入区禁用，placeholder 写「先新建或选择一个会话」，不弹窗
