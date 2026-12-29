## ADDED Requirements

### Requirement: 成员条目有三态且由活登记表与子日志派生

宿主 SHALL 让运行中的子会话条目带 `status`，取值只允许读面已有的 `running` / `idle` / `ended` 三个值（MUST NOT 新造状态词）：活条目存在且子日志末条记录是 `turn/end` 时 SHALL 是 `idle`；活条目存在、末条是其它类型（含尚未写出任何记录）时 SHALL 是 `running`；无活条目而索引里有该会话时 SHALL 是 `ended`。派生 MUST 是只读的：查询 MUST NOT 追加记录、MUST NOT 改变 `last_seq`、MUST NOT 让 `replay` 结果与改动前不同。子日志读不出时 SHALL 按 `running` 读并保留条目。

`idle` 的端到端生产者是 Team 策略（C-10）：在成员跨轮存活之前，子会话在 `turn/end` 之后立即 `session/end`，因此本 change 只要求派生函数对「活条目 + 末条 `turn/end`」的输入返回 `idle`，MUST NOT 要求端到端可观察。

#### Scenario: 运行中的成员是 running

- **WHEN** 一个成员刚被派发、子会话还没写出 `turn/end`
- **THEN** 该条目 `status == "running"`

#### Scenario: 轮收尾但成员还活着是 idle

- **WHEN** 子日志末条是 `turn/end`、该会话仍在活登记表里（用日志 fixture 驱动派生）
- **THEN** `status == "idle"`，且这次查询没有往任何日志追加记录

#### Scenario: 收尾之后是 ended

- **WHEN** 成员跑到 `session/end`、活条目已被摘掉
- **THEN** 列表里该 `session_id` 只有一条且 `status == "ended"`，没有 `running` 残留

#### Scenario: 派生不改变 replay

- **WHEN** 对同一份日志在改动前后各跑一次 `replay`
- **THEN** 两次的结果逐点相等

### Requirement: 成员名字由创建方传入且在 roster 内唯一

成员条目 SHALL 带 `name`（成员名）与 `roster_root`（所属根会话 id）。`name` 由创建方传入，MUST NOT 从 `title` 派生（`title` 是可重复的派生值）。名字 SHALL 在同一 `roster_root` 的活条目内唯一：登记第二个同名成员 MUST 失败且 MUST NOT 产生条目、MUST NOT 影响第一个；成员 `ended` 之后同名 MAY 再登记。跨 `roster_root` 的同名 MUST NOT 互相影响。登记失败如何告知模型由 Team 策略的 `team_spawn` 定义，本要求只约束「失败且不产生条目」。

#### Scenario: 重名登记被拒

- **WHEN** 同一根会话下已有名为 `builder` 的成员，再登记第二个 `builder`
- **THEN** 第二次登记失败、不产生条目，第一个成员的状态与日志都不变

#### Scenario: 跨根同名互不影响

- **WHEN** 两个不同根会话各自有一个名为 `builder` 的成员
- **THEN** 两次登记都成功，各自 roster 只见自己的那一个

#### Scenario: 名字可复用

- **WHEN** 一个名为 `builder` 的成员已收尾（`ended`），同根再登记 `builder`
- **THEN** 登记成功，新成员的 `session_id` 与旧的同名那一条不同

### Requirement: roster 由宿主持有且扁平、不进读面九键

宿主 SHALL 是 roster 的唯一持有者：成员活状态的唯一真相是活登记表，Team 策略、工具与壳 MUST NOT 另存一份 roster。roster SHALL 扁平：`depth == 1` 的成员不能成为 roster 根，查询它的 roster MUST 返回空集合而不是报错。名字与 roster MUST NOT 进入 `GET /sessions` / `GET /sessions/{id}` 的九键形状与任何读面响应；进程内消费者 SHALL 经宿主导出的只读投影取用。投影 MUST 是只读的，MUST NOT 追加记录。

#### Scenario: 读面九键不变

- **WHEN** 存在两个带名字的成员时查询 `GET /sessions` 与 `GET /sessions/{id}`
- **THEN** 每项的键集合与改动前逐项相同，任何响应里都不出现成员名字段

#### Scenario: 成员不能成为 roster 根

- **WHEN** 传入一个 `depth == 1` 的成员 `session_id` 查 roster
- **THEN** 返回空集合，不抛异常、不写记录

### Requirement: 成员额度与每父委派额度同源

Team 的成员上限 SHALL 是每父活跃子代理上限（`MAX_ACTIVE_SUBAGENTS`，默认 8）的同一个额度：`maxMembers` MUST 引用该上限而不是另抄一个常量，成员 MUST 计入同一份活跃计数。第 9 个并发成员 SHALL 返回既有 `ACTIVATION_LIMIT_REACHED` 结果词，MUST NOT 新增结果词、MUST NOT 产生条目、MUST NOT 留下 `running` 残留。本 change MUST NOT 抬高 ADR-0036 的默认值，也 MUST NOT 引入独立于委派额度的 Team 计数器。

#### Scenario: 上限是同一个数

- **WHEN** 读取 Team 的 `maxMembers` 与委派上限
- **THEN** 两者相等且都是 8；改动 `MAX_ACTIVE_SUBAGENTS` 时两者一起变

#### Scenario: 第 9 个成员被拒

- **WHEN** 同一根会话已有 8 个并发成员，再派第 9 个
- **THEN** 该次派发返回 `ACTIVATION_LIMIT_REACHED`，不产生新条目，`GET /sessions` 里没有第 9 个 `running`

#### Scenario: 普通 subagent 共用额度

- **WHEN** 一个根会话已有 7 个并发普通 subagent，再派 2 个成员
- **THEN** 第 8 个成功、第 9 个返回 `ACTIVATION_LIMIT_REACHED`（两套入口不各算一份）
