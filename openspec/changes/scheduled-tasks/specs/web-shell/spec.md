## ADDED Requirements

### Requirement: 定时任务入口与能力门控

壳 SHALL 只在 `GET /api/health` 的 `capabilities.schedules` 是正整数时渲染定时任务入口（左栏图标 `schedules-open`）；键缺失、为 0 或非整数时 MUST NOT 渲染该入口，也 MUST NOT 请求 `/api/schedules`。点击入口 SHALL 打开居中浮窗 `schedules-dialog`，面板挂载时发起一次 `GET /api/schedules`。宿主对该请求返回错误时 SHALL 在面板顶部显示 `schedules-error` 并保留已渲染的列表，MUST NOT 清空或崩溃。

#### Scenario: 旧宿主不显示入口

- **WHEN** `/health.capabilities` 里没有 `schedules` 键
- **THEN** `schedules-open` 不存在，壳不发 `/api/schedules`

#### Scenario: 支持时打开面板并只拉一次

- **WHEN** `capabilities.schedules` 为 `20`，用户点击 `schedules-open`
- **THEN** `schedules-dialog` 出现，`GET /api/schedules` 恰被调用一次

### Requirement: 定时任务列表与启停

面板 SHALL 以列表呈现每条任务：名称、表达式摘要、下次运行时间、最近一次运行结果、启用开关、编辑与删除动作。下次运行时间 SHALL 用浏览器本地时区渲染宿主的 UTC ISO；最近结果 SHALL 区分成功、失败、跳过并显示原因（`previous_run_running` 显示「上一次运行尚未结束」，`another_task_running` 显示「另一个任务正在运行」）。`paused_reason` 非空时 SHALL 显示自动暂停原因。切换启用开关 SHALL 只发一次 `PATCH /api/schedules/{id}`（体为 `{"enabled": boolean}`）并只替换这一行，MUST NOT 重拉整表。删除 SHALL 走 `DELETE /api/schedules/{id}` 并从列表移除该行。列表为空时 SHALL 显示空态 `schedules-empty`，不是错误。

#### Scenario: 启停只发一次 PATCH

- **WHEN** 用户点掉一条启用中的任务
- **THEN** 恰好一次 `PATCH /api/schedules/{id}`，体是 `{"enabled": false}`；该行开关变为未选中；`GET /api/schedules` 次数不变

#### Scenario: 跳过与暂停可读

- **WHEN** 一条任务的 `last_run.result` 是 `skipped`、`reason` 是 `previous_run_running`，且 `paused_reason` 非空
- **THEN** 该行显示「跳过：上一次运行尚未结束」与自动暂停原因

### Requirement: 定时任务表单与无人值守警示

新建与编辑 SHALL 用同一个表单：名称、任务内容、类型（cron / 固定间隔）、表达式、时区、工作目录、provider（含「跟随宿主默认」）与三项权限复选。必填缺失时 SHALL 显示 `schedule-form-error` 且 MUST NOT 发出 `POST` / `PATCH`。时区缺省 SHALL 取浏览器时区。任一项权限打开时 SHALL 显示对应的明确警示（完全访问、自动批准、联网各一句，`schedule-warning`）。保存成功 SHALL 关闭表单并把返回的条目并入列表，MUST NOT 重拉整表。

面板 SHALL 常驻一句说明：「应用运行时执行；睡眠或关掉应用期间错过的时刻，唤醒后只补一次。」

#### Scenario: 新建走 POST 且权限默认全关

- **WHEN** 填好名称、内容与工作目录后保存
- **THEN** 发出一次 `POST /api/schedules`，体里 `permissions` 三项都是 `false`；成功后新行出现且表单关闭

#### Scenario: 必填缺失不发请求

- **WHEN** 名称为空时点保存
- **THEN** `schedule-form-error` 显示「名称不能为空」，MUST NOT 发出 `POST`

#### Scenario: 打开危险权限有警示

- **WHEN** 勾选「完全访问」与「自动批准」
- **THEN** 出现两条 `schedule-warning`，分别含「完全访问」与「自动批准」

#### Scenario: 说明文案常驻

- **WHEN** 打开定时任务面板
- **THEN** `schedules-notice` 含「应用运行时执行」与「睡眠」两个词
