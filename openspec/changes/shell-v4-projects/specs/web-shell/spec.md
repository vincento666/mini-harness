## MODIFIED Requirements

### Requirement: 会话列表、新建与关闭

壳 SHALL 用 `GET /api/sessions` 渲染左栏：分**三段**——顶部「用户级」组（常驻，标题写明用户目录；组内会话来自 `userLevelSessionIds`）、中间各项目组（按 `order`，组头显示项目标题）、末尾「未分组」组。项目组与「未分组」组内按 `created_at` 倒序；「未分组」组 MUST NOT 提供新建入口，用户级组 SHALL 提供。每组 SHALL 首屏最多显示 5 条并提供「显示更多」入口（每次增加 5 条），该展开状态 MUST NOT 持久化。每项显示 `title` 与状态点（`running` / `idle` / `ended`）。`depth > 0` 的子会话 MUST NOT 出现在左栏（父会话目录属 S1），过滤 SHALL 发生在分组函数内（唯一落点）。页面可见时 SHALL 定期刷新列表（间隔不超过 10 秒），刷新失败 MUST NOT 清空已渲染列表。

新建会话 SHALL 以项目为落点：项目组头的「＋」SHALL **零表单**创建会话，请求体由该项目默认值展开而来（见「项目内新建会话」），MUST NOT 要求用户逐字段填写。主按钮「新建任务」（`data-testid="new-session-open"`）SHALL 始终打开「新建」面板——面板是唯一能覆盖全部请求体字段的入口（`provider` / `model` / `base_url` / `api_key_env` / `proxy` / `fixture` / `workspace` / `sandbox` / `approval` / `max_steps` / `window` / `reserve` / `append_system_prompt`），其默认值按「项目默认值 → 无项目时回落到 `Settings`」的顺序预填，覆盖值 MUST NOT 写回项目默认值。面板在没有任何项目时 SHALL 内联「先建项目」区块（含路径与预设），MUST NOT 在未确定工作区的情况下发出创建请求。空字段 SHALL 视为交给宿主默认。权限预设 SHALL 映射双轴：标准 = `workspace-write` + `ask`、只读 = `read-only` + `ask`、完全访问 = `danger-full-access` + `auto`；`health.capabilities` 未允许的档位 SHALL 禁用并写明原因，MUST NOT 仅靠 400 事后报错；项目默认值里存了未获允许的档位时，新建 SHALL 回落「标准」，并在项目组头显示回落角标（`title` 给原因）且面板顶部显示原因。

关闭会话 SHALL 先二次确认，文案写明「日志仍留在磁盘」。关闭走 `DELETE /api/sessions/{id}`，它只写 `session/end` 并保留句柄与日志：成功后壳 SHALL 刷新列表，该会话仍可见但状态为 `ended`（不得假定它会消失），若为当前会话则选中态回到空态。移除项目 SHALL 只解除归属，MUST NOT 发送任何 `DELETE`、MUST NOT 删除工作区目录、MUST NOT 影响该项目下的会话（它们 SHALL 回到「未分组」）。

#### Scenario: 列表按项目分组

- **WHEN** 存在项目 A（路径 `p/a`）与项目 B（路径 `p/b`），以及一个 `workspace` 不属于任何项目的会话
- **THEN** 左栏依次显示 A、B 两个组和最后的「未分组」组，组内按 `created_at` 倒序，三组都显示对应会话的状态点

#### Scenario: 已结束会话仍可见

- **WHEN** 项目 A 下有一个 `status=ended` 的会话
- **THEN** 它仍显示在 A 组内，状态点为 ended，不是因为「已结束」被隐藏

#### Scenario: 未分组组没有新建入口

- **WHEN** 左栏渲染「未分组」组
- **THEN** 该组头没有「＋」按钮，也没有项目菜单

#### Scenario: 显示更多

- **WHEN** 某项目下已有 7 个会话
- **THEN** 首屏只显示最近 5 个，点击「显示更多」后显示 7 个；刷新页面后回到 5 个

#### Scenario: 缺省字段交给宿主

- **WHEN** 面板只填 `provider: "mock"` 与 `fixture`，其余留空后创建
- **THEN** 壳发出的请求体不含空字段，`POST /api/sessions` 返回 `201` 后进入该会话

#### Scenario: 能力未允许时预设禁用

- **WHEN** `health.capabilities.allow_danger_full_access` 为 `false`
- **THEN**「完全访问」预设不可选，并显示需要宿主启动 flag 的原因

#### Scenario: 项目默认预设不可用时回落

- **WHEN** 某项目默认 `preset` 为「完全访问」，而宿主 capabilities 未双开，用户点击该项目组头「＋」
- **THEN** 请求体是 `sandbox=workspace-write` + `approval=ask`，该项目组头出现回落角标且 `title` 说明原因

#### Scenario: 删除需要确认且如实描述

- **WHEN** 点击会话的关闭动作并确认
- **THEN** 发出 `DELETE /api/sessions/{id}`，文案说明日志仍留在磁盘；刷新列表后该会话仍在、状态为 ended，当前选中回到空态

#### Scenario: 移除项目只解绑

- **WHEN** 移除一个仍有 3 个会话的项目
- **THEN** 不发出任何 `DELETE` 请求，工作区目录仍在磁盘，那 3 个会话出现在「未分组」组

## ADDED Requirements

### Requirement: 项目与项目默认值

壳 SHALL 维护项目实体：`Project{ id, path, title, defaults, createdAt }`，`defaults` 可含 `preset`（必填，缺省 `standard`）、`profile`、`provider`、`model`、`base_url`、`api_key_env`、`proxy`、`fixture`、`append_system_prompt`、`max_steps`、`window`、`reserve`；全局状态为 `ProjectState{ version: 1, projects[], order[], defaultProjectId?, userLevelSessionIds[] }`。`path` SHALL 是**绝对路径**（以 `/` 开头），并规范化（去首尾空白、去尾斜杠）；非绝对路径 SHALL 被拒绝并在面板上提示；MUST NOT 在前端做 `realpath` 归一。项目 SHALL 持久化在 `shell:projects:1`，读写只出现在 `runtime/prefs.ts`；`core` MUST NOT 触碰 DOM 或 `localStorage`，`stores` MUST NOT 直接读写 `localStorage`。项目状态 MUST NOT 进入会话日志、MUST NOT 产生任何 durable 事件（不变量 A 不受影响）。

新建会话的字段解析 SHALL 是两级 + 宿主兜底：**项目 `defaults` → 用户级 `Settings`（`profiles[]` 与 `defaults`）→ 宿主默认**，逐键取第一个有值者；MUST NOT 把「项目里没写」当作「清空」。用户级 SHALL 是内置分组而非 `Project`：它的新建请求 MUST NOT 携带 `workspace`（由宿主落到用户目录下的会话目录），返回的 `session_id` SHALL 记入 `userLevelSessionIds`，刷新后按该集合归组。

`id` 由 `stores` 生成（`crypto.randomUUID()`）并在调用 `core` 时作为入参注入（`core` 不取时钟、不取随机数）。`upsertProject` 的合并语义 SHALL 是**按键合并**：入参中出现的键覆盖，未出现的键保留原值（建项目表单只带 `path/title/preset/profile`，MUST NOT 清空已有的 `max_steps` 等字段）。

项目默认值 SHALL 只在**新建会话**时读取，MUST NOT 影响已存在或运行中的会话（换模型 = 新会话）。`order` 的损坏项 SHALL 在读取时修复（丢弃不存在的 id、把缺失的项目追加到尾部）。持久化内容非法（坏 JSON、错版本、越界预设、缺字段）时，壳 SHALL 回落为空项目集合并照常启动，MUST NOT 抛错或阻塞渲染；写入失败 MUST NOT 影响交互。

#### Scenario: 同路径复用且不清空未出现的键

- **WHEN** 已存在路径 `/w/a` 的项目（`max_steps=8`），用户再次以路径 `/w/a/` 新建项目并只填标题
- **THEN** 不新增第二条记录，`id`、`createdAt` 与 `max_steps=8` 全部保留，标题被更新

#### Scenario: 相对路径被拒绝

- **WHEN** 在建项目面板里填 `./work`
- **THEN** 提交被拒绝并提示「必须是绝对路径」，不发出任何创建请求

#### Scenario: 刷新后一致

- **WHEN** 建好两个项目并把 B 设为默认项目后刷新页面
- **THEN** 分组、组顺序与默认项目与刷新前一致（重建 store 后重新读取持久化内容）

#### Scenario: 坏存储不阻塞启动

- **WHEN** `localStorage["shell:projects:1"]` 是非法 JSON、`version` 不为 1、或某项目 `preset` 越界
- **THEN** 页面正常渲染出会话列表，非法条目被丢弃（整体非法则为空项目集），没有未捕获异常

#### Scenario: 默认值不回溯

- **WHEN** 把一个项目的默认模型从 M1 改成 M2，然后打开该项目下一个已存在的会话
- **THEN** 不发出任何创建请求，该会话的模型组合不变，只有之后新建的会话使用 M2

#### Scenario: 项目覆盖用户级、缺键回落用户级

- **WHEN** 用户级 `Settings` 里 provider=mock、max_steps=8，项目只写了 preset=只读
- **THEN** 该项目新建会话的请求体是 `read-only`/`ask` + `provider:"mock"` + `max_steps:8`；把项目里的 preset 删掉后又回到用户级的预设

#### Scenario: 用户级新建不传 workspace

- **WHEN** 点击「用户级」组头的「＋」
- **THEN** 请求体不含 `workspace` 键，字段来自用户级 `Settings`；创建成功后该 `session_id` 写进 `userLevelSessionIds`，刷新后仍显示在用户级组

### Requirement: 项目内新建会话

项目组头的「＋」SHALL 直接创建会话：请求体 = 该项目 `defaults` 展开的字段（`preset` 展开为 `sandbox` + `approval` 两轴）+ `workspace = project.path`，其中空值字段 MUST NOT 出现在请求体里。创建成功后壳 SHALL 进入该会话的空态并把焦点交给 composer，MUST NOT 再展开表单。

新建失败时 SHALL 复用既有错误呈现；当错误码为 `INVALID_ARGUMENT`（例如远程形态下宿主固定工作区、请求体换路径被拒）时，SHALL 显示该错误的人话文案并把该项目在本次会话内标记为不可用（仅内存，不写盘、不自动重试）。

#### Scenario: 零输入新建

- **WHEN** 某项目默认 `preset=标准`、`provider=mock`、`fixture=a.json`，用户点击该组头的「＋」
- **THEN** 发出的请求体恰为 `{sandbox:"workspace-write", approval:"ask", provider:"mock", fixture:"a.json", workspace:<project.path>}`，没有弹出任何表单，进入新会话空态且 composer 获得焦点

#### Scenario: 主按钮落到默认项目

- **WHEN** 默认项目为 B，用户点击「新建任务」并在面板里直接提交（任务留空）
- **THEN** 新会话属于项目 B，请求体字段来自 B 的默认值

#### Scenario: 无项目先建项目

- **WHEN** 项目集合为空，用户点击「新建任务」
- **THEN** 面板内联「先建项目」区块，未填绝对路径前不能提交，也不会发出 `POST /api/sessions`

#### Scenario: 路径被宿主拒绝

- **WHEN** 宿主要以 `--workspace` 固定工作区，项目路径与之不同导致创建返回 `400 INVALID_ARGUMENT`
- **THEN** 左栏该项目显示不可用原因，其「＋」禁用，且壳不自动重试（网络里只有一次 `POST`）
