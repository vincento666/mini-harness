# agent-team-idle-reclaim：proposal

> 需求来源：BL-03「成员 `idle` 回收策略」，任务卡 `/trae/shared/agv2_48859e9e…/BL-03-task-card-2026-12-22.md`（SHA256 `f9c0c529…`）。
> 基线：`exp/agent-team-0.1.5@7b8e3eb`（= BL-01 + BL-04 + BL-05；远端 `change/agent-team-cancel-propagation` 的 head）。本分支 `change/agent-team-idle-reclaim` 自它切出，行号以它为准。
> 人已定两条 L1：配置键放 `[team] idle_timeout_seconds`（**默认 0 = 关闭**）；回收后的终态**沿用最后一轮 `stop_reason`**，不新增词、不新增事件。

## 做什么

给成员补一条**运行期存活上限**：Lead 派出去、任务已收尾的成员现在会无限期停在 `idle` 等消息，8 个就把 `MAX_MEMBERS` 占满，Lead 再也建不出人。本 change 让「等太久没人用」的成员按**既有的收尾路径**自然结束，把额度还回去：

1. 新配置 `[team] idle_timeout_seconds`（浮点，`0` = 关闭，**默认 `0`**）落到 `SessionSettings.team_idle_seconds`；成员经 `_child_settings` 的 `replace(parent, …)` 自动继承，不需要第二处接线。
2. `wait_team_message(env, cancel, timeout)`：`timeout > 0` 时按**单调时钟**截止，到点返回 `None`；`timeout == 0` 时逐点保持今天的无限等待。调用点（`loop/turn_loop.py:2085`）把 `env.settings.team_idle_seconds` 传进去。
3. 超时返回 `None` 之后走**已有**的 `break` → `end_session(stop_reason=turn.stop_reason, …)`：不新增分支、不新增词、不新增事件。额度归还（`delegation.active -= 1`、`member_tasks.pop`）与摘条目（`child_finished` → `drop_child`）在既有收尾回调里自动收敛，**宿主一行不改**。
4. 新增 `tests/test_team_idle_reclaim.py`，把「默认关＝逐点等价基线」「超时能真的回收」「超时前有消息就不回收」「终态词沿用最后一轮」「取消优先且收尾唯一」钉成判值判据。
5. 规格 delta 改两处既有 Requirement（idle 等待上限、回收路径清单）与一处 `[team]` 键表，不新增 Requirement 家族。

## 不做什么

- **不新增 `stop_reason` / `ToolOutcome` / 错误码词**：回收沿用最后一轮 `stop_reason`。加词即升 L3，代价是读面「回收」与「正常结束」不可区分——本卡取舍是**先不区分**，等有消费者再裁。
- **不做**回收后自动重建同成员、成员排队 / 优先级、Lead 侧回收提醒（需要新消息类型）。
- **不改** `stop_members` / `cancel_session` / `team_stop` / `interrupt_agent` 的既有语义（BL-04 / BL-05 已定且已验收）。
- **不改** `MEMBER_POLL_SECONDS`（轮询保留；超时判定用单调时钟，不用轮询次数推算）。
- **不补** `[team]` 的未知键校验口径（既有口径不变：只多认一个键名）。
- **不改** 读面十键、`GET /sessions` 形状、`session/start` 键集合、`/health` 能力面；不碰 UI / 壳。
- **不碰** `session/host.py`（只读核对）、`tools/**`、`events/**`、`cli/host.py`。

## DSH 对照

- **DSH 这么做**：子会话的生命周期由父侧显式管理（取消、等待、收尾都是父侧动作），没有「子会话自己等消息」这一层；因此没有可对齐的「idle 上限」机制（`docs/dsh-reference/` 的 subagent 章节；一手出处见该索引指向上游 README 与包文档）。
- **mini 版故意简化**：成员是**跨轮存活**的后台任务（C-10），比 DSH 的子会话多一个「轮边界等消息」的状态。本 change 不给这个状态新增机制，只在**同一个等待循环**上加一个可选的死线——关闭时逐点等于今天。代价：读面无法区分「被回收」与「自己结束」（取舍见上「不做什么」），因此也没有给宿主加任何回收计时器（回收发生在成员自己的协程里，额度与条目沿既有收尾回调收敛）。

## 风险与代价

- **默认关 = 零行为变化**：不配 `[team] idle_timeout_seconds` 时，等待循环的时间行为与基线逐点相同（判据 I2 用静默窗口钉住，不是靠代码审阅相信）。
- **`[team]` 已知键表必须多一个词**：未知键闸门在 `build_team_budget` 里（`config/assembly.py:253`），任务卡「不得改 `build_team_budget`」与本卡「键放 `[team]`」在同一处冲突，见 design §7 的**契约缺口 D-1**（一行字面量，语义不变；已上报待人裁）。
- **取消 vs 超时的终态**：任务卡 I5 期望 `ABORTED`，基线实测是「沿用最后一轮 `stop_reason`」（probe 证据见 design §2 第 9 条），见**契约缺口 D-2**；本 change 按实测语义写判据（取消优先 = 单次收尾且词不变），不修改 BL-04 / BL-05 的冻结语义。
- **判据的坏法**：忽略 `timeout`、把默认值改成正数、让超时路径写专用词或二次 `end_session`，三条都必须变红（见 verification-contract §5）。

## 规模

代码 `src` 约 55 行（`turn_loop.py` +18 −4、`settings.py` +4、`config/assembly.py` +22、`session/assembly.py` +4）+ 判据 `tests/test_team_idle_reclaim.py` 约 230 行 + 5 份 change 文档 + 2 份 verification 文档。**代码与测试合计约 290 行 / 9 个文件**，在单 PR ≤400 改动行、≤20 文件之内，不拆段。
