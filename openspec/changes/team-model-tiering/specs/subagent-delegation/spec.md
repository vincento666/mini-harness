## ADDED Requirements

### Requirement: 成员模型只有 preset 与继承两个来源

成员子会话的生效模型 SHALL 只有两个来源：成员 preset（`[team.presets.<name>]`）的 `model`，或
该 preset 没有 `model` 时继承父会话生效端点的模型；MUST NOT 有第三个来源。有绑定时 SHALL 按它
重建子 provider，`base_url` / `api_key_env` 与代理随父；MUST NOT 只改子 `settings.endpoint`
而不改线路实际发出的 `model`。preset id 运行期解析不到 SHALL 返回既有 `TOOL_ARGS_INVALID`
且不建子日志，MUST NOT 回落父模型。模型真相是 `model/request.model`，MUST NOT 新增 `model/*`
事件。绑定 SHALL 进派生快照事实：改表后新派生用新模型，已派生成员的模型与日志 MUST NOT 改变。

#### Scenario: preset 绑定模型生效

- **WHEN** `[team.presets.explorer]` 绑 `a`、父会话用 `b`，根会话用 `explorer` 建一个成员
- **THEN** 成员的每个 HTTP 请求体里 `model` 都是 `a`、`Authorization` 与 `base_url` 与父逐字相同，
  子日志每条 `model/request.model` 也是 `a`；父会话发的是 `b`

#### Scenario: 没绑定就继承父

- **WHEN** `[team.presets.explorer]` 没有 `model` 字段
- **THEN** 成员每条 `model/request.model` 都等于父会话的模型，其余三个字段也与父相同

#### Scenario: 未解析的 preset 不回落父模型

- **WHEN** 派发时指定的 preset id 不在装配期可选集合里
- **THEN** 结果是 `TOOL_ARGS_INVALID`，不创建子日志，也不改用父模型起一个子会话

#### Scenario: 改模型只影响下一次派生

- **WHEN** Lead 运行中把成员 preset 的 `model` 从 `a` 改成 `c`，随后再 `team_spawn`
- **THEN** 新派生的成员每条 `model/request.model` 是 `c`；改表前已派生的成员仍是 `a`，
  它的日志与 `session/start.components` 逐字不变

### Requirement: 模型没有运行期选择路径

系统 MUST NOT 存在按任务难度选择模型、失败后换模型重试、按价格或负载选模型、切换 provider 的
代码路径。任何失败（含 `PROVIDER_ERROR` 与 `TEAM_BUDGET_EXCEEDED`）MUST NOT 改变本次派发或本次
运行的模型。`team_spawn` 与 `subagent` 的工具入参 schema MUST NOT 含 `model` / `tier` / `auto` 或
任何等价字段，`SubagentRequest` MUST NOT 携带模型。

#### Scenario: 工具面没有模型字段

- **WHEN** 取 `team_spawn` 与 `subagent` 的入参 JSON schema
- **THEN** 递归扫描不到 `model` / `tier` / `auto` 任何一个键

#### Scenario: 预算熔断不换模型

- **WHEN** 一个绑了 `a` 的成员因 `TEAM_BUDGET_EXCEEDED` 收尾
- **THEN** 它的日志里 `model/request.model` 只有一个取值 `a`，没有第二个模型的调用

### Requirement: 模型不改变工具与权限

改成员 preset 的 `model` MUST NOT 改变该 preset 的工具表、沙箱子档、审批模式、`max_steps` 或预算
上限；模型与权限/工具是两条独立轴，MUST NOT 出现「模型越强、权限越大」的绑定。模型绑定 SHALL 进
部署组合事实（`TeamPresetEntry.facts()` 与 `TeamPresetTable.revision`）：只改 `model` 也换 hash。

#### Scenario: 模型不改变权限与工具

- **WHEN** 只把 `implementer` 的 `model` 从 `a` 改成 `b`，其它配置不动
- **THEN** 子会话的 `session/start.tools`、`turn/start.sandbox` / `approval`、`max_steps` 与改前
  逐字相同，只有 `model/request.model` 与 `components[subagent].config_hash` 变
