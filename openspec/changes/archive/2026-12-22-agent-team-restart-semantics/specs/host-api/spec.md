## ADDED Requirements

### Requirement: 已收尾成员的取消面是 200 `cancelled:false`

对磁盘索引里存在、且带 `parent_session_id` 的已收尾会话，`POST /sessions/{id}/cancel` SHALL 返回 `200` 与正文 `{"cancelled": false}`，MUST NOT 返回 `404`：同一条 `GET /sessions/{id}` 是 `200`，取消面 MUST NOT 与读面口径相反。索引里不存在该会话（含硬杀未闭合的日志）SHALL 返回 `404 SESSION_NOT_FOUND`。本端点 MUST NOT 因此改写任何日志，也 MUST NOT 复活会话。已收尾**根**会话（索引里存在但 `parent_session_id` 为空）的取消面不在本条范围内。

#### Scenario: 重启后取消已收尾成员

- **WHEN** 宿主重启后，对一个 `status == "ended"`、`parent_session_id` 非空的索引会话 `POST /sessions/{id}/cancel`
- **THEN** 状态码是 `200`，正文是 `{"cancelled": false}`；该会话的日志零写入

#### Scenario: 索引里不存在才是 404

- **WHEN** 对一个硬杀未闭合、不在索引里的成员 `POST /sessions/{id}/cancel`
- **THEN** 返回 `404 SESSION_NOT_FOUND`
