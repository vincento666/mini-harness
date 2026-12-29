## ADDED Requirements

### Requirement: 成员的空闲上限

成员的轮边界等待 SHALL 有一个可配的存活上限 `[team] idle_timeout_seconds`（浮点秒，**默认 `0`**）。`0` MUST 表示关闭：等待退化为「直到消息、取消或预算熔断」，与加这个上限之前逐点等价。

非 `0` 时，成员在轮边界等消息超过该时长 SHALL 按**它最后一轮自己的** `stop_reason` 收尾，走既有的 `break` → `session/end` 路径；MUST NOT 新增 `stop_reason` 词、MUST NOT 新增事件类型、MUST NOT 补第二次 `session/end`。

上限的判定 SHALL 用单调时钟的死线，MUST NOT 用轮询次数推算。取件 SHALL 先于死线判定，取消位 SHALL 先于两者判定。

#### Scenario: 上限到点后成员自己收尾

- **WHEN** 配置了 `[team] idle_timeout_seconds = N`（`N > 0`），成员的一轮收尾后 Inbox 一直为空
- **THEN** 超过 `N` 之后它写出 `session/end`，`stop_reason` 等于它最后一轮 `turn/end` 的 `stop_reason`；活条目被摘除、额度归还、Lead 收到一条完成通知

#### Scenario: 上限默认关闭

- **WHEN** 配置里没有 `idle_timeout_seconds`（或写成 `0`），成员的一轮收尾后 Inbox 一直为空
- **THEN** 在一段远大于轮询步长的静默窗口内，该成员仍 `idle`、子日志没有新增记录、条目仍在

#### Scenario: 上限到达之前有消息就不回收

- **WHEN** 成员停在 `idle`，在 `N` 之内收到一条团队消息
- **THEN** 它开新轮（`turn/start` 计数 +1）、子日志没有 `session/end`，条目仍在

#### Scenario: 取消优先且收尾唯一

- **WHEN** 上限与取消位几乎同时成立（`N` 很小、成员停在 `idle` 时置取消位）
- **THEN** 成员按取消路径收尾：`session/end` 恰一条，`stop_reason` 仍是它最后一轮 `turn/end` 的 `stop_reason`，与 `team_stop` 对 `idle` 成员的收尾逐字段同形

## MODIFIED Requirements

### Requirement: 成员在轮之间停在 idle 并等消息

成员一轮收尾后 SHALL 留在活条目里、`status` 为 `idle`，并在轮边界阻塞等待 Inbox 消息；收到消息 SHALL 开新轮并回到 `running`。等待 MUST 发生在轮边界（MUST NOT 在工具执行中插入消息），`cancel` 已置位时 MUST NOT 等待。`TEAM_BUDGET_EXCEEDED` MUST 按停轮理由收尾，MUST NOT 被当成「还能等下一条消息」。`team_stop(name)` SHALL 取消该成员并等其 `session/end` 后返回。`wait_agent` 对 `idle` 成员 SHALL 立即返回。等待的上限由「成员的空闲上限」规定（默认 `0` = 关闭）。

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

根会话 `session/end` 时，宿主 SHALL 取消其 `roster_root` 名下仍活着的全部成员并等它们收尾，MUST NOT 留下 `running` 残留或孤儿任务。回收路径 SHALL 是这四条：`team_stop`、根会话收尾、宿主退出、以及配置了空闲上限时成员自己按上限收尾。系统 MUST NOT 用后台定时器扫描并回收 `idle` 成员：上限只在成员自己的等待循环里生效，关闭时（默认 `0`）不存在任何回收者。

#### Scenario: 根收尾带走成员

- **WHEN** Lead 带着 2 个 `idle` 成员收尾
- **THEN** 这两个成员都变 `ended`，列表里没有 `running` 残留

#### Scenario: 空闲不随时间改变状态

- **WHEN** 一个成员停在 `idle`，没有配置空闲上限，两次查询之间没有消息、没有停止调用
- **THEN** 两次查询的 `status` 都是 `idle`、条目数相同、子日志没有新增记录

#### Scenario: 上限不是后台定时器

- **WHEN** 配置了空闲上限且成员已因超时收尾
- **THEN** 回收发生在该成员自己的会话协程里：`session/end` 只出现一次、`stop_reason` 沿用最后一轮，且没有出现额外的事件类型或读面键
