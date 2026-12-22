## MODIFIED Requirements

### Requirement: 成员 preset 来自部署的 Team 预设表

`team_spawn` 的 `preset` SHALL 取自 `[team.presets.<name>]`（O1 规范名，落地见
`team-preset-hot-reload`）。`[team]` 段 SHALL 接受 `enabled` / `budget` / `presets`，其余未知键
SHALL 是 `CONFIG_UNKNOWN_KEY`。没有新表时，成员 SHALL 按 C-10 口径映射 `[subagent].presets` 与
`allowed_presets`；一旦写了新表，它就 MUST 是成员 preset 的唯一来源。成员 preset 的字段与
`model` 语义见本 delta 的另两条 Requirement。未知 preset id SHALL 是 `TOOL_ARGS_INVALID` 结果词。

#### Scenario: preset 来自 Team 预设表

- **WHEN** 部署在 `[team.presets.explorer]` 里定义 `tools = ["read"]`，Lead 调
  `team_spawn(name="scout", task="…", preset="explorer")`
- **THEN** 成员的工具面就是那一条 preset 的工具面，子日志 `session/start.preset` 是 `explorer`

#### Scenario: 旧键仍可用但不是规范名

- **WHEN** 配置只有 `[subagent].presets` 与 `allowed_presets`，没有 `[team.presets.*]`
- **THEN** `team_spawn(preset=…)` 仍按 `[subagent]` 那张表派生，与 C-10 落地版逐点相同

#### Scenario: 成员额度不是配置项

- **WHEN** 配置里写 `[team] max_members = 2`
- **THEN** 结果是 `CONFIG_UNKNOWN_KEY`、退出码 2、不创建日志（额度只有 `MAX_MEMBERS` 一个来源）

## ADDED Requirements

### Requirement: 成员模型的唯一配置面是 Team 预设表的 `model` 位

`[team.presets.<name>]` SHALL 接受一个可选键 `model`（非空、非纯空白的字符串），作为该成员
preset 的静态模型绑定。**preset 表即白名单**：写进它的模型名就是被授权的集合，MUST NOT 另立
`[team] allowed_models` 或第二处模型白名单，MUST NOT 在 `[subagent.presets.*]` 再开一个模型位。
`model` MUST NOT 出现在任何工具入参、`session/start` 的创建参数或宿主 HTTP 请求体里：它是部署
配置，不是运行期选择。子会话的生效模型 SHALL 只有两个来源：其成员 preset 的 `model`，或该
preset 没有 `model` 时继承父会话生效端点的模型；MUST NOT 有第三个来源。

#### Scenario: 合法绑定只改端点里的模型名

- **WHEN** 配置 `[team.presets.explorer] tools = ["read"]` 与 `model = "deepseek-chat"`，以
  `--provider deepseek --model deepseek-reasoner` 启动并派一个 `explorer` 成员
- **THEN** 成员 `model/request.model` 是 `deepseek-chat`，父是 `deepseek-reasoner`，
  `provider` / `base_url` / `api_key_env` 逐字相同，且都不含 `tier`；工具入参与宿主 HTTP
  请求体里没有模型字段

#### Scenario: 不写模型位等于继承

- **WHEN** 成员 preset 不写 `model`
- **THEN** 同一份配置正常启动，成员的 `model/request.model` 与基线逐点相同（继承父端点）

#### Scenario: 旧键上的模型位是迁移提示

- **WHEN** 配置写 `[subagent.presets.explorer] model = "deepseek-chat"`
- **THEN** 结果是 `CONFIG_INVALID_VALUE`、退出码 2、不创建日志，`detail` 指向
  `[team.presets.explorer]`；MUST NOT 静默接受或静默丢弃

### Requirement: 模型位的非法取值在装配期失败

`model` 不是字符串、是空串或纯空白 SHALL 以 `CONFIG_INVALID_VALUE` 在会话开始之前失败；成员
preset 里的其它未知键（含 `tier` / `auto`）SHALL 以 `CONFIG_UNKNOWN_KEY` 失败；父会话没有端点
（`provider = mock`）而任一成员 preset 写了 `model` SHALL 以 `CONFIG_INVALID_VALUE` 失败，
MUST NOT 静默忽略。这些失败都在会话开始之前以退出码 2 结束、不创建日志，`detail` 点名是哪一档
preset；热重载候选 SHALL 用同一把尺，失败时保持旧表。

#### Scenario: 空模型名是配置失败

- **WHEN** `[team.presets.explorer] model = ""`（或只有空白）
- **THEN** 退出码 2、`CONFIG_INVALID_VALUE`，`sessions/` 下没有新日志，`detail` 含 `explorer`

#### Scenario: 非字符串模型是配置失败

- **WHEN** `[team.presets.explorer] model = 3`
- **THEN** 退出码 2、`CONFIG_INVALID_VALUE`，不创建日志

#### Scenario: mock 下写模型是配置失败

- **WHEN** `--provider mock` 且 `[team.presets.explorer] model = "deepseek-chat"`
- **THEN** 退出码 2、`CONFIG_INVALID_VALUE`（CLI 面上是 `INVALID_ARGUMENT`），不创建日志；
  MUST NOT 静默忽略该键让会话跑起来

#### Scenario: 档位词是未知键

- **WHEN** `[team.presets.explorer]` 里写 `tier = "fast"` 或 `auto = true`
- **THEN** 退出码 2、`CONFIG_UNKNOWN_KEY`，不创建日志
