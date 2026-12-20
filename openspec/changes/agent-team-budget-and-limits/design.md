# agent-team-budget-and-limits：design（提纲）

> **提纲，不是终稿**：分叉处只给推荐与理由，等人审后再展开。基线 `change/subagent-live-control-impl@1cd6063`。

## 1. 目标与非目标

**目标**：给根/团队一次运行装一条显式刹车——token、墙钟、步数任一超限，就以 `TEAM_BUDGET_EXCEEDED` 明确收尾，且父会话不会把它读成完成。

**非目标**：模型分级；金额熔断；逐成员预算；抬 `maxMembers`；新增 durable 事件；改沙箱/审批/工具。

## 2. 形状

### 2.1 配置（部署侧，装配期校验）

```toml
[team.budget]
max_tokens = 200000      # usage 四桶之和的上限；缺省 0 = 不限
max_wall_seconds = 900   # 一次运行的墙钟上限；缺省 0 = 不限
max_steps = 0            # 一次运行的步数上限；0 = 沿用每轮 max_steps 的口径
```

校验在装配期完成：负数、非整数、`max_tokens` 小于一次装配的最小开销等情形在 session 开始之前失败（沿用既有配置校验口径）。

### 2.2 词表（`loop/turn_loop.py:83-92`）

```python
StopReason = Literal[
    "MODEL_COMPLETED", "TOOL_CALLS", "MAX_STEPS", "PROVIDER_ERROR",
    "NETWORK_ERROR", "ABORTED", "FENCE_DENIED", "CONTEXT_WINDOW_EXCEEDED",
    "TEAM_BUDGET_EXCEEDED",   # 新增：团队预算熔断（C-08 / D11）
]
```

`STOP_REASONS` 同源派生，因此加一处即可；`NO_CONTINUE_REASONS`（`loop/goal_driver.py:18-26`）SHALL 加入同一个词。

### 2.3 读数来源

| 维度 | 读数 | 何时算 |
| --- | --- | --- |
| token | 本次运行内各步 `model/response.usage` 的四桶求和（口径同 `usage-metering`） | 每步末 |
| 墙钟 | 运行开始到当前边界的单调时钟差 | 每步末 |
| 步数 | 本次运行已完成的步数 | 每步末 |

墙钟 MUST NOT 用 `ts` 字段回溯（那是日志时间，不是运行时长），也不在 provider 调用中途打断——与取消同一边界语义：**在最近的步末生效**。

## 3. 机制（谁在何时做什么）

1. 装配期读到 `[team.budget]`，算出三个上限（0 = 该维度关闭）；关闭时预算检查整段不存在（不是「恒为假」的分支）。
2. 每步末、写 `step/end` 之前，内核按 §2.3 的三个读数比较上限。
3. 任一超限：该步 `stop_reason = TEAM_BUDGET_EXCEEDED`；本轮不再起下一步；`turn/end` 与 `session/end` 同词。
4. 轮收尾时 `goal_driver` 见该词在 `NO_CONTINUE_REASONS` 里 → 不起新轮（目标保持原 phase，不标 `blocked`、不标 `complete`）。
5. 子会话被熔断 → 父 `tool/result` 走失败分支，`meta.subagent.stop_reason` 是本词（见 §4）。
6. 宿主不因熔断关闭会话或删日志：会话以该词 `session/end` 收尾，索引与回放照常。

## 4. 语义

- **默认值**：三个上限缺省都是 0（不限）；未配置 `[team.budget]` 时与本 change 之前逐点等价。
- **优先级**：预算熔断与 `MAX_STEPS` 同一步都成立时，SHALL 记 `TEAM_BUDGET_EXCEEDED`（预算优先，因为它是部署声明的硬上限；`MAX_STEPS` 是轮内软上限）。
- **不串轴**：熔断 MUST NOT 写 `error/fence`、MUST NOT 写 `error/context`、MUST NOT 改 `turn/start` 的权限事实。
- **父结果**：子会话被熔断时，父 `tool/result.outcome` MUST NOT 是 `OK`；`meta.subagent.status` MUST 取自既有 `SubagentStatus`（`components.py:219-227`）的失败值，MUST NOT 新增枚举值（避免第二套词表）。具体取哪个失败值见 F2。
- **可审计**：超限是「到某步为止」的事实——`usage` 记录与 `step/end` 的步数足以复算当时读数；本 change MUST NOT 新增预算计数事件。
- **不自动续轮、不自动重试**：熔断后不换模型、不降级、不重跑。

## 5. seam 与测试策略（先坏后好，一次一片）

| # | seam | 判据（外部可观察值） | 测试文件 |
| --- | --- | --- | --- |
| S1 | ① 回合循环 | token 超限：`step/end` / `turn/end` / `session/end` 三处同词；本轮无下一步 | `tests/test_team_budget.py` |
| S2 | ① 回合循环 | 墙钟超限同上；超限后 `rounds_started` 不增（有目标也不续轮） | 同上 |
| S3 | ① 回合循环 | 步数超限：团队预算开启时收尾词是 `TEAM_BUDGET_EXCEEDED`（不是 `MAX_STEPS`）；关闭时仍是 `MAX_STEPS` | 同上 |
| S4 | ⑦ 委派 | 父结果：`outcome != "OK"`、`meta.subagent.stop_reason == "TEAM_BUDGET_EXCEEDED"`、`status` 在既有 `SubagentStatus` 内 | 同上 |
| S5 | ② 工具管线 / ⑥ 冻结面 | 不串轴：无 `error/fence`、无 `error/context`；`protocol=1`；事件词表只多一个 `stop_reason` 取值（无新事件类型） | `tests/test_event_vocabulary.py` |
| S6 | ① 回合循环 | 关闭时零回归：缺省配置下所有既有判据不改、全绿；`replay` 逐点相等 | 四道门禁 |

**坏法清单（变异种子）**：① 只在 `turn/end` 写词、`step/end` 仍写 `MODEL_COMPLETED` → S1 红；② 熔断后仍起下一步 → S1 红；③ 不把词加进 `NO_CONTINUE_REASONS` → S2 红；④ 父结果仍落 `status="ok"` → S4 红；⑤ 熔断走 `FENCE_DENIED` 分支 → S5 红；⑥ 预算检查在关闭时也执行（用 0 当上限）→ S6 红；⑦ 墙钟用 `ts` 差 → S2 在回放/慢时钟场景红。

## 6. 分叉（等人裁）

- **F1 三个维度是否都做**：token + 墙钟 + 步数（**推荐**，三者读数都在手边）vs 先只做 token。推荐三者：成员跑飞最常见的是墙钟与步数，只有 token 拦不住空转。
- **F2 父结果的失败值**：复用既有 `io_failed`（**推荐**，语义是「子会话没跑完」，不新造词）vs 新增 `budget_exceeded`（更准，但要动 `SubagentStatus` 词表，与 S-07 的教训相抵）。推荐前者；若人裁要求准确，另立一次词表变更。
- **F3 一个词还是三个词**：`TEAM_BUDGET_EXCEEDED` 一个词（**推荐**，维度靠既有 `usage` 复算）vs 按维度分三个词。推荐一个：词表越小越好，且维度可从 `usage` 与步数复算。
- **F4 墙钟预算的打断粒度**：只在步末生效（**推荐**）vs provider 调用中途打断。推荐前者：与取消同一边界语义，避免在 provider 层引入第二套超时。

## 7. 已知代价

1. **回滚后那条记录被读成内核失败**：旧代码的 `stop_reason not in STOP_REASONS` 分支（`tools/subagent.py:473`）会把它当内核失败；日志仍可读，但这是一种「回滚即改变历史解释」的代价。
2. **墙钟不精确**：一次长的 provider 调用可以越过上限，直到步末才收尾——上限是「到边界为止」的约束，不是硬截止。
3. **总量而非人均**：一个成员吃掉大部分预算时，其它成员会在下一轮被熔断；逐成员预算留到 Phase 3 之后。
4. **不新增计数事件**：审计要靠 `usage` 与步数复算，读起来比专门的计数器麻烦（换来零协议变更）。

## 8. 回滚

`git revert` 整支 change：词表值、配置段、步末判定与 `NO_CONTINUE_REASONS` 的新词消失。见 §7 第 1 条的读法变化。

## 9. DSH 对齐

同 proposal（一手 `fcc0ad46`）：两条 `aligned`（超限是显式结果词、容量按树且不累计）、两条 `simplified`（无预留、限额不分维度）、一条 `deferred`（逐成员 / 按目标预算）；逐条出处见 `docs/verification/agent-team-dsh-parity-review.md`。
