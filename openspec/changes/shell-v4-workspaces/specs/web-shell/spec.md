## MODIFIED Requirements

### Requirement: 会话列表、新建与关闭

壳 SHALL 用 `GET /api/sessions` 渲染左栏，分两段：**各工作区**（按 `order`）与末尾的**「未分组」组**。工作区 SHALL 是壳侧持久实体「一个目录 + 它自己的新建会话默认值」（见「工作区与工作区默认值」）；「未分组」组 SHALL 由会话的 `workspace` 字段不匹配任何工作区 `path` 的会话（含没有该字段的会话）派生，标题恒为「未分组」、恒排最后；它 MUST NOT 有**任何按钮**（没有「＋」、没有「…」菜单），MUST NOT 作为实体出现在 `workspaceState.workspaces[]` / `order[]` 里；点它的组头 SHALL 等价于「取消选中工作区」。两段组内均按 `created_at` 倒序；每项显示 `title` 与状态点（`running` / `idle` / `ended`）。`depth > 0` 的子会话 MUST NOT 出现在左栏（父会话目录属 S1），过滤 SHALL 发生在分组函数内（唯一落点）。页面可见时 SHALL 定期刷新列表（间隔不超过 10 秒），刷新失败 MUST NOT 清空已渲染列表。每组 SHALL 首屏最多显示 5 条并提供「显示更多」入口（每次增加 5 条），该展开状态 MUST NOT 持久化。

工作区组头 SHALL 是「文件夹图标 + 标题」（标题为空时取 `path` 末段），SHALL 可点选并带 `data-selected`；组头 MUST NOT 可折叠或展开（MUST NOT 渲染 chevron，MUST NOT 持有 collapse 状态）。组头右侧 SHALL 在 hover 时出现「＋」（`data-testid="new-session-in-<id>"`）与「…」菜单（改名、改默认值、设为默认工作区、移除）；这些图标按钮 SHALL 复用既有 `IconButton` 并同时提供 `aria-label` 与 `title`，MUST NOT 新造图标按钮组件。

左栏顶部 SHALL 常驻「新会话」按钮（`data-testid="new-session-open"`）：点击 SHALL **零表单**创建会话，落点为**最后一次选中的工作区**；选中态 SHALL 跨刷新保留（`workspaceState.lastSelectedWorkspaceId`，与工作区清单同一份持久化状态）。没有任何自建工作区、或从未选中过任何工作区时，落点 SHALL 是「未分组」组，此时请求体 MUST NOT 携带 `workspace` 键（宿主落到用户目录下的会话目录）。工作区组头的「＋」SHALL 等价于「选中该工作区 + 顶部新会话」，请求体带 `workspace = workspace.path`（见「工作区内新建会话」）。

同一工具条 SHALL 提供「自定义…」（`data-testid="new-session-custom"`）打开既有「新建」面板——面板是唯一能覆盖全部请求体字段的入口（`provider` / `model` / `base_url` / `api_key_env` / `proxy` / `fixture` / `workspace` / `sandbox` / `approval` / `max_steps` / `window` / `reserve` / `append_system_prompt`），其目标工作区初始值 SHALL 是当前选中工作区（无选中时为「未分组」），字段按「工作区默认值 → 全局默认 `Settings`」的顺序预填，覆盖值 MUST NOT 写回工作区默认值。面板在没有任何工作区时 SHALL 内联「先建工作区」区块（含绝对路径与预设），MUST NOT 在未确定目标目录的情况下发出创建请求。空字段 SHALL 视为交给宿主默认。权限预设 SHALL 映射双轴：标准 = `workspace-write` + `ask`、只读 = `read-only` + `ask`、完全访问 = `danger-full-access` + `auto`；`health.capabilities` 未允许的档位 SHALL 禁用并写明原因，MUST NOT 仅靠 400 事后报错；工作区默认值里存了未获允许的档位时，新建 SHALL 回落「标准」，并在工作区组头显示回落角标（`title` 给原因）且面板顶部显示原因。

关闭会话 SHALL 先二次确认，文案写明「日志仍留在磁盘」。关闭走 `DELETE /api/sessions/{id}`，它只写 `session/end` 并保留句柄与日志：成功后壳 SHALL 刷新列表，该会话仍可见但状态为 `ended`（不得假定它会消失），若为当前会话则选中态回到空态。移除工作区 SHALL 只解除归属，MUST NOT 发送任何 `DELETE`、MUST NOT 删除目录、MUST NOT 影响该工作区下的会话（它们 SHALL 回到「未分组」组）。

#### Scenario: 列表按工作区归组

- **WHEN** 存在工作区 A（路径 `p/a`）与工作区 B（路径 `p/b`），以及一个 `workspace` 字段不属于任何工作区的会话
- **THEN** 左栏依次显示 A、B 两个工作区和最后的「未分组」组，组内按 `created_at` 倒序，三个组都显示对应会话的状态点

#### Scenario: 已结束会话仍可见

- **WHEN** 工作区 A 下有一个 `status=ended` 的会话
- **THEN** 它仍显示在 A 组内，状态点为 ended，不是因为「已结束」被隐藏

#### Scenario: 「未分组」组没有任何按钮且点组头即取消选中

- **WHEN** 左栏渲染「未分组」组（鼠标 hover 在组头上）
- **THEN** 组头既没有「＋」也没有「…」菜单，没有任何图标按钮；它始终排在所有工作区之后；点击它的组头后当前选中工作区被清空（顶部「新会话」的落点回到「未分组」）

#### Scenario: 工作区组头不可折叠

- **WHEN** 点击某工作区组头（或再次点击）
- **THEN** 该组的会话列表始终可见，组头不出现 chevron，也不存在折叠/展开状态（再次点击只是保持选中）

#### Scenario: 显示更多

- **WHEN** 某工作区下已有 7 个会话
- **THEN** 首屏只显示最近 5 个，点击「显示更多」后显示 7 个；刷新页面后回到 5 个

#### Scenario: 顶部新会话在未选中工作区时落「未分组」

- **WHEN** 没有任何自建工作区（或点选「未分组」组头取消了选中），用户点击顶部「新会话」
- **THEN** 发出 `POST /api/sessions`，请求体不含 `workspace` 键，创建一个「未分组」组会话，不展开任何表单

#### Scenario: 顶部新会话落到最后一次选中的工作区且刷新后保留

- **WHEN** 用户点选工作区 B 的组头，再点击顶部「新会话」；随后刷新页面并再次点击「新会话」
- **THEN** 两次请求体的 `workspace` 都等于 B 的 `path`，新会话都出现在 B 组内

#### Scenario: 缺省字段交给宿主

- **WHEN** 自定义面板只填 `provider: "mock"` 与 `fixture`，其余留空后创建
- **THEN** 壳发出的请求体不含空字段，`POST /api/sessions` 返回 `201` 后进入该会话

#### Scenario: 能力未允许时预设禁用

- **WHEN** `health.capabilities.allow_danger_full_access` 为 `false`
- **THEN**「完全访问」预设不可选，并显示需要宿主启动 flag 的原因

#### Scenario: 工作区默认预设不可用时回落

- **WHEN** 某工作区默认 `preset` 为「完全访问」，而宿主 capabilities 未双开，用户点击该工作区组头「＋」
- **THEN** 请求体是 `sandbox=workspace-write` + `approval=ask`，该工作区组头出现回落角标且 `title` 说明原因

#### Scenario: 删除需要确认且如实描述

- **WHEN** 点击会话的关闭动作并确认
- **THEN** 发出 `DELETE /api/sessions/{id}`，文案说明日志仍留在磁盘；刷新列表后该会话仍在、状态为 ended，当前选中回到空态

#### Scenario: 移除工作区只解绑

- **WHEN** 移除一个仍有 3 个会话的工作区
- **THEN** 不发出任何 `DELETE` 请求，该目录仍在磁盘，那 3 个会话出现在「未分组」组

## ADDED Requirements

### Requirement: 工作区与工作区默认值

壳 SHALL 维护工作区实体：`Workspace{ id, path, title, defaults, createdAt }`，`defaults` 可含 `preset`（必填，缺省 `standard`）、`profile`、`provider`、`model`、`base_url`、`api_key_env`、`proxy`、`fixture`、`append_system_prompt`、`max_steps`、`window`、`reserve`；全局状态为 `WorkspaceState{ version: 1, workspaces[], order[], lastSelectedWorkspaceId? }`。本文的「工作区」SHALL 指壳侧实体；「工作区」MUST NOT 与会话的 `workspace` 字段混用——后者是宿主返回的目录字符串，归属判定 SHALL 是「规范化后的字符串相等」。工作区 MUST NOT 有「用户级」形态或 `userLevelSessionIds` 之类的会话认领集合——会话的 `workspace` 字段不匹配任何工作区 `path` 的会话一律归派生的「未分组」组。`path` SHALL 是**绝对路径**（以 `/` 开头），并规范化（去首尾空白、去尾斜杠）；非绝对路径 SHALL 被拒绝并在面板上提示；MUST NOT 在前端做 `realpath` 归一。工作区 SHALL 持久化在 `shell:workspaces:1`，读写只出现在 `runtime/prefs.ts`；`core` MUST NOT 触碰 DOM 或 `localStorage`，`stores` MUST NOT 直接读写 `localStorage`。工作区状态 MUST NOT 进入会话日志、MUST NOT 产生任何 durable 事件（不变量 A 不受影响）。

新建会话的字段解析 SHALL 是两级 + 宿主兜底：**工作区 `defaults` → 全局默认 `Settings`（`profiles[]` 与 `defaults`，持久化键 `shell:settings:1`）→ 宿主默认**，逐键取第一个有值者；MUST NOT 把「工作区里没写」当作「清空」，工作区删键 SHALL 回落到全局默认。全局默认 SHALL 只是配置层，MUST NOT 在侧栏占工作区位置、MUST NOT 被当作可选中工作区或拥有「＋」。

选中态 SHALL 持久化：`lastSelectedWorkspaceId` 与工作区清单存在同一份 `WorkspaceState` 里，任一时刻的选中变化（点选组头、点工作区组头「＋」、菜单「设为默认工作区」）SHALL 写回该字段；取消选中（点「未分组」组头）SHALL 删除该键。刷新后 SHALL 回到 `lastSelectedWorkspaceId`；没有该键、或它指向已不存在的工作区时，刷新后 SHALL 是没有选中工作区（顶部「新会话」落「未分组」）。

`id` 由 `stores` 生成（`crypto.randomUUID()`）并在调用 `core` 时作为入参注入（`core` 不取时钟、不取随机数）。`upsertWorkspace` 的合并语义 SHALL 是**按键合并**：入参中出现的键覆盖，未出现的键保留原值（建工作区表单只带 `path/title/preset/profile`，MUST NOT 清空已有的 `max_steps` 等字段）。

工作区默认值 SHALL 只在**新建会话**时读取，MUST NOT 影响已存在或运行中的会话（换模型 = 新会话）。`order` 的损坏项 SHALL 在读取时修复（丢弃不存在的 id、把缺失的工作区追加到尾部）；`lastSelectedWorkspaceId` 指向不存在的工作区时 SHALL 丢弃该键。持久化内容非法（坏 JSON、错版本、越界预设、缺字段）时，壳 SHALL 回落为空工作区集合并照常启动，MUST NOT 抛错或阻塞渲染；写入失败 MUST NOT 影响交互。

#### Scenario: 同路径复用且不清空未出现的键

- **WHEN** 已存在路径 `/w/a` 的工作区（`max_steps=8`），用户再次以路径 `/w/a/` 新建工作区并只填标题
- **THEN** 不新增第二条记录，`id`、`createdAt` 与 `max_steps=8` 全部保留，标题被更新

#### Scenario: 相对路径被拒绝

- **WHEN** 在新建工作区面板里填 `./work`
- **THEN** 提交被拒绝并提示「必须是绝对路径」，不发出任何创建请求

#### Scenario: 刷新后工作区与选中态一致

- **WHEN** 建好两个工作区，点选 B 的组头（或对 B 选「设为默认工作区」）后刷新页面
- **THEN** 工作区、组顺序、`lastSelectedWorkspaceId` 与刷新前一致，且顶部「新会话」落到 B

#### Scenario: 坏存储不阻塞启动

- **WHEN** `localStorage["shell:workspaces:1"]` 是非法 JSON、`version` 不为 1、或某工作区 `preset` 越界
- **THEN** 页面正常渲染出会话列表，非法条目被丢弃（整体非法则为空工作区集合），没有未捕获异常

#### Scenario: 全局默认不占工作区位

- **WHEN** `WorkspaceState` 为空但 `Settings` 里有 `profiles` 与 `defaults`
- **THEN** 左栏只有「未分组」组，没有「用户级」组或任何以 `Settings` 命名的工作区

#### Scenario: 默认值不回溯

- **WHEN** 把一个工作区的默认模型从 M1 改成 M2，然后打开该工作区下一个已存在的会话
- **THEN** 不发出任何创建请求，该会话的模型组合不变，只有之后新建的会话使用 M2

#### Scenario: 工作区覆盖全局默认、缺键回落全局默认

- **WHEN** 全局默认 `Settings` 里 provider=mock、max_steps=8，工作区只写了 preset=只读
- **THEN** 该工作区新建会话的请求体是 `read-only`/`ask` + `provider:"mock"` + `max_steps:8`；把工作区里的 preset 删掉后又回到全局默认的预设

### Requirement: 工作区内新建会话

顶部「新会话」与工作区组头「＋」SHALL 直接创建会话：请求体 = 目标工作区 `defaults` 覆盖全局默认后展开的字段（`preset` 展开为 `sandbox` + `approval` 两轴）；目标为工作区时 MUST 带 `workspace = workspace.path`，目标为「未分组」（无选中工作区）时 MUST NOT 出现 `workspace` 键；空值字段 MUST NOT 出现在请求体里。创建成功后壳 SHALL 进入该会话的空态并把焦点交给 composer，MUST NOT 再展开表单。

新建失败时 SHALL 复用既有错误呈现；当错误码为 `INVALID_ARGUMENT`（例如远程形态下宿主固定工作区、请求体换路径被拒）时，SHALL 显示该错误的人话文案并把该工作区（「未分组」按 `"ungrouped"` 键）在本次会话内标记为不可用（仅内存，不写盘、不自动重试）。

#### Scenario: 零输入新建

- **WHEN** 工作区 B 默认 `preset=标准`、`provider=mock`、`fixture=a.json`，用户点击 B 组头的「＋」
- **THEN** 发出的请求体恰为 `{sandbox:"workspace-write", approval:"ask", provider:"mock", fixture:"a.json", workspace:<B.path>}`，没有弹出任何表单，进入新会话空态且 composer 获得焦点

#### Scenario: 「未分组」新建不传 workspace

- **WHEN** 没有选中任何工作区，用户点击顶部「新会话」
- **THEN** 请求体不含 `workspace` 键、字段来自全局默认 `Settings`；创建成功后该会话出现在「未分组」组

#### Scenario: 无工作区先建工作区

- **WHEN** 工作区集合为空，用户点击「自定义…」
- **THEN** 面板内联「先建工作区」区块，未填绝对路径前不能提交，也不会发出 `POST /api/sessions`

#### Scenario: 路径被宿主拒绝

- **WHEN** 宿主要以 `--workspace` 固定工作区，工作区路径与之不同导致创建返回 `400 INVALID_ARGUMENT`
- **THEN** 左栏该工作区显示不可用原因，其「＋」禁用，且壳不自动重试（网络里只有一次 `POST`）
