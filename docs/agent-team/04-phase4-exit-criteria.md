# Phase 4 退出判据与入口触发条件（proposal 草案）

**状态**：草案 · 2026-12-19 · **只新增本文件**，不改 `01-roadmap.md` / `02-architecture-and-boundaries.md` / `03-decisions-and-risks.md` 的既有判据与阶段顺序 · **未合并**（等人审）。
**出处**：`01-roadmap.md` §3 路线表与 §4「Phase 4 — Web 壳下一形态与 opt-in 增强（P2/后置）」——该节只有目标与条目，**没有「退出判据」段**（Phase 0/1/2/3 都有）。
**性质**：docs-only，无代码、无规格 delta、不改仓库行为。

## 0. 为什么要补这一份

1. 判据缺失：P4 是四节里唯一没有退出判据的，按 AGENTS.md「把任务写成可验证的判据 / 判据钉值不钉形状」，缺判据就不具备立项条件。
2. 入口不可观测：文档只写「#1+#2 稳定后」「稳定后另轨」，没有任何可核对的证据口径。
3. 三个条目要动权限/隔离语义（D2 审批上抛、D6 worktree、teammate 冷恢复），评审报告 `docs/review/agent-team-design-review-2026-12-18.md` 已指出冷恢复被条目形状挡住（DSH 有 `subagent/descriptor` + `subagent/catalog`，mini 两者都没有），照现状开工只会「以为只差一个开关」。

## 1. 入口触发条件（gate-in）

**全部满足才允许 propose 任一 P4 代码 change**；缺一条则 P4 保持「另轨」不立项。

| # | 条件 | 可观测证据 | 现状（2026-12-19） |
| --- | --- | --- | --- |
| G1 | Phase 0–3 全部归档 | `openspec/changes/archive/` 有 C-01…C-11 与 Phase 3 两项（`agent-verification-gate`、`team-model-tiering`）的归档目录 | **未满足**（Phase 1.1 的代码还在四个未合 PR 上） |
| G2 | D2、D6 有书面结论 | `docs/adr/` 里有对应 ADR 且不再是「按建议」的默认值 | **未满足**（ADR-0071 / 0073 仍 `status: proposed`；ADR-0072 已于 2026-12-20 `accepted`） |
| G3 | 真实使用证据 | ≥N 次真实团队运行（Lead + ≥2 成员）走完「派发 → 消息 → 验收门 → 回执」，每次带真实端点记录与 UAT 记录 | **未满足** |
| G4 | 门禁基线 | 三端 `gates` 绿 + `openspec validate --all --strict` 全绿 | **未满足**（Windows 基线修复在 `change/win-baseline-green`，待三端确认） |
| G5 | 关掉开关与基线等价 | `[team]` 未启用时普通 subagent 契约回归测试全绿 | 判据已存在，入口处复跑一次 |

N 的建议值是 **5**，需人裁（见 §5 Q1）。G3 的「一次」口径建议：同一宿主进程内、一个 Lead + ≥2 成员、至少一条委派经过验收门并产出回执。

## 2. 每个 P4 子项的退出判据

`01-roadmap.md` Phase 4 列的条目按可独立交付切成 5 个子项；每条的判据都必须可执行、可失败。

| 子项 | 退出判据（每条可验） | 前置 |
| --- | --- | --- |
| **P4-1** `approval-escalation-surface`（D2） | ① teammate 的审批请求呈到 Lead 会话 UI，**只由真人一次性批准**；② 无真人在场或超时 → **fail-closed 拒绝**，写 `approval/response(UNAVAILABLE)` + `tool/result(DENIED_BY_APPROVAL)`，词表与既有语义一致；③ 代码层**没有**「父/Lead 模型代答」路径（判据要能杀死一条新增的代答分支）；④ `approval=auto` 不放大沙箱（既有判据复跑）；⑤ 关掉开关后行为与 Phase 3 基线逐帧一致；⑥ 若必须新增 durable 事件 → 先 ADR、`protocol` +1、壳 fail-loud | G1–G5、D2 结论 |
| **P4-2** `teammate-direct-message` | ① 人 → 成员的消息走同一 `user/message` 载体，不新增 durable 事件（`source.kind` 若需新值先 ADR）；② 成员不在运行中（`idle` / `ended`）时的准入规则写死并有一条判据（拒绝或排队，二选一由 design 定）；③ 成员日志 `replay` 一致；④ 父会话 SSE 不混入成员帧；⑤ 关掉开关后与基线一致 | G1–G5 |
| **P4-3** `teammate-cold-resume` | ① **前置**：descriptor 形状（DSH `subagent/descriptor` 的等价物）先有 ADR 与规格，否则不立项；② 恢复后成员日志 `replay` 逐点一致；③ 恢复失败是显式错误词，不静默丢弃、不假装 completed；④ 若新增 durable 事件 → 协议 +1 + 壳 fail-loud；⑤ 冷恢复不得改变普通 subagent 的 one-shot 契约 | P4-2、G3 |
| **P4-4** `worktree-isolation`（D6） | ① 宿主托管生命周期：创建 / 收尾清理 / 崩溃后孤儿回收各有判据，孤儿回收可重复执行且幂等；② 同文件并发写冲突**显式失败**（结果词），不静默覆盖；③ 非 git 工作区的行为写死（拒绝或回退共享 checkout）；④ 工件只读端点根与壳路径展示随 worktree 正确；⑤ 关掉开关后与 Phase 3 基线等价；⑥ 不让模型自己管 `git worktree` | G1–G5、D6 结论 |
| **P4-5** `shell-agent-workbench` | ① 壳门禁 typecheck / vitest / E2E / 边界扫描全绿；② 未启用工位形态时**完全回退**既有壳形态；③ 未知帧按壳既有 fail-loud / 忽略约定处理；④ 不反向污染内核：普通 subagent 契约判据全绿（`src/` 有改动须有独立判据） | G1–G5、P4-1…P4-4 视方案 |

## 3. 通用不变量（继承 `01-roadmap.md` §6，P4 不放宽）

- 普通 `subagent` 的既有契约全部保持；所有 P4 项 **opt-in、默认关闭、可回滚**。
- 不做 router / fallback / 自动升降级（ADR-0065）；模型仍以 `model/request` 为每调用真相。
- 审批**不得**由父/Lead 模型代答；`approval=auto` 只是不问人，不放大沙箱。
- `replay` 一致；无新 durable 事件，除已由 ADR 明确的协议 +1（壳 fail-loud）。

## 4. 明确不做

- 不改 `01`–`03` 的既有判据与阶段顺序（本文件只新增）。
- 不把 P4 当作 Phase 1–3 的前置，也不插队。
- 不立「更深层嵌套 / fork / 自动路由」的 change（文档已写默认拒绝，需独立提案）。
- 不在本文件里选 worktree 实现方案、审批 UI 的具体交互或冷恢复的存储形状——那是各子项自己的 design。

## 5. 待裁决（人裁）

| # | 问题 | 建议默认 |
| --- | --- | --- |
| Q1 | G3 的真实运行次数 N 与「一次」的口径 | N=5；口径见 §1 末段 |
| Q2 | D2 是否允许「一次性批量批准多条待决」 | 不允许，逐条批 |
| Q3 | D6 worktree 是否本轮做 | 不做，只保留判据 |
| Q4 | P4-3 冷恢复是否接受 `protocol` +1 | 接受，但须独立 ADR |

## 6. 本文件自身的验收方式

docs-only：人审 + `openspec validate --all --strict`；不跑代码四道门禁、不立 UAT（无运行行为变更）。
