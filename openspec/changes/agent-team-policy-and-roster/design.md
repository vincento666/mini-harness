# agent-team-policy-and-roster：design（提纲）

> **提纲，不是终稿**：分叉处只给推荐与理由，等人审后再展开。基线 `change/agent-team-c09-dsh-parity@6deba49`；**apply 基线**是 C-06/C-07/C-08 合入后的分支头，行号以 C-06 `bc98637` 为准。

## 1. 目标与非目标

**目标**：给 Team 一个默认关闭的策略面——Lead 能建、能停、能看见成员，成员在进程内跨轮存活并停在 `idle`；创建入口必须消费 C-06 留下的两处未接线（登记返回的 `bool`、`MAX_MEMBERS`）。

**非目标**：消息与寻址（C-07 已交付）、预算（C-08）、模型分级（`team-model-tiering`）、壳（C-11）、嵌套/fork/worktree/持久 roster。

## 2. 形状

### 2.1 配置（`[team]` 段，校验在装配期）

```toml
[team]
enabled = false                 # C-07 已落；本 change 消费，不重定义

[team.presets.explorer]
tools = ["read", "glob", "grep"]
persona = "你只负责调研，不改任何文件。"
# model 归 team-model-tiering（本 change 不认识这个键）
```

`[team]` 只接受 `enabled`（bool）与 `presets`（表）；`[team.presets.<id>]` 只接受 `tools` / `persona`（`model` 由 `team-model-tiering` 的 delta 加入，两者串行）。未知键 `CONFIG_UNKNOWN_KEY`、类型错 `CONFIG_INVALID_VALUE`，均在会话开始前失败、不建日志。

> 主规格的「配置文件只承载设置类字段」那条长要求本 change 不改写（重述它会让 delta 触发 >500 字符告警）；归档 sync 时把 `team` 并进该键表。

### 2.2 工具面（只在 Team preset 出现）

```python
team_spawn(name: str, task: str, preset: str | None = None) -> ToolResult
team_stop(name: str) -> ToolResult
# C-07 已有：send_message / list_agents / wait_agent / interrupt_agent
```

`team_spawn` 的 `preset` 是**枚举**（部署白名单里的 id），不是自由字符串；`name` 是 `^[a-z][a-z0-9_-]{0,31}$`（小写、可读、可寻址）。两个工具都带既有 `team` 能力标记，因此只在有 Team 通道的会话里注册（`components.py` 的 `with_team` 已按此过滤）。

### 2.3 宿主侧的创建序列（`session/host.py`）

```python
def spawn_member(state, lead_env, *, name, preset, task) -> TeamSpawnResult:
    # 1) 预检：同一 roster_root 的活条目里重名 → TEAM_NAME_TAKEN（不 spawn）
    # 2) 额度：MAX_MEMBERS（= MAX_ACTIVE_SUBAGENTS）与 DelegationState.active 同源
    # 3) 走 Team 策略 spawn（子 env 带 name / preset / roster_root）
    # 4) 消费 register_child_started 的 bool：
    #    False（理论上不可达，竞态兜底）→ cancel 子会话 + 等收尾 → TEAM_NAME_TAKEN
    #    任何一条路径都不许留下「在跑但不在 roster」的子会话
```

## 3. 机制（谁在何时做什么）

1. Lead 的模型调 `team_spawn(name, task, preset)`；工具只做参数校验与结果词映射。
2. 派发层先过围栏与 plan 拦截（`team_*` 与 `subagent` 同表，`DENIED_BY_PLAN`）。
3. 宿主按 §2.3 走四步；第 1 步与第 4 步是同一个不变量的两道闸（预检挡正常路径，`bool` 兜竞态）。
4. 子会话从空上下文起跑一轮；`turn/end` 之后**不立刻收会话**——它是成员，进入「停在 `idle` 等消息」。
5. 有消息到达（C-07 的 `Inbox`）→ 在轮边界开新轮；`team_stop` / 父取消 / 根会话收尾 → 取消并等收尾。
6. 成员收尾 → 摘活条目、走索引 `ended`、按 C-07 给 Lead 发完成通知。
7. 根会话 `session/end` → 取消其 roster 内所有成员并等它们收尾（无孤儿）。

## 4. 语义

### 4.1 名字

- 唯一性范围是**同一 `roster_root` 的活条目**（C-06 已定义）；`ended` 之后同名可复用。
- 重名是**结果词**不是异常：`TEAM_NAME_TAKEN`（新增），且 MUST NOT 产生条目、MUST NOT 留下运行中的子会话。
- 名字 MUST NOT 从 `title` 派生（`title` 可重复，C-06 F1）。

### 4.2 额度

- `team_spawn` 读 `MAX_MEMBERS`（引用 `MAX_ACTIVE_SUBAGENTS` 的同一个值），成员计入同一个 `DelegationState.active`；第 9 个返回既有 `ACTIVATION_LIMIT_REACHED`。
- 本 change MUST NOT 新增 `[team] max_members`、MUST NOT 新增独立计数器、MUST NOT 抬 ADR-0036 默认。
- 普通 `subagent` 与成员共用这一份额度（C-06 的判据继续成立）。

### 4.3 存活、idle 与回收

| 事实 | 判据 |
| --- | --- |
| `running` | 活条目在、子日志末条不是 `turn/end` |
| `idle` | 活条目在、子日志末条是 `turn/end`（C-06 的派生函数，本 change 第一次让它端到端可达） |
| `ended` | 活条目已摘、索引里有 |

- **等消息发生在轮边界**：成员在 `settle_turn` 之后阻塞等待 `Inbox`，因此 C-07 的「只在轮边界投递」纪律不变；MUST NOT 在工具执行中插入消息。
- **取消优先**：`cancel` 已置位时不等待，直接按取消路径收尾（与 C-07 的取件顺序同一取舍）。
- **预算优先于存活**：`TEAM_BUDGET_EXCEEDED` 是停轮理由，存活循环 MUST NOT 把它当成「还能等下一条消息」。
- **回收（v1 无定时器）**：三条路径——`team_stop` 显式停、根会话收尾连带停、宿主退出。MUST NOT 用定时器扫 `idle`（定时器是第二份真相，且在 `MAX_MEMBERS = 8` 的封顶下收益极小）。
- `wait_agent` 对 `idle` 成员 SHALL 立即返回（它已完成一轮），不挂满超时——这是对 C-07 语义的一处收窄，写进本 change 的 delta 场景。

### 4.4 权限与边界（不放开）

- 成员审批门仍 `UNAVAILABLE`，不拿 `present` / `ask_user`（C-07 已过滤）。
- 成员再调 `team_spawn` → `DEPTH_EXCEEDED`（`MAX_DEPTH = 1`）。
- plan 模式 active 时 `team_spawn` / `team_stop` → `DENIED_BY_PLAN`，内容以「计划模式：」开头（与 `subagent` 同词同前缀）。
- 写入仍只由部署决定（`--allow-auto-approval` + 沙箱档 + preset 工具面）；本 change MUST NOT 增加任何放行开关。

### 4.5 错误词表（不新造多余的词）

| 情形 | 结果词 |
| --- | --- |
| 重名 | `TEAM_NAME_TAKEN`（新增，见 F1） |
| 第 9 个成员 | `ACTIVATION_LIMIT_REACHED`（既有） |
| 成员建成员 | `DEPTH_EXCEEDED`（既有） |
| 停一个不存在/已结束的成员 | `TEAM_TARGET_UNKNOWN`（C-07 既有） |
| 未知 preset / 非法名字 | `TOOL_ARGS_INVALID`（既有） |
| 无 Team 通道（开关关） | `TOOL_IO_FAILED`（与 C-07 的 `_no_channel` 同一口径） |

## 5. seam 与测试策略（先坏后好，一次一片）

| # | seam | 判据（外部可观察值） | 测试文件 |
| --- | --- | --- | --- |
| S1 | ⑦ 委派 | 建成员：`GET /sessions` 立刻有一条 `running` / `depth=1` / 父是 Lead；`list_agents` 按名字能列出 | `tests/test_team_policy_roster.py` |
| S2 | ⑦ 委派 | **重名**：`team_spawn` 返回 `TEAM_NAME_TAKEN`、无新子日志、无 `running` 残留、第一个成员不变 | 同上 |
| S3 | ⑦ 委派 | **额度**：第 9 个 `ACTIVATION_LIMIT_REACHED`；`MAX_MEMBERS` 改成 2 时第 3 个被拒（证明它被产品读） | 同上 |
| S4 | ① 回合循环 | **存活**：一轮收尾后 `idle`；来消息后 `running` 且 `turns` 递增；`team_stop` 后 `ended` | 同上 |
| S5 | ① 回合循环 | **预算不被吞**：成员被 `TEAM_BUDGET_EXCEEDED` 收尾后不会因等消息再开一轮 | 同上 |
| S6 | ② 工具管线 | 工具面：Team preset 才有两个工具；普通会话与普通 subagent 都看不到 | 同上 |
| S7 | ② / 围栏 | plan 拦截与嵌套：`DENIED_BY_PLAN` / `DEPTH_EXCEEDED` | 同上 |
| S8 | ⑥ CLI 黑盒 | 冻结面与回收：`protocol=1`、十键不变、无新事件类型；根会话收尾后成员全 `ended` | `tests/test_cli_subagent.py`、`tests/test_team_policy_roster.py` |

**坏法清单（变异种子）**：① 只靠 spawn 后的 `bool`、去掉预检 → S2 的「无新子日志」红（子会话已建）；② 消费 `bool` 但失败后不收尾 → S2 的「无 `running` 残留」红；③ `MAX_MEMBERS` 抄成字面量 16 → S3 红；④ 存活循环把预算词当成「继续等」→ S5 红；⑤ `team_*` 注册进普通会话 → S6 红；⑥ 根会话收尾不回收成员 → S8 红；⑦ plan 拦截表漏 `team_spawn` → S7 红；⑧ 成员轮收尾直接 `session/end`（回到 C-07 行为）→ S4 的 `idle` 红。

## 6. 分叉（待人裁）

- **F1 重名用什么词**：新增 `TEAM_NAME_TAKEN`（**推荐**：重名与参数格式错是两类事实，C-07 已有新增词的先例）vs 复用 `TOOL_ARGS_INVALID`（不动词表，但模型与壳分不清「名字被占」与「名字不合法」）。
- **F2 `idle` 是否自动回收**：v1 无定时器、靠 `team_stop` / 根收尾 / 宿主退出（**推荐**：不加第二份真相，8 个封顶收益小）vs 新增 `[team] idle_timeout_seconds`（能自愈「Lead 忘了停」，但引入定时器真相与判据的时钟依赖）。**这是 `03-decisions-and-risks.md` §7 的开放问题 2，必须人裁。**
- **F3 存活循环放哪**：在 `run_session_env` 既有循环里多一个「阻塞等消息」的停轮理由（**推荐**：符合 ADR-0071「不得新增第二条循环」）vs 宿主侧另起等待协程（会与回合循环争同一份日志写权）。
- **F4 `team_stop` 是否等待收尾**：取消后等 `session/end` 再返回（**推荐**：返回时状态已收敛，壳与 Lead 都不用再轮询）vs 只置取消位就返回（更快，但会让「停完还看见 running」变成常态）。

## 7. 已知代价

1. **8 个 idle 成员常驻**：每个成员持有自己的 `EventLog` 与 `SessionEnv`，不自动回收时内存随 roster 规模走；封顶是 `MAX_MEMBERS`。
2. **忘 stop 就占额度**：Lead 不显式停，成员会一直占着那份 8 的名额，直到根会话收尾或宿主退出。
3. **两处接线是重复的**：预检与 `bool` 消费挡的是同一个不变量；代价是多一次 roster 扫描，换来的是「无论哪条路径都不留半登记」。
4. **`idle` 语义细化会动 C-07**：`wait_agent` 对 idle 成员立即返回，C-07 的既有判据要跟着补一条。
5. **进程内**：宿主重启后成员与其 `idle` 状态一起消失（1.1 R-1 的已裁代价）。

## 8. 回滚

`git revert` 整支 change：两个工具、preset 装配、存活循环与回收消失，成员回到「一轮收尾即 `ended`」（C-07 行为）。没有 durable 形状变化；配置里的 `[team.presets]` 若留着会变未知键，部署删段即可。

## 9. DSH 对齐

沿用 `docs/verification/agent-team-dsh-parity-review.md` §3 的结论（一手 `fcc0ad46`），本 change 不新增断言：名字寻址不授权、单份额度、扁平 roster 为 `aligned` / `simplified`（mini 设计选择），冷恢复为 `deferred`。新增的 `TEAM_NAME_TAKEN` 与「无定时器回收」都按 **mini 设计选择**记账，不写成对齐。
