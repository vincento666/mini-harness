---
status: proposed
---

# 共享委派底座，两套策略面

普通 subagent 与 Team 成员共用同一 `AgentSession` / `SessionEnv` / `EventLog` / 装配体系与同一套结果词；两者的差异只由会话级 `SubagentPolicy` 的实现承载——`DefaultSubagentPolicy` 保持同步 one-shot（父轮 `asyncio.shield` 等待、只回最终结果），Team 策略是同一底座上的 opt-in 实现，默认关。为此把 `DelegationState` 的宿主回调补成**成对的两个**（spawn 成功 / 收尾）：两者都只是通知，不改 spawn 的同步等待、不改结果形状、不改任何默认值。禁止第二套 `TeamSession` / `TeamLoop` / 独立消息总线，也禁止运行中换策略。

**Considered Options**：① 新建 `TeamSession` / `TeamLoop` —— 否，会复制生命周期、权限、日志与 UI 投影四份语义，A/F 两条不变量各多一个实现点；② 把 `subagent` 直接改成异步可续聊 —— 否，那是在改默认契约（ADR-0036 的父轮同步），Team 能力不该靠推翻普通路径获得；③ 用工具参数选策略 —— 否，模型自选执行策略就是隐藏路由，与 ADR-0037「工具面作者是部署」相抵；④ 在既有 `DelegationState` 上加成对的宿主回调 —— 是，唯一新增面是一个通知缝。

**Consequences**：没有 `[team]` 配置时行为必须与 `dd45448` 逐点等价，七缝既有判据全绿即判据；两个策略面的差异只允许出现在策略实现与其暴露的工具面里，不得渗进 `turn_loop`；代价是 `DelegationState` 多一个回调，宿主回调 MUST NOT 抛异常打断父轮（沿用 `on_child_finished` 的 `suppress` 口径），且 spawn 与收尾两条路径必须成对，漏一侧就是活登记泄漏；本 ADR 只立结构，Team 策略的 roster / 消息 / 状态词另见 ADR-0069 与 Phase 2 的 change。
