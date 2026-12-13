## MODIFIED Requirements

### Requirement: 会话列表、新建与关闭

壳 SHALL 用 `GET /api/sessions` 渲染左栏，分两段：**各分组**（按 `order`）与末尾的**「默认」组**。分组 SHALL 是「一个工作区目录 + 它自己的默认值」（见「分组与分组默认值」）；「默认」组 SHALL 由 `workspace` 不匹配任何分组 `path` 的会话（含没有 `workspace` 的会话）派生，标题恒为「默认」、恒排最后；它 MUST NOT 有分组菜单（改名/默认值/移除），但 SHALL 有新建会话的「＋」（`data-testid="default-new-session"`），且该「＋」SHALL **常显**、MUST NOT 依赖 hover；「默认」组 MUST NOT 作为实体出现在 `groupState.groups[]` / `order[]` 里。两段组内均按 `created_at` 倒序；每项显示 `title` 与状态点（`running` / `idle` / `ended`）。`depth > 0` 的子会话 MUST NOT 出现在左栏（父会话目录属 S1），过滤 SHALL 发生在分组函数内（唯一落点）。页面可见时 SHALL 定期刷新列表（间隔不超过 10 秒），刷新失败 MUST NOT 清空已渲染列表。每组 SHALL 首屏最多显示 5 条并提供「显示更多」入口（每次增加 5 条），该展开状态 MUST NOT 持久化。

左栏顶部 SHALL 常驻「新建会话」按钮（`data-testid="new-session-open"`）：点击 SHALL **零表单**创建会话，落点为**当前选中分组**；没有选中分组时落「默认」组，此时请求体 MUST NOT 携带 `workspace` 键（宿主落到用户目录下的会话目录）。分组组头 SHALL 可点选并带 `data-selected`；点选「默认」组头等价于「没有选中分组」。分组组头的「＋」（`data-testid="group-new-session-<id>"`）SHALL 零表单在该分组创建会话，请求体带 `workspace = group.path`（见「分组内新建会话」）。「默认」组的「＋」（`data-testid="default-new-session"`）SHALL 常显（与分组组头的 hover 出「＋」不同），点击 SHALL 零表单创建会话且请求体 MUST NOT 携带 `workspace` 键。

同一工具条 SHALL 提供「自定义…」（`data-testid="new-session-custom"`）打开既有「新建」面板——面板是唯一能覆盖全部请求体字段的入口（`provider` / `model` / `base_url` / `api_key_env` / `proxy` / `fixture` / `workspace` / `sandbox` / `approval` / `max_steps` / `window` / `reserve` / `append_system_prompt`），其目标分组初始值 SHALL 是当前选中分组（无选中时为「默认」），字段按「分组默认值 → 全局默认 `Settings`」的顺序预填，覆盖值 MUST NOT 写回分组默认值。面板在没有任何分组时 SHALL 内联「先建分组」区块（含绝对路径与预设），MUST NOT 在未确定工作区的情况下发出创建请求。空字段 SHALL 视为交给宿主默认。权限预设 SHALL 映射双轴：标准 = `workspace-write` + `ask`、只读 = `read-only` + `ask`、完全访问 = `danger-full-access` + `auto`；`health.capabilities` 未允许的档位 SHALL 禁用并写明原因，MUST NOT 仅靠 400 事后报错；分组默认值里存了未获允许的档位时，新建 SHALL 回落「标准」，并在分组组头显示回落角标（`title` 给原因）且面板顶部显示原因。

关闭会话 SHALL 先二次确认，文案写明「日志仍留在磁盘」。关闭走 `DELETE /api/sessions/{id}`，它只写 `session/end` 并保留句柄与日志：成功后壳 SHALL 刷新列表，该会话仍可见但状态为 `ended`（不得假定它会消失），若为当前会话则选中态回到空态。移除分组 SHALL 只解除归属，MUST NOT 发送任何 `DELETE`、MUST NOT 删除工作区目录、MUST NOT 影响该分组下的会话（它们 SHALL 回到「默认」组）。

#### Scenario: 列表按分组分组

- **WHEN** 存在分组 A（路径 `p/a`）与分组 B（路径 `p/b`），以及一个 `workspace` 不属于任何分组的会话
- **THEN** 左栏依次显示 A、B 两个分组和最后的「默认」组，组内按 `created_at` 倒序，三个组都显示对应会话的状态点

#### Scenario: 已结束会话仍可见

- **WHEN** 分组 A 下有一个 `status=ended` 的会话
- **THEN** 它仍显示在 A 组内，状态点为 ended，不是因为「已结束」被隐藏

#### Scenario: 「默认」组的「＋」常显且无菜单

- **WHEN** 左栏渲染「默认」组（鼠标不在该组头上）
- **THEN** 组头的「＋」已经可见、可点击，点击后请求体不含 `workspace` 键；该组头没有分组菜单，且它始终排在所有分组之后

#### Scenario: 显示更多

- **WHEN** 某分组下已有 7 个会话
- **THEN** 首屏只显示最近 5 个，点击「显示更多」后显示 7 个；刷新页面后回到 5 个

#### Scenario: 顶栏新建在未选中分组时落「默认」

- **WHEN** 当前没有选中任何分组（或点选的是「默认」组头），用户点击顶栏「新建会话」
- **THEN** 发出 `POST /api/sessions`，请求体不含 `workspace` 键，创建一个「默认」组会话，不展开任何表单

#### Scenario: 顶栏新建落到选中分组

- **WHEN** 用户点选分组 B 的组头，再点击顶栏「新建会话」
- **THEN** 请求体的 `workspace` 等于 B 的 `path`，新会话出现在 B 组内

#### Scenario: 缺省字段交给宿主

- **WHEN** 自定义面板只填 `provider: "mock"` 与 `fixture`，其余留空后创建
- **THEN** 壳发出的请求体不含空字段，`POST /api/sessions` 返回 `201` 后进入该会话

#### Scenario: 能力未允许时预设禁用

- **WHEN** `health.capabilities.allow_danger_full_access` 为 `false`
- **THEN**「完全访问」预设不可选，并显示需要宿主启动 flag 的原因

#### Scenario: 分组默认预设不可用时回落

- **WHEN** 某分组默认 `preset` 为「完全访问」，而宿主 capabilities 未双开，用户点击该分组组头「＋」
- **THEN** 请求体是 `sandbox=workspace-write` + `approval=ask`，该分组组头出现回落角标且 `title` 说明原因

#### Scenario: 删除需要确认且如实描述

- **WHEN** 点击会话的关闭动作并确认
- **THEN** 发出 `DELETE /api/sessions/{id}`，文案说明日志仍留在磁盘；刷新列表后该会话仍在、状态为 ended，当前选中回到空态

#### Scenario: 移除分组只解绑

- **WHEN** 移除一个仍有 3 个会话的分组
- **THEN** 不发出任何 `DELETE` 请求，工作区目录仍在磁盘，那 3 个会话出现在「默认」组

## ADDED Requirements

### Requirement: 分组与分组默认值

壳 SHALL 维护分组实体：`Group{ id, path, title, defaults, createdAt }`，`defaults` 可含 `preset`（必填，缺省 `standard`）、`profile`、`provider`、`model`、`base_url`、`api_key_env`、`proxy`、`fixture`、`append_system_prompt`、`max_steps`、`window`、`reserve`；全局状态为 `GroupState{ version: 1, groups[], order[], defaultGroupId? }`。分组 MUST NOT 有「用户级」形态或 `userLevelSessionIds` 之类的会话认领集合——`workspace` 不匹配任何分组 `path` 的会话一律归派生的「默认」组。`path` SHALL 是**绝对路径**（以 `/` 开头），并规范化（去首尾空白、去尾斜杠）；非绝对路径 SHALL 被拒绝并在面板上提示；MUST NOT 在前端做 `realpath` 归一。分组 SHALL 持久化在 `shell:groups:1`，读写只出现在 `runtime/prefs.ts`；`core` MUST NOT 触碰 DOM 或 `localStorage`，`stores` MUST NOT 直接读写 `localStorage`。分组状态 MUST NOT 进入会话日志、MUST NOT 产生任何 durable 事件（不变量 A 不受影响）。

新建会话的字段解析 SHALL 是两级 + 宿主兜底：**分组 `defaults` → 全局默认 `Settings`（`profiles[]` 与 `defaults`，持久化键 `shell:settings:1`）→ 宿主默认**，逐键取第一个有值者；MUST NOT 把「分组里没写」当作「清空」，分组删键 SHALL 回落到全局默认。全局默认 SHALL 只是配置层，MUST NOT 在侧栏占分组位置、MUST NOT 被当作可选中分组或拥有「＋」。当前选中分组 SHALL 只存在于内存，刷新后 SHALL 回到 `defaultGroupId`；未设置 `defaultGroupId` 时刷新后 SHALL 是没有选中分组（顶栏落「默认」）。

`id` 由 `stores` 生成（`crypto.randomUUID()`）并在调用 `core` 时作为入参注入（`core` 不取时钟、不取随机数）。`upsertGroup` 的合并语义 SHALL 是**按键合并**：入参中出现的键覆盖，未出现的键保留原值（建分组表单只带 `path/title/preset/profile`，MUST NOT 清空已有的 `max_steps` 等字段）。

分组默认值 SHALL 只在**新建会话**时读取，MUST NOT 影响已存在或运行中的会话（换模型 = 新会话）。`order` 的损坏项 SHALL 在读取时修复（丢弃不存在的 id、把缺失的分组追加到尾部）；`defaultGroupId` 指向不存在的分组时 SHALL 丢弃该键。持久化内容非法（坏 JSON、错版本、越界预设、缺字段）时，壳 SHALL 回落为空分组集合并照常启动，MUST NOT 抛错或阻塞渲染；写入失败 MUST NOT 影响交互。

#### Scenario: 同路径复用且不清空未出现的键

- **WHEN** 已存在路径 `/w/a` 的分组（`max_steps=8`），用户再次以路径 `/w/a/` 新建分组并只填标题
- **THEN** 不新增第二条记录，`id`、`createdAt` 与 `max_steps=8` 全部保留，标题被更新

#### Scenario: 相对路径被拒绝

- **WHEN** 在建分组面板里填 `./work`
- **THEN** 提交被拒绝并提示「必须是绝对路径」，不发出任何创建请求

#### Scenario: 刷新后一致

- **WHEN** 建好两个分组并把 B 设为默认分组后刷新页面
- **THEN** 分组、组顺序、默认分组与刷新前一致，且顶栏「新建会话」落到 B（初始选中 = 默认分组）

#### Scenario: 坏存储不阻塞启动

- **WHEN** `localStorage["shell:groups:1"]` 是非法 JSON、`version` 不为 1、或某分组 `preset` 越界
- **THEN** 页面正常渲染出会话列表，非法条目被丢弃（整体非法则为空分组集合），没有未捕获异常

#### Scenario: 全局默认不占分组位

- **WHEN** `GroupState` 为空但 `Settings` 里有 `profiles` 与 `defaults`
- **THEN** 左栏只有「默认」组，没有「用户级」组或任何以 `Settings` 命名的组

#### Scenario: 默认值不回溯

- **WHEN** 把一个分组的默认模型从 M1 改成 M2，然后打开该分组下一个已存在的会话
- **THEN** 不发出任何创建请求，该会话的模型组合不变，只有之后新建的会话使用 M2

#### Scenario: 分组覆盖全局默认、缺键回落全局默认

- **WHEN** 全局默认 `Settings` 里 provider=mock、max_steps=8，分组只写了 preset=只读
- **THEN** 该分组新建会话的请求体是 `read-only`/`ask` + `provider:"mock"` + `max_steps:8`；把分组里的 preset 删掉后又回到全局默认的预设

### Requirement: 分组内新建会话

顶栏「新建会话」与分组组头「＋」SHALL 直接创建会话：请求体 = 目标分组 `defaults` 覆盖全局默认后展开的字段（`preset` 展开为 `sandbox` + `approval` 两轴）；目标为分组时 MUST 带 `workspace = group.path`，目标为「默认」组（无选中分组）时 MUST NOT 出现 `workspace` 键；空值字段 MUST NOT 出现在请求体里。创建成功后壳 SHALL 进入该会话的空态并把焦点交给 composer，MUST NOT 再展开表单。

新建失败时 SHALL 复用既有错误呈现；当错误码为 `INVALID_ARGUMENT`（例如远程形态下宿主固定工作区、请求体换路径被拒）时，SHALL 显示该错误的人话文案并把该分组（「默认」组按 `"default"` 键）在本次会话内标记为不可用（仅内存，不写盘、不自动重试）。

#### Scenario: 零输入新建

- **WHEN** 分组 B 默认 `preset=标准`、`provider=mock`、`fixture=a.json`，用户点击 B 组头的「＋」
- **THEN** 发出的请求体恰为 `{sandbox:"workspace-write", approval:"ask", provider:"mock", fixture:"a.json", workspace:<B.path>}`，没有弹出任何表单，进入新会话空态且 composer 获得焦点

#### Scenario: 「默认」组新建不传 workspace

- **WHEN** 没有选中任何分组，用户点击顶栏「新建会话」
- **THEN** 请求体不含 `workspace` 键、字段来自全局默认 `Settings`；创建成功后该会话出现在「默认」组

#### Scenario: 无分组先建分组

- **WHEN** 分组集合为空，用户点击「自定义…」
- **THEN** 面板内联「先建分组」区块，未填绝对路径前不能提交，也不会发出 `POST /api/sessions`

#### Scenario: 路径被宿主拒绝

- **WHEN** 宿主要以 `--workspace` 固定工作区，分组路径与之不同导致创建返回 `400 INVALID_ARGUMENT`
- **THEN** 左栏该分组显示不可用原因，其「＋」禁用，且壳不自动重试（网络里只有一次 `POST`）
