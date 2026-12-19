## MODIFIED Requirements

### Requirement: 父子日志只通过 tool 结果相连

父日志 SHALL 只有该调用的 `tool/call` 与 `tool/result`；MUST NOT 写入子会话的 `model/*`、`tool/*` 或 delta。子 `session/start` SHALL 带 `entry=subagent`、`parent_session_id`、`depth`；父结果 SHALL 能通过 `tool_call_id` 与子会话对上。

父结果 SHALL 另带一个**结构化回执**，落在同一条 `tool/result` 载荷的 `subagent` 键下（MUST NOT 新增事件类型、MUST NOT 进 `content`）。回执 SHALL 恰为八键：`receipt`、`child_session_id`、`status`、`stop_reason`、`turns`、`steps`、`duration_ms`、`failure_code`。`receipt` SHALL 恒为整数版本位（本版 `1`），只在加字段时递增，既有字段的语义 MUST NOT 改变。`child_session_id` SHALL 等于子日志 `session/start` 的 `session_id`；派发前即失败（深度 / 容量 / preset）时 SHALL 是空串、`stop_reason` SHALL 是 `null`。`turns` / `steps` SHALL 与子日志里 `turn/start` / `step/start` 的条数相等（与宿主两个里程表同一算法）；子日志读不出时两者 SHALL 是 `-1`，且委派本身 MUST NOT 因为回执而失败。回执 MUST NOT 包含工具入参、文件内容、环境变量或凭据。

模型可见的 `content` SHALL 按固定顺序分三段：结束摘要一句、最终文本（非空时前置 `子会话最后的文本：`，空时固定句「它没有留下收尾文本。」）、诊断（仅当 `stop_reason` 不是 `MODEL_COMPLETED` 且诊断非空时出现，且 MUST 与最终文本段分属不同行）。结果词（`OK` / `NETWORK_ERROR` / 既有失败词）MUST NOT 因本回执而改变。

**取消的父结果由取消兜底产生、不带回执**：父轮取消时那条 `tool/result` 由 `tools/dispatch.py` 的 `CancelledError` 兜底构造（`TOOL_CANCELLED`），`subagent` 工具没有机会产出回执；子会话的收尾原因（`aborted`）只留在子日志里，MUST NOT 为了补回执去改 `dispatch.py` 或回合主循环。

#### Scenario: 父日志没有子过程

- **WHEN** 子会话内部调用了两次工具并产生两条 `model/response`
- **THEN** 父日志仍只有一条 `subagent` 的 `tool/call` 和一条 `tool/result`

#### Scenario: 成功委派的回执与子日志对得上

- **WHEN** 一次 `subagent` 调用成功收尾
- **THEN** `tool/result.subagent` 恰为八键、`receipt == 1`，`child_session_id` 等于子日志 `session/start` 的 `session_id`，`stop_reason` 等于子日志最后一条 `turn/end` 的 `stop_reason`，`turns` / `steps` 分别等于子日志里 `turn/start` / `step/start` 的条数

#### Scenario: 派发前失败也有回执

- **WHEN** 调用因为超深度、超容量或未知 preset 在 `spawn` 之前被拒
- **THEN** `tool/result.subagent` 仍在，`child_session_id` 是空串、`stop_reason` 是 `null`、`turns` 与 `steps` 是 `-1`，`status` 与既有结果词一致

#### Scenario: 回执不因坏日志而失败

- **WHEN** 子会话跑完后子日志不可读
- **THEN** 委派仍按原结果词返回，回执的 `turns` 与 `steps` 是 `-1`，`content` 里没有异常栈

#### Scenario: 失败时诊断与最终文本分段

- **WHEN** 子会话因 provider 报错或围栏拒绝收尾，且它留下过最终文本
- **THEN** `content` 里「子会话最后的文本：」这一段与诊断段分属不同行，且诊断段只在非 `MODEL_COMPLETED` 时出现

#### Scenario: 取消的父结果不带回执

- **WHEN** 父轮在子会话执行期间取消
- **THEN** 父日志那条 `tool/result` 的 `outcome` 是 `TOOL_CANCELLED` 且没有 `subagent` 键，子会话日志以 `aborted` 收尾
