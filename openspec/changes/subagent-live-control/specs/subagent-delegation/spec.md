## ADDED Requirements

### Requirement: 子会话取消后的父结果不带回执

宿主取消一个运行中的子会话之后，父日志那条 `tool/result` SHALL 保持既有形状：`outcome` SHALL 仍由 `SubagentOutcome.status` 的既有映射产出（`stop_reason == "ABORTED"` 的子会话对应 `OK`），MUST NOT 新增或改写结果词。该 `tool/result` MUST NOT 带 `subagent` 结构化回执——取消的父结果不带回执，子会话的收尾原因（`aborted`）只住在子日志里。

`content` 的三段结构（结束摘要 / 最终文本 / 诊断）MUST NOT 因本通道改变；摘要句里的 `（ABORTED）` 来自既有拼装，不是新增字段。

#### Scenario: 取消后父结果是 OK 且无回执

- **WHEN** 宿主取消一个运行中的子会话，父轮随后正常跑完
- **THEN** 父日志该 `tool/result` 的 `outcome` 是 `OK`、载荷里没有 `subagent` 键，`content` 摘要句含子会话 id 与 `（ABORTED）`

#### Scenario: 成功委派的回执不受影响

- **WHEN** 一次没有被取消的成功委派收尾
- **THEN** 该 `tool/result` 仍带 `subagent` 键、字段与改动前逐项相同

### Requirement: 子会话取消不取消父轮

子会话被宿主取消时，父的取消信号、父的队列与父会话状态 MUST NOT 因此改变；父轮 SHALL 继续跑到它自己的收尾，父日志 MUST NOT 出现 `error/abort`。父轮自身被取消时的路径 MUST NOT 被本通道改写：那条 `tool/result` 仍由 `tools/dispatch.py` 的 `CancelledError` 兜底产出（`TOOL_CANCELLED`、无回执）。`subagent` 工具 MUST NOT 吞掉或改写取消传播。

#### Scenario: 父轮照常收尾

- **WHEN** 子会话被宿主取消
- **THEN** 父 `turn/end.stop_reason` 是 `MODEL_COMPLETED`（或父自己的其它原因，但不是被这次取消带成 `ABORTED`）

#### Scenario: 父轮取消的路径不变

- **WHEN** 父轮在子会话执行期间取消
- **THEN** 父那条 `tool/result` 仍是 `TOOL_CANCELLED` 且没有 `subagent` 键，子会话日志仍以 `aborted` 收尾
