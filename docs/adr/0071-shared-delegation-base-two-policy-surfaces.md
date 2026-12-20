---
status: accepted（2026-12-18，Phase 1.1 `subagent-live-registration` 按此实施：成对宿主回调 + 进程内活登记，`protocol` 仍 1）
---

# 共享委派底座，两套策略面

普通 subagent 与 Team 成员共用同一 `AgentSession` / `SessionEnv` / `EventLog` / 装配体系与同一套结果词；两者的差异只由会话级 `SubagentPolicy` 的实现承载——`DefaultSubagentPolicy` 保持同步 one-shot（父轮 `asyncio.shield` 等待、只回最终结果），Team 策略是同一底座上的 opt-in 实现，默认关。为此把 `DelegationState` 的宿主回调补成**成对的两个**（spawn 成功 / 收尾）：两者都只是通知，不改 spawn 的同步等待、不改结果形状、不改任何默认值。禁止第二套 `TeamSession` / `TeamLoop` / 独立消息总线，也禁止运行中换策略。

**Considered Options**：① 新建 `TeamSession` / `TeamLoop` —— 否，会复制生命周期、权限、日志与 UI 投影四份语义，A/F 两条不变量各多一个实现点；② 把 `subagent` 直接改成异步可续聊 —— 否，那是在改默认契约（ADR-0036 的父轮同步），Team 能力不该靠推翻普通路径获得；③ 用工具参数选策略 —— 否，模型自选执行策略就是隐藏路由，与 ADR-0037「工具面作者是部署」相抵；④ 在既有 `DelegationState` 上加成对的宿主回调 —— 是，唯一新增面是一个通知缝。

**Consequences**：没有 `[team]` 配置时行为必须与 0.1.5 线基线 `change/turn-viewport-and-rate@c3cf1ce` 逐点等价，七缝既有判据全绿即判据；两个策略面的差异只允许出现在策略实现与其暴露的工具面里，不得渗进 `turn_loop`；代价是 `DelegationState` 多一个回调，宿主回调 MUST NOT 抛异常打断父轮（沿用 `on_child_finished` 的 `suppress` 口径），且 spawn 与收尾两条路径必须成对，漏一侧就是活登记泄漏；本 ADR 只立结构，Team 策略的 roster / 消息 / 状态词另见 ADR-0072 与 Phase 2 的 change。

**已知代价（运行中子会话的可发现性，2026-12-18 裁定）**：运行中子会话只登记在宿主**进程内存**里，不写 `subagent/catalog` 之类的父日志 durable 事实，`protocol` 保持 `1`。代价是宿主被硬杀时正在跑的子会话不闭合、重启后 `_scan_session_index` 不收它，**那次子会话在重启后完全不可见**（既不在列表也不在详情）。DSH 用父日志的 `subagent/catalog` 事实换取重启后可发现（`packages/subagent/subagent/README.zh.md` @ `fcc0ad46`），mini 不照做，因为那等于新增 durable 事件类型、`protocol` +1。

**再议触发条件（任一成立、且有可验证证据时才另立 ADR，并 `protocol` +1）**：① 出现「重启后必须继续或审计那次运行中子会话」的真实需求；② Team 成员需要跨重启存活；③ 要做冷恢复（`teammate-cold-resume`，P4-3）。其中 ③ 的**前置**是把 DSH `subagent/descriptor` 的等价物（子会话身份 + 装配参数的可持久形状；DSH 侧是版本 3 的 `subagent/descriptor` 会话事件，`packages/subagent/subagent/src/descriptor.ts` @ `fcc0ad46`）先写进 ADR 与规格，与 `docs/agent-team/04-phase4-exit-criteria.md` 的 P4-3① 同一判据；不在 Phase 1 顺手改。

**一手复核（2026-12-21，C-09）**：71-1「成对」在 DSH 侧有显式赋值点（`docs/subsystems/subagent.zh.md` @ `fcc0ad46` 的 `subagent/start`「Paired with `subagent/end`」+ `subagent/catalog` 在创建时写一次）；71-2「共享底座、无第二套 TeamSession」由 `.agents/notes/implemented/architecture/2026-10-15-agent-teams-as-subagents.zh.md` @ `fcc0ad46` 直接支撑（「队友已经使用子代理运行时…独立 Team 成员列表重复了…」）；71-3 由 `deferred` 改判 **aligned**（`2026-10-20-session-team-mode.zh.md` + `packages/team/agent-team/README.zh.md`：新 Session 默认关闭、根 Session 保存选择）；「两套策略面由 `SubagentPolicy` 承载」是 **mini 设计选择**（DSH 用独立 Team 领域包 + 条件工具，不是策略对象）。逐条出处见 `docs/verification/agent-team-dsh-parity-review.md`。
