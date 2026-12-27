# 主流 coding-agent harness 忙时外部消息投递语义调研

> 只读调研 · 2026-12-27 · 主题：会话或子代理正在执行一轮时收到外部新消息，投递语义如何定义。
> 对照对象：mini-harness 成员会话收件箱（PR #219 / #220；截至调研时两者均为 open + draft，未合入 main）。

**证据级别**（全文标注）：

- `[M]` **measured**：直接读到官方文档原文或仓库源码（本次调研未运行 Claude Code / Codex / OpenHands / Cline / Aider 做实测，因此“读到的代码/文档事实”记为 M）。
- `[I]` **inferred**：由已读文档/源码推导，未直接验证（典型的如崩溃、竞态、未文档化行为）。
- `[G]` **guess**：证据不足时的推测，仅在必须补空白时使用。

**方法**：官方文档（访问日期 2026-12-27）+ 各仓库 `main` 指定提交的源码 + 本仓 PR #219/#220 diff 与 PR 描述。来源、版本号与提交日期见文末「来源」。

---

## 结论先行

1. **主流做法把“忙时新消息”拆成两条路径：轮边界队列与 mid-turn 注入/打断。** Claude Code、Codex CLI、OpenHands、Cline 都同时存在“不打断、留到边界”和“立即/插队”的入口；Aider 则完全没有忙时投递通道，只能在轮间读输入，运行中靠 Ctrl-C 中断。`[M]`
2. **“绝不 mid-turn 打断”作为默认是保守派，但只有 mini-harness 把注入时机完全钉死在轮边界。** Claude Code 会在当前工具调用批完成后把排队消息注入同一轮；Codex TUI 的 Enter 直接 steer 当前轮；OpenHands 的消息在下一个 step 可见；Cline 的 `steer` 只提升到队首，仍按调度边界消费。`[M]`
3. **队列位置分两派：内存 vs 磁盘。** 内存派：Claude Code 交互队列、Claude Agent SDK 宿主队列、Cline `pendingPrompts`、OpenHands `_inbox`、Codex TUI 队列、mini-harness `HostState.inboxes`；磁盘派：Codex `codex queue` 的 SQLite `queued_items`、Claude Code Agent Teams 的每代理 JSON 邮箱文件。`[M]`
4. **背压语义差异大。** Codex 持久队列有 100 条/线程上限，超限在 app-server 层返回 JSON-RPC `-32600 invalid_request`；Claude Code 跨会话在发送方拒绝突发，接收端最多排队 50 条 accepted 消息、hold 最多 100 条且超限丢最旧；mini-harness 用 64 条上限并返回 HTTP 429 `SESSION_BUSY`；Cline、OpenHands、Aider 无显式队列上限。`[M]`
5. **“接受后静默丢弃”是各家的共同风险点，但主流产品正在把它显式化。** Claude Code 文档写明 refuse/重复去重/超限丢最旧；Cline CHANGELOG 明确记录并修复了“中断时队列被静默丢弃”；Codex 用 `ThreadQueueChanged` 事件、`thread/queue/*` RPC 与阻塞队首告警。mini-harness 当前有 4 条静默丢弃窗口，仅在 docstring/PR 描述中标注，没有事件、日志或丢弃计数——这是最值得优先补的缺口。`[M]`（差距）/ `[I]`（影响）
6. **mini-harness 的语义与 Cline 的 `queue` 路径最接近**（忙则入队、轮边界消费、不打断在途调用）；可观测性明显弱于 Codex 与 Cline；持久化则落在“内存派”，与 Codex 持久队列、Claude 邮箱不在同一保证级别。`[M]`

---

## 对比表

| 系统（版本 / 日期） | 忙时入口与注入时机（轮边界 vs mid-turn） | 投递保证与静默丢弃 | 队列位置与持久化 / 崩溃重启 | 背压与拒绝语义 | 可观测性 |
|---|---|---|---|---|---|
| **Claude Code · 交互输入队列**（官方文档 2026-12-27；npm `@anthropic-ai/claude-code` 2.1.358；交互页标注 v2.1.275 / 281 行为门，相关页另有 286 / 309 / 349）`[1]` | 运行中 `Enter` 入队，**不打断当前轮**；消息在当前工具调用批完成后注入**同一轮**（mid-turn 工具边界）；空闲则开新轮。命令与 `!` shell 等**轮末**再按序执行。`Ctrl+Enter`（v2.1.275+）立即发送，必要时中断当前轮。`Esc` 中断当前轮并把队列消息下一轮发出。`[M]` | 队列在对话中可见（灰色），`Up` 可取回编辑或丢弃；未文档化自动重试/持久化承诺。会话进程退出后是否保留未说明 `[I]`；接受后无文档化的静默丢弃路径，但也不是明确的 at-least-once `[I]`。 | 会话进程内队列 `[I]`；`←` 切后台时，可移动的队列条目随会话迁移 `[M]`；重启恢复未文档化 `[I]`。 | 未文档化队列深度上限、423/429/409 类拒绝 `[M 未提及]`；主要是 UI 输入校验与键位行为。 | 灰色 queued 条目表示尚未开始；`Up` 取回；无丢弃计数、事件契约文档 `[M/I]`。 |
| **Claude Code · 跨会话消息 & Agent Teams 邮箱**（官方文档 2026-12-27）`[2][3]` | 其他会话/队友通过 `SendMessage` 投递。接收方忙时**在工具调用之间读取**（mid-turn），空闲时起新轮 `[M]`。Agent Teams 每个代理一个 JSON 邮箱 `~/.claude/teams/{team}/inboxes/{agent}.json`，写入成功才算 sent `[M]`。 | 写邮箱失败：发送方收到错误，不发送 `[M]`。接收方 `refuse` 直接丢；`hold` 等审批，超时（`dialogExpiry` 默认 5 分钟）或 Deny 丢；hold 最多 100 条、超出丢最旧；接收端重复消息短窗口去重、最多排队 50 条 accepted 消息 `[M]` → 接受后仍可能丢（at-most-once / best-effort，发送边界有拒绝）`[I]`。邮箱条目校验失败会被移除并报错，其余仍投递 `[M]`。 | Agent Teams 邮箱是磁盘 JSON 文件 `[M]`；lead 正常退出会移除 team 配置目录 `[M]`。跨会话 inbox socket 的排队在会话进程内 `[I]`；崩溃后恢复未文档化 `[I/G]`。 | 突发到接收方容量时，**发送方**被拒绝并提示合并/等待；单条序列化约 1,000,000 字符上限；无 HTTP 状态码概念 `[M]`。 | 对话内 dim 预览；忙碌未送达显示 `Waiting to be delivered`（v2.1.309+）；hold 审批对话框；发送方收到拒绝/失败错误；无丢弃计数指标 `[M/I]`。 |
| **Claude Agent SDK · streaming input**（官方文档 2026-12-27）`[4][5]` | 保持 session 打开，可随时 push 消息。`priority`：缺省/`next` = 当前轮工具调用完成后读（同一轮），若轮先结束则起下一轮；`later` = 等轮末新开一轮；`now` + `uuid` + `origin:{kind:"human"}` = 可后台的工作转后台并同轮读，否则中断本轮（v2.1.286+）。`[M]` | 官方示例用宿主内存数组做队列，无上限/无持久化 `[M]`；SDK 未文档化内建重试或持久化保证 `[I]`。`interrupt()` 后，之前已发送但尚未读的消息仍会在被打断响应结束后送达 `[M]`。进程崩溃则内存队列丢失 `[I]`。 | 由宿主应用持有（示例 `const pending: string[] = []`）`[M]`；SDK 自身不落盘 `[I]`。 | 未见队列上限或 429/409 类拒绝文档；`closeInput()` 表示不再接收 `[M/I]`。 | 以 `result` 消息划分响应边界；可用 `uuid` 与 `user_message_uuids` 对账 `[M]`；无丢弃计数 `[M 未提及]`。 |
| **OpenAI Codex CLI**（CLI 文档 2026-12-27；`codex queue` 自 rust-v0.166.0 / 2026-10-29；源码 main@`1b51f4c` / 2026-12-27）`[6][7][8]` | TUI：`Enter` = **steer 注入当前轮**，`Tab` = 排队到下轮（普通 prompt、slash 命令、`!` shell；slash 命令在真正执行时解析）。外部 shell：`codex queue --thread <id> --message <text> [--resume]` 写入持久队列，线程空闲时派发，必要时唤醒未加载线程。`[M]` | 持久队列在 SQLite，`start_turn_if_idle` 返回 `Started` 后才删条目 `[M]`；崩溃在“已启动、未删除”之间可能重投（at-least-once 直到准入）`[I]`。损坏/非用户项被丢弃并 `warn`（异常数据路径）`[M]`。TUI 队列是内存 `VecDeque`，被拒 steer 进入 `rejected_steers_queue` 并可恢复 `[M]`；重启后 TUI 队列是否完全恢复未核实 `[I/G]`。 | SQLite `queued_items`（`id`、`thread_id`、`payload_json`、`queue_order`、时间戳，`(thread_id, queue_order)` 唯一索引）`[M]`；idle watcher 轮询数据库变化并派发 `[M]`。`codex queue --resume` 可唤醒未加载线程 `[M]`。 | 每线程最多 100 条：SQL `WHERE count < 100` 使满时 INSERT 无返回 → `ThreadStoreError::InvalidRequest("queue cannot contain more than 100 submissions")` → app-server JSON-RPC `-32600`（`invalid_request`，非 429/409）`[M]`。`codex queue` 仅接受文本，不支持图片与 `--model` `[M]`；超长输入映射 `input_too_large` `[M]`。 | 入队/变更发出 `ThreadQueueChanged` 事件；提供 `thread/queue/list|add|update|delete|reorder|start` RPC `[M]`；阻塞队首产生 `ExtensionWarning("Queue paused at the first message...")` 与 tracing `warn` `[M]`；TUI 展示 queued / pending / rejected steers `[M]`；未发现用户消息丢弃计数指标 `[M 未发现]`。 |
| **OpenHands SDK**（v1.73.1 / 2026-12-18；main@`4e59909` / 2026-12-26）`[9][10]` | `Conversation.send_message()` 不等待运行中的 step；消息进入事件日志，**下一步（step 边界）**可见，不中断在途 LLM 调用或工具执行；空闲时由 step 循环消费 `[M]`。 | `send_message` 返回即接受；`message_id` 已在事件日志中则不重复保存（幂等去重）`[M]`。同步 step 持锁期间消息暂存在内存 `_inbox`，step 结束后按到达序写入事件日志 `[M]`；此窗口崩溃会丢 `[I]`。事件仅在配置 `persistence_dir`（默认 `None`）时持久化 `[M]`。 | 两处：内存 `_inbox: list[...]` + 事件日志（EventLog，可选磁盘持久化）`[M]`；`_inbox` 不在持久化状态中 `[M]`。无持久化或暂存窗口崩溃即丢 `[I]`。 | 无队列上限、无 429/409 类拒绝；仅校验 `role == "user"`；sync step 持锁时 `send_message` 直接 park 到 `_inbox` 后立即返回 `[M]`。异步 LLM `await` 期间会短暂释放状态锁，此时消息可直接写入事件日志 `[M]`。 | 事件日志中的 `MessageEvent(source="user")`；`_signal_pickup` 向沙箱宿主报告已被消费的消息 id；有 trajectory/日志，但未见丢弃计数 `[M/I]`。 |
| **Cline**（`@cline/core` 0.2.3；源码 main@`9989d14` / 2026-12-16；Desktop 0.0.29 / 0.0.44；CLI CHANGELOG）`[11]` | `runTurn` 在交互会话忙时自动 `delivery="queue"`，也支持显式 `queue` / `steer` `[M]`。队列在轮边界 drain（一次取一条开新 turn）；`steer` 把条目提到队首并调用 `notifyPendingUserMessage()`，由 agent 调度点消费；Desktop 0.0.29 描述为在 next turn boundary 被拾取，不硬中断在途调用 `[M]`。 | 轮结束（含 `aborted`）后 drain；`finishReason="error"` 不继续 drain、保留队列；`drain` 抛异常时 `requeueFront` `[M]`。用户 abort 普通轮保留队列；仅 abort“队列发起的轮”时 `discardQueue` 清空（用户取消语义）`[M]`。同正文入队会替换已有条目（按 prompt 文本去重/提升）`[M]`。`pendingPrompts` 是 `ActiveSession` 内存字段，`SessionRecord` 不包含它 → 重启丢失 `[M/I]`。 | 内存数组 `ActiveSession.pendingPrompts`，未落盘 `[M/I]`；abort 结算窗口内仍可入队/编辑/删除，但 drain 等 abort 结算 `[M]`。 | 无容量上限、无 429/409 `[M]`；空 prompt 等校验报错；steer 失败在 UI 以 toast 呈现（Desktop 0.0.29）`[M]`。 | 事件 `pending_prompts` / `pending_prompt_submitted`；telemetry `session.input_sent` 带 `delivery`（queue/steer/immediate）、`agentBusy`、`msSinceTurnEnd`、`bumpKind` `[M]`；UI 可编辑/删除/steer 队列；无丢弃计数 `[M]`；CHANGELOG 记录该修复：中断时保留排队消息、不再静默丢队列 `[M]`。 |
| **Aider**（v0.86.0 / 2025-08-09；main@`5dc9490` / 2026-05-22）`[12]` | **无忙时投递通道**。`Coder.run` 只在 `run_one()`（模型回复 + 编辑）完成后调用 `get_input()` 读下一条输入；运行中只能 `Ctrl-C` 中断 `[M]`。 | 不接受外部新消息，投递保证 N/A；`Ctrl-C` 保留部分回复到对话并追加 `^C KeyboardInterrupt` 标记 `[M]`。 | 无队列；不存在队列持久化或重启恢复语义 `[M]`。 | 无队列、无背压/拒绝语义；stdin 只在提示边界读取 `[M]`。 | 无投递事件/丢弃计数；只有对话内的中断标记 `[M]`。 |
| **mini-harness · 成员会话收件箱**（PR #219 head `e8bf0d9` / PR #220 head `7ab82c9`，均 open+draft；base `exp/agent-team-0.1.5@360780c2`；2026-12-27）`[13]` | `POST /sessions/{id}/messages` 识别运行中成员（`HostState.children` 且 `name` 非空）；只入队、不写日志、**不打断模型请求与工具调用**；成员在轮边界 `take_team_message` 按序取件并开新轮；空闲成员 20 ms 轮询自取；成员每轮 `turn/end` 后向 Lead 发短回执 `[M]`。 | 入队成功返回 202 + `queued`；**4 条静默丢弃窗口**：① 取消置位后跳过取件；② `TEAM_BUDGET_EXCEEDED` 在取件前 `break`；③ `settle_turn` 失败提前返回；④ 最后一次取件后到 `session/end` 前、条目被摘除（`drop_child` 清收件箱）的微窗口。丢弃不重投、不报错给投递方 `[M]`（PR #219 docstring 与 PR 描述）。内存队列，进程重启丢失 `[M]`。 | `HostState.inboxes: dict[str, deque[AgentMessage]]`，纯内存；上限 `AGENT_INBOX_DEPTH = 64`；`drop_child` 清空 `[M]`。 | 箱满 64 → `TEAM_QUEUE_FULL` → HTTP **429**，错误码 `SESSION_BUSY`，不落事件、队列长度不变 `[M]`；非 JSON / 空白 `content` → 400 `INVALID_ARGUMENT`；未知会话或普通 subagent（`name=None`）→ 404 `SESSION_NOT_FOUND` `[M]`。 | 202 返回 `{"turn_id": null, "cursor": ..., "queued": bool}`；429/400/404 错误体；成员轮末回执给 Lead（轮号 / `stop_reason` / 累计步数 / 摘要）；**丢弃无事件、无日志、无计数**，只在注释/PR 描述中标注 `[M]`。根会话 `/messages` 口径不变（空闲起轮、忙时深度 1 排队）`[M]`（PR #219 描述）。 |

---

## 逐项拆解：五个问题

### 1. 投递保证级别：at-least-once / at-most-once / best-effort

- **Claude Code 跨会话消息**是文档最完整的一个：发送方只有在写入收件方邮箱/通道成功后才算 sent，写失败会报错；但接收端会 `refuse` 丢弃、对短窗口重复消息去重、最多排队 50 条 accepted 消息；hold 队列最多 100 条且超出丢最旧。因此“已接受”并不等于 at-least-once，更接近 **bounded best-effort / at-most-once**，且拒绝与丢弃规则是显式写出的 `[M]`。`[2]`
- **Claude Code Agent Teams 邮箱**：写入 JSON 文件成功即 sent，写失败发送方报错；读取时格式不合法的条目移除并报错，其余继续投递 `[M]`。这是“落盘 + 写成功确认”，但文档未承诺重试或跨崩溃重放 `[I]`。`[3]`
- **Claude Code 交互队列**：消息可见、可 `Up` 取回，UI 上不是“静默丢”；但文档没有 at-least-once、重试、落盘承诺 `[I]`。`[1]`
- **Claude Agent SDK**：`interrupt()` 后尚未读的消息仍会送达，这比“打断即丢”强 `[M]`；队列本身在宿主应用里（官方示例是内存数组）`[M]`；SDK 不承诺持久化/重试 `[I]`。`[4][5]`
- **Codex CLI**：持久队列在 SQLite，入队到 `Started` 之前崩溃后重启仍能扫描派发；`Started` 之后才删条目，故崩溃在两者之间可能重复投递（at-least-once 直到准入），需靠 `client_turn_id` / 调用方幂等处理 `[M/I]`。`[7]` TUI 内存队列的未送达 steer 会回到 `rejected_steers_queue`，不静默丢 `[M]`。`[7]`
- **OpenHands SDK**：`send_message` 接受即返回；同步 step 持锁时暂存在 `_inbox`，step 结束后写入事件日志；无持久化目录或暂存窗口崩溃会丢 `[M/I]`。`message_id` 提供幂等去重 `[M]`。`[10]`
- **Cline**：接受后在本轮 `aborted` / `error` / abort 场景有明确保留策略（`error` 甚至保留队列不再自动 drain；抛异常 `requeueFront`）`[M]`；但队列只在内存，进程退出即丢 `[M/I]`。CHANGELOG 记录过历史缺陷：中断时队列曾被静默丢弃，后来改为保留并提示 `[M]`。`[11]`
- **Aider**：没有接受路径，N/A `[M]`。`[12]`
- **mini-harness**：接受即入内存队；**bounded best-effort**，4 条丢弃窗口无重投、无通知、无落盘 `[M]`。`[13]`

### 2. 队列位置与持久化（内存 vs 磁盘），重启或崩溃后的行为

- **磁盘/持久化**：
  - Codex `queued_items`（SQLite），带 `queue_order` 与时间戳；idle watcher 每 10 秒检查 SQLite data version 并扫描 revision，线程空闲即派发 `[M]`。`[7]`
  - Claude Agent Teams 邮箱：每个代理一个 JSON 文件；team 配置在 lead 正常退出时删除 `[M]`。`[3]`
- **内存**：
  - Claude Code 交互队列（推断随会话进程；切后台时可移动条目随会话走 `[M]`，重启恢复未文档化 `[I]`）。`[1]`
  - Claude Agent SDK 宿主队列（官方示例数组）。`[5]`
  - OpenHands `_inbox`；事件日志在配置 `persistence_dir` 时落盘，默认不落盘 `[M]`。`[10]`
  - Cline `ActiveSession.pendingPrompts`（`SessionRecord` 不含该字段）`[M/I]`。`[11]`
  - Codex TUI 队列（`InputQueueState` 里的 `VecDeque`；另有 recovery/reconcile 机制用于恢复后对账，未在本次核实全部行为）`[M/I]`。`[7]`
  - mini-harness `HostState.inboxes`（`deque`，`drop_child` 清空）`[M]`。`[13]`
- **共同点**：内存队列都没有崩溃恢复承诺；一旦进程退出，未消费消息消失。磁盘派把“入队”和“进 turn”分层，因此需要额外的容量上限、派发失败告警与幂等/去重设计。

### 3. 背压与拒绝语义（429 / 409 / 202 等）

- **Codex**：100 条/线程硬上限；超限不是 HTTP 429/409，而是 SQL 不插入 → `ThreadStoreError::InvalidRequest` → JSON-RPC `-32600` `[M]`。`[7]`
- **Claude Code**：无 HTTP 语义；跨会话在发送方拒绝突发、拒绝超大约 1M 字符的消息，并给出带原因的错误文案；接收端 `refuse` 丢弃、`hold` 最多 100 条 `[M]`。`[2]`
- **mini-harness**：202 表示已接受（含 `queued`）；满 64 返回 429 `SESSION_BUSY`（注意错误码名是 `SESSION_BUSY`，实际语义是收件箱满）；输入非法 400；目标不存在 404 `[M]`。`[13]`
- **OpenHands / Cline**：无队列上限、无 429/409；Cline 有 UI 层“steer 失败”提示（Desktop 0.0.29）`[M]`。`[10][11]`
- **Aider**：无背压面 `[M]`。`[12]`
- **结论**：202/ack 只代表“写入队列成功”，不代表送达模型上下文；真正的“忙时拒绝”只有达到容量上限或安全策略时才发生。显式容量上限 + 可区分的错误语义是更可运维的做法。

### 4. 轮边界注入 vs mid-turn 打断的取舍

| 策略 | 代表 | 收益 | 代价 |
|---|---|---|---|
| **严格轮边界注入** | mini-harness（成员收件箱）、Cline `queue`、Claude Code 交互队列的命令/`later`、Codex `Tab` | 不破坏当前轮的状态机与单写者日志；在途模型请求、工具调用、文件写入不被打断；易测试（如 mini 的 `starts[0] < ends[0] < injected[0]`）`[M]` | 指令可能“过时”：当前轮可能已经做完错误方向的工作；长工具/长轮次下反馈延迟高；需要明确“轮末取件/队列满/丢弃”契约。 |
| **工具/step 边界注入（不取消在途调用）** | Claude Code 交互队列默认消息（工具完成后同轮）、Claude Code 跨会话（tool calls 之间读取）、Codex `Enter` steer、OpenHands 下一步可见 | 更及时地纠偏；不用等整轮结束；保留已完成的工作；仍不直接杀模型请求/工具 `[M]` | 需要可靠的“安全注入点”（工具批结束 / step 边界）；跨 step 的上下文重算与排序更复杂；可能改变正在进行中的计划；对日志/回放一致性要求更高。 |
| **立即中断/抢占** | Claude Code `Esc` / `priority:"now"` / `Ctrl+Enter`（必要时）、Aider `Ctrl-C` | 最快改变方向；用户可控 `[M]` | 可能丢失在途输出或留下副作用；需定义部分结果如何保留（Aider 保留 partial response；Claude 尽量转后台或中断）；最难做到不丢消息，也最难复现。 |

**可借鉴的折中**：Claude Code 的 `priority` 把选择权交给调用方（`next` 默认同轮、`later` 轮末、`now` 中断/转后台）`[M]`；Codex 把 `Enter`（steer）与 `Tab`（下一轮）分开 `[M]`；Cline 用 `delivery: "queue" | "steer"` 区分但两者都不硬中断 `[M]`。mini-harness 目前只有“轮边界”一档。

### 5. 可观测性（丢弃计数、日志、事件）

- **Codex**：`ThreadQueueChanged` 事件、队列 CRUD/list RPC、阻塞队首 `ExtensionWarning` 与 tracing `warn`；无用户消息丢弃计数 `[M]`。`[7]`
- **Cline**：`pending_prompts` / `pending_prompt_submitted` 事件；`session.input_sent` telemetry 带 `delivery`、`agentBusy`、`msSinceTurnEnd`、`bumpKind`；无丢弃计数 `[M]`。`[11]`
- **Claude Code**：队列可见、跨会话 `Waiting to be delivered`（v2.1.309+）、hold 审批对话框、发送方拒绝文案；未文档化丢弃计数 `[M/I]`。`[1][2]`
- **OpenHands**：事件日志与消费信号（`_signal_pickup`），无丢弃计数 `[M/I]`。`[10]`
- **Aider**：无 `[M]`。`[12]`
- **mini-harness**：有 202 的 `queued`、429/400/404 错误码、给 Lead 的轮末回执；但**丢弃路径完全无事件/日志/计数** `[M]`。`[13]`

---

## 对 mini-harness 成员收件箱的对照与缺口

现状（PR #219 / #220，2026-12-27 仍为 open + draft；`main@dd45448` 尚未包含这些提交）`[13]`：

- 命中主流做法：忙时入队返回 202、空闲在轮边界自取、箱满 429、绝不 mid-turn 打断、成员轮末回执、普通 subagent 与根会话隔离。
- 与 Cline 的相似点：都是“忙则入队、轮边界消费”；Cline 在 abort/error 时把保留策略写进了代码与 CHANGELOG，而 mini-harness 的保留/丢弃策略只写在注释和 PR 描述里。
- 与 Codex 的差距：Codex 有持久队列、容量上限后的显式错误、队列变更事件、list RPC 与阻塞告警；mini-harness 只有内存队列、429 和注释。
- 与 Claude Code 跨会话的差距：Claude 把“未送达”在 UI 上显示（`Waiting to be delivered`），并对拒绝/超限/去重有文案；mini-harness 丢弃不通知投递方。
- 具体丢弃窗口（PR #219 `deliver_human_message` docstring + `run_session_env` 代码）`[M]`：
  1. 取消置位：`run_session_env` 里 `message = None if cancel.is_set() else take_team_message(env)`，且 `wait_team_message` 在 `cancel.is_set()` 时返回 `None`，收尾后 Inbox 随条目清理；
  2. `TEAM_BUDGET_EXCEEDED`：`if member and turn.stop_reason == STOP_TEAM_BUDGET_EXCEEDED: break`，在取件前直接收尾；
  3. `settle_turn` 失败：`if settlement.failure is not None: return _run_outcome(...)`，在取件前返回；
  4. 微窗口：最后一次取件之后、`session/end` 之前收到消息，随后 `drop_child` 清收件箱（PR #219 风险段自述，留给 PR2 resume 语义）。
- 另外：入队后只有 `queued` 布尔与 `cursor`，没有投递 id/队列深度；429 使用 `SESSION_BUSY` 错误码，语义上是“收件箱满”，与“会话忙”容易混淆。

---

## 可落地建议（3 条，均含利弊）

> 说明：以下建议只针对调研结论，不改变 PR #219/#220 的已裁决行为（忙时入队、轮末注入、429、不 mid-turn 打断）。标签表示该建议的主要证据级别；“现状差距”均为 `measured`。

### 建议 1：先把“丢弃”变成显式可观测事件/计数（优先，行为不变）`[inferred]`

- **做法**：在成员收尾的三条提前返回路径（取消、`TEAM_BUDGET_EXCEEDED`、`settle_turn` 失败）以及 `drop_child` 清理收件箱前，读取并清空 Inbox，把丢弃条数/消息标识写入一条结构化事件或日志（若不想扩事件词表，至少写一条固定 `code` 的日志并递增进程内计数）；在给 Lead 的轮末回执或会话终态 payload 中附带 `inbox_dropped` 计数。202 响应可同时返回 `delivery_id`（服务端生成，用于日志对账，不新增 `source.kind`）。
- **利**：直接消除“静默”二字；调用方/Lead 可判断是否需要重投；与 Cline（CHANGELOG 明确修复静默丢队列）、Claude Code（`Waiting to be delivered`）、Codex（`ThreadQueueChanged` + 阻塞告警）的方向一致；可写成测试并做变异验证。
- **弊**：会触碰事件词表/日志 schema（需按规格与 A/F 不变量评审）；收尾路径要保证“记丢弃”本身失败不阻断 `session/end`；只提升可观测性，不挽回消息，对外仍是 at-most-once，需要在接口文档写清。
- **代价评估**：`[guess]` 估计改动集中在 `run_session_env` / `drop_child` / `deliver_human_message` 一处事件写入，不引入存储与迁移；但事件词表变更需同步规格与测试。

### 建议 2：明确持久化边界——要么在 PR2 resume 一起上“磁盘队列 + 幂等 id”，要么明确承诺“内存 best-effort”并提供对账查询 `[inferred]`

- **做法**：
  - 方案 A（持久化）：在 PR2 的成员 resume 语义中，把成员 Inbox 落到会话目录或 SQLite（消息带投递 id、序号、投递方、创建时间），轮边界取件并成功写入 `user/message` 后再删除/标记；语义对齐 Codex `queued_items`（100 条上限、`queue_order`、先准入后删、崩溃可能重投）与 Claude 邮箱（写成功才 ack）。需要幂等去重键，避免崩溃重投造成重复 `user/message`。
  - 方案 B（明确不持久化）：保持内存队列，但在 HTTP/接口文档中明确“成员进程重启/退出即丢，重试由投递方负责”，并加一个只读查询（如 `GET /sessions/{id}/inbox` 或状态字段）让投递方对账当前队列深度与队首状态。
- **利**：A 能获得跨崩溃交付与审计，符合 Codex/Claude 的持久化派；B 不扩大 PR 范围、不引入存储/迁移，符合 PR #219“崩溃恢复留给 PR2”的非目标。
- **弊**：A 引入去重/幂等、清理（`drop_child`/归档）、容量与迁移测试，且“至少一次”意味着重复投递风险；B 仍会在崩溃时丢消息，只是把契约写清楚。半持久化（只落盘不定义去重/清理）比两者都差。
- **标签**：`[inferred]`（借鉴 Codex/Claude 属 measured；在 mini-harness 的落地成本为 inferred，具体工期/复杂度为 `[guess]`）。

### 建议 3：收紧背压/回执语义，并把 mid-turn steer 留作显式 opt-in 而非默认 `[inferred]`

- **做法**：
  - 背压：把“收件箱满”与“会话忙”在语义上拆开（例如错误体保留 429 但 `code` 用 `INBOX_FULL` 或新增字段 `depth` / `limit`，并加 `Retry-After` 或下次可重试提示）；202 响应返回 `depth` 与可选 `delivery_id`。参考 Codex 的 `thread/queue/list` 与 Claude 的发送方拒绝文案，让投递方能判断是“排队成功、等待”还是“已满、应重试/批处理”。
  - 注入时机：继续保持“绝不 mid-turn 打断”为默认；如后续需要更及时，只增加显式的 `steer` 选项，且注入点限定在“工具批/step 完成后”（参考 Claude 默认 `priority:"next"` 与 Codex `Enter` 的“当前轮注入”，而非取消在途模型请求）。
- **利**：不改变单写者与不打断纪律，风险低；错误语义清晰后，调用方可做重试/批处理，避免把 429 误读为“会话忙”；opt-in steer 能缩短长工具/长轮次的过期指令窗口。
- **弊**：改 202/429 响应体与错误码需要兼容与测试更新；`delivery_id`/`depth` 若没有持久化，重启后无法对账（需与建议 2 对齐）；新增 steer 路径会扩大状态机与测试面，且“工具/step 边界”在 mini-harness 当前模型请求/工具不可取消的假设下需要重新设计注入点，收益在缺乏真实负载数据前只能算 `[guess]`。
- **标签**：`[inferred]`（现状字段来自 measured 的 PR #219 实现；响应扩展与 steer 收益为 inferred，steer 的收益细项为 `[guess]`）。

---

## 调研局限

1. **未做运行实测**：所有结论来自官方文档与源码阅读；未在本地启动 Claude Code / Codex / OpenHands / Cline / Aider 验证，也未做跨进程崩溃注入实验。涉及崩溃、竞态、未文档化行为的判断均已标 `[I]` 或 `[G]`。
2. **文档随版本变化**：Claude Code 为在线文档（访问 2026-12-27），文中已标注其引用的版本门（v2.1.275–v2.1.349）；npm 版本为 2.1.358。Codex 源码取 `main@1b51f4c`（2026-12-27），`codex queue` 的引入时间取 rust-v0.166.0（2026-10-29）。OpenHands 取 v1.73.1 / `main@4e59909`；Cline 取 `@cline/core` 0.2.3 / `main@9989d14`；Aider 取 v0.86.0 / `main@5dc9490`。
3. **本仓 PR 未合入**：PR #219 / #220 在调研时均为 open + draft，`main@dd45448` 不包含成员收件箱代码；本文按 PR 分支 diff、PR 描述与 review 记录描述现状，不代表已在 `main` 生效。
4. **术语**：Claude Code 的“跨会话消息”与“Agent Teams 邮箱”是两套相邻但不同的机制（前者面向本机其他会话，后者面向团队内队友），本文已分列；未把它们与 mini-harness 的内部成员完全等同。

---

## 来源

访问日期均为 **2026-12-27**。

1. **Claude Code 交互模式官方文档**（队列行为、`Ctrl+Enter`、`Esc`、取回队列、后台迁移）：<https://code.claude.com/docs/en/interactive-mode#queue-messages-while-claude-works>；npm 版本查询 `@anthropic-ai/claude-code` = 2.1.358（registry.npmjs.org）。
2. **Claude Code 跨会话消息文档**（Message delivery、How a session treats an incoming message、inbox socket、Limitations）：<https://code.claude.com/docs/en/cross-session-messaging>。
3. **Claude Code Agent Teams 文档**（邮箱 JSON 文件、写入确认、团队目录、消息投递）：<https://code.claude.com/docs/en/agent-teams#architecture>。
4. **Claude Agent SDK · Streaming input**：<https://code.claude.com/docs/en/agent-sdk/streaming-vs-single-mode>。
5. **Claude Agent SDK · TypeScript 参考**（`SDKUserMessage.priority`：`now` / `next` / `later`）：<https://code.claude.com/docs/en/agent-sdk/typescript>。
6. **OpenAI Codex CLI 官方文档 · Features**（Enter steer、Tab queue、`codex queue` 相关提示）：<https://developers.openai.com/codex/cli/features>。
7. **OpenAI Codex 源码**，`main@1b51f4c03bb2e82f76b79de2bccc83687df9355c`（2026-12-27）：
   - 持久队列扩展：<https://github.com/openai/codex/blob/1b51f4c03bb2e82f76b79de2bccc83687df9355c/codex-rs/ext/queue/src/lib.rs>、<https://github.com/openai/codex/blob/1b51f4c03bb2e82f76b79de2bccc83687df9355c/codex-rs/ext/queue/src/service.rs>
   - SQLite 表与实现：<https://github.com/openai/codex/blob/1b51f4c03bb2e82f76b79de2bccc83687df9355c/codex-rs/state/queue_migrations/0001_queued_items.sql>、<https://github.com/openai/codex/blob/1b51f4c03bb2e82f76b79de2bccc83687df9355c/codex-rs/state/src/runtime/queued_items.rs>、<https://github.com/openai/codex/blob/1b51f4c03bb2e82f76b79de2bccc83687df9355c/codex-rs/state/src/lib.rs#L132>
   - 存储错误映射：<https://github.com/openai/codex/blob/1b51f4c03bb2e82f76b79de2bccc83687df9355c/codex-rs/thread-store/src/queue_store.rs>
   - app-server 队列 RPC 与错误映射：<https://github.com/openai/codex/blob/1b51f4c03bb2e82f76b79de2bccc83687df9355c/codex-rs/app-server/src/request_processors/thread_queue_processor.rs>、<https://github.com/openai/codex/blob/1b51f4c03bb2e82f76b79de2bccc83687df9355c/codex-rs/app-server/src/error_code.rs>
   - `codex queue` CLI：<https://github.com/openai/codex/blob/1b51f4c03bb2e82f76b79de2bccc83687df9355c/codex-rs/cli/src/queue_cmd.rs>
   - TUI 队列 / steer 恢复：<https://github.com/openai/codex/blob/1b51f4c03bb2e82f76b79de2bccc83687df9355c/codex-rs/tui/src/chatwidget/input_queue.rs>、<https://github.com/openai/codex/blob/1b51f4c03bb2e82f76b79de2bccc83687df9355c/codex-rs/tui/src/chatwidget/input_restore.rs>、<https://github.com/openai/codex/blob/1b51f4c03bb2e82f76b79de2bccc83687df9355c/codex-rs/tui/src/chatwidget/provider_error.rs>
   - 云端客户端准入/幂等说明（参考）：<https://github.com/openai/codex/blob/1b51f4c03bb2e82f76b79de2bccc83687df9355c/codex-rs/cloud-client/README.md>
8. **OpenAI Codex Release rust-v0.166.0**（2026-10-29，`codex queue` 引入版本）：<https://github.com/openai/codex/releases/tag/rust-v0.166.0>。
9. **OpenHands 文档 · Send Message While Running**：<https://docs.openhands.dev/sdk/guides/convo-send-message-while-running.md>。
10. **OpenHands software-agent-sdk**，v1.73.1（2026-12-18）/ `main@4e5990987e4da6fad028d9f85552cbc078bc24bd`（2026-12-26）：<https://github.com/OpenHands/software-agent-sdk/blob/4e5990987e4da6fad028d9f85552cbc078bc24bd/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py>（`send_message`、`_inbox`、`_drain_inbox`、`_append_user_message`、`_released_state_lock_during_io`）。
11. **Cline**，`@cline/core` 0.2.3 / `main@9989d14323e87ca176c90916100e9437751b9129`（2026-12-16）：
    - 待发队列服务：<https://github.com/cline/cline/blob/9989d14323e87ca176c90916100e9437751b9129/sdk/packages/core/src/runtime/turn-queue/pending-prompt-service.ts>
    - 运行宿主（enqueue/drain/abort/steer）：<https://github.com/cline/cline/blob/9989d14323e87ca176c90916100e9437751b9129/sdk/packages/core/src/runtime/host/local-runtime-host.ts>
    - 会话类型（`pendingPrompts` 内存字段）：<https://github.com/cline/cline/blob/9989d14323e87ca176c90916100e9437751b9129/sdk/packages/core/src/types/session.ts>
    - 架构文档（Queue steering）：<https://github.com/cline/cline/blob/9989d14323e87ca176c90916100e9437751b9129/sdk/ARCHITECTURE.md>
    - 变更记录：<https://github.com/cline/cline/blob/9989d14323e87ca176c90916100e9437751b9129/CHANGELOG.md>（“Preserve prompts queued during a turn when that turn is interrupted…”）、<https://github.com/cline/cline/blob/9989d14323e87ca176c90916100e9437751b9129/apps/examples/desktop-app/CHANGELOG.md>（0.0.29、0.0.44）、<https://github.com/cline/cline/blob/9989d14323e87ca176c90916100e9437751b9129/apps/cli/CHANGELOG.md>
12. **Aider**，v0.86.0（2025-08-09）/ `main@5dc9490bb35f9729ef2c95d00a19ccd30c26339c`（2026-05-22）：
    - 对话循环与中断处理：<https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders/base_coder.py#L876-L940>、<https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders/base_coder.py#L1480-L1590>
    - 官方文档（Ctrl-C 中断、保留部分回复）：<https://aider.chat/docs/usage/commands.html>
13. **mini-harness 成员会话收件箱**：
    - PR #219（`feat(host): 成员会话收件箱——运行中成员收人话、轮末给 Lead 回执`，head `e8bf0d98ae6f9d085504075fed112a60187cd797`，base `exp/agent-team-0.1.5@360780c2`，open + draft）：<https://github.com/vincento666/mini-harness/pull/219>
    - PR #220（`test(host): 补成员收件箱判据——429/400、多轮回执、工具在途、回执唤醒`，head `7ab82c912512fb94b8c8b1345b24944c221fdc09`，base `change/member-session-inbox`，open + draft）：<https://github.com/vincento666/mini-harness/pull/220>
    - 相关文件（PR #219 head）：`src/mini_harness/session/host.py`（`HumanMessage`、`deliver_human_message`、`HostState.inboxes`）、`src/mini_harness/cli/host.py`（`_post_member_message`、429/400/404/202）、`src/mini_harness/loop/turn_loop.py`（`wait_team_message`、`run_session_env` 轮边界取件与回执）；base `exp/agent-team-0.1.5` 的 `src/mini_harness/tools/team_messaging.py`（`AGENT_INBOX_DEPTH = 64`、`TEAM_QUEUE_FULL`）。
