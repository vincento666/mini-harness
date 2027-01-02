## ADDED Requirements

### Requirement: 壳收件箱只保留待排期区

壳日程收件箱（`schedule-inbox-pop`）SHALL 只渲染「待排期区」：当前范围（`scope`）内 `plainDate` 为空且 `kind !== "milestone"` 的条目，每条 SHALL 保留「排今天」与「排明天」两个写入动作（分别写 `plainDate = today` 与 `plainDate = addDays(today, 1)`）以及条目选中态。收件箱入口 SHALL 保留：`SchedulePane` 的收件箱按钮与 `Inspector` 的「回收收件箱」（`inspector-to-inbox`）MUST NOT 被移除或改名。收件箱 MUST NOT 渲染「待确认」标题、pending 操作列表或任何 `pending-*` 锚点（`pending-<operationId>` / `pending-approve-*` / `pending-reject-*`）。

#### Scenario: 打开收件箱只有待排期条目

- **WHEN** 日程状态里有 `plainDate` 为空的非里程碑条目，打开收件箱
- **THEN** 收件箱显示这些条目与各自的「排今天」「排明天」，页面里没有「待确认」标题，也没有任何 `pending-*` 锚点

#### Scenario: 收件箱入口与回收动作保留

- **WHEN** 选中一个已排期条目，点「回收收件箱」
- **THEN** 该条目的 `plainDate` 被清空，收件箱随即打开并出现该条目

### Requirement: 壳不请求也不暴露 proposals 批准/拒绝

壳 MUST NOT 请求 `/schedule/proposals`（含 `?state=pending` 查询）或 `/schedule/proposals/{id}/operations/{operationId}/{approve|reject}`，MUST NOT 导出 `fetchPendingProposals` / `decideProposal` 两个客户端函数。日程 store MUST NOT 持有 `pendingProposals` 状态，MUST NOT 提供 `loadPending` 与 `decide` 动作；`toggleInbox` SHALL 只切换 `inboxOpen`，MUST NOT 因打开收件箱而发出任何请求。打开收件箱、连接 SSE 流、写入条目与计时动作 SHALL 都不产生 proposals 请求。

#### Scenario: 打开收件箱不发 proposals 请求

- **WHEN** 打开收件箱并等待一次状态刷新
- **THEN** 壳发出的请求里没有任何 URL 含 `/schedule/proposals`

#### Scenario: 批准/拒绝入口不存在

- **WHEN** 在收件箱里查找批准或拒绝动作
- **THEN** 找不到任何可点击的批准 / 拒绝控件，store 上也没有 `decide` / `loadPending` / `pendingProposals`

### Requirement: proposals 的 SSE 事件被忽略

壳收到 `schedule/changed` 且 `entity === "proposal"` 的事件时 SHALL 只把 `revision` 推进到事件值，MUST NOT 改动 `items` / `projects` / `stages` / `workspace` / `activeTimer` / `selectedId`，MUST NOT 因该事件触发整表重载。epoch 不一致、`revision` 跳号或 `requiresResync` 为真时，壳 SHALL 仍按既有规则整表重载（`loadState`），该规则不因本 change 改变。

#### Scenario: proposal 事件只推进 revision

- **WHEN** 壳在 `epoch = "e1"`、`revision = 5` 时收到 `entity === "proposal"`、`revision = 6` 的事件
- **THEN** store 的 `revision` 变为 `6`，`items` 与事件前逐项相同，且没有触发 `GET /schedule/state`

#### Scenario: 跳号仍整表重载

- **WHEN** 壳在 `revision = 5` 时收到 `entity === "proposal"`、`revision = 7` 的事件
- **THEN** 壳按既有规则触发整表重载
