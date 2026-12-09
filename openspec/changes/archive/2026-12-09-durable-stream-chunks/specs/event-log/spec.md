# Spec Delta

## ADDED Requirements

### Requirement: assistant/chunk 是只追加的过程记录

系统 SHALL 允许流式入口把每个 `StreamChunk` 写成一条 `assistant/chunk` 事件记录：信封沿用 `schema_version` / `type` / `session_id` / `seq` / `ts` / `payload`，`payload` 与 P2 `model/chunk` 的 `data` 逐键相同（`model/chunk` 帧在 P3 删除，仅作形状基准）。多条 chunk 记录之间 SHALL 按产生顺序递增 `seq`，MUST NOT 打包、合并或改写；同一 session 内 `seq` MUST 全局唯一且严格 +1。`assistant/chunk` MUST 只追加，MUST NOT 被 `fold`、上下文装配、窗口预算或 `replay` 当成消息或调用；`model/response` 仍是模型上下文的唯一真相。chunk 追加失败 SHALL 是 `LOG_WRITE_FAILED`：停写；`run` / `chat` / `serve` 以退出码 1 收尾，`host` 会话以 `LOG_WRITE_FAILED` 结束并按宿主既有错误路径上报，MUST NOT 静默丢弃后继续。

#### Scenario: chunk 记录与 ephemeral 载荷同形

- **WHEN** 一次流式会话写出 `assistant/chunk`
- **THEN** 该记录的 `payload` 与同一 chunk 的 `StreamChunk.payload()` 键集和值逐项相等

#### Scenario: seq 严格递增

- **WHEN** 一份含 `assistant/chunk` 的日志里任取相邻两条记录
- **THEN** 后一条的 `seq` 比前一条大 1，chunk 不跳号、不与其他记录共用 `seq`

#### Scenario: chunk 不进折叠

- **WHEN** 一份含 `assistant/chunk` 的日志被 `fold` 或 `replay`
- **THEN** 折叠结果与加 chunk 之前逐点相同，`replay` 退出码为 0，chunk 的正文不重复进入模型上下文

#### Scenario: chunk 追加失败是终止结果

- **WHEN** 流式会话运行途中日志文件变得不可写
- **THEN** 该步停写；CLI 入口以退出码 1 收尾、stderr 含 `LOG_WRITE_FAILED`，host 会话以同一失败码结束；没有未捕获异常

## MODIFIED Requirements

### Requirement: 事件类型只取自当前事件词表

系统 SHALL 只发出当前词表（v2）中的事件类型：`session/start`、`session/end`、`turn/start`、`turn/end`、`step/start`、`step/end`、`context/assembled`、`assistant/chunk`、`model/request`、`model/retry`、`model/response`、`user/message`、`tool/call`、`tool/result`、`tool/cancelled`、`approval/request`、`approval/response`、`compaction/summary`、`command/run`、`command/done`、`plan/mode`、`goal/updated`、`todo/updated`、`question/asked`、`question/answered`、`present/artifact`、`error/*`。`error/*` 用到的具体类型是 `error/model`、`error/internal`、`error/abort`、`error/fence`、`error/context`。词表外的事实 MUST NOT 通过临时新造类型表达。

旧名 MUST NOT 被新写入使用。`schema_version == 1` 的记录 MUST 以 `SchemaUnsupported` 拒绝：v1 上迁只在改造期充当验证工具，合入前随兼容层一起删除（design D4，tasks 5.3）。

#### Scenario: 一次带审批的写的事件序列

- **WHEN** 一次 run 的某步派发一次获批的 `edit`
- **THEN** 该 `tool_call_id` 的记录按 `tool/call`、`approval/request`、`approval/response`、`tool/result` 的相对顺序出现

#### Scenario: goal 事件可写入词表

- **WHEN** 会话写入一条 `goal/updated`
- **THEN** 该行通过事件校验，重放时不被记为词表外类型

#### Scenario: assistant/chunk 可写入并读回

- **WHEN** 一次流式会话写入一条 `assistant/chunk`
- **THEN** 该行通过事件校验，`read_events` 读回后类型仍是 `assistant/chunk`，不被改写成 `error/internal`

#### Scenario: v1 日志被拒

- **WHEN** 读取一条 `schema_version == 1`、类型为 `segment/start` 的记录
- **THEN** 读取以 `SCHEMA_UNSUPPORTED` 失败，不尝试猜它的新名字

#### Scenario: 新日志不写旧名

- **WHEN** 检查一次新会话的日志
- **THEN** 不存在 `segment/start`、`segment/end`，也不存在 v1 语义的 `turn/start`（它只能是 turn 的开始，不是 step 的开始）
