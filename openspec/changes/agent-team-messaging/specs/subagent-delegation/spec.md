## ADDED Requirements

### Requirement: 团队消息以接收方日志的 user/message 落账

会话之间的团队消息 SHALL 写进**接收方**日志的既有 `user/message`，payload 加法 `source: {kind: "agent", from_session_id, from_name?}`；MUST NOT 新增 `message/*` 或 `team/*` durable 事件，MUST NOT 写旁路队列文件，`protocol` SHALL 保持 `1`。消息 MUST 只经接收方自己的 `EventLog` 实例追加（`seq` 单点分配），MUST NOT 由发送方直接写接收方日志。发送方日志 SHALL 只有这次 `send_message` 的 `tool/call` 与 `tool/result`，MUST NOT 出现接收方的事件。

#### Scenario: 消息在接收方下一边界可见

- **WHEN** A 给 B 发一条团队消息，B 的下一个轮跑起来
- **THEN** B 的日志里该 `user/message` 的 `source.kind == "agent"`、`from_session_id` 是 A，且它落在自己的 `turn/start` 之后

#### Scenario: 发送方日志只有两条记录

- **WHEN** A 调 `send_message` 给 B 成功
- **THEN** A 的日志新增恰好一条 `tool/call` 与一条 `tool/result`，没有 B 的任何事件

#### Scenario: 回放一致

- **WHEN** 对含团队消息的日志跑 `replay`
- **THEN** 结果与写入时逐点相等，`seq` 无跳号、无重复

### Requirement: 团队消息只在轮边界投递且人消息优先

团队消息 SHALL 只在接收方的**轮边界**投递：接收方正在跑一轮时消息留队到本轮收尾，MUST NOT 在工具执行中或步中途插入。人消息队列（`QUEUE_DEPTH = 1`）与团队消息队列 SHALL 分开：团队消息 MUST NOT 占用或挤掉人消息的那一格，轮首取件 SHALL 先人后团队、团队内部 FIFO。团队消息队列 SHALL 每接收方独立、上限 64 条、只在进程内；队列满时 `send_message` SHALL 显式失败（结果词 `TEAM_QUEUE_FULL`），MUST NOT 静默丢弃、MUST NOT 覆盖已排队的消息。队列 MUST NOT 落盘，跨宿主重启不承诺恢复。

#### Scenario: 轮内到达的消息不打断当前轮

- **WHEN** B 正在跑一轮（工具执行中），A 发来一条消息
- **THEN** B 的日志在本轮内不新增该 `user/message`，本轮收尾后它才成为下一轮的开启输入

#### Scenario: 人不被队友挤掉

- **WHEN** B 正在跑一轮，已排了一条人的消息，随后 A 又发来一条团队消息
- **THEN** 人的那条仍按 `QUEUE_DEPTH = 1` 在下一轮开启，团队消息排在它之后

#### Scenario: 队列满显式失败

- **WHEN** B 的团队消息队列已有 64 条，A 再发第 65 条
- **THEN** 该次 `send_message` 的 `tool/result.outcome` 是 `TEAM_QUEUE_FULL`，队列内容不变

### Requirement: 完成通知走同一通道且按 roster 名字寻址

成员一轮或一次运行收尾时 SHALL 给它的 Lead 发一条同一通道的完成通知（`user/message` + `source.kind="agent"`），正文至少含该成员结构化回执的 `status` 与 `summary`；Lead MUST NOT 需要轮询才能知道成员已收尾。`wait_agent` SHALL 只等待接收方本轮收尾，MUST NOT 因此写任何记录或占用队列。团队消息的目标 SHALL 按 roster 名字（C-06 保证同一 roster 内唯一）或 `session_id` 解析；两者都不可达时 SHALL 返回 `TEAM_TARGET_UNKNOWN`，MUST NOT 写任何日志。成员 MUST NOT 创建成员（沿用 `MAX_DEPTH = 1`）。

#### Scenario: 成员收尾通知 Lead

- **WHEN** 一个成员跑完一轮并收尾
- **THEN** Lead 的下一个轮边界能看到一条 `source.kind == "agent"` 的完成通知，正文含该成员的 `status` 与 `summary`

#### Scenario: 未知目标不落账

- **WHEN** `send_message` 的目标名字与 id 都不存在
- **THEN** 结果词是 `TEAM_TARGET_UNKNOWN`，收发双方日志都不新增记录

#### Scenario: 成员不能建成员

- **WHEN** 一个成员尝试创建另一个成员
- **THEN** 结果是既有的 `DEPTH_EXCEEDED`，不产生新会话
