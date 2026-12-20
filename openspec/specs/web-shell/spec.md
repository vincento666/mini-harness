# web-shell Specification

## Purpose
TBD - created by archiving change shell-s0-skeleton. Update Purpose after archive.
## Requirements
### Requirement: 令牌门禁与协议 fail-loud

壳 SHALL 是纯静态 SPA，只访问同源 `/api`，MUST NOT 直连宿主端口或读取环境变量。启动时 SHALL 从 `localStorage["minihns.web.token"]` 取用户令牌：缺失时 MUST 显示轻量令牌弹窗且不拉取任何数据；有令牌时 SHALL 先请求 `GET /api/health`。任意 `/api` 请求返回 `401` SHALL 使壳暂停自动重试并显示令牌弹窗（可在其中提交新令牌后重试），MUST NOT 把令牌放进 URL、日志或错误正文。`health.protocol` 不是整数 `1` 时 SHALL 显示「协议不兼容」终态并拒绝渲染会话，MUST NOT 猜测兼容。

#### Scenario: 首访没有令牌

- **WHEN** localStorage 里没有令牌就打开壳
- **THEN** 显示令牌弹窗，且没有任何 `/api` 数据请求发出

#### Scenario: 错令牌进入弹窗且不泄漏

- **WHEN** 保存一个错误令牌
- **THEN** `GET /api/health` 返回 `401` 后重新显示弹窗并提示令牌无效；页面 URL、控制台与错误文案中都不出现令牌字符串

#### Scenario: 协议不符拒绝渲染

- **WHEN** `GET /api/health` 返回 `protocol: 2`
- **THEN** 壳显示协议不兼容横幅（含收到的 protocol 与 features），且不渲染会话列表与画布

### Requirement: 会话列表、新建与关闭

壳 SHALL 用 `GET /api/sessions` 渲染左栏，分两段：**各工作区**（按 `order`）与末尾的**「未分组」组**。工作区 SHALL 是壳侧持久实体「一个目录 + 它自己的新建会话默认值」（见「工作区与工作区默认值」）；「未分组」组 SHALL 由会话的 `workspace` 字段不匹配任何工作区 `path` 的会话（含没有该字段的会话）派生，标题恒为「未分组」、恒排最后；它 MUST NOT 有**任何按钮**（没有「＋」、没有「…」菜单），MUST NOT 作为实体出现在 `workspaceState.workspaces[]` / `order[]` 里；点它的组头 SHALL 等价于「取消选中工作区」。两段组内均按 `created_at` 倒序；每项 SHALL 显示 `title` 与状态点，状态点与状态文案按「待决交互 ＞ 运行中 ＞ 空闲/已结束」分类（`ended` 的文案 SHALL 为「可继续」，不使用终态措辞）：当前会话 SHALL 由 durable 投影里的未闭合 `approval/request` 与 `question/asked` 判出「等待审批」/「等待回答」（琥珀，传与画布同一 `decidedApprovals` 乐观集合），否则 `status === "running"` 为「运行中」（蓝），`idle` / `ended` 为灰；`status === "ended"` SHALL 优先于任何待决相位。**非当前会话没有 durable 投影，SHALL 只按宿主 `status` 分类，MUST NOT 伪造或推断其它会话的待决状态。** 状态文案 SHALL 进入行的 `title` 与读屏可访问名，状态点在两种状态间切换时 MUST NOT 改变行布局高度。`depth > 0` 的子会话 MUST NOT 出现在左栏（父会话目录属 S1），过滤 SHALL 发生在分组函数内（唯一落点）。页面可见时 SHALL 定期刷新列表（间隔不超过 10 秒），刷新失败 MUST NOT 清空已渲染列表。每组 SHALL 首屏最多显示 5 条并提供「显示更多」入口（每次增加 5 条），该展开状态 MUST NOT 持久化。

工作区组头 SHALL 是「文件夹图标 + 标题」（标题为空时取 `path` 末段），SHALL 可点选并带 `data-selected`；组头 MUST NOT 可折叠或展开（MUST NOT 渲染 chevron，MUST NOT 持有 collapse 状态）。组头右侧 SHALL 在 hover 时只出现「…」菜单（「改分组名」「改分组默认值」「设为默认分组」「移除」），MUST NOT 再有「＋」新建按钮；菜单按钮 SHALL 复用既有 `IconButton` 并同时提供 `aria-label` 与 `title`，MUST NOT 新造图标按钮组件。

左栏顶部 SHALL 是标题行（`data-testid="sidebar-header"`）：左侧标题文案为「会话」，右侧**恰有三个纯图标按钮**——`new-session-open`（`plus`）、`new-workspace-open`（`folder-plus`）、`settings-open`（`gear`）；三个按钮 SHALL 复用既有 `IconButton`，各自同时提供 `aria-label` 与 `title`（依次为「新建会话」「新建分组」「设置」），命中区 ≥ 24×24。左栏 MUST NOT 再有底部动作区——没有「新建工作区」「设置」两个文字按钮，也没有它们的占位容器。**新建会话只有 `new-session-open` 这一个入口**，MUST NOT 有 `new-session-custom`、任何多字段「自定义新建」面板，或工作区组头「＋」等第二个创建入口。点 `new-session-open` SHALL **零表单**创建会话，落点为**最后一次选中的工作区**；选中态 SHALL 跨刷新保留（`workspaceState.lastSelectedWorkspaceId`，与工作区清单同一份持久化状态）。没有任何自建工作区、或从未选中过任何工作区时，落点 SHALL 是「未分组」组：`settings.defaults.workspace` 已配时请求体 SHALL 带规范化后的该路径，未配时 MUST NOT 携带 `workspace` 键（宿主按会话自动生成目录）。要在某个工作区里新建，用户 SHALL 先点该工作区组头选中，再点 `new-session-open`，请求体带 `workspace = workspace.path`（见「工作区内新建会话」）。

`new-workspace-open` SHALL 在同一个居中浮窗里打开新建分组表单（`data-testid="new-workspace-panel"`）：字段仍是 `path` / `title` / `preset` / `profile`，MUST NOT 增加目录选择器或其它字段；`path` 必须是绝对路径，提交后按「同路径复用 + 按键合并」写回 `shell:workspaces:1`（见「工作区与工作区默认值」），MUST NOT 发出 `POST /api/sessions`。两个浮窗面（设置、新建分组）SHALL 共用同一套浮窗外壳与关闭/焦点语义。

每个会话行 SHALL 是单行 28px（最小高度 28px、`padding: 0 6px`、圆角 4px、默认底色透明，hover / `focus-within` / 菜单打开时底色 `--surface-hover`）：状态点 + 标题（单行 `truncate`）+ trailing 槽位（相对时间 `text-xs --fg-muted tabular-nums`，`data-testid="session-time-<id>"`）。会话行 MUST NOT 再渲染 `turns` 计数徽标（`session-turns-*` 锚点移除；轮 / 步计数只在 composer 卡下统计行展示，见「计量、窗口预算与压缩呈现」）。trailing 槽位 SHALL 以同一网格单元叠放时间与图标化的会话项菜单触发器（`IconButton`，`icon="more"`，命中区 ≥ 24px，`aria-label` 与 `title` 均为「<标题>」会话菜单，标题为空时用 `session_id` 前 8 位，`data-testid="session-menu-<id>"`）：静置只显示时间、触发器不可见（`visibility: hidden`）；hover / `focus-within` / 菜单打开时 SHALL 隐藏时间（`visibility: hidden`，占位不塌缩）并在同一槽位显示触发器。MUST NOT 再渲染行内文字「关闭」按钮；菜单触发器所在行容器 SHALL 用 `focus-within` 保证键盘可达。分组菜单与会话项菜单 SHALL 都是**锚定浮层**：根节点 `position: fixed`、`role="menu"`，不参与文档流，MUST NOT 在列表里展开出一块行内容器、MUST NOT 挤压或推移相邻行；打开时触发器 SHALL `aria-expanded="true"` 并保持高亮底，关闭时 `aria-expanded="false"`；关闭方式 SHALL 是 Esc、点击浮层与触发器之外的区域、侧栏滚动、再次点触发器；打开与关闭 MUST NOT 改变左栏的高度、`scrollHeight` 或 `scrollTop`。菜单项 SHALL 是 `role="menuitem"`。菜单 SHALL 含「复制会话 ID」（写剪贴板；成功或失败都关闭菜单，失败静默、MUST NOT 阻塞或弹错）与「关闭会话」；「关闭会话」SHALL 只在 `status !== "ended"` 时出现。关闭会话 SHALL 先二次确认，文案写明「日志仍留在磁盘」。关闭走 `DELETE /api/sessions/{id}`，它只写 `session/end` 并保留句柄与日志：成功后壳 SHALL 刷新列表，该会话仍可见但状态为 `ended`（不得假定它会消失），若为当前会话则选中态回到空态。移除工作区 SHALL 只解除归属，MUST NOT 发送任何 `DELETE`、MUST NOT 删除目录、MUST NOT 影响该工作区下的会话（它们 SHALL 回到「未分组」组）。

#### Scenario: 列表按工作区归组

- **WHEN** 存在工作区 A（路径 `p/a`）与工作区 B（路径 `p/b`），以及一个 `workspace` 字段不属于任何工作区的会话
- **THEN** 左栏依次显示 A、B 两个工作区和最后的「未分组」组，组内按 `created_at` 倒序，三个组都显示对应会话的状态点

#### Scenario: 已结束会话仍可见

- **WHEN** 工作区 A 下有一个 `status=ended` 的会话
- **THEN** 它仍显示在 A 组内，状态点为 ended（灰），文案「可继续」，不是因为已结束被隐藏

#### Scenario: 「未分组」组没有任何按钮且点组头即取消选中

- **WHEN** 左栏渲染「未分组」组（鼠标 hover 在组头上）
- **THEN** 组头既没有「＋」也没有「…」菜单，没有任何图标按钮；它始终排在所有工作区之后；点击它的组头后当前选中工作区被清空（标题行新建会话的落点回到「未分组」）

#### Scenario: 工作区组头不可折叠

- **WHEN** 点击某工作区组头（或再次点击）
- **THEN** 该组的会话列表始终可见，组头不出现 chevron，也不存在折叠/展开状态（再次点击只是保持选中）

#### Scenario: 显示更多

- **WHEN** 某工作区下已有 7 个会话
- **THEN** 首屏只显示最近 5 个，点击「显示更多」后显示 7 个；刷新页面后回到 5 个

#### Scenario: 标题行三个图标入口且没有自定义新建

- **WHEN** 渲染左栏
- **THEN** 标题行文本是「会话」，右侧恰有三个纯图标按钮，`data-testid` 依次为 `new-session-open`、`new-workspace-open`、`settings-open`，每个按钮的 `aria-label` 与 `title` 都非空、命中区都不小于 24×24；不存在 `new-session-custom`，左栏里没有「新建工作区」或「设置」的文字按钮

#### Scenario: 标题行新会话在未选中工作区时落「未分组」并带默认目录

- **WHEN** 没有任何自建工作区（或点选「未分组」组头取消了选中），`settings.defaults.workspace` 为 `/w/default`，用户点击标题行的 `new-session-open`
- **THEN** 只发出一次 `POST /api/sessions`，请求体的 `workspace` 是 `/w/default`，不展开任何表单与浮窗；`settings.defaults.workspace` 未配时请求体不含 `workspace` 键

#### Scenario: 标题行新会话落到最后一次选中的工作区且刷新后保留

- **WHEN** 用户点选工作区 B 的组头，再点击标题行的 `new-session-open`；随后刷新页面并再次点击它
- **THEN** 两次请求体的 `workspace` 都等于 B 的 `path`，新会话都出现在 B 组内

#### Scenario: 分组菜单是浮层且不撑开侧栏

- **WHEN** hover 某工作区组头并点击「…」
- **THEN** 菜单根节点是 `position: fixed` 的 `role="menu"`，触发器 `aria-expanded="true"` 且保持高亮底；左栏的 `scrollHeight` 与 `scrollTop` 与打开前相同

#### Scenario: 侧栏滚动关闭菜单

- **WHEN** 分组菜单打开时滚动左栏
- **THEN** 菜单关闭且触发器 `aria-expanded` 变回 `false`；该次滚动不选中任何会话、不发请求

#### Scenario: 新建分组表单在浮窗里

- **WHEN** 点击 `new-workspace-open`，在浮窗里填 `path=/w/a`、`title=甲`、`preset=standard` 后提交
- **THEN** `new-workspace-panel` 位于 `role="dialog"` 内；`localStorage["shell:workspaces:1"]` 增加一条 `path` 为 `/w/a`、`title` 为 `甲` 的记录，浮窗关闭，网络里没有 `POST /api/sessions`

#### Scenario: 能力未允许时预设禁用

- **WHEN** `health.capabilities.allow_danger_full_access` 为 `false`
- **THEN** 会话内权限菜单里的「完全访问」不可选，并显示服务端未开放该权限的原因

#### Scenario: 工作区默认预设不可用时回落

- **WHEN** 某工作区默认 `preset` 为「完全访问」，而宿主 capabilities 未双开，用户选中该工作区后点 `new-session-open`
- **THEN** 请求体是 `sandbox=workspace-write` + `approval=ask`，该工作区组头出现回落角标且 `title` 说明原因

#### Scenario: 待决审批压过运行中

- **WHEN** 当前会话已发出 `approval/request` 且没有对应的 `approval/response`，宿主 `status` 仍为 `running`
- **THEN** 该行状态点为琥珀，`title` 含「等待审批」，状态文案进入读屏可访问名；同一行的状态槽位高度不变

#### Scenario: 待决问答与已结束优先

- **WHEN** 当前会话有未闭合的 `question/asked`；另一个已结束会话的日志里留着未闭合的 `approval/request`
- **THEN** 前者显示琥珀「等待回答」；后者显示灰「可继续」，不显示待决

#### Scenario: 非当前会话不推断待决

- **WHEN** 左栏里一个非当前会话的 `status` 为 `running`，且它的日志（未加载）里存在待审批事件
- **THEN** 该行只显示蓝「运行中」，不显示琥珀，也不读取该会话的事件

#### Scenario: 会话项菜单与关闭

- **WHEN** hover 一个 `status=running` 的会话行并点击「…」，再点「关闭会话」并确认
- **THEN** 菜单含「复制会话 ID」与「关闭会话」；确认前不发出 `DELETE`，确认后发出 `DELETE /api/sessions/{id}` 且文案说明日志仍留在磁盘；行内不再有文字「关闭」按钮

#### Scenario: 会话行单行 28px 与时间换按钮

- **WHEN** 渲染一个会话行并依次处于静置、hover、键盘 focus 与菜单打开态
- **THEN** 行高 28px（±1）、静置底色透明、时间可见且触发器 `visibility: hidden`；hover / `focus-within` / 菜单打开时行底为 `--surface-hover`、时间 `visibility: hidden`、同一槽位显示 24×24 菜单触发器；行内没有 `session-turns-*` 徽标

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

- **WHEN** 会话项菜单打开时按 Esc，或点击菜单与触发器以外区域，或滚动左栏，或再次点「…」
- **THEN** 菜单关闭、触发器 `aria-expanded` 为 `false`，且不触发会话选中、不发出请求

#### Scenario: 删除需要确认且如实描述

- **WHEN** 点击会话的关闭动作并确认
- **THEN** 发出 `DELETE /api/sessions/{id}`，文案说明日志仍留在磁盘；刷新列表后该会话仍在、状态为 ended，当前选中回到空态

#### Scenario: 移除工作区只解绑

- **WHEN** 移除一个仍有 3 个会话的工作区
- **THEN** 不发出任何 `DELETE` 请求，该目录仍在磁盘，那 3 个会话出现在「未分组」组

### Requirement: 会话头

中栏画布顶部、视图 tab 之上 SHALL 常驻当前会话的会话头，取代既有「会话 <title>」那一行；标题元素 SHALL 继续带 `data-testid="canvas-current"`；`status === "ended"` 时 MUST NOT 渲染 `readonly-badge`「只读回放」徽标（顶层已结束会话打开即自动恢复，子代理只读查看也不显示该徽标）。`currentSessionId === null` 时 MUST NOT 渲染会话头（空态仍只由 `canvas-empty` 表达）。会话头数据只来自 `projection.records`（MUST NOT 用按回放游标裁剪的记录）与 `GET /api/sessions` 条目，MUST NOT 因渲染会话头发起任何网络请求。

会话头 SHALL 显示：标题（会话条目 `title` → `session_id` 前 8 位 → 「会话」）、`session_id` 短形（前 8 位，等宽，`title` 给完整 id）、工作区（`session/start.payload.workspace` → 会话条目 `workspace` → 「默认目录」）、模型组合（最后一条带 `provider` 的 `model/request` 的 `provider` / `model` → `session/start.payload` 的 `provider` / `model`；`model` 非空显示 `provider/model`，为空时只显示 `provider`）、权限（**最后一条带 `approval` 的 `turn/start`** 的 `sandbox` / `approval` → `session/start.payload` 的同名字段；审批显示 `ask`→「询问」/`auto`→「自动」，沙箱三值照原文）、状态徽标（与左栏同一 `SessionBadge` 分类，传同一 `decidedApprovals` 乐观集合）。字段缺失 SHALL 渲染 `—`（工作区缺失渲染「默认目录」），MUST NOT 用默认值、当前设置或其它会话的值补齐。**同上来源**的 `sandbox === "danger-full-access"` 时 SHALL 另渲染常驻红色「完全访问」徽标（与状态徽标分离，`data-testid="session-header-danger"`）；权限切回非危险档后该徽标 SHALL 消失。每个字段的 `title` SHALL 给出原始值或全文（标题、路径、`approval=` / `sandbox=` 原文），保证界面可追溯到日志。子代理只读查看与恢复失败的已结束会话 SHALL 同样按历史投影里最后一条带选择的 `model/request`、最后一条带 `approval` 的 `turn/start` → `session/start` 渲染；这些记录不在已加载窗口内时按缺失处理。切换会话时头部 SHALL 随会话重算，MUST NOT 重建画布与 composer 的 DOM 身份。

#### Scenario: 会话头显示会话事实

- **WHEN** 打开一个 `session/start.payload` 含 `provider:"mock"`、`model:"mock"`、`sandbox:"workspace-write"`、`approval:"ask"`、`workspace:"/tmp/ws"` 的会话
- **THEN** 头部依次显示标题、`id` 前 8 位、`/tmp/ws`、`mock/mock`、审批「询问」、沙箱「工作区可写」与状态徽标；`title` 分别含完整 id、完整路径与 `approval=ask` / `sandbox=workspace-write`

#### Scenario: 切换后会话头与 composer 一致

- **WHEN** 会话从模型 A 切到 B 并跑完一轮
- **THEN** 头部的模型组合显示 B，与 composer 的模型控件相同；MUST NOT 仍显示 `session/start` 的 A

#### Scenario: 权限切换后头部同步

- **WHEN** 会话从 `workspace-write` + `ask` 切到 `read-only` + `ask` 并跑完一轮
- **THEN** 头部的审批仍是「询问」、沙箱变为「只读」，与 composer 的权限控件同一来源；MUST NOT 仍显示创建时的 `workspace-write`

#### Scenario: 缺字段不猜

- **WHEN** 会话日志的已加载窗口里没有 `session/start`，只有消息与工具事件
- **THEN** 头部仍显示会话条目里的标题与状态，工作区按条目 `workspace` 或「默认目录」，模型/审批/沙箱显示 `—`，不发起补拉请求

#### Scenario: 状态徽标与侧栏同源

- **WHEN** 当前会话存在未闭合的 `approval/request`
- **THEN** 头部徽标为琥珀「等待审批」，与左栏该行状态文案一致；收到 `approval/response` 后转为「运行中」或「空闲」

#### Scenario: 回放不影响会话头

- **WHEN** 在轨迹页回放历史事件
- **THEN** 会话头仍显示当前会话的事实与 live 状态，不随回放游标改变

#### Scenario: 危险档位常驻红徽标

- **WHEN** 最后一条带 `approval` 的 `turn/start`（没有时取 `session/start.payload`）的 `sandbox` 为 `danger-full-access`
- **THEN** 头部出现红色「完全访问」徽标（`session-header-danger`），状态徽标仍按 `pending/running/idle/ended` 独立着色

#### Scenario: 切回非危险档后徽标消失

- **WHEN** 会话从 `danger-full-access` + `auto` 切回 `workspace-write` + `ask` 并跑完一轮
- **THEN** 头部不再出现 `session-header-danger`，沙箱显示「工作区可写」

#### Scenario: 空态不渲染会话头

- **WHEN** 删除当前会话或未选中任何会话
- **THEN** 页面只显示 `canvas-empty`，不渲染 `session-header`，也不出现只有 `—` 的空头部

#### Scenario: 已结束会话不显示只读徽标

- **WHEN** 打开任一 `status === "ended"` 的会话（顶层或子代理子会话）
- **THEN** 会话头不出现 `readonly-badge`；状态徽标仍按 `ended` 显示「可继续」

### Requirement: 首屏两段式与幂等投影

打开活会话时，壳 SHALL 分两段取数：先 `GET /api/sessions/{id}/events?snapshot=1` 只取首个 `snapshot` 帧作为消息基线并立即关闭该连接；再开 **不带 `from` 与 `Last-Event-ID` 的** `GET /api/sessions/{id}/events` 作为唯一的 durable 回放与直播连接。壳 MUST NOT 用 `?from=0` 取全量——宿主 `/events` 的 `from` 是排他的（只发 `seq > N`），会丢掉 `seq=0` 的 `session/start`；只有无游标才从第一条开始。壳 MUST NOT 假定 snapshot 含完整 UI（工具/审批/错误不在其中），MUST 用 durable 回放重建完整投影。两段之间 MUST NOT 合并消息：回放 reducer 的初始游标 SHALL 是「无游标」，MUST NOT 用 `snapshot.last_seq` 初始化（否则会丢掉 snapshot 之前的工具/审批等 UI 事件）；当回放的 durable 游标追平 `snapshot.last_seq` 后，壳 SHALL 原子丢弃基线并只显示 reducer 投影。所有 durable 帧 SHALL 按 `seq` 去重：`seq <= 已处理最大 seq` 的帧 MUST 忽略；无 `id` 的帧 MUST NOT 移动游标。刷新页面 SHALL 得到与刷新前一致的消息序列，MUST NOT 出现重复消息。

#### Scenario: snapshot 只是骨架

- **WHEN** 会话里已有工具与错误事件后打开会话
- **THEN** 先显示 snapshot 的消息骨架，随后由无游标全量回放补齐；画布不把 snapshot 当作工具/审批/错误的完整历史

#### Scenario: 全量回放含 seq 0

- **WHEN** 打开一个已有 `session/start`（`seq=0`）的会话
- **THEN** 事件时间线包含 `seq=0` 的行，且不因使用 `?from=0` 而丢失

#### Scenario: 两段不重复

- **WHEN** snapshot 的 `last_seq` 为 42，回放把 0 到 42 及以后全部送到
- **THEN** 追平后画布中的每条消息恰好出现一次，基线与投影不同时显示

#### Scenario: 重复帧被丢弃

- **WHEN** 同一条 `seq=7` 的 durable 帧被送到 reducer 两次
- **THEN** 投影结果与只送一次相同，游标仍为 7

#### Scenario: 刷新幂等

- **WHEN** 在一个已有多轮消息的会话上刷新页面
- **THEN** 消息序列、轮分隔与事件时间线的 seq 集合与刷新前一致

### Requirement: 轮对齐分页

壳 SHALL 按「durable 业务事件」计数（带 `id` 的帧，`assistant/chunk` 不计）。当计数超过 `2000` 时，壳 SHALL 从最早的 `turn/start` 起整轮丢弃内存投影，直到不超过 `2000`，并 SHALL 保留至少最新一轮。被折叠的轮 SHALL 在画布顶部显示一行「更早的 M 轮已折叠」摘要。分页 MUST NOT 写日志、MUST NOT 改变 `seq` 或游标语义，刷新后 SHALL 得到同一折叠结果。

#### Scenario: 超阈值按轮截断

- **WHEN** 回放产生 2500 条 durable 业务事件、跨越 100 轮
- **THEN** 壳只保留满足 ≤2000 的最近整轮，并在画布顶部显示被折叠的轮数

#### Scenario: chunk 不计入阈值

- **WHEN** 某轮包含大量 `assistant/chunk`，业务事件总数仍 ≤2000
- **THEN** 不触发折叠

#### Scenario: 至少保留最新一轮

- **WHEN** 最新一轮自身的业务事件就超过 2000 条
- **THEN** 仍保留该轮，不把画布清空

### Requirement: 事件时间线最小版

会话体 SHALL 至少提供「对话 / 事件」两个视图 tab，并 SHALL 另有「轨迹」页签（见「轨迹导航与回放」）。事件视图 SHALL 按 `seq` 一行显示 `seq`、事件类型与摘要，点击一行 SHALL 展开该帧 JSON；SHALL 提供按事件类型筛选。未知的 durable 类型 SHALL 照样显示（不丢弃、不使视图崩溃）；无 `id` 的 ephemeral 帧 MUST NOT 进入事件时间线，`stream/end` 只作为连接状态呈现。画布中的每条消息 SHALL 可跳到事件视图中对应的 `seq` 行。

#### Scenario: 按 seq 展示全部 durable 类型

- **WHEN** 会话含 `session/start`、`user/message`、`turn/start`、`tool/call`、`tool/result`、`approval/request`、`error/*` 与一个未注册类型
- **THEN** 事件视图按 seq 逐行列出全部 durable 类型，未注册类型也可展开 JSON

#### Scenario: 来源可追溯

- **WHEN** 点击画布中某条用户消息的来源动作
- **THEN** 事件视图切换到该消息对应的 `seq` 行并展开

#### Scenario: 直播追加

- **WHEN** 事件视图打开时新的 durable 帧到达
- **THEN** 新行按 seq 追加在末尾，已有行的展开状态不被重置

### Requirement: 活会话发送与排队

Composer SHALL 在输入为空时拒绝发送（MUST NOT 发 `POST /api/sessions/{id}/messages` 或 `/commands`）。非空普通发送 SHALL 走 `POST /api/sessions/{id}/messages`：`202` 且无 `queued` 时立即显示乐观用户气泡；`202` 且 `queued: true` 时 SHALL 显示「已排队」并保留草稿可见性；`409 SESSION_BUSY` 时 SHALL 显示「上一条还在跑」并保留草稿，MUST NOT 清空输入。durable `user/message` 到达后 SHALL 按 `seq` 收口，乐观气泡不得最终重复。Enter SHALL 发送、Shift+Enter SHALL 换行、Cmd/Ctrl+Enter SHALL 与 Enter 等价。草稿 SHALL 按会话保留并在切换会话、审批/问答接管后恢复。顶层会话（`idle` / `running` / `ended`）Composer SHALL 始终可输入与发送，MUST NOT 因 `ended`（自动恢复中或恢复失败）禁用或改写 placeholder；发送、附件上传、模型/权限切换与命令执行在宿主回 `SESSION_NOT_FOUND` 时 SHALL 先 `POST /api/sessions/{id}/resume` 再重试一次，续接失败 SHALL 只更新 `resume-error`，MUST NOT 锁死输入。子代理子会话（`depth > 0`，只读查看）或轨迹回放时 Composer SHALL 禁用并把原因写进 placeholder（子代理只读查看「子代理会话（只读查看）」、轨迹回放「回放中」）；审批/问答接管期间 SHALL 复用禁用姿态并把原因写进 placeholder，MUST NOT 用弹窗报错。已结束会话的自动恢复与错误提示见「已结束会话打开即自动恢复」。会话 `running` 时 SHALL 显示停止按钮（语义见「取消、跨会话草稿与命令面板」）。

#### Scenario: 空白不发

- **WHEN** 输入只有空白并按下 Enter
- **THEN** 不发请求，输入保持原样

#### Scenario: 排队不丢草稿

- **WHEN** 一轮正在跑时发送第二条消息且服务端返回 `202, queued: true`
- **THEN** 显示「已排队」，随后 durable `user/message` 到达时该消息只出现一次

#### Scenario: 队列满保留草稿

- **WHEN** 服务端返回 `409 SESSION_BUSY`
- **THEN** 显示「上一条还在跑」，输入内容仍在 Composer 中

#### Scenario: 只读与失败态占位说明禁用原因

- **WHEN** 当前会话为子代理子会话（`depth > 0`，无论 `status`），或轨迹回放中
- **THEN** `composer-input` 禁用且 placeholder 分别为「子代理会话（只读查看）」「回放中」；顶层会话（含自动恢复在途/恢复失败的 `ended`）`composer-input` 与 `composer-send` SHALL 可用、placeholder 为「输入消息…」；不出现 `composer-ended` 只读条或 `composer-resume` 按钮；无选中会话时不渲染 Composer（空态由 `canvas-empty` 表达）

### Requirement: 断线重连与终止语义

活会话的 durable 连接中断时，壳 SHALL 保留 `lastSeq` 并指数退避重连（1s / 2s / 4s … 上限 30s），重连 SHALL 带 `Last-Event-ID: <lastSeq>`，且 URL MUST NOT 带 `from` 查询（宿主 `?from` 会覆盖 `Last-Event-ID`，导致整日志从头重放）；期间 SHALL 显示「连接中断，正在恢复…」。收到 `stream/end` 后壳 MUST NOT 自动重连；SHALL 按 `reason` 显示：`session_ended` = 「连接已断开」（不是终态，发送时先续接）、`error` = 连接终止并显示 `code`、`slow_consumer` = 服务器因消费过慢断开、`history_complete` = 回放完成。重连恢复后消息 MUST NOT 重复或丢失（以 `seq` 去重）。页面卸载 MUST NOT 触发 `DELETE`。

#### Scenario: 断线后从游标续读

- **WHEN** 直播连接在已处理到 `seq=20` 时断开，随后恢复
- **THEN** 重连请求带 `Last-Event-ID: 20`，恢复后 `seq=21` 起逐条呈现，消息无重复无缺口

#### Scenario: session_ended 不重连

- **WHEN** 壳收到 `stream/end` 且 `reason` 为 `session_ended`
- **THEN** 画布显示「连接已断开」，3 秒内不再发起新的 `/events` 请求；此后从 composer 发送 SHALL 先 `POST /resume` 再续聊，MUST NOT 把该会话当终态

#### Scenario: 慢消费者终态

- **WHEN** 收到 `stream/end` 且 `reason` 为 `slow_consumer`
- **THEN** 显示「服务器因消费过慢断开」终态，不自动重连

### Requirement: 静态托管与部署边界

壳的生产形态 SHALL 是 `shell/dist/` 的静态构建产物，由 `minihns web --static-dir shell/dist` 托管；壳的所有 API 调用 SHALL 使用相对 `/api` 前缀，MUST NOT 出现宿主 `19410` 或控制面 `19420` 的硬编码。开发期 Vite SHALL 把 `/api` 代理到控制面（缺省 `http://127.0.0.1:19420`，可用 `MINIHNS_WEB_ORIGIN` 覆盖）。壳 MUST NOT 修改宿主/控制面代码、MUST NOT 新增宿主端点或 durable 事件类型。

#### Scenario: 构建产物可直接被控制面托管

- **WHEN** 执行壳构建后以 `minihns web --static-dir shell/dist` 启动并访问 `/`
- **THEN** 返回壳的 `index.html`，随后的 `/api/*` 请求同源发往控制面

#### Scenario: 源码不硬编码端口

- **WHEN** 在 `shell/src` 里搜索 `19410` 或 `19420`
- **THEN** 只允许出现在 Vite 开发代理配置的缺省值里，运行时代码中没有硬编码

### Requirement: 框架无关核心与 UI 适配边界

壳 SHALL 固定依赖方向 `components → stores → runtime → core`。`shell/src/core/**` SHALL 是纯 TypeScript：MUST NOT import React / Zustand 或任何 UI 框架，MUST NOT 使用 `fetch`、`EventSource`、`setTimeout`、`setInterval`、`localStorage`、`window`、`document`。`shell/src/runtime/**` SHALL 承担全部副作用（HTTP、SSE、重连定时器、token 读写、401 归一），且 MUST NOT import UI 框架。`shell/src/stores/**` SHALL 只做订阅、选择器与意图转发，MUST NOT 直接 `fetch`、开流或设定时器，MUST NOT 承载投影或业务规则。`shell/src/components/**` MUST NOT 直接 `fetch`、解析 durable 帧、设置定时器、做去重/分页，也 MUST NOT 绕过 store 直接 import `core/reduce` 或 `runtime/controller`。

换 UI 栈时 SHALL 只需重写 `components/`、`stores/`、组件测试与构建插件；`core/`、`runtime/`、`/api` 类型、fixtures、内核差分与 E2E 场景 SHALL 原样保留。`scripts/shell-gates.sh` SHALL 对上述边界做源码扫描（含 core 的框架/DOM/副作用、runtime 的框架 import、components 的取数/定时器/越层 import、stores 的取数/定时器、全树的原生 HTML 注入、运行时端口硬编码），任一违规 SHALL 使门禁非零退出。

#### Scenario: core 引入框架即红

- **WHEN** 在 `shell/src/core/` 的任一文件加入 `import { useState } from "react"`
- **THEN** `scripts/shell-gates.sh` 的边界扫描非零退出，并指出文件与违规规则

#### Scenario: 组件内私自取数即红

- **WHEN** 在 `shell/src/components/` 的文件里出现 `fetch(`、`setInterval`，或直接 import `core/reduce`
- **THEN** 边界扫描非零退出

#### Scenario: runtime 被框架污染即红

- **WHEN** 在 `shell/src/runtime/` 的文件里出现 `import ... from "react"` 或 `"zustand"`
- **THEN** 边界扫描非零退出

#### Scenario: store 私自取数即红

- **WHEN** 在 `shell/src/stores/` 的文件里出现 `fetch(`、`EventSource` 或 `setTimeout`
- **THEN** 边界扫描非零退出

#### Scenario: core 在无 DOM 环境可测

- **WHEN** 以 `environment: "node"` 运行 `shell/tests/core/*` 的 vitest
- **THEN** 全部通过，不加载 React、jsdom 或任何浏览器全局

### Requirement: 投影可追溯与安全渲染

壳的所有可见对话内容 SHALL 只由 durable 事件经纯函数 reducer 派生；MUST NOT 由组件私下 fetch 补状态或维护第二真源。assistant 正文与用户消息 SHALL 按「正文 Markdown 子集与流式渲染」渲染；其余事件 payload——过程行摘要与展开体、工具参数与结果、事件视图 JSON、命令结果、错误行与围栏文本、attempt 文本——SHALL 按纯文本渲染。**上述清单之外的任何 payload SHALL 默认按纯文本渲染**（白名单之外没有 Markdown）。任何路径 MUST NOT 使用 `dangerouslySetInnerHTML` / `innerHTML`：Markdown 解析结果 SHALL 是纯数据节点树，由组件映射为 React 节点。Markdown 源里的原始 HTML MUST 作为字面文本显示，MUST NOT 进入 DOM 解析、MUST NOT 成为可执行内容。令牌 MUST NOT 出现在任何渲染文本、错误正文或控制台输出里。

#### Scenario: 无第二真源

- **WHEN** 在会话打开、刷新与重连三种路径下观察同一段日志
- **THEN** 三种路径得到的消息与轮分隔完全一致

#### Scenario: payload 不注入 HTML

- **WHEN** 某条事件 payload 的 `detail` 含 `<img src=x onerror=...>`
- **THEN** 它作为纯文本显示，DOM 中没有新增 `img` 元素

#### Scenario: 正文里的 HTML 也是字面文本

- **WHEN** 一条 assistant 消息正文含 `<img src=x onerror=alert(1)>` 与 `<script>alert(1)</script>`
- **THEN** 两段都按字面文本显示在消息里，DOM 中没有新增 `img` 或 `script` 元素

#### Scenario: 过程文本仍是纯文本

- **WHEN** 某条 `tool/call` 的参数值含 `**粗体**` 与围栏反引号
- **THEN** 工具行摘录与展开体原样显示这些字符，不渲染成粗体或代码块

### Requirement: 流式正文与思考投影

壳 SHALL 只把 durable `assistant/chunk`（带 `seq`）作为流式增量来源，MUST NOT 渲染 ephemeral `model/delta` / `reasoning/delta` 或无 `id` 的 chunk 帧。`text-delta` / `reasoning-delta` SHALL 按 `(step_id, block_index)` 分别累积到正文缓冲与思考缓冲；`block-start` SHALL 为该 block 建立空缓冲，`block-end` SHALL 结束该 block 的流式态；`tool-call-delta` SHALL 只用于「规划中」相位判断，MUST NOT 生成工具卡。`model/response` 到达时，壳 SHALL 用其 `blocks` 的文本原子替换同一步的流式缓冲，并 MUST 保证同一段文字最终只出现一次（流式缓冲与定稿消息不得并存）。`model/response.interrupted === true` SHALL 把该条 assistant 消息标记为「被打断」并保留已定稿内容。`model/attempt` 的 `partial_blocks` SHALL 作为临时 interrupted 内容显示；同一 `step_id` 的下一次 `model/attempt` 或定稿到达时 SHALL 移除该临时内容。重连或刷新后，壳 SHALL 能仅凭 durable 回放重建相同正文与思考，MUST NOT 依赖 ephemeral 帧。

#### Scenario: 流式增量逐段出现

- **WHEN** 同一 `step_id` 依次收到 `block-start(kind=text)`、两条 `text-delta` 与 `block-end`
- **THEN** 画布正文在 `model/response` 前显示两段拼接文本，且不出现第二份副本

#### Scenario: 定稿替换而非追加

- **WHEN** 流式缓冲为「你好，世」后收到含「你好，世界」的 `model/response`
- **THEN** 画布只显示一条「你好，世界」，不出现「你好，世你好，世界」

#### Scenario: 重连补过程

- **WHEN** 直播在收到若干 `assistant/chunk` 后断开并按游标重连
- **THEN** 重连回放的 chunk 让正文恢复到断线前的文本，刷新后仍相同

#### Scenario: 取消保留已流出内容

- **WHEN** 一轮已流出部分正文后 `POST /cancel` 成功，日志写入 `model/response(interrupted: true)`
- **THEN** 画布保留该部分正文并显示「被打断」，不清空该轮

#### Scenario: attempt 的部分内容

- **WHEN** 某步写入 `model/attempt(status="error", partial_blocks=[...])` 后重试
- **THEN** 重试前显示带 interrupted 标记的部分内容，下一次尝试到达时不与最终回答重复

### Requirement: 过程状态行与轮完成折叠

壳 SHALL 以**轮**为过程分组的边界：每条 `turn/start` 产生一个轮级父行（`turn-group`），该轮其后的思考行、工具行、被打断尝试行、静态「已重试」行 SHALL 作为它的子行按发生顺序渲染；用户消息与助手回答 MUST NOT 属于子行，MUST NOT 被父行折叠；父行 MUST NOT 让消息移位。等待行与重试行 MUST NOT 建成画布子行。画布 MUST NOT 再出现会话级任务头，也 MUST NOT 另起一条独立的状态行：**运行中轮的父行本身就是状态行**，标题取当前相位词，位置在该轮全部内容之后的轮尾（输入坞上方、左对齐、随内容滚动，MUST NOT 吸顶或固定）。会话统计 SHALL 迁到各轮父行的元信息。

每个轮级父行（含运行中的最新一轮）SHALL 默认折叠，并 SHALL 提供唯一 disclosure 展开/收起；展开后 SHALL 只显示子行标题（子行在父行之前按原顺序出现），MUST NOT 顺带展开任何子行。`turn/end` 到达后父行 SHALL 就地收为结束态聚合标题并保持折叠。轮展开状态只存客户端，不写日志；折叠/展开 MUST NOT 改变事件时间线或来源 `seq`；MUST NOT 提供「关闭自动折叠」的用户开关（始终按轮折叠）。

父行标题 SHALL 分两态：运行中取 `derivePhase` 的当前相位词（与「状态行」是同一个元素，MUST NOT 另渲染一条重复状态行）；结束时按该轮实际发生的工具分类聚合——零分类用「已完成分析」，一类用其结束标签，两类用 `A和B`（两个标签都以「已」开头时第二个省略「已」，如 `已执行命令和读取文件`），三类逗号并列，超过三类取前三后加「等」；计数 MUST NOT 出现在标题里。

等首 token 超过 10s SHALL 在 composer 上方状态行追加「仍在等待模型响应」，超过 30s SHALL 提示检查端点与连接；该提示 SHALL 使用 `--fg-muted`，MUST NOT 使用琥珀等语义色。连续 `model/retry` SHALL 在 composer 上方状态行折叠为一条「正在重试（第 n 次）」+ 已等待时长；后续尝试成功后画布 SHALL 由静态「已重试」子行替代，MUST NOT 残留多个重试行。壳 MUST NOT 显示重试倒计时、剩余秒数或 `∞`（`model/retry` 无 delay 与上限字段），MUST NOT 为它们引入第二个计时节点。

时长 SHALL 锚定对应事实在客户端首次可见的时刻（MUST NOT 用日志 `ts`），父行按 `turn`、子行与 composer 状态行按各自 `seq` 重新锚定，向上取整到秒、1s 下限、无前导零；重放或刷新后锚点从客户端首次渲染起算——这是客户端事实，不是日志事实；`document.visibilityState !== 'visible'` 时时钟 MUST NOT 触发重渲染。

#### Scenario: 一轮一个父行

- **WHEN** 同一会话跑完三轮，每轮有工具调用
- **THEN** 画布只有三个 `turn-group` 父行，各自位于本轮全部内容之后的轮尾；不存在会话级任务头，也不存在画布尾部的状态行

#### Scenario: 所有轮默认折叠

- **WHEN** 最新一轮已收到 `model/request` 与 `tool/call`，`turn/end` 未到
- **THEN** 该 `turn-group` 默认折叠（子行不在 DOM），父行仍有唯一 disclosure 可展开；标题带扫光

#### Scenario: 点开父行不解开子行

- **WHEN** 点击任一父行展开
- **THEN** 子行标题出现，但每条工具子行的 `aria-expanded` 仍为 `false` 且无 `role="region"`

#### Scenario: 结束轮折叠且不吞消息

- **WHEN** 一轮收到 `turn/end`
- **THEN** 该轮父行折叠（子行不在 DOM），而该轮的用户消息与助手回答仍在原位置可见

#### Scenario: 等待与重试只在 composer 状态行

- **WHEN** 收到 `model/request` 后尚未收到首个 chunk，或收到 `model/retry`
- **THEN** 画布内没有等待/重试子行；composer 上方状态行显示对应相位与已等待时长，首个 chunk 或成功后换词/退场

#### Scenario: 等待提示不用语义色

- **WHEN** 等首 token 超过 10s
- **THEN** composer 状态行追加的提示为 `--fg-muted` 中性色，不是琥珀

#### Scenario: 重试不编倒计时

- **WHEN** 同一步连续收到两条 `model/retry` 后成功
- **THEN** composer 状态行只有一条重试相位，文案含「正在重试（第 n 次）」与已等待时长，无倒计时与 `∞`；成功后该轮出现静态「已重试」子行

#### Scenario: 轮收尾后状态退场

- **WHEN** 一轮在等首 token 时被 `POST /cancel` 打断，`turn/end` 到达
- **THEN** composer 状态行立刻消失，该轮父行折叠为结束态标题，MUST NOT 残留「正在等待模型响应」

#### Scenario: 压缩行不随折叠消失

- **WHEN** 折叠态下某轮含 `error/fence` 与 `compaction/summary`
- **THEN** 压缩 checkpoint 行仍可见（它是画布行，不属于轮的子行）；围栏卡随其工具子行折叠，展开该轮后紧跟在该工具卡之后出现，MUST NOT 飘到画布末尾

### Requirement: 滚动跟随与回到最新

壳 SHALL 在用户位于画布底部时跟随新的流式增量、工具行与轮摘要；用户向上滚动离开底部后 MUST NOT 抢滚动条，暂停跟随。暂停且有屏外新内容时 SHALL 在右下显示「↓ 回到最新」与未读计数；点击 SHALL 平滑回到底部并恢复跟随。流式结束 MUST NOT 强制拉回。未读计数以「暂停后新增的可见行」计，回底后清零。

#### Scenario: 上滚不被抢

- **WHEN** 用户向上滚动后新的 `text-delta` 到达
- **THEN** 视口保持不动，出现「↓ 回到最新」与未读计数

#### Scenario: 回底恢复跟随

- **WHEN** 用户点击「↓ 回到最新」
- **THEN** 画布平滑滚到底部，未读计数清零，后续增量继续跟随

### Requirement: 取消、跨会话草稿与命令面板

Composer SHALL 在会话 `running` 时显示停止按钮，点击走 `POST /api/sessions/{id}/cancel`：`202 {cancelled: true}` 后显示取消中，`200 {cancelled: false}` 时恢复空闲姿态；MUST NOT 在轨迹回放 / 审批或问答接管 / 子代理子会话期间提供发送；会话 `ended` SHALL 仍提供发送，发送前自动续接（见「已结束会话打开即自动恢复」）。草稿 SHALL 按会话保存在客户端 store，切换会话或审批/问答接管后恢复原文本与光标；发送成功后焦点留在 composer（清空但不 blur）。

输入以 `/` 开头且不是空白时 SHALL 打开命令面板，数据源为 `GET /api/commands?session_id=<id>`，只列宿主目录中的命令（名称 + 描述）。选中命令 SHALL 在 composer 插入 `/<name> ` 并保持焦点；按 Enter 时，若首 token 命中目录内命令，壳 SHALL 走 `POST /api/sessions/{id}/commands`（`name` + 剩余文本作 `arguments`），`202` 按排队消息处理、`200` 显示命令输出；若首 token 不在目录内，壳 MUST NOT 发送该行，SHALL 显示「未知命令」并保留草稿。普通文本 Enter 仍走 `POST /messages`；Shift+Enter 换行。

#### Scenario: 取消在跑的一轮

- **WHEN** 会话运行中点击停止
- **THEN** 发出 `POST /cancel`，返回 202 后显示「正在取消」，durable `turn/end` 到达后恢复空闲

#### Scenario: 草稿跨会话保留

- **WHEN** 在会话 A 输入草稿后切到 B 再切回 A
- **THEN** A 的草稿仍在，光标位置不重置

#### Scenario: 审批接管后恢复

- **WHEN** composer 有草稿时 `approval/request` 接管，随后批准
- **THEN** durable `approval/response` 到达后 composer 恢复原草稿与焦点

#### Scenario: 命令面板执行

- **WHEN** 输入 `/`，选中目录中的 `help` 并回车
- **THEN** 壳发出 `POST /api/sessions/{id}/commands`（`name: "help"`），不发出 `POST /messages`，并显示命令输出

#### Scenario: 未知斜杠不静默降级

- **WHEN** 输入 `/not-a-command` 并回车
- **THEN** 不发任何请求，显示「未知命令」，草稿仍在

#### Scenario: 空白与排队不丢草稿

- **WHEN** 输入只有空白按 Enter，或发送时收到 `409 SESSION_BUSY`
- **THEN** 空白不发；409 时显示「上一条还在跑」且草稿保留

### Requirement: 工具卡片与详情

壳 SHALL 从 `tool/call` + `tool/result` + `tool/cancelled` 投影工具卡，生命周期四态（运行中 / 成功 / 失败 / 取消）只来自这三类 durable 事件。卡片 SHALL 使用统一纯模型并归入渲染意图：`bash` → terminal、`read` → read、`write` / `edit` → diff、`memory`/`grep`/`glob` → search、未注册工具名 → generic。折叠行 SHALL 给图标、工具名与人话摘要：运行中 `bash` = 「正在运行命令 · bash · {首行}」、`read` = 「正在读取文件 · read · {路径}」；成功 `bash` = 「已执行命令 · bash」、`read` = 「已读取文件 · read」、`write`/`edit` = 「已编辑 N 个文件 · {工具名}」；失败 = 「命令执行失败 · bash」/「编辑失败 N 个文件 · {工具名}」，失败卡与成功卡同高同密度。展开 SHALL 显示工具名、参数摘要、`tool/call.arguments` 全文与 `tool/result.content` 全文；`tool/result.outcome !== "OK"` SHALL 显示失败色，`tool/cancelled` SHALL 显示取消戳。工具名 MUST NOT 从卡片中消失（折叠行保留，展开体与来源仍可指认）。

每张卡 SHALL 有一个独立的「详情」按钮，点击在右栏打开工具详情，含四个 tab：Summary（人话摘要）、Payload（`tool/call.arguments`）、Result（`tool/result.outcome` + `content` + meta）、Timing（该 `step_id` 的 `step/start.ts` → `step/end.ts` 时长；未结束显示「进行中」）。S1 MUST NOT 显示 Schema tab（无工具描述协议来源）。右栏由独立按钮打开，点击摘要/chevron 只做行内展开。

#### Scenario: 每种工具都有渲染样例

- **WHEN** 依次回放 `bash`、`read`、`write`、`edit`、`grep`、`memory`、`goal`、`todo`、`ask_user`、`subagent`、未注册工具的 `tool/call` + `tool/result`
- **THEN** 每种至少渲染一张卡，未注册工具落通用卡，均不崩溃

#### Scenario: 失败同等可见

- **WHEN** `tool/result.outcome` 为非 `OK`（如 `PATH_NOT_FOUND`）
- **THEN** 卡片显示失败文案与失败色，高度与成功卡一致，结果全文可展开

#### Scenario: 取消戳

- **WHEN** 同一 `tool_call_id` 先有 `tool/call` 后有 `tool/cancelled`
- **THEN** 卡片显示取消态，不显示为成功

#### Scenario: 详情四 tab

- **WHEN** 点击某工具卡的「详情」按钮
- **THEN** 右栏显示 Summary / Payload / Result / Timing 四个 tab，且没有可编辑控件

#### Scenario: 工具名不消失

- **WHEN** 同上任一工具在运行中与定稿后各渲染一次
- **THEN** 折叠行文本都含该工具名，且 `data-name` 恒为工具名

### Requirement: 审批与问答接管 composer

`approval/request` 到达时，壳 SHALL 用审批条原位替换 composer 输入区（不新增画布占位卡）：显示被审工具名、命令或路径参数、理由标题与一次性 [批准] / [拒绝]；画布内对应工具卡 SHALL 只盖状态戳。点批准/拒绝 SHALL 走 `POST /api/sessions/{id}/approvals/{tool_call_id}`（`decision: "approve" | "deny"`）。宿主受理（2xx）SHALL 立刻收起接管条、恢复 composer 与原草稿，并让 composer 上方状态行从「等待你的审批」落回当前相位；durable `approval/response` 到达后 SHALL 以它定稿工具卡。MUST NOT 要求人点两次才生效，也 MUST NOT 在 `approval/response` 落盘前继续显示审批条。提交返回 `404`（其它客户端已裁决）时 MUST NOT 弹错误横幅，SHALL 让接管条优雅退场并以 durable 应答为准；提交失败（非 404）SHALL 保留接管条并显示错误。审批期间 MUST NOT 允许发送普通消息。画布 MUST NOT 为此渲染状态行或子行：待决相位只出现在 composer 上方状态行与接管条里。

#### Scenario: 一次点击即受理

- **WHEN** 审批条显示时点击一次批准，宿主返回 202，此时 `approval/response` 尚未落盘
- **THEN** 审批条立即消失、composer 恢复、composer 上方状态行不再显示「等待你的审批」；再次点击无处可点，不发第二次 `POST`

#### Scenario: 失败保留接管条

- **WHEN** 批准请求因网络或 5xx 失败
- **THEN** 审批条仍在原位、显示错误文案，允许重试

#### Scenario: 画布不重复呈现待决

- **WHEN** `approval/request` 或 `question/asked` 待决
- **THEN** 画布内不出现任何状态行或子行，待决相位只在接管条与 composer 上方状态行

### Requirement: 子代理呈现与父会话目录

`subagent` 工具调用 SHALL 渲染为专用工具卡：折叠行显示任务摘要（`tool/call.arguments.task` 首行）、耗时与状态；展开显示 `tool/result.content`（子会话最终文本）或失败原因。子代理会话 MUST NOT 出现在左栏（S0 已定），父会话头 SHALL 提供「子代理」目录：数据来自 `GET /api/sessions` 中 `parent_session_id` 等于当前会话 id 的条目，显示标题与状态，点击 SHALL 打开该子会话的只读查看：只走 `GET /api/sessions/{id}/history/events?from=0`，MUST NOT 对其自动 `POST /resume`、MUST NOT 对其发 `/messages`、`/cancel` 或变更类请求；只读查看只按 `depth > 0` 判定（不依赖 `status`），即使列表条目非 `ended` 也 MUST NOT 走活流或放开发送；只读查看不渲染 `readonly-badge`、`composer-ended` 或 `composer-resume`，composer SHALL 禁用且 placeholder 为「子代理会话（只读查看）」，模型与权限控件同样禁用并给出只读原因。运行中的子会话不在 `/sessions` 中（宿主收尾才登记），目录 MUST NOT 伪造运行中条目；S1 MUST NOT 提供父画布内嵌实时流，也 MUST NOT 从工具事件推断子会话 id。

#### Scenario: 子代理卡显示最终文本

- **WHEN** 回放一次成功的 `subagent` 调用
- **THEN** 卡片折叠行显示任务首行，展开显示 `tool/result.content` 的最终文本

#### Scenario: 目录列出收尾后的子会话

- **WHEN** 当前父会话有两个已收尾子会话
- **THEN** 会话头目录显示两条，点击进入只读查看（只发 `/history/events?from=0`、不发 `/resume`），且左栏仍不列它们

#### Scenario: 运行中子会话不伪造

- **WHEN** 子会话正在运行、尚未登记
- **THEN** 目录不显示它，也不出现「加载中」假行

### Requirement: Todo 计划条

壳 SHALL 把 `todos` 渲染为 composer 上方的计划条。唯一数据源是 durable 事件：`todo/updated` 到达时 SHALL 用其 `items` 整表替换（不合并），`turn/start` SHALL 清空为 `[]`。壳 MUST NOT 依赖 `session/projection` 帧（无 `id`/`seq`，属 ephemeral），MUST NOT 为 Todo 另发 `GET /projections/todos` 请求；只读回放同样只靠 durable 事件重建。空表 SHALL 自动隐藏整条计划条。非空时默认折叠为标题行 + 按状态计数，格式为「{completed} 完成 · {in_progress} 进行中 · {pending} 待办」，计数为 0 的段 MUST NOT 渲染；展开后逐项显示 `id` 与 `text`。

单项状态 SHALL 只用形状与字重区分：`pending` 空心圆环；`in_progress` 旋转指示器且该项文字加一档字重；`completed` 实心勾形且文字 muted、正常字重。MUST NOT 使用绿色勾或删除线；除错误态外 MUST NOT 引入语义色。计划条 MUST NOT 占用画布滚动的 DOM 身份，也 MUST NOT 在轮结束时自动展开全文。

#### Scenario: 空表自隐藏

- **WHEN** 当前轮的 `todos` 为 `[]`
- **THEN** composer 上方不出现计划条，也不留空白占位

#### Scenario: 计数与零段省略

- **WHEN** `todos` 含 1 个 completed、2 个 in_progress、0 个 pending
- **THEN** 折叠头显示 `1 完成 · 2 进行中`，不出现「0 待办」

#### Scenario: 整表替换而非累加

- **WHEN** 先收到含 3 项的 `todo/updated`，再收到含 1 项的 `todo/updated`
- **THEN** 计划条只显示后一份的 1 项，不残留前一份的 2 项

#### Scenario: 回放零投影请求

- **WHEN** 刷新页面并按游标重放，或打开一个已结束会话
- **THEN** 计划条计数与刷新前相同，网络记录里没有 `GET /projections/todos` 请求

### Requirement: Goal 目标区与轮次

壳 SHALL 从最后一条 `goal/updated` 派生当前目标快照（缺 `goal` 键表示没有目标，`null` 表示清除）；右栏 SHALL 提供可折叠的目标摘要条，显示 `objective`、`phase`、`rounds_started/max_rounds` 进度。目标轮次 SHALL 在画布内显示 `[轮 n/cap]` 分隔线，`n` 取该轮 `user/message.source.round`（`source.kind == "goal"`），`cap` 取生成该轮时快照的 `max_rounds`（按 `source.revision` 匹配；找不到当期快照时回落最新值）。壳 MUST NOT 把 `goal/updated` 的 `revision` 当作轮次。`source.kind == "goal"` 的 `user/message` MUST NOT 渲染为用户气泡，也 MUST NOT 把 `<goal_round>…</goal_round>` 正文当普通消息显示；只显示轮次分隔线（可附 objective）。

终态 SHALL 以画布轮末横幅呈现：`phase == "paused"` 显示「目标已暂停」；`phase == "blocked"` 且 `blocked_reason.code == "round-limit"` 显示「已用尽」+ `blocked_reason.message`；`phase == "blocked"` 且 `blocked_reason.code == "model-reported"` 显示「目标已阻塞」+ `blocked_reason.message`；`phase == "complete"` 显示「目标已完成」。MUST NOT 把 `blocked` 渲染成成功，MUST NOT 为进程内 `stalled` 编造 durable 横幅。

#### Scenario: 轮分隔逐轮递增

- **WHEN** 回放一个含 7 个 goal 轮次的会话，各轮 `round` 为 1..7
- **THEN** 画布依次出现 `[轮 1/8]` … `[轮 7/8]`，不跳号、不重复

#### Scenario: 进度取快照而非事件条数

- **WHEN** 同一 `revision` 内 `rounds_started` 从 2 推进到 3
- **THEN** 目标区进度显示 `3/8`，且不因 `revision` 未变而停在 2

#### Scenario: 额度用尽横幅

- **WHEN** `goal/updated` 的 `phase` 为 `blocked` 且 `blocked_reason.code` 为 `round-limit`
- **THEN** 显示「已用尽」与 `rounds_started/max_rounds`，不显示完成态样式

#### Scenario: 清除目标

- **WHEN** 收到 `goal/updated` 且 `goal` 为 `null`
- **THEN** 目标摘要条与轮次进度消失，后续普通轮不显示 `[轮 n/cap]`

#### Scenario: goal 轮不冒充用户消息

- **WHEN** 回放一个 `user/message.source.kind == "goal"` 的目标轮次
- **THEN** 画布只出现 `[轮 n/cap]` 分隔线，不出现用户气泡，也不出现 `<goal_round>` 原文

### Requirement: 文件变更与 Diff

壳 SHALL 只把**完整读取**的成功 `read` 结果作为 before 基线：`tool/call.arguments.offset` 缺省或为 `1`，且结果不含 `(Output capped…)` 截断尾注、单行未被截断。路径键 SHALL 做词法归一（去掉开头的 `./`、折叠重复 `/`）；壳只做词法归一，不复制宿主的 realpath/casefold。只有基线存在时才计算 Diff：`write` 用 `arguments.content` 作为 after；`edit` 在 before 上按 `old_string` → `new_string` 替换，`arguments.replace_all === true` 时替换全部，否则只允许唯一匹配（多处匹配时宿主已返回 `EDIT_TARGET_AMBIGUOUS`，壳 MUST NOT 生成 diff）。工具行 SHALL 对 write/edit 显示该文件的 `+n −n` 行级统计，并展开显示摘要 Diff。

右栏「代码变更」页 SHALL 提供三层视图：本次任务/轮的全部变更文件（路径 + 单文件 `+n −n`）→ 选中文件 → 完整行级 Diff。变更集合只来自 `read` / `write` / `edit` 事件，MUST NOT 把 `bash` 的写入算进统计；页面顶部 SHALL 常驻「bash 修改不计入变更统计」。**没有完整 read 基线时 MUST NOT 伪造 before**：显示「没有读取基线，无法比较」，只看 after 的增行。单文件超过 2000 行时 SHALL 截断并提示「Diff 已截断」，MUST NOT 冻结 UI。Diff MUST NOT 渲染工作区外路径的内容：以 `session/start.workspace` 为根做前缀判定，越界只显示路径。

#### Scenario: write 基于 read 基线

- **WHEN** 先 `read` 同一路径得到 3 行，再 `write` 5 行内容，其中 2 行相同
- **THEN** 行内统计与右栏 Diff 显示相应 `+3 −1`，旧 3 行来自 read 缓存

#### Scenario: 无基线不猜旧文

- **WHEN** 未经 `read` 直接 `write` 一个新路径
- **THEN** Diff 显示「没有读取基线，无法比较」，after 全部按新增行计，不显示任何虚构的删除行

#### Scenario: edit 的 before/after

- **WHEN** 先 `read` 含 `foo` 的文本，再 `edit` 把 `foo` 替换为 `bar`
- **THEN** Diff 中该行显示 `-foo` / `+bar`，未改动行保持不变

#### Scenario: bash 盲区提示

- **WHEN** 一轮里只有 `bash` 写入而没有任何 read/write/edit
- **THEN** 代码变更页为空，但顶部仍显示「bash 修改不计入变更统计」，不显示空白错误页

### Requirement: 围栏教学卡

壳 SHALL 把两类来源渲染为画布内独立教学卡：① `error/fence` 事件（`code ∈ OUTSIDE_WORKSPACE | SANDBOX_DENIES_WRITE | SANDBOX_UNAVAILABLE | APPROVAL_DENIED | APPROVAL_UNAVAILABLE`）；② `tool/result` 的 `outcome ∈ WRITE_WITHOUT_READ | STALE_EDIT`（这两者不落 `error/fence`）。卡片显示 `code`、`path`（缺失时用 `raw_path`）、`detail`。码→文案逐条固定：`OUTSIDE_WORKSPACE`→「只能读写会话工作区内的路径」；`SANDBOX_DENIES_WRITE`→「当前只读档位不允许写」；`SANDBOX_UNAVAILABLE`→「没有可用的受限执行器」；`APPROVAL_DENIED`→「人拒绝了这次操作」；`APPROVAL_UNAVAILABLE`→「问不到人，按拒绝处理」；`WRITE_WITHOUT_READ`→「先 read 再 write/edit」；`STALE_EDIT`→「文件已变，先重新 read」。围栏卡 MUST NOT 替换或隐藏配对的工具卡；同一 `tool_call_id` 的工具卡 SHALL 显示失败态，围栏卡与工具卡可同时存在。围栏卡 MUST NOT 触发全局 `error-row` 横幅。

#### Scenario: 写前必读不落 fence

- **WHEN** `write` 返回 `WRITE_WITHOUT_READ`，日志只有配对的 `tool/result`、没有 `error/fence`
- **THEN** 工具卡失败态保留，旁边出现教学卡并显示「先 read 再 write/edit」

#### Scenario: 越界写

- **WHEN** `write` 被拒并落 `error/fence(code=OUTSIDE_WORKSPACE, raw_path="../x")`
- **THEN** 教学卡显示该路径与「只能读写会话工作区内的路径」，不渲染工作区外文件内容，`data-testid="error-row"` 数量为 0

### Requirement: 工件与文件浏览

`present/artifact` SHALL 渲染为内联工件卡，显示 `title` 与 `path`；点击 SHALL 自动展开右栏并切到「工件」页。工件内容 SHALL 经控制面 `GET /api/sessions/{id}/artifacts/{path}`（携带用户 Bearer，路径按 `/` 分段逐段 `encodeURIComponent`）读取：图片（png/jpg/jpeg/webp/gif）以 object URL 显示并适应面板宽度；Markdown、纯文本、HTML/SVG SHALL 以只读源码呈现（端点统一返回 `text/plain`）；未知扩展名 MUST NOT 渲染源码，只显示「不支持的类型，在终端打开」。MUST NOT 把 HTML/SVG 注入 `innerHTML` 或同源 iframe。已结束会话的工件同样可读（宿主从会话索引取工作区）。

`read` / `write` / `edit` / `present` 的卡片 SHALL 提供「打开文件」，在右栏「文件」页只读显示当前内容；文件页头部显示工作区相对路径，正文等宽、只读，MUST NOT 提供接受/拒绝、回滚或保存按钮。错误文案逐字固定：400→「路径越界」、403→「拒绝访问」、404→「文件不存在」、415→「不支持的类型，在终端打开」；都在右栏内显示，MUST NOT 弹全局错误。

#### Scenario: present 工件可读

- **WHEN** 会话落一条 `present/artifact(path="out/report.md", title="报告")`，该文件存在
- **THEN** 画布出现「报告」卡，点击后右栏工件页显示文件源码，路径与标题一致

#### Scenario: 未知类型降级

- **WHEN** 打开一个扩展名不受支持的工件（端点 415）
- **THEN** 右栏逐字显示「不支持的类型，在终端打开」，不渲染任何源码

#### Scenario: 图片不走 innerHTML

- **WHEN** 工件是 png
- **THEN** 通过鉴权 fetch 得到 blob 并以 object URL 渲染 `<img>`，页面不出现该图片的 data URI 注入到 HTML 元素

#### Scenario: 文件不存在

- **WHEN** 点击一个已被删除的路径
- **THEN** 右栏显示「文件不存在」与该路径，画布与其他面板不受影响

### Requirement: 正文内链

壳 SHALL 只把显式 Markdown 链接 `[text](target)` 识别为可点击链接。`target` 为工作区相对路径（可带 `#L<行号>`）时，点击 SHALL 打开右栏文件页并滚动到该行（行号为 1 起算，`#L10` 即第 10 行）；`target` 不存在时右栏显示「文件不存在」与路径，不弹全局错误。`http(s)` 链接 SHALL 在新标签打开并带 `rel="noopener noreferrer"`；`file://`、`javascript:`、`data:`、`vbscript:`、`blob:` SHALL 不渲染为可点击链接，SHALL 按原文显示。裸路径文本 MUST NOT 自动变成链接。

#### Scenario: 相对路径内链

- **WHEN** 回答包含 `[看这里](docs/a.md#L10)` 且文件存在
- **THEN** 点击后右栏文件页打开 `docs/a.md` 并定位到第 10 行

#### Scenario: 危险协议

- **WHEN** 回答包含 `[x](javascript:alert(1))`
- **THEN** 该文本不渲染为链接，点击不执行脚本

#### Scenario: 脚本与对象 URL 也不成链

- **WHEN** 回答包含 `[v](vbscript:msgbox(1))` 与 `[b](blob:https://x/1)`
- **THEN** 两处都按原文显示，画布内没有对应 `a` 元素

#### Scenario: 外部链接

- **WHEN** 回答包含 `[官网](https://example.com)`
- **THEN** 点击在新标签打开，`rel` 同时含 `noopener` 与 `noreferrer`

### Requirement: `@` 路径提示

composer 在光标前的 token 以 `@` 开头时 SHALL 弹出说明浮层：「输入工作区内相对路径，模型会读取该文件」。提示 SHALL 只做说明与高亮，MUST NOT 发起文件列举请求、MUST NOT 插入补全项；继续输入或按 Escape SHALL 关闭浮层且不清空草稿。

#### Scenario: 输入 @ 只提示

- **WHEN** 用户在空 composer 输入 `@`
- **THEN** 出现说明浮层，网络面板没有新的文件列举/搜索请求

#### Scenario: Escape 关闭保留草稿

- **WHEN** 输入 `@docs/a.md` 后按 Escape
- **THEN** 浮层关闭，composer 仍保留 `@docs/a.md`

### Requirement: 右栏页签与自动展开

右栏 SHALL 默认折叠，提供「文件 / 代码变更 / 工件 / 工具详情」四个页签，目标摘要条位于页签上方并可折叠。点击「打开文件」「查看变更」「工件卡」「工具详情」SHALL 自动展开右栏并切到对应页签；展开状态与选中页按会话持久化（由 `runtime` 层写 localStorage，`stores` MUST NOT 直接访问 localStorage），切换会话 MUST NOT 强行关闭。摘要行/chevron 点击 MUST 只做行内展开，MUST NOT 打开右栏；右栏只由独立按钮或卡片动作打开。S2 MUST NOT 提供拖拽调宽、跨平台快捷键与移动抽屉（S3）。

#### Scenario: 工件卡切页签

- **WHEN** 右栏折叠且用户点击画布工件卡
- **THEN** 右栏展开并选中「工件」页，其他页签内容不被销毁

#### Scenario: 展开状态按会话保存

- **WHEN** 会话 A 展开右栏后切到会话 B，再切回 A
- **THEN** A 的右栏仍为展开，B 保持自己的状态

### Requirement: 记忆注入徽标

壳 SHALL 在会话头显示「记忆」徽标，唯一数据源是 durable `memory/loaded`：**每个 scope 取最新一条**（`removed: true` 表示该 scope 已移除），与内核 `MemoryState` 的可见口径一致，MUST NOT 以「最近一次 `turn/start` 之后」过滤。索引模式（`payload.kind == "index"`）SHALL 从 `payload.content` 中的 `topics/<slug>.md` 链接去重计数 topic 并列出；非索引模式 SHALL 只显示记忆文件名，不显示 topic 数。无可见记录时徽标 MUST NOT 占 DOM；`payload.truncated == true` 时 SHALL 标注「已截断」。同一 scope 被压缩遮蔽后重发的新记录 SHALL 替换旧记录，不累加。壳 MUST NOT 读取当前磁盘记忆文件、MUST NOT 为徽标发起任何新增网络请求（含 `/artifacts` 与 `/projections`）。畸形 payload SHALL 降级为只显示 `scope`，MUST NOT 使画布崩溃。子代理只读查看与恢复失败回退历史（`/history/events`）的徽标结果 SHALL 与直播一致。

#### Scenario: 零注入隐藏

- **WHEN** 会话没有任何 `memory/loaded`
- **THEN** 会话头不出现记忆徽标

#### Scenario: 每 scope 取最新

- **WHEN** 同一 `scope="project"` 先后有两条 `memory/loaded`（第二条是压缩后重发）
- **THEN** 徽标只按第二条计数，不把两条的 topic 相加

#### Scenario: 移除 scope

- **WHEN** 最新 `memory/loaded` 对该 `scope` 带 `removed: true`
- **THEN** 徽标不再列出该 scope

#### Scenario: 多 scope

- **WHEN** 同一会话有 `scope="project"` 与 `scope="user"` 的 `memory/loaded`
- **THEN** 徽标同时列出两个 scope，topic 按各自最新 `content` 计数

#### Scenario: 非索引模式

- **WHEN** `memory/loaded` 没有 `kind="index"`
- **THEN** 徽标显示记忆文件名，不显示 topic 计数

#### Scenario: 坏 payload 不崩溃

- **WHEN** `content` 不是字符串或 `scope` 缺失
- **THEN** 徽标降级显示可用的 scope 或隐藏，画布其余部分正常渲染

### Requirement: 计量、窗口预算与压缩呈现

壳 SHALL 在 composer 区域常驻本会话 token 计量（渲染为输入卡 / 接管条下方的 `usage-bar` 统计行），按内核 `usage` 同口径从 durable `model/response.payload.usage` 聚合：只认带 `step_id` 且有 usage 的响应，同一 `step_id` 后一条**替换**前一条，总量为四桶 `input_uncached` / `cache_read` / `cache_write` / `output` 逐项求和；字段只接受正整数，`input_tokens` 为整数时直接作未缓存输入，否则按 `max(prompt_tokens - cache_read, 0)` 计算；`output_tokens` 缺省或为 0 时取 `completion_tokens`。compaction 的 `model/response` SHALL 计入同一口径：它与所在步共用 `step_id`，按同键后写替换，通常被该步正式响应覆盖；若该步只有压缩响应，则按该步计入。壳内总量与 `minihns usage` 对同一日志的结果 MUST 逐桶相等（误差为 0），**该判据以未触发分页（`projection.foldedTurns == 0`）为前提**；`foldedTurns > 0` 时壳 SHALL 在统计行与账单同时标注「窗口合计 / 已折叠 N 轮」，MUST NOT 声称覆盖整会话，其合计只承诺等于同一已加载前缀按同一规则聚合的结果。无任何 usage 时统计行的计量数值位 SHALL 显示 `—`（`usage-empty`），MUST NOT 估算。

统计行 SHALL 位于输入卡（或接管条）下方、composer 区域最底部，使用 12px `--fg-muted`、`tabular-nums` 文本、`padding: 1px 8px`，按顺序拼接各段（缺失段连分隔符一起省略）：`{轮} 轮 {步} 步`（`usage-turns` / `usage-steps`；轮 = 已加载记录里的 `turn/start` 条数（去重键 `payload.turn_id`；缺该字段时按出现顺序编号，与 `core/metering.ts` 的 `turnUsage` 兜底一致），步 = `collectUsage(records).steps.length`（只计带 usage 的 `model/response`，流式中尚未响应的步不计））、速率（`usage-rate`，口径见下）、`{四桶合计} tok`（`usage-total`）、`缓存 {命中率}%`（`usage-cache-hit`；命中率 = `cache_read / (input_uncached + cache_read + cache_write) × 100`，四舍五入保留 1 位小数；分母为 0 时显示 `0.0%`）、`◷{占用百分比}%`（`usage-occupancy-percent`，`round(ratio × 100)`；`windowOccupancy(records) == null` 时省略）。统计行主体 SHALL 包在 `usage-toggle` 按钮中，点击打开 `UsageBillPanel`；无 usage 时 MUST NOT 渲染 `usage-toggle`（只显示 `—`；流式速率 `…` 仍可显示），MUST NOT 渲染 `usage-folded` 等分页注记。四桶分项数值（`usage-input` / `usage-cache-read` / `usage-cache-write` / `usage-output`，`reasoning > 0` 时 `usage-reasoning`）与窗口占用条（`usage-occupancy` + `reserve-line`）SHALL 在 `UsageBillPanel` 打开后于面板内渲染，锚点名不变；统计行 MUST NOT 渲染占用条或四桶分项。

窗口占用 SHALL 以**最后一条带 `window` 的 `model/request`** 的 `window` 为分母、以同一记录的 `reserve` 为保留线（没有这样的记录时回落 `session/start.payload.window` 与 `reserve`），以最近一次带 usage 的 `model/response` 的 `input_uncached + cache_read + cache_write + output` 为分子（cache 桶属于输入）。占用率 `>80%` 时统计行百分比 `usage-occupancy-percent` SHALL 带 `data-level="amber"` 并用琥珀色；`>95%` SHALL 带 `data-level="red"`、用红色并在其旁渲染 `occupancy-risk`「超窗风险」；`<=80%` 为 `data-level="normal"` 与 `--fg-muted`。缺 `window`、`window <= 0` 或无 usage（`windowOccupancy(records) == null`）时统计行 MUST NOT 渲染占用百分比段、`UsageBillPanel` MUST NOT 渲染占用条。占用百分比元素与 `UsageBillPanel` 内占用条（`usage-occupancy`）的 `title` 都 SHALL 同时给出 `已用 / window / reserve` 三个精确值，MUST NOT 只给前两项。

`compaction/summary` SHALL 渲染为画布中按 `seq` 位置的单条折叠行：`shadowed_range` 是 `{start, end}` 的 seq 闭区间，头行显示区间内 durable 记录条数与 `tokens_before → tokens_after`，展开显示 `summary` 正文；`start`/`end` 非整数或 `start > end` 时 SHALL 显示「已压缩」并禁止展开。该行 MUST NOT 替换其上方的 transcript，也 MUST NOT 随 `turn/end` 的过程区折叠而消失。`error/context`（含 `CONTEXT_WINDOW_EXCEEDED`）SHALL 渲染为红色可解释横幅，显示 `code` 与 `detail`，MUST NOT 再重复渲染为通用错误行。流式速率 SHALL 按 ADR-0063 只在步定稿后用真实 usage 与实测时间差显示；「定稿」指该步已出现任意 `model/response`（无论有无 usage）或 `step/end`，「流式中」指两者都未出现，流式中显示 `…`；composer 常驻区 SHALL 显示**最近一个定稿步**的速率，MUST NOT 显示 `0` 或从字符数估算的值。定稿但无 usage 的步（取消、provider 失败、上下文溢出）SHALL 视为无速率，MUST NOT 让 `…` 残留。当该步 `usage.reasoning_tokens > 0` 且同时存在非空 `reasoning-delta` 与 `text-delta` 的首末时间边界时，SHALL 分列「思考 R tok/s · 正文 T tok/s」：`R = reasoning_tokens ÷ 思考 delta 首末秒差`，`T = max(output - reasoning_tokens, 0) ÷ 正文 delta 首末秒差`；任一条件不满足时 SHALL 只显示单一输出速率 `output ÷ 首末 chunk 秒差`，没有 chunk 时用 `model/request` → `model/response` 的 ts 差（与轨迹页同分母），MUST NOT 用比例拆分伪造正文/思考 token 数。压缩记录 MUST NOT 使整个 `step_id` 被排除在速率之外（内核里压缩与正式响应共用 `step_id`）：只跳过 `purpose == "compaction"` 的记录本身；仅当该 `step_id` 的全部记录都是压缩时才不产出速率。速率是观测值，MUST NOT 参与预算判断。

#### Scenario: 同一步后写替换

- **WHEN** 同一 `step_id` 先后有 usage `output=10` 与 `output=12` 的两条 `model/response`
- **THEN** 该步只计 12，总量不重复累加 10

#### Scenario: 与 CLI 零误差

- **WHEN** 会话未触发分页（`foldedTurns == 0`），对同一份真实日志分别运行 `minihns usage` 与壳内计量
- **THEN** 四桶总量逐项相等，steps 的 `step_id` 集合相同

#### Scenario: 分页后的窗口合计

- **WHEN** 业务事件超过分页阈值、`foldedTurns > 0`
- **THEN** 统计行与账单一同标注「窗口合计 / 已折叠 N 轮」，不出现「本会话全量」措辞；合计等于当前已加载记录的聚合

#### Scenario: 缺 usage 不猜

- **WHEN** 会话尚无带 usage 的 `model/response`
- **THEN** 统计行计量数值位显示 `—`（`usage-empty`）；不渲染 `usage-turns` / `usage-steps` / `usage-total` / `usage-cache-hit` / `usage-occupancy-percent` 与 `usage-toggle`，也不渲染 `usage-occupancy`

#### Scenario: 窗口阈值

- **WHEN** 最近一次 usage 的分子占 `window` 的 81% 与 96%
- **THEN** 前者 `usage-occupancy-percent` 为 `data-level="amber"` 且用琥珀色；后者为 `data-level="red"`、用红色并显示 `occupancy-risk`「超窗风险」；打开账单后 `usage-occupancy` 的 `data-level` 对应、`reserve-line` 位置为 `reserve/window`，占用条与百分比的 `title` 都含 `已用 / window / reserve` 三个值

#### Scenario: 速率分列

- **WHEN** 某定稿步 `usage.output=10`、`reasoning_tokens=4`，思考 delta 跨 1s、正文 delta 跨 2s
- **THEN** composer 统计行的 `usage-rate` 显示「思考 4 tok/s · 正文 3 tok/s」，总量仍只按 `output=10` 计一次

#### Scenario: 速率缺边界不分列

- **WHEN** 该步没有 `reasoning_tokens`，或只有正文 delta 没有思考 delta
- **THEN** composer 只显示一个输出速率，不出现「思考」字样

#### Scenario: 流式中显示省略号

- **WHEN** 新一步已见 `model/request` 或 delta，但既无 `model/response` 也无 `step/end`
- **THEN** 速率位显示 `…`，不沿用上一步的数字，也不显示 `0 tok/s`

#### Scenario: 取消后省略号收敛

- **WHEN** 一步在流式中被取消，收尾写出无 usage 的 `model/response`，或 provider 失败只写 `step/end`
- **THEN** 速率位不再显示 `…`，也不显示 `0 tok/s`，而是无速率（不渲染）

#### Scenario: 压缩发生的步仍可算速率

- **WHEN** 某步装配时先发生压缩（同 `step_id` 的 `purpose=compaction` 请求/响应），随后该步正常流式并定稿 `output=20`
- **THEN** 该步速率按 `output=20` 正常显示；压缩记录不使整个 `step_id` 被排除

#### Scenario: 压缩行不替换 transcript

- **WHEN** 收到 `compaction/summary {shadowed_range: {start: 10, end: 19}, tokens_before: 1000, tokens_after: 220, summary: "…"}`
- **THEN** 画布在该 seq 位置出现一条折叠行，头行显示区间内 10 条 durable 记录与 `1000 → 220 token`；展开显示摘要；`seq < 10` 的消息仍全部可见，轮末折叠后该行仍在

#### Scenario: 压缩区间非法

- **WHEN** `shadowed_range` 不是 `{start:int,end:int}` 或 `start > end`
- **THEN** 显示「已压缩」且禁止展开，画布不崩溃

#### Scenario: 上下文超窗横幅

- **WHEN** 收到 `error/context` 且 `code` 为 `CONTEXT_WINDOW_EXCEEDED`
- **THEN** 显示红色横幅「上下文超出窗口预算」与 `detail`，通用 `error-row` 数量为 0

#### Scenario: 切换模型后占用条换分母

- **WHEN** 会话从 `window=128000` 的模型切到 `window=32000` 的模型并跑完一轮
- **THEN** 账单内 `usage-occupancy` 的分母是 32000、`reserve-line` 取新 `reserve`；统计行 `usage-occupancy-percent` 与两处 `title` 的「已用 / window / reserve」三项都按新窗口，不出现旧窗口的占用率

#### Scenario: 统计行形态与四桶迁移

- **WHEN** 打开一个有 usage 与 window 的会话
- **THEN** 统计行位于输入卡下方且含 `{轮} 轮 {步} 步`、`{四桶合计} tok`、`缓存 {x.x}%`、`◷{占用}%` 文本，统计行内不存在 `usage-occupancy` 与 `usage-input` / `usage-cache-read` / `usage-cache-write` / `usage-output`；点击 `usage-toggle` 打开 `usage-bill` 后出现四桶锚点（值等于 `collectUsage(records)` 的四桶合计）与 `usage-occupancy`（含 `data-level` / `data-ratio` / `title` 三元组）、`reserve-line`

### Requirement: 用量账单与 CSV 导出

壳 SHALL 从 composer 计量条提供「用量账单」面板，显示**已加载窗口**的总量、按轮汇总与按步明细；数据源只能是 durable `model/response.payload.usage`，MUST NOT 发起网络请求、MUST NOT 读取磁盘。

按轮汇总 SHALL 以 `turn/start` 为轮边界，把该轮 seq 区间内全部带 usage 的 `model/response` 按 `step_id` 归入该步所在轮，同 `step_id` 后一条替换前一条（与内核 `collect_usage` 同构）。压缩响应与所在步共用 `step_id`，因此通常被该步正式响应覆盖；若该步只有压缩响应，则按该步计入一次。轮合计 SHALL 等于其已报告步骤之和；轮内任一 `step/start` 缺 usage 时 SHALL 标注「不完整」，但 MUST NOT 为凑完整而隐藏已报告步骤或改总数。没有 `step/start` 的轮 MUST NOT 进入账单；`step_id` 没有对应 `step/start` 的响应 SHALL 跳过。

CSV 导出 SHALL 在客户端生成（`Blob` + `URL.createObjectURL`）并下载，带 UTF-8 BOM，列固定为 `scope,id,index,input_uncached,cache_read,cache_write,output,reasoning`；行序为每步、每轮、总计，步行的 `index` 为全局步序 1..n、轮行为轮序号、总计行为空；总计行 SHALL 取全部步行之和（与 `minihns usage` 同源），畸形日志中无 `step/start` 的孤步只出现在步行与总计、MUST NOT 强行归轮。`id` 含逗号、引号或换行时 SHALL 按 RFC 4180 转义。导出 MUST NOT 包含原始事件、`summary` 正文或任何日志下载能力；MUST NOT 发起网络请求。

原始事件日志导出 SHALL 由账单面板的独立按钮触发，经既有 `GET /sessions/{id}/history/events?from=0` 全量重建 durable 事件，按 seq 升序逐条序列化为 JSONL（UTF-8 无 BOM，行 = `JSON.stringify(record)`），文件名 `events-<sessionId 前 8 位>-<yyyymmdd>.jsonl`。该导出 SHALL 使用全量历史端点而不是壳内已加载窗口，MUST NOT 新增 host 端点、MUST NOT 读宿主文件、MUST NOT 打包附件、MUST NOT 提供「复制全文」按钮；失败时 SHALL 显示错误与重试且 MUST NOT 下载半截文件，MUST NOT 影响当前活流、游标或回放状态。面板 SHALL 在按钮旁标注导出内容含完整事件 payload。

统计口径 SHALL 是**当前已加载窗口**。当 `projection.foldedTurns > 0` 时，面板与计量条 SHALL 标注「窗口合计 / 已折叠 N 轮」，MUST NOT 声称覆盖整会话；`foldedTurns == 0` 时总量 SHALL 与 `minihns usage` 逐桶相等。回放中 SHALL 只统计游标前缀，与 composer 计量同口径。

#### Scenario: 按轮汇总等于成员步之和

- **WHEN** 会话未触发分页，有 2 轮：第 1 轮 2 步 usage 各为 `input_uncached=10/20, output=3/4`，第 2 轮 1 步 `input_uncached=5, output=6`
- **THEN** 第 1 轮显示 `input_uncached=30, output=7`，第 2 轮显示 `5 / 6`，总计 `35 / 13`，与 `minihns usage` 同日志逐桶相等

#### Scenario: 不完整轮

- **WHEN** 某轮有 2 个 `step/start`，只有 1 个 `model/response` 带 usage
- **THEN** 该轮显示已报告那一步的合计并带「不完整」标记，不显示 0 或伪造缺失步

#### Scenario: 压缩响应归属

- **WHEN** 某步先写 `purpose="compaction"` 的响应，随后同一 `step_id` 写出正式响应
- **THEN** 该步只按正式响应计一次，压缩那笔不额外加进轮合计或总计；该轮步数不变

#### Scenario: 只有压缩响应的步

- **WHEN** 压缩后本步请求失败，该 `step_id` 只有压缩响应
- **THEN** 这笔 usage 按该步计入轮合计与总计一次，与 `minihns usage` 相等

#### Scenario: CSV 内容与零网络

- **WHEN** 对 2 轮 3 步的会话点「导出 CSV」
- **THEN** 下载内容以 BOM 开头，首行是固定八列表头，数据行数为 3（步）+ 2（轮）+ 1（总计）；`fetch`/`XMLHttpRequest` 调用数为 0；内容不含 `session/start` 等原始事件 JSON

#### Scenario: 折叠轮次披露

- **WHEN** `foldedTurns > 0`
- **THEN** 计量条显示「窗口合计」、面板显示「已折叠 N 轮」，合计只覆盖当前记录；不出现「本会话全量」措辞

#### Scenario: 原始事件日志导出

- **WHEN** 在账单面板点「导出事件日志」
- **THEN** 壳请求 `/sessions/{id}/history/events?from=0`，下载的 JSONL 行数等于该会话全部 durable 事件数、按 seq 升序、行内容含完整 `payload`；分页阈值不影响行数

#### Scenario: 日志导出失败

- **WHEN** 历史端点返回非 2xx 或流在 `stream/end` 前中断
- **THEN** 面板显示错误与重试入口，不生成下载文件；当前会话的活流、游标与回放状态不变

#### Scenario: 回放口径一致

- **WHEN** 回放游标停在某一 seq
- **THEN** 面板合计与 composer 计量都只统计 `seq <= 游标` 的 `model/response`

### Requirement: 轨迹导航与回放

壳 SHALL 在会话体提供「轨迹」视图页签（保留既有「对话 / 事件」）。轨迹 SHALL 按 durable 事件把记录分为 Turn 与 Step 两层：`turn/start` 开新 Turn，`turn/end` 收口；非 compaction 的 `model/request` 开新 Step；该步的 `model/response`、`tool/call`、`tool/result` 归入对应 Step。事务性 `model/request(purpose="compaction")` SHALL 不新增 Step。轨迹 SHALL 显示指标 chips：总时长（首末 durable `ts` 差）、轮数、步数、工具调用数，计数 SHALL 与回放口径一致。每条记录 SHALL 带可见角色标签：`session/start` 为 SYSTEM，注入类用户消息（`memory/loaded`、`workspace-instructions`、`skill-catalog`）为 CONTEXT，普通用户消息为 USER，`model/response` 为 ASSISTANT，工具事件为 TOOL；不同角色 SHALL 有可见的颜色或底纹区分（PRD 点名的 SYSTEM/CONTEXT/USER/ASSISTANT/TOOL 着色流）。工具行 SHALL 内联 `tool/call` 参数 JSON 与 `tool/result` 摘要，点击 SHALL 打开右栏工具详情。未知或畸形 payload MUST NOT 使轨迹崩溃。

轨迹 SHALL 提供「重放」：按 `seq` 前缀在画布上动画重演已加载的 durable 记录，速度可选 1x / 2x / 4x；节拍 SHALL 落在非 chunk 记录上，`assistant/chunk` 随所在前缀一起显示。回放 MUST 只做客户端重投影，MUST NOT 发请求、MUST NOT 移动连接游标、MUST NOT 写日志。回放期间 composer SHALL 禁用并说明原因；切换会话或离开视图 SHALL 先停止回放并清除定时器。停止或结束后 SHALL 立即恢复完整投影与实时尾部，期间到达的 live 帧 MUST NOT 丢失。

#### Scenario: 轮与步分组

- **WHEN** 回放一个含 2 轮、每轮 2 个模型步与 3 次工具调用的会话
- **THEN** 轨迹显示 2 个 Turn、4 个 Step、工具调用 chip 为 3，总时长等于首末记录时间差

#### Scenario: 角色着色

- **WHEN** 轨迹同时含 `session/start`、`memory/loaded`、普通 `user/message`、`model/response` 与 `tool/call`
- **THEN** 五行分别显示 SYSTEM / CONTEXT / USER / ASSISTANT / TOOL 标签，且标签样式互不相同

#### Scenario: 工具参数到结果

- **WHEN** 点击轨迹中一次 `tool/call(bash)` 行
- **THEN** 右栏打开该 `tool_call_id` 的工具详情，轨迹内联显示参数 JSON 与结果摘要

#### Scenario: 回放前缀推进

- **WHEN** 点击「重放」并选择 2x
- **THEN** 画布按 seq 逐段增加已显示记录，不一次性跳到末尾，且期间零新增网络请求

#### Scenario: 回放恢复不丢 live

- **WHEN** 回放进行中到达新的 durable 帧，随后停止回放
- **THEN** 画布恢复到包含该新帧的最新尾部，记录无丢失、无重复

#### Scenario: 切换会话停回放

- **WHEN** 回放进行中切换会话或离开轨迹视图
- **THEN** 回放停止，之后不再有待触发的回放 tick，也不影响新会话

#### Scenario: 只读查看的会话可回放

- **WHEN** 打开一个子代理只读查看的已结束子会话（或自动恢复失败的会话）并进入轨迹页
- **THEN** 轨迹与重放可用；进入重放期间零新增请求，只读查看也不发送 `/messages`、`/cancel` 或审批问答请求

### Requirement: 设置面板与主题

壳 SHALL 在左栏标题行的「设置」图标按钮（`data-testid="settings-open"`，`gear`）提供设置入口，打开**居中浮窗**（`data-testid="settings-dialog"`：`role="dialog"` + `aria-modal="true"` + `aria-labelledby="settings-title"`）：浮窗语义（`role` / `aria-modal` / `aria-labelledby`）、覆盖整个视口且半透明黑底 + 背景模糊（computed `backdrop-filter` 不为 `none`）的遮罩、Esc、点击遮罩、右上角唯一的关闭图标按钮（`data-testid="dialog-close"`，`aria-label` 与 `title` 为「关闭」）、焦点陷阱、打开入焦与关闭回焦 SHALL 全部由统一的 `Dialog` 外壳拥有；壳内使用 `Dialog` 的浮窗（设置、启动引导、新建分组、完全访问风险确认）SHALL 共用同一套 `Dialog` 外壳与语义。内容面（含 `data-testid="settings-panel"`）MUST NOT 再挂 `role="dialog"` / `aria-modal` / `aria-labelledby`、MUST NOT 自带关闭图标按钮（表单动作按钮「取消」「确认」不算关闭控件、保留既有行为）、MUST NOT 再套第二层外框 / 底色 / 外内距（根节点四边 padding 为 0）。打开时焦点 SHALL 落在 `dialog-close`，关闭后 SHALL 还给 `settings-open`；Tab SHALL 在浮窗内首尾回绕，MUST NOT 跑出到侧栏或画布；内容超出时 SHALL 在浮窗内部滚动。打开与关闭 MUST NOT 改变左栏的高度、`scrollHeight` 或 `scrollTop`。浮窗 SHALL 只保留**长期配置**四组：模型服务（宿主侧 provider 列表：每条显示名称、端点与模型与「已保存 token / 未保存 token」，可编辑、删除、设为默认、新增；编辑与新增复用启动引导的两模式表单；token 不回显，编辑时留空即沿用宿主旧值）、新会话默认值（审批预设、workspace；workspace 留空表示宿主按会话自动生成）、对话显示（主题）、通知。设置 MUST NOT 出现某次会话的运行态信息（会话 id / 状态 / `max_sessions` / `queue_depth` / `approval_timeout_seconds` / `features` 等宿主状态），也 MUST NOT 出现环境变量名或任何以密钥值为初值的输入；`api_key_env` 只作为宿主侧兼容字段保留，MUST NOT 在启动引导与设置 UI 里暴露。默认 provider 与应用偏好 SHALL 只存客户端 localStorage，且必须经 `runtime/prefs.ts`，`stores` MUST NOT 直接访问 localStorage；provider 的端点与 token 只存宿主。旧 `settings.profiles` 档案只作为兼容输入保留（会话内模型下拉与 `api_key_env` 口径），读取时 `window` / `reserve` 坏值 SHALL 丢弃该键、保留其余字段，MUST NOT 阻塞加载。设置 MUST NOT 修改 host 启动参数；新建会话 SHALL 引用 `settings.default_provider_id`（没有时回落到旧档案），允许在工作区默认值里逐项覆盖。

主题 SHALL 支持 `system` / `light` / `dark`，默认 `system`；`system` SHALL 通过 `prefers-color-scheme` 解析并在系统变化时实时响应；解析结果 SHALL 施加到根元素（`data-theme` 与 `color-scheme`），且 SHALL 持久化。坏值或缺键 SHALL 回落默认。主题切换 MUST NOT 写会话日志、MUST NOT 发请求。

过程折叠 SHALL 始终按轮生效（结束轮默认折叠、运行轮默认折叠、父行可手动展开），MUST NOT 提供「对话流节点自动折叠」开关；该开关及其存储键 SHALL 从设置面板与偏好中移除。

「显示原始状态码（调试）」默认关闭：关闭时围栏卡 MUST NOT 渲染 `<code>` 状态码块，只讲人话；开启后才在卡内露出 `code`。浅色主题下围栏卡的前景/背景 SHALL 由主题变量给出（`amber` 也走 CSS 变量），正文对比度 MUST NOT 低于中性正文。

#### Scenario: 设置是居中浮窗

- **WHEN** 点击标题行的 `settings-open`
- **THEN** 出现带遮罩的 `role="dialog"` + `aria-modal="true"` 浮窗（`settings-dialog`）；`settings-panel` 位于其内且自身不带 `role` / `aria-modal`；唯一关闭图标控件是 `dialog-close`；焦点落在 `dialog-close`；左栏的 `scrollHeight` 与 `scrollTop` 与打开前相同；按 Esc 后浮窗关闭且焦点回到 `settings-open`

#### Scenario: 单层 dialog 与唯一关闭控件

- **WHEN** 分别打开设置、启动引导、新建分组与完全访问风险确认四个浮窗
- **THEN** 每个浮窗中 `role="dialog"` 节点只有一个且是 `Dialog` 卡片（`settings-dialog` / `start-dialog` / `new-workspace-dialog` / `permission-confirm`），内容面（`settings-panel` / `start-panel` / `new-workspace-panel`）MUST NOT 带 `role="dialog"` 或 `aria-modal`；关闭图标控件只有 `dialog-close` 一个，不存在 `settings-close` 文字按钮（表单动作「取消」「确认」不算关闭控件）

#### Scenario: 遮罩与关闭图标都能关且不发请求

- **WHEN** 点击遮罩，或点浮窗右上角的 `dialog-close`
- **THEN** 浮窗关闭，网络里没有 `GET /health` 之外的新请求，`localStorage` 里的偏好与关闭前相同；内容面的「取消」动作仍按其既有行为关窗（不算关闭控件）

#### Scenario: Tab 不跑出浮窗

- **WHEN** 设置浮窗打开时连续按 Tab
- **THEN** 焦点在浮窗内首尾回绕，不落到侧栏按钮或画布输入框

#### Scenario: token 不回显

- **WHEN** 打开设置面板，或点某条 provider 的「编辑」
- **THEN** 收起态没有任何密码输入；编辑态的 token 输入为空且占位文案说明「已保存密钥，留空则继续使用」；`GET /api/providers` 只回 `has_token`，localStorage 与页面正文里都没有 token 值

#### Scenario: 单入口新建请求体引用默认 provider

- **WHEN** 设置里的默认 provider 是宿主侧的一条记录，且没有选中工作区
- **THEN** 点 `new-session-open` 发出的请求体带该记录的 `provider_id`，MUST NOT 带 `provider` / `model` / `base_url` / `api_key_env` 原始字段，不弹任何表单

#### Scenario: 跟随系统

- **WHEN** 主题为 `system` 且系统配色在浅色与深色间切换
- **THEN** 根元素 `data-theme` 与 `color-scheme` 同步变化，无需刷新

#### Scenario: 主题持久化

- **WHEN** 选择「深色」后刷新页面
- **THEN** 页面仍为深色，且未发出任何与主题相关的请求

#### Scenario: 没有自动折叠开关

- **WHEN** 打开设置面板的「对话显示」组
- **THEN** 只有主题选项，没有「对话流节点自动折叠」开关；localStorage 里不存在该偏好键

#### Scenario: 设置不含会话运行态

- **WHEN** 打开设置面板并遍历内容
- **THEN** 没有会话 id / 状态、`max_sessions`、`queue_depth`、`approval_timeout_seconds`、`features` 等宿主或会话运行态信息；只有模型服务、新会话默认值、对话显示与通知四组长期配置

### Requirement: 首次启动的 provider 引导

壳 SHALL 在**首次启动**且宿主 `GET /api/providers` 为空、localStorage 也没有旧的 `api_key_env` 档案时先渲染 `start-dialog`（`role="dialog"` + `aria-modal="true"` + `aria-labelledby="start-title"`）：没有访问令牌时 SHALL 在 `app-start` 的静态应用骨架上显示引导，MUST NOT 先显示 `token-modal`，也 MUST NOT 让两个浮窗同时出现；此时宿主访问令牌 SHALL 在同一张卡片内补（`provider-host-token`），MUST NOT 叠第二个窗口。只有引导关闭后仍无令牌时才 SHALL 显示 `token-modal`。有令牌且列表加载完成、没有任何会话时，SHALL 在 `app-ready` 之上渲染同一引导。静态骨架 SHALL 按真实三栏（侧栏 / 画布 / 右栏）铺满视口，侧栏标题行高度与真壳相同，MUST NOT 因骨架宽度或行高与真壳不同而在引导关闭时跳变。背景 SHALL 沿用既有 `Dialog` 的压暗 + 背景模糊遮罩，MUST NOT 把首屏做成白底整页表单。

引导 SHALL 提供两套**互斥**模式（`provider-mode-preset` / `provider-mode-custom`）：**预设**只收 token（`provider-token`）与预设（`provider-preset`：DeepSeek / OpenAI / OpenRouter），`base_url` 写死为官方地址，界面 MUST NOT 提供可编辑的 base_url / model / 环境变量名（`provider-endpoint` 只展示端点）；**自定义**收 `base_url` / `model` / `token`（本地端点可空）/ `proxy`。切换模式 SHALL 清空另一侧已填的值；切换预设 SHALL 清空已填 token（端点跟着换，旧 token 不得留下）。token SHALL 以 `type="password"` 只提交给宿主，MUST NOT 写 localStorage、MUST NOT 回显、MUST NOT 进日志或 URL。折叠的「高级」（`provider-advanced-toggle`）SHALL 用内联 SVG chevron（16px、`stroke-width` 1.5、`aria-expanded` 同步、展开时 100ms 旋转 90°），只放 `proxy`。MUST NOT 出现 `session_id` 输入。关闭图标 SHALL 是 24×24、radius 8 的纯图标按钮，hover 有底色、键盘 focus 有 2px 描边。

提交 SHALL 先 `POST /api/providers` 保存 provider：预设模式缺 token、自定义模式缺 `base_url` / `model` 时 MUST NOT 提交，并在 `provider-error` 说明。保存失败 SHALL 在 `provider-error` 显示宿主错误信封里的 `detail`（去掉 `CODE:` 前缀），MUST NOT 只写「保存失败」或把错误码原样丢给用户。保存成功后 SHALL 用返回的 `id` 调 `POST /api/providers/{id}/models`：成功时在 `provider-models` 列出端点返回的模型（`provider-models-source` 说明来源 `remote`），失败 SHALL 回落静态列表并把原因写进 `provider-models-detail`，MUST NOT 阻断保存。人选完模型后 SHALL 调 `POST /api/providers/{id}/default` 设为默认、把 `provider_id` 写进 `settings.default_provider_id` 并关闭引导；此后启动 MUST NOT 再显示引导，设置面板可继续修改。点「稍后」或关闭图标 SHALL 仅关闭本次引导，MUST NOT 写设置；关闭后的空壳 SHALL 保留轻量的「配置模型服务」入口（`configure-provider`），点击复用同一张引导。宿主有 provider 记录而壳 localStorage 没有 `default_provider_id` 时，壳 SHALL 在 `loadProviders` 吸收宿主的默认 id；没有可用 provider 导致创建被宿主以 `--provider mock 需要 --fixture` 拒绝时，`create-error` SHALL 显示可读的配置引导，MUST NOT 原样显示该技术错误。

#### Scenario: 首次启动显示引导

- **WHEN** 首次打开壳、宿主没有任何 provider、localStorage 也没有旧档案
- **THEN** `start-dialog` 可见，默认预设是 DeepSeek 且只收 token；没有 session id 输入、没有 `api_key_env` 输入

#### Scenario: 无令牌时引导先于令牌窗

- **WHEN** 首次打开壳、localStorage 没有令牌且宿主没有 provider
- **THEN** `app-start` 上只有 `start-dialog` 可见，`token-modal` 数量为 0；引导里补完宿主令牌后仍在同一张卡片里继续拉模型、选默认模型，两个浮窗不同时存在

#### Scenario: 预设只填 token

- **WHEN** 选 DeepSeek、填 token 并提交
- **THEN** 请求体只有 `mode` / `preset` / `token`（外加可选的 `proxy`），端点取官方地址；模型列表页出现后选一条，`settings.default_provider_id` 指向该 provider，刷新后不再出现引导

#### Scenario: 自定义与预设互斥

- **WHEN** 在预设模式填了 token 后切到自定义，再切回预设
- **THEN** 切过去时 token 清空、出现 `base_url` / `model` 输入；切回来时 `base_url` / `model` 清空，只剩预设与 token

#### Scenario: 预设之间切换清空 token

- **WHEN** 预设选 DeepSeek 并填了 token，再切到 OpenRouter
- **THEN** token 输入为空，`provider-endpoint` 变成 `将连接到 https://openrouter.ai/api/v1`

#### Scenario: 引导关闭后的空壳仍有配置入口

- **WHEN** 点「稍后」关掉首次引导，且壳里仍没有默认 provider
- **THEN** 画布空态出现 `configure-provider`；点它重新出现同一张 `start-dialog`；点 `+` 的失败文案是可读的「还没有配置模型服务…」，不含 `--provider mock 需要 --fixture`

#### Scenario: 模型列表拉不到不阻断保存

- **WHEN** provider 的 `/models` 拉取失败
- **THEN** `provider-models` 仍出现，`provider-models-source` 说明暂未获取到列表、已列出常用模型、`provider-models-detail` 说明原因；人选一条仍可保存

#### Scenario: token 不回显也不落壳

- **WHEN** 完成一次引导保存后查看页面与存储
- **THEN** `GET /api/providers` 只有 `has_token`，localStorage 与页面正文里都没有 token 值；宿主的 0600 文件里有

#### Scenario: 自定义缺项时拒绝

- **WHEN** 切到自定义、`base_url` 或 `model` 为空就提交
- **THEN** 引导不关闭，`provider-error` 说明缺项，宿主里没有新增 provider

### Requirement: 历史会话续聊（resume）

壳 SHALL 在打开 `status === "ended"` 且 `depth === 0` 的会话时自动发起 `POST /sessions/{id}/resume`（无请求体；触发时机与只读态移除见「已结束会话打开即自动恢复」），成功时以响应中的 `SessionEntry` 替换列表条目、状态转 `idle`，并**按与打开 idle 会话完全相同的路径重开连接**（snapshot 基线 → 无游标全量 durable 回放）。壳 MUST NOT 为 resume 特化连接逻辑，MUST NOT 在 resume 成功后继续走 `/history/events`。resume 失败 SHALL 在 `resume-error` 显示明确原因且不得静默：`SESSION_BUSY` → 「会话仍在运行，无法恢复」；`SESSION_NOT_FOUND` → 「宿主里找不到这个会话」；其余 → `${code}: ${detail}`（按 `code` 不按 HTTP 状态码分类）。同一次恢复只能有一个在途请求：`resuming` 期间重入（含连点 `resume-retry`）MUST NOT 发出第二个请求、MUST NOT 改变列表条目状态；`resume-retry` 在 `resuming` 时 `disabled`。切换会话 SHALL 清空上一次的恢复错误与进行中状态。恢复请求的响应到达时，若当前会话已切换到其它会话：成功 SHALL 仍更新列表条目但 MUST NOT 把旧会话的流接回当前画布、MUST NOT 覆盖新会话的 `resuming`；失败 MUST NOT 把 `resumeError` 或 `resuming` 写到新会话。自动恢复失败且当前会话未切走时，壳 SHALL 回退用 `/history/events?from=0` 加载历史（见「已结束会话打开即自动恢复」）；回退期间壳 MUST NOT 自动发起 `/messages`、`/cancel`、审批或问答请求；用户发送 SHALL 由 Composer 触发：先 `POST /resume`，成功后按活会话两段式重开连接并重试一次发送，续接失败只更新 `resume-error`，MUST NOT 禁用 Composer。

#### Scenario: 同进程已结束会话续聊

- **WHEN** 用户打开一个 `ended` 顶层会话，宿主返回 200 `{status: "idle"}`
- **THEN** 该列表项转 `idle`，composer 恢复可输入，随后发送的消息经活流到达画布

#### Scenario: 跨重启索引会话续聊

- **WHEN** 宿主重启后打开一个尾部闭合的磁盘索引会话（重装配成功返回 200）
- **THEN** 壳同上进入活会话；壳不区分「同进程/重装配」

#### Scenario: 续聊后不再只读回放

- **WHEN** resume 返回 200 且壳已重开连接
- **THEN** 壳不再请求 `/history/events`，后续帧来自活会话 `/events`

#### Scenario: 会话仍在运行

- **WHEN** resume 返回 `SESSION_BUSY`
- **THEN** `resume-error` 显示「会话仍在运行，无法恢复」，`resume-retry` 恢复可点；壳不发起活流连接（无 `/events`、无 `/messages`），若该会话历史可用则回退显示历史（见「已结束会话打开即自动恢复」）

#### Scenario: 找不到会话

- **WHEN** resume 返回 `SESSION_NOT_FOUND`
- **THEN** `resume-error` 显示「宿主里找不到这个会话」，不静默；回退历史同样失败时画布为空

#### Scenario: 其它失败码不被误读

- **WHEN** resume 返回 `WORKSPACE_MISSING`（同为 HTTP 409）或未知 code
- **THEN** `resume-error` 显示 `${code}: ${detail}`，MUST NOT 显示「会话仍在运行，无法恢复」；壳按 `code` 而非状态码分类

#### Scenario: 恢复中不重复提交

- **WHEN** 一次 resume 尚未返回时用户再次选中该会话（或尝试点击处于 `disabled` 的 `resume-retry`）
- **THEN** 壳不发起第二个请求、不改变列表条目状态；处于恢复中的 `resume-retry` 保持禁用

#### Scenario: 恢复失败态不越权

- **WHEN** 会话自动恢复失败且未重试成功
- **THEN** composer 保持可输入并显示发送按钮，壳不自动发送任何变更类请求；用户发送 SHALL 先 resume 再重试，失败只更新 `resume-error`

#### Scenario: 等待期间切走会话

- **WHEN** 自动恢复在途时用户切换到另一个会话，随后旧请求返回
- **THEN** 成功时仍以响应 `SessionEntry` 更新列表条目，但 MUST NOT 把旧会话的流接回当前画布、MUST NOT 改写新会话的 `resuming`；失败时 MUST NOT 把 `resumeError` / `resuming` 写到新会话

### Requirement: 历史回放与列表呈现

壳 MUST NOT 在会话头显示「只读回放」徽标（会话头规则见「会话头」）。左栏会话项 SHALL 显示状态点、标题与相对创建时间，MUST NOT 渲染 `turns` 徽标（`session-turns-*` 锚点移除；轮 / 步计数只在打开会话后的 composer 卡下统计行展示，见「会话列表、新建与关闭」）；标题 SHALL 带完整文本的 `title`。首次加载会话列表期间 SHALL 显示加载文案；刷新失败 SHALL 保留已渲染列表（现有行为）。状态点 SHALL 按「会话列表、新建与关闭」的分类（待决交互 ＞ 运行中 ＞ 空闲/已结束）呈现：当前会话可由 durable 投影判待决，非当前会话 MUST NOT 伪造或推断待决态。

#### Scenario: 不渲染只读徽标

- **WHEN** 选中一个 `status === "ended"` 的会话
- **THEN** 会话头不出现 `readonly-badge`；选中 `idle` 或 `running` 会话时也不出现

#### Scenario: 左栏会话项无轮次徽标

- **WHEN** 列表项含 `turns = 3` 的会话与 `turns = 0` 的新会话
- **THEN** 两项都显示状态点、标题与相对时间，不出现「3 轮」或任何轮次徽标；`session-turns-*` 数量为 0

#### Scenario: 加载态

- **WHEN** 首次请求 `GET /sessions` 尚未返回
- **THEN** 左栏显示「正在加载会话…」，不显示「暂无会话」

### Requirement: 桌面通知（页面存活）

壳 SHALL 在当前会话出现关注事件且用户不在页面前台时发送浏览器通知。关注事件只有三类：新出现且未闭合的 `approval/request`、新出现且未闭合的 `question/asked`、新落盘的 `turn/end`。通知 SHALL 只在同时满足以下条件时发出：设置里的通知开关为开、`Notification.permission === "granted"`、页面不在最前（`document.hidden === true || document.hasFocus() === false`）、且不在回放模式。页面在前台且聚焦时 MUST NOT 发出通知。

通知 SHALL 以会话标题为标题（条目标题为空时回退 `session_id` 前 8 位），正文说明事件类型（需要审批的工具名或「计划复核」、需要回答的问题首行、本轮已完成或本轮停止原因），MUST NOT 包含工具参数、文件路径或密钥。同一事件 MUST 只通知一次（以 `approval` 的 `tool_call_id`、`question` 的 `question_id`、`turn/end` 的 `seq` 去重）；批量生成的通知 MUST 保持到达顺序（待决按 seq 升序，轮尾在末尾）。同一会话同一类事件 SHALL 共用一个通知替换键，后到者替换前一条（MUST NOT 在多轮任务里堆叠）。点击通知 SHALL 聚焦窗口并选中对应会话。

打开会话时 SHALL 建立静默基线：以 `?snapshot=1` 返回的 `last_seq` 为界，seq 不大于该值的 durable 帧 MUST NOT 触发通知；历史回放（子代理只读查看或自动恢复失败后回退加载的已结束会话）MUST NOT 触发通知；打开已结束顶层会话自动恢复成功后按活会话静默基线处理，回放的旧帧（seq 不大于快照 `last_seq`）MUST NOT 通知。快照不可得时该次连接 MUST 保持静默。刷新与首屏全量回放 MUST NOT 把历史事件重放成新通知；断线期间新落盘的关注事件在重连后 SHALL 提醒一次（视为「错过但仍在等」），MUST NOT 借此补发更早的历史。

浏览器通知权限 MUST 只在用户手势（设置面板的通知开关或「请求权限」按钮）内请求，MUST NOT 在页面加载或事件到达时自动弹出。权限被拒绝或浏览器不支持时，壳 SHALL 在设置面板显示明确状态，MUST NOT 把通知标记为已开启，MUST NOT 抛错或阻塞会话。持久化的开关为开但浏览器权限已被撤销（`denied` / `unsupported`）时，设置面板 SHALL 把开关显示为关闭，MUST NOT 改写持久值（恢复权限后仍按原开关生效）。通知设置 SHALL 持久化在壳侧偏好中，**缺省为开启**；权限未授予时 SHALL 显示「待授权」提示，且实际发送仍以浏览器权限为准。

通知 MUST NOT 新增网络请求、MUST NOT 改变事件流或日志、MUST NOT 依赖宿主协议新增字段；跨会话待决检测不在本 Requirement 内（宿主 `GET /sessions` 没有 `pendingInteraction` 时壳 MUST NOT 伪造）。

#### Scenario: 后台收到审批请求

- **WHEN** 通知已开启且已授权，页面切到其它标签页，当前会话落一条 `approval/request`
- **THEN** 壳发出一条通知，标题为会话标题，正文含「需要审批」与该工具名；同一 `tool_call_id` 不重复通知

#### Scenario: 页面在前台不提醒

- **WHEN** 页面可见且窗口聚焦，当前会话落一条 `approval/request` 或 `turn/end`
- **THEN** 壳不发出任何通知（接管条与轮尾照常渲染）

#### Scenario: 轮结束通知

- **WHEN** 页面不在最前，当前会话落一条 `turn/end`（`stop_reason` 为 `MODEL_COMPLETED`）
- **THEN** 发出「本轮已完成」通知；`stop_reason` 为失败或取消时正文给出对应停止原因

#### Scenario: 计划复核按审批通知

- **WHEN** 页面不在最前，内核为 `exit_plan_mode` 落一条 `purpose="plan-review"` 的 `approval/request`
- **THEN** 发出审批通知，正文为「需要审批：计划复核」，不新增独立事件类型

#### Scenario: 多轮任务不堆叠通知

- **WHEN** 目标自动续跑连续完成七轮，页面始终不在最前
- **THEN** 每轮各触发一次通知构造，但同一会话同一类的通知替换键相同（后到者替换前一条）

#### Scenario: 断线期间的新事件

- **WHEN** 连接中断期间落了一条新的 `approval/request`，随后续读重连
- **THEN** 该审批在重连后提醒一次；断线前已读过的历史事件不补发

#### Scenario: 点击通知回到会话

- **WHEN** 用户点击一条通知
- **THEN** 窗口被聚焦，壳选中该通知对应的会话

#### Scenario: 静默基线

- **WHEN** 打开一个日志里已有 `turn/end` 与未闭合 `approval/request` 的会话，且页面不在最前
- **THEN** 加载与首屏回放期间零通知；只有 seq 大于快照 `last_seq` 的新帧才可能触发

#### Scenario: 权限只在手势内申请

- **WHEN** 页面首次加载，或事件到达时权限仍为 `default`
- **THEN** 壳不弹权限提示；只有用户点击通知开关或「请求权限」时才请求

#### Scenario: 权限被拒

- **WHEN** 浏览器拒绝通知权限，用户再次打开设置面板
- **THEN** 面板显示「已被浏览器拒绝」，开关显示为关闭（即使持久值仍为开），会话与审批不受影响；恢复权限后重新打开面板即按原设置生效

#### Scenario: 不伪造跨会话提醒

- **WHEN** 另一个未选中的会话在等审批（它的 durable 投影未加载）
- **THEN** 壳不发出该会话的通知，也不读取它的事件

### Requirement: 响应式底线

壳 SHALL 保证对话中栏始终可用：窗口宽度 < 1000px 时右栏展开 SHALL 以覆盖式抽屉呈现（绝对定位、带遮罩、点击遮罩关闭），MUST NOT 挤压中栏；窗口宽度 < 720px 时左栏 SHALL 默认收起，并提供可键盘操作的开合入口（「会话」按钮 + 遮罩），展开时以覆盖层呈现。断点以上（≥1000px / ≥720px）SHALL 保持现有占位布局，DOM 与交互不变。审批/问答接管条在 ≤720px 视口下 SHALL 完整落在视口内（接管条自身不横向溢出），操作按钮（批准/拒绝、提交）SHALL 可达且命中区高度 ≥ 24px；问答标题与选项 SHALL 换行而不是挤出视口；左栏在 ≤720px 展开后，会话状态点 SHALL 可见且行不横向溢出；MUST NOT 通过挤压中栏或隐藏操作按钮来适配窄屏。页面级横向溢出 SHALL 不超过既有右栏图标按钮的 1px（既有缺陷，人裁不在本 change 修）。

#### Scenario: 窄屏中栏可用

- **WHEN** 视口为 375×812 并打开一个会话
- **THEN** 中栏滚动区宽度 ≥ 300px（本 change 自定阈值，非 PRD 定值），左栏不可见；点击「会话」后左栏覆盖显示，点遮罩收起

#### Scenario: 窄屏审批条可用

- **WHEN** 视口为 375×812，当前会话停在写文件审批
- **THEN** 接管条与批准/拒绝按钮都在视口内、按钮命中区高度 ≥ 24px，接管条自身不横向溢出；页面级横向溢出不超过既有 chrome 的 1px（`right-rail-toggle`，非本 change 引入，记 R4）

#### Scenario: 窄屏问答条可换行

- **WHEN** 视口为 375×812，当前会话停在一条长问题（超过一行）的问答
- **THEN** 问题标题与选项纵向换行，答案输入框与提交按钮仍在视口内且可点

#### Scenario: 窄屏左栏状态点

- **WHEN** 视口为 375×812，点击「会话」展开左栏，当前会话正在等待审批
- **THEN** 该行琥珀状态点可见，行内容不横向溢出，点遮罩后收起

#### Scenario: 中等宽度右栏抽屉

- **WHEN** 视口为 900×900，右栏从收起态展开
- **THEN** 右栏覆盖在中栏右侧，中栏宽度与收起时相同

#### Scenario: 宽屏行为不变

- **WHEN** 视口为 1440×900
- **THEN** 左栏常显、右栏展开占位，与 S3 行为一致

### Requirement: 主题对比度与焦点可见

壳的两套主题 SHALL 让正文、次级与更次级文本对各自背景达到 WCAG 2.x AA 普通文本对比度（≥ 4.5:1）；该不变量 SHALL 由读取 `src/index.css` 变量并计算对比度的单测守住。所有可聚焦控件 SHALL 有可见焦点指示（2px 焦点环）；MUST NOT 出现仅 `outline-none` 而无替代的控件。调试用原始状态码 chip（`showCodes === true`）SHALL 使用中性高对比配色，两主题均 ≥ 4.5:1；`showCodes` 默认 MUST 为 `false`。

#### Scenario: 次级文本对比度

- **WHEN** 分别以 `data-theme="dark"` 与 `"light"` 计算 `--n-500`、`--n-600` 对 `--n-950` 的对比度
- **THEN** 两者均 ≥ 4.5

#### Scenario: 键盘焦点

- **WHEN** 用户按 Tab 聚焦任意按钮或输入框
- **THEN** 该元素呈现 2px 可见焦点环

#### Scenario: 调试码默认隐藏

- **WHEN** 设置中 `showCodes` 为默认值
- **THEN** 围栏卡不渲染状态码 chip

### Requirement: 语义 token 与字体基线

壳 SHALL 在 `src/index.css` 的两套主题（`data-theme="dark"` / `"light"`）中各定义一组语义变量：`--surface`、`--surface-raised`、`--surface-hover`、`--line`、`--line-strong`、`--fg`、`--fg-secondary`、`--fg-muted`，并由 `tailwind.config.js` 暴露为对应 utility（`bg-surface`、`bg-surface-hover`、`border-line`、`text-fg-secondary` 等）。`body` 的底色与前景 SHALL 取 `--surface` / `--fg`，MUST NOT 另取 `--n-950` / `--n-100` 以免与画布漂移。能与既有色阶同值的语义变量 SHALL 用 `var(--n-*)` 别名表达，取值只在 `--n-*` 一处维护。过程行、正文与新增控件 SHALL 只用语义名取色，MUST NOT 为「hover 底 / 引导线 / 次级文字」各自另挑 `neutral-*` 档位。`--fg-muted` 对 `--surface` 与 `--surface-hover`、`--fg-secondary` 对 `--surface` 的对比度 SHALL ≥ 4.5:1，由读取 CSS 的单测守门；既有 `--n-*` 值与 S3/S4 的对比度判据 MUST NOT 被改动。壳 SHALL 显式声明无衬线系统字体栈并开启抗锯齿；耗时、计数等数字 SHALL 使用 `tabular-nums`。

#### Scenario: 两主题语义 token 完备且不漂移

- **WHEN** 解析 `src/index.css` 的暗色块与浅色块（把 `var(--n-*)` 别名解析为具体三元组）
- **THEN** 八个语义变量在两块中各出现一次；`--surface` 解析值等于 `--n-950`、`--fg` 解析值等于 `--n-100`；`--surface-hover` 与 `--surface` 取值不同

#### Scenario: 次级与更次级文字可读

- **WHEN** 以两套主题分别计算 `--fg-muted` 对 `--surface`、`--fg-muted` 对 `--surface-hover`、`--fg-secondary` 对 `--surface` 的对比度
- **THEN** 六个值全部 ≥ 4.5

#### Scenario: 旧 token 不漂移

- **WHEN** 读取两套主题的 `--n-*`
- **THEN** 取值与 S4 归档时一致，S4 的对比度判据仍通过

#### Scenario: 字体栈与等宽数字

- **WHEN** 检查 `body` 与任务摘要行的时间/计数元素
- **THEN** `body` 使用声明的 `--font-sans` 系统栈；时间与计数元素的计算样式 `font-variant-numeric` 含 `tabular-nums`

### Requirement: 过程行统一视觉

本轮 SHALL 把画布内的过程节点统一到同一摘要行结构：行最小高度 24px、行高 24px（`leading-6`）、左右内边距 8px；默认无边框无阴影无底色、无圆角（`border-radius: 0`），hover 时底色仍为透明（MUST NOT 出现整块 hover 底色）、只把摘要文字升一档（`--fg-secondary` → `--fg`，非活跃父行 `--fg-muted` → `--fg-secondary`），图标 `color` 随摘要文字；图标槽 16px；摘要 14px、元信息 12px；chevron 12px，展开时顺时针旋转 90°，`prefers-reduced-motion` 下不播过渡。可收起的行 SHALL 只暴露一个 disclosure 控件；不可点开的行（若存在）MUST NOT 暴露 disclosure、chevron 或 `role="region"`。hover 作用域 SHALL 限于摘要行容器。展开体 SHALL 左缩进 24px、上下内边距 4px、左内边距 4px（`ml-6 py-1 pl-1`）、无任何边框、引导线、底色或圆角；展开体内子行之间 SHALL 有 2px 垂直间距（`space-y-0.5`）。展开时按 `Esc` SHALL 收起并把焦点还给该行控件。各节点既有的 `data-testid` 与 `data-*` 锚点 SHALL 保留；每行 SHALL 输出 `<testId>-surface` 与 `<testId>-summary` 两个测量锚点。

#### Scenario: 静置无卡片

- **WHEN** 打开任一含父行、工具子行与思考子行的会话
- **THEN** 各摘要行 `border-width` 全为 0、`box-shadow` 为 `none`、静置底色透明；单行节点高度 24px（±1px）

#### Scenario: hover 只升一档

- **WHEN** 指针悬停在摘要行上（不在展开体上）
- **THEN** `-surface` 锚点底色保持透明（不出现 hover 底色），`-summary` 锚点文字从 `--fg-secondary` 升到 `--fg`（非活跃父行从 `--fg-muted` 升到 `--fg-secondary`），图标 `color` 与摘要文字相同，不出现边框

#### Scenario: 展开体纯缩进无引导线

- **WHEN** 点击任一可收起行展开
- **THEN** `aria-expanded` 变 `true`；展开体左外边距 24px、`border-left-width` 为 `0px`、上下内边距 4px、左内边距 4px、无底色无圆角；展开体内多个子行之间有 2px 垂直间距；chevron 旋转 90°

#### Scenario: Esc 收起并回焦

- **WHEN** 展开态下按 `Esc`
- **THEN** 节点收起，焦点回到该行的摘要按钮

#### Scenario: 减少动效

- **WHEN** 系统偏好 `prefers-reduced-motion: reduce`
- **THEN** 摘要行与展开体的 `transition-duration` 为 `0s`，chevron 仍能到达 90° 终态

#### Scenario: 锚点不退化

- **WHEN** 折叠或展开任一过程节点
- **THEN** 该节点仍带原 `data-testid`、`data-testid="<x>-surface"` 与 `data-testid="<x>-summary"`；工具行仍带 `data-name`（值仍为工具名）、`data-status` 与 `data-seq`，思考行仍带 `data-running` 与 `data-seq`

### Requirement: 正文与消息层级

助手正文 SHALL 直接排在画布上（无底色、无边框、无圆角）；用户消息 SHALL 使用单一 `--surface-raised` 圆角气泡（`rounded-xl`，圆角 12px；内距 10px 16px）与助手正文区分，且 MUST NOT 有描边。需要打断阅读以表达「错误 / 待决 / 教学」语义的元素 SHALL 继续使用卡片：围栏教学卡、错误行、审批/问答接管条、目标横幅、工件卡。单行状态（重试、被打断尝试、命令结果）SHALL 去边框；被打断尝试 SHALL 保留琥珀色文字且 MUST NOT 加底色，重试与命令结果 SHALL 用 `--fg-muted` 静默行呈现。

#### Scenario: 助手正文不是卡片

- **WHEN** 渲染一条 `assistant` 消息
- **THEN** 计算样式 `background-color` 透明、`border-width` 0、`border-radius` 0，文字为 `--fg`

#### Scenario: 用户消息仍可辨

- **WHEN** 渲染一条 `user` 消息
- **THEN** 该块底色为 `--surface-raised`、圆角 12px、`padding-top` 10px、`padding-left` 16px、四边边框宽度 0，与助手正文一眼可分

#### Scenario: 单行状态不套卡片

- **WHEN** 会话里出现重试行、被打断尝试行与命令结果
- **THEN** 三者均无 `border` 与底色；被打断尝试的文字仍为琥珀色

#### Scenario: 教学元素不退

- **WHEN** 出现围栏错误
- **THEN** `fence-card` 仍保留边框类（本 change 不弱化教学元素）

### Requirement: 行内动作按钮

过程行与消息行内的动作按钮（工具行「详情」「查看变更」、消息「复制」「来源」）SHALL 为 ghost 样式：静置无边框无底色，hover 才出 `--surface-hover` 与升色文字；命中区 SHALL ≥ 24px；每个按钮 SHALL 有可访问名（可见文本或 `aria-label`），纯图标按钮 SHALL 另有 `title` 提示。点击动作按钮 MUST NOT 改变所在过程行的展开态、MUST NOT 触发取数或滚动画布；例外是「跳到事件」：它 SHALL 按其既有语义切到事件视图并聚焦对应 `seq` 行（不改变任何行的展开态，也不滚动画布）。

#### Scenario: 详情不展开

- **WHEN** 在收起态的工具行点击「详情」
- **THEN** 右栏切换到工具详情，该行 `aria-expanded` 仍为 `false`

#### Scenario: 查看变更不展开

- **WHEN** 在收起态的 write/edit 工具行点击「查看变更」
- **THEN** 右栏切换到代码变更页，该行不展开

#### Scenario: 复制不展开也不滚动

- **WHEN** 在已收起的轮里点击某条消息的复制按钮
- **THEN** 剪贴板得到该消息正文原文，消息与轮父行的展开态、`scrollTop` 都不变

#### Scenario: 命中区与焦点

- **WHEN** 键盘 Tab 到动作按钮或指针悬停
- **THEN** 命中区高度 ≥ 24px，按钮有可见焦点环，静置时不显示边框

### Requirement: composer 上方状态行与轮级标题的光、图标与时长

运行中轮的父行 SHALL 同时充当状态行：内容为木棉图标 + 相位文案 + `· {n}s` + `···`，左对齐、位于该轮全部内容之后（输入坞上方），随内容滚动而移动，MUST NOT 吸顶或固定；相位文案 SHALL 取 `derivePhase` 的相位词，逐字为：「正在等待模型响应」「正在思考」「正在规划下一步」「正在生成回答」「正在读取文件」「正在搜索」「正在写入文件」「正在运行命令」「子代理执行中」「正在执行 {工具名}」「等待你的审批」「等待你的回答」「正在重试（第 n 次）」。壳 MUST NOT 另外渲染第二条状态行来重复同一相位；审批与问答待决时也只由这一条父行显示相位，MUST NOT 在画布别处再出状态节点。

活跃轮 SHALL 用同一个共享扫光时钟驱动四处扫光：轮父行标题文字、运行中子行标题文字、运行中的字符图标槽、木棉高亮层。四处 SHALL 共用同一条 1.6s 线性无限循环时间轴、同一方向（100% → -100%）、同一渐变端点（`--fg-muted` ↔ `--fg-secondary`）与同一相位：活跃轮根容器（`turn-block`）SHALL 是唯一挂 `animation` 的祖先（对注册自定义属性 `--sweep-phase` 做 `1.6s linear infinite` 动画并继承给后代），四处 MUST NOT 各自声明 animation，只消费 `var(--sweep-phase)` 做 `background-position` / `mask-position`；后挂载的子行 SHALL 直接继承当前相位。chevron MUST NOT 扫光。非活跃轮的父标题 SHALL 用 `--fg-muted` 且 MUST NOT 有动画。扫光 MUST 只作用于标题文字与运行中的图标槽，MUST NOT 作用于正文、消息、按钮。`prefers-reduced-motion: reduce` 时时钟停用，标题 SHALL 退回 `--fg-muted` 实色、字符图标去遮罩、木棉只渲染静态底层，`···` MUST 保留。

每条标题前 SHALL 有 16px 图标：轮级父行与思考子行用点阵木棉，工具子行用其渲染意图符号。展开后的子行图标 SHALL 对齐在同一条内缩 12px 的竖轴上（图标左缘 = 展开体左缘 + 12px，仅靠缩进对齐，MUST NOT 依赖展开体边框或引导线；展开体 `border-left-width` 为 0）；该对齐 MUST NOT 穿过消息与正文。点阵木棉 SHALL 为内联 SVG，`viewBox="0 0 106 102"`，六段轮廓路径与点阵参数 MUST 与 `docs/kapok-dot-icon.svg` 逐字一致（中央蕊、左右内瓣、左右外卷瓣、底部花托齐全），MUST NOT 用椭圆或逗号路径近似；固定 16px，静态底层不透明度 35%，运行中另有一层 85% 的高亮被移动遮罩裁切；整层 `aria-hidden`，同屏多个实例的 `pattern` / `clipPath` id MUST 互不相同。两套主题下标题文字与扫光两端对 `--surface` 的对比度 SHALL ≥ 4.5:1。

工具子行运行中标题 SHALL 为「相位词 · 工具名 · 参数摘要」，定稿后 SHALL 为「结束态标签 · 工具名」，参数摘要 MUST 移到展开体；`data-name` 恒为工具名。思考子行运行中标题 SHALL 为「正在思考 · {n}s···」（与 composer 状态行同一相位词），定稿 SHALL 为「已深度思考」；其展开体上限 141px、摘要跟随与定稿回退沿用既有行为。时长与 `···` MUST 带 `aria-hidden`，`aria-live="polite"` MUST 只挂在标题的状态词上。

#### Scenario: 轮尾标题随相位换词

- **WHEN** 一轮内相位依次为等首 token → 思考 → `bash` 运行 → 审批待决
- **THEN** 该轮父行标题依次显示对应相位词，时长按整轮累计（`turn` 锚）持续递增，换相位不清零

#### Scenario: 只有一个状态元素

- **WHEN** 任一轮正在运行
- **THEN** 画布内只有该轮 `turn-group` 标题承载相位词；`queryByTestId("composer-status")` 为 `null`，不存在第二条状态行

#### Scenario: 空闲时无状态行

- **WHEN** 会话空闲（无相位、无重试、无待决）
- **THEN** 画布内没有任何承载相位词的行；最后一轮的父行显示结束态聚合标题

#### Scenario: 随内容滚动不吸顶

- **WHEN** 运行中向上滚动会话
- **THEN** 该轮父行随内容滚出视口，MUST NOT 固定在窗口底部或输入坞上方

#### Scenario: 结束态聚合标题

- **WHEN** 一轮内先 `bash` 两次、再 `read` 一次，随后 `turn/end`
- **THEN** 父行标题为「已执行命令和读取文件」（第二个「已」省略）

#### Scenario: 超过三类取前三加等

- **WHEN** 一轮内出现 read、grep、bash、write 四类工具
- **THEN** 父行标题取计数最高三类并列后加「等」，不出现第四类

#### Scenario: 运行中取当前工具分类

- **WHEN** 该轮已有 read 三次、当前只剩一个 `bash` 在跑
- **THEN** 运行中父行标题为「正在运行命令」，而不是「已读取文件，正在思考下一步」

#### Scenario: 无工具时用分析标签

- **WHEN** 该轮只有思考与回答，没有任何工具
- **THEN** 运行中父行标题为「正在分析请求」，结束后为「已完成分析」

#### Scenario: 标题不含计数

- **WHEN** 一轮内 read 五次
- **THEN** 父行标题为「已读取文件」，不出现「5」；计数出现在元信息（编辑按路径去重、读取与命令按调用次数计）

#### Scenario: 只有活跃轮扫光

- **WHEN** 画布里有上一轮的结束父行与本轮的运行中父行
- **THEN** 本轮父/子标题有扫光动画，上一轮父/子标题无动画且为 `--fg-muted`

#### Scenario: 四处同轴扫光

- **WHEN** 活跃轮扫光中，同时读取父行标题、子行标题、字符图标槽与木棉高亮层的相位
- **THEN** 四者在同一时刻的 `--sweep-phase` 计算值相等；活跃轮祖先 `turn-block` 的 `animation-name` 为 `sweep-phase`、`animation-duration` 为 `1.6s`、`animation-timing-function` 为 `linear`、`animation-iteration-count` 为 `infinite`；四处自身 `animation-name` 为 `none`；chevron 无遮罩、无 `background-clip: text`

#### Scenario: 运行中工具子行用相位词并保留工具名

- **WHEN** 某次 `bash` 正在运行，随后成功
- **THEN** 运行中标题为「正在运行命令 · bash · {命令首行}」，定稿为「已执行命令 · bash」，`data-name` 恒为 `bash`

#### Scenario: 点阵木棉与基准逐字一致

- **WHEN** 渲染 composer 状态行或思考子行
- **THEN** 图标内 `clipPath` 恰有六条 `path`，其 `d` 与 `docs/kapok-dot-icon.svg` 逐字相等；静态层不透明度 35%，运行中另有 85% 高亮层且该层带移动遮罩

#### Scenario: 子行图标连在同一条竖轴

- **WHEN** 展开一个含三条工具子行的轮父行
- **THEN** 三条子行图标的左缘都等于展开体左缘 + 12px（±1）；展开体 `border-left-width` 为 0px（无引导线）

#### Scenario: 减少动效下静止

- **WHEN** 系统偏好 `prefers-reduced-motion: reduce`
- **THEN** 活跃轮祖先时钟与各扫光元素 `animation-name` 为 `none`，标题颜色为 `--fg-muted`，字符图标无遮罩，木棉只有静态层，`···` 仍在

#### Scenario: 时长锚客户端接收

- **WHEN** 日志 `ts` 与浏览器时钟相差 30s，某轮在客户端可见 12s
- **THEN** 父行元信息显示 `· 12s···`，不显示由 `ts` 差值算出的时长

#### Scenario: 两主题的文字对比度

- **WHEN** 以两套主题分别解析 `--fg-muted` / `--fg-secondary` 与 `--surface`
- **THEN** 两个端点对画布底的对比度均 ≥ 4.5:1

### Requirement: 正文 Markdown 子集与流式渲染

壳 SHALL 只对 assistant 正文与用户消息启用 Markdown，且 SHALL 支持以下子集：段落与硬换行、ATX 标题（`#` 到 `####`，视觉最多两级字号）、有序与无序列表（解析器输出扁平列表，不产生嵌套）、粗体/斜体/删除线、行内代码、围栏代码块、引用块、水平线、表格、链接。壳 MUST NOT 支持原始 HTML、数学公式、脚注与任务列表勾选交互。标题 MUST 保留语义层级（`h1`–`h4`），字号 SHALL 降级为最多两级。

链接 SHALL 沿用「正文内链」Requirement 的识别与打开语义（既有白名单已含 `vbscript:` 与 `blob:`）；裸路径 MUST NOT 自动变成链接。

流式到达的正文 SHALL 可渲染未闭合围栏：未闭合时 SHALL 按已开代码块显示（含头部），其后收到闭合围栏时 MUST 复用同一代码块实例，MUST NOT 重挂载、MUST NOT 改变画布 `scrollTop`。增量到达 SHALL 重新解析整段文本，MUST NOT 引入客户端定时合并。解析抛错时整条消息 SHALL 回落为保留原文的纯文本显示，MUST NOT 吞内容或显示半截。

正文排版节奏 SHALL 按 DSH 一手值：段落 `margin: 16px 0`；h1–h3 `margin: 32px 0 16px`，h4 `margin: 16px 0`；标题字号仍最多两级（h1/h2 同字号、h3/h4 同字号，两组字号不同）；`ul`/`ol` `margin: 16px 0`、`padding-left: 18px`、相邻 `li` 之间 `margin-top: 6px`；引用块 `border-left: 2px solid --line`、`padding-left: 14px`、`margin: 16px 0 0`；`hr` 高 `0.5px`、`margin: 32px 0`、无边框、底色 `--line`；行内代码 `border: 0.5px solid --line`、`padding: 0 5px`、`border-radius: 4px`；链接默认 `text-decoration: none`，hover 与 `focus-visible` 时 `text-decoration-line: underline`、`text-decoration-style: dotted`、`text-underline-offset: 3px`。表格样式不变。

#### Scenario: 子集渲染

- **WHEN** 一条 assistant 消息含 `## 标题`、`- 项目`、`**粗体**`、`` `inline` `` 与一个 ```ts 围栏
- **THEN** 画布出现 `h2`、`li`、`strong`、`code`（行内）与一个带 `ts` 语言标签的代码块，且不出现字面的 `##`、`**` 或反引号

#### Scenario: 未闭合围栏稳定

- **WHEN** 流式中先收到一个未闭合的 ``` 围栏，随后同一 `step_id` 的 chunk 把它闭合
- **THEN** 两态下都是代码块；闭合前后画布 `scrollTop` 不变，已完成的段落与标题节点不被重挂载

#### Scenario: 危险链接不建锚点

- **WHEN** 正文含 `[x](javascript:alert(1))` 与 `[y](data:text/html,hi)`
- **THEN** 两处都按原文显示，画布内没有对应 `a` 元素

#### Scenario: 解析失败回落原文

- **WHEN** 解析器对某条消息抛错
- **THEN** 该消息以保留原文的纯文本形式显示，后续消息不受影响

#### Scenario: 三条路径同构

- **WHEN** 同一段含列表与代码块的文本分别经 snapshot 基线、durable 回放、刷新后呈现
- **THEN** 三种路径的 DOM 结构（块数与标签序列）一致

#### Scenario: 正文排版节奏

- **WHEN** 渲染含段落、h2、h3、h4、无序列表、引用、`hr` 与行内代码的正文并读取计算样式
- **THEN** 段落 `margin-top` / `margin-bottom` 为 16px；h2 与 h3 的 `margin-top` 32px、`margin-bottom` 16px；h4 上下各 16px；`ul` 上下 16px、`padding-left` 18px、相邻 `li` 的 `margin-top` 6px；`blockquote` `border-left-width` 2px、`padding-left` 14px、`margin-top` 16px；`hr` `height` 0.5px、上下 32px、无边框；行内 `code` `border-width` 0.5px、左右内距 5px、圆角 4px；h1/h2 与 h3/h4 仍只两组字号

#### Scenario: 链接默认无下划线悬停与焦点出点线

- **WHEN** 渲染外链与内链按钮，分别处于静置、hover 与键盘 focus 状态
- **THEN** 静置 `text-decoration-line` 为 `none`；hover / `focus-visible` 时 `text-decoration-line` 为 `underline`、`text-decoration-style` 为 `dotted`、`text-underline-offset` 为 3px

### Requirement: 代码块呈现

代码块 SHALL 由头部与正文组成：头部 SHALL 显示语言标签与一个复制图标按钮；语言取自围栏 info string 的首个词并转小写，缺省或为空时 SHALL 显示 `text`。正文 SHALL 使用等宽字体、`overflow-x: auto` 横向滚动、MUST NOT 显示行号；显示时 SHALL 裁掉尾部多余换行。代码块 SHALL 用 `--surface-raised` 底色与 6px 圆角承载，MUST NOT 加边框或阴影，MUST NOT 被当作打断阅读的卡片（不加卡片级 chrome，头部只有文字与图标）。复制按钮 SHALL 复制代码全文（不含语言标签、不含折叠省略），成功后 SHALL 换成对勾图标并保持 1s；按钮 SHALL 有可访问名与 `title`。代码块超过 400 行时 SHALL 只渲染前 400 行，并在底部提供「显示全部（共 N 行）」文本按钮；展开 SHALL 显示全部内容且 MUST NOT 改变所在滚动容器的 `scrollTop`。未闭合围栏同样 SHALL 显示头部与复制按钮，复制内容为当前已收到的代码。

#### Scenario: 语言标签与缺省

- **WHEN** 渲染 ```ts 与 ``` 两种围栏
- **THEN** 前者头部显示 `ts`，后者显示 `text`

#### Scenario: 复制回显

- **WHEN** 点击代码块复制按钮
- **THEN** 剪贴板得到完整代码；按钮 `aria-label` 变为「已复制」，图标换成对勾，1s 后恢复「复制代码」

#### Scenario: 长代码块折叠

- **WHEN** 渲染 500 行代码块
- **THEN** 初始只渲染 400 行并显示「显示全部（共 500 行）」；点击后 500 行全部渲染，`scrollTop` 与点击前相同

#### Scenario: 横向滚动不换行

- **WHEN** 一行代码宽度超过画布
- **THEN** 代码块 `scrollWidth > clientWidth`，`white-space` 为 `pre`，画布本身不出现横向滚动条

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

### Requirement: 工作区与工作区默认值

壳 SHALL 维护工作区实体：`Workspace{ id, path, title, defaults, createdAt }`，`defaults` 可含 `preset`（必填，缺省 `standard`）、`profile`、`provider`、`model`、`base_url`、`api_key_env`、`proxy`、`fixture`、`append_system_prompt`、`max_steps`、`window`、`reserve`；全局状态为 `WorkspaceState{ version: 1, workspaces[], order[], lastSelectedWorkspaceId? }`。本文的「工作区」SHALL 指壳侧实体；「工作区」MUST NOT 与会话的 `workspace` 字段混用——后者是宿主返回的目录字符串，归属判定 SHALL 是「规范化后的字符串相等」。工作区 MUST NOT 有「用户级」形态或 `userLevelSessionIds` 之类的会话认领集合——会话的 `workspace` 字段不匹配任何工作区 `path` 的会话一律归派生的「未分组」组。`path` SHALL 是**绝对路径**（以 `/` 开头），并规范化（去首尾空白、去尾斜杠）；非绝对路径 SHALL 被拒绝并在面板上提示；MUST NOT 在前端做 `realpath` 归一。工作区 SHALL 持久化在 `shell:workspaces:1`，读写只出现在 `runtime/prefs.ts`；`core` MUST NOT 触碰 DOM 或 `localStorage`，`stores` MUST NOT 直接读写 `localStorage`。工作区状态 MUST NOT 进入会话日志、MUST NOT 产生任何 durable 事件（不变量 A 不受影响）。

新建会话的字段解析 SHALL 是两级 + 宿主兜底：**工作区 `defaults` → 全局默认 `Settings`（`profiles[]` 与 `defaults`，持久化键 `shell:settings:1`）→ 宿主默认**，逐键取第一个有值者；`window` / `reserve` 在全局默认之前插入**选中 profile 的同名字段**（工作区 `defaults` → 选中 profile → `settings.defaults` → 宿主默认）。MUST NOT 把「工作区里没写」当作「清空」，工作区删键 SHALL 回落到全局默认。全局默认 SHALL 只是配置层，MUST NOT 在侧栏占工作区位置、MUST NOT 被当作可选中工作区或拥有「＋」。

选中态 SHALL 持久化：`lastSelectedWorkspaceId` 与工作区清单存在同一份 `WorkspaceState` 里，任一时刻的选中变化（点选组头、菜单「设为默认工作区」）SHALL 写回该字段；取消选中（点「未分组」组头）SHALL 删除该键。刷新后 SHALL 回到 `lastSelectedWorkspaceId`；没有该键、或它指向已不存在的工作区时，刷新后 SHALL 是没有选中工作区（顶部「新会话」落「未分组」）。

`id` 由 `stores` 生成（`crypto.randomUUID()`）并在调用 `core` 时作为入参注入（`core` 不取时钟、不取随机数）。`upsertWorkspace` 的合并语义 SHALL 是**按键合并**：入参中出现的键覆盖，未出现的键保留原值（建工作区表单只带 `path/title/preset/profile`，MUST NOT 清空已有的 `max_steps` 等字段）。

工作区默认值 SHALL 只在**新建会话**时读取，MUST NOT 影响已存在或运行中的会话；已存在会话的模型 SHALL 只经 composer 的模型选择切换（见「composer 模型选择与会话内切换」），MUST NOT 因工作区默认值变化而改变。`order` 的损坏项 SHALL 在读取时修复（丢弃不存在的 id、把缺失的工作区追加到尾部）；`lastSelectedWorkspaceId` 指向不存在的工作区时 SHALL 丢弃该键。持久化内容非法（坏 JSON、错版本、越界预设、缺字段）时，壳 SHALL 回落为空工作区集合并照常启动，MUST NOT 抛错或阻塞渲染；写入失败 MUST NOT 影响交互。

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

#### Scenario: 会话内切换只经显式操作

- **WHEN** 用户在一个已存在会话里没有点模型控件，而工作区默认模型被改成 M2
- **THEN** 该会话的 `model/request` 仍使用原模型；只有点选控件才发出 `POST .../model`

#### Scenario: 工作区覆盖全局默认、缺键回落全局默认

- **WHEN** 全局默认 `Settings` 里 provider=mock、max_steps=8，工作区只写了 preset=只读
- **THEN** 该工作区新建会话的请求体是 `read-only`/`ask` + `provider:"mock"` + `max_steps:8`；把工作区里的 preset 删掉后又回到全局默认的预设

#### Scenario: 窗口取选中档案

- **WHEN** 选中档案 `window=32000`，工作区 `defaults` 没写 `window`，全局默认写 `window=128000`
- **THEN** 新建请求体的 `window` 是 32000（工作区 → 档案 → 全局默认）；工作区显式写 `window=8000` 时以 8000 为准

### Requirement: 工作区内新建会话

`new-session-open` SHALL 直接创建会话：请求体 = 目标工作区 `defaults` 覆盖全局默认后展开的字段（`preset` 展开为 `sandbox` + `approval` 两轴）；目标为工作区时 MUST 带 `workspace = workspace.path`，目标为「未分组」（无选中工作区）时 `settings.defaults.workspace` 已配则带该路径、否则 MUST NOT 出现 `workspace` 键；空值字段 MUST NOT 出现在请求体里。创建成功后壳 SHALL 进入该会话的空态并把焦点交给 composer，MUST NOT 再展开表单。

新建失败时 SHALL 复用既有错误呈现；当错误码为 `INVALID_ARGUMENT`（例如远程形态下宿主固定工作区、请求体换路径被拒）时，SHALL 显示该错误的人话文案并把该工作区（「未分组」按 `"ungrouped"` 键）在本次会话内标记为不可用（仅内存，不写盘、不自动重试）。

#### Scenario: 零输入新建

- **WHEN** 工作区 B 默认 `preset=标准`、`provider=mock`、`fixture=a.json`，用户选中 B 组头后点 `new-session-open`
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

### Requirement: composer 模型选择与会话内切换

composer SHALL 显示当前会话的模型选择，并提供切换入口。显示与切换的唯一事实源是 durable 投影：**最后一条带 `provider` 的 `model/request`** 的选择字段；没有这样的记录时回落 `session/start.payload` 的 `provider` / `model`；两者都没有时显示 `—`。显示规则与会话头相同：`model` 非空显示 `provider/model`，为空时只显示 `provider`（mock 显示 `mock`）。MUST NOT 只信本地状态或 POST 响应，刷新后 SHALL 从日志重建。

切换入口 SHALL 是 composer 工具行里的模型控件（`data-testid="model-select"`），下拉项来自 `Settings.profiles`；当前选择命中某条档案（`provider` 与 `model` 相等）时该项高亮。没有任何档案时，下拉 SHALL 只显示当前模型并给出「到设置里添加模型配置」的提示，MUST NOT 伪造候选或回落到宿主默认。选中档案后壳 SHALL 发 `POST /api/sessions/{id}/model`，请求体带该档案的 `provider` / `model` / `base_url` / `api_key_env` / `window` / `reserve`，空值 MUST NOT 出现，`proxy` MUST NOT 出现（出口是宿主启动期事实）。切换 MUST NOT 发 `POST /api/sessions`、MUST NOT 新建或重建会话、MUST NOT 清空画布、草稿或回放状态、MUST NOT 改写工作区默认值。

请求成功（2xx）后，控件 SHALL 显示「<新模型> · 待生效」（`data-testid="model-pending"`），直到该会话出现一条带新 `provider` 与 `model` 的 `model/request` 才去掉；MUST NOT 在请求返回时把新模型当作已生效。请求失败（`MODEL_UNAVAILABLE` / `INVALID_ARGUMENT`）SHALL 显示人话错误、保留原选择，MUST NOT 回落、MUST NOT 自动重试、MUST NOT 修改本地档案。只有子代理子会话（`depth > 0`，只读查看）SHALL 禁用该控件，`title` 写「子代理会话（只读查看）：无法切换模型（模型：<全名>）」；顶层会话（含 `ended`）SHALL 保持可用，切换请求若因宿主会话为 `ended` 或不在内存回 `SESSION_NOT_FOUND`，壳 SHALL 先 `POST /api/sessions/{id}/resume` 再重试一次。会话 `running` 时控件 SHALL 保持可用（切换在下一轮生效），MUST NOT 因此取消当前轮。

#### Scenario: 切换后下一轮生效

- **WHEN** 会话当前为档案 A，用户在下拉里选档案 B，随后发送一条消息
- **THEN** 壳发出一次 `POST /api/sessions/{id}/model`（请求体含 B 的 provider/model/base_url/api_key_env/window，不含 proxy 与空值）；控件先显示「待生效」，B 的 `model/request` 到达后显示 B；该消息的回答来自 B

#### Scenario: 运行中可切换

- **WHEN** 会话 `status=running` 时用户选择另一条档案
- **THEN** 控件可用且发出一次 `POST .../model`；当前轮不停、画布不重置；下一轮生效

#### Scenario: 子代理子会话禁用

- **WHEN** 当前会话为子代理子会话（`depth > 0`，只读查看）
- **THEN** 模型控件禁用，`title` 含「子代理会话（只读查看）」与模型全名；点击不发出任何请求

#### Scenario: 已结束会话仍可切换

- **WHEN** 当前会话 `status=ended`（自动恢复中、恢复失败），用户选择另一条档案
- **THEN** 控件可用并发出一次 `POST .../model`；宿主回 `SESSION_NOT_FOUND` 时壳先 `POST .../resume` 再重试一次，成功后显示「待生效」

#### Scenario: 刷新后从日志重建

- **WHEN** 会话切换到 B 并跑完一轮后刷新页面
- **THEN** 控件显示 B（来自日志里的 `model/request`），不依赖本地偏好或内存状态

#### Scenario: 失败不回落

- **WHEN** 选中一条缺密钥的档案，宿主返回 400 `MODEL_UNAVAILABLE`
- **THEN** 壳显示人话错误，控件仍是切换前的模型，网络里只有一次 `POST .../model`，没有第二次请求，也没有 `POST /api/sessions`

#### Scenario: 没有档案时只显示当前模型

- **WHEN** `Settings.profiles` 为空
- **THEN** 下拉只有当前模型与「到设置里添加模型配置」的提示，不显示伪造候选，也不自动发请求

### Requirement: 界面文案：分组

壳的界面文案 SHALL 把壳侧实体 `Workspace` 称作「分组」：左栏标题行、工作区组头的 `aria-label` 与 `title`、组头「…」菜单项、空态文案、新建会话浮窗里的「先建分组」区块标题 SHALL 一律写「分组」；指代该实体的可见文案与可访问名里 MUST NOT 出现「工作区」。

本规格其它需求里残留的界面文案（含「新建工作区」「设为默认工作区」「先建工作区」）SHALL 一律按本规则读作「新建分组」「设为默认分组」「先建分组」；归档 sync 时 SHALL 一并改口，MUST NOT 留下两种写法。

这条同义规则 MUST NOT 外溢到实体与线格式：规格与代码里的类型名仍是 `Workspace` / `WorkspaceState`，持久化键仍是 `shell:workspaces:1`，`POST /api/sessions` 的请求体键与会话的 `workspace` 字段仍是宿主侧目录字符串；改文案 MUST NOT 改存储键、请求体键名、归属判定或权限预设词表。审批档位「工作区可写」（`workspace-write`）SHALL 保持原名，MUST NOT 改叫「分组可写」；会话头显示的「工作区」字段是会话的宿主目录（`session/start.payload.workspace`），该处文案仍是「工作区」，MUST NOT 改叫「分组」。

#### Scenario: 左栏只用「分组」

- **WHEN** 渲染左栏（标题行、组头、组头菜单、空态）
- **THEN** 指代壳侧实体的词是「分组」，左栏文本与可访问名里没有一处写「工作区」；组头菜单项逐字为「改分组名」「改分组默认值」「设为默认分组」「移除」

#### Scenario: 存储键与请求体不因文案改变

- **WHEN** 新建一个分组，并在它下面新建一个会话
- **THEN** `localStorage` 里该实体的键是 `shell:workspaces:1`、`version` 为 `1`，条目字段仍是 `path` / `title` / `defaults` / `createdAt`；`POST /api/sessions` 的请求体键仍是 `workspace`，取值是该分组 `path` 的绝对路径

#### Scenario: 档位名不跟着改名

- **WHEN** 左栏与 composer 同屏渲染
- **THEN** 左栏里没有「工作区」，而权限下拉的第二项仍是「工作区可写」，选中后请求体是 `{"sandbox":"workspace-write","approval":"ask"}`

### Requirement: composer 权限选择与会话内切换

composer SHALL 在输入卡底行左侧提供权限控件（`data-testid="permission-select"`），其右侧是模型控件与发送 / 停止按钮。显示的唯一事实源是 durable 投影：**最后一条带 `approval` 的 `turn/start`** 的 `sandbox` / `approval`；没有这样的记录时回落 `session/start.payload` 的同名字段；两者都没有时显示 `—`。MUST NOT 只信本地状态或 POST 响应，刷新后 SHALL 从日志重建。模式 SHALL 由两条轴反查：`read-only` + `ask` → 「只读」，`workspace-write` + `ask` → 「工作区可写」，`danger-full-access` + `auto` → 「完全访问」；其它组合 SHALL 显示两轴文案「<档位名> · <审批名>」（如 `read-only` + `auto` 显示「只读 · 自动」），MUST NOT 归入三种标准模式之一。

控件 SHALL 与模型控件共用同一个 chip 形态（28px 高、无边框、圆角、hover `surface-hover`、16px 图标、13px/500 文案、chevron 打开时旋转、`prefers-reduced-motion: reduce` 下不旋转），聚焦 SHALL 用全局 2px 焦点环（MUST NOT `outline-none` 而无替代），MUST NOT 一个带描边一个无描边。`.composer-tools` 容器宽度 ≤460px 时 SHALL 只保留图标、隐藏文案，`aria-label` 与 `title` 仍给模式全名；宽度 >460px 时文案 SHALL 重新出现。触发器 SHALL 带 `aria-haspopup="menu"` 与 `aria-expanded`（打开为 `true`，关闭为 `false`）。

下拉 SHALL 是锚定在触发器上的浮层（`role="menu"`、`position: fixed`），恰有三项且顺序为「只读」「工作区可写」「完全访问」；候选是壳侧常量，MUST NOT 读 `Settings.profiles`、MUST NOT 因设置里没有档案而减少选项、MUST NOT 出现第四项（没有「自动审查」）。当前模式对应的项 SHALL 高亮并带 `data-active="true"`，其余项 `data-active="false"`；`custom` 组合时三项都是 `data-active="false"`。不可用的项 SHALL `disabled` 并给出 `title` 与行内原因。菜单项 SHALL 是 `role="menuitem"`，命中区高度 ≥ 24px。点击当前模式对应的项 SHALL 只关闭下拉，MUST NOT 发请求、MUST NOT 弹确认。Esc、点击浮层与触发器之外的区域 SHALL 关闭下拉且不改变任何状态；composer 不在侧栏滚动容器内，侧栏滚动 MUST NOT 关闭这个下拉。

选择「只读」SHALL 发 `POST /api/sessions/{id}/permission`，请求体恰为 `{"sandbox":"read-only","approval":"ask"}`；「工作区可写」→ `{"sandbox":"workspace-write","approval":"ask"}`；两者 MUST NOT 出现第三个键。「完全访问」SHALL 先打开风险确认浮窗（`role="dialog"` + `aria-modal="true"`，正文说明会绕过工作区边界与审批，含复选「我已了解这些风险，并愿意继续」），确认按钮在勾选前 SHALL `disabled`；取消、Esc、点遮罩 SHALL 关闭浮窗且 MUST NOT 发出请求；勾选并确认后 SHALL 发 `{"sandbox":"danger-full-access","approval":"auto"}`。切换 MUST NOT 发 `POST /api/sessions`、MUST NOT 新建或重建会话、MUST NOT 清空画布、草稿或回放状态、MUST NOT 改写工作区（分组）默认值。

响应 2xx 后控件 SHALL 显示「待生效」（`data-testid="permission-pending"`），直到该会话出现一条 `seq` 大于响应 `cursor` 的 `turn/start` 才去掉；MUST NOT 在响应返回时把新模式当作已生效。响应失败（`PERMISSION_UNAVAILABLE` / `INVALID_ARGUMENT` / `SESSION_NOT_FOUND`）SHALL 显示人话错误、保留切换前的模式、MUST NOT 渲染「待生效」、MUST NOT 回落、MUST NOT 自动重试（同一次操作只发一次请求）。

「完全访问」项 SHALL 只在 `GET /health` 的 `capabilities.allow_danger_full_access` 与 `allow_auto_approval` 同时为 `true` 时可选；任一为 `false` 或缺失时该项 SHALL `disabled` 并给出 `title` 与行内说明指出缺哪个启动开关，点击 MUST NOT 发请求。只有子代理子会话（`depth > 0`，只读查看）SHALL 禁用触发器，`title` 写「子代理会话（只读查看）：无法切换权限（权限：<全名>）」，点击 MUST NOT 展开下拉或发请求；顶层会话（含 `ended`）SHALL 保持可用，请求因宿主会话为 `ended` 或不在内存回 `SESSION_NOT_FOUND` 时壳 SHALL 先 `POST /api/sessions/{id}/resume` 再重试一次。会话 `running` 时控件 SHALL 保持可用（切换在下一轮生效），MUST NOT 因此取消当前轮。

本控件及其下拉、风险确认浮窗 SHALL 只用语义 token（`surface` / `surface-raised` / `surface-hover` / `line` / `line-strong` / `fg` / `fg-secondary` / `fg-muted`）与既有 CSS 变量取色，与「语义 token 与字体基线」同一口径，MUST NOT 引入一次性色值或新增 CSS 变量；危险项与风险提示 SHALL 用既有语义色阶（red），MUST NOT 硬编码十六进制色值。

#### Scenario: 显示最后一条 `turn/start` 的模式

- **WHEN** 会话日志里先有一条 `turn/start` 带 `sandbox:"workspace-write"` / `approval:"ask"`，后有一条带 `sandbox:"read-only"` / `approval:"ask"`，而 `session/start` 写的是 `workspace-write` / `ask`
- **THEN** 控件文案是「只读」；下拉里「只读」项 `data-active="true"`，「工作区可写」与「完全访问」项 `data-active="false"`

#### Scenario: 没有 `turn/start` 时回落 `session/start`

- **WHEN** 会话只有 `session/start.payload` 的 `sandbox: "danger-full-access"` / `approval: "auto"`，没有任何 `turn/start`
- **THEN** 控件文案是「完全访问」，「完全访问」项 `data-active="true"`

#### Scenario: 两轴非标准组合显示两轴

- **WHEN** 最后一条带 `approval` 的 `turn/start` 是 `{sandbox:"read-only", approval:"auto"}`
- **THEN** 控件文案是「只读 · 自动」，下拉三项都是 `data-active="false"`

#### Scenario: 两样记录都没有时显示 `—`

- **WHEN** 会话日志里既没有 `session/start` 也没有 `turn/start`
- **THEN** 控件文案是 `—`，不猜任何一种模式，也不发请求

#### Scenario: 切到只读后下一轮生效

- **WHEN** 控件当前是「工作区可写」，用户在下拉里选「只读」，随后发送一条会写文件的消息
- **THEN** 网络里只有一次 `POST /api/sessions/{id}/permission`，请求体恰为 `{"sandbox":"read-only","approval":"ask"}`；控件先显示「待生效」（`permission-pending`）；出现一条 `seq` 大于响应 `cursor` 的 `turn/start` 后「待生效」消失、文案变成「只读」；该消息里的 `write` 被判为围栏拒绝

#### Scenario: 运行中可切换

- **WHEN** 会话 `status=running` 时用户选「只读」
- **THEN** 触发器可用且发出一次 `POST .../permission`；当前轮不取消、画布不重置；下一轮 `turn/start.sandbox` 是 `"read-only"`

#### Scenario: 子代理子会话禁用

- **WHEN** 当前会话为子代理子会话（`depth > 0`，只读查看）
- **THEN** 触发器 `disabled`、`title` 含「子代理会话（只读查看）」与权限全名；点击不展开下拉、不发任何请求

#### Scenario: 已结束会话仍可切换

- **WHEN** 当前会话 `status=ended`（自动恢复中、恢复失败），用户选「只读」
- **THEN** 触发器可用并发出一次 `POST .../permission`；宿主回 `SESSION_NOT_FOUND` 时壳先 `POST .../resume` 再重试一次

#### Scenario: 完全访问要勾选后才能确认

- **WHEN** 用户在「工作区可写」下选「完全访问」
- **THEN** 出现带复选「我已了解这些风险，并愿意继续」的确认浮窗，确认按钮 `disabled`，此时网络里没有 `POST .../permission`；勾选后确认按钮可用，点确认后请求体恰为 `{"sandbox":"danger-full-access","approval":"auto"}`

#### Scenario: 取消风险确认不发请求

- **WHEN** 风险确认浮窗打开后用户按 Esc（或点「取消」）
- **THEN** 浮窗关闭，网络里没有 `POST .../permission`，控件文案仍是「工作区可写」

#### Scenario: 未双开时完全访问禁用

- **WHEN** `GET /health` 的 `capabilities` 里 `allow_danger_full_access` 为 `true`、`allow_auto_approval` 为 `false`
- **THEN**「完全访问」项 `disabled`，`title` 与行内说明指出缺 `--allow-auto-approval`；点击不发请求，控件文案不变

#### Scenario: 失败保留原值不重试

- **WHEN** 控件在「工作区可写」时选「只读」，宿主返回 400 `PERMISSION_UNAVAILABLE`
- **THEN** 显示人话错误；控件文案仍是「工作区可写」；`permission-pending` 不存在；网络里只有一次 `POST .../permission`，没有 `POST /api/sessions`

#### Scenario: 窄容器只留图标

- **WHEN** 会话当前模式是「工作区可写」，composer 工具行（`.composer-tools`）容器宽度为 460px，随后变宽到 461px
- **THEN** 460px 时控件内没有可见文案节点、图标仍在、`aria-label` 与 `title` 都是「工作区可写」；461px 时文案重新出现

#### Scenario: 刷新后不回到创建值

- **WHEN** 切到「只读」并跑完一轮后刷新页面
- **THEN** 控件文案仍是「只读」（取自最后一条 `turn/start`），刷新过程中没有发出 permission 请求

#### Scenario: 切换不动会话与草稿

- **WHEN** 会话里有一段未发送的草稿，用户切换模式
- **THEN** 草稿文本不变、`session_id` 不变、`GET /api/sessions` 的条目数与分组归属不变、`localStorage["shell:workspaces:1"]` 的内容不变

#### Scenario: 只有三个候选

- **WHEN** 打开权限下拉
- **THEN** 恰有三项且顺序为「只读」「工作区可写」「完全访问」，没有第四项；`Settings.profiles` 为空时项数仍是 3

### Requirement: composer 输入卡与卡下统计行

composer 区域 SHALL 在既有提示 / 错误行之后渲染输入卡（`data-testid="composer-card"`），并在其下方渲染统计行（`usage-bar`）；审批 / 问答接管态 SHALL 原位替换输入卡而不渲染卡；统计行恒在接管条或输入卡之下（统计行文本与计数值见「计量、窗口预算与压缩呈现」）。输入卡 SHALL 为 `rounded-lg`（8px 圆角）、`border: 1px solid --line`、底色 `--surface`、上内距 8px、纵向行间距 12px（`gap-3`），MUST NOT 设置 `overflow: hidden`。卡内上层 SHALL 是占满卡宽、无独立描边与底色的 `textarea[data-testid="composer-input"]`（`min-height: 36px`、`font-size: 14px`、`line-height: 24px`、内距 `4px 8px 0 14px`）；`/` 与 `@` 浮层保持锚定在输入框上方。卡内底行 SHALL 保留 `.composer-tools` 且声明 `container-type: inline-size`，`display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 4px 8px 8px`：左侧是 `permission-select` chip，右侧是 `model-select` chip 与发送 / 停止按钮（`composer-send` / `composer-stop`，32×32 圆形 `border-radius: 9999px`；发送主色实心、停止既有 danger 样式，互斥出现与可访问名不变）。`@container (max-width: 460px)` 时两个 chip 的 `.chip-label` SHALL `display: none`，461px 恢复，图标与 `aria-label` / `title` 始终保留。发送 / 停止按钮与 chip 的既有 testid、`aria-label`、`title` 不变。

#### Scenario: 卡内上下两层与卡下统计

- **WHEN** 渲染 composer（无待决接管）
- **THEN** `composer-card` 存在，`composer-input` 的 `bottom` ≤ `.composer-tools` 的 `top`，`usage-bar` 的 `top` ≥ `composer-card` 的 `bottom`；卡无 `overflow: hidden`，圆角 8px、边框 1px、底色 `--surface`、上内距 8px、行间距 12px；输入框无独立边框与底色、占满卡宽

#### Scenario: 底行顺序与按钮形态

- **WHEN** 读取底行控件位置与计算样式
- **THEN** `permission-select` 的 `x` 小于 `model-select` 的 `x`，`composer-send`（或运行中的 `composer-stop`）在 `model-select` 右侧；发送 / 停止按钮 32×32 且 `border-radius` 为 9999px；发送按钮 `aria-label` 与 `title` 为「发送」，停止按钮为「停止」/「正在取消」

#### Scenario: 窄容器只留图标

- **WHEN** `.composer-tools` 容器宽度为 460px，随后变宽到 461px
- **THEN** 460px 时两个控件内 `.chip-label` 计算 `display: none`、图标仍在、`aria-label` 与 `title` 仍是模式 / 模型全名；461px 时文案恢复

#### Scenario: 接管态不渲染输入卡

- **WHEN** 会话停在审批或问答待决
- **THEN** `approval-bar` / `question-bar` 出现在原输入卡位置，`composer-card` 数量为 0，`usage-bar` 仍在接管条下方

#### Scenario: 输入卡不裁剪浮层

- **WHEN** 在输入框上打开 `/` 命令面板或 `@` 提示
- **THEN** 浮层完整可见、位于输入框上方，不被输入卡裁切；模型 / 权限下拉仍完整可见

### Requirement: 已结束会话打开即自动恢复

打开 `status === "ended"` 且 `depth === 0` 的顶层会话时，壳 SHALL 自动发起一次 `POST /api/sessions/{id}/resume`（无请求体），MUST NOT 等待用户点击任何按钮；成功后以响应中的 `SessionEntry` 替换列表条目（状态转 `idle`）并**按与打开 idle 会话完全相同的路径重开连接**（snapshot 基线 → 无游标全量 durable 回放），MUST NOT 为 resume 特化连接逻辑，MUST NOT 在成功路径上先走或继续走 `/history/events`。打开已结束会话 SHALL NOT 渲染 `readonly-badge`「只读回放」徽标、`composer-ended` 只读说明条与 `composer-resume`「继续此会话」按钮。恢复在途与恢复失败时 composer SHALL 保持可输入（placeholder 保持「输入消息…」，MUST NOT 改写为恢复中或终态措辞）；恢复失败 SHALL 显示 `resume-error` 与 `resume-retry`（文案「重试」，`resuming` 时 `disabled`，且恢复中的重试保留 `resume-error` 可见），并尝试用 `GET /api/sessions/{id}/history/events?from=0` 回退加载历史记录（只喂投影，不置 `history_complete` 终态、不显示「回放完成」）；该回退端点也失败时（如 `SESSION_NOT_FOUND` 时宿主同样 404）壳 SHALL 忽略回退错误、画布保持为空，只显示 `resume-error` 与 `resume-retry`，不得抛错或改错文案。恢复失败后用户直接发送 SHALL 在发送路径里重新 `POST /resume`（成功则按活会话两段式重开连接并重试发送一次，失败只更新 `resume-error`），MUST NOT 把 composer 锁死。`depth > 0` 的子代理子会话 MUST NOT 自动 `/resume`（见「子代理呈现与父会话目录」）。恢复错误分类、并发去重与切换会话的清场见「历史会话续聊（resume）」。

#### Scenario: 顶层已结束会话打开即恢复

- **WHEN** 点击列表里一个 `status === "ended"`、`depth === 0` 的会话，宿主 `/resume` 返回 200 `{status: "idle"}`
- **THEN** 壳自动发出恰一次 `POST /api/sessions/{id}/resume`；条目的 `status` 转 `idle`；壳随后只走活会话两段式（`?snapshot=1` 与无游标 `/events`），不再请求 `/history/events`；`readonly-badge`、`composer-ended`、`composer-resume` 均不存在；`composer-input` 可用，发送的消息经活流到达画布

#### Scenario: 恢复失败仍有历史且可重试

- **WHEN** 自动恢复返回 `409 WORKSPACE_MISSING`，宿主仍保有该会话历史
- **THEN** `resume-error` 显示 `WORKSPACE_MISSING: <detail>`；画布经 `/history/events?from=0` 显示历史消息且没有 `stream-end[data-reason="history_complete"]`；`composer-input` 仍可用、placeholder 为「输入消息…」；`readonly-badge` / `composer-ended` / `composer-resume` 均不存在；`resume-retry` 可点，重试成功后该会话恢复可输入且 `resume-error` 消失；不点重试直接发送时 SHALL 先 `POST /resume` 再重试发送并收到回答

#### Scenario: 恢复失败且没有历史可回退

- **WHEN** 自动恢复返回 `SESSION_NOT_FOUND`（`/history/events?from=0` 同样 404）
- **THEN** `resume-error` 显示「宿主里找不到这个会话」；画布为空但不崩溃，无 `readonly-badge` / `composer-ended` / `composer-resume`；`composer-input` 仍可用、placeholder 为「输入消息…」；`resume-retry` 可点

#### Scenario: 恢复期间不重复提交

- **WHEN** 一次恢复请求尚未返回时，用户再次选中该会话（或尝试点击处于 `disabled` 的 `resume-retry`）
- **THEN** 壳不发起第二个 `POST /resume`，不改变列表条目状态；处于恢复中的 `resume-retry` 为 `disabled`（若 `resume-error` 正在显示）

#### Scenario: 子代理子会话不自动恢复

- **WHEN** 点击 `depth > 0` 的子会话（无论 `status`）
- **THEN** 壳不发 `POST /resume`，只走 `/history/events?from=0` 的只读查看（见「子代理呈现与父会话目录」）；`resumeSession` 对该会话也返回 `no-session` 且不发请求

