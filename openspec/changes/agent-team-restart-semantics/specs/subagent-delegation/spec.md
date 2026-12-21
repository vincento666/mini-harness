## ADDED Requirements

### Requirement: 重启后 roster 只认活表

宿主重启后，`HostState.children` 与各接收方的 Inbox 都是空的进程内表：系统 MUST NOT 从磁盘索引、成员日志或 `session/start` 重建 roster 或消息队列（ADR-0071 / ADR-0072）。已收尾成员 SHALL 只以「已结束会话」的身份出现在 `GET /sessions`；宿主对根会话的 roster 查询（`roster_of` 与 `list_agents`）SHALL 为空；`list_agents` SHALL 返回空列表且 `meta.max_members` SHALL 仍等于 `MAX_MEMBERS`；`send_message` 对旧成员名或旧成员 id SHALL 返回 `TEAM_TARGET_UNKNOWN`。重启 MUST NOT 改变成员的日志内容、`status` 或父链三键。

#### Scenario: 重启后 roster 为空

- **WHEN** 根会话带 2 个已收尾成员，宿主重启后查询该根会话的 roster，并 `GET /sessions` 读列表
- **THEN** roster 为空；两条成员条目仍是 `status == "ended"`，父链三键不变

#### Scenario: 重启后 list_agents 是空表但上限仍在

- **WHEN** 重启后对一个活根会话调 `list_agents`
- **THEN** 结果是 `{"agents": [], "max_members": 8}`，`max_members` 与 `MAX_MEMBERS` 相等

#### Scenario: 旧成员名不可寻址

- **WHEN** 重启后对一个活根会话调 `send_message(to=<旧成员名>)`
- **THEN** 结果词是 `TEAM_TARGET_UNKNOWN`，没有新的子会话、没有新的 `user/message`

#### Scenario: 重启不改成员日志

- **WHEN** 重启前后各读一次成员日志
- **THEN** 记录条数、`seq` 与每条记录的 `type` / payload 逐条相等（重启只重扫索引，不写盘）
