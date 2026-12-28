# mini-harness Agent Team 迭代路线（Web 壳支持）

**状态**：草案 v0.2 · 2026-12-17 起草 / 2026-12-18 入库并修订术语 · **实施基线** `integration/nightly-2026-12-18@24db8fe`（起草时为 `main@dd45448`）
**前置文档**：[README](README.md) · [架构与边界](02-architecture-and-boundaries.md) · [决策与风险](03-decisions-and-risks.md)
**口径**：本文每个阶段由若干 OpenSpec change 构成，仍走 `propose → 人审 → apply → 两轴 code-review → 真实端点 / UAT / 变异 / Learning Gate → sync/archive` 的既有流程；本文给的「退出判据」是验收口径，不是任务清单。**所有 change 名都是拟定名。**

## 1. 目标与产品模型

**总目标**：让 Web 壳里的主会话能够作为 Lead，把任务委派给一组命名、可见、可打断的 teammate；成员与 Lead 共享同一套会话、日志、工具围栏与验收机制，同时**不改变普通 `subagent` 的默认契约、不引入第二套运行时、不把审批或模型选择变成隐藏路由**。

**三个产品模型的落位（不再摇摆）**

| 模型 | 定位 | 落在哪一阶段 |
| --- | --- | --- |
| **#1 DSH Agent Team 内核派：会话树 + 轻任务板** | **主产品模型**。同一会话树里，Lead 是根会话，teammate 是命名子会话；轻任务板是会话树/委派状态的投影。 | Phase 1 打底，Phase 2 形成完整 MVP |
| **#2 独立验证门** | **#1 的内置验证层，而不是另起产品**。验证器作为独立 preset/会话运行，验收门在代码层对任务或运行收口生效。 | Phase 3 |
| **#3 常驻主对话 + 工位面板** | 留给 Web 壳下一形态，不在这次团队 MVP 范围内；只有 #1+#2 稳定、有真实使用证据后再单独立项。 | Phase 4（另轨） |

**全局不变量（每个 change 都要过）**

1. **普通 subagent 不变**：无 `[team]` 启用时，普通 subagent 仍是同步、one-shot、父日志只有 `tool/call` + `tool/result`、审批门 `UNAVAILABLE`、`sandbox` 只能收窄（ADR-0036/0037）。
2. **单一真相源**：新状态只能落会话事件日志，或明确是只读派生投影；禁止提示词里的任务板、旁路 JSON 充当真相。
3. **协议边界**：Phase 1–2 不新增 durable 事件类型、不改宿主协议 v1（ADR-0060）；只加端点/字段/能力声明；任何新增 durable 事件必须新 ADR、协议 +1、壳 fail-loud。
4. **权限边界**：子代理/成员审批默认 `UNAVAILABLE`；绝不出现「父/Lead 模型代答」；`approval=auto` 只是不问人，不放大沙箱；plan 模式硬拦写与团队编排。
5. **默认关闭 + 可回滚**：Team 策略、模型白名单、后续审批上抛、worktree 全部 opt-in；关掉开关后行为与基线等价。
6. **不做 router**：模型只是部署 preset 的静态属性，不是运行时按任务挑出来的决策。

## 2. 需要补 / 重构的内容总览

| 层 | 现状（`24db8fe`） | 目标（Team 完成后） | 详见 |
| --- | --- | --- | --- |
| 委派内核 / 组件 | `subagent` 同步阻塞，`MAX_DEPTH=1`、每父 8；`SubagentPolicy` 已组件化 | 保留普通 one-shot；新增 Team 策略面（opt-in）；异步/消息/打断只是 Team 策略，不渗进普通 subagent | 架构 §3 |
| 会话注册表 / Host | 子会话**收尾才** `register_child_session`，运行中不在 `HostState.index` / `GET /sessions` | spawn 即登记运行中子会话；会话树可查；独立配额；取消/退出无孤儿；不占顶层 `MAX_SESSIONS=4` | 架构 §4 |
| 子会话可见性 / 流 | 父流不含子流；壳的 `SubagentDirectory` 只能看已收尾子会话 | 子会话独立只读活流；壳可点开运行中子会话、看过程、停止；**不**把子帧混进父 SSE | 架构 §4 |
| 团队编排 / 工具 | 无 roster / 消息 / team 工具 | Team profile（默认关）：Lead 建/停 teammate，扁平 roster，消息在步边界投递，团队工具只由 preset 暴露 | 架构 §5 |
| 任务板 / 状态 | `todo` 轮作用域；`goal` 单目标；无 task 实体 | Phase 2：轻任务板＝会话树派生投影；Phase 3（有触发才做）：显式任务账本 | 架构 §7 |
| 验证门 | `verifier.py` 是 E2 评测侧组件，不是产品验收门 | 独立 verifier preset + 代码强制的验收门 + 证据回执；不回写实现、不自审 | 架构 §8 |
| 模型 / 预算 | 普通 subagent 继承父模型；无团队预算 | Team preset 可静态绑定模型（白名单、默认关）；无 fallback、无 router；运行级预算/熔断 | 架构 §6 |
| Web 壳 | 会话流、权限 chip、子代理目录（只读已收尾） | 会话树；Team 面板 + roster + 轻任务板；打开运行中成员会话；Phase 3 任务/验收视图 | 本文 §3–§6 |

## 3. 总体路线

```mermaid
flowchart LR
  P0["Phase 0<br/>决策/ADR 扩闸"] --> P1["Phase 1<br/>会话树底座<br/>运行中可见 + 独立流 + 回执"]
  P1 --> P2["Phase 2<br/>Team MVP<br/>共享底座 + 策略面 + 轻任务板"]
  P2 --> P3["Phase 3<br/>信任层<br/>验证门 + 可选账本 + 静态模型分级"]
  P3 -. "稳定后另轨" .-> P4["Phase 4<br/>Web 壳下一形态<br/>常驻主对话 + 工位面板"]
  P2 -. "条件触发" .-> T["team-task-ledger<br/>(D5 决策门)"]
  T --> P3
```

| 阶段 | 目的 | 拟立 change | Web 壳交付 | 决策门 |
| --- | --- | --- | --- | --- |
| **Phase 0** | 把讨论收敛成人类拍板与 ADR 草案，防止边写边改约 | 无代码 change；先立 ADR 草案 | 无 | D1–D11 |
| **Phase 1** | 让子会话在运行中可见、可看、可停；结构化回执 | `subagent-live-registration` · `subagent-live-visibility` · `subagent-structured-receipt` · `subagent-live-control`（「停」的承载者）· `subagent-live-entry-shape`（条目形状） | 会话树；点开运行中子会话只读直播；停止子会话 | D1 |
| **Phase 2** | 共享底座上的 Team MVP：成员条目、消息、预算刹车、轻任务板 | `team-member-surface`（C-06）· `agent-team-policy-and-roster`（C-10）· `agent-team-messaging`（C-07）· `agent-team-budget-and-limits`（C-08）· `shell-agent-team-mvp`（C-11） | Team 面板、roster、轻任务板、打开成员会话 | D3、D7、D9、D11 |
| **Phase 3** | 让团队结果可信：验证门、静态模型分级；账本按需 | `agent-verification-gate` · `team-model-tiering` · `team-task-ledger`（条件项） | 验收徽章/证据；若上账本则任务板可操作 | D4、D5、D10 |
| **Phase 4** | Web 壳下一形态与 opt-in 增强 | `shell-agent-workbench`（另轨）及独立 ADR 项 | 常驻主对话 + 工位面板 | D2、D6 |
| **支撑轨 · ACP 外部成员**（另轨，见 [05](05-acp-external-member.md)） | 让外部 ACP 进程承载的只读成员进 roster；只依赖 Phase 1 与 C-06 / C-07 / C-10，不依赖 C-11 与 Phase 3，也不阻塞它们 | `acp-external-member-anchor`（M0）· M1 三支 · `acp-member-backend-spi` → `acp-member-team-tools`（M2a）；M3 按需 | **冻结**：`shell-acp-member-surface`（M2b）等 UI 解冻后再做 | A1–A13（均未拍板） |

---

## 4. 分阶段详细路线

### Phase 0 — 决策与扩闸（不写代码）

**目标**：在动任何代码前把 D1–D11 与已触到的历史决策冲突处理掉，避免「先写再补 ADR」。

**交付**

- 本目录三份文档经用户拍板；未拍板项保持「待确认」，不进入 change。
- ADR 草案（已落为 ADR-0071–0073，在 `exp/agent-team-0.1.5`；基线 `24db8fe` 上最新是 ADR-0070）：
  - 共享委派底座与双策略面（普通 one-shot 默认 + Team opt-in）——对应 D1/D3；
  - 团队消息载体与日志真相（D9）；
  - 若 Phase 3 要立任务账本：另立协议/任务账本 ADR（D5）。
- 明确写入 `docs/analysis-harness-gap-decisions-2026-12-01.html` 的 deferred 决策：哪些被重开、重开的最小范围是什么；不能默默绕过 D8。

**退出判据**：D1–D11 有明确结论；用户同意「Phase 1–2 不新增 durable 事件、不改 protocol 1」这条底线；Phase 1 的 change 可以进入 propose。

**明确不做**：不提前写 Team 代码；不为了赶 Phase 2 先把事件词表或协议改掉。

---

### Phase 1 — 会话树底座（P0，不含 Team）

**目标**：先把现在最影响 Web 壳体验的洞补上——**运行中的子会话不在宿主里、看不到、停不了，父壳只能等收尾后看见一行**。Phase 1 完成后的 Web 壳已经有真正的「会话树 + 子会话直播」，但还没有 Team 语义。

#### 1.1 `subagent-live-registration`（运行中登记 + 会话树元数据）

- **补什么**：在子会话 spawn 成功时就登记进宿主的可查询集合，而不是收尾才登记；子会话条目回传 `parent_session_id` / `depth` / 父 `tool_call_id` 与运行状态；宿主用一个**只读活条目**（`HostState.children`）定位它——不是 `HostSession` 句柄（1.1 design F2）。
- **目标**：`GET /sessions` 与 `GET /sessions/{id}` 在子会话**运行中**就能看到它；根会话的 `MAX_SESSIONS=4` 不被子会话消耗（保持既有「根 4 / 每根 8 活子代理」的口径），不加独立配额（宿主级上界 4×8 不可达，见 Phase 0 R-5）；父取消、子完成、宿主退出都不留 `running` 残留或错误状态。
- **复用**：`HostState.index`、`HostState.children`（运行中活条目）、`EventLog`；子会话没有 `SessionStream`，不新建会话类型。
- **退出判据**：派发子会话后、完成前即可从宿主查询到；取消/收尾后状态收敛；已有 `subagent` 契约测试全绿；无新 durable 事件，`protocol: 1`。

#### 1.2 `subagent-live-visibility`（子会话独立只读活流 + 壳可打开查看）

- **补什么**：为子会话提供独立的只读事件访问（复用现有 `/sessions/{id}/events` 的帧形状与 `seq` 语义，或只加只读端点；二选一由 design 定）；已完成子会话继续走历史访问。**不把子会话帧多路复用进父会话 SSE**。既有 `/events` 与 `/history/events` 都不接受运行中子会话，所以这是加法能力而不是复用。
- **目标**：Web 壳可以把现有 `SubagentDirectory` 升级成会话树：运行中子会话可点开看 durable 过程（只读；子会话没有 `SessionStream`，1.1 的 R-3 已裁为只播 durable），可看到状态；可停止（取消能力由 Phase 1.4 `subagent-live-control` 提供，既有的 `POST /sessions/{id}/cancel` 只认根会话）；子会话的流不会进父会话上下文，也不改父会话的 `seq`。
- **退出判据**：运行中子会话直播从 `seq` 正确回放；父 SSE 帧序列与基线逐帧不变；已收尾子会话历史可读；无新 durable 事件；`replay` 相等；壳门禁全绿。

#### 1.3 `subagent-structured-receipt`（结构化回执）

- **补什么**：把子会话给父的结果从「一段文本」扩为带结构化字段的回执：`status`（至少 `completed` / `blocked` / `needs_decision` / `failed` / `cancelled`）、`summary`、`artifacts`、`evidence`（可选）、`next_action`（可选）。失败/围栏/取消的既有结果词保持不变，回执只是补充。
- **目标**：Lead 与 Web 壳都能稳定消费；壳的轻任务板/树节点可直接显示「完成 / 需决策 / 阻塞 / 失败」；旧日志与旧测试不破坏。
- **边界**：回执字段是既有 `tool/result` 载荷的加法，不引入新事件类型；若 design 发现必须改事件 schema，则停下走 ADR，而不是兼容层打补丁。
- **退出判据**：旧结果文本仍可读；结构化字段可被壳解析；错误映射不回归；`replay` 相等。

**Phase 1 明确不做**：Team roster、消息、task 实体、验证门、模型分级、审批向上透传、worktree。

---

### Phase 2 — Team MVP（P1，共享底座 + Team 策略）

**目标**：在不复制运行时的前提下，让顶层会话可以作为 Lead 组织一个**扁平、命名、跨轮存活、可交互**的 teammate 组（「存活」指宿主进程内，重启后不保留，见 R-1）；Web 壳交付可用的 Team 面板与轻任务板。**这是「Web 壳有 agent 团队功能」的最小完整形态。**

#### 2.1 `agent-team-policy-and-roster`（C-10：Team profile + 生命周期）与 `team-member-surface`（C-06：成员条目 + 归属）

> **2026-12-20 拆分**：条目形状、三态、名字与 roster 归属由 C-06 承载（只碰宿主数据面）；Team 开关、preset、`team_*` 工具、跨轮唤醒与 `idle` 回收由 C-10 承载。C-06 已 propose，C-10 只记录已批准范围。

- **产品形状**：
  - Team 模式由部署/会话创建显式启用，**默认关闭**；关闭时与基线等价。
  - 启用后，顶层会话成为 Lead；teammate 是同一 `SessionEnv` 底座上的命名子会话（独立日志、独立上下文）；roster 扁平、不可嵌套（仅 Lead 创建/打断直接 teammate，队友不能再创建队友）。
  - 拟定默认上限：`maxMembers` **8**（与既有「每父 8 个活跃子代理」同一个额度，2026-12-20 已裁定不突破 ADR-0036 默认，不另计）、`maxPendingMessagesPerMember` 64、`maxMessageBytes` 64K；状态覆盖 `running` / `idle` / `ended`（直接复用读面已有的三个值）；状态派生与 roster 归属由 `team-member-surface`（C-06）定案。
  - 成员命名在**同一宿主进程内**不复用（进程重启后成员本就不存在，见 R-1）；成员只允许 Lead 创建/打断。
- **工具面**：team 会话的工具表由部署 preset 决定；Team 工具只在 team preset 中出现；普通 `subagent` 是否同时暴露由 preset 决定，默认不把两套「建子代理」控制面同时暴露给模型。
- **权限（不放开）**：teammate 继承沙箱/审批模式语义，审批门仍是 `UNAVAILABLE`；v1 **不支持**成员 `ask_user`、**不支持** Lead 模型代答；需要写操作时由部署显式给 `--allow-auto-approval` + `workspace-write` 与带写工具的 preset，并通过写作用域租约限制并发写；plan 模式下 `team_*` 与 `subagent` 一样被 `DENIED_BY_PLAN`（D7）。
- **组件化**：在 E2 `SubagentPolicy` 附近扩展/组合出 Team 策略（具体是扩展接口还是并列协议由 design 定），但必须复用同一 `SessionEnv`、`EventLog`、装配；成员控制面**不复用** `HostSession`（1.1 的活条目刻意不是句柄，见评审 B-02；C-06 的结论是宿主持有成员条目与 roster，策略与壳只读投影）；**不得新建 TeamLoop / TeamSession 副本**；不热插拔（ADR-0051）。
- **退出判据**：开关关闭零回归；Lead 可建两个并发 teammate，各自独立日志；只能在 team preset 看见 team 工具；嵌套创建被拒为结果词；plan 模式拦截；审批门仍不可用；无新 durable 事件、`protocol: 1`。

#### 2.2 `agent-team-messaging`（C-07：成员与 Lead 的消息、等待、打断）

- **工具/语义**（名称以 design 为准）：`send_message`、`list_agents`、`wait_agent`、`interrupt_agent`；Lead 可创建/打断，成员可向 Lead 或任意成员发消息（消息者可寻址，不暴露为全局工具）。
- **投递规则**：消息在**轮边界**投递，不在工具执行中或步中途插入（v1 不做 mid-step steer）；`running` 成员排队到本轮收尾，`idle` 成员被唤醒起点新轮；队列持久性当前仅承诺宿主进程内，跨重启恢复若需要须另裁（D9）。C-07 的规格把「步边界」收敛为「轮边界」，因为 `run_turn` 一轮只收一条开启输入。
- **日志载体（D9 已拍板，ADR-0072 `accepted`）**：入站消息复用既有 `user/message` 事件，payload 加法带 `source.kind="agent"`、`from_session_id` / 发送者名字；**不新增 `message/*` durable 事件**。C-07 的规格同时钉住四处消费者与两条纪律（只经接收方 `EventLog`、只在轮边界落账）；若仍发现语义冲突，停下来立 ADR 走 protocol 2，不能私下加事件。
- **完成通知**：成员轮次收尾时生成结构化回执/通知给 Lead（同一消息通道，`user/message(agent)`），Lead 不必轮询；`wait_agent` 用于显式等待。Lead 的上下文里只进消息/回执，不自动灌入成员完整过程。
- **退出判据**：A 发 B 的消息在 B 的下一边界可见且 `replay` 一致；运行中 `interrupt` 使成员收尾且不留下孤儿；成员无法嵌套建成员；无新 durable 事件、`protocol: 1`；是否允许「人直接向 teammate 发消息」由本 change 或 Phase 4 单独定，若做走同一消息通道，不另开旁路。

#### 2.3 `shell-agent-team-mvp`（C-11：Web 壳 Team 面板 + 轻任务板）

- **壳交付**：
  - 启用 Team 的根会话显示 Lead/团队标识与 roster（名字、角色/preset、状态、最近活动、权限档位）；
  - **轻任务板 v1 = 会话树派生投影**：每个 teammate/委派会话就是一行/一张卡，状态来自会话状态与结构化回执；**不是**可自由建任务的持久账本；
  - 点成员打开其会话：实时只读轨迹（Phase 1 能力）＋输入框（是否可发消息按 2.2 决定）；支持打断/停止；Lead 的会话仍照常是主对话；
  - host 未启用 Team 时界面完全回退到既有无 Team 形态；未知帧仍按壳既有 fail-loud/忽略约定处理。
- **退出判据**：Web 壳能看 roster、轻任务板、点开运行中成员直播；状态与宿主日志一致；壳门禁（vitest / typecheck / E2E / 边界扫描）全绿；`protocol: 1`。

**Phase 2 明确不做**：可自由创建/领取/重开的持久任务账本（D5 未裁）；验证门（Phase 3）；模型分级（Phase 3）；审批上抛 UI；worktree；fork；嵌套团队。**预算/熔断不再排到 Phase 3**：它是 C-08，Phase 2 末必须到位（评审 B-04：先放开并发、后装刹车是反的）。

---

### Phase 3 — 信任层：验证门 + 静态模型分级 + 可选任务账本（P1/P2）

**目标**：把「Lead 说什么就是什么」升级为**可独立验证的团队**；同时把模型层严格限制在静态配置里。Phase 3 之后才是可对外称「产品级 Agent Team」的阶段。

#### 3.1 `agent-verification-gate`（内置验证层，#2）

- **定位**：作为 #1 的内置验收层，而非另起产品。实现 **独立 verifier preset/会话**：全新上下文、由部署 preset 固定工具面、**无写工具、不可修改实现产物**；由代码层门禁在任务/运行收口处强制执行。
- **验收输入/输出**：输入为验收标准 + 待验产物/证据；输出至少 `pass` / `fail` / `needs_human`、理由、证据路径/摘要（复用 Phase 1 回执形状）；失败回到 Lead 修复，修复-验收循环设上限；无真人时不得自动通过。
- **关键设计点（D10）**：当前 `read-only` 沙箱会把 `bash` 判为不可写，但验证通常需要跑测试——design 必须显式解决：走受控 `CommandRunner`/检查缝执行只读检查，还是给 verifier 单独的沙箱/工具面；不能靠给 verifier 写权限图省事。不能拿 E2 评测侧 `verifier.py` 直接冒充产品验收门；可复用其 outcome 形状与检查执行思想。
- **防自审**：实现者与验证者不得是同一会话上下文；验收门在代码层判，不靠提示词；人工覆盖必须留原因与日志。
- **Web 壳**：任务/会话级验收徽章（通过/失败/需人判断）、可展开证据、失败后的修复状态。
- **退出判据**：同一输入 replay 一致；作者会话不能给自己签发 pass；验证器无写工具；超时/不可用不误判通过；无新 durable 事件（若必须，走 ADR）。

#### 3.2 `team-task-ledger`（**条件项**，D5 决策门）

- **触发条件**：Phase 2 的会话树轻板无法表达真实需求——例如多个未决任务需要跨轮保留、成员 claim/冲突、任务可重开/释放、验收状态需要独立于会话生命周期。**没有触发证据就不做。**
- **方案（三选一，必须先 ADR）**：
  - **A（推荐若触发）**：在根/团队会话日志新增 durable 任务事件，协议 +1、壳 fail-loud；单一真相源、可 replay、审计完整；代价是协议破坏性升级与所有客户端的升级成本。
  - **B（已在 Phase 2 做了）**：继续只读派生视图，不引入任务实体；能看不能自由管理。
  - **C（不推荐默认）**：单独团队账本文件；避开协议变更，但制造第二真相源，与「日志即真相」冲突，需额外一致性/恢复/审计设计。
- **能力（若 A）**：任务创建、分配/认领、完成、重开、释放、owner、revision CAS、上限（如 256）；只有 Lead 分配/重开，成员可 claim/complete 自己的；任务板成为可操作的一等公民。
- **退出判据**：协议升级有 ADR、壳 fail-loud；并发 claim 的 CAS 冲突可解释；replay 一致；旧 v1 客户端表现为明确不兼容。

#### 3.3 `team-model-tiering`（静态模型分级）

> **口径变更（2026-12-20）**：预算与熔断已前移到 Phase 2 的 C-08 `agent-team-budget-and-limits`（D11 已拍板：结果词进 `stop_reason` 词表）。本节只剩模型分级，change id 相应改为 `team-model-tiering`。

- **模型分级（必须按 D4 的五条硬边界）**：
  - 仅部署配置 `[team.presets.<name>].model` 静态绑定 + 精确白名单，默认关闭；工具 schema **不接受** `model` / `tier` / `auto`；
  - preset 按职责命名（`verifier` / `explorer` / `implementer`），不按价格档位命名；
  - 无选择函数、无 fallback、无按难度升级/降级、无负载均衡；解析不到就显式失败；
  - 仍以 `model/request` 为每调用模型真相（ADR-0065），不加 `model/selected` 事件；
  - 模型与权限/工具解耦：模型强不强不改变沙箱/审批/工具。
- **预算与熔断**：已移出本节，见 Phase 2 的 C-08（`agent-team-budget-and-limits`）与 D11；本节不再重复定义 `TEAM_BUDGET_EXCEEDED`。
- **Web 壳**：preset/成员显示实际生效模型（来自 `model/request`），不做「智能选模型」按钮。
- **退出判据**：工具 schema 无模型字段；改 preset 的 model 不改变任何其他行为；无 fallback 代码路径；`model/request` 可解释每次调用。

---

### Phase 4 — Web 壳下一形态与 opt-in 增强（P2/后置）

**目标**：在 #1+#2 稳定后，再演进到 #3「常驻主对话 + 工位面板」；同时评估是否引入需要改权限/隔离语义的增强。**全部独立 ADR，不进 Phase 1–3。**

- `shell-agent-workbench`：常驻主对话（AI Chief 式）+ 工位面板；这属于 Web 壳形态演进，不应反向污染内核的普通 subagent 契约。
  - **壳目标形态（R-UI-19，2026-12-28）**：融合原型见 [prototype-agent-team-schedule-2026-12-24.html](../prototype-agent-team-schedule-2026-12-24.html)，融合范围＝壳右栏「日程」面板 + 主区「日程助手」视图 + 内部 Schedule API / SSE `schedule/changed` / `schedule_*` 工具；契约与拆分见 [08-schedule-fusion-contract.md](08-schedule-fusion-contract.md)。UI 仍按 12-21 决策挂起，不阻塞 exp。
- **opt-in 增强（每项单独 ADR）**：
  - `approval_escalation=surface_to_root_ui`：teammate 审批请求由宿主呈现在 Lead 会话 UI，由**真人**一次性批准；无真人/超时即拒绝；Lead 模型永不代答（学 Claude Code teammate 的呈现方式，不学「Lead 自动批计划」）。
  - 人直接与 teammate 对话、teammate 冷恢复（inactive → running）：需先解决会话准入、idle 回收、消息持久化与配额。
  - worktree / 文件隔离：opt-in、宿主托管生命周期、清理与冲突归 Lead；不在 MVP 默认开启（理由见架构 §9）。
  - 更深层嵌套、fork、自动路由：默认拒绝，需独立提案。

---

## 5. Web 壳交付路线（按用户可见能力汇总）

| 阶段 | 壳上新增 | 用户可理解的心智 | 不出现的东西 |
| --- | --- | --- | --- |
| Phase 1 | 会话树；运行中子会话直播；停止 | 「主会话派出去的子任务，我可以点开看它正在干什么」 | 还不是团队；没有共享任务板 |
| Phase 2 | Team 标识、roster、轻任务板（会话派生）、打开成员会话、打断 | 「Lead 带着几个有名有姓的队友，我能看见谁在跑谁卡住」 | 没有可自由建任务/认领的账本；没有自动批计划 |
| Phase 3 | 验收徽章与证据；模型/预算状态；若上账本则任务板可操作 | 「团队交付有独立验收；模型与花费看得见」 | 没有自动选模型/自动升级模型；验收不能自己给自己过 |
| Phase 4 | 常驻主对话 + 工位面板；opt-in 审批 UI、直接对话、worktree | 「像一个常驻主管 + 工位」 | 不做多用户/分布式（仍按现有不排期决策） |

## 6. 每阶段完成判据与验证方式

每件 change 仍按仓库既有「三半」验收：mock 四道门禁（pytest / 覆盖率 / mypy --strict / ruff）＋真实端点一次＋独立 UAT；并附加以下**跨阶段不变量判据**（写入每个 change 的验收表）：

- 普通 subagent 的既有判据全部保持；关闭 Team 配置时行为与 `24db8fe` 基线一致。
- Phase 1–2：`protocol: 1`、事件词表无新增 durable type、壳对旧日志可回放、`replay` 逐点相等。
- 父会话日志没有子会话的 `model/*` / `tool/*` / delta；父 SSE 不转发子流。
- 子/成员审批门 `UNAVAILABLE` 判据保留；`approval=auto` 不能绕过沙箱；plan 模式拦截团队工具。
- 运行中子会话在宿主可查；取消/收尾/宿主退出无孤儿；配额超限是结果词且可解释。
- 模型分级项：工具 schema 无 `model` 字段；无 fallback 分支；`model/request` 记录完整。
- 壳门禁（typecheck / vitest / E2E / 边界扫描）与 `openspec validate --all --strict` 通过。

**建议的验证顺序**：先 mock 全链路（含旧 subagent 回归）→ 用例证明「无新增事件/协议不变」→ 真实端点跑 Lead+2 成员的小任务 → 独立 UAT 跑 Web 壳路径 → 变异测试（确认每个护栏可红）→ Learning Gate。