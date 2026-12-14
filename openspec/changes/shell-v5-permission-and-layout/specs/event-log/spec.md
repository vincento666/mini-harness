## ADDED Requirements

### Requirement: turn/start 记录当轮权限

每条 `turn/start` SHALL 在 payload 里记录该轮实际生效的围栏两条轴：`sandbox`（`read-only` / `workspace-write` / `danger-full-access`）与 `approval`（`ask` / `auto`）。两个字段 SHALL 恒出现，值取自该轮开始时的会话设置，MUST NOT 抄 `session/start.payload` 的创建快照。

权限切换 MUST NOT 表达为新 durable 事件类型；`turn/start` 是切换后在日志里的唯一痕迹。旧记录缺这两个字段 SHALL 是合法历史：`fold`、`replay`、投影与壳 MUST NOT 因此失败，读取方 MUST 回落 `session/start.payload` 的同名字段。这两个字段 MUST NOT 进入模型上下文、MUST NOT 改变折叠产物或计量聚合。

#### Scenario: 每轮都带当轮值

- **WHEN** 一个会话先以 `workspace-write` + `ask` 跑一轮，再切到 `read-only` + `ask` 跑一轮
- **THEN** 两条 `turn/start` 都含 `sandbox` / `approval`，第一条是 `workspace-write` + `ask`，第二条是 `read-only` + `ask`；第一条记录逐字节不变

#### Scenario: 旧日志可读

- **WHEN** 读一份只有 `{"turn_id": "s1"}` 的旧 `turn/start`
- **THEN** `fold` 成功、`replay` 退出码 0、壳投影不报错，当前权限回落 `session/start.payload`

#### Scenario: 不新增事件类型

- **WHEN** 会话内切换一次权限后发一条消息
- **THEN** 事件类型集合与切换前相同，没有以 `permission` 命名的 durable 事件
