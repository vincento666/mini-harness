## ADDED Requirements

### Requirement: 定时任务端点与能力键是加法

宿主协议 v1 的冻结面 SHALL 追加四条定时任务路由：`GET /schedules`、`POST /schedules`、`PATCH /schedules/{id}`、`DELETE /schedules/{id}`（`GET` 同时接受 `HEAD`）。`capabilities` SHALL 追加 `schedules` 键（int，上限条数）。`user/message.payload` SHALL 允许追加可选的 `trigger` 对象（`{"kind": "schedule", "id": ...}`）。三者都是加法：`protocol` MUST 保持 `1`，MUST NOT 新增 durable 事件类型；旧客户端按未知路由、未知 capabilities 键与未知 payload 字段忽略，旧日志缺 `trigger` 仍是合法历史。详情见 `host-api`「定时任务端点」「定时任务的触发与记录」。

#### Scenario: 版本不变

- **WHEN** 请求 `GET /health`
- **THEN** `protocol` 仍是整数 `1`，`features` 仍是 `["delta", "chunks"]`，`capabilities` 含 `schedules` 且值为整数

#### Scenario: 旧记录仍是合法历史

- **WHEN** 读取一份 `user/message.payload` 没有 `trigger` 的旧日志
- **THEN** 折叠、回放与预算照常工作，MUST NOT 报损坏

#### Scenario: 端点进入冻结清单

- **WHEN** 协议面判据逐条请求冻结清单里的（方法, 路径）
- **THEN** 四条定时任务路由都已注册：`GET /schedules` 是 200，`POST /schedules`（空体）是 400 `INVALID_ARGUMENT`，未知 id 的 `PATCH` / `DELETE` 是 404 `SCHEDULE_NOT_FOUND`
