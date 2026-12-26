## MODIFIED Requirements

### Requirement: Team 成员只由 Lead 经 team_spawn 创建

Team 成员 SHALL 只由具备 Team 通道的 Lead 会话经 `team_spawn(name, task, preset?)` 创建；`preset` SHALL 取自 `[team.presets.<name>]`（规范名；迁移窗口内双读 `[subagent.presets.*]` 的白名单内缺口，见 `config-layering` 与 ADR-0079），部署没有这张新表时 SHALL 回落既有的 `[subagent.presets.*]` 白名单（`allowed_presets`）里的 id，`name` SHALL 匹配 `^[a-z][a-z0-9_-]{0,31}$`。创建 SHALL 在 spawn 之前对同一 `roster_root` 的活条目查重，并 SHALL 消费宿主登记函数的返回值：登记失败时 MUST 取消该子会话并等其收尾，结果词 `TEAM_NAME_TAKEN`，MUST NOT 留下「未登记而仍在运行」的子会话。`team_spawn` MUST NOT 接受模型、工具名或沙箱参数。

#### Scenario: 建成一个可见成员

- **WHEN** Lead 调 `team_spawn(name="scout", task="读 AGENTS.md 首段", preset="explorer")`
- **THEN** 该调用返回成功，`GET /sessions` 立刻有一条 `status == "running"`、`depth == 1`、`parent_session_id` 是 Lead 的条目，`list_agents` 能按名字列出它

#### Scenario: 重名不产生任何东西

- **WHEN** 同一 roster 里已有 `scout`，再 `team_spawn(name="scout", …)`
- **THEN** 结果是 `TEAM_NAME_TAKEN`，没有新的子会话日志、没有新条目、第一个成员的状态与日志都不变

#### Scenario: 登记兜底不留半登记

- **WHEN** 宿主登记函数在 spawn 之后返回假（竞态兜底路径）
- **THEN** 该子会话被取消并收尾，`team_spawn` 返回 `TEAM_NAME_TAKEN`，列表里没有 `running` 残留

#### Scenario: 成员不能建成员

- **WHEN** 一个成员在自己的轮里调 `team_spawn`
- **THEN** 结果是 `DEPTH_EXCEEDED`，不创建子日志

## ADDED Requirements

### Requirement: 成员模型只有 preset 与继承两个来源

成员子会话的生效模型 SHALL 只有两个来源：成员 preset（`[team.presets.<name>]`）的 `model`，或
该 preset 没有 `model` 时继承父会话的模型；MUST NOT 有第三个来源。有绑定时 SHALL 让子
`settings.endpoint.model`、子日志每条 `model` 与 HTTP 请求体的 `model` 同为一个值：派生期 MUST
用 `rebind_model` 克隆活着的父 provider 只换模型（MUST NOT 原地改父 provider，MUST NOT 走重解析
端点与密钥的路径），其余端点事实随父。preset id 解析不到 SHALL 返回既有 `TOOL_ARGS_INVALID`、
不建子日志，MUST NOT 回落父模型。绑定 SHALL 进派生快照事实：改表后新派生用新模型，已派生成员
的模型与日志 MUST NOT 改变；MUST NOT 新增 `model/*` 事件。

#### Scenario: preset 绑定进子端点、子日志与请求体

- **WHEN** `[team.presets.explorer]` 绑 `a`、父会话用 `b`，根会话用 `explorer` 建一个成员
- **THEN** 成员子会话的 `settings.endpoint.model` 与子日志每条 `model/request.model` 都是 `a`，
  `base_url` / `api_key_env` 与父逐字相同；父会话的 `model/request.model` 仍是 `b`
- **THEN** 端点收到的成员请求体 `model` 也是 `a`，`Authorization` 与请求路径随父；成员跑完后
  父会话再发一次请求，请求体仍是 `b`（克隆实例，父的 provider 不被改写）
- **THEN** 两个不同 preset 的成员并发时，各自请求体是自己的绑定值（兄弟成员不串）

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
