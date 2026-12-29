# agent-team-cancel-propagation：proposal

> 需求来源：BL-05「Lead 轮取消 → 成员取消传播」，任务卡 `/trae/shared/agv2_48859e9e…/BL-05-task-card-2026-12-21.md`（SHA256 `de4ddc95…`）与同目录 `exp-bottom-layer-backlog-2026-12-21.md` §BL-05。
> 基线：`exp/agent-team-0.1.5@e121807`（BL-01、BL-04 已合入）。本分支 `change/agent-team-cancel-propagation` 即自该提交切出，行号以它为准。

## 做什么

人按下「停止」时，**Lead 这一轮连同它名下正在跑的成员一起收尾**，而不是只停根轮、把 N 个成员留在后台继续烧 token：

1. `cancel_session`（`session/host.py`）在置自身取消位之后，把同一 `roster_root` 名下**活着的**成员逐个置取消位。复用既有的 `cancel_child` 通道（C-02），**只发信号、不等待**——`POST /cancel` 的 `202` 必须在成员收尾之前返回。
2. 把「命中哪些成员」抽成 `cancel_members`，`stop_members` 复用它：置位 + 等收尾这条路径与取消路径从此**同一份筛选口径**（`entry.roster_root == root_session_id`），不新增第二处遍历。
3. 新增 `tests/test_team_cancel_propagation.py`，把 C1–C5 钉成判值判据，含三条关键反例：根空闲不级联、别的根的成员不受牵连、`interrupt_agent` 仍只命中单目标。
4. 规格 delta 把「取消是否级联」写成一条 Requirement（含「根空闲不级联」反例），并把 `stop_members` 的退化路径（根句柄缺失 → 只置位、立即返回、不等待）写清。

## 不做什么

- **不改 `interrupt_agent` 的单目标语义**：它只命中发送方 roster 里的目标（`host.py:1206`、`team_messaging.py:290`），级联不影响它。
- **不改 M12 的 `subagent` 取消语义**（`shield` + 二次等待），也不把它抽成公共抽象：两处形状不同，统一会扩大 M12 的验收面。
- **不加 `stop_reason` / `ToolOutcome` / 错误码新词**；不改 `POST /sessions/{id}/cancel` 的 `202 {"cancelled": true}` / `200 {"cancelled": false}` 口径（已冻结）；`protocol` 仍 `1`。
- **不做暂停 / 恢复、不做成员级联的进度上报、不写新事件**。
- **不改 `team_stop` 的行为**（它已经是显式逐只停）。
- **不碰 UI / 壳，不改 `cli/host.py`**：端点已把 `cancel_session` 的返回值映射好，级联全在 `cancel_session` 内部完成。
- **不做空闲回收**（BL-03）：本 change 只做取消传播。

## DSH 对照

- **DSH 这么做**：子会话的取消是父侧的显式信号，父取消按既有传播语义传到仍在跑的子会话，父不留下孤儿任务（`02-architecture-and-boundaries.md` §5「父取消按既有 M12 语义传播到子会话」；一手出处见 `docs/dsh-reference/` 的 subagent 章节索引）。
- **mini 版故意简化**：成员是**跨轮存活**的后台任务（C-10），不是一次性 subagent，所以传播点不在 `tools/subagent.py` 的 `shield` 那里，而在宿主取消面 `cancel_session`：只置位、不等待，收尾仍由成员自己的取消路径完成。代价是 `POST /cancel` 返回时成员可能还没写完 `session/end`（最多等 `MEMBER_STOP_TIMEOUT_SECONDS` 才自然收尾，判据带硬上限），这一点写进 design §3.3。

## 风险与代价

- **人停 Lead 会连带停队友**：这是「停止」的语义（A 案），不是副作用；写进规格，不留给下一个人猜。
- **取消面从「零等待」变成「零等待 + N 次置位」**：置位是同步内存写，`202` 的返回时刻不变；不加锁、不加任务。
- **成员的 `session/end` 会在根轮之后才出现**：两个日志各自独立，`seq` 互不影响；判据用轮询等到收尾，不用 `sleep` 猜。
- 判据会在「有人把级联删掉」或「有人把筛选放宽成全部 `children`」时立刻变红——这是本 change 的主要价值。

## 规模

1 处代码（`host.py` +23 −7，含注释）+ 1 个测试文件（+370）+ 5 份 change 文档 + 3 份 verification 文档；**代码与测试合计 400 行**，正好在单 PR ≤400 改动行 / ≤20 文件（11 个文件）之内，不拆段。
