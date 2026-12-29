## ADDED Requirements

### Requirement: 已收尾成员重装配为根会话

对磁盘索引里已是 `ended`、且 `session/start.payload` 带 `parent_session_id` 的 Team 成员，`POST /sessions/{id}/resume` SHALL 与普通已结束会话一样从日志重装配活句柄并返回 `200`；重装配后的会话 SHALL 是**根会话**——`depth == 0` 且 `parent_session_id` / `parent_tool_call_id` 均为 `null`；父链三键 SHALL 只作为历史事实保留在该会话重装配**之前**的索引条目与日志里。宿主 MUST NOT 因父链拒绝恢复该会话，MUST NOT 为此新增错误码或结果词（拒绝恢复需要新词，属 L3）。重装配 MUST NOT 重建任何 Lead / roster 关系，MUST NOT 写日志。

#### Scenario: 重启后恢复已收尾成员

- **WHEN** 一个 Team 成员的日志尾部闭合，宿主重启后客户端 `POST /sessions/{member_id}/resume`
- **THEN** 返回 `200`，视图的 `status` 是 `idle`、`depth` 是 `0`、`parent_session_id` 与 `parent_tool_call_id` 都是 `null`；随后 `POST /messages` 返回 `202`，新轮写同一份日志

#### Scenario: 恢复前父链仍在读面

- **WHEN** 宿主重启后，先 `GET /sessions/{member_id}` 再 `POST /resume`
- **THEN** 第一次响应的 `parent_session_id` 是原根会话 id、`depth` 是 `1`、`status` 是 `ended`；恢复之后同一条 `GET` 返回根视图（`depth` 为 `0`、父链为 `null`）

#### Scenario: 恢复不重建 Lead

- **WHEN** 重启后恢复一个已收尾成员并让它跑新的一轮
- **THEN** 旧根会话的 roster 里仍没有它，它对旧根/旧队友的 `send_message` 结果词是 `TEAM_TARGET_UNKNOWN`；日志里没有新的 `parent_session_id`

#### Scenario: 硬杀成员不进索引

- **WHEN** 成员的日志末条不是 `session/end`（硬杀），宿主重启后
- **THEN** 该成员不在 `GET /sessions`，`GET /sessions/{member_id}` 与 `POST /sessions/{member_id}/resume` 都是 `404 SESSION_NOT_FOUND`
