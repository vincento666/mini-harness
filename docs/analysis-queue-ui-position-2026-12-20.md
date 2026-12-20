# 运行中排队消息的 UI 位置与操作调研（2026-12-20）

> 范围：用户在一轮正在运行时再次发消息，产品把它放在哪、卡片长什么样、有哪些操作（steer／立即发送／编辑／删除）、状态怎么变。
> 只读调研，未改任何代码。证据分三级：**一手源码** > **官方文档** > **未验证**。第三方博客只用于找线索，不作为结论依据。

## 0. 结论先行

1. **DSH 的答案是「composer 上方的末端输入坞（QueueDock）」，不是会话区。** 排队行只出现在输入坞里；会话流里只出现**已经 steer 成功的待定气泡**，且位于流尾部、运行状态行之后，不是顶部。见 `QueueDock.tsx:191-414`、`ConversationContent.tsx:195-202`、`ChatFlow.tsx:94-99`。
2. **DSH 的卡片操作是「编辑／删除／插话发送（steer）」三个图标按钮，没有独立的「立即发送」。** 排队消息在轮结束时自动按 FIFO 投递；运行中的“立即送进当前轮”就是 steer。见 `QueueDock.tsx:293-341`、`commands.ts:510-540`。
3. **键盘分流是 DSH 的核心语义**：忙时普通 Enter = 排队（默认），Cmd/Ctrl+Enter = steer；偏好可反转；空草稿 + Cmd/Ctrl+Enter = 把整条队列按 FIFO 全部 steer；发送按钮跟随普通 Enter 的模式并改文案（排队发送／插话发送）。见 `submission-policy.ts:30-39`、`view-binding.ts:145-163`、`InputBar.tsx:362-401`、`locales.ts:25,32-33`。
4. **主流产品没有统一答案**：Claude Code 把排队项画在会话流里（灰色），靠 `Up` 取回编辑、`Ctrl+Enter` 立即发送；Codex 把待定预览放在 composer 上方，Enter=steer、Tab=queue；Gemini 在 composer 上方放只读小列表，Tab 排队、`↑` 全部取回；OpenCode 在 composer 上方放 queued dock，Enter=steer、`Ctrl+X Enter`=queue；Cursor 把排队项放在“当前任务下方”并支持拖拽排序。
5. **mini-harness 当前不在输入坞**：`queued` 乐观气泡渲染在会话滚动区尾部（`SessionCanvas.tsx:380-396`），没有编辑/删除/steer，队列深度固定 1，且 host 没有队列变更/快照接口（`host.py:69,381-386,820-834`）。PRD 早已把 QueueDock 画在 composer 上方（`prd-web-shell.md:214,552`），实现与规格有偏差。
6. **推荐**：新增 composer 上方的 QueueDock，移除会话区里的排队气泡；按钮先落「编辑／删除／插话发送」，把「发送」并入 steer（或由人裁决为“中断当前轮再发”）；协议先补队列项 id 与 `edit/remove/steer` 三个动词，再谈 UI 全量操作。详见 §5、§6。

---

## 1. DSH（DeepSeek Harness）

### 1.1 版本与证据

- 一手源码：GitHub `deepseek-ai/deepseek-harness`，commit `9e7a095`（2026-12-17，默认分支 `master`）。
- npm 包 `@deepseek-ai/dsh-client-ui-conversation@0.0.1-rc.1`（2026-08-10 发布）也解包核对过；master 比 rc 新，多了**本地发送回显**（“发送中…”）、附件缩略图、编辑失败回灌草稿。本文以 master 为准，rc 差异单独标注。
- 组件根：`packages/client/ui-conversation/src/client/queue/QueueDock.tsx`（444 行，以下简称 `QueueDock.tsx`）。

### 1.2 放在哪、长什么样

- **注册位置**：`conversation.input.dock` 列表 slot，`id: 'queue'`、`order: 20`，是 dock 的最后一项；Todo 是 `order: 0`，Goal 是 `order: 10`。见 `QueueDock.tsx:417-442`、`skeleton/TodoPanel.tsx:116-118`、`packages/client/ui-goal/src/client/index.ts:97-101`。
- **渲染顺序**：composer 栈内依次是 Hero（可选）、`renderSlot('conversation.input.dock')`、`inputBar`。即 queue dock **紧贴 composer 上方**。见 `skeleton/ConversationContent.tsx:195-202`。
- **粘性**：整个 composer 链包在 `composerSeat` 里，`position: sticky; bottom: 0; margin-top: auto`，所以 dock 和输入卡一起吸底，不随会话流滚动。见 `ConversationContent.tsx:214-218`、`ConversationRoot.module.css:659-666`。
- **几何**（`QueueDock.module.css`）：
  - 外框宽度 = 输入卡宽 − 两侧 dock inset；`margin: 0 auto calc(0px - stack-gap - 3px)`，**负底距把卡片掖到输入卡下面 3px**，读作同一块面。见 `QueueDock.module.css:4-26`。
  - 面板：`border-radius: 12px 12px 0 0`（下方无圆角、`border-bottom: none`），背景 `--dsw-specific-menu` + 背景模糊。见 `:28-59`。
  - 多行时标题栏 36px：队列图标 + `{n} 条排队消息` + 展开/收起 chevron；展开列表 `max-height: 180px` 可滚。见 `QueueDock.tsx:194-212`、`QueueDock.module.css:61-119`。
  - 行高 `min-height: 36px`，左右 padding `4px 5px 4px 12px`；相邻行用 inset 1px 分隔线。见 `QueueDock.module.css:121-135`。
  - 操作按钮 28×28 圆形，间距 8px，hover 才出底色，disabled 透明度 0.45。见 `QueueDock.module.css:205-247`。
- **单行 vs 多行**：队列为空直接 `return null`；只有 1 行时不渲染标题栏、行首带队列图标；≥2 行默认收起为「n 条排队消息」，有编辑/操作进行中时强制展开，队列清空后下次重新出现恢复默认收起。见 `QueueDock.tsx:143-153,185-213`。
- **行内容**：纯文本预览单行省略；有附件时先缩略图/文件卡再文本；编辑态换成 `InlineEditor`（保留换行）。见 `QueueDock.tsx:224-261`。

### 1.3 操作与状态机

按钮（普通会话、队列可变时）见 `QueueDock.tsx:263-344`：

| 按钮 | 图标 | 启用条件 | 行为 |
|---|---|---|---|
| 编辑 | 铅笔 | 队列可变、非 busy、该行内容 **全是文本** | 进入行内编辑；`Enter` 保存、`Esc` 取消；空文本不可保存。保存走 `updateQueue(id, {kind:'edit', content})`。非文本行禁用并 `title` 提示“包含非文本内容，暂不支持编辑”。 |
| 删除 | 垃圾桶 | 队列可变、非 busy | `updateQueue(id, {kind:'remove'})`；失败 toast「删除失败：这条消息可能已经开始发送。」 |
| 插话发送（steer） | 纸飞机 | 队列可变、非 busy、**running === true** | `updateQueue(id, {kind:'steer'})`；非运行中禁用并提示「仅运行中可插话发送」。 |

> **没有单独的「立即发送」按钮。** 排队消息的“正常发送”就是等轮结束自动投递；运行中的“现在送进去”只有 steer 这一条路径。

**状态变化**：

1. 提交后先出现**本地回显**：dsh master 会把本地待发送项投影进 QueueDock，显示「发送中…」，编辑/删除/插话按钮全部禁用；折叠时标题栏也保留“发送中…”。见 `QueueDock.tsx:348-409`、`README.zh.md:163`。
2. Host 队列行到达后替换回显，按钮按“是否纯文本 / 是否 running”启用；仅收到 prompt 确认不会启用操作。见 `README.zh.md:163`。
3. 编辑保存成功、删除成功、steer 成功都会让该行离开队列；如果行在保存前被 agent 取走/被 steer/被另一个 Client 删除，**改过的文本会追加到 composer 草稿**，不丢；composer 拒绝接收才报编辑失败。见 `QueueDock.tsx:143-153,173-181`。
4. steer 成功后：队列行消失，Agent 侧 `inbox.remove` + `agent.steer(message)`；客户端把它投影为**会话流尾部的用户样式待定气泡**（`pendingSteering`），在运行状态行之后；durable `user/message` 落盘后无缝交接成普通用户气泡（复制操作、时间恢复，不显示 fork）。见 `commands.ts:537-540`、`packages/client/ui-chat/src/client/chat/ChatView.tsx:187-190,202-216`、`ChatFlow.tsx:64-99`、`MessageItem.tsx:268-298`。
5. steer 是**尽力而为**：如果当前 next-step 窗口在接纳前关闭，消息会被接纳为下一条唤醒 Queue 轮，不显示失败；如果行已被 agent 认领，`queue-item-not-found` 静默收敛；真正的传输错误才提示。见 `input/hub.ts:376-399`、`QueueDock.tsx:324-341`、`locales.ts:393-407`。

**Host 侧约束**（`packages/api/session-controller/src/commands.ts:473-545`）：

- `edit` 只接受 text block 且必须含非空白文本，否则 `session/attachment-invalid` / `gateway/bad-request`；
- 行不在 `next-turn`/`next-step` 中 → `session/queue-item-not-found`；
- `steer` 仅当目标在 `next-turn` 且 agent `running`，否则 `session/steer-unavailable`；
- `remove` 会顺手 retire 该 prompt 的文件上传；
- `steer` 先 `inbox.remove` 再 `agent.steer`。

### 1.4 键盘与边界

- 忙时普通 Enter 的默认投递方式是 **Queue**（`DEFAULT_BUSY_ENTER_BEHAVIOR = 'queue'`），Cmd/Ctrl+Enter 走相反模式（默认 Steer）；偏好保存在 Host-backed settings 的 `busyEnter`。见 `submission-settings.ts:9-28`、`submission-policy.ts:30-39`。
- 空草稿 + Cmd/Ctrl+Enter：`canSteerQueue` 为真时调用 `steerQueue()`，把**仍在排队的全部消息按 FIFO 逐条 steer**；占位符提示「Cmd/Ctrl+Enter 插话发送全部排队消息」。见 `view-binding.ts:145-163`、`InputBar.tsx:422-429`、`input/hub.ts:388-399`。
- 运行中且草稿非空时，主按钮仍是 Send，文案按普通 Enter 解析结果变成「排队发送」或「插话发送」；草稿为空或输入被阻塞时才显示 Stop。见 `InputBar.tsx:362-401`、`locales.ts:32-33`。
- Shift+Enter 换行；行内编辑 `Escape` 取消、`Enter` 保存；IME composing 时 Enter 不提交。见 `QueueDock.tsx:226-232`、`input/editor/keymap.ts:45-48`。
- 已寻址 subagent：队列行只读（其继续执行传输不提供 Queue 变更）；`queueMutable` 由 `subagent === null || address.mode === 'continuable'` 决定。见 `QueueDock.tsx:133`、`README.zh.md:163`。

---

## 2. 主流 harness

### 2.1 Claude Code（Anthropic）

- **版本/日期**：npm `@anthropic-ai/claude-code` 最新 `2.1.353`（2026-12-20 查询）；官方文档同日抓取。`Ctrl+Enter` 立即发送要求 v2.1.275+；VS Code 的队列逐条 Remove/Edit/Send now 是 v2.1.334 起。
- **位置**：**会话流里**。“queues the message instead of interrupting the turn, and lists the queued entries in the conversation”；排队项和已发送但未开始响应的消息都显示为灰色。终端没有 composer 上方的队列卡。见 [interactive-mode.md](https://code.claude.com/docs/en/interactive-mode.md) 行 376-380。
- **操作**：
  - `Ctrl+Enter` 或 `Ctrl+X Ctrl+S` = **Send queued messages now**（把队列和当前草稿一起立刻发送），v2.1.275+；见同文行 44、389-396。
  - `Up`（输入框第一行、且队列非空）= **take back**：把排队消息全部取回输入框，一行一条，置于现有草稿之前；编辑后再 Enter 重新入队，或清空输入框丢弃。见行 415-421。
  - `Esc` = 中断当前轮；队列保留并**立刻发送**。见行 44、398。
  - Web 版：排队项上有 ✕，点击把文本退回消息框。见 [claude-code-on-the-web.md](https://code.claude.com/docs/en/claude-code-on-the-web.md) 行 379-381。
  - VS Code（新 UI）：每条排队消息有 **Remove / Edit / Send now** 三个操作。见 CHANGELOG `2.1.334` 条目（第 1640 行）。
- **steer 语义**：给模型的消息在**工具调用结束时、同一轮内**送达；命令和 `!` shell 命令要等轮结束按序执行。见行 382-387、[how-claude-code-works.md](https://code.claude.com/docs/en/how-claude-code-works.md) 行 216-217。
- **键盘/边界**：Enter 入队、Ctrl+Enter 立即发、Up 取回、Esc 中断；终端不保证 `Ctrl+Enter`（会退化成 Enter），官方建议 `Ctrl+X Ctrl+S`。

### 2.2 Codex CLI（OpenAI）

- **版本/日期**：npm `@openai/codex` 最新 `0.179.0`；源码 GitHub `openai/codex` commit `c5f1086`（2026-12-20）。
- **位置**：**composer 上方**的 `PendingInputPreview`（`bottom_pane/mod.rs:365` 注释 “Preview of pending steers and queued drafts shown above the composer”）。分三段渲染：待定 steer → 被拒后改在轮末重投的 steer → 普通 queued follow-up。见 `bottom_pane/pending_input_preview.rs:16-34,102-183`。
- **操作**：
  - Enter = **steer**（提交进当前运行）；Tab = **queue**（当前有任务运行时）；无任务时 Tab 等同 Enter 提交，避免丢输入。见 `bottom_pane/chat_composer.rs:175-176`。
  - `Shift+Left`（或 `Alt+Up`）= **编辑最后一条排队消息**（拉回 composer），只有“最后一条”可编辑。见 `pending_input_preview.rs:175-183`、`keymap.rs:2131`。
  - `Esc` = 中断并**立即发送待定 steer**；预览头写明 “(press Esc to interrupt and send immediately)”。见 `pending_input_preview.rs:102-111`。
  - **没有逐条删除按钮**；删除只能把最后一条拉回后清空。预览每段最多 3 行，超出省略。
- **steer 语义**：待定 steer 在“下一个 tool/result 边界”提交；被拒的 steer 改在轮末重投。见文件头注释 `pending_input_preview.rs:16-24`。
- **证据说明**：官方文档表格没有稳定抓到，以上以一手源码为准；第三方博客的 Enter=steer/Tab=queue 说法与源码一致。

### 2.3 Cursor

- **版本/日期**：官方文档 2026-12-20 抓取；Agents Window 最新发布 `3.31`（2026-11-20）。官方文档不标版本号，按抓取日期记录。
- **位置**：**会话流里、当前任务下方**。“Messages appear in order below the active task”，不是 composer 上方的独立 dock。见 [Agent Overview](https://cursor.com/docs/agent/overview) 的 Queued messages 段。
- **操作**：
  - Enter = 入队；Cmd/Ctrl+Enter = **立即发送**，绕过队列，把消息追加到最近一条用户消息后立刻处理。见同页 Keyboard shortcuts / Immediate messaging。
  - **拖拽排序**排队项。见同页 Using the queue。
  - Steer：`Send now` 或**连按两次 Enter**，在 agent 的下一个工具调用处送达；Tab 改为轮末排队。该能力先在 cursor.com/agents，Agents Window 滚动推出；CLI 里运行中 Enter 在安全边界 steer，再按一次 Enter 中断。见同页 Steer a running agent。
  - 逐条编辑/删除：**未验证**。官方文档只写了拖拽排序与快捷键，没有逐条编辑/删除的官方说明；release notes 提到 “queued messages tray” 有键盘焦点，但未给操作清单。
- **steer 语义**：不切断当前动作，在下一个 tool call 边界注入；`Cmd+Enter` 的“立即发送”是另一条路径（追加到最近用户消息、马上处理）。

### 2.4 Gemini CLI（Google）

- **版本/日期**：GitHub `google-gemini/gemini-cli` commit `84cf74b`（2026-12-18），源码内版本 `0.76.0-nightly.20261215`；npm 稳定版 `0.74.1`。
- **位置**：**composer 上方**的只读小列表 `QueuedMessageDisplay`，在 `StatusRow`/`InputPrompt` 之前。标题是 `Queued (press ↑ to edit):`，最多显示 3 条，第 4 条起显示 `... (+N more)`。见 `packages/cli/src/ui/components/QueuedMessageDisplay.tsx:9-48`、`Composer.tsx:107-111,146`。
- **操作**：
  - `Tab` = 排队（仅 streaming 中、无补全交互、非空纯文本；slash/shell 命令不能排队，会提示）。见官方键位文档 `input.queueMessage → Tab`，源码 `InputPrompt.tsx:748-780`。
  - `↑`（输入框为空时）= 把**全部**排队消息弹出到输入框并清空队列，供整体编辑。见 `InputPrompt.tsx:517-532`。
  - 没有 steer、没有逐条删除按钮；Ctrl+C 取消当前请求。
- **状态变化**：streaming 变 Idle 时，把队列用两个换行拼成**一条**消息一次提交，然后清空。见 `hooks/useMessageQueue.ts:71-95`。
- **steer 语义**：无 mid-turn steer；排队即“等当前任务结束”。

### 2.5 OpenCode（sst）

- **版本/日期**：GitHub `sst/opencode` commit `2e93272`（2026-12-20），TUI 包 `2.6.4`；npm CLI `opencode-ai` 最新 `1.19.6`。
- **位置**：**composer 正上方**的 `QueuedPromptDock`（`N queued · 下一条预览`），点击打开 “Queued prompts” 选择框；不在会话流顶部。见 `packages/tui/src/routes/session/index.tsx:1937-1941,2936-2966`。
- **操作**：
  - 运行中 Enter = **steer 当前会话**；`Ctrl+X` 然后 Enter = **queue**。见官方 [TUI 文档](https://opencode.ai/v2/docs/cli/tui) 与键位 `prompt.queue = <leader>return`（`packages/tui/src/config/keybind.ts:201-202`）。
  - 队列 dock 点击打开列表：Enter = steer 选中项；`Ctrl+D` = 删除；`Ctrl+U` = 取回 composer（undo）。见 `index.tsx:897-940`、`config/keybind.ts:135-137`。
  - 待定 steer 在会话流里是一条带左边框的消息行；点击弹出 `Pending steer` 菜单：`Move to queue` / `Delete`。见 `index.tsx:2825-2865`。
- **steer 语义**：把队列项转为 `delivery: "steer"` 提交给运行中的 session；`Move to queue` 改回 `delivery: "queue"`。
- **状态**：queued 项仍在会话流里以消息行显示（左侧竖线），同时 dock 汇总；删除走 `inbox.cancel`。

---

## 3. mini-harness 现状（仓库 `dd45448`）

### 3.1 已排队卡片渲染在哪

- 在 **`SessionCanvas` 的会话滚动内容末尾**，不在 composer 输入坞：

```
SessionCanvas.tsx:355  {tab === "conversation" ? canvasRows : null}
SessionCanvas.tsx:363  ... <GoalBanner/>
SessionCanvas.tsx:365  ... commandResults
SessionCanvas.tsx:380  {tab === "conversation" ? pending.map(...) : null}
```

- 每一行 `data-testid="pending-message"`、`data-queued={message.queued}`，`queued` 时追加 `<span data-testid="pending-queued">已排队</span>`。见 [SessionCanvas.tsx](file:///workspace/mini-harness-j4dyvzv1/shell/src/components/SessionCanvas.tsx#L380-L396)。
- 因为它在滚动区尾部：会话内容短或新会话时，它会出现在画布顶部附近，看起来像“会话区最上方”；但它并不是固定在顶部的卡片，也不在 composer 上方。**代码里没有“置顶”逻辑**。
- `App` 的实际竖向顺序是：滚动区（含 `SessionCanvas` 与 pending）→ `TodoDock` → `Composer`。见 [App.tsx](file:///workspace/mini-harness-j4dyvzv1/shell/src/App.tsx#L130-L167)。

### 3.2 当前有哪些按钮

- **没有** steer / 发送 / 编辑 / 删除，也没有展开/折叠、计数、队列图标。
- 唯一交互是文本本身；`MessageActions` 只出现在 durable 消息行，不在 pending 行。见 `SessionCanvas.tsx:191-196` vs `:380-396`。

### 3.3 队列深度与发送路径

- 深度固定 **1**：`QUEUE_DEPTH = 1`（[host.py](file:///workspace/mini-harness-j4dyvzv1/src/mini_harness/session/host.py#L69)）。运行中再发第二条 → `Failure("SESSION_BUSY", "会话的待跑队列已满")`，host 映射 429（`cli/host.py:676-678`）。
- 发送：Composer 的 Enter / 发送按钮 → `sendMessage()` → `POST /sessions/{id}/messages`；`queued: true` 时返回 `"queued"`，草稿清空。见 [Composer.tsx](file:///workspace/mini-harness-j4dyvzv1/shell/src/components/Composer.tsx#L232-L249)、[app.ts](file:///workspace/mini-harness-j4dyvzv1/shell/src/stores/app.ts#L685-L725)。
- 乐观气泡：`PendingMessage {id, content, queued, baselineSeq}`；同内容且 `seq > baselineSeq` 的 durable `user/message` 到达即收口。见 [pending.ts](file:///workspace/mini-harness-j4dyvzv1/shell/src/core/pending.ts#L3-L30)、[app.ts](file:///workspace/mini-harness-j4dyvzv1/shell/src/stores/app.ts#L1017-L1029)。
- Host 侧：运行中 `handle.queue.append(content)`；轮结束时 `popleft()` 起下一轮；轮失败或进程 shutdown 时 `queue.clear()`。见 [host.py](file:///workspace/mini-harness-j4dyvzv1/src/mini_harness/session/host.py#L820-L834)、[:924-935](file:///workspace/mini-harness-j4dyvzv1/src/mini_harness/session/host.py#L924-L935)。
- **没有队列快照/变更路由**：只有 `/messages`、`/model`、`/permission`、`/commands`、`/cancel`、`/resume` 等；没有 `DELETE/PATCH /messages/{queue_id}`。见 [host.py](file:///workspace/mini-harness-j4dyvzv1/src/mini_harness/cli/host.py#L375-L402)。
- 运行中 UI 的发送按钮会**整个换成 Stop**，所以鼠标用户没有“入队”按钮；只有 Enter 还能触发 `sendMessage`（textarea 只对 `readonly/replay` 禁用）。见 [Composer.tsx](file:///workspace/mini-harness-j4dyvzv1/shell/src/components/Composer.tsx#L484-L511)、[:688-709](file:///workspace/mini-harness-j4dyvzv1/shell/src/components/Composer.tsx#L688-L709)。

### 3.4 与 PRD 的偏差

PRD 已经写明输入坞是“composer 上方常驻条：Todo → QueueDock”，队列行可编辑/删除/严格转向，v1 只读并记 OQ11（[prd-web-shell.md](file:///workspace/mini-harness-j4dyvzv1/docs/prd-web-shell.md#L214)、[:552](file:///workspace/mini-harness-j4dyvzv1/docs/prd-web-shell.md#L552)、[:772](file:///workspace/mini-harness-j4dyvzv1/docs/prd-web-shell.md#L772)）。当前实现把队列气泡放在画布里，属于**实现未跟上规格**，不是新需求。

---

## 4. 对照表

| 产品 | 卡片位置 | 操作 | steer 语义 | 键盘/边界 | 证据 |
|---|---|---|---|---|---|
| **DSH**（master `9e7a095`） | composer 上方末端输入坞（order 20），与输入卡贴合成一块面；空隐藏，1 行直出，≥2 行折叠为「n 条排队消息」，列表 180px 滚动 | 编辑（行内，Enter 存/Esc 取消）、删除、插话发送（steer）；无独立“立即发送”；本地回显期显示“发送中…”且按钮禁用 | `agent.steer` 到当前轮；窗口关闭则降级为下一次 Queue 轮且不报错；行已被认领则 `queue-item-not-found` 静默 | Enter=Queue（默认），Cmd/Ctrl+Enter=Steer；空草稿+加速键=全队列 FIFO steer；发送按钮文案随模式变；Shift+Enter 换行 | 一手源码 `QueueDock.tsx:191-442`、`commands.ts:510-540`、`submission-policy.ts:30-39` |
| **Claude Code**（2.1.353） | 会话流里（灰色排队项），无输入坞 | 终端：Ctrl+Enter/Ctrl+X Ctrl+S 立即发；Up 取回编辑；Esc 中断并把队列立刻发出。Web：✕ 退回输入框。VS Code 2.1.334+：逐条 Remove/Edit/Send now | 消息在工具调用结束时、同一轮内送达；命令/`!` 等轮结束按序执行 | Enter 入队、Ctrl+Enter 立即发、Up 取回、Esc 中断；Ctrl+Enter 在部分终端退化为 Enter | 官方文档 interactive-mode 行 376-421；how-it-works 行 216-217；web 行 379-381；CHANGELOG 2.1.334 |
| **Codex CLI**（0.179.0，源码 `c5f1086`） | composer 上方 `PendingInputPreview`，分“待定 steer / 被拒 steer / queued follow-up”三段，每段最多 3 行 | 无逐条删除/按钮；Shift+Left（Alt+Up）编辑**最后一条**排队；Esc 中断并立即发待定 steer | 待定 steer 在下一个 tool/result 边界提交；被拒的改在轮末重投 | Enter=steer，Tab=queue（空闲时 Tab 等同提交）；Shift+Left 编辑最后一条 | 一手源码 `chat_composer.rs:175-176`、`pending_input_preview.rs:16-34,102-183`、`keymap.rs:2131` |
| **Cursor**（3.31） | 会话流里、当前任务下方；拖拽排序 | 入队、拖拽排序、Cmd/Ctrl+Enter 立即发送；Send now/双击 Enter steer；逐条编辑/删除**未验证** | `Send now`/双击 Enter 在下一个工具调用处送达；Cmd+Enter 是追加到最近用户消息的另一条路径 | Enter=queue，Cmd/Ctrl+Enter=immediate；Tab=queue（Agents Window）；CLI Enter=steer，再按 Enter 中断 | 官方文档 Agent Overview（2026-12-20 抓取）；release notes 3.31 |
| **Gemini CLI**（0.76 nightly，`84cf74b`） | composer 上方只读 `QueuedMessageDisplay`，`Queued (press ↑ to edit):`，最多 3 条 + `(+N more)` | 无逐条按钮；↑ 把全部排队取回输入框；无 steer | 无 mid-turn steer；streaming 结束变 Idle 后把全部队列拼成一条提交 | Tab=queue（仅生成中、纯文本、无补全）；↑=全部取回；slash/shell 不能排队 | 一手源码 `QueuedMessageDisplay.tsx:9-48`、`Composer.tsx:107-111,146`、`useMessageQueue.ts:71-95`；官方键位 `input.queueMessage=Tab` |
| **OpenCode**（2.6.4，`2e93272`） | composer 正上方 `QueuedPromptDock`（N queued · 预览），点击开列表；排队行同时以左边框消息行出现在会话流 | 列表内 Enter=steer、Ctrl+D=删除、Ctrl+U=取回；待定 steer 行菜单：Move to queue / Delete | `delivery: steer` 送进运行中会话；可改回 queue | Enter=steer；Ctrl+X 然后 Enter=queue；`<leader>q` 管理队列 | 一手源码 `index.tsx:1937-1941,2825-2865,2936-2966`；官方 TUI 文档 |
| **mini-harness**（`dd45448`） | 会话滚动区尾部 `SessionCanvas` 内，不是输入坞；短会话时视觉上靠顶 | 无（只有文本 + “已排队”标记） | 无 steer；排队=等本轮结束 | Enter=发送/入队；运行中发送按钮变 Stop；第二条 429，草稿保留 | [SessionCanvas.tsx:380-396](file:///workspace/mini-harness-j4dyvzv1/shell/src/components/SessionCanvas.tsx#L380-L396)、[host.py:69](file:///workspace/mini-harness-j4dyvzv1/src/mini_harness/session/host.py#L69)、[Composer.tsx:688-709](file:///workspace/mini-harness-j4dyvzv1/shell/src/components/Composer.tsx#L688-L709) |

---

## 5. 对 mini-harness 的推荐方案

### 5.1 位置与形状（建议直接对齐 DSH）

1. **新增 `QueueDock`，渲染在 `TodoDock` 与 `Composer` 之间**（`App.tsx:166-167` 之间），成为 composer 栈的一部分；不要放进 `SessionCanvas` 的滚动内容。
2. 视觉上做成“输入卡的上半截”：与 composer 同宽、顶部 12px 圆角、底部无圆角/无下边框、负底距 3px 掖进输入卡；空队列整条隐藏。
3. 单条队列（mini 深度为 1）直接渲染一行：队列图标 + 单行省略预览 + 右侧三个 28px 图标按钮；**不要**实现 ≥2 行折叠头（当前协议不支持，写了也是死代码，和 PRD 的 D4 一致）。
4. 列表 `max-h-[180px] overflow-y-auto`；行高 36px；相邻行 inset 分隔线；整个 dock `sticky bottom-0` 跟随 composer。
5. 从 `SessionCanvas` 移除 `pending` 里的 **queued** 行；非 queued 的乐观回显（已提交、等 durable）仍留在会话流尾部，避免“发出去的消息跑到输入坞”这种反直觉。

### 5.2 按钮：建议 3 个，不新增第 4 个

| 建议按钮 | 语义 | 启用条件 | 备注 |
|---|---|---|---|
| 插话发送（steer） | 把这条排队消息送进**当前运行轮**的下一个安全边界 | `running && !subagent` 且该行已被 host 接纳 | 对应 DSH `queue.steer`；失败静默收敛（已认领/窗口关闭），真错误才 toast |
| 编辑 | 行内编辑该条文本 | 纯文本、非 busy、未被认领 | Enter 保存 / Esc 取消；空文本禁用；保存失败把文本回灌 composer |
| 删除 | 从队列移除 | 非 busy | 已认领（404）当作已发送，静默隐藏并给一次轻提示 |

**关于用户要求的「发送」按钮**：DSH 没有第四条路径——运行中“立即发送”就是 steer。建议二选一，需人裁决：

- **方案 A（推荐，成本低、语义不重叠）**：不单独做「发送」，把“立即发送”并入「插话发送」，按钮文案写「插话发送」；tooltip 解释“在下一个工具调用后送进当前轮”。排队消息的正常发送由 host 在轮末自动完成。
- **方案 B（成本高、破坏性）**：「发送」= 中断当前轮 + 立即以新轮发送（类似 Claude Code 的 Esc+发送）。这要改回合主循环与取消语义，且与 steer 的“不打断”形成两个危险相近的按钮；不建议在 MVP 做。

不建议把「发送」实现成“取消排队再重新 POST”：队列深度 1 时它只是把同一条消息换个位置，用户感知不到差别，还会引入重复投递竞态。

### 5.3 状态机（建议显式四态）

```
sending  ──(host 接纳)──► queued ──(agent 认领)──► claimed（离开 dock，成为 durable user/message）
   │                        │
   │                        ├─(steer)──► steering（离开 dock，成为会话流尾部待定气泡）
   │                        ├─(edit)───► queued（文本替换，id 不变）
   │                        └─(remove)─► removed
   └─(拒绝/失败)──► 留在 composer 草稿 + 错误提示（不生成回显）
```

- `sending`：本地回显，显示「发送中…」，三按钮禁用。
- `queued`：可操作；`steer` 仅 `running` 可用。
- `steering`：从 dock 消失，在会话流尾部出现用户样式待定气泡；durable `user/message` 到达后无缝替换（不要出现空档或重复）。
- `claimed`：正常进入会话流；dock 不再显示。
- 失败：`SESSION_BUSY` 仍走现有「上一条还在跑」+ 保留草稿；编辑/删除/steer 的 `queue-item-not-found` 视为“已认领”，静默收敛，不弹错误。

### 5.4 与 composer / 键盘的关系

1. **发送按钮**：运行中且草稿非空时，主按钮保持 Send，文案按模式显示「排队发送」或「插话发送」；草稿为空或输入被阻塞时才显示 Stop。这样鼠标用户也能入队/steer（当前实现运行中只有 Stop，鼠标无法入队）。
2. **Enter / Cmd+Enter**：默认 Enter=排队、Cmd/Ctrl+Enter=steer（对齐 DSH `busyEnter='queue'`）；空闲时两者都是普通发送；空草稿 + Cmd/Ctrl+Enter = 对队列执行 steer（mini 深度 1 时就是这一条）。
3. **编辑取回**：可选加 `↑`（空 composer）把排队项拉回草稿，作为“编辑”的键盘等价物；但不要与现有输入历史冲突，需先确认 mini 是否已有 Up 历史。
4. **焦点**：点击 dock 按钮不抢 textarea 焦点；行内编辑自动聚焦；Esc 取消编辑并把焦点还给 composer。
5. **无障碍**：折叠头（若未来多行）用 `aria-expanded` + `aria-controls`；按钮用 `aria-label`；行内编辑器有可访问名称；IME composing 时 Enter 不保存/不发送。

### 5.5 分阶段落地（避免 UI 先于协议）

**阶段 1（只读 dock，最小改动）**
- 把 `queued` 气泡从 `SessionCanvas` 移到 composer 上方；保留“发送中/已排队”状态；按钮先禁用并提示“队列操作待协议扩展”。
- 这一步就能满足“不要显示在会话区、要放在 composer 上方”，且不动 host。

**阶段 2（协议 + 编辑/删除）**
- `POST /messages` 的 202 响应增加 `queue_item_id`；新增队列快照（或 `GET /sessions/{id}` 带 `queue`）与 `PATCH/DELETE /sessions/{id}/queue/{item_id}`；
- 错误码至少 `QUEUE_ITEM_NOT_FOUND`；编辑只接受文本；删除 retire 附件（若将来有）；
- 客户端把 `PendingMessage` 的 `queued: bool` 升级为 `{phase, queueId}`，编辑/删除走 id，不再按内容匹配收口。

**阶段 3（steer，触碰核心）**
- host 需要在回合循环里定义**安全注入边界**（建议：工具结果落盘后、下一次模型请求前），把 steer 消息作为 `user/message` 追加并让当前轮继续；
- 这属于 `src/mini_harness` 核心行为，按仓库规则要 ADR + 人裁决，且不属于 E1 壳层轨道；不要在 UI change 里顺手做。

### 5.6 验收判据建议（给后续 change 用）

- 位置判据：运行中入队后，`pending-message` 不再出现在 `canvas-scroll` 内；QueueDock 的 boundingBox 底边与 composer 顶边相接，且滚动会话流时 dock 不移动。
- 操作判据：编辑保存后队列行文本变化且 durable 消息只出现一次；删除后该消息永不落盘；steer 后 dock 行消失、会话流尾部出现同文本待定气泡，durable 到达后只保留一条。
- 竞态判据：在 agent 认领的同一 tick 点编辑/删除/steer，返回“已认领”而不是报错，且不产生重复消息。
- 键盘判据：Enter 入队、Ctrl/Cmd+Enter steer、Shift+Enter 换行、IME 输入中 Enter 不提交。
- 回归判据：`SESSION_BUSY`（429）仍不丢草稿；轮失败时排队项不会永远停在“已排队”。

---

## 6. 风险

| 风险 | 说明 | 缓解 |
|---|---|---|
| **协议缺口是硬阻塞** | 当前 202 只返回 `{turn_id, cursor, queued}`，没有队列项 id；没有队列快照/变更路由；深度 1。逐条编辑/删除/steer 无法可靠寻址 | 先补 `queue_item_id` + 队列快照 + 三个动作端点；在此之前只做只读 dock |
| **steer 要改核心回合循环** | host 目前只在轮末 `popleft()`，没有“轮内注入”的边界；steer 会触碰 A–F 不变量与 `turn_loop` | 单独立 ADR，定义注入点/日志顺序/失败语义；由人裁决；不要塞进 UI change |
| **乐观收口按内容匹配** | `reconcilePending` 用“同内容 + seq > baseline”收口；编辑文本会破坏匹配，重复内容会误收口 | 换成 server queue id 收口；编辑时保留原 id；禁止按内容兜底 |
| **轮失败时队列被清空，气泡可能永久残留** | host 在 `failed`/shutdown 时 `queue.clear()`（`host.py:924-935`），但客户端没有对应的“队列被丢弃”事件；`pending` 只在 durable 消息到达时收口（推断，未实跑） | host 发 `queue/dropped` 或 202 回执带超时；客户端在 `turn/end` 且队列项未认领时清掉并提示 |
| **“发送”与“steer”语义重叠** | 用户要求的第四个按钮没有一手先例；做两个相近按钮会误操作 | 按 §5.2 方案 A 合并；若坚持两个，先由人裁决破坏性语义 |
| **移动/窄屏拥挤** | 36px 行内放 3 个 28px 按钮，360px 宽度下预览只剩很少字符 | 窄屏只显示图标、预览两行截断；或把操作收进行尾菜单 |
| **测试与滚动行为回归** | e2e 依赖 `pending-message` 在画布内（`composer.spec.ts:220-238`）；移除后“跟随滚动/未读计数/回到最新”都会变 | 同步改测试选择器；把 dock 变化排除在 unread/scroll 触发之外 |
| **多标签页/多客户端** | 两个客户端同时操作同一队列项 | 所有动作走 id + `QUEUE_ITEM_NOT_FOUND` 收敛；失败不重试、不重复投递 |
| **只读/子代理会话** | 子代理会话不允许队列变更 | 复用 `readonly`，按钮隐藏而非禁用；tooltip 说明 |

---

## 7. 未验证项

1. **DSH 运行态截图**：没有可用 API key，未启动 dsh 实例；位置/几何来自源码与 CSS，未做视觉复核。npm rc 与 master 的视觉差异（背景 token `tip` → `menu`、本地回显、附件）只做了代码 diff。
2. **DSH「立即发送」是否存在**：在 master 的 QueueDock 中确认**没有**独立按钮；不排除其他视图/插件另有入口，未逐一排查 62 个 `dsh-client-*` 包。
3. **Cursor 逐条编辑/删除**：官方文档只写了拖拽排序；未找到官方逐条操作说明，标未验证。Cursor 文档不标版本，版本按 release notes `3.31` 记。
4. **Codex 官方文档表格**：未稳定抓到官方页面；Enter=steer/Tab=queue 以源码注释与键位实现为准，第三方博客仅作旁证。
5. **Gemini 稳定版与 nightly 差异**：源码是 `0.76.0-nightly`，npm 稳定版 `0.74.1`；队列 UI 是否完全一致未逐版本核对。
6. **mini 实际视觉**：未安装 `shell/node_modules`、未启动 dev server；位置结论来自代码顺序与 e2e 选择器，未截图复核。若线上表现与“滚动区尾部”不符，以实际分支代码为准。
7. **mini 轮失败后的气泡残留**：由 `host.py` 清队列 + `app.ts` 只按 durable 收口推断，未构造失败场景实跑。
8. **队列深度是否要提升**：用户未要求多条；DSH 的多行折叠/180px 滚动在深度 1 下无意义。是否需要 >1 属于产品裁决，未调研后端配额影响。

---

## 8. 来源

- DSH 源码：`https://github.com/deepseek-ai/deepseek-harness`，commit `9e7a0955611d0ce6ad198b8b750cbb90ee1d120b`（2026-12-17）
  - `packages/client/ui-conversation/src/client/queue/QueueDock.tsx`、`QueueDock.module.css`
  - `packages/client/ui-conversation/src/client/skeleton/ConversationContent.tsx`、`ConversationRoot.module.css`、`InputBar.tsx`
  - `packages/client/ui-conversation/src/client/input/submission-policy.ts`、`input/hub.ts`、`input/editor/view-binding.ts`
  - `packages/api/session-controller/src/commands.ts`、`types.ts`
  - `packages/client/ui-chat/src/client/chat/ChatView.tsx`、`ChatFlow.tsx`、`MessageItem.tsx`
  - `packages/client/ui-conversation/README.zh.md`
- DSH npm：`@deepseek-ai/dsh-client-ui-conversation@0.0.1-rc.1`（2026-08-10）、`@deepseek-ai/dsh@0.3.0-rc.4`（registry 元数据）
- Claude Code：[Interactive mode](https://code.claude.com/docs/en/interactive-mode)、[How Claude Code works](https://code.claude.com/docs/en/how-claude-code-works)、[Claude Code on the web](https://code.claude.com/docs/en/claude-code-on-the-web)、[CHANGELOG](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md)（2.1.353）
- Codex CLI：`https://github.com/openai/codex`，commit `c5f1086`（2026-12-20），`codex-rs/tui/src/bottom_pane/pending_input_preview.rs`、`chat_composer.rs`、`keymap.rs`
- Cursor：[Agent Overview](https://cursor.com/docs/agent/overview)、[Release notes](https://cursor.com/docs/release-notes)（3.31，2026-11-20）
- Gemini CLI：[Keyboard shortcuts](https://geminicli.com/docs/reference/keyboard-shortcuts/)、`https://github.com/google-gemini/gemini-cli` commit `84cf74b`（2026-12-18），`packages/cli/src/ui/components/QueuedMessageDisplay.tsx`、`Composer.tsx`、`InputPrompt.tsx`、`hooks/useMessageQueue.ts`
- OpenCode：[TUI docs](https://opencode.ai/v2/docs/cli/tui)、`https://github.com/sst/opencode` commit `2e93272`（2026-12-20），`packages/tui/src/routes/session/index.tsx`、`config/keybind.ts`
- mini-harness：本仓库 `dd45448`；`shell/src/components/SessionCanvas.tsx`、`Composer.tsx`、`shell/src/stores/app.ts`、`shell/src/core/pending.ts`、`src/mini_harness/session/host.py`、`src/mini_harness/cli/host.py`、`docs/prd-web-shell.md`
