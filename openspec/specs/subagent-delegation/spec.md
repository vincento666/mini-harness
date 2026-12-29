# subagent-delegation Specification

## Purpose
TBD - created by archiving change m12-subagent-delegation. Update Purpose after archive.

## Requirements

### Requirement: subagent 是 spawn 工具

系统 SHALL 提供 `subagent` 工具，参数至少 `task`（非空、自足提示词）、可选 `max_steps` / `sandbox` / `agent_preset`。`agent_preset` 只在部署配置了 `allowed_presets` 时出现，取值 SHALL 是该白名单的枚举（由 `SessionComponents.subagent.allowed_presets()` 提供）；它是**整套 preset 的选择**，模型 MUST NOT 在选中的 preset 内部再选择或排除单个工具。工具 MUST NOT 接受任意工具名列表（`tools` 参数已删除，见「子级工具集来自部署 preset」）。它 SHALL 创建一个独立子会话；MUST NOT 把父会话历史作为 seed（fork 不做）。结果 SHALL 是子会话最终文本（可含产物路径），MUST NOT 是子日志或完整过程。工具 MUST 只经 `SessionComponents.subagent.spawn` 执行委派，MUST NOT 直接读深度/容量常量、持有 preset 表或自行创建子会话。

#### Scenario: 子会话独立起步

- **WHEN** 父轮调用 `subagent(task="读 a.md 并总结")`
- **THEN** 子会话从空对话开始，有自己的 `session/start` 与日志

#### Scenario: 没有白名单时模型不能选 preset

- **WHEN** 部署只配了 `[subagent] preset`、没配 `allowed_presets`
- **THEN** 工具 schema 里没有 `agent_preset`，该次调用用的是配置的默认 preset

### Requirement: 父子日志只通过 tool 结果相连

父日志 SHALL 只有该调用的 `tool/call` 与 `tool/result`；MUST NOT 写入子会话的 `model/*`、`tool/*` 或 delta。子 `session/start` SHALL 带 `entry=subagent`、`parent_session_id`、`depth`；父结果 SHALL 能通过 `tool_call_id` 与子会话对上。

父结果 SHALL 另带一个**结构化回执**，落在同一条 `tool/result` 载荷的 `subagent` 键下（MUST NOT 新增事件类型、MUST NOT 进 `content`）。回执 SHALL 恰为八键：`receipt`、`child_session_id`、`status`、`stop_reason`、`turns`、`steps`、`duration_ms`、`failure_code`。`receipt` SHALL 恒为整数版本位（本版 `1`），只在加字段时递增，既有字段的语义 MUST NOT 改变。`child_session_id` SHALL 等于子日志 `session/start` 的 `session_id`；派发前即失败（深度 / 容量 / preset）时 SHALL 是空串、`stop_reason` SHALL 是 `null`。`turns` / `steps` SHALL 与子日志里 `turn/start` / `step/start` 的条数相等（与宿主两个里程表同一算法）；子日志读不出时两者 SHALL 是 `-1`，且委派本身 MUST NOT 因为回执而失败。回执 MUST NOT 包含工具入参、文件内容、环境变量或凭据。

模型可见的 `content` SHALL 按固定顺序分三段：结束摘要一句、最终文本（非空时前置 `子会话最后的文本：`，空时固定句「它没有留下收尾文本。」）、诊断（仅当 `stop_reason` 不是 `MODEL_COMPLETED` 且诊断非空时出现，且 MUST 与最终文本段分属不同行）。结果词（`OK` / `NETWORK_ERROR` / 既有失败词）MUST NOT 因本回执而改变。

**取消的父结果由取消兜底产生、不带回执**：父轮取消时那条 `tool/result` 由 `tools/dispatch.py` 的 `CancelledError` 兜底构造（`TOOL_CANCELLED`），`subagent` 工具没有机会产出回执；子会话的收尾原因（`aborted`）只留在子日志里，MUST NOT 为了补回执去改 `dispatch.py` 或回合主循环。

#### Scenario: 父日志没有子过程

- **WHEN** 子会话内部调用了两次工具并产生两条 `model/response`
- **THEN** 父日志仍只有一条 `subagent` 的 `tool/call` 和一条 `tool/result`

#### Scenario: 成功委派的回执与子日志对得上

- **WHEN** 一次 `subagent` 调用成功收尾
- **THEN** `tool/result.subagent` 恰为八键、`receipt == 1`，`child_session_id` 等于子日志 `session/start` 的 `session_id`，`stop_reason` 等于子日志最后一条 `turn/end` 的 `stop_reason`，`turns` / `steps` 分别等于子日志里 `turn/start` / `step/start` 的条数

#### Scenario: 派发前失败也有回执

- **WHEN** 调用因为超深度、超容量或未知 preset 在 `spawn` 之前被拒
- **THEN** `tool/result.subagent` 仍在，`child_session_id` 是空串、`stop_reason` 是 `null`、`turns` 与 `steps` 是 `-1`，`status` 与既有结果词一致

#### Scenario: 回执不因坏日志而失败

- **WHEN** 子会话跑完后子日志不可读
- **THEN** 委派仍按原结果词返回，回执的 `turns` 与 `steps` 是 `-1`，`content` 里没有异常栈

#### Scenario: 失败时诊断与最终文本分段

- **WHEN** 子会话因 provider 报错或围栏拒绝收尾，且它留下过最终文本
- **THEN** `content` 里「子会话最后的文本：」这一段与诊断段分属不同行，且诊断段只在非 `MODEL_COMPLETED` 时出现

#### Scenario: 取消的父结果不带回执

- **WHEN** 父轮在子会话执行期间取消
- **THEN** 父日志那条 `tool/result` 的 `outcome` 是 `TOOL_CANCELLED` 且没有 `subagent` 键，子会话日志以 `aborted` 收尾

### Requirement: 深度与容量是结果词

`maxDepth` 默认 1（0 禁止委派）；`maxActiveSubagents` 默认每父会话 8。这两个默认值 SHALL 由 `SubagentPolicy` 的实现持有；`subagent` 工具 MUST NOT 直接读模块常量。超限 SHALL 返回 `DEPTH_EXCEEDED` / `ACTIVATION_LIMIT_REACHED`，作为 `tool/result` 的结果，MUST NOT 抛异常打断父步。替换策略 MAY 改变限额或拒绝派发，但 MUST NOT 改变这两个结果词。

#### Scenario: 深度超限

- **WHEN** 子会话在 `maxDepth=1` 下再调 `subagent`
- **THEN** 结果是 `DEPTH_EXCEEDED`，父步继续

#### Scenario: 策略拥有限额

- **WHEN** 测试注入一个限额为 0（或 1）的 `SubagentPolicy`
- **THEN** 该会话的 `subagent` 调用按策略返回 `DEPTH_EXCEEDED`（或 `ACTIVATION_LIMIT_REACHED`），默认实现的 1 / 8 不受影响

### Requirement: 子会话不继承 approval 放行

子会话 SHALL 继承档位/边界；approval 问人时 MUST 返回 `UNAVAILABLE`，MUST NOT 由父代答或自动放行。结果词为 `DENIED_BY_APPROVAL` 或现有审批结果。

子会话的运行时上下文 SHALL 带一条委派声明：权限范围在启动时固定、需要审批的操作会被自动拒绝、不要重试被拒绝的操作、把限制写进回复交给发起委派的代理。声明进受保护头部（`session/start.payload.delegated`），因此 `replay` 重算的是同一份头部。

#### Scenario: 子会话问人不可用

- **WHEN** 子会话的工具需要 approval
- **THEN** 门返回 `UNAVAILABLE`，不阻塞等待父；父拿到的那条 `tool/result` 也是 `DENIED_BY_APPROVAL`（带围栏码与子会话最后的文本）

#### Scenario: 子会话被告知权限固定

- **WHEN** 子会话装配上下文
- **THEN** 受保护头部里有委派声明；根会话的头部里没有

### Requirement: subagent 同批真并发

`subagent` SHALL 标为 `parallel` 类别；同一批多个调用 SHALL 并发执行，结果按完成顺序落盘。子会话内部仍受自己的工具并发与 `max_steps` 约束。

#### Scenario: 两个子代理并发

- **WHEN** 同一批声明两个 `subagent`
- **THEN** 两者并行，wall-clock 小于串行基线；父日志两条结果

### Requirement: 取消传播到子会话

父轮取消 SHALL 传播到该轮派生且仍在跑的子会话；子会话 SHALL 按 ABORTED 收尾，已完成结果保留。父 MUST NOT 留下孤儿任务。

#### Scenario: 父取消子收尾

- **WHEN** 父轮在子代理运行中取消
- **THEN** 子日志有 ABORTED 收尾，父取消照常返回

### Requirement: Host 视图带父子字段

Host 的 `GET /sessions` / `GET /sessions/{id}` 视图 SHALL 带 `parent_session_id`（根为空/null）与 `depth`；MUST NOT 转发子事件到父 SSE 流。

#### Scenario: 父视图多两个字段

- **WHEN** 查询一个由 subagent 创建的子会话
- **THEN** view 有 parent_session_id 与 depth，父 SSE 流不含子事件

### Requirement: 子级工具集来自部署 preset

子代理的工具集与 persona SHALL 来自部署配置的 preset，而不是父模型的参数；解析与编译 SHALL 由 `SubagentPolicy` 的实现负责。解析顺序 SHALL 是：模型给的 `agent_preset`（仅白名单暴露时）→ 配置的 `subagent.preset` → 父会话当前的组合。三步都没有时，子会话 SHALL 继承父的工具表、派发照常（MUST NOT 因为没有 preset 而失败）。

选中的 preset 的工具集 SHALL 从内置工具目录取，MUST NOT 被父会话的局部工具表收窄（「不导入父方的 Agent 局部工具限制」）；preset 里出现内置目录之外的名字 SHALL 在配置校验期报错。工具是能力而非授权：子会话继承的档位/边界/审批照常生效。未知或已被移除的 preset id SHALL 使该次调用返回 `TOOL_ARGS_INVALID`，MUST NOT 创建子会话。子 `session/start.payload` SHALL 记 `preset`（选中的 id；继承父组合时不写），`tools` SHALL 记实际生效的工具名。

preset 可选带一段 `persona`（字符串）。选中的 preset 有 persona 时，子 `session/start.payload.preset_persona` SHALL 记这段文本，且受保护头部 SHALL 含它（排在委派声明之后、追加文本之前）；没有 persona 时 payload 与头部都不出现。preset 的技能层 SHALL 由 `SessionComponents.skill.scoped` 派生，父子快照 MUST 同源。

#### Scenario: 无配置时继承父组合

- **WHEN** 配置文件没有 `[subagent]` 段
- **THEN** 子会话的 `tools` 与父会话一致，派发照常

#### Scenario: 默认 preset 决定子会话的工具表

- **WHEN** 配置 `[subagent] preset = "reader"`，`reader.tools = ["read", "glob"]`
- **THEN** 子会话的工具表恰是 `read` 与 `glob`；子会话调用 `bash` 得到 `UNKNOWN_TOOL`

#### Scenario: preset 可以给出父会话没有的工具

- **WHEN** 父会话的 `tools` 白名单只有 `["read"]`，子 preset 的 `tools` 是 `["read", "bash"]`
- **THEN** 子会话的工具表含 `bash`（工具面独立于父的局部限制）；若子会话的沙箱是 `read-only`，bash 的调用在围栏处被拒

#### Scenario: 白名单决定模型能选什么

- **WHEN** 配置 `allowed_presets = ["reader", "writer"]`
- **THEN** 工具 schema 的 `agent_preset` 枚举恰是这两个 id；传第三个 id 不会进入执行

#### Scenario: 未知 preset 是结果

- **WHEN** 默认 preset 指向一个配置里不存在的 id
- **THEN** 结果是 `TOOL_ARGS_INVALID`，不创建子会话日志

#### Scenario: preset 记录进子日志

- **WHEN** 子会话用 `writer` preset 启动
- **THEN** 它的 `session/start.payload.preset` 是 `"writer"`，`tools` 是实际生效的工具名

#### Scenario: persona 进子会话头部

- **WHEN** `[subagent.presets.writer] persona = "你是一位严格的评审者。"`
- **THEN** 子 `session/start.payload.preset_persona` 是这段文本，受保护头部里也有它

### Requirement: spawn 生命周期由 SubagentPolicy 拥有

`SessionComponents.subagent` SHALL 提供 `info`、`allowed_presets()` 与 `async spawn(request, parent, *, parent_tool_call_id)`，返回结构化 `SubagentOutcome`。策略 SHALL 负责：深度与容量判定、preset 解析、persona、技能层派生、子 `SessionEnv` 与子日志创建、等待与取消桥、最终文本读取、子会话收尾与宿主登记。`subagent` 工具 SHALL 只负责参数校验与把 `SubagentOutcome.status` 映射为既有结果词，MUST NOT 自行创建子会话或改变结果词表。

`SubagentOutcome.status` 到结果词的映射 MUST 恰为：`ok` → `OK`、`invalid_args` → `TOOL_ARGS_INVALID`、`denied_by_approval` → `DENIED_BY_APPROVAL`、`denied_by_fence` → `DENIED_BY_FENCE`、`io_failed` → `TOOL_IO_FAILED`、`depth_exceeded` → `DEPTH_EXCEEDED`、`activation_limit` → `ACTIVATION_LIMIT_REACHED`。沙箱请求宽于父、未知或已移除的 preset MUST 由策略返回 `invalid_args`，MUST NOT 创建子会话。无会话运行时的直接派发 MUST 由工具在任何策略调用之前返回 `TOOL_IO_FAILED`（MUST NOT 抛 `AttributeError`）。`ok` 但子会话没有最终文本时，策略 MUST 带 `stop_reason` 返回，工具文案 MUST 仍为「子会话 {id} 结束（{stop_reason}），没有最终文本」。

子日志 MUST 仍由 `EventLog` 创建（不变量 A）；父日志 MUST 仍只有一对 `tool/call` + `tool/result`，MUST NOT 写入子会话的 `model/*`、`tool/*` 或 delta。子 `session/start` SHALL 仍带 `entry=subagent`、`parent_session_id`、`depth`；父结果 SHALL 能通过 `tool_call_id` 与子会话对上。`DEFAULT_COMPONENTS` 的 `subagent/none` SHALL 拒绝派发（返回 `TOOL_IO_FAILED`），只用于未装配子代理策略的组合；生产装配 SHALL 注入默认实现。

#### Scenario: 默认策略与改动前逐点一致

- **WHEN** 不配置 `[subagent]`，父会话派一个子代理
- **THEN** 子会话的 `session/start`（entry / parent_session_id / depth / tools / skills）、父日志的一对 tool 记录与最终文本都与改动前逐点一致

#### Scenario: 替换策略改变派发结果

- **WHEN** 测试注入一个 `spawn` 直接返回哨兵 `ok`、不创建子会话的 `SubagentPolicy`
- **THEN** `subagent` 的 `tool/result` 是 `OK` 且正文为哨兵文本，父日志仍只有一对 tool 记录，磁盘上没有新的子日志

#### Scenario: 结果词表不随策略改变

- **WHEN** 测试注入的 `spawn` 返回 `denied_by_fence` / `io_failed` / `depth_exceeded` / `activation_limit`
- **THEN** 工具分别映射为 `DENIED_BY_FENCE` / `TOOL_IO_FAILED` / `DEPTH_EXCEEDED` / `ACTIVATION_LIMIT_REACHED`，没有新结果词

#### Scenario: 沙箱放宽与未知 preset 是 invalid_args

- **WHEN** 子会话请求的 `sandbox` 比父会话宽，或选中的 preset 在运行期解析不到
- **THEN** `subagent` 的 `tool/result` 是 `TOOL_ARGS_INVALID`，不创建子会话日志

#### Scenario: 无最终文本仍带停止原因

- **WHEN** 子会话以 `MAX_STEPS` 收尾且没有最终文本
- **THEN** 父的 `tool/result` 仍是 `OK`，文案含「结束（MAX_STEPS）」与「没有最终文本」

#### Scenario: 无会话运行时是结果词

- **WHEN** 在没有 `SessionEnv` 的派发上下文里直接调用 `subagent`
- **THEN** 结果是 `TOOL_IO_FAILED`「当前派发上下文没有会话运行时」，不抛异常

#### Scenario: 未装配策略不可派发

- **WHEN** 裸测试组合使用 `DEFAULT_COMPONENTS`（`subagent/none`）调用 `subagent`
- **THEN** 结果是 `TOOL_IO_FAILED`，不创建子日志

### Requirement: Team 成员只由 Lead 经 team_spawn 创建

Team 成员 SHALL 只由具备 Team 通道的 Lead 会话经 `team_spawn(name, task, preset?)` 创建；`preset` SHALL 取既有的 `[subagent]` 部署白名单（`allowed_presets`）里的 id，`name` SHALL 匹配 `^[a-z][a-z0-9_-]{0,31}$`。创建 SHALL 在 spawn 之前对同一 `roster_root` 的活条目查重，并 SHALL 消费宿主登记函数的返回值：登记失败时 MUST 取消该子会话并等其收尾，结果词 `TEAM_NAME_TAKEN`，MUST NOT 留下「未登记而仍在运行」的子会话。`team_spawn` MUST NOT 接受模型、工具名或沙箱参数。

#### Scenario: 建成一个可见成员

- **WHEN** Lead 调 `team_spawn(name="scout", task="读 AGENTS.md 首段", preset="explorer")`
- **THEN** 该调用返回成功，`GET /sessions` 立刻有一条 `status == "running"`、`depth == 1`、`parent_session_id` 是 Lead 的条目，`list_agents` 能按名字列出它

#### Scenario: 重名不产生任何东西

- **WHEN** 同一 roster 里已有 `scout`，再 `team_spawn(name="scout", …)`
- **THEN** 结果是 `TEAM_NAME_TAKEN`，没有新的子会话日志、没有新条目、第一个成员的状态与日志都不变

#### Scenario: 登记兜底不留半登记

- **WHEN** 宿主登记函数在 spawn 之后返回假（竞态兜底路径）
- **THEN** 该子会话被取消并收尾，`team_spawn` 返回 `TEAM_NAME_TAKEN`，列表里没有 `running` 残留

#### Scenario: 成员不能建成员

- **WHEN** 一个成员在自己的轮里调 `team_spawn`
- **THEN** 结果是 `DEPTH_EXCEEDED`，不创建子日志

### Requirement: 成员额度消费委派上限

`team_spawn` 与 roster 读面 SHALL 以 `MAX_MEMBERS` 为成员上限，该常量 MUST 引用 `MAX_ACTIVE_SUBAGENTS` 而不是字面量；成员 SHALL 计入同一份活跃计数，`list_agents` SHALL 报告同一个 `max_members`。第 9 个并发成员 SHALL 返回既有 `ACTIVATION_LIMIT_REACHED`，MUST NOT 产生条目、MUST NOT 留下 `running` 残留。本要求 MUST NOT 新增 `[team] max_members` 配置项、MUST NOT 新增独立于委派额度的计数器、MUST NOT 抬高 ADR-0036 的默认值。

#### Scenario: 第 9 个成员被拒

- **WHEN** 同一 Lead 已有 8 个并发成员，再调 `team_spawn`
- **THEN** 结果是 `ACTIVATION_LIMIT_REACHED`，不产生条目，列表里没有第 9 个 `running`

#### Scenario: 上限是同一个数

- **WHEN** 把 `MAX_ACTIVE_SUBAGENTS` 改成 2（测试注入）后连派 3 个成员
- **THEN** 第 3 个被拒，`MAX_MEMBERS` 跟着变，证明产品读的是常量而不是字面量

#### Scenario: 两套入口共用额度

- **WHEN** 一个 Lead 已有 7 个并发普通 subagent，再派 2 个成员
- **THEN** 第 8 个成功、第 9 个返回 `ACTIVATION_LIMIT_REACHED`

#### Scenario: 读面报告同一个上限

- **WHEN** Lead 调 `list_agents`
- **THEN** 结果的 `meta.max_members` 等于 `MAX_MEMBERS`（与策略的 `max_active` 同一个数）

### Requirement: 成员在轮之间停在 idle 并等消息

成员一轮收尾后 SHALL 留在活条目里、`status` 为 `idle`，并在轮边界阻塞等待 Inbox 消息；收到消息 SHALL 开新轮并回到 `running`。等待 MUST 发生在轮边界（MUST NOT 在工具执行中插入消息），`cancel` 已置位时 MUST NOT 等待。`TEAM_BUDGET_EXCEEDED` MUST 按停轮理由收尾，MUST NOT 被当成「还能等下一条消息」。`team_stop(name)` SHALL 取消该成员并等其 `session/end` 后返回。`wait_agent` 对 `idle` 成员 SHALL 立即返回。等待的上限由「成员的空闲上限」规定（默认 `0` = 关闭）。

#### Scenario: idle 可观察

- **WHEN** 成员的一轮收尾而 Inbox 为空
- **THEN** `GET /sessions` 里该成员 `status == "idle"`，条目仍在，日志末条是 `turn/end`

#### Scenario: 消息把成员唤醒

- **WHEN** 一个 `idle` 成员收到一条团队消息
- **THEN** 它开新轮、`status` 回到 `running`，`turns` 比之前多 1，消息在 `turn/start` 之后落账

#### Scenario: 预算熔断不被存活循环吞掉

- **WHEN** 成员因 `TEAM_BUDGET_EXCEEDED` 收尾
- **THEN** 它不再开新轮（`turns` 不增），会话以同词 `session/end` 收尾

#### Scenario: 显式停止后状态收敛

- **WHEN** 对一个 `idle` 成员调 `team_stop`
- **THEN** 返回时该成员已是 `ended`（活条目消失、索引里有），没有 `running` 残留

### Requirement: 根会话收尾回收其 roster

根会话 `session/end` 时，宿主 SHALL 取消其 `roster_root` 名下仍活着的全部成员并等它们收尾，MUST NOT 留下 `running` 残留或孤儿任务。回收路径 SHALL 是这四条：`team_stop`、根会话收尾、宿主退出、以及配置了空闲上限时成员自己按上限收尾。系统 MUST NOT 用后台定时器扫描并回收 `idle` 成员：上限只在成员自己的等待循环里生效，关闭时（默认 `0`）不存在任何回收者。

#### Scenario: 根收尾带走成员

- **WHEN** Lead 带着 2 个 `idle` 成员收尾
- **THEN** 这两个成员都变 `ended`，列表里没有 `running` 残留

#### Scenario: 空闲不随时间改变状态

- **WHEN** 一个成员停在 `idle`，没有配置空闲上限，两次查询之间没有消息、没有停止调用
- **THEN** 两次查询的 `status` 都是 `idle`、条目数相同、子日志没有新增记录

#### Scenario: 上限不是后台定时器

- **WHEN** 配置了空闲上限且成员已因超时收尾
- **THEN** 回收发生在该成员自己的会话协程里：`session/end` 只出现一次、`stop_reason` 沿用最后一轮，且没有出现额外的事件类型或读面键

### Requirement: 完成通知走同一通道且按 roster 名字寻址

成员一轮或一次运行收尾时，宿主 SHALL 经既有 `user/message` 事件（`source.kind="agent"`、`from_name` 为成员 roster 名字）给 Lead 发一条完成通知，Lead MUST NOT 需要轮询才知道成员已收尾。正文 SHALL 含 `status`（最后一条 `turn/end` 或 `session/end` 的 `stop_reason` 是 `MODEL_COMPLETED` 时取 `ok`，否则 `failed`）与成员最后一段正文（截断到 600 字符，无正文时用固定句）：两项都从成员日志读，回执 MUST 保持八键、MUST NOT 为此新增 `summary` 键。通知 SHALL 在摘除该成员活登记之前发出。`wait_agent` SHALL 只等接收方本轮收尾、不写记录；目标按 roster 名字或 `session_id` 解析，都不可达时是 `TEAM_TARGET_UNKNOWN` 且不落账；成员 MUST NOT 创建成员。

#### Scenario: 成员收尾通知 Lead

- **WHEN** 一个成员跑完一轮并收尾
- **THEN** Lead 的下一个轮边界能看到一条 `source.kind == "agent"` 的完成通知，正文含该成员的 `status` 与它最后一段正文

#### Scenario: 没有收尾正文也发通知

- **WHEN** 一个成员的日志里没有带正文的 `model/response` 就收尾了
- **THEN** 通知正文用固定句而不是空串，Lead 仍能在自己的下一个轮边界看到它

#### Scenario: 未知目标不落账

- **WHEN** `send_message` 的目标名字与 `session_id` 都不存在
- **THEN** 结果词是 `TEAM_TARGET_UNKNOWN`，收发双方日志都不新增记录

#### Scenario: 成员不能建成员

- **WHEN** 一个成员尝试创建另一个成员
- **THEN** 结果是既有的 `DEPTH_EXCEEDED`，不产生新会话

### Requirement: 成员的空闲上限

成员的轮边界等待 SHALL 有一个可配的存活上限 `[team] idle_timeout_seconds`（浮点秒，**默认 `0`**）。`0` MUST 表示关闭：等待退化为「直到消息、取消或预算熔断」，与加这个上限之前逐点等价。

非 `0` 时，成员在轮边界等消息超过该时长 SHALL 按**它最后一轮自己的** `stop_reason` 收尾，走既有的 `break` → `session/end` 路径；MUST NOT 新增 `stop_reason` 词、MUST NOT 新增事件类型、MUST NOT 补第二次 `session/end`。

上限的判定 SHALL 用单调时钟的死线，MUST NOT 用轮询次数推算。取件 SHALL 先于死线判定，取消位 SHALL 先于两者判定。

#### Scenario: 上限到点后成员自己收尾

- **WHEN** 配置了 `[team] idle_timeout_seconds = N`（`N > 0`），成员的一轮收尾后 Inbox 一直为空
- **THEN** 超过 `N` 之后它写出 `session/end`，`stop_reason` 等于它最后一轮 `turn/end` 的 `stop_reason`；活条目被摘除、额度归还、Lead 收到一条完成通知

#### Scenario: 上限默认关闭

- **WHEN** 配置里没有 `idle_timeout_seconds`（或写成 `0`），成员的一轮收尾后 Inbox 一直为空
- **THEN** 在一段远大于轮询步长的静默窗口内，该成员仍 `idle`、子日志没有新增记录、条目仍在

#### Scenario: 上限到达之前有消息就不回收

- **WHEN** 成员停在 `idle`，在 `N` 之内收到一条团队消息
- **THEN** 它开新轮（`turn/start` 计数 +1）、子日志没有 `session/end`，条目仍在

#### Scenario: 取消优先且收尾唯一

- **WHEN** 上限与取消位几乎同时成立（`N` 很小、成员停在 `idle` 时置取消位）
- **THEN** 成员按取消路径收尾：`session/end` 恰一条，`stop_reason` 仍是它最后一轮 `turn/end` 的 `stop_reason`，与 `team_stop` 对 `idle` 成员的收尾逐字段同形

### Requirement: 重启后 roster 只认活表

宿主重启后，`HostState.children` 与各接收方的 Inbox 都是空的进程内表：系统 MUST NOT 从磁盘索引、成员日志或 `session/start` 重建 roster 或消息队列（ADR-0071 / ADR-0072）。已收尾成员 SHALL 只以「已结束会话」的身份出现在 `GET /sessions`；宿主对根会话的 roster 查询（`roster_of` 与 `list_agents`）SHALL 为空；`list_agents` SHALL 返回空列表且 `meta.max_members` SHALL 仍等于 `MAX_MEMBERS`；`send_message` 对旧成员名或旧成员 id SHALL 返回 `TEAM_TARGET_UNKNOWN`。重启 MUST NOT 改变成员的日志内容、`status` 或父链三键。

#### Scenario: 重启后 roster 为空

- **WHEN** 根会话带已收尾成员，宿主重启后查询该根会话的 roster，并 `GET /sessions` 读列表
- **THEN** roster 为空；成员条目仍是 `status == "ended"`，父链三键不变

#### Scenario: 重启后 list_agents 是空表但上限仍在

- **WHEN** 重启后对一个活根会话调 `list_agents`
- **THEN** 结果是 `{"agents": [], "max_members": 8}`，`max_members` 与 `MAX_MEMBERS` 相等

#### Scenario: 旧成员名不可寻址

- **WHEN** 重启后对一个活根会话调 `send_message(to=<旧成员名>)`
- **THEN** 结果词是 `TEAM_TARGET_UNKNOWN`，没有新的子会话、没有新的 `user/message`

#### Scenario: 重启不改成员日志

- **WHEN** 重启前后各读一次成员日志
- **THEN** 记录条数、`seq` 与每条记录的 `type` / payload 逐条相等（重启只重扫索引，不写盘）

### Requirement: 取消与收尾共用一份 roster 筛选

「一个根会话名下的成员」SHALL 只有一个谓词：活登记表 `HostState.children` 里 `entry.roster_root == root_session_id` 的条目。取消面（`cancel_session` 的级联）与收尾面（根会话收尾 / `DELETE`）SHALL 用同一份筛选，MUST NOT 另写近似条件。

取消面 SHALL 只置取消位（同步、不等待、不摘条目）；收尾面 SHALL 置位并等待成员收尾，等待上限是 `MEMBER_STOP_TIMEOUT_SECONDS`。

收尾面拿不到根会话句柄时，SHALL 只给成员置取消位后立即返回：MUST NOT 抛异常、MUST NOT 等待、MUST NOT 跳过置位。

`interrupt_agent` 的单目标语义 SHALL 不变：它只命中发送方 roster 里的那一个目标，MUST NOT 扩散到队友。

#### Scenario: 根句柄缺失时只置位即返回

- **WHEN** 活登记表里有某根会话的成员，但 `state.sessions` 里没有该根的句柄，直接调用收尾面
- **THEN** 不抛异常；这些成员的取消位都为真；函数在远小于 `MEMBER_STOP_TIMEOUT_SECONDS` 的时间内返回

#### Scenario: 打断单目标不扩散

- **WHEN** 一个根会话名下有三个正在跑的成员，`interrupt_agent` 只指向中间那个
- **THEN** 只有目标按取消路径收尾；另外两个的 `status` 与子日志 `last_seq` 都不变，子日志没有新增 `session/end`

### Requirement: 成员收尾口径

成员的收尾事实 SHALL 只有一张 `stop_reason → status` 表；收尾通知与结构化回执 MUST 由同一函数取值，`status` 逐字相等。通知正文 SHALL 为 `成员 {name} 收尾：status={status}；stop_reason={reason}；{text}`，其中 `reason` 取子日志最后一条 `turn/end` / `session/end` 的原词（表外词原样带出），`{text}` 取最后一条非摘要 `model/response` 的正文并截断到 600 字符。`status` MUST 限既有八词，表外任意词（含空串）落 `io_failed`；一个成员一次收尾 SHALL 只产生一条通知，批量时条数 MUST 等于收尾成员数；通知 MUST NOT 写任何日志；MUST NOT 新增 status 词、`stop_reason` 词、回执第九键或 `user/message` 载荷键。

#### Scenario: 五种收尾词各自可分辨

- **WHEN** 一个成员的子日志末条收尾词分别是 `MODEL_COMPLETED` / `TEAM_BUDGET_EXCEEDED` / `PROVIDER_ERROR` / `FENCE_DENIED` / `ABORTED`
- **THEN** 通知正文的 `status=` 依次是 `ok` / `io_failed` / `io_failed` / `denied_by_fence` / `io_failed`，且与同一 `stop_reason` 下 `subagent` 回执的 `status` 逐字相等

#### Scenario: 取消不被读成完成

- **WHEN** 成员的收尾词是 `ABORTED`（Lead 的轮被取消导致成员级联取消）
- **THEN** 通知的 `status` 不是 `ok`，正文含 `stop_reason=ABORTED`，日志与回执键集不变

#### Scenario: 未识别词不冒充完成

- **WHEN** 成员的收尾词是词表外的自造字符串
- **THEN** 通知的 `status` 不是 `ok`，正文含该原词（`stop_reason=<原词>`），不变形、不报错

#### Scenario: 每个成员恰一条

- **WHEN** 一个成员收尾，之后同一个收尾回调被再调一次
- **THEN** Lead 的日志里该成员的 `user/message` 恰一条，Inbox 深度 0（已被轮边界取走）

#### Scenario: 批量不丢不重

- **WHEN** 两个成员同时按末轮 `MODEL_COMPLETED` 收尾（空闲回收的收尾形状）
- **THEN** Lead 收到两条通知，一条一个成员、`from_name` 各不相同、没有重复；两条的 `status` 都是 `ok`

#### Scenario: 通知不写日志

- **WHEN** 收尾通知发出
- **THEN** 成员子日志的字节与 `last_seq` 完全不变，Lead 日志只多一条 `user/message`（`source.kind=agent`）

#### Scenario: 根已收尾时不补发

- **WHEN** 根会话已经 `ended`，此时某个成员才收尾
- **THEN** `notify_lead` 不抛异常、投递结果是 `TEAM_TARGET_UNKNOWN`、根日志 `last_seq` 不变

#### Scenario: 正文上限只截结论文本

- **WHEN** 成员最后的模型响应是 2000 字符
- **THEN** 正文里 summary 段不超过 600 字符且是原文前缀，`status=` 与 `stop_reason=` 两段完整不被截断

### Requirement: 收尾口径的边界与已知代价

空闲上限回收 SHALL 沿用成员末轮的 `stop_reason`（BL-03），MUST NOT 为回收新增 `stop_reason` 词：被回收的成员通知因此读成 `status=ok`，与正常完成在词面上不可区分，这是本 change 明示接受的代价。`ABORTED` SHALL 落 `io_failed`，MUST NOT 为取消新增独立 status 词；该词在回执面同样落 `io_failed`（同一张表），结果词取既有映射里的 `TOOL_IO_FAILED`，取消的子会话仍然 MUST NOT 产出结构化回执。

#### Scenario: 空闲回收的通知形状

- **WHEN** 成员因空闲上限收尾（末轮 `stop_reason` 是 `MODEL_COMPLETED`）
- **THEN** 通知的 `status` 是 `ok`、`stop_reason` 是 `MODEL_COMPLETED`，日志里没有新的 `stop_reason` 词

#### Scenario: 取消的父结果不带回执、也不读成完成

- **WHEN** 父会话取消一个成员或子代理，子日志写出 `session/end(ABORTED)`
- **THEN** 成员收尾通知的 `status` 是 `io_failed` 且正文含 `stop_reason=ABORTED`；`subagent` 那条 `tool/result` 仍没有 `subagent` 键，结果词是既有映射里的 `TOOL_IO_FAILED`（MUST NOT 新造取消专用词）
