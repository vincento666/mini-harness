## MODIFIED Requirements

### Requirement: Host 视图带父子字段

Host 的 `GET /sessions` / `GET /sessions/{id}` 视图 SHALL 带 `parent_session_id`（根为空/null）、`depth` 与 `parent_tool_call_id`（派生出该子会话的那次父 `tool/call` 的 id；根会话与没有该事实的旧日志为 null）；MUST NOT 转发子事件到父 SSE 流。这三个字段 SHALL 在子会话运行中与收尾后都读得到，收尾 MUST NOT 丢失 `parent_tool_call_id`。

#### Scenario: 父视图多两个字段

- **WHEN** 查询一个由 subagent 创建的子会话
- **THEN** view 有 parent_session_id、depth 与 parent_tool_call_id，父 SSE 流不含子事件

#### Scenario: 收尾后父子字段不丢

- **WHEN** 同一个子会话先在被派发后查询一次，收尾后再查询一次
- **THEN** 两次的 parent_tool_call_id 相同且等于父日志里那次 `subagent` 的 `tool/call.id`，parent_session_id 与 depth 也相同
