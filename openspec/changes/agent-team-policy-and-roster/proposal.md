# agent-team-policy-and-roster（Agent Team C-10）：proposal

> 基线 `exp/agent-team-0.1.5@65fd9d98`（原 `change/agent-team-c09-dsh-parity@6deba49`，已 rebase 到 exp）。**本分支已含 C-06 / C-07 / C-08 的代码**（`MAX_MEMBERS`、`Inbox`、`TEAM_BUDGET_EXCEEDED` 都在，各自的 `openspec/changes/<id>` 未归档、主规格未 sync），因此本 change 直接消费它们。**只写规格，不含产品代码**；UAT 场次骨架见 `docs/verification/agent-team-policy-and-roster-uat.md`。
> 范围取 `docs/agent-team/README.md` 的 C-10 行与 `01-roadmap.md` 2.1 的 2026-12-20 拆分：条目形状与 roster 归 C-06，**Team 开关 / preset / `team_*` 工具 / 跨轮存活 / `idle` 回收归本 change**。

## 术语

- **Team profile**：部署侧的 Team 策略装配（开关 + preset 表 + 工具面），默认关。
- **成员**：被 Lead 经 `team_spawn` 创建、在 roster 里可寻址的子会话。
- **存活**：宿主进程内的跨轮存在（重启不保留，1.1 R-1）。

## Why

C-06 与 C-07 已经把「成员数据结构」与「消息通道」交出来了，但**没有任何产品路径能产出一个成员**：

1. **命名入口不存在**：`name` 的唯一入口是 `register_child_started(..., name=…)`，而唯一调用点只传四个参数（`src/mini_harness/session/host.py:1238`），命名入口是 C-10 的 `team_spawn`。因此 C-06 的 UAT 场次 U1（`idle`）、U3（命名与查重）、U4（7 普通 + 2 成员）至今**不可达**（`docs/verification/team-member-surface-uat.md` 的「可达性」表）。
2. **C-06 验收留下两处风险，本 change 必须接住**：
   - **`register_child_started` 的 `bool` 在唯一调用点被丢弃**（同上）：重名时宿主「不登记、返回 `False`」，但子会话已经 spawn 并在跑。今天这等于**静默半登记**——它既不在 roster 里、也没有任何结果词，模型以为建成了。C-10 是第一个会传 `name` 的调用方，必须把这个布尔变成结果。
   - **`MAX_MEMBERS` 没有产品消费者**（`src/mini_harness/session/delegation.py:20`）：只有测试引用它，产品路径一个字没读。上限因此是「测得到、用不上」。C-10 的 `team_spawn` 与 roster 读面必须是它的消费者。
3. **`idle` 端到端仍不可达**：C-07 的取件是非阻塞的（`take_team_message` 取不到就 `break`，`loop/turn_loop.py:2013-2020`、`:2059-2065`），成员轮收尾后在同一次同步收尾里 `session/end`。没有「活着的 idle」，Phase 2 的三态就只有 `running` / `ended`。
4. **switch 已经存在，不得再造**：C-07 已落 `[team] enabled`（默认 `false`，`components.py` 的 `with_team` 只在开关为真时接通道）。本 change 消费它，MUST NOT 引入第二个开关。

## What Changes

1. **Team profile 开关**：消费 `[team] enabled`（默认 `false`），关闭时与基线逐点等价；成员的 preset 与 persona **复用既有的 `[subagent].presets` + `allowed_presets`**（不新增 `[team.presets]` 第二张表；`model` 归 Phase 3 的 `team-model-tiering`）。
2. **`team_spawn(name, task, preset?)`**：成员的唯一创建入口。**spawn 前用宿主 roster 查重**；同时**消费 `register_child_started` 的返回值**——登记失败时 SHALL 取消该子会话并等它收尾，结果词 `TEAM_NAME_TAKEN`，MUST NOT 留下未登记的 `running` 子会话。
3. **成员额度消费 `MAX_MEMBERS`**：`team_spawn` 读这个常量（不抄字面量），第 9 个返回既有 `ACTIVATION_LIMIT_REACHED`；roster 投影与壳的上限显示同源。MUST NOT 新增 `[team] max_members`。
4. **成员存活与回收**：成员在一轮收尾后 SHALL 停在 `idle`（活条目仍在、子日志末条 `turn/end`），等 Inbox 消息再开新轮；`team_stop(name)` 显式收尾；**根会话收尾时 MUST 取消并等其 roster 内全部成员收尾**（无孤儿）。v1 MUST NOT 有自动回收定时器。
5. **plan 模式硬拦 `team_*`**（D7），与 `subagent` 同词 `DENIED_BY_PLAN`。
6. **权限不放开**：成员审批门仍 `UNAVAILABLE`、无 `ask_user`、不能建成员（`DEPTH_EXCEEDED`）；写入仍由部署 `--allow-auto-approval` + 沙箱档决定。
7. **零协议变更**：不新增 durable 事件、不改 `protocol`、不动 `GET /sessions` 十键。

## 明确不做

- 消息、寻址、队列、打断工具（C-07 已交付；本 change 只消费 `TeamChannel`）。
- 预算/熔断（C-08 已交付）；模型分级（`team-model-tiering`）。
- 壳面板、任务板、成员加法端点（C-11）。
- 嵌套团队（成员不可再建成员）、fork、worktree、持久 roster、跨重启恢复。
- 人 → 成员的直接消息（Phase 4）、审批上抛（Phase 4）、`ask_user`。
- 抬 `maxMembers`、新增独立 Team 计数器、改 ADR-0036 默认。

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| C-06 `team-member-surface` | 本分支已含（代码在，未归档） | 提供 `ChildEntry` 的三字段、`roster_of`、`derive_member_status`、`MAX_MEMBERS`；本 change 消费并接住它的两处风险 |
| C-07 `agent-team-messaging` | 本分支已含（代码在，未归档） | 提供 `[team] enabled`、`Inbox`、`send_message` / `list_agents` / `wait_agent` / `interrupt_agent`、寻址与 `notify_lead`；本 change 只加创建与存活 |
| C-08 `agent-team-budget-and-limits` | 本分支已含（代码在，未归档） | 熔断会在轮边界打断成员，本 change 的存活循环 MUST 尊重它（不吞掉 `TEAM_BUDGET_EXCEEDED`） |
| D3 / D7 | 已拍板（2026-12-20） | 共享底座、plan 拦截 |
| C-11 `shell-agent-team-mvp` | 同步 propose | 本 change **阻塞 C-11**（没有成员生产者，面板无数据） |

## 改动白名单（唯一写者）

本分支只写 `openspec/changes/agent-team-policy-and-roster/**` 与 `docs/verification/agent-team-policy-and-roster-uat.md`。`src/**`、`shell/**`、`tests/**`、`openspec/specs/**`、`main` 一律不碰。

apply 阶段的落地面（另立分支）：`src/mini_harness/tools/team_messaging.py`（两个成员工具，与四个消息工具同一处，避免模块环）、`src/mini_harness/tools/subagent.py`（`spawn_member` 与登记返回值消费）、`src/mini_harness/session/host.py`（`register_child_started` 返回值的消费点、`stop_members` 回收）、`src/mini_harness/loop/turn_loop.py`（成员在轮边界阻塞等消息，同一循环）、`src/mini_harness/loop/settings.py`（`team_member_name` 进程内字段）、`tests/test_team_policy_roster.py`。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | 开关关：`team_*` 不在工具表、`[team]` 段不改变任何既有行为；`protocol=1`、`GET /sessions` 十键不变 | 四道门禁 + `tests/test_cli_host_protocol_surface.py` |
| A2 | 成员可见：`team_spawn` 后立刻 `GET /sessions` 有一条 `status == "running"`、`depth == 1`、`parent_session_id` 是 Lead，且 `list_agents` 能按名字列出它 | `uv run pytest tests/test_team_policy_roster.py -k spawned` |
| A3 | **风险①接住**：同 roster 内重名 `team_spawn` 返回 `TEAM_NAME_TAKEN`，不新建子日志、不留 `running` 条目，第一个成员状态不变 | 同上 `-k duplicate` |
| A4 | **风险②接住**：`team_spawn` 的额度来自 `MAX_MEMBERS`（改常量则拒绝点跟着动）；第 9 个成员 `ACTIVATION_LIMIT_REACHED`、无条目残留 | 同上 `-k max_members` |
| A5 | 存活：成员一轮收尾后 `status == "idle"`（不是 `ended`），给它发一条消息后回到 `running`、开新轮；`team_stop` 后 `ended` | 同上 `-k idle_alive` |
| A6 | 回收：根会话收尾 → 其 roster 内成员全部 `ended`，无 `running` 残留 | 同上 `-k reclaim` |
| A7 | 边界：成员再调 `team_spawn` → `DEPTH_EXCEEDED`；plan 模式调 `team_spawn` / `team_stop` → `DENIED_BY_PLAN`；成员审批门仍 `UNAVAILABLE` | 同上 `-k fences` |
| A8 | 零回归：普通 `subagent` 三类路径的 `tool/result` 与文本逐字不变；`TEAM_BUDGET_EXCEEDED` 仍能把成员按预算收尾（存活循环不吞它） | 同上 `-k no_regression` |

## 回滚

`git revert` 整支 change：两个 Team 工具、preset 表装配、存活循环与回收一起消失，`team_*` 不再出现在任何工具表；已写下的成员日志仍是合法子会话日志（没有新事件类型）。回滚后重名登记重新变成「登记失败但不报」，那是 C-06 的既有状态，不是新债。

## 可逆性

**代码完全可逆**。没有 durable 格式变更、没有新事件、没有协议面变化、没有数据迁移；配置里的 `[team]` 段在回滚后若含 `presets` 会变未知键（`CONFIG_UNKNOWN_KEY`），部署侧删段即可。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| `register_child_started` 返回 `bool`，唯一调用点丢弃（`session/host.py:1238`） | measured（读码，`7f23008`） |
| `MAX_MEMBERS = MAX_ACTIVE_SUBAGENTS`（`session/delegation.py:17-20`），产品无消费者 | measured（全仓 `grep -rn MAX_MEMBERS src/` 只命中定义与注释） |
| C-06 的 U1/U3/U4 在 C-06 端点上不可达 | measured（`docs/verification/team-member-surface-uat.md` 可达性表） |
| C-07 的取件非阻塞，成员轮收尾即收会话 | measured（`loop/turn_loop.py:2013-2020`、`:2059-2065`，`7f23008`） |
| `[team] enabled` 已由 C-07 落地，默认关 | measured（`components.py` 的 `with_team` + C-07 design §10 的 D2 修正） |
| 成员 idle 期间不自动回收是 v1 的合理取舍 | judged（见 design §6 F2，待人裁） |

## DSH 对齐

一手出处见 `docs/verification/agent-team-dsh-parity-review.md` §3（`fcc0ad46`）；本 change 不新增 DSH 断言，只沿用已有结论：

- **aligned**：成员有名字、可按名字寻址且名字不授权、容量只有一套账（每树 8、`maxMembers` 在 DSH 已移除）——同 C-06 的三条。
- **simplified（mini 设计选择）**：扁平 roster 由宿主进程内持有；DSH 没有独立名册，成员从 subagent 目录派生。
- **deferred**：成员的冷恢复（DSH `descriptor` v3）；mini 的成员只活在宿主进程内。
