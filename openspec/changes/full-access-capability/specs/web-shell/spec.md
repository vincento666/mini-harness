## ADDED Requirements

### Requirement: 完全访问不可用的原因点名缺失的启动开关

壳 SHALL 用 `GET /health` 的 `capabilities.allow_danger_full_access` 与 `capabilities.allow_auto_approval` 共同判定「完全访问」是否可选。不可用时，composer 权限菜单的该项 SHALL `disabled`，其 `title` 与行内原因 SHALL 点名缺失的启动开关：只缺一个就只写那一个，两个都缺就两个都写；`capabilities` 尚未读到时 SHALL 单独说明「尚未读到宿主的 capabilities」，MUST NOT 声称宿主没有开启。新建会话回落时的工作区分组角标 `title` SHALL 使用同一判定与同一文案。能力位双开时 MUST NOT 渲染原因行，该项 SHALL 可选并照常进入风险确认。

#### Scenario: 只缺自动审批

- **WHEN** `capabilities.allow_danger_full_access` 为 `true`、`allow_auto_approval` 为 `false`
- **THEN**「完全访问」项 `disabled`，`title` 与行内原因含 `--allow-auto-approval` 且不含 `--allow-danger-full-access`；点击不发 `POST .../permission`

#### Scenario: 两个都缺

- **WHEN** 两个能力位都为 `false`
- **THEN** 原因同时点名 `--allow-danger-full-access` 与 `--allow-auto-approval`

#### Scenario: 能力位双开

- **WHEN** 两个能力位都为 `true`
- **THEN**「完全访问」项不 `disabled`，没有原因行；选中后先开风险确认浮窗

#### Scenario: capabilities 未读到

- **WHEN** `GET /health` 尚未返回或没有 `capabilities`
- **THEN** 原因说明尚未读到宿主的 capabilities，MUST NOT 断言宿主未开启
