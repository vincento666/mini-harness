# agent-team-budget-and-limits：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。**状态（2026-12-20）**：propose 已落盘，**未开工**；等 C-06 合入、F1–F4 裁定与人审后再 apply。`openspec` 不在 PATH，用 `npx -y @fission-ai/openspec@2.4.1` 代跑。

## 0. 开工前置

- [ ] 0.1 C-06 已合入（成员上限 8 的口径在，本 change 只在其上装预算）
- [ ] 0.2 F1–F4 裁定落盘；`docs/agent-team/03-decisions-and-risks.md` 的 D11 与本 design 一致
- [ ] 0.3 归档序复核：按当时的 `openspec/specs/turn-loop/spec.md` 复核 delta（`停止判定写在 step/end` 是否已被别的 change 改过）

## 1. 词表与配置（seam ① 回合循环）

- [ ] 1.1 `StopReason` 加 `TEAM_BUDGET_EXCEEDED`，`STOP_REASONS` 同源跟随；`NO_CONTINUE_REASONS` 加同词（判据：`STOP_REASONS` 含该值、`NO_CONTINUE_REASONS` 含该值；事件词表快照只多这一个取值）；先红 → 转绿
- [ ] 1.2 `[team.budget]` 三个字段与装配期校验（判据：负数/非整数在 session 开始前失败；缺省即关闭）；先红 → 转绿
- [ ] 1.3 关闭时零回归：未配置预算时预算检查整段不执行（判据：既有 `MAX_STEPS` 收尾词不变、全量既有判据全绿）；先红 → 转绿

## 2. 熔断（seam ①）

- [ ] 2.1 token 维度：步末按 `usage` 四桶之和比较上限（判据：超限那步 `stop_reason == "TEAM_BUDGET_EXCEEDED"`，本轮无下一步）；先红 → 转绿
- [ ] 2.2 墙钟维度：用运行起点到边界的单调时钟差（判据：超限三处同词；不读 `ts`）；先红 → 转绿
- [ ] 2.3 步数维度：团队预算开启时优先于 `MAX_STEPS`（判据：两者同一步都成立时收尾词是 `TEAM_BUDGET_EXCEEDED`）；先红 → 转绿
- [ ] 2.4 不续轮：熔断后 `rounds_started` 不增、目标 phase 不变（判据：有 active 目标也不开下一轮）；先红 → 转绿
- [ ] 2.5 不串轴：不写 `error/fence` / `error/context`、不改 `turn/start` 权限事实、不改沙箱/审批/工具表；先红 → 转绿

## 3. 父结果与冻结面（seam ⑦ / ⑥）

- [ ] 3.1 子会话熔断的父结果：`outcome != "OK"`、`meta.subagent.stop_reason == "TEAM_BUDGET_EXCEEDED"`、`status` 在既有 `SubagentStatus` 内（F2 裁定值）；先红 → 转绿
- [ ] 3.2 普通 subagent 零回归：未开团队预算时成功 / 失败 / 派发前失败三类结果与文本逐字不变；先红 → 转绿
- [ ] 3.3 冻结面：`protocol=1`、九键、无新端点、无新事件类型；先红 → 转绿

## 4. 收尾

- [ ] 4.1 真实端点验收（记录 `docs/verification/agent-team-budget-and-limits-real-endpoint.md`）：真实端点下把 token 上限设到刚好超一次，跑一次根会话 + 1 成员，确认三处同词且父结果不是完成；mock 全绿不算完成
- [ ] 4.2 UAT 验收（记录 `docs/verification/agent-team-budget-and-limits-uat.md`；独立代理跑与判决，非实现者；需人的场次先问人）
- [ ] 4.3 变异测试一轮（记录 `docs/verification/agent-team-budget-and-limits-mutation.md`）：按 design §5 的七个种子逐个改坏，确认每个都至少被一条测试杀死；还原前先看 `git status`
- [ ] 4.4 Learning Gate：把本轮可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱（「新增 `stop_reason` 必须复核 `_child_outcome` 的映射」至少进可执行类，落成一条测试），没有就写 `NO-PROMOTION`
- [ ] 4.5 归档时 sync delta 进主规格：`turn-loop`（一条 MODIFIED + 一条 ADDED）、`subagent-delegation`（一条 ADDED），`openspec validate --all --strict` 全量重跑；不手改主规格假绿
