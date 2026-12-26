## ADDED Requirements

### Requirement: 成员收尾口径

成员的收尾事实 SHALL 只有一张 `stop_reason → status` 表；收尾通知与结构化回执 MUST 由同一函数取值，`status` 逐字相等。通知正文 SHALL 为 `成员 {name} 收尾：status={status}；stop_reason={reason}；{text}`，其中 `reason` 取子日志最后一条 `turn/end` / `session/end` 的原词（表外词原样带出），`{text}` 取最后一条非摘要 `model/response` 的正文并截断到 600 字符。`status` MUST 限既有八词，表外任意词（含空串）落 `io_failed`；一个成员一次收尾 SHALL 只产生一条通知，批量时条数 MUST 等于收尾成员数；通知 MUST NOT 写任何日志；MUST NOT 新增 status 词、`stop_reason` 词、回执第九键或 `user/message` 载荷键。

#### Scenario: 五种收尾词各自可分辨

- **WHEN** 一个成员的子日志末条收尾词分别是 `MODEL_COMPLETED` / `TEAM_BUDGET_EXCEEDED` / `PROVIDER_ERROR` / `FENCE_DENIED` / `ABORTED`
- **THEN** 通知正文的 `status=` 依次是 `ok` / `io_failed` / `io_failed` / `denied_by_fence` / `io_failed`，且与同一 `stop_reason` 下 `subagent` 回执的 `status` 逐字相等

#### Scenario: 取消不被读成完成

- **WHEN** 成员的收尾词是 `ABORTED`（Lead 的轮被取消导致成员级联取消）
- **THEN** 通知的 `status` 不是 `ok`，正文含 `stop_reason=ABORTED`，日志与回执键集不变

#### Scenario: 未识别词不冒充完成

- **WHEN** 成员的收尾词是词表外的自造字符串
- **THEN** 通知的 `status` 不是 `ok`，正文含该原词（`stop_reason=<原词>`），不变形、不报错

#### Scenario: 每个成员恰一条

- **WHEN** 一个成员收尾，之后同一个收尾回调被再调一次
- **THEN** Lead 的日志里该成员的 `user/message` 恰一条，Inbox 深度 0（已被轮边界取走）

#### Scenario: 批量不丢不重

- **WHEN** 两个成员同时按末轮 `MODEL_COMPLETED` 收尾（空闲回收的收尾形状）
- **THEN** Lead 收到两条通知，一条一个成员、`from_name` 各不相同、没有重复；两条的 `status` 都是 `ok`

#### Scenario: 通知不写日志

- **WHEN** 收尾通知发出
- **THEN** 成员子日志的字节与 `last_seq` 完全不变，Lead 日志只多一条 `user/message`（`source.kind=agent`）

#### Scenario: 根已收尾时不补发

- **WHEN** 根会话已经 `ended`，此时某个成员才收尾
- **THEN** `notify_lead` 不抛异常、投递结果是 `TEAM_TARGET_UNKNOWN`、根日志 `last_seq` 不变

#### Scenario: 正文上限只截结论文本

- **WHEN** 成员最后的模型响应是 2000 字符
- **THEN** 正文里 summary 段不超过 600 字符且是原文前缀，`status=` 与 `stop_reason=` 两段完整不被截断

### Requirement: 收尾口径的边界与已知代价

空闲上限回收 SHALL 沿用成员末轮的 `stop_reason`（BL-03），MUST NOT 为回收新增 `stop_reason` 词：被回收的成员通知因此读成 `status=ok`，与正常完成在词面上不可区分，这是本 change 明示接受的代价。`ABORTED` SHALL 落 `io_failed`，MUST NOT 为取消新增独立 status 词；该词在回执面同样落 `io_failed`（同一张表），结果词取既有映射里的 `TOOL_IO_FAILED`，取消的子会话仍然 MUST NOT 产出结构化回执。

#### Scenario: 空闲回收的通知形状

- **WHEN** 成员因空闲上限收尾（末轮 `stop_reason` 是 `MODEL_COMPLETED`）
- **THEN** 通知的 `status` 是 `ok`、`stop_reason` 是 `MODEL_COMPLETED`，日志里没有新的 `stop_reason` 词

#### Scenario: 取消的父结果不带回执、也不读成完成

- **WHEN** 父会话取消一个成员或子代理，子日志写出 `session/end(ABORTED)`
- **THEN** 成员收尾通知的 `status` 是 `io_failed` 且正文含 `stop_reason=ABORTED`；`subagent` 那条 `tool/result` 仍没有 `subagent` 键，结果词是既有映射里的 `TOOL_IO_FAILED`（MUST NOT 新造取消专用词）
