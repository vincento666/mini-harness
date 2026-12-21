## ADDED Requirements

### Requirement: preset 的 `model` 位是唯一的模型配置面

`[subagent.presets.<name>]` SHALL 接受一个可选键 `model`（非空、非纯空白的字符串），作为该 preset 的静态模型绑定。**preset 表即白名单**：写进它的模型名就是被授权的集合，MUST NOT 另立 `[team] allowed_models` 或第二处模型白名单，MUST NOT 新增 `[team.presets.*]` 表。`model` MUST NOT 出现在任何工具入参、`session/start` 的创建参数或宿主 HTTP 请求体里：它是部署配置，不是运行期选择。

#### Scenario: 合法绑定只改端点里的模型名

- **WHEN** 配置 `[subagent.presets.explorer] tools = ["read"]` 与 `model = "deepseek-chat"`，以 `--provider deepseek --model deepseek-reasoner` 启动并派一个 `explorer` 子会话
- **THEN** 两份 `session/start.payload` 的 `model` 分别是各自端点生效的模型名（父 `deepseek-reasoner`、子 `deepseek-chat`），`base_url` / `api_key_env` 逐字相同，且都不含 `tier`；工具入参与宿主 HTTP 请求体里没有模型字段

#### Scenario: 不写模型位等于关闭

- **WHEN** 所有 preset 都不写 `model`
- **THEN** 同一份配置正常启动，子会话模型与基线逐点相同（继承父端点）

### Requirement: 模型位的非法取值在装配期失败

`model` 不是字符串、是空串或纯空白 SHALL 以 `CONFIG_INVALID_VALUE` 在会话开始之前失败；preset 表里的其它未知键（含 `tier` / `auto`）SHALL 以 `CONFIG_UNKNOWN_KEY` 失败；父会话没有端点（`provider = mock`）而任一 preset 写了 `model` SHALL 以 `CONFIG_INVALID_VALUE` 失败，MUST NOT 静默忽略。这些失败都在会话开始之前以退出码 2 结束、不创建日志，`detail` 点名是哪一档 preset。

#### Scenario: 空模型名是配置失败

- **WHEN** `[subagent.presets.explorer] model = ""`（或只有空白）
- **THEN** 退出码 2、`CONFIG_INVALID_VALUE`，`sessions/` 下没有新日志，`detail` 含 `explorer`

#### Scenario: 非字符串模型是配置失败

- **WHEN** `[subagent.presets.explorer] model = 3`
- **THEN** 退出码 2、`CONFIG_INVALID_VALUE`，不创建日志

#### Scenario: mock 下写模型是配置失败

- **WHEN** `--provider mock` 且 `[subagent.presets.explorer] model = "deepseek-chat"`
- **THEN** 退出码 2、`CONFIG_INVALID_VALUE`（CLI 面上是 `INVALID_ARGUMENT`），不创建日志；MUST NOT 静默忽略该键让会话跑起来

#### Scenario: 档位词是未知键

- **WHEN** `[subagent.presets.explorer]` 里写 `tier = "fast"` 或 `auto = true`
- **THEN** 退出码 2、`CONFIG_UNKNOWN_KEY`，不创建日志
