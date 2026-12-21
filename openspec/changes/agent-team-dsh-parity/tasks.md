# agent-team-dsh-parity：tasks

> 流程 change：每个任务是一次可独立验收的记录动作，不是 red → green 代码切片。**状态（2026-12-21）**：全部完成；收口判决见 `docs/verification/agent-team-dsh-parity-review.md`。`openspec` 不在 PATH，用 `npx -y @fission-ai/openspec@2.4.1` 代跑。

## 1. 1.1 的收口项（seam 无；验收物是文档）

- [x] 1.1 真实端点收口：`DEEPSEEK_API_KEY` 可用，接 DeepSeek 真实端点补跑；PASS 与命令 / 输出原文写进 `docs/verification/subagent-live-registration-real-endpoint.md`（脚本退出码 0 + R1–R3 十五项判据全 PASS）。另一条环境事实入档：宿主必须显式 `--proxy`，直连 120 s 后 `PROVIDER_TIMEOUT`
- [x] 1.2 复核已落盘的三份记录：`dsh-review` / `code-review` / `real-endpoint` 各加「按 `cc714f1` 重核」；不改 1.1 的行为结论，只改依据与引用（`[P]` 路径 404 更正、`turns` 已由 1.2 改为现算、行号漂移）

## 2. 口径对齐（当前最主要的缺口）

- [x] 2.1 改 `docs/agent-team/02-architecture-and-boundaries.md` §12 最后一条：删掉无限定的「只取共同内核形状」，改成「凡指不到 DSH 一手赋值点的，标为 mini 设计选择」
- [x] 2.2 §12 末尾加 §12.1 三形状结论表（扁平 roster / 消息在边界 / 任务板投影 + 共享底座）：每条给 URL + commit 或明写「mini 设计选择」，并注明 1.1 的 dsh-review 已按同一口径重判
- [x] 2.3 对读 ADR-0072（已 `accepted`）的 `deferred` 条目与 C-07 的规格：一手确认载体与「不新增消息事件」两条为 `aligned`，投递时机与持久性为 `simplified`；只改 C-07 的 proposal / design，**不改 ADR 结论**

## 3. ADR 与回写

- [x] 3.1 ADR-0071 逐条核：「共享底座 / 成对回调 / 禁 TeamSession / 冷恢复再议条件」每条给一手 URL + commit；71-3 由 `deferred` 改判 `aligned`，`SubagentPolicy` 两策略面标「mini 设计选择」；复核日期已写进 ADR
- [x] 3.2 ADR-0073 逐条核：四条触发条件没有 DSH 对应物（DSH 已选 A：持久任务 DAG + CAS），改写「mini 自定」的表述并更正「一手没有任务实体」；依据是 `docs/subsystems/agent-team.zh.md` + `packages/team/agent-team/README.zh.md`
- [x] 3.3 回写 C-06 / C-07 / C-08 的 proposal 与 design「DSH 对齐」段：结论全部带一手出处；`grep -rn "属 C-09" openspec/changes/` 只剩本 change 自己的描述
- [x] 3.4 `subagent/descriptor` 写进 ADR-0071 的**再议触发条件**③（冷恢复的前置），并与 `docs/agent-team/04-phase4-exit-criteria.md` 的 P4-3① 对齐

## 4. 收口

- [x] 4.1 写 `docs/verification/agent-team-dsh-parity-review.md`：三形状与三条 ADR 的 `aligned / simplified / deferred` 计数（6 / 6 / 5，17 行）+ 11 处「mini 设计选择」+ **1.1 暂不可归档**的判决与三项差距
- [x] 4.2 按判决更新 1.1 的 `tasks.md`：4.1 勾选并写明 PASS 证据；4.2（UAT）与 4.5（sync）保持未勾并附阻塞说明

## 5. 收尾四项（流程 change 的等价物）

- [x] 5.1 真实端点：由 1.1 承载，已在 DeepSeek 真实端点 PASS，结论引 `subagent-live-registration-real-endpoint.md`
- [x] 5.2 UAT：本 change 无产品行为，**不出 UAT 场次**；由人审读本 change 的记录并判决（结论写进 4.1 那份 review）
- [x] 5.3 变异：无实现可变异，**不适用**（不假装跑过）
- [x] 5.4 Learning Gate：候选 1 条（判断类）因收件箱已满 15 条按规则未入箱，原文暂存 review §6；本轮记 **NO-PROMOTION**
