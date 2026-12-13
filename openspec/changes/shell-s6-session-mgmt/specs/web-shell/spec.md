## MODIFIED Requirements

### Requirement: 会话列表、新建与关闭

壳 SHALL 用 `GET /api/sessions` 渲染左栏，分两段：**各工作区**（按 `order`）与末尾的**「未分组」组**。工作区 SHALL 是壳侧持久实体「一个目录 + 它自己的新建会话默认值」（见「工作区与工作区默认值」）；「未分组」组 SHALL 由会话的 `workspace` 字段不匹配任何工作区 `path` 的会话（含没有该字段的会话）派生，标题恒为「未分组」、恒排最后；它 MUST NOT 有**任何按钮**（没有「＋」、没有「…」菜单），MUST NOT 作为实体出现在 `workspaceState.workspaces[]` / `order[]` 里；点它的组头 SHALL 等价于「取消选中工作区」。两段组内均按 `created_at` 倒序；每项 SHALL 显示 `title` 与状态点，状态点与状态文案按「待决交互 ＞ 运行中 ＞ 空闲/已结束」分类：当前会话 SHALL 由 durable 投影里的未闭合 `approval/request` 与 `question/asked` 判出「等待审批」/「等待回答」（琥珀，传与画布同一 `decidedApprovals` 乐观集合），否则 `status === "running"` 为「运行中」（蓝），`idle` / `ended` 为灰；`status === "ended"` SHALL 优先于任何待决相位。**非当前会话没有 durable 投影，SHALL 只按宿主 `status` 分类，MUST NOT 伪造或推断其它会话的待决状态。** 状态文案 SHALL 进入行的 `title` 与读屏可访问名，状态点在两种状态间切换时 MUST NOT 改变行布局高度。`depth > 0` 的子会话 MUST NOT 出现在左栏（父会话目录属 S1），过滤 SHALL 发生在分组函数内（唯一落点）。页面可见时 SHALL 定期刷新列表（间隔不超过 10 秒），刷新失败 MUST NOT 清空已渲染列表。每组 SHALL 首屏最多显示 5 条并提供「显示更多」入口（每次增加 5 条），该展开状态 MUST NOT 持久化。

工作区组头 SHALL 是「文件夹图标 + 标题」（标题为空时取 `path` 末段），SHALL 可点选并带 `data-selected`；组头 MUST NOT 可折叠或展开（MUST NOT 渲染 chevron，MUST NOT 持有 collapse 状态）。组头右侧 SHALL 在 hover 时出现「＋」（`data-testid="new-session-in-<id>"`）与「…」菜单（改名、改默认值、设为默认工作区、移除）；这些图标按钮 SHALL 复用既有 `IconButton` 并同时提供 `aria-label` 与 `title`，MUST NOT 新造图标按钮组件。

左栏顶部 SHALL 常驻「新会话」按钮（`data-testid="new-session-open"`）：点击 SHALL **零表单**创建会话，落点为**最后一次选中的工作区**；选中态 SHALL 跨刷新保留（`workspaceState.lastSelectedWorkspaceId`，与工作区清单同一份持久化状态）。没有任何自建工作区、或从未选中过任何工作区时，落点 SHALL 是「未分组」组，此时请求体 MUST NOT 携带 `workspace` 键（宿主落到用户目录下的会话目录）。工作区组头的「＋」SHALL 等价于「选中该工作区 + 顶部新会话」，请求体带 `workspace = workspace.path`（见「工作区内新建会话」）。

同一工具条 SHALL 提供「自定义…」（`data-testid="new-session-custom"`）打开既有「新建」面板——面板是唯一能覆盖全部请求体字段的入口（`provider` / `model` / `base_url` / `api_key_env` / `proxy` / `fixture` / `workspace` / `sandbox` / `approval` / `max_steps` / `window` / `reserve` / `append_system_prompt`），其目标工作区初始值 SHALL 是当前选中工作区（无选中时为「未分组」），字段按「工作区默认值 → 全局默认 `Settings`」的顺序预填，覆盖值 MUST NOT 写回工作区默认值。面板在没有任何工作区时 SHALL 内联「先建工作区」区块（含绝对路径与预设），MUST NOT 在未确定目标目录的情况下发出创建请求。空字段 SHALL 视为交给宿主默认。权限预设 SHALL 映射双轴：标准 = `workspace-write` + `ask`、只读 = `read-only` + `ask`、完全访问 = `danger-full-access` + `auto`；`health.capabilities` 未允许的档位 SHALL 禁用并写明原因，MUST NOT 仅靠 400 事后报错；工作区默认值里存了未获允许的档位时，新建 SHALL 回落「标准」，并在工作区组头显示回落角标（`title` 给原因）且面板顶部显示原因。

每个会话行 SHALL 在 hover 或键盘 focus 时显示图标化的会话项菜单（`IconButton`，`icon="more"`，命中区 ≥ 24px，`aria-label` 与 `title` 均为「<标题>」会话菜单，标题为空时用 `session_id` 前 8 位），MUST NOT 再渲染行内文字「关闭」按钮；菜单触发器所在行容器 SHALL 用 `focus-within` 保证键盘可达。菜单 SHALL 含「复制会话 ID」（写剪贴板；成功或失败都关闭菜单，失败静默、MUST NOT 阻塞或弹错）与「关闭会话」；「关闭会话」SHALL 只在 `status !== "ended"` 时出现。Esc、点击菜单外或再次点触发器 SHALL 关闭菜单。关闭会话 SHALL 先二次确认，文案写明「日志仍留在磁盘」。关闭走 `DELETE /api/sessions/{id}`，它只写 `session/end` 并保留句柄与日志：成功后壳 SHALL 刷新列表，该会话仍可见但状态为 `ended`（不得假定它会消失），若为当前会话则选中态回到空态。移除工作区 SHALL 只解除归属，MUST NOT 发送任何 `DELETE`、MUST NOT 删除目录、MUST NOT 影响该工作区下的会话（它们 SHALL 回到「未分组」组）。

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

#### Scenario: 待决审批压过运行中

- **WHEN** 当前会话已发出 `approval/request` 且没有对应的 `approval/response`，宿主 `status` 仍为 `running`
- **THEN** 该行状态点为琥珀，`title` 含「等待审批」，状态文案进入读屏可访问名；同一行的状态槽位高度不变

#### Scenario: 待决问答与已结束优先

- **WHEN** 当前会话有未闭合的 `question/asked`；另一个已结束会话的日志里留着未闭合的 `approval/request`
- **THEN** 前者显示琥珀「等待回答」；后者显示灰「已结束」，不显示待决

#### Scenario: 非当前会话不推断待决

- **WHEN** 左栏里一个非当前会话的 `status` 为 `running`，且它的日志（未加载）里存在待审批事件
- **THEN** 该行只显示蓝「运行中」，不显示琥珀，也不读取该会话的事件

#### Scenario: 会话项菜单与关闭

- **WHEN** hover 一个 `status=running` 的会话行并点击「…」，再点「关闭会话」并确认
- **THEN** 菜单含「复制会话 ID」与「关闭会话」；确认前不发出 `DELETE`，确认后发出 `DELETE /api/sessions/{id}` 且文案说明日志仍留在磁盘；行内不再有文字「关闭」按钮

#### Scenario: 菜单可访问名与键盘可达

- **WHEN** 会话标题为「多轮任务」，用 Tab 聚焦该行的菜单触发器
- **THEN** 触发器 `aria-label` 与 `title` 都是「「多轮任务」会话菜单」，菜单可见（`focus-within`），焦点环可见

#### Scenario: 已结束行菜单只剩复制

- **WHEN** 打开一个 `status=ended` 会话行的会话项菜单
- **THEN** 菜单只有「复制会话 ID」，没有「关闭会话」

#### Scenario: 复制会话 ID

- **WHEN** 点击会话项菜单的「复制会话 ID」
- **THEN** 剪贴板收到完整 `session_id`，菜单关闭，不发出任何网络请求；剪贴板拒绝时无错误弹窗

#### Scenario: 菜单关闭方式

- **WHEN** 会话项菜单打开时按 Esc，或点击该行以外区域，或再次点击「…」
- **THEN** 菜单关闭且不触发会话选中、不发出请求

#### Scenario: 删除需要确认且如实描述

- **WHEN** 点击会话的关闭动作并确认
- **THEN** 发出 `DELETE /api/sessions/{id}`，文案说明日志仍留在磁盘；刷新列表后该会话仍在、状态为 ended，当前选中回到空态

#### Scenario: 移除工作区只解绑

- **WHEN** 移除一个仍有 3 个会话的工作区
- **THEN** 不发出任何 `DELETE` 请求，该目录仍在磁盘，那 3 个会话出现在「未分组」组

## ADDED Requirements

### Requirement: 会话头

中栏画布顶部、视图 tab 之上 SHALL 常驻当前会话的会话头，取代既有「会话 <title>」那一行；标题元素 SHALL 继续带 `data-testid="canvas-current"`，`status === "ended"` 时 SHALL 继续渲染 `readonly-badge`「只读回放」。`currentSessionId === null` 时 MUST NOT 渲染会话头（空态仍只由 `canvas-empty` 表达）。会话头数据只来自 `projection.records`（MUST NOT 用按回放游标裁剪的记录）与 `GET /api/sessions` 条目，MUST NOT 因渲染会话头发起任何网络请求。

会话头 SHALL 显示：标题（会话条目 `title` → `session_id` 前 8 位 → 「会话」）、`session_id` 短形（前 8 位，等宽，`title` 给完整 id）、工作区（`session/start.payload.workspace` → 会话条目 `workspace` → 「宿主默认目录」）、模型组合（`provider/model`）、权限（审批 `ask`/`auto` 与沙箱三值）、状态徽标（与左栏同一 `SessionBadge` 分类，传同一 `decidedApprovals` 乐观集合）。字段缺失 SHALL 渲染 `—`（工作区缺失渲染「宿主默认目录」），MUST NOT 用默认值、当前设置或其它会话的值补齐。`sandbox === "danger-full-access"` 时 SHALL 另渲染常驻红色「完全访问」徽标（与状态徽标分离，`data-testid="session-header-danger"`）。每个字段的 `title` SHALL 给出原始值或全文（标题、路径、`approval=` / `sandbox=` 原文），保证界面可追溯到日志。只读与已结束会话 SHALL 同样按历史投影里的 `session/start` 渲染；该记录不在已加载窗口内时按缺失处理。切换会话时头部 SHALL 随会话重算，MUST NOT 重建画布与 composer 的 DOM 身份。

#### Scenario: 会话头显示会话事实

- **WHEN** 打开一个 `session/start.payload` 含 `provider:"mock"`、`model:"mock"`、`sandbox:"workspace-write"`、`approval:"ask"`、`workspace:"/tmp/ws"` 的会话
- **THEN** 头部依次显示标题、`id` 前 8 位、`/tmp/ws`、`mock/mock`、审批「询问」、沙箱「工作区可写」与状态徽标；`title` 分别含完整 id、完整路径与 `approval=ask` / `sandbox=workspace-write`

#### Scenario: 缺字段不猜

- **WHEN** 会话日志的已加载窗口里没有 `session/start`，只有消息与工具事件
- **THEN** 头部仍显示会话条目里的标题与状态，工作区按条目 `workspace` 或「宿主默认目录」，模型/审批/沙箱显示 `—`，不发起补拉请求

#### Scenario: 状态徽标与侧栏同源

- **WHEN** 当前会话存在未闭合的 `approval/request`
- **THEN** 头部徽标为琥珀「等待审批」，与左栏该行状态文案一致；收到 `approval/response` 后转为「运行中」或「空闲」

#### Scenario: 回放不影响会话头

- **WHEN** 在轨迹页回放历史事件
- **THEN** 会话头仍显示当前会话的事实与 live 状态，不随回放游标改变

#### Scenario: 危险档位常驻红徽标

- **WHEN** 打开一个 `session/start.payload.sandbox` 为 `danger-full-access` 的会话
- **THEN** 头部出现红色「完全访问」徽标（`session-header-danger`），状态徽标仍按 `pending/running/idle/ended` 独立着色

#### Scenario: 空态不渲染会话头

- **WHEN** 删除当前会话或未选中任何会话
- **THEN** 页面只显示 `canvas-empty`，不渲染 `session-header`，也不出现只有 `—` 的空头部

## MODIFIED Requirements

### Requirement: 图标按钮与可访问名

壳 SHALL 提供统一图标集：16px 内联 SVG、`stroke="currentColor"`、`fill="none"`、`aria-hidden="true"`，视觉随文字颜色。纯图标按钮 SHALL 必有 `aria-label` 与 `title`，MUST NOT 只有图标而无名字。命中区 SHALL 分级：行内/块内紧凑动作（消息动作、代码块头部、会话项菜单触发器）≥ 24px；独立工具区（composer、右栏）≥ 32px。禁用态 SHALL 用 40% 不透明度且 MUST NOT 有 hover 反馈；`prefers-reduced-motion: reduce` 下图标按钮 MUST NOT 引入新的位移或缩放动效。图标 MUST NOT 参与标题扫光（MUST NOT 挂 `background-clip: text` 或扫光类）。

图标化范围 SHALL 是：composer 的发送与停止、消息的复制与跳到事件、代码块的复制、右栏的收起/展开与关闭、会话项菜单触发器。以下动作 MUST 保留可见文字：`新建任务`、`查看变更`、`打开文件`、`详情`、审批与问答接管条的动作、会话菜单内的动作项、会话删除与取消的最终确认。同一动作在画布、右栏与 composer 中 SHALL 使用同一图标；图标与文字并存时图标在左、间距 6px。

#### Scenario: 会话项菜单触发器命中区

- **WHEN** 渲染任一会话行
- **THEN** 会话项菜单触发器是纯图标按钮，`aria-label` 与 `title` 都非空，命中区不小于 24×24，菜单内动作项保留可见文字

#### Scenario: 发送按钮只有图标但有名字

- **WHEN** composer 处于可发送状态
- **THEN** 发送按钮内没有可见文字节点，`aria-label` 与 `title` 都为「发送」，`svg` 的 `aria-hidden` 为 `true`

#### Scenario: 停止按钮可辨识

- **WHEN** 一轮正在运行
- **THEN** composer 显示停止图标按钮，`aria-label` 为「停止」，与发送按钮互斥出现

#### Scenario: 危险动作仍是文字

- **WHEN** 打开会话关闭确认或审批接管条
- **THEN** 这些动作仍是带可见文字的按钮，不是纯图标

#### Scenario: 键盘可见焦点

- **WHEN** 用 Tab 聚焦任一图标按钮
- **THEN** 该按钮出现可见焦点环（与既有 `:focus-visible` 规则一致），且不出现布局位移

#### Scenario: 减少动效不反弹

- **WHEN** 系统开启「减少动态效果」后操作图标按钮
- **THEN** 按钮无位移动画，复制回显仍在对勾与复制之间切换
