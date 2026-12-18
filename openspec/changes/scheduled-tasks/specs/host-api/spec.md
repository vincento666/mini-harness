## ADDED Requirements

### Requirement: 定时任务定义

一条定时任务 SHALL 由 `name`、`prompt`、`kind`、`expression`、`timezone`、`workspace`、`provider_id`、`permissions`、`enabled` 九个字段描述。`kind` 只接受 `cron` 与 `interval`。`interval` 写作「数字 + `s/m/h/d`」，`cron` 是五字段（分 时 日 月 周）。`timezone` MUST 是 IANA 名。`workspace` MUST 是宿主可见的绝对目录；远程宿主固定了工作区时 MUST 与固定值一致。`provider_id` 为空串 SHALL 表示跟随宿主默认 provider，非空时 MUST 指向已配置模型的 provider 记录。任一字段校验失败 MUST 是 400 `INVALID_ARGUMENT`，且 MUST NOT 落盘或部分生效。

#### Scenario: 相对路径或坏表达式不落盘

- **WHEN** 用 `workspace: "relative"` 或 `expression: "bad"` 创建任务
- **THEN** 响应 400 `INVALID_ARGUMENT`，`GET /schedules` 仍是空列表

#### Scenario: 空 provider_id 跟随宿主默认

- **WHEN** 创建任务时 `provider_id` 为空串
- **THEN** 创建成功，触发时使用宿主默认 provider

### Requirement: 无人值守权限默认全关

`permissions` 的三项（`danger_full_access` / `auto_approval` / `network`）MUST 缺省全为 `false`。前两项 MUST 在宿主启动期分别有 `--allow-danger-full-access` / `--allow-auto-approval` 才允许为 `true`；没有放行时的请求 MUST 是 400 `INVALID_ARGUMENT` 且 detail 指出缺哪个 flag。

#### Scenario: 默认权限全关

- **WHEN** 创建一条不带 `permissions` 的任务
- **THEN** 返回的 `permissions` 三项都是 `false`

#### Scenario: 越权的危险权限被拒

- **WHEN** 宿主没有 `--allow-danger-full-access`，请求体把 `danger_full_access` 设为 `true`
- **THEN** 400 `INVALID_ARGUMENT`，detail 含 `--allow-danger-full-access`，列表不变

### Requirement: 定时任务列表与创建端点

宿主 SHALL 提供 `GET /schedules`（同时接受 `HEAD`）与 `POST /schedules`，鉴权与来源栅栏与既有路由同一口径。`GET` SHALL 返回 `{"schedules": [...]}`；每条 MUST 含定义字段与 `id`、`created_at`、`next_run_at`（UTC ISO 或 `null`）、`last_run`（`at` / `result` / `reason` / `session_id`，没跑过是 `null`）、`consecutive_failures`、`paused_reason`。`POST` 成功 SHALL 是 201 与同形状条目；任务数达到 `capabilities.schedules` 后新建 MUST 是 400。

#### Scenario: 创建与列出

- **WHEN** 创建一条 `interval` 任务后 `GET /schedules`
- **THEN** 创建是 201 且 `enabled: true`、`next_run_at` 是 UTC ISO；列表里恰有这一条

#### Scenario: 上限

- **WHEN** 已有 20 条任务时再 `POST /schedules`
- **THEN** 400 `INVALID_ARGUMENT`，detail 含「上限」

### Requirement: 定时任务编辑与删除端点

宿主 SHALL 提供 `PATCH /schedules/{id}` 与 `DELETE /schedules/{id}`。`PATCH` MUST 只改给出的键并在任何校验失败时一条字段都不动，成功回 200 与更新后的条目；换表达式或时区 SHALL 把已消费的计划时刻重置为当前，成功 `PATCH` SHALL 清零连续失败与暂停原因。`DELETE` SHALL 回 `{"id": ...}`。未知 id MUST 是 404 `SCHEDULE_NOT_FOUND`。宿主没有装配调度器时四个端点 MUST 是 503 `SCHEDULES_UNAVAILABLE`。

#### Scenario: 启停往返

- **WHEN** `PATCH {"enabled": false}` 后 `GET /schedules`
- **THEN** 该条 `enabled` 为 `false`，其它字段不变

#### Scenario: 未知 id 是 404

- **WHEN** `PATCH` 或 `DELETE` 一个不存在的任务 id
- **THEN** 404，`error.code` 为 `SCHEDULE_NOT_FOUND`

#### Scenario: 重启后任务仍在

- **WHEN** 创建任务后重启宿主（同一 `MINIHNS_CONFIG_DIR`）
- **THEN** `GET /schedules` 仍返回该任务，`enabled` 与表达式不变

### Requirement: 每次触发新建会话并记录 trigger

每次触发 SHALL 新建一个独立会话，MUST NOT 复用上一次的会话；会话的 `workspace` 与 provider MUST 取自任务定义。该轮的 `user/message.payload` SHALL 追加 `trigger: {"kind": "schedule", "id": <task_id>}`；这是既有 payload 的加法字段，MUST NOT 新增 durable 事件类型，`protocol` MUST 保持 `1`。轮结束与会话收尾后宿主 SHALL 关闭该会话以释放 `MAX_SESSIONS` 额度。

#### Scenario: 触发记录带 trigger

- **WHEN** 一条任务触发并跑完一轮
- **THEN** 新会话的 `user/message.payload.trigger` 是 `{"kind": "schedule", "id": "<task id>"}`；`protocol` 仍为 `1`

#### Scenario: 跑完即关会话

- **WHEN** 一次触发的那轮正常结束
- **THEN** 该会话状态为 `ended`，日志里有一条 `session/end`

### Requirement: 运行结果的成功与失败判定

一次运行 SHALL 记为成功仅当最后一轮 `turn/end.stop_reason` 是 `MODEL_COMPLETED` 且会话不是失败收尾；其余 stop_reason（含 `PROVIDER_ERROR`、`NETWORK_ERROR`、`FENCE_DENIED`、`CONTEXT_WINDOW_EXCEEDED`）与读不出 `turn/end` 都 SHALL 记为失败，原因写 stop_reason 或 `NO_TURN_END`。

#### Scenario: 失败原因是 stop_reason

- **WHEN** 触发的那轮以 `PROVIDER_ERROR` 结束
- **THEN** 该任务的 `last_run.result` 是 `failure`，`reason` 是 `PROVIDER_ERROR`，`session_id` 指向那次会话

### Requirement: 错过只补一次

宿主 MUST 在应用未运行时什么都不执行；启动或唤醒后，对每个启用任务 SHALL 至多补跑**一次**，MUST NOT 按错过次数全量追赶。触发后 SHALL 把该任务已消费的计划时刻推进到当前时刻。

#### Scenario: 停机多天只补一次

- **WHEN** 每日 09:00 的任务在停机三天后于 12:00 启动
- **THEN** 该任务只跑一次，下一次运行是次日 09:00（任务时区）

### Requirement: 忙时跳过

同一时刻只允许一个任务在跑。到期时已有任务在跑，宿主 SHALL 记一条 `last_run.result = "skipped"`，原因是同任务的 `previous_run_running` 或其它任务的 `another_task_running`，MUST NOT 排队。跳过 MUST NOT 计入连续失败。

#### Scenario: 上一轮未结束时跳过

- **WHEN** 一条任务的上一次运行还在进行中，下一个计划时刻又到了
- **THEN** `last_run.result` 是 `skipped`、`reason` 是 `previous_run_running`，`consecutive_failures` 不变

### Requirement: 连续失败暂停

连续失败达到 3 次 SHALL 自动把 `enabled` 置为 `false` 并写 `paused_reason`（含次数与最后一次原因）；暂停后 MUST NOT 再触发。手动重新启用或成功 `PATCH` SHALL 清零 `consecutive_failures` 与 `paused_reason`。

#### Scenario: 连续失败暂停并留原因

- **WHEN** 一条任务连续三次运行失败
- **THEN** `enabled` 变为 `false`，`paused_reason` 含「连续失败 3 次」与最后一次原因；之后不再触发

#### Scenario: 秋季回拨不重跑

- **WHEN** `America/New_York` 的 `30 1 * * *` 任务跨过 11 月回拨日
- **THEN** 同一个墙钟 01:30 只触发一次，下一次是次日 01:30
