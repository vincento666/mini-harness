## ADDED Requirements

### Requirement: Team 成员只由 Lead 经 team_spawn 创建

Team 成员 SHALL 只由具备 Team 通道的 Lead 会话经 `team_spawn(name, task, preset?)` 创建；`preset` SHALL 取既有的 `[subagent]` 部署白名单（`allowed_presets`）里的 id，`name` SHALL 匹配 `^[a-z][a-z0-9_-]{0,31}$`。创建 SHALL 在 spawn 之前对同一 `roster_root` 的活条目查重，并 SHALL 消费宿主登记函数的返回值：登记失败时 MUST 取消该子会话并等其收尾，结果词 `TEAM_NAME_TAKEN`，MUST NOT 留下「未登记而仍在运行」的子会话。`team_spawn` MUST NOT 接受模型、工具名或沙箱参数。

#### Scenario: 建成一个可见成员

- **WHEN** Lead 调 `team_spawn(name="scout", task="读 AGENTS.md 首段", preset="explorer")`
- **THEN** 该调用返回成功，`GET /sessions` 立刻有一条 `status == "running"`、`depth == 1`、`parent_session_id` 是 Lead 的条目，`list_agents` 能按名字列出它

#### Scenario: 重名不产生任何东西

- **WHEN** 同一 roster 里已有 `scout`，再 `team_spawn(name="scout", …)`
- **THEN** 结果是 `TEAM_NAME_TAKEN`，没有新的子会话日志、没有新条目、第一个成员的状态与日志都不变

#### Scenario: 登记兜底不留半登记

- **WHEN** 宿主登记函数在 spawn 之后返回假（竞态兜底路径）
- **THEN** 该子会话被取消并收尾，`team_spawn` 返回 `TEAM_NAME_TAKEN`，列表里没有 `running` 残留

#### Scenario: 成员不能建成员

- **WHEN** 一个成员在自己的轮里调 `team_spawn`
- **THEN** 结果是 `DEPTH_EXCEEDED`，不创建子日志

### Requirement: 成员额度消费委派上限

`team_spawn` 与 roster 读面 SHALL 以 `MAX_MEMBERS` 为成员上限，该常量 MUST 引用 `MAX_ACTIVE_SUBAGENTS` 而不是字面量；成员 SHALL 计入同一份活跃计数，`list_agents` SHALL 报告同一个 `max_members`。第 9 个并发成员 SHALL 返回既有 `ACTIVATION_LIMIT_REACHED`，MUST NOT 产生条目、MUST NOT 留下 `running` 残留。本要求 MUST NOT 新增 `[team] max_members` 配置项、MUST NOT 新增独立于委派额度的计数器、MUST NOT 抬高 ADR-0036 的默认值。

#### Scenario: 第 9 个成员被拒

- **WHEN** 同一 Lead 已有 8 个并发成员，再调 `team_spawn`
- **THEN** 结果是 `ACTIVATION_LIMIT_REACHED`，不产生条目，列表里没有第 9 个 `running`

#### Scenario: 上限是同一个数

- **WHEN** 把 `MAX_ACTIVE_SUBAGENTS` 改成 2（测试注入）后连派 3 个成员
- **THEN** 第 3 个被拒，`MAX_MEMBERS` 跟着变，证明产品读的是常量而不是字面量

#### Scenario: 两套入口共用额度

- **WHEN** 一个 Lead 已有 7 个并发普通 subagent，再派 2 个成员
- **THEN** 第 8 个成功、第 9 个返回 `ACTIVATION_LIMIT_REACHED`

#### Scenario: 读面报告同一个上限

- **WHEN** Lead 调 `list_agents`
- **THEN** 结果的 `meta.max_members` 等于 `MAX_MEMBERS`（与策略的 `max_active` 同一个数）

### Requirement: 成员在轮之间停在 idle 并等消息

成员一轮收尾后 SHALL 留在活条目里、`status` 为 `idle`，并在轮边界阻塞等待 Inbox 消息；收到消息 SHALL 开新轮并回到 `running`。等待 MUST 发生在轮边界（MUST NOT 在工具执行中插入消息），`cancel` 已置位时 MUST NOT 等待。`TEAM_BUDGET_EXCEEDED` MUST 按停轮理由收尾，MUST NOT 被当成「还能等下一条消息」。`team_stop(name)` SHALL 取消该成员并等其 `session/end` 后返回。`wait_agent` 对 `idle` 成员 SHALL 立即返回。

#### Scenario: idle 可观察

- **WHEN** 成员的一轮收尾而 Inbox 为空
- **THEN** `GET /sessions` 里该成员 `status == "idle"`，条目仍在，日志末条是 `turn/end`

#### Scenario: 消息把成员唤醒

- **WHEN** 一个 `idle` 成员收到一条团队消息
- **THEN** 它开新轮、`status` 回到 `running`，`turns` 比之前多 1，消息在 `turn/start` 之后落账

#### Scenario: 预算熔断不被存活循环吞掉

- **WHEN** 成员因 `TEAM_BUDGET_EXCEEDED` 收尾
- **THEN** 它不再开新轮（`turns` 不增），会话以同词 `session/end` 收尾

#### Scenario: 显式停止后状态收敛

- **WHEN** 对一个 `idle` 成员调 `team_stop`
- **THEN** 返回时该成员已是 `ended`（活条目消失、索引里有），没有 `running` 残留

### Requirement: 根会话收尾回收其 roster

根会话 `session/end` 时，宿主 SHALL 取消其 `roster_root` 名下仍活着的全部成员并等它们收尾，MUST NOT 留下 `running` 残留或孤儿任务。v1 的回收路径 SHALL 只有三条：`team_stop`、根会话收尾、宿主退出；系统 MUST NOT 用定时器自动回收 `idle` 成员。

#### Scenario: 根收尾带走成员

- **WHEN** Lead 带着 2 个 `idle` 成员收尾
- **THEN** 这两个成员都变 `ended`，列表里没有 `running` 残留

#### Scenario: 空闲不随时间改变状态

- **WHEN** 一个成员停在 `idle`，两次查询之间没有消息、没有停止调用
- **THEN** 两次查询的 `status` 都是 `idle`、条目数相同、子日志没有新增记录
