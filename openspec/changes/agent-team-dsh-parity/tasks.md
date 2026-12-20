# agent-team-dsh-parity：tasks

> 流程 change：每个任务是一次可独立验收的记录动作，不是 red → green 代码切片。**状态（2026-12-20）**：propose 已落盘，**未开工**。`openspec` 不在 PATH，用 `npx -y @fission-ai/openspec@2.4.1` 代跑。

## 1. 1.1 的收口项（seam 无；验收物是文档）

- [ ] 1.1 真实端点收口：有密钥则补跑并把 PASS 与命令/输出原文写进 `docs/verification/subagent-live-registration-real-endpoint.md`；无密钥则保持 **BLOCKED** 并写恢复路径（谁、需要什么、补跑命令），**不得伪 PASS**
- [ ] 1.2 复核已落盘的三份记录是否与当前基线一致（`dsh-review` / `code-review` / `real-endpoint` 都是 2026-12-20 重建稿）：不一致处在记录里补一行「按 `<head>` 重核」，不改原结论、不冒充原提交

## 2. 口径对齐（当前最主要的缺口）

- [ ] 2.1 改 `docs/agent-team/02-architecture-and-boundaries.md` §12 最后一条：删掉无限定的「只取共同内核形状」，改成「凡指不到 DSH 一手赋值点的，标为 mini 设计选择」
- [ ] 2.2 §12 末尾加三形状结论表（扁平 roster / 消息在边界 / 任务板投影）：每条给 URL + commit 或明写「无一手依据」，并注明「1.1 的 dsh-review 已按同一口径判为 deferred」
- [ ] 2.3 对读 ADR-0072（已 `accepted`）的 `deferred` 条目与 C-07 的规格：不一致就改 C-07 的 proposal，不改 ADR 结论

## 3. ADR 与回写

- [ ] 3.1 ADR-0071 逐条核：「共享底座 / 成对回调 / 禁 TeamSession / 冷恢复再议条件」每条给一手 URL + commit 或标「mini 自定」；核完在 ADR 里加一行复核日期
- [ ] 3.2 ADR-0073 逐条核：触发条件四条是否有 DSH 对应物；没有就写「mini 自定，理由是 ADR-0060 协议冻结」
- [ ] 3.3 回写 C-06 / C-07 / C-08 的 proposal「DSH 对齐」段：把「二手，属 C-09」替换成结论（`aligned` 带 URL，其余 `simplified` + 代价 或 `deferred` + 触发条件）；结论与本 change 的记录一致，不一致改 proposal、不改记录
- [ ] 3.4 `subagent/descriptor` 的边界复核：ADR-0071 的再议条件是否已写「冷恢复需要它、mini 没有」；缺就补一句，并与 `docs/agent-team/04-phase4-exit-criteria.md` 的 P4-3 前置一致

## 4. 收口

- [ ] 4.1 写 `docs/verification/agent-team-dsh-parity-review.md`：三形状与三条 ADR 的 `aligned / simplified / deferred` 计数 + 一句 **1.1 可否归档**的判决（不可归档则写清还差什么）
- [ ] 4.2 按判决更新 1.1 的 `tasks.md` 4.1（勾选或保持未勾并附阻塞说明），不改其它判据

## 5. 收尾四项（流程 change 的等价物）

- [ ] 5.1 真实端点：由 1.1 承载，结论引 `subagent-live-registration-real-endpoint.md`
- [ ] 5.2 UAT：本 change 无产品行为，**不出 UAT 场次**；由人审读本 change 的记录与人审判决（结论写进 4.1 那份 review）
- [ ] 5.3 变异：无实现可变异，**不适用**（写明，不假装跑过）
- [ ] 5.4 Learning Gate：把本轮可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱，没有就写 `NO-PROMOTION`
