# agent-team-budget-and-limits：design（提纲）

> **提纲，不是终稿**：分叉处只给推荐与理由，等人审后再展开。基线 `change/subagent-live-control-impl@1cd6063`。
>
> **2026-12-21 apply 期落定**（实际基线 `change/team-member-surface@bc98637`，C-06 已在）：F1–F4 按下面的推荐值裁定（人已在任务书里批准四类上限与单词 `TEAM_BUDGET_EXCEEDED`）；另外两处按仓库实况修正——① `StopReason` 词表在基线已是**八**个值（`NETWORK_ERROR` 在 proposal 之后落地），delta 的 MODIFIED 段补回它、总数改成九；② 记账单位是**会话**（见 §3.1 与 §7 第 3 条），因为「父轮继续」这条 spec 场景与「一条总账」不可兼得。

## 1. 目标与非目标

**目标**：给根/团队一次运行装一条显式刹车——token、墙钟、步数任一超限，就以 `TEAM_BUDGET_EXCEEDED` 明确收尾，且父会话不会把它读成完成。

**非目标**：模型分级；金额熔断；逐成员预算；抬 `maxMembers`；新增 durable 事件；改沙箱/审批/工具。

## 2. 形状

### 2.1 配置（部署侧，装配期校验）

```toml
[team.budget]
max_tokens = 200000      # usage 四桶之和的上限；缺省 0 = 不限
max_wall_seconds = 900   # 一次运行的墙钟上限；缺省 0 = 不限
max_steps = 2            # 一次运行的步数上限（跨轮累计，按 MAX_STEPS 的「达到即收尾」语义）；0 = 关闭这一维
```

校验在装配期完成：负数、非整数（含 `true`）、未知键都在 session 开始之前失败（沿用既有配置校验口径，`CONFIG_INVALID_VALUE` / `CONFIG_UNKNOWN_KEY`）。**没有**「`max_tokens` 小于一次装配的最小开销」这条下限：任何正整数都合法，设得比一次调用还小就是立刻熔断，这是部署者的显式选择而不是配置错误。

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

1. 装配期读到 `[team.budget]`，算出三个上限（0 = 该维度关闭）；关闭时预算检查整段跳过（不是「恒为假」的分支）。
2. 每步末、写 `step/end` 之前，内核按 §2.3 的三个读数比较上限；读数住在 `SessionEnv.budget`（`BudgetRuntime`），`started_at` 在**第一次开轮**打点。
3. 任一超限：该步 `stop_reason = TEAM_BUDGET_EXCEEDED`；本轮不再起下一步；`turn/end` 与 `session/end` 同词。
4. 轮收尾时 `goal_driver` 见该词在 `NO_CONTINUE_REASONS` 里 → 不起新轮（目标保持原 phase，不标 `blocked`、不标 `complete`），只解除武装。
5. 子会话被熔断 → 父 `tool/result` 走失败分支，`meta.subagent.stop_reason` 是本词；父轮照常跑自己的下一步（§7 第 3 条的会话级记账）。
6. 宿主不因熔断关日志：`host` 这次运行以该词 `session/end` 收尾、`status` 变 `ended`、队列清空；`run` / `serve` / `chat` 的进程以退出码 6 结束。索引与回放照常。

## 4. 语义

- **默认值**：三个上限缺省都是 0（不限）；未配置 `[team.budget]` 时与本 change 之前逐点等价。
- **优先级**（apply 期钉死，判据在 `tests/test_team_budget.py`）：`ABORTED`（人取消）与 `FENCE_DENIED`（围栏）按各自那条轴先判；除此之外预算词优先——它压过 `MAX_STEPS`（轮内软上限）**也**压过 `MODEL_COMPLETED`（这一步本来要收尾）。理由：delta 的 scenario 无条件写「任一维度超过部署上限 → 该步 `step/end` 是预算词」，硬上限不因模型自己停手而消失。代价见 §7 第 5 条。
- **不串轴**：熔断 MUST NOT 写 `error/fence`、MUST NOT 写 `error/context`、MUST NOT 改 `turn/start` 的权限事实。
- **父结果**：子会话被熔断时，父 `tool/result.outcome` MUST NOT 是 `OK`；`meta.subagent.status` MUST 取自既有 `SubagentStatus`（`components.py:219-227`）的失败值，MUST NOT 新增枚举值（避免第二套词表）。具体取哪个失败值见 F2。
- **可审计**：超限是「到某步为止」的事实——`usage` 记录与 `step/end` 的步数足以复算当时读数；本 change MUST NOT 新增预算计数事件。
- **不自动续轮、不自动重试**：熔断后不换模型、不降级、不重跑。
- **壳只加两行映射**（apply 期修正，原写「不改壳」）：壳对未知 `stop_reason` 回落成「已完成」（`shell/src/core/groups.ts:199`、`shell/src/core/notify.ts:118`），不补映射就等于把熔断轮显示成完成。所以 `STOP_LABEL` 与 `STOP_REASON_TEXT` 各加一条，词是「团队预算超限」；布局、交互、状态词结构一概不动——这也让 C-08 成为本 change 唯一触碰 `shell/src` 的改动面（两行 + 两条判据）。

## 5. seam 与测试策略（先坏后好，一次一片）

| # | seam | 判据（外部可观察值） | 测试文件 |
| --- | --- | --- | --- |
| S1 | ① 回合循环 | token 超限：`step/end` / `turn/end` / `session/end` 三处同词；本轮无下一步 | `tests/test_team_budget.py` |
| S2 | ① 回合循环 | 墙钟超限同上；超限后 `rounds_started` 不增（有目标也不续轮） | 同上 |
| S3 | ① 回合循环 | 步数超限：团队预算开启时收尾词是 `TEAM_BUDGET_EXCEEDED`（不是 `MAX_STEPS`）；关闭时仍是 `MAX_STEPS` | 同上 |
| S4 | ⑦ 委派 | 父结果：`outcome != "OK"`、`meta.subagent.stop_reason == "TEAM_BUDGET_EXCEEDED"`、`status` 在既有 `SubagentStatus` 内 | 同上 |
| S5 | ② 工具管线 / ⑥ 冻结面 | 不串轴：无 `error/fence`、无 `error/context`；`protocol=1`；事件词表只多一个 `stop_reason` 取值（无新事件类型） | `tests/test_event_vocabulary.py` |
| S6 | ① 回合循环 | 关闭时零回归：缺省配置下所有既有判据不改、全绿；`replay` 逐点相等 | 四道门禁 |
| S7 | 壳（`shell/src/core`） | 熔断轮显示失败态：`endLabelOf` 给出「团队预算超限」（不是「已完成」），通知文案同理 | `shell/tests/groups.test.ts`、`shell/tests/core/notify.test.ts` |

**坏法清单（变异种子）**：① 只在 `turn/end` 写词、`step/end` 仍写 `MODEL_COMPLETED` → S1 红；② 熔断后仍起下一步 → S1 红；③ 不把词加进 `NO_CONTINUE_REASONS` → S2 红；④ 父结果仍落 `status="ok"` → S4 红；⑤ 熔断走 `FENCE_DENIED` 分支 → S5 红；⑥ 预算检查在关闭时也执行（用 0 当上限）→ S6 红；⑦ 墙钟用 `ts` 差 → S2 在回放/慢时钟场景红。

## 6. 分叉（2026-12-21 裁定：全部取推荐值）

- **F1 三个维度是否都做** → **token + 墙钟 + 步数三者都做**。成员跑飞最常见的是墙钟与步数，只有 token 拦不住空转。
- **F2 父结果的失败值** → **复用既有 `io_failed`**（映射到 `TOOL_IO_FAILED`），不新造状态词。
- **F3 一个词还是三个词** → **一个词 `TEAM_BUDGET_EXCEEDED`**；维度由 `turn/end.detail` 那行说明（给人看）与 `usage` 复算（给审计看）。
- **F4 墙钟预算的打断粒度** → **只在步末生效**，不在 provider 调用中途打断。

## 7. 已知代价

1. **回滚后那条记录被读成内核失败**：旧代码的 `stop_reason not in STOP_REASONS` 分支（`tools/subagent.py:473`）会把它当内核失败；日志仍可读，但这是一种「回滚即改变历史解释」的代价。
2. **墙钟不精确**：一次长的 provider 调用可以越过上限，直到步末才收尾——上限是「到边界为止」的约束，不是硬截止。
3. **记账单位是会话，不是团队合计**（apply 期修正）：`subagent-delegation` 要求「成员被熔断后父轮照常拿到结果并决定下一步」，而一条共享总账会让父轮在**同一步**就撞上超限（成员的 token 记在父的读数上），那条场景就无法成立。所以成员继承同一份部署上限、但各自记账；**根 + 成员合计总账**（design 原 §7.3 说的「总量而非人均」）改为 deferred，逐成员/逐目标预留与归还同 DSH 的差距记在 `docs/verification/` 里。
4. **不新增计数事件**：审计要靠 `usage` 与步数复算，读起来比专门的计数器麻烦（换来零协议变更）。
5. **硬上限也压过「模型自己收尾」**：某步模型本来要 `MODEL_COMPLETED` 而这一维恰好越线时，收尾词是预算词（run 的 `session/end` 也是它、CLI 退出码 6）。这是「超限即显式失败」的直接代价：一次刚好在最后一步越过上限的运行不会被读成成功。

## 8. 回滚

`git revert` 整支 change：词表值、配置段、步末判定与 `NO_CONTINUE_REASONS` 的新词消失。见 §7 第 1 条的读法变化。

## 9. DSH 对齐

同 proposal（一手 `fcc0ad46`）：两条 `aligned`（超限是显式结果词、容量按树且不累计）、两条 `simplified`（无预留、限额不分维度）、一条 `deferred`（逐成员 / 按目标预算）；逐条出处见 `docs/verification/agent-team-dsh-parity-review.md`。
