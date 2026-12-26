## REMOVED Requirements

### Requirement: 成员 preset 复用部署的 subagent 白名单

**Reason**: 这条需求要求成员 preset MUST NOT 新增 `[team.presets]`，而本 change 的 P1/P2 已把成员 preset 的配置源改成 `[team.presets.*]`（O1）；留着它，主规格就同时说「MUST NOT 新增」与「SHALL 取自」，与实现也对不上。

**Migration**: 部署侧不需要动：没有 `[team.presets.*]` 时成员仍按 C-10 口径映射 `[subagent].presets` 与 `allowed_presets`（旧键不静默丢弃）；写了新表时进入迁移窗口并双读——v2 优先、v1 只补 `allowed_presets` 白名单内的缺口（ADR-0079）。同一条需求的正文与场景由下面 ADDED 的「成员 preset 来自部署的 Team 预设表」接住（含 `idle_timeout_seconds` 那一节，原文照搬）。

## ADDED Requirements

### Requirement: 成员 preset 来自部署的 Team 预设表

`team_spawn` 的 `preset` SHALL 取自 `[team.presets.<name>]`（O1 规范名；该表的热重载语义随
P3）。没有新表时，成员 SHALL 按 C-10 口径映射 `[subagent].presets` 与 `allowed_presets`；
写了新表时 SHALL 处于**迁移窗口**并双读（ADR-0079）：`[team.presets.<name>]` 优先，
`[subagent.presets.<name>]` 只补 v2 未定义、且该 id 落在 `[subagent] allowed_presets` 里的
缺口；补进来的条目 MUST NOT 带模型位（继承父端点）。双读 MUST NOT 扩大授权：v1 独有且不在
`allowed_presets` 里的 id 仍不可选。同名 id MUST 取 v2。`model` 语义见后两条 Requirement。
未知 preset id SHALL 是 `TOOL_ARGS_INVALID` 结果词，不是配置失败。

#### Scenario: preset 来自 Team 预设表

- **WHEN** 部署在 `[team.presets.explorer]` 里定义 `tools = ["read"]`，Lead 调
  `team_spawn(name="scout", task="…", preset="explorer")`
- **THEN** 成员的工具面就是那一条 preset 的工具面，子日志 `session/start.preset` 是 `explorer`

#### Scenario: 旧键仍可用但不是规范名

- **WHEN** 配置只有 `[subagent].presets` 与 `allowed_presets`，没有 `[team.presets.*]`
- **THEN** `team_spawn(preset=…)` 仍按 `[subagent]` 那张表派生，与 C-10 落地版逐点相同

#### Scenario: 两表并存时新表胜出

- **WHEN** 配置同时写 `[team.presets.explorer] tools = ["read"] persona = "新表"` 与
  `[subagent.presets.explorer] tools = ["read", "glob"] persona = "旧表"`，Lead 调
  `team_spawn(name="scout", task="…", preset="explorer")`
- **THEN** 子日志 `session/start` 的 `preset_persona` 是 `新表`、`tools` 是 `["read"]`；旧表的
  同名条目 MUST NOT 参与派生，也不是任何字段的来源

#### Scenario: 旧表独有的 id 在白名单内仍可派生

- **WHEN** 两表并存，`legacy` 只出现在 `[subagent.presets.legacy]`，且 `[subagent]
  allowed_presets = ["legacy"]`，Lead 调 `team_spawn(name="scout", task="…", preset="legacy")`
- **THEN** 派生成功，子日志 `session/start.preset` 是 `legacy`、`tools` 取自旧表那一条，
  没有 `preset_persona`

#### Scenario: 旧表独有但不在白名单内不可选

- **WHEN** 两表并存，`legacy` 只出现在 `[subagent.presets.legacy]`，且 `[subagent]
  allowed_presets` 里没有它，Lead 调 `team_spawn(name="scout", task="…", preset="legacy")`
- **THEN** 结果是 `TOOL_ARGS_INVALID`，且 `sessions/` 下不新建子会话日志（双读不扩大授权）

### Requirement: 迁移窗口的 preset 告警只出在装配期

`[subagent.presets]` 里有条目时，每次装配 SHALL 向 stderr 追加一行 `config.preset_deprecated`
（`key` 是 `[subagent.presets]`、`presets` 列它的全部 id、`replacement` 是 `[team.presets]`）；
同名 id 每个 SHALL 再追加一行 `config.preset_conflict`（`preset` / `winner` / `shadowed`）。
两行 SHALL 是进程级结构化日志：MUST NOT 写会话日志、MUST NOT 新增 durable 事件、`protocol`
仍 `1`。热重载的候选 SHALL 与装配期用同一把合并尺，但 MUST NOT 重复告警。

#### Scenario: 两表并存时 stderr 两行告警

- **WHEN** 配置同时写 `[team.presets.explorer]`、`[subagent.presets.explorer]` 与
  `[subagent.presets.legacy]`，`allowed_presets = ["explorer", "legacy"]`，启动一个会话
- **THEN** 退出码 0，stderr 恰好一行 `config.preset_deprecated`（`presets` 是 `explorer` 与
  `legacy`）与一行 `config.preset_conflict`（`preset` 是 `explorer`），且会话日志里
  `config.preset` 出现 0 次

#### Scenario: 只有规范表时没有迁移告警

- **WHEN** 配置只有 `[team.presets.explorer]`，没有 `[subagent.presets]`
- **THEN** 会话正常开始，stderr 没有 `config.preset_deprecated` 或 `config.preset_conflict`

#### Scenario: 热重载不重复告警

- **WHEN** 启动后改 `[subagent.presets.legacy]` 的工具面，再派生一个成员触发重载
- **THEN** 整表按新内容交换（`team.presets.reload` 是 `applied`），stderr 的
  `config.preset_deprecated` 仍只有装配期那一行

### Requirement: `[team]` 段的允许键与 `idle_timeout_seconds` 的数字口径

`[team]` 段 SHALL 接受 `enabled` / `budget` / `idle_timeout_seconds` / `presets`，其余未知键 SHALL
是 `CONFIG_UNKNOWN_KEY`。数字口径同 `[team.budget]` 一样把 `bool` 当类型不对（`true` 不是 1 秒）；
`idle_timeout_seconds` 另接受 `float`：负数与非有限值（`nan` / `inf`）SHALL 是
`CONFIG_INVALID_VALUE`，`int` SHALL 被接受并读成等值浮点。

#### Scenario: 成员额度不是配置项

- **WHEN** 配置里写 `[team] max_members = 2`
- **THEN** 结果是 `CONFIG_UNKNOWN_KEY`、退出码 2、不创建日志（额度只有 `MAX_MEMBERS` 一个来源）

#### Scenario: 空闲上限是唯一的存活配置项

- **WHEN** 配置里写 `[team] idle_timeout_seconds = 2`
- **THEN** 会话正常开始，成员在轮边界等消息超过 2 s 后按最后一轮 `stop_reason` 收尾；写成负数、`true`、`nan` 或 `inf` 则 `CONFIG_INVALID_VALUE`、退出码 2、不创建日志（非有限值必须在配置期拒：`nan` 会让上限比较恒假、功能静默退化成关闭）

### Requirement: 成员模型的唯一配置面是 Team 预设表的 `model` 位

`[team.presets.<name>]` SHALL 接受一个可选键 `model`（非空、非纯空白的字符串），作为该成员
preset 的静态模型绑定。**preset 表即白名单**：写进它的模型名就是被授权的集合，MUST NOT 另立
`[team] allowed_models` 或第二处模型白名单，MUST NOT 在 `[subagent.presets.*]` 再开一个模型位。
`model` MUST NOT 出现在任何工具入参里，也 MUST NOT 经 `session/start` 覆盖父会话的模型
（`session/start.payload.model` 是端点事实的回显，不是成员模型的入口）：它是部署配置，不是
运行期选择。子会话的生效模型 SHALL 只有两个来源：其成员 preset 的 `model`，或该
preset 没有 `model` 时继承父会话生效端点的模型；MUST NOT 有第三个来源。

#### Scenario: 合法绑定只改端点里的模型名

- **WHEN** 配置 `[team.presets.explorer] tools = ["read"]` 与 `model = "deepseek-chat"`，以
  `--provider deepseek --model deepseek-reasoner` 启动并派一个 `explorer` 成员
- **THEN** 成员 `model/request.model` 是 `deepseek-chat`，父是 `deepseek-reasoner`，
  `provider` / `base_url` / `api_key_env` 逐字相同，且都不含 `tier`；工具入参里没有模型字段

#### Scenario: 模型绑定在线路上生效

- **WHEN** 同一份配置派生一个 `explorer` 成员，父会话用 `deepseek-reasoner`
- **THEN** 端点收到的成员请求体 `model` 是 `deepseek-chat`、`Authorization` 与请求路径与父逐字
  相同；成员跑完后父会话的请求体仍是 `deepseek-reasoner`
- **THEN** 两个不同 preset 的成员并发时，各自请求体是自己的绑定值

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
