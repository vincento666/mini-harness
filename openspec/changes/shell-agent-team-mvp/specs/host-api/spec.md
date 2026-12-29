## ADDED Requirements

### Requirement: 团队 roster 的只读投影端点

宿主 SHALL 提供 `GET /sessions/{id}/team`，返回该根会话名下**活着的**成员投影：顶层 SHALL 是 `max_members`（等于 `MAX_MEMBERS`）与 `members` 数组；`members` 每行 SHALL 是 `GET /sessions` 的十键条目原样，外加一个 `member` 子对象，其键恰为 `name` / `session_id` / `status` / `preset` / `last_seq` / `started_at`。未知 id SHALL 是 `404 SESSION_NOT_FOUND`；传入 `depth > 0` 的会话 id SHALL 返回空 `members` 而不是报错。查询 MUST NOT 写任何日志、MUST NOT 改变 `last_seq`、MUST NOT 影响 `replay`。

#### Scenario: 一行就是十键加成员身份

- **WHEN** 根会话下有一个名为 `scout` 的成员，查询 `GET /sessions/{root}/team`
- **THEN** `members[0]` 的键集是十键加一个 `member`，`member` 的六个键名与 C-06 的投影逐字相同，`GET /sessions` 的条目仍是十键

#### Scenario: 成员不能当 roster 根

- **WHEN** 用 `depth == 1` 的成员 id 查询
- **THEN** 返回 200、`members` 是空数组，不写记录

#### Scenario: 未知会话是 404

- **WHEN** 用一个不存在的 id 查询
- **THEN** 返回 404、`error.code` 为 `SESSION_NOT_FOUND`

### Requirement: 健康检查声明团队能力

`GET /health` 的 `capabilities` SHALL 增加一个布尔键 `agent_team`（值为 `true`），作为 `GET /sessions/{id}/team` 与运行中子会话取消能力的存在声明。`protocol` SHALL 仍为 `1`、`features` SHALL 仍为两项，既有五个 `capabilities` 键 MUST NOT 改名或改值。

#### Scenario: 能力键是加法

- **WHEN** 查询 `GET /health`
- **THEN** `capabilities.agent_team` 为 `true`，`protocol == 1`，`features == ["delta","chunks"]`，既有五键仍在

### Requirement: 运行中子会话可被取消

`POST /sessions/{id}/cancel` SHALL 的解析顺序扩为 `state.sessions` → `state.children`：命中活子会话时 SHALL 置位它的取消事件并返回 200，子会话按既有取消路径以 `aborted` 收尾（`error/abort` → `step/end` → `turn/end` → `session/end`）；两处都不命中 SHALL 仍是 `404 SESSION_NOT_FOUND`。根会话那条路径的响应与帧序列 MUST NOT 改变。

#### Scenario: 停一个运行中的成员

- **WHEN** 对一个运行中的成员 `POST /sessions/{id}/cancel`
- **THEN** 返回 200，子日志随后出现 `session/end` 且 `status` 为 `aborted`，列表里该条目变 `ended`

#### Scenario: 根会话取消不变

- **WHEN** 对一个正在跑的根会话 `POST /cancel`
- **THEN** 响应与日志形状与基线逐字段相同，只有该轮以 `ABORTED` 收尾
