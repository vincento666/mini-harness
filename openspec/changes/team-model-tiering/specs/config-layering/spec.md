## ADDED Requirements

### Requirement: 团队 preset 的模型白名单

`[team.presets.<name>]` SHALL 接受一个可选键 `model`（非空字符串），其值 MUST 出现在 `[team] allowed_models`（非空字符串数组）里；不在白名单里、是空串或非字符串 SHALL 以 `CONFIG_INVALID_VALUE` 在会话开始之前失败（退出码 2、不创建日志）；preset 表的其它未知键 SHALL 以 `CONFIG_UNKNOWN_KEY` 失败。`allowed_models` 缺省是空数组，此时任何 preset 写 `model` SHALL 以 `CONFIG_INVALID_VALUE` 失败，整个特性等价于关闭。

`model` MUST NOT 出现在任何工具入参、`session/start` 的创建参数或宿主 HTTP 请求体里：它是部署配置，不是运行期选择。父会话没有端点（`provider = mock`）而 preset 写了 `model` 时 SHALL 以 `CONFIG_INVALID_VALUE` 失败，MUST NOT 静默忽略。

#### Scenario: 白名单外模型是配置失败

- **WHEN** 配置 `[team] allowed_models = ["a"]`、`[team.presets.explorer] model = "b"`
- **THEN** 启动退出码为 2、stderr 含 `CONFIG_INVALID_VALUE`，会话目录里没有新日志

#### Scenario: 未知键仍是既有码

- **WHEN** `[team.presets.explorer]` 里写 `tier = "fast"`
- **THEN** 退出码 2、stderr 含 `CONFIG_UNKNOWN_KEY`，不创建日志

#### Scenario: 没配白名单就不能写模型

- **WHEN** 只写 `[team.presets.explorer] model = "a"`，没有 `allowed_models`
- **THEN** 退出码 2、`CONFIG_INVALID_VALUE`；不写 `model` 时同一份配置正常启动

#### Scenario: mock 下写模型是配置失败

- **WHEN** `provider = "mock"` 且 `[team.presets.explorer] model = "a"`（白名单含 `a`）
- **THEN** 退出码 2、`CONFIG_INVALID_VALUE`，不静默忽略该键
