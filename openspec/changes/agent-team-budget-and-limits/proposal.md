# agent-team-budget-and-limits（Agent Team C-08）：proposal

> 基线 `change/subagent-live-control-impl@1cd6063`（C-06 合入后开工）。**只写规格，不含产品代码**；UAT 场次骨架见 `docs/verification/agent-team-budget-and-limits-uat.md`。

## 术语

- **团队预算**：根会话及其成员在一次运行里允许消耗的 token / 墙钟 / 步数上限，来自部署配置。
- **熔断**：任一维度超限时立刻把当轮与当次运行显式收尾，不静默继续、不静默成功。

## Why

Phase 2 的并发上限（8 个成员）已经钉定（C-06），但刹车被排到了 Phase 3（`docs/agent-team/01-roadmap.md` 的 3.3）。这是「先放开并发、后装刹车」（评审 B-04）。三处缺口：

1. **没有决策编号**：D1–D10 里 D4 只管模型，预算/熔断没有对应项（评审 S-05）。本轮补 **D11**（`docs/agent-team/03-decisions-and-risks.md`）。
2. **结果承载未定**：`TEAM_BUDGET_EXCEEDED` 是结果词、`error/*` 事件、还是旁路计数，文档没定。用户 2026-12-20 裁定：**预算/熔断结果词允许进入 `stop_reason` 词表**（不新增 durable 事件、`protocol` 仍 `1`）。
3. **父结果会把熔断读成完成**：`_child_outcome` 对任何在 `STOP_REASONS` 里的 `stop_reason` 都落到 `status="ok"`（`src/mini_harness/tools/subagent.py:482`）。新增一个词而不复核这条映射，等于让「被预算杀掉」在父会话里显示成「成功」。

## What Changes

1. **词表加一个值**：`StopReason` 加 `TEAM_BUDGET_EXCEEDED`；`step/end`、`turn/end`、`session/end` 用同一个词。不新增事件类型、不改 `protocol`。
2. **三个维度**：token（`usage` 四桶之和，沿用 `openspec/specs/usage-metering/spec.md` 的口径）、墙钟（秒）、步数（沿用既有 `max_steps` 语义）。上限来自部署配置 `[team.budget]`，**默认关闭**（缺省 / 0 = 不限），关闭时行为与基线逐点等价。
3. **熔断的语义**：超限是**显式失败**——本轮以 `TEAM_BUDGET_EXCEEDED` 收尾、会话以同词 `session/end`、不自动续轮；父会话拿到的成员结果 MUST NOT 是「完成」。
4. **成员并发上限不抬**：`maxMembers` 仍 8（用户 2026-12-20 裁定，不突破 ADR-0036 默认）。本 change MUST NOT 新增「把上限抬到 8 以上」的配置项；要抬上限须另立 change，且预算先到位。
5. **预算不改变别的轴**：不改沙箱、不改审批、不改工具表；预算超限不是围栏拒绝，也 MUST NOT 复用 `FENCE_DENIED` / `CONTEXT_WINDOW_EXCEEDED`。

## 明确不做

- 模型分级（Phase 3 的 `team-model-tiering`）——本 change 只做预算与熔断。
- 成本/金额上限（`[pricing]` 只用于事后估算，不做熔断依据）。
- 逐成员独立预算（v1 只有根/团队级一条总账；成员是它的消费者）。
- 把 `maxMembers` 抬到 8 以上、改 ADR-0036 的默认值。
- 新增 durable 事件、改 `protocol`、改壳的结构（布局、交互、状态词）——**只加两行显示映射**：`shell/src/core/groups.ts` 的 `STOP_LABEL` 与 `shell/src/core/notify.ts` 的 `STOP_REASON_TEXT` 各加一条，词是「团队预算超限」。不做这两行，未知词会回落成「已完成」，熔断轮在壳里被读成完成。
- 自动重试、降级、换模型（不变量与 ADR-0065 都禁止）。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| C-06 `team-member-surface`（成员上限 8 的口径） | propose 已落盘 | 本 change 不重复定义上限，只在其上装预算；**串行在 C-06 之后** |
| D11（预算/熔断决策项） | 本轮新增（`docs/agent-team/03-decisions-and-risks.md`） | 结果词进 `stop_reason` 词表已裁定；维度与默认值由本 change 的 design 定 |
| `usage` 四桶计量 | 已归档（M14b） | 预算读它的口径，不重算 |
| ADR-0016 / 0026（预算读数与溢出） | 已定 | 本 change 的预算**不是**上下文窗口预算，不复用 `CONTEXT_WINDOW_EXCEEDED` |

## 改动白名单（唯一写者）

本分支只写 `openspec/changes/agent-team-budget-and-limits/**` 与 `docs/verification/agent-team-budget-and-limits-uat.md`。apply 期伸到两行壳映射（`shell/src/core/groups.ts`、`shell/src/core/notify.ts` 与它们的两条判据），经人裁后**只加两行、不改壳的结构**（2026-12-21 裁定，见「明确不做」）。

apply 阶段的落地面（另立分支）：`src/mini_harness/loop/turn_loop.py`（词表与步末判定）、`src/mini_harness/loop/goal_driver.py`（`NO_CONTINUE_REASONS`）、`src/mini_harness/config/`（`[team.budget]` 校验）、`src/mini_harness/tools/subagent.py`（父结果映射）、`shell/src/core/groups.ts` 与 `shell/src/core/notify.ts`（各一行显示映射）、`tests/test_team_budget.py`、`shell/tests/groups.test.ts`、`shell/tests/core/notify.test.ts`。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | 配置关闭（缺省）时：全量既有判据一行不改、全绿；`replay` 逐点相等 | 四道门禁 |
| A2 | token 超限：该步 `step/end.stop_reason == "TEAM_BUDGET_EXCEEDED"`、`turn/end` 与 `session/end` 同词 | `uv run pytest tests/test_team_budget.py -k token` |
| A3 | 墙钟超限：同上三处同词；这一轮之后不再起新轮（`rounds_started` 不增） | 同上 `-k wallclock` |
| A4 | 步数超限：沿用 `max_steps`，但收尾词仍是 `TEAM_BUDGET_EXCEEDED`（不是 `MAX_STEPS`）——仅在团队预算开启时 | 同上 `-k steps` |
| A5 | 不被读成完成：被熔断的子会话，父 `tool/result.outcome` ≠ `OK`，`meta.subagent.stop_reason == "TEAM_BUDGET_EXCEEDED"` | 同上 `-k parent_result` |
| A6 | 不串轴：熔断不改沙箱/审批/工具表；不写 `error/fence`、不写 `error/context`；`protocol=1`、事件词表只多一个 `stop_reason` 取值 | `uv run pytest tests/test_event_vocabulary.py tests/test_turn_loop.py` |
| A7 | 壳投影为失败态：熔断轮的轮组收尾标签与通知文案都不是「已完成」 | `pnpm -C shell vitest run tests/groups.test.ts tests/core/notify.test.ts` |

## 回滚

`git revert` 整支 change：词表值、配置段与熔断判定消失，行为回到「不限」。已写下的 `TEAM_BUDGET_EXCEEDED` 收尾在回滚后是**未知 stop_reason**（旧代码把它当内核失败读，`subagent.py:473` 那条分支），日志仍可读、不需迁移；这一点写进 design §7。

## 可逆性

**代码完全可逆**，历史日志的读法在回滚后变化（那条记录会被当内核失败）。没有 durable 格式变更、没有迁移、没有协议面变化。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| `StopReason` 是 `Literal`，加值只改 `turn_loop.py:83-92` 一处 | measured（读码，基线 `1cd6063`） |
| `NO_CONTINUE_REASONS` 是五个词的集合（`loop/goal_driver.py:18-26`） | measured（读码） |
| `_child_outcome` 把 `STOP_REASONS` 内的 reason 一律落到 `status="ok"`（`tools/subagent.py:482`） | measured（读码） |
| `usage` 四桶口径已存在（`openspec/specs/usage-metering/spec.md`） | measured（读规格） |
| 墙钟预算在长 provider 调用期间只能在下一边界生效 | inferred（与既有取消同一边界语义；判据不承诺瞬时） |
| 8 个成员并发时预算先于 Phase 3 是必要的 | judged（评审 B-04 的判断，用户已按默认批准） |

## DSH 对齐

一手出处均为 `fcc0ad46`，逐条对照见 `docs/verification/agent-team-dsh-parity-review.md`：

- **aligned**：预算 / 限额是**运行级**事实，超限是显式结果而不是静默截断——`packages/subagent/subagent/README.zh.md`：容量耗尽以 `ACTIVATION_LIMIT_REACHED` 拒绝且不排队；`packages/team/agent-team/README.zh.md`：任务数超出 `maxTasks` 报类型化错误。
- **aligned**：容量按树计、不累计历史——DSH「名额仅存在于当前进程，不限制累计 Session 历史或 token 用量」。
- **simplified**：DSH 的新建与冷恢复「在让出执行前预留」名额、释放后归还；mini 只有根 / 团队一条总账，没有预留。
- **simplified**：DSH 的限额按维度分（每树成员数、任务数、消息体量、单次 activation 的 `maxTokens`）；mini 只加一个词 `TEAM_BUDGET_EXCEEDED`，维度靠既有 `usage` 记录解释。
- **deferred**：逐成员预算与按目标预算（Phase 3 之后若有真实需求）。
