# agent-team-dsh-parity（Agent Team C-09）：proposal

> **类型：流程 change**——不含产品代码、不含规格 delta。产物是补齐的验证记录与一份逐条一手对齐复核。基线 `change/subagent-live-control-impl@1cd6063`，不走 `main`。

## Why

按仓库实况核对后，1.1 的三份记录**已在 2026-12-20 重建落盘**（`docs/verification/subagent-live-registration-{dsh-review,code-review,real-endpoint}.md`），所以 C-09 的缺口从「缺三份记录」变成下面三条：

1. **真实端点仍 BLOCKED**：`subagent-live-registration-real-endpoint.md` 的判决是「BLOCKED（缺 provider 密钥，未跑任何真实会话）」，按「三半」判据 1.1 因此不得归档；C-09 是它的收口人。
2. **两处口径打架**：1.1 的 `dsh-review` 把 Team 三形状（扁平 roster / 消息在边界 / 任务板投影）全部判为 `deferred` + **mini 设计选择**（`docs/verification/subagent-live-registration-dsh-review.md:7,17,27,36-39`），而架构文档 §12 仍写「只取共同内核形状（共享底座、扁平 roster、消息在边界、任务板投影）」——后者读起来像有 DSH 一手依据（评审 S-11）。下一班 agent 会照抄错的那一边。
3. **ADR 的 DSH 归属没一次性核完**：ADR-0071 / 0073 仍 `proposed`，其中的对齐说辞是否有一手赋值点没有逐条结论；ADR-0072 已于 2026-12-20 转 `accepted`（C-07 承载其消费者与纪律），它的 `deferred` 归属需要与 C-07 的规格对齐一次。

## What Changes

1. **真实端点收口**：有密钥则补跑并把 PASS 写进 1.1 的 `real-endpoint.md`（命令与输出原文入档）；无密钥则保持 BLOCKED 并写恢复路径（谁、需要什么、补跑命令），**不得伪 PASS**。
2. **口径对齐**：改 `docs/agent-team/02-architecture-and-boundaries.md` §12 的最后一条——把「只取共同内核形状」改成「凡指不到 DSH 一手赋值点的，标为 mini 设计选择」；并在 §12 末尾加一张三形状 × 结论的小表（每条给 URL + commit 或「无一手依据」）。
3. **ADR 复核**：ADR-0071 / 0073 逐条给一手 URL + commit，指不到的一律写「mini 自定」；ADR-0072 的 `deferred` 条目与 C-07 的规格对读一次，不一致就改 C-07 的 proposal（不改 ADR 结论）。
4. **回写 C-06 / C-07 / C-08**：三份 proposal 的 DSH 段现在都写着「二手，属 C-09」；本 change 把它们替换成有出处的结论（`aligned` 带 URL，其余标 `simplified` + 代价 或 `deferred` + 触发条件）。
5. **1.1 归档判决**：在 `docs/verification/agent-team-dsh-parity-review.md` 写一句判决——1.1 可否归档；不可归档就写清还差什么。

## 明确不做

- 不改任何 `src/**`、`shell/**`、`tests/**`；不改主规格与既有 change 的 delta。
- 不重跑 mock 门禁（1.1 已跑过），不重判 1.1 的功能正确性——只补它缺的那一栏与口径。
- 不替 C-06/C-07/C-08 做技术裁定；本 change 只核「依据」，不核「方案好不好」。
- 不改 `protocol`、不加事件、不动宿主端点。
- 不把 `docs/dsh-reference/` 的二手图集当一手证据；冲突时以一手为准。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| 1.1 三份记录（dsh-review / code-review / real-endpoint） | **已落盘（2026-12-20 重建稿）** | 本 change 已补口径修正与真实端点收口 |
| 一手 DSH 仓库（`fcc0ad46`）可达 | **可达（2026-12-21 实测）** | 已按 `docs/subsystems/agent-team.zh.md`、`.agents/notes/implemented/**/2026-10-1*-team-*.zh.md`、`packages/team/*/README.zh.md` 逐条复核；原「一手不在可复核范围」的降级不再适用 |
| ADR-0072 | 已 `accepted`（exp 侧带 2026-12-21 的 C-07 实施记录） | 保留 exp 的 status 与实施记录，只追加一行一手复核；不改结论 |
| C-06 / C-07 / C-08 | 与本 change 并行 | 只读：本 change 已回写它们的 DSH 段；不改规格 |

## 改动白名单（唯一写者）

`docs/verification/subagent-live-registration-{dsh-review,code-review,real-endpoint}.md`、`docs/verification/agent-team-dsh-parity-review.md`、`docs/agent-team/**`、`docs/adr/0071*.md`、`docs/adr/0072*.md`（只加复核行，不改结论）、`docs/adr/0073*.md`、`openspec/changes/agent-team-{dsh-parity,team-member-surface,agent-team-messaging,agent-team-budget-and-limits}/**`（DSH 段）、`openspec/changes/subagent-live-registration/tasks.md`（只改 4.1 / 4.2 / 4.5 的状态）。`src/**`、`shell/**`、`tests/**`、`openspec/specs/**` 一律不碰。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | 真实端点一栏是 PASS（含命令与输出原文）或 BLOCKED + 恢复路径；不存在无证据的 PASS | 人读 `subagent-live-registration-real-endpoint.md` |
| A2 | `02` §12 不再出现「只取共同内核形状」这类无限定说法；三形状表每条都有 URL + commit 或「无一手依据」 | `grep -n "共同内核形状\|无一手依据" docs/agent-team/02-architecture-and-boundaries.md` |
| A3 | ADR-0071 / 0073 每条 DSH 归属可点开验证；`aligned` 条数 = 带 URL 且有 commit 的条数 | `grep -c "commit" docs/adr/0071-*.md docs/adr/0073-*.md` + 人读 |
| A4 | C-06 / C-07 / C-08 的 proposal 里不再有「属 C-09」的待办转述，且结论与本 change 的记录一致 | `grep -rn "属 C-09" openspec/changes/ \| grep -v agent-team-dsh-parity` 无命中（本 change 自己的描述除外） |
| A5 | `agent-team-dsh-parity-review.md` 有一句 1.1 归档判决（可否 + 差什么） | `ls` + 人读 |

## 回滚

纯文档：`git revert` 整支 change 即回到「口径未对齐、真实端点仍 BLOCKED」的状态。没有代码、没有协议、没有配置、没有迁移。

## 可逆性

**完全可逆**。唯一副作用是文档内容；不存在数据形状变化。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| 1.1 三份记录已存在，真实端点判决 BLOCKED | measured（`docs/verification/subagent-live-registration-*.md` 实况） |
| 1.1 的 dsh-review 把 Team 三形状判为 deferred + mini 设计选择 | measured（该文件 §1 表格与 `:7,17,27,36-39`） |
| `02` §12 仍写「只取共同内核形状」 | measured（`docs/agent-team/02-architecture-and-boundaries.md:187`） |
| 「轻任务板 / 消息在边界 / 扁平 roster」无一手引用 | inferred（评审 S-11 的对读结论；本 change 用一手复核变成 measured 或改口径） |

## DSH 对齐

本 change 本身就是对齐复核，故不给结论表；结论落在 `docs/agent-team/02-architecture-and-boundaries.md` §12 与四份 proposal 的 DSH 段。
