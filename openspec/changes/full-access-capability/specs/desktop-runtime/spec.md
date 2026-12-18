## ADDED Requirements

### Requirement: 便携包启动宿主时下发权限开关

便携包的启动脚本（`start.sh` / `start.cmd`）在拉起 `minihns host` 时 SHALL 显式下发 `--allow-danger-full-access` 与 `--allow-auto-approval`，使 `/health.capabilities` 如实反映内核已支持「完全访问」。启动脚本 SHALL 继续只绑定 `127.0.0.1`；MUST NOT 因此放宽宿主自身的远程可达门槛（非 loopback 或 `--trusted-host` 时宿主仍拒绝 `--allow-danger-full-access`）。这两个 flag MUST NOT 改变默认权限：新会话仍按请求体的两轴装配，缺省仍是 `workspace-write` + `ask`。

#### Scenario: 打包启动后的能力位

- **WHEN** 通过便携包启动 host 后请求 `GET /health`
- **THEN** `capabilities.allow_danger_full_access` 与 `capabilities.allow_auto_approval` 都为 `true`，其余三字段与默认值相同

#### Scenario: 默认权限不变

- **WHEN** 便携包启动后创建会话且请求体不带 `sandbox` / `approval`
- **THEN** `session/start.payload` 的 `sandbox` 是 `workspace-write`、`approval` 是 `ask`，不会因为下发了许可就自动变成完全访问
