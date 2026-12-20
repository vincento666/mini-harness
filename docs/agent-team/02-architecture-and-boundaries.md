# 架构与边界：共享底座上的 Agent Team

**状态**：草案 v0.2 · 2026-12-17 起草 / 2026-12-18 入库并修订术语 · **实施基线** `integration/nightly-2026-12-18@24db8fe`（起草时为 `main@dd45448`）
**对应路线**：[01-roadmap.md](01-roadmap.md) · **待拍板项**：[03-decisions-and-risks.md](03-decisions-and-risks.md)

## 1. 设计原则

1. **一个运行时，两套策略面**：Team 不是独立 runtime，而是同一个 `SessionEnv` / `HostSession` / `EventLog` / 装配体系上的另一种委派策略与工具面（子会话没有独立 `SessionStream`；运行中活条目不是 `HostSession` 句柄）。普通 `subagent` 仍是默认、同步、one-shot 的工具调用。
2. **真相只在日志里**：会话树、roster、轻任务板、验收徽章都是日志/会话索引的只读派生投影；不建「提示词里的任务板」或旁路状态文件当真相。
3. **边界先于能力**：不新增 durable 事件（Phase 1–2）、不让父/Lead 模型回答审批、不把模型选择做成 router、不在首版引入 worktree。
4. **默认关、显式开、可回滚**：Team profile、模型白名单、审批上抛、worktree 均为 opt-in；关闭后回到基线。
5. **复用优先**：重写只发生在「普通 subagent 当前存在硬缺口」的地方（运行中登记、可见性、回执），不自造第二套循环或第二套 UI 状态机。

## 2. 目标架构

```mermaid
flowchart TB
  subgraph Shell["Web 壳（React，纯投影）"]
    LeadUI["Lead 会话 / 对话流"]
    TreeUI["会话树 / Team 面板 / 轻任务板"]
    MemberUI["成员会话只读直播（可打断）"]
    GateUI["验收徽章 / 证据视图"]
  end
  subgraph CP["控制面 minihns web"]
    API["/api/* 反代 + 鉴权（不持会话状态）"]
  end
  subgraph Host["Host 数据面（进程内）"]
    Reg["HostState：根会话登记 + 运行中子会话登记 / 配额"]
    Proj["只读投影：会话树 / roster / 轻任务板"]
    Team["TeamPolicy（opt-in，默认关）"]
    Gate["AcceptanceGate（Phase 3）"]
  end
  subgraph Core["共享内核（同一套 loop / 工具 / 围栏）"]
    Lead["Lead 根会话（SessionEnv）"]
    T1["Teammate 会话 A（SessionEnv，独立日志）"]
    T2["Teammate 会话 B（SessionEnv，独立日志）"]
    Sub["普通 subagent（one-shot、同步、默认不变）"]
    Log[("EventLog JSONL + SessionStream")]
  end
  LeadUI --> API --> Lead
  TreeUI --> API --> Proj
  MemberUI --> API --> T1
  GateUI --> API --> Gate
  Proj --- Reg
  Lead --> Team
  Team --> T1
  Team --> T2
  Lead --> Sub
  Lead --> Log
  T1 --> Log
  T2 --> Log
  Gate --> Log
```

**说明**：

- 成员与 Lead 之间没有独立消息总线或第二数据库：消息就是写进接收方会话日志的 `user/message`（`source.kind="agent"`，见 §6），从而天然可回放；宿主只持有投递队列等内存运行时状态。
- 子会话有自己的日志与流；父流**不**多路复用子流。Web 壳按 `seq` 分别订阅，再在视图层拼成会话树。
- 验证门是根/运行级的编排组件，读取同一日志与回执，不持有另一套会话运行时。
- **`TeamPolicy` 是会话级策略/组件**（见 §4 与 ADR-0051）；图中画在 Host 面只表示 roster 与成员状态的持有方是宿主，具体归属（Host 持有、`SessionComponents` 只读投影）由 `team-member-surface` 定案（评审 S-08）。

## 3. 普通 subagent 与 Team 成员的行为对照

| 维度 | 普通 subagent（默认，不变） | Team teammate（opt-in） |
| --- | --- | --- |
| 入口 | `subagent` 工具；父轮内同步 `await`，one-shot | Team preset 的 `team_*` 工具；Lead 创建/唤醒，可跨多轮保持 `idle` |
| 运行时 | 同一 `SessionEnv`，独立日志 | **同一** `SessionEnv`，独立日志；不是新 runtime |
| 深度 / 拓扑 | `MAX_DEPTH=1`，每父活跃 8 | 扁平 roster，仅 Lead 建直接成员；**成员不可再建成员**；`maxMembers` = 8（与每父额度同源，2026-12-20 裁定不抬） |
| 父/Lead 上下文 | 只拿到最终结果（`tool/result`） | 只拿到消息、完成通知、结构化回执；不自动灌入成员全过程 |
| 结果反馈 | 同步最终文本/回执 | `send_message` → Lead/成员；完成通知；轻任务板状态派生 |
| `ask_user` | 不可用（子会话无此工具） | 不可用（v1）；需要决策 → 给 Lead 发消息 → Lead 自己用 `ask_user` 问人 |
| 权限审批 | 审批门固定 `UNAVAILABLE` → `DENIED_BY_APPROVAL`；`auto` 且沙箱允许时不触发 | **同左**（v1 完全一致）；写入需部署显式 `--allow-auto-approval` + `workspace-write`/只读边界 + 写作用域租约 |
| 工具集 | 由 `[subagent]` preset 或继承父决定，只能部署配置 | 由 Team preset 决定；team 工具只在该 preset 出现 |
| 模型 | 继承父（目前 `[subagent]` preset 无模型字段） | Phase 3 可选：Team preset 静态绑定模型（白名单、默认关）；无 router/fallback |
| 生命周期 | 完成即结束、收尾登记索引 | 命名、跨轮存活（进程内）、可寻址；状态 `running / idle / ended`（复用读面已有三值，见 C-06）；仅 Lead 可打断 |
| Web 壳 | 会话树节点；Phase 1 起可点开运行中只读直播 | Team 面板 + roster + 轻任务板；点开成员实时只读轨迹；可打断 |

**为什么审批行为不分叉**：普通 subagent 与 teammate 都以「子会话没有直连人类的通道」为默认；所有人类批准只发生在根会话（Lead）的 UI，且由真人完成。后续若做 Claude Code 式的「teammate 权限提示显示在 Lead 会话里」，必须是 Phase 4 的 opt-in 策略：宿主路由到根会话 UI、真人一次性点击、无真人即拒绝，**Lead 模型永远不能代答**。

## 4. 分层补缺与重构清单

以下文件/层仅为落点参考（具体以 OpenSpec design 为准）。

| 层 / 位置 | 现状（`24db8fe`） | 要补 / 要重构的目标 | 复用 / 约束 |
| --- | --- | --- | --- |
| 委派内核 `session/delegation.py`、`tools/subagent.py` | `MAX_DEPTH=1`、每父 `MAX_ACTIVE_SUBAGENTS=8`；同步 `asyncio.shield(task)`；收尾才登记；结果是一段文本 + 结果词 | **不改变默认路径**；补齐：spawn 即登记回调、独立子配额、回执 schema；Team 策略单独承载异步/持久/消息/打断 | 复用 `SubagentPolicy` 与既有结果词映射；Team 是另一个策略实现/组合，不改普通包默认值；失败仍走既有词表，不静默 |
| 宿主 `session/host.py`、`cli/host.py` | `HostState.index` 只有收尾子会话；`MAX_SESSIONS=4` 管根会话；子会话无独立活句柄访问（1.1 只加只读活条目 `HostState.children`）；父 SSE 不转发子流 | 运行中子会话进 registry；独立只读事件访问（复用 `/sessions/{id}/events` 形状或仅加只读端点）；Team 端点为加法端点；`capabilities/features` 声明 `agent_team`（Phase 2 再加，1.1 已按 F6 不加键）；取消/退出清理 | 复用 `EventQueue`（1024）与现有鉴权/Origin/限流；**活条目不复用 `HostSession`**（1.1 design F2）；**不得把子帧塞进父 SSE**；子会话不占根 4 槽；查询列表与树投影分离，避免顶层侧栏被刷屏 |
| 轮循环 `loop/turn_loop.py` | 单轮内工具循环；`todo` 每轮清；goal 单目标；无消息边界投递 | 成员消息在**步/轮边界**投递；`wait_agent` 等显式等待；打断在边界或取消语义下生效；预算在轮/运行边界检查 | 不重写 turn_loop、不做 mid-step steer、不把消息当系统提示注入；状态变化只在边界发生，保证 `replay` 相等 |
| 组件 `components.py` | 已有 `SubagentPolicy`（E2）；`SessionComponents` 会话级装配、无热插拔（ADR-0051） | Team 策略作为会话级策略/组件装配；Phase 3 验收门组件；模型字段放配置不塞进工具参数 | 复用 session-scoped 装配与 `config_hash`；不做运行中热换 preset/模型；组件异常不崩 host |
| 事件/协议 `events/vocabulary.py`、宿主协议 | 协议 v1 冻结（ADR-0060）；词表无 `message/*`、`task/*`、`team/*`；模型真相 `model/request`（0065）；权限真相 `turn/start`（0067） | Phase 1–2 **零新 durable 事件**；成员消息复用 `user/message`（`source.kind="agent"`，D9 待确认）；Phase 3 任务账本若做，单独立 ADR 并协议 +1、壳 fail-loud | 新端点/字段/能力声明可加法演进；新事件等于破坏性升级，不能偷渡进旧事件类型或壳旁路 |
| 配置/装配 `config/`、`cli/` | `[subagent]` 只有 preset 白名单；无团队配置；`--allow-auto-approval` 宿主级开关 | 新增 Team profile（拟 `[team]`，**默认 `enabled=false`**）；Team preset 固定工具面/可选静态模型；预算上限 | 配置在装配期校验；未知 preset/模型即失败；不读取环境变量里的模型路由；权限启动期固定 |
| 围栏/权限 `tools/fences.py`、dispatch | 两轴：`sandbox` × `approval`；子代理 `sandbox` 只能收窄；`auto` 只取消问询；plan 模式硬拦 `write/edit/bash/subagent` | plan 拦截表补 `team_*`（D7）；Team 写作用域租约（同文件单写者）；审批门保持 `UNAVAILABLE`；不改 `auto` 语义 | 不改 `judge_fence` 基本判定；模型与权限解耦；`exit_plan_mode` 仍走真人审批；无 worktree 时靠租约防并发写冲突 |
| 验证 `verifier.py`、产品验收门 | `verifier.py` 是 E2 评测侧组件（不进 `SessionComponents`）；UAT 由独立代理跑（ADR-0050） | 新建产品验收门组件：独立 verifier preset/会话、代码层强制、证据回执；测试执行走受控检查缝（D10） | 复用 `VerificationOutcome` 形状与审批/UAT 的独立精神；不能把评测 runner 直接变产品门；verifier 无写工具、不能自批 |
| Web 壳 `shell/src` | 已有 `SubagentDirectory`（只列已收尾子会话只读）、会话流、权限 chip、通知、右栏 | Phase 1：会话树 + 运行中只读直播 + 停止；Phase 2：Team 面板/roster/轻任务板；Phase 3：验收徽章与证据 | 复用 `core` 纯投影层、现有 SSE/断线续读/事件投影、历史访问与权限文案；不把子流混进父流 reducer；未知协议 fail-loud 约定不破 |

## 5. 数据流与关键时序（Team MVP）

```
人 ──消息──▶ Lead(root session)
                 │  team_spawn(preset, task) ──▶ Host 登记运行中子会话 ──▶ Teammate 会话
                 │                                                   │
                 │◀── 完成通知 / send_message（user/message source=agent，步边界）
                 │                                                   │
                 ├── 轻任务板 = 从 session index + 子会话状态 + 回执派生（只读）
                 └── 人可在壳中点开 Teammate 会话（独立只读流）并打断
```

- **子会话生命周期**：`spawn → 登记（running）→ 事件落子日志 → idle/完成 → 状态更新 → 清理句柄`；父取消按既有 M12 语义传播到子会话，team 的 `interrupt_agent` 由 Lead 触发。
- **上下文隔离**：Lead 的上下文只追加消息/回执，不追加子会话 `model/*`、`tool/*` 或 delta；子会话的日志仍是自己的日志。
- **Web 壳投影**：每个节点的**过程状态**由 durable 事件折叠得出，不信任客户端计时器推断终态；**是否活着**（`running` / `idle`）以宿主注册表为准——1.1 的 `HostState.children` 已是这个分层，日志本身区分不了「idle」与「宿主崩了」。运行中子会话的 ephemeral 流只用于显示，不落日志、不参与 `seq`（1.1 已裁子会话不装 `SessionStream`，R-3）。

## 6. 协议与事件边界

**Phase 1–2（默认假设，D9 待确认）**

- 不新增任何 durable 事件类型；`protocol: 1` 保持不变。
- 成员→成员 / 成员→Lead 消息：写接收方日志的既有 `user/message`，payload 加法 `source.kind="agent"`、`from_session_id`（及可读发送者名）；发送方日志记录 `send_message` 的 `tool/call` + `tool/result`。若 design 检查发现 `user/message` 会破坏标题/队列/goal/审批语义，必须停止并立 ADR（可能协议 +1），**不得偷偷新造 `message/*` 或写旁路文件**。
- 完成通知同走该消息通道；`wait_agent` 只是等待而不是另一套事件。
- 运行中子会话可见性走既有事件/会话接口形状；新增只读端点属于「加法演进」，需在 `features`/capabilities 暴露能力，壳在旧 host 上优雅退化。
- 不把子会话帧混入父 SSE（避免事实上的 WebSocket mux）；父会话日志/seq 不受子会话影响。

**Phase 3（若上任务账本，D5）**

- 推荐 A：任务事件进根/团队日志（新增 durable 类型），必须 `protocol +1` + 新 ADR + 壳 fail-loud；需先定义并发 CAS、谁写日志、重放与旧客户端行为。
- C（旁路账本文件）只有在 A 被否决且能证明不制造第二真相源时才考虑；默认不推荐。
- 任何阶段都不把 `todo`（轮作用域）或 `goal`（单目标，ADR-0042）改造成任务板。

## 7. 任务板：三种真相源取舍

| 方案 | 说明 | 优点 | 代价 / 风险 | 路线位置 |
| --- | --- | --- | --- | --- |
| **B 会话派生轻板** | 每个委派/成员会话就是任务卡；状态由会话与回执派生，只读 | 零协议变更、零新事件、实现快、与「会话树」产品模型一致 | 不能自由建任务、认领、重开；任务生命周期依附会话 | **Phase 2 采用** |
| **A 日志内 durable 任务账本** | 新增 `task/*` 事件（根/团队日志），CAS 更新 | 单一真相源、可 replay、可审计、任务可独立于会话 | 协议破坏性升级 + 壳 fail-loud + 并发与日志归属设计复杂 | Phase 3 **触发后才做**（推荐若做） |
| **C 独立团队账本文件** | 单独 JSON/DB 文件管任务 | 不碰会话协议 | 第二真相源；恢复、回放、审计、并发一致性都要另造；容易漂移 | 不推荐默认 |

**进入 A 的触发条件**：真实使用中出现「任务跨轮未决且无活跃成员会话」「多成员抢同一任务」「任务需重开/释放」「验收状态需独立于会话生命周期」之一，并有可验证证据。否则保持 B，避免为「看起来像看板」而引入协议债。

## 8. 验证门（#2）的边界

- **独立上下文**：verifier 是全新会话/新上下文，不复用实现者上下文；工具面由部署 preset 固定，**无 write/edit/team_spawn 等写或编排工具**。
- **代码强制**：验收门在运行/任务收口处由代码判定，模型不能「说通过就通过」；无真人时不得静默通过；人工覆盖必须留原因与审计。
- **执行测试（D10）**：verifier 需要跑测试但不能改工作区。由于当前 `read-only` 会把 `bash` 判为变更工具，design 需二选一并验证：① 提供受控的 check-runner 缝（执行白名单检查命令，输出回执，不产生写权限）；② 给 verifier 独立的工具/沙箱配置并证明其不可改产物。不得直接给 verifier 写权限。
- **输出形状**：沿用 Phase 1 结构化回执：`pass` / `fail` / `needs_human` + 理由 + 证据路径/摘要；失败回 Lead 修复，修复-验收循环有上限（预算）。
- **不要混淆**：E2 `verifier.py`（评测侧 `Verifier`）与产品验收门不是同一组件；可共享 outcome 形状/检查执行思想，但不把评测 runner 塞进 `SessionComponents` 当作既成事实。

## 9. 模型分级：如何不变成 router

**硬边界（D4）**

1. **模型不进入工具参数**：`team_spawn` 等工具 schema 不接受 `model`/`tier`/`auto`；preset 名选择是唯一的模型相关入口，且只能选部署白名单里的整套 preset。
2. **静态查表**：仅部署配置 `[team.presets.<name>].model` 精确白名单，默认关闭；解析规则只有「preset 指定模型 → 否则继承父」；未知/未授权在装配或派发前显式失败。
3. **无自适应决策**：无按任务难度分类、无自动降级/升级、无失败换模型重试、无负载均衡、无 provider 切换。
4. **单一记录**：仍以 `model/request` 为每调用真相（ADR-0065）；不新增 `model/selected` 事件；preset 来源可从 `tool/call` 参数追溯。
5. **与权限/工具解耦**：模型只影响推理；不改沙箱、审批、工具表。验证器的只读来自其 preset 工具表与围栏，不来自「它是强模型」。

**命名纪律**：preset 用职责名（`verifier` / `explorer` / `implementer`），不用 `fast` / `cheap` / `strong`；避免把「选档位」写进提示词而诱发事实上的 router。

**反例（一律拒绝）**：按任务文本自动选模型；失败后自动换更强模型重试；`auto` 模型别名；工具暴露 `model` 参数；把「模型越强权限越大」写进 preset。

## 10. worktree / 文件隔离：代价与结论

- **代价与 `git worktree` 同级且更广**：每个成员需创建/清理独立工作目录与分支、处理分支名与冲突、合并/回滚、依赖缓存与 `.git/worktrees` 清理、崩溃/重启后的孤儿 worktree 回收；还要改会话工作区路径、工件只读端点根、权限边界、壳的路径展示，且对非 git 工作区不适用。
- **共享 checkout 的代价**：并发写会互相覆盖；但可用**写作用域租约/单写者**把风险降到可接受，且与 DSH Agent Team 的取舍一致（DSH 团队共享 checkout，写作用域只是 advisory）。
- **结论（D6）**：Phase 1–3 默认不做 worktree；首版用部署 preset 的只读/写工具面 + 写作用域租约 + 冲突显式失败。若未来出现真实「同文件并发写」需求，Phase 4 以 opt-in 引入，由宿主托管生命周期与清理，冲突合并仍由 Lead 负责；不让模型自己管 git worktree。

## 11. 可直接复用清单

| 可复用 | 用途 |
| --- | --- |
| `EventLog` + fold/replay + `SessionStream` | 会话树、消息、验收证据的唯一真相与断线续读 |
| `HostState` / `HostSession` / 审批门/问答门 / `SessionStream` 队列 | 运行中子会话登记、独立流、取消与超时语义（`UNAVAILABLE` 保持）；子会话只有只读活条目，没有这些句柄语义 |
| `SessionComponents` + `SubagentPolicy` + preset/白名单 + `config_hash` | 会话级 Team 策略/工具面/模型静态绑定；沿用 ADR-0051 无热插拔 |
| `select_permission` / `turn/start` 权限真相 / `judge_fence` | 不改两轴围栏；团队工具纳入 plan 拦截；`auto` 语义不变 |
| `model/request`（ADR-0065） | 模型分级的唯一调用真相，不新增事件 |
| Web 壳 `core` 投影、SSE 游标/断线续读、历史访问、通知与权限 UI | 会话树/Team 面板/验收徽章的投影基础；只加只读或加法能力 |
| `verifier.py` 的 `VerificationOutcome` 形状（仅形状） | 验收回执参考；产品门另建组件 |
| `docs/reference/dsh-subagent-design.md` | 设计参考，不照搬实验包默认关闭的 UI/工具名 |

## 12. 明确不做（架构级负清单）

- 不建第二套 `TeamSession` / `TeamLoop` / 独立消息总线。
- 不把子会话帧多路复用进父 SSE；不把子过程写进父日志/父上下文。
- 不让父/Lead 模型代答审批，不把 `ask_user` 给 teammate，不让 Lead 自动批计划。
- 不把 `todo`、`goal` 改造成跨轮任务账本；不在 Phase 1–2 新增 durable 事件。
- 不做模型 router/fallback/自动档位；不把权限和模型绑定。
- 不首版做 worktree、fork、嵌套团队、多用户/分布式、热插拔或插件热加载。
- 不把 DSH 的 experimental Agent Team 配置/UI 原样复制；**凡指不到 DSH 一手赋值点的形状，一律标为 mini 设计选择**，不写成 aligned（判据见下表与 `docs/verification/agent-team-dsh-parity-review.md`）。

### §12.1 三形状的一手归属（`fcc0ad46`）

| 形状 | DSH 一手（URL @ `fcc0ad46`） | mini（Phase 2） | 结论 |
| --- | --- | --- | --- |
| 共享底座（不建 `TeamSession` / `TeamLoop`） | `.agents/notes/implemented/architecture/2026-10-15-agent-teams-as-subagents.zh.md`：队友复用 subagent 运行时的身份、容量、冷恢复与结算，「独立 Team 成员列表重复了身份、创建恢复和释放职责」；Team 只提供任务工具与任务策略 | 同一 `AgentSession` / `SessionEnv` / `EventLog`，Team 是 opt-in 策略 | aligned（结构同向） |
| 扁平 roster | 没有独立名册：现行成员由 subagent 目录与 `listDescendants()` 派生，`TeamMemberSnapshot` 只供历史解码，历史名册不授予权限；`maxMembers` 配置项已被移除（`packages/team/agent-team/README.zh.md`） | 宿主进程内扁平 roster，「只读投影」，不跨重启 | simplified（**mini 设计选择**：DSH 已删独立名册；mini 保留一份只读投影，代价是不跨重启、重启后成员随 1.1 R-1 消失） |
| 消息在边界 | `docs/subsystems/subagent.zh.md`：成员消息写接收方的 `user/message`，只加 `source.kind='agent-message'` / `form:'relay'` / `senderSessionId`；运行中目标收 Steer，消息 durable | 复用 `user/message` + `source.kind='agent'`；只在轮边界投递，队列只在进程内 | 载体 aligned / 时机与持久性 simplified（**mini 设计选择**：不做 mid-step steer，代价是运行中无法改向、跨重启丢队列） |
| 任务板投影 | `docs/subsystems/agent-team.zh.md`：`TeamTaskSnapshot` 持久任务 DAG（`revision` CAS、`blockedBy`、`writeScopes`），根 Session 的 `agentTeam` 投影；`packages/team/agent-team/README.zh.md`：「Lead 日志拥有任务和子级目录事实」 | 会话树只读派生，没有任务实体、不新增 `task/*` 事件 | deferred（**mini 设计选择**：DSH 走 A 案，mini 走 B 案；触发条件与进入判据见 ADR-0073） |

口径：1.1 的 `-dsh-review.md` 已按同一标准重判——凡无一手赋值点的行写「mini 设计选择」，不再用 `aligned` 兜底。