## ADDED Requirements

### Requirement: Team 面板只投影宿主已有真相

壳 SHALL 只在 `GET /health` 的 `capabilities.agent_team` 为 `true` 时启用 Team 形态；未启用、宿主 404 或没有该键时 MUST NOT 请求团队端点、MUST NOT 渲染面板，界面 SHALL 与既有无 Team 形态逐像素同构。启用时壳 SHALL 从 `GET /sessions/{id}/team` 取 roster（名字、preset、状态、`last_seq`、`started_at`）与 `max_members`，并 SHALL 与 `GET /sessions` 的十键条目按 `session_id` 对齐；MUST NOT 从工具事件推断成员、MUST NOT 在壳里另存一份 roster。

#### Scenario: 旧宿主完全回退

- **WHEN** `GET /health` 的 `capabilities` 里没有 `agent_team`
- **THEN** 壳不发 `/sessions/{id}/team` 请求，不渲染 Team 面板，界面与改动前同构

#### Scenario: 面板与宿主逐项相等

- **WHEN** 根会话有两个成员
- **THEN** 面板显示两行，名字 / preset / 状态 / `last_seq` 与 `/sessions/{id}/team` 响应逐项相等，`max_members` 显示 8

### Requirement: 轻任务板由会话树派生且不冒充完成

轻任务板的每张卡 SHALL 对应一个成员或委派会话，状态 SHALL 按固定优先级派生：宿主活条目的 `running` / `idle` → 父会话日志里该次委派的 `tool/result.subagent.status` → `stop_reason`。`TEAM_BUDGET_EXCEEDED` SHALL 显示为失败态（复用既有 `STOP_LABEL` 的文案）；`stop_reason` 不在词表里时 SHALL 显示「未识别结束原因」，MUST NOT 显示「已完成」。卡片 MUST NOT 提供创建、认领、重开或编辑任务的操作，MUST NOT 新增状态词。

#### Scenario: 熔断成员显示失败态

- **WHEN** 一个成员因 `TEAM_BUDGET_EXCEEDED` 收尾
- **THEN** 它的卡片显示「团队预算超限」这一失败态，不显示「已完成」

#### Scenario: 未知结束原因不冒充完成

- **WHEN** 回执缺失且 `stop_reason` 是一个壳不认识的词
- **THEN** 卡片显示「未识别结束原因」，MUST NOT 显示「已完成」

### Requirement: 成员会话的打开与停止

壳 SHALL 允许从面板点开成员：`running` / `idle` 走只读直播（`/events?snapshot=1`），`ended` 走历史回放（`/history/events?from=0`）；打开时 composer SHALL 只读，MUST NOT 发 `POST /messages`、`POST /resume` 或 `DELETE`。停止 SHALL 只调 `POST /sessions/{id}/cancel`，MUST NOT 调模型的 `interrupt_agent`、MUST NOT 新增停止端点；收到收尾后该行 SHALL 变 `ended`。

#### Scenario: 打开运行中成员走直播

- **WHEN** 点开一个 `running` 成员
- **THEN** 请求的是 `/events?snapshot=1`，画布出现该成员自己的记录，composer 只读且没有发任何变更请求

#### Scenario: 停止后行收敛

- **WHEN** 人对一个成员点停止
- **THEN** 壳只发一次 `POST /sessions/{member_id}/cancel`，该行随后变 `ended`，没有 `running` 残留
