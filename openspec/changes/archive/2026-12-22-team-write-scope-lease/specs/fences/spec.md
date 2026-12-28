## MODIFIED Requirements

### Requirement: 围栏拒绝是终止结果

围栏或审批拒绝时，系统 SHALL 先写与该 `tool/call` 配对的 `tool/result`（`outcome` 为 `DENIED_BY_FENCE` 或 `DENIED_BY_APPROVAL`），再写 `error/fence`（payload 字段表由 `event-log` 的「围栏拒绝写 error/fence」规定）与 `session/end`，并以退出码 3 结束。MUST NOT 抛出未捕获异常，也 MUST NOT 继续派发同一步里尚未开始的工具调用。同一批次里已经开始执行的调用 SHALL 照常写出它自己的 `tool/result`，MUST NOT 因终止而被吞掉。

本条只描述围栏两条轴与 approval 的拒绝。写作用域租约的冲突复用结果词 `DENIED_BY_FENCE`，但**不属于本条**，其收尾方式见「租约冲突复用 DENIED_BY_FENCE 且不套用围栏的终止语义」——`DENIED_BY_FENCE` 因此有两个来源，唯一的分野是**有没有 `error/fence`**。

#### Scenario: 每个 tool/call 仍有配对结果

- **WHEN** 一次 run 因越界写终止
- **THEN** 该越界调用有一条配对的 `tool/result`，日志以 `error/fence` 与 `session/end` 收尾，退出码为 3

#### Scenario: 终止后不再派发后续调用

- **WHEN** 同一步里模型先请求一次越界写、再请求一次合法读
- **THEN** 只有越界那一次有 `tool/call` 与 `tool/result`，合法读没有被派发

#### Scenario: 终止不吞掉已经派发过的调用

- **WHEN** 同一步里一个 `read` 先被派发并跑完、同批的另一个 `write` 被围栏拒绝
- **THEN** 那个 `read` 仍有一条配对的 `tool/result`，它在 `error/fence` 之前落盘；日志以 `error/fence` 与 `session/end` 收尾，退出码为 3

## ADDED Requirements

### Requirement: 租约冲突复用 DENIED_BY_FENCE 且不套用围栏的终止语义

写作用域租约冲突时，系统 SHALL 产出 `tool/result(outcome: DENIED_BY_FENCE)`，但 MUST NOT 写 `error/fence`、MUST NOT 终止回合、MUST NOT 触发退出码 3，也 MUST NOT 因该拒绝而跳过同一步里尚未派发的调用。该拒绝 MUST NOT 新增 tool 结果词，MUST NOT 扩 `error/fence` 的 `code` 词表。

#### Scenario: 租约冲突不套用终止

- **WHEN** 一次 `write` 因写作用域租约冲突产出 `DENIED_BY_FENCE`
- **THEN** 日志里没有 `error/fence`，同一步里排在它后面的调用照常派发并有配对结果，`session/end` 的 `stop_reason` 不是 `FENCE_DENIED`，退出码不为 3
