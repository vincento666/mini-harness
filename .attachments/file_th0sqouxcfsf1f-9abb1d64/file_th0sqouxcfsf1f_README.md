# Agent Team 路线文档（草案）

**日期**：2026-12-17 · **代码基线**：`main@dd45448` · **状态**：草案，待用户确认决策项后进入 OpenSpec change 流程。

本目录把「一对多编排 / Agent Team」的讨论收敛为三份可评审文档：

1. [01-roadmap.md](01-roadmap.md) —— 迭代路线：阶段、拟立 change、Web 壳交付、退出判据与决策门。
2. [02-architecture-and-boundaries.md](02-architecture-and-boundaries.md) —— 架构与边界：复用/补齐/重构清单、数据流、权限与协议边界、模型分级与任务板取舍。
3. [03-decisions-and-risks.md](03-decisions-and-risks.md) —— 决策台账（D1–D10）、ADR 对照、风险登记与评审检查表。

**三句话结论**

- **一套运行时、两套策略面**：普通 subagent 保持现状（同步、one-shot、无人工通道、审批门不可用）；Agent Team 是同一 `AgentSession` 底座上的 opt-in 策略层，默认关闭。不建第二套 `TeamSession` / `TeamLoop`。
- **先让子会话在运行中可见、可看、可停**（Phase 1），再上 Team MVP（Phase 2：roster、消息、轻任务板＝会话树投影），再补验证门与可选的持久任务账本 / 静态模型分级（Phase 3）；「常驻主对话 + 工位面板」留给 Web 壳下一形态（Phase 4）。
- **Phase 1–2 不新增 durable 事件、不改宿主协议 v1**；任何新 durable 事件（如 Phase 3 的任务账本）必须单独立 ADR、协议 +1、壳 fail-loud。子代理审批永远不能由父/Lead 模型代答；模型分级只是部署侧 preset 静态绑定，不做 router/fallback。

**开工前需要拍板**：D1–D10（见 [03-decisions-and-risks.md](03-decisions-and-risks.md)）。本目录中的 change 名均为拟定名，最终以 OpenSpec 提案为准。

**本文档不改变当前仓库行为，也没有修改任何源码。**