## MODIFIED Requirements

### Requirement: 停止判定写在 step/end

系统 SHALL 在每条 `step/end` 的 payload 里写 `stop_reason`，取值只允许 `MODEL_COMPLETED`、`TOOL_CALLS`、`MAX_STEPS`、`PROVIDER_ERROR`、`NETWORK_ERROR`、`ABORTED`、`FENCE_DENIED`、`CONTEXT_WINDOW_EXCEEDED`、`TEAM_BUDGET_EXCEEDED` 九个词表值（apply 期按基线补齐 `NETWORK_ERROR`：主规格那份七词表落后于代码一个词），每个值只用于它对应的那一类收尾（见各 scenario）。`session/end` SHALL 记录整个 session 的最终 `stop_reason` 与步总数；轮级收尾不写 `session/end`。

#### Scenario: 模型不请求工具即停止

- **WHEN** Provider 返回的 `tool_calls` 为空
- **THEN** 该步 `stop_reason` 为 `MODEL_COMPLETED`，且本轮不再开始下一步

#### Scenario: 模型要求调工具时步以 TOOL_CALLS 收尾

- **WHEN** Provider 返回的 `tool_calls` 非空且步数未达 `--max-steps`
- **THEN** 该步 `stop_reason` 为 `TOOL_CALLS`，且紧接着开始下一步

#### Scenario: 达到步上限即停止

- **WHEN** 一次性 `minihns run` 里已完成的步数达到 `--max-steps`
- **THEN** 最后一步的 `stop_reason` 为 `MAX_STEPS`（即使该步也要求调工具），`session/end` 被写入，run 以退出码 0 结束

#### Scenario: 围栏拒绝的步以 FENCE_DENIED 收尾

- **WHEN** 一次性 `minihns run` 的某步派发工具时发生围栏或审批拒绝
- **THEN** 该步写一条 `step/end` 且 `stop_reason` 为 `FENCE_DENIED`，`session/end` 的最终 `stop_reason` 也是 `FENCE_DENIED`

#### Scenario: 预算溢出的步以 CONTEXT_WINDOW_EXCEEDED 收尾

- **WHEN** 某步的装配预算读数超过压力预算，压缩之后仍超过它
- **THEN** 该步写一条 `step/end` 且 `stop_reason` 为 `CONTEXT_WINDOW_EXCEEDED`，`session/end` 的最终 `stop_reason` 也是它

#### Scenario: 团队预算超限的步以 TEAM_BUDGET_EXCEEDED 收尾

- **WHEN** 某步末，团队预算的 token / 墙钟 / 步数任一维度超过部署上限
- **THEN** 该步写一条 `step/end` 且 `stop_reason` 为 `TEAM_BUDGET_EXCEEDED`，`turn/end` 与 `session/end` 的最终 `stop_reason` 也是它

## ADDED Requirements

### Requirement: 团队预算由部署配置给出三个上限并在步末比较

团队预算 SHALL 由部署配置 `[team.budget]` 给出 token、墙钟、步数三个上限，缺省或不配置表示该维度关闭；关闭时 MUST NOT 存在预算判定分支，行为与改动前逐点等价。上限 MUST 在步末按「`usage` 四桶之和 / 运行起点到边界的单调时钟差 / 已完成步数」比较，MUST NOT 读日志 `ts` 推导时长。同一步内该维度已超限时，SHALL 记 `TEAM_BUDGET_EXCEEDED` 而 MUST NOT 记 `MODEL_COMPLETED` 或 `MAX_STEPS`（硬上限优先）；`ABORTED` 与 `FENCE_DENIED` 仍按各自那条轴优先。

#### Scenario: token 超限立刻收尾

- **WHEN** 团队预算 `max_tokens` 设为低于本次运行已消耗的 token 数
- **THEN** 该步 `stop_reason` 是 `TEAM_BUDGET_EXCEEDED`，本轮之后没有新的 `step/start`

#### Scenario: 墙钟按单调时钟

- **WHEN** 团队预算 `max_wall_seconds` 设为 1 秒，且某步的 provider 调用跨越它
- **THEN** 该步末收尾词是 `TEAM_BUDGET_EXCEEDED`；日志里 `ts` 来自更早的会话（如两年前）时不因此误熔断——时长读的是运行起点的单调时钟，不是 `ts` 差

#### Scenario: 步数优先记预算词

- **WHEN** 团队预算开启，某步同时达到 `max_steps` 与团队步数上限
- **THEN** 收尾词是 `TEAM_BUDGET_EXCEEDED`，不是 `MAX_STEPS`

#### Scenario: 关闭时零回归

- **WHEN** 部署未配置 `[team.budget]` 跑一次达到 `--max-steps` 的 run
- **THEN** 收尾词仍是 `MAX_STEPS`，`replay` 与改动前逐点相等

### Requirement: 预算熔断是显式结果且不自动续轮

任一维度超限 SHALL 以 `TEAM_BUDGET_EXCEEDED` 收尾该轮与该次运行，MUST NOT 自动续轮、MUST NOT 重试、MUST NOT 换模型或降级。熔断 MUST NOT 写 `error/fence` 或 `error/context`，MUST NOT 改 `turn/start` 的权限事实，MUST NOT 改沙箱档位、审批模式或工具表，MUST NOT 复用 `FENCE_DENIED` / `CONTEXT_WINDOW_EXCEEDED` 这两个词。读数按**会话**各记一份：成员继承同一份部署上限，但它吃掉的 token / 墙钟 / 步数 MUST NOT 记在父会话的读数上（见 `subagent-delegation` 的「父轮继续」）；根/团队合计总账留待后续 change。

#### Scenario: 熔断不续轮

- **WHEN** 有 active 目标时某轮因团队预算熔断收尾
- **THEN** `rounds_started` 不增、目标 `phase` 不变，且没有新轮

#### Scenario: 预算不串轴

- **WHEN** 一次因团队预算熔断的运行被检查
- **THEN** 日志里没有 `error/fence`、没有 `error/context`，`turn/start` 的 `sandbox` / `approval` 与本 change 之前相同，工具结果里没有围栏词
