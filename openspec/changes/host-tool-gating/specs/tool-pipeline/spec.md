# Spec Delta

## ADDED Requirements

### Requirement: 工具面按宿主能力装配

系统 SHALL 在会话装配时按宿主声明的能力决定工具面；依赖未声明能力的工具 MUST NOT 出现在
`ToolRegistry.specs()` 发给 provider 的声明里。`present` 与 `ask_user` MUST 只在宿主声明对应能力时
注册。能力的声明来源（`session/start` / CLI flag / config）与缺失工具的调用结果词由本 change 的
design 人裁后确定；在确定前实现 MUST 保持现状。

#### Scenario: headless 会话不暴露宿主工具

- **WHEN** 以 `run` 或 headless 方式启动会话，未声明 `present` / `ask_user` 能力
- **THEN** 发给 provider 的工具声明里没有 `present` 与 `ask_user`

#### Scenario: host 会话暴露宿主工具

- **WHEN** host 会话声明了 `present` 与 `ask_user`
- **THEN** 两个工具出现在工具声明里，调用行为与当前 host 会话一致

#### Scenario: 能力声明可审计

- **WHEN** 会话启动并写出 `session/start`
- **THEN** 投影里能看到本次会话声明的能力集合，`replay` 不依赖当前宿主
