# Spec Delta

## ADDED Requirements

### Requirement: 工具面按宿主能力装配

系统 SHALL 在会话装配时按入口（`run` / `chat` / `serve` / `host` / `subagent`）决定宿主能力集合：
`chat` 与 `host` 声明 `present` 与 `ask_user`，`run` / `serve` / `subagent` 不声明任何宿主能力。
依赖未声明能力的工具 MUST NOT 出现在 `ToolRegistry.specs()` 发给 provider 的声明里，也 MUST NOT
出现在 `session/start.payload.tools` 里。能力的来源是入口，MUST NOT 由模型或 provider 决定。
审批门与审批默认值不属于宿主能力，本 Requirement MUST NOT 改变它们。

#### Scenario: headless 会话不暴露宿主工具

- **WHEN** 以 `run` 或 `serve` 方式启动会话
- **THEN** 发给 provider 的工具声明里没有 `present` 与 `ask_user`，`session/start.payload.tools`
  也没有它们

#### Scenario: 子会话不继承父的壳能力

- **WHEN** 一个 `host` 或 `chat` 会话派出子代理
- **THEN** 子会话的 `session/start.payload.tools` 没有 `present` 与 `ask_user`

#### Scenario: host 与 chat 会话暴露宿主工具

- **WHEN** `host` 或 `chat` 会话声明了 `present` 与 `ask_user`
- **THEN** 两个工具出现在工具声明里，调用行为与改动前一致

#### Scenario: 被裁掉的工具调用得到既有结果词

- **WHEN** 模型调用一个因宿主能力缺失而未注册的工具
- **THEN** 该调用得到 `UNKNOWN_TOOL`，MUST NOT 新增 `TOOL_UNAVAILABLE`

#### Scenario: 能力声明可审计

- **WHEN** 会话启动并写出 `session/start`
- **THEN** `payload.capabilities` 是本次声明的能力集合（没有能力时是空数组），
  `replay` 只读日志，不依赖当前宿主

#### Scenario: 白名单与能力裁剪同时存在

- **WHEN** 配置白名单写了 `present`，但会话以 `run` 入口启动
- **THEN** 装配不因白名单报错，最终工具表按能力裁剪掉 `present`
