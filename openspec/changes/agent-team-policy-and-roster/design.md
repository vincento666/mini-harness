# agent-team-policy-and-roster：design

> 终稿（2026-12-21）：F1–F4 已按人裁决落定（F1 新增 `TEAM_NAME_TAKEN`、F2 v1 不做定时回收、
> F3 存活在既有回合循环里、F4 `team_stop` 等收尾）。基线 `exp/agent-team-0.1.5@65fd9d98`；
> 行号以该提交为准。

## 1. 目标与非目标

**目标**：给 Team 一个默认关闭的策略面——Lead 能建、能停、能看见成员，成员在进程内跨轮存活
并停在 `idle`；创建入口必须消费 C-06 留下的两处未接线（登记返回的 `bool`、`MAX_MEMBERS`）。

**非目标**：消息与寻址（C-07 已交付）、预算（C-08）、模型分级（`team-model-tiering`）、
壳（C-11）、嵌套/fork/worktree/持久 roster。

## 2. 形状

### 2.1 配置（O1 修正后：`[team.presets.*]`）

`[team]` 接受 `enabled`、`budget`（C-07 / C-08 已落）与 `presets`（`team-preset-hot-reload`
的 O1 修正）。成员的工具面与 persona 取自 `[team.presets.<name>]` 这张编译表；**没有这张表时**
成员 preset 映射既有的 `[subagent].presets` 与 `allowed_presets` 白名单（与本文初稿的落地
形态逐点相同，旧键不静默丢弃）。`team_spawn` 的 `preset` 只接受当前表里的 id；写别的得到
`TOOL_ARGS_INVALID`。理由：第二张 preset 表会变成第二份真相；O1 的裁定是让 Team 有自己
的部署表、`[subagent]` 只服务普通 subagent，两者不并存为成员来源。

### 2.2 工具面（只在 Team preset 出现）

```python
team_spawn(name: str, task: str, preset: str | None = None) -> ToolResult
team_stop(name: str) -> ToolResult
# C-07 已有：send_message / list_agents / wait_agent / interrupt_agent
```

`name` 匹配 `^[a-z][a-z0-9_-]{0,31}$`（小写、可读、可寻址，与 roster 寻址键同一套规则）。
两个工具都带 `team` 能力标记，只在有 Team 通道的会话里注册；`mutates=False`（与
`subagent` 同口径），因此不进审批门，但进 `PLAN_BLOCKED_TOOLS`。

### 2.3 宿主侧的创建序列（`tools/subagent.py` + `session/host.py`）

```python
def spawn_member(request, parent, *, parent_tool_call_id) -> SubagentOutcome:
    # 0) 深度 / 额度（max_active = MAX_MEMBERS）——被拒时是既有结果词
    # 1) 建子日志（EventLog.start）
    # 2) 宿主登记 register_child_started(..., name=..., preset=...)：返回 bool
    #    False（同一 roster 重名）→ 回滚额度 + 删掉刚建的空日志，不启动子会话
    # 3) create_task(run_session_env(...))，句柄存进父会话的 DelegationState.member_tasks
    # 4) 立刻返回 OK；成员在后台跨轮存活
```

第 2 步的查重与登记是同一次同步调用（没有 await），因此不存在两个同名都成功的窗口；
重名只留下一个可回滚的空文件，不留条目、不留运行中的子会话。普通 `subagent` 也走同一段
创建序列，只是 `name=None`，登记必然成功、行为逐点不变。

### 2.4 成员身份与存活（`loop/turn_loop.py`）

- 身份的唯一来源是 `SessionSettings.team_member_name`（只由 `team_spawn` 填，进程内、
  不进 `session/start`）；`preset` 沿用既有的 `SessionSettings.subagent_preset`。
- `run_session_env` 在停轮判定之后：普通子代理照旧收会话；成员把「取不到消息」换成
  `wait_team_message`（在同一个循环里阻塞，不新增第二条循环，ADR-0071）。
- `cancel` 已置位 → 不等待；`TEAM_BUDGET_EXCEEDED` → 直接收尾，不被当成「还能等」。

### 2.5 回收（`session/host.py`）

`stop_members(state, root_session_id=...)`：取消 roster 内全部成员，等
`DelegationState.member_tasks` 收尾（上限 `MEMBER_STOP_TIMEOUT_SECONDS`，超时只影响等待）。
三条触发路径，v1 没有定时器：

1. `team_stop(name)` → `HostTeamChannel.stop`：取消 + 轮询到条目消失，返回时已 `ended`；
2. 根会话收尾 → `_run_turn` 的 ENDED 分支、`DELETE /sessions/{id}`、`shutdown`；
3. 宿主退出 → `shutdown` 对每个根会话各调一次。

## 3. 机制（谁在何时做什么）

1. Lead 的模型调 `team_spawn(name, task, preset)`；工具只做参数校验与结果词映射。
2. 派发层先过 plan 围栏（`team_*` 与 `subagent` 同表，`DENIED_BY_PLAN`）。
3. 策略走 §2.3 的四步；登记失败是 `TEAM_NAME_TAKEN`，不是异常。
4. 成员从空上下文起跑；`turn/end` 之后停在 `idle`，等 Inbox 消息。
5. 消息到达（C-07 的 `Inbox`）→ 在同一循环的轮边界开新轮，回到 `running`。
6. `team_stop` / 根收尾 → 取消并等 `session/end`；成员收尾按 C-07 给 Lead 发完成通知。

## 4. 语义

### 4.1 名字

- 唯一性范围是**同一 `roster_root` 的活条目**（C-06 已定义）；`ended` 之后同名可复用。
- 重名是**结果词**：`TEAM_NAME_TAKEN`（新增），MUST NOT 产生条目、MUST NOT 留下运行中的
  子会话；第一个成员的状态与日志逐字不变。
- 名字 MUST NOT 从 `title` 派生（`title` 可重复，C-06 F1）。

### 4.2 额度

- `DefaultSubagentPolicy.max_active` 的默认值直接取 `MAX_MEMBERS`（= `MAX_ACTIVE_SUBAGENTS`），
  成员与普通 `subagent` 计入同一份 `delegation.active`；第 9 个返回
  `ACTIVATION_LIMIT_REACHED`。
- `list_agents` 的 `meta.max_members` 是同一常量的读面消费者（Lead 据此知道还剩几格）。
- MUST NOT 新增 `[team] max_members`、MUST NOT 新增独立计数器、MUST NOT 抬 ADR-0036 默认。

### 4.3 存活、idle 与回收

| 事实 | 判据 |
| --- | --- |
| `running` | 活条目在、子日志末条不是 `turn/end` |
| `idle` | 活条目在、子日志末条是 `turn/end`（C-06 的派生函数，本 change 第一次端到端可达） |
| `ended` | 活条目已摘、索引里有 |

- 等消息发生在轮边界，C-07 的「只在轮边界投递」纪律不变。
- 取消优先；预算优先于存活（`TEAM_BUDGET_EXCEEDED` 不等待）。
- 回收只有三条路径（§2.5）；MUST NOT 用定时器扫 `idle`（F2：8 个封顶下收益小，
  定时器会变成第二份真相）。
- `wait_agent` 对 `idle` 成员立即返回（末条 `turn/end` 已被 `_target_busy` 判为不忙）。

### 4.4 权限与边界（不放开）

- 成员审批门仍 `UNAVAILABLE`，不拿 `present` / `ask_user`（C-07 已过滤）。
- 成员再调 `team_spawn` → `DEPTH_EXCEEDED`（`MAX_DEPTH = 1`）。
- plan 模式 active 时 `team_spawn` / `team_stop` → `DENIED_BY_PLAN`，内容以「计划模式：」
  开头（与 `subagent` 同词同前缀；`exit_plan_mode` 不受影响）。
- 写入仍只由部署决定；本 change 不增加任何放行开关。

### 4.5 错误词表（不新造多余的词）

| 情形 | 结果词 |
| --- | --- |
| 重名 | `TEAM_NAME_TAKEN`（新增，F1） |
| 第 9 个成员 | `ACTIVATION_LIMIT_REACHED`（既有） |
| 成员建成员 | `DEPTH_EXCEEDED`（既有） |
| 停一个不存在/已结束的成员 | `TEAM_TARGET_UNKNOWN`（C-07 既有） |
| 未知 preset / 非法名字 | `TOOL_ARGS_INVALID`（既有） |
| 无 Team 通道（开关关） | `TOOL_IO_FAILED`（与 C-07 的 `_no_channel` 同一口径） |
| 停一个卡在轮中的成员超过等待上限 | `TOOL_TIMEOUT`（既有词） |

## 5. seam 与测试策略

| # | seam | 判据（外部可观察值） | 判据文件 |
| --- | --- | --- | --- |
| S1 | ⑦ 委派 | 建成员后条目 `running` / `depth=1` / 父是 Lead；十键不含 `name`/`preset`；`list_agents` 按名字列出；白名单外的 preset 与非法名字都是 `TOOL_ARGS_INVALID` | `tests/test_team_policy_roster.py::test_a_spawned_member_is_visible_and_listed`、`::test_an_unknown_preset_or_bad_name_is_invalid_args` |
| S2 | ⑦ 委派 | 重名 → `TEAM_NAME_TAKEN`、无新子日志、无新条目、第一个不变；登记返回假的兜底同样回滚 | `::test_a_duplicate_member_name_is_refused_without_a_child_log`、`::test_a_refused_registration_leaves_no_half_registered_child` |
| S3 | ⑦ 委派 | 上限 2 时第 3 个被拒；额度满时第 9 个被拒且无条目 | `::test_the_third_member_is_refused_when_the_limit_is_two`、`::test_the_ninth_member_is_refused_without_an_entry` |
| S4 | ① 回合循环 | 一轮收尾后 `idle`；来消息后 `turns` +1 且来源是 agent；`team_stop` 后 `ended` | `::test_a_member_idles_between_turns_and_a_message_wakes_it` |
| S5 | ① 回合循环 | `TEAM_BUDGET_EXCEEDED` 收尾后不再开轮、同词 `session/end` | `::test_a_budget_cut_member_does_not_wait_for_more_messages` |
| S6 | ② 工具管线 | 两个工具只在 Team 会话里出现 | `::test_the_member_tools_are_team_only` |
| S7 | ② / 围栏 | plan 拦截无子日志；成员建成员 `DEPTH_EXCEEDED` | `::test_plan_mode_denies_team_spawn_without_a_child_log`、`::test_a_member_cannot_spawn_another_member` |
| S8 | ⑥ CLI 黑盒 | 根收尾后两个 idle 成员都 `ended`、无残留；冻结面复用既有判据 | `::test_the_root_close_reclaims_every_member`、`tests/test_cli_host_protocol_surface.py` |

**坏法清单（变异种子）**：① 去掉登记返回值消费 → S2 兜底红；② 失败后不回滚空日志 →
S2「无新日志」红；③ `max_active` 抄成字面量 16 → S3 红；④ 存活循环把预算词当「继续等」→
S5 超时红；⑤ `team_*` 注册进普通会话 → S6 红；⑥ 根收尾不回收 → S8 红；⑦ plan 表漏
`team_spawn` → S7 红；⑧ 成员轮收尾直接 `session/end` → S4 的 `idle` 红；
⑨ 去掉 preset 白名单校验 → S1 的 `TOOL_ARGS_INVALID` 红。

## 6. 分叉（已裁定）

- **F1 重名用什么词**：新增 `TEAM_NAME_TAKEN`（裁定）。重名与参数格式错是两类事实，
  模型与壳能分开处理。
- **F2 `idle` 是否自动回收**：v1 无定时器，只走 `team_stop` / 根收尾 / 宿主退出（裁定）。
- **F3 存活循环放哪**：既有 `run_session_env` 里多一个「阻塞等消息」的分支（裁定），
  符合 ADR-0071「不得新增第二条循环」。
- **F4 `team_stop` 是否等待收尾**：取消后等条目消失再返回（裁定）。

## 7. 已知代价

1. **8 个 idle 成员常驻**：每个成员持有自己的 `EventLog` 与 `SessionEnv`，内存随 roster
   规模走；封顶是 `MAX_MEMBERS`。
2. **忘 stop 就占额度**：Lead 不显式停，成员会一直占着那份 8 的名额，直到根会话收尾。
3. **登记失败会先建一个空日志再删掉**：查重必须拿到子会话的 session id/日志路径，
   代价是一次 `touch` + `unlink`；换来的是「没有第二条预检回调」。
4. **成员身份在设置里**：`team_member_name` 是进程内字段，不进 `session/start`；
   跨重启不恢复（1.1 R-1 的已裁代价）。
5. **`idle` 等待是 20 ms 轮询**：与 `wait_agent` 同一取舍，不新增通知通道。
6. **preset 成员的工具面由 preset 决定**：`bind_tool` 用 preset 编译表替换工具面，Team 工具
   不自动并入（C-07 既有口径，本 change 不改）；不带 preset 的成员才有 `send_message`。
   Lead 仍可向 preset 成员发消息，成员收尾通知也照发——只是成员不能主动开口。

## 8. 回滚

`git revert` 整支 change：两个工具、成员存活分支与回收一起消失，成员回到「一轮收尾即
`ended`」（C-07 行为）。没有 durable 形状变化、没有新事件、没有协议面变化、没有数据迁移。

## 9. DSH 对齐

沿用 `docs/verification/agent-team-dsh-parity-review.md` §3 的结论（一手 `fcc0ad46`）：
名字寻址不授权、单份额度、扁平 roster 为 `aligned` / `simplified`（mini 设计选择），
冷恢复为 `deferred`。新增的 `TEAM_NAME_TAKEN` 与「无定时器回收」都按 **mini 设计选择**
记账，不写成对齐。

## 10. 与 propose 稿的偏差（待人复核）

1. **preset 来源**：propose 写 `[team.presets.<id>]`，实现改为复用 `[subagent].presets` +
   `allowed_presets`（§2.1）。少一张表、少一份真相；代价是 Team 不能单独定义一套 preset。
2. **没有新模块**：propose 计划 `tools/team_spawn.py`；两个工具并进 `tools/team_messaging.py`
   以避免 `components → team_spawn → components` 的模块环（工具面同源）。
3. **成员任务句柄**：新增 `DelegationState.member_tasks` 与 `SessionSettings.team_member_name`
   两个进程内字段；都不进 `view()`、不落盘。
