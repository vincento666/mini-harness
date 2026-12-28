## ADDED Requirements

### Requirement: 取消根轮级联成员

对正在跑一轮的根会话，`POST /sessions/{id}/cancel` SHALL 同步把它 roster 内仍活着的成员一并置取消位（`roster_root` 等于该根会话 id）；其中**正在跑一轮的**成员 SHALL 走自己的取消路径以 `session/end(ABORTED)` 收尾，而停在轮边界等消息（`idle`）的成员收到取消位后 SHALL 不等到消息就收尾、`stop_reason` 沿用它最后一轮 `turn/end` 的词（不新增词）。级联 MUST NOT 结束根会话、MUST NOT 清空它的队列、MUST NOT 命中别的根名下的成员。端点 MUST NOT 等成员收尾才返回，返回口径不变（有轮在跑 `202 {"cancelled": true}`）。

#### Scenario: 取消根轮带走运行中的成员

- **WHEN** 根会话正在跑一轮，它名下两个成员也在跑，客户端 `POST /sessions/{root}/cancel`
- **THEN** 响应是 `202` 与 `{"cancelled": true}`；两个成员的子日志都以 `session/end` 收尾且 `stop_reason == "ABORTED"`；活登记表里该根名下条目数为 `0`；`GET /sessions` 里这两条 `status == "ended"`；根日志该轮 `turn/end.stop_reason == "ABORTED"` 且根会话仍是 `idle`

#### Scenario: 别的根的成员不受牵连

- **WHEN** 两个根会话各自带着正在跑的成员，只取消其中一个根会话
- **THEN** 被取消根的成员按 `ABORTED` 收尾；另一个根的成员 `status` 与子日志 `last_seq` 都不变，子日志没有新增 `session/end`

### Requirement: 根空闲时取消不级联

根会话没有轮在跑时，`POST /sessions/{id}/cancel` SHALL 是 `200` 与正文 `{"cancelled": false}`，且 MUST NOT 级联到任何成员、MUST NOT 写任何记录；名下的成员 MUST NOT 因此改变状态。

#### Scenario: 根空闲不级联

- **WHEN** 根会话没有轮在跑（`idle`），它名下一个成员停在 `idle`
- **THEN** 响应是 `200` 与 `{"cancelled": false}`；该成员仍是 `idle`、子日志 `last_seq` 不变、没有任何新记录
