## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: 会话列表、新建与关闭

壳 SHALL 用 `GET /api/sessions` 渲染左栏，分两段：**各工作区**（按 `order`）与末尾的**「未分组」组**。工作区 SHALL 是壳侧持久实体「一个目录 + 它自己的新建会话默认值」（见「工作区与工作区默认值」）；「未分组」组 SHALL 由会话的 `workspace` 字段不匹配任何工作区 `path` 的会话（含没有该字段的会话）派生，标题恒为「未分组」、恒排最后；它 MUST NOT 有**任何按钮**（没有「＋」、没有「…」菜单），MUST NOT 作为实体出现在 `workspaceState.workspaces[]` / `order[]` 里；点它的组头 SHALL 等价于「取消选中工作区」。两段组内均按 `created_at` 倒序；每项 SHALL 显示 `title` 与状态点，状态点与状态文案按「待决交互 ＞ 运行中 ＞ 空闲/已结束」分类：当前会话 SHALL 由 durable 投影里的未闭合 `approval/request` 与 `question/asked` 判出「等待审批」/「等待回答」（琥珀，传与画布同一 `decidedApprovals` 乐观集合），否则 `status === "running"` 为「运行中」（蓝），`idle` / `ended` 为灰；`status === "ended"` SHALL 优先于任何待决相位。**非当前会话没有 durable 投影，SHALL 只按宿主 `status` 分类，MUST NOT 伪造或推断其它会话的待决状态。** 状态文案 SHALL 进入行的 `title` 与读屏可访问名，状态点在两种状态间切换时 MUST NOT 改变行布局高度。`depth > 0` 的子会话 MUST NOT 出现在左栏（父会话目录属 S1），过滤 SHALL 发生在分组函数内（唯一落点）。页面可见时 SHALL 定期刷新列表（间隔不超过 10 秒），刷新失败 MUST NOT 清空已渲染列表。每组 SHALL 首屏最多显示 5 条并提供「显示更多」入口（每次增加 5 条），该展开状态 MUST NOT 持久化。

工作区组头 SHALL 是「文件夹图标 + 标题」（标题为空时取 `path` 末段），SHALL 可点选并带 `data-selected`；组头 MUST NOT 可折叠或展开（MUST NOT 渲染 chevron，MUST NOT 持有 collapse 状态）。组头右侧 SHALL 在 hover 时出现「＋」（`data-testid="new-session-in-<id>"`）与「…」菜单（「改分组名」「改分组默认值」「设为默认分组」「移除」）；这些图标按钮 SHALL 复用既有 `IconButton` 并同时提供 `aria-label` 与 `title`，MUST NOT 新造图标按钮组件。

左栏顶部 SHALL 是标题行（`data-testid="sidebar-header"`）：左侧标题文案为「会话」，右侧**恰有四个纯图标按钮**——`new-session-open`（`plus`）、`new-session-custom`（`edit`）、`new-workspace-open`（`folder-plus`）、`settings-open`（`gear`）；四个按钮 SHALL 复用既有 `IconButton`，各自同时提供 `aria-label` 与 `title`（依次为「新建会话」「自定义新建会话」「新建分组」「设置」），命中区 ≥ 24×24。左栏 MUST NOT 再有底部动作区——没有「新建工作区」「设置」两个文字按钮，也没有它们的占位容器。点 `new-session-open` SHALL **零表单**创建会话，落点为**最后一次选中的工作区**；选中态 SHALL 跨刷新保留（`workspaceState.lastSelectedWorkspaceId`，与工作区清单同一份持久化状态）。没有任何自建工作区、或从未选中过任何工作区时，落点 SHALL 是「未分组」组，此时请求体 MUST NOT 携带 `workspace` 键（宿主落到用户目录下的会话目录）。工作区组头的「＋」SHALL 等价于「选中该工作区 + 点 `new-session-open`」，请求体带 `workspace = workspace.path`（见「工作区内新建会话」）。

`new-session-custom` SHALL 打开既有「新建」面板（`data-testid="new-session-panel"`），且该面板 SHALL 渲染在**居中浮窗**里（`role="dialog"` + `aria-modal="true"`；浮窗的遮罩、关闭、焦点与滚动约束见「设置面板与主题」），MUST NOT 以行内或文档流内展开的方式出现、MUST NOT 撑开左栏。面板是唯一能覆盖全部请求体字段的入口（`provider` / `model` / `base_url` / `api_key_env` / `proxy` / `fixture` / `workspace` / `sandbox` / `approval` / `max_steps` / `window` / `reserve` / `append_system_prompt`），其目标工作区初始值 SHALL 是当前选中工作区（无选中时为「未分组」），字段按「工作区默认值 → 全局默认 `Settings`」的顺序预填，覆盖值 MUST NOT 写回工作区默认值。面板在没有任何工作区时 SHALL 在浮窗内联「先建分组」区块（含绝对路径与预设），MUST NOT 在未确定目标目录的情况下发出创建请求。空字段 SHALL 视为交给宿主默认。权限预设 SHALL 映射双轴：标准 = `workspace-write` + `ask`、只读 = `read-only` + `ask`、完全访问 = `danger-full-access` + `auto`；`health.capabilities` 未允许的档位 SHALL 禁用并写明原因，MUST NOT 仅靠 400 事后报错；工作区默认值里存了未获允许的档位时，新建 SHALL 回落「标准」，并在工作区组头显示回落角标（`title` 给原因）且面板顶部显示原因。

`new-workspace-open` SHALL 在同一个居中浮窗里打开新建分组表单（`data-testid="new-workspace-panel"`）：字段仍是 `path` / `title` / `preset` / `profile`，MUST NOT 增加目录选择器或其它字段；`path` 必须是绝对路径，提交后按「同路径复用 + 按键合并」写回 `shell:workspaces:1`（见「工作区与工作区默认值」），MUST NOT 发出 `POST /api/sessions`。三个浮窗面（设置、新建会话自定义、新建分组）SHALL 共用同一套浮窗外壳与关闭/焦点语义。

每个会话行 SHALL 是单行 28px（最小高度 28px、`padding: 0 6px`、圆角 4px、默认底色透明，hover / `focus-within` / 菜单打开时底色 `--surface-hover`）：状态点 + 标题（单行 `truncate`）+ trailing 槽位（相对时间 `text-xs --fg-muted tabular-nums`，`data-testid="session-time-<id>"`）。会话行 MUST NOT 再渲染 `turns` 计数徽标（`session-turns-*` 锚点移除；轮 / 步计数只在 composer 卡下统计行展示，见「计量、窗口预算与压缩呈现」）。trailing 槽位 SHALL 以同一网格单元叠放时间与图标化的会话项菜单触发器（`IconButton`，`icon="more"`，命中区 ≥ 24px，`aria-label` 与 `title` 均为「<标题>」会话菜单，标题为空时用 `session_id` 前 8 位，`data-testid="session-menu-<id>"`）：静置只显示时间、触发器不可见（`visibility: hidden`）；hover / `focus-within` / 菜单打开时 SHALL 隐藏时间（`visibility: hidden`，占位不塌缩）并在同一槽位显示触发器。MUST NOT 再渲染行内文字「关闭」按钮；菜单触发器所在行容器 SHALL 用 `focus-within` 保证键盘可达。分组菜单与会话项菜单 SHALL 都是**锚定浮层**：根节点 `position: fixed`、`role="menu"`，不参与文档流，MUST NOT 在列表里展开出一块行内容器、MUST NOT 挤压或推移相邻行；打开时触发器 SHALL `aria-expanded="true"` 并保持高亮底，关闭时 `aria-expanded="false"`；关闭方式 SHALL 是 Esc、点击浮层与触发器之外的区域、侧栏滚动、再次点触发器；打开与关闭 MUST NOT 改变左栏的高度、`scrollHeight` 或 `scrollTop`。菜单项 SHALL 是 `role="menuitem"`。菜单 SHALL 含「复制会话 ID」（写剪贴板；成功或失败都关闭菜单，失败静默、MUST NOT 阻塞或弹错）与「关闭会话」；「关闭会话」SHALL 只在 `status !== "ended"` 时出现。关闭会话 SHALL 先二次确认，文案写明「日志仍留在磁盘」。关闭走 `DELETE /api/sessions/{id}`，它只写 `session/end` 并保留句柄与日志：成功后壳 SHALL 刷新列表，该会话仍可见但状态为 `ended`（不得假定它会消失），若为当前会话则选中态回到空态。移除工作区 SHALL 只解除归属，MUST NOT 发送任何 `DELETE`、MUST NOT 删除目录、MUST NOT 影响该工作区下的会话（它们 SHALL 回到「未分组」组）。

#### Scenario: 列表按工作区归组

- **WHEN** 存在工作区 A（路径 `p/a`）与工作区 B（路径 `p/b`），以及一个 `workspace` 字段不属于任何工作区的会话
- **THEN** 左栏依次显示 A、B 两个工作区和最后的「未分组」组，组内按 `created_at` 倒序，三个组都显示对应会话的状态点

#### Scenario: 已结束会话仍可见

- **WHEN** 工作区 A 下有一个 `status=ended` 的会话
- **THEN** 它仍显示在 A 组内，状态点为 ended，不是因为「已结束」被隐藏

#### Scenario: 「未分组」组没有任何按钮且点组头即取消选中

- **WHEN** 左栏渲染「未分组」组（鼠标 hover 在组头上）
- **THEN** 组头既没有「＋」也没有「…」菜单，没有任何图标按钮；它始终排在所有工作区之后；点击它的组头后当前选中工作区被清空（标题行新建会话的落点回到「未分组」）

#### Scenario: 工作区组头不可折叠

- **WHEN** 点击某工作区组头（或再次点击）
- **THEN** 该组的会话列表始终可见，组头不出现 chevron，也不存在折叠/展开状态（再次点击只是保持选中）

#### Scenario: 显示更多

- **WHEN** 某工作区下已有 7 个会话
- **THEN** 首屏只显示最近 5 个，点击「显示更多」后显示 7 个；刷新页面后回到 5 个

#### Scenario: 标题行四个图标入口

- **WHEN** 渲染左栏
- **THEN** 标题行文本是「会话」，右侧恰有四个纯图标按钮，`data-testid` 依次为 `new-session-open`、`new-session-custom`、`new-workspace-open`、`settings-open`，每个按钮的 `aria-label` 与 `title` 都非空、命中区都不小于 24×24；左栏里没有「新建工作区」或「设置」的文字按钮

#### Scenario: 标题行新会话在未选中工作区时落「未分组」

- **WHEN** 没有任何自建工作区（或点选「未分组」组头取消了选中），用户点击标题行的 `new-session-open`
- **THEN** 发出 `POST /api/sessions`，请求体不含 `workspace` 键，创建一个「未分组」组会话，不展开任何表单与浮窗

#### Scenario: 标题行新会话落到最后一次选中的工作区且刷新后保留

- **WHEN** 用户点选工作区 B 的组头，再点击标题行的 `new-session-open`；随后刷新页面并再次点击它
- **THEN** 两次请求体的 `workspace` 都等于 B 的 `path`，新会话都出现在 B 组内

#### Scenario: 分组菜单是浮层且不撑开侧栏

- **WHEN** hover 某工作区组头并点击「…」
- **THEN** 菜单根节点是 `position: fixed` 的 `role="menu"`，触发器 `aria-expanded="true"` 且保持高亮底；左栏的 `scrollHeight` 与 `scrollTop` 与打开前相同

#### Scenario: 侧栏滚动关闭菜单

- **WHEN** 分组菜单打开时滚动左栏
- **THEN** 菜单关闭且触发器 `aria-expanded` 变回 `false`；该次滚动不选中任何会话、不发请求

#### Scenario: 缺省字段交给宿主

- **WHEN** 自定义面板只填 `provider: "mock"` 与 `fixture`，其余留空后创建
- **THEN** 壳发出的请求体不含空字段，`POST /api/sessions` 返回 `201` 后进入该会话

#### Scenario: 自定义新建在浮窗里

- **WHEN** 点击 `new-session-custom`
- **THEN** `new-session-panel` 的最近 `role="dialog"` 祖先存在且 `aria-modal="true"`、遮罩可见；左栏 `scrollHeight` 与点击前相同；关闭浮窗后焦点回到 `new-session-custom`

#### Scenario: 新建分组表单在浮窗里

- **WHEN** 点击 `new-workspace-open`，在浮窗里填 `path=/w/a`、`title=甲`、`preset=standard` 后提交
- **THEN** `new-workspace-panel` 位于 `role="dialog"` 内；`localStorage["shell:workspaces:1"]` 增加一条 `path` 为 `/w/a`、`title` 为 `甲` 的记录，浮窗关闭，网络里没有 `POST /api/sessions`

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

### Requirement: 设置面板与主题

壳 SHALL 在左栏标题行的「设置」图标按钮（`data-testid="settings-open"`，`gear`）提供设置入口，打开**居中浮窗**（`data-testid="settings-dialog"`：`role="dialog"` + `aria-modal="true"` + `aria-labelledby="settings-title"`）：浮窗语义（`role` / `aria-modal` / `aria-labelledby`）、覆盖整个视口的遮罩、Esc、点击遮罩、右上角唯一的关闭图标按钮（`data-testid="dialog-close"`，`aria-label` 与 `title` 为「关闭」）、焦点陷阱、打开入焦与关闭回焦 SHALL 全部由统一的 `Dialog` 外壳拥有；壳内四个使用 `Dialog` 的浮窗（设置、自定义新建、新建分组、完全访问风险确认）SHALL 共用同一套 `Dialog` 外壳与语义。内容面（含 `data-testid="settings-panel"`）MUST NOT 再挂 `role="dialog"` / `aria-modal` / `aria-labelledby`、MUST NOT 自带关闭图标按钮（表单动作按钮「取消」「确认」不算关闭控件、保留既有行为）、MUST NOT 再套第二层外框 / 底色 / 外内距（根节点四边 padding 为 0）。打开时焦点 SHALL 落在 `dialog-close`，关闭后 SHALL 还给 `settings-open`；Tab SHALL 在浮窗内首尾回绕，MUST NOT 跑出到侧栏或画布；内容超出时 SHALL 在浮窗内部滚动。打开与关闭 MUST NOT 改变左栏的高度、`scrollHeight` 或 `scrollTop`。浮窗至少包含四组：模型组合档案（`provider` / `model` / `base_url` / `api_key_env` / `proxy` / `window` / `reserve` 的具名组合，其中 `window` 是该模型的最大上下文、`reserve` 是保留预算）、新建默认值（审批预设、`max_steps`、`window`、`reserve`、workspace）、对话显示（主题）、宿主状态（`GET /health` 的 `protocol` / `features` / `capabilities`）。档案与默认值 SHALL 只存客户端 localStorage，且必须经 `runtime/prefs.ts`，`stores` MUST NOT 直接访问 localStorage。设置面板 MUST NOT 出现任何密钥值输入控件；`api_key_env` 只允许变量名。档案里的 `window` / `reserve` 坏值（非正整数、`window <= reserve`）SHALL 在读取时丢弃该键、保留档案其余字段，MUST NOT 阻塞加载。设置 MUST NOT 修改 host 启动参数；新建任务面板 SHALL 用选中档案与默认值预填，且允许逐次覆盖。宿主状态 SHALL 如实显示 `capabilities`；缺失字段显示 `—`，`approval_timeout_seconds == 0` 显示「无限」。「流式回到底部」偏好不在本 change（deferred）。

主题 SHALL 支持 `system` / `light` / `dark`，默认 `system`；`system` SHALL 通过 `prefers-color-scheme` 解析并在系统变化时实时响应；解析结果 SHALL 施加到根元素（`data-theme` 与 `color-scheme`），且 SHALL 持久化。坏值或缺键 SHALL 回落默认。主题切换 MUST NOT 写会话日志、MUST NOT 发请求。

过程折叠 SHALL 始终按轮生效（结束轮默认折叠、运行轮默认折叠、父行可手动展开），MUST NOT 提供「对话流节点自动折叠」开关；该开关及其存储键 SHALL 从设置面板与偏好中移除。

「显示原始状态码（调试）」默认关闭：关闭时围栏卡 MUST NOT 渲染 `<code>` 状态码块，只讲人话；开启后才在卡内露出 `code`。浅色主题下围栏卡的前景/背景 SHALL 由主题变量给出（`amber` 也走 CSS 变量），正文对比度 MUST NOT 低于中性正文。

#### Scenario: 设置是居中浮窗

- **WHEN** 点击标题行的 `settings-open`
- **THEN** 出现带遮罩的 `role="dialog"` + `aria-modal="true"` 浮窗（`settings-dialog`）；`settings-panel` 位于其内且自身不带 `role` / `aria-modal`；唯一关闭图标控件是 `dialog-close`；焦点落在 `dialog-close`；左栏的 `scrollHeight` 与 `scrollTop` 与打开前相同；按 Esc 后浮窗关闭且焦点回到 `settings-open`

#### Scenario: 单层 dialog 与唯一关闭控件

- **WHEN** 分别打开设置、自定义新建、新建分组与完全访问风险确认四个浮窗
- **THEN** 每个浮窗中 `role="dialog"` 节点只有一个且是 `Dialog` 卡片（`settings-dialog` / `new-session-dialog` / `new-workspace-dialog` / `permission-confirm`），内容面（`settings-panel` / `new-session-panel` / `new-workspace-panel`）MUST NOT 带 `role="dialog"` 或 `aria-modal`；关闭图标控件只有 `dialog-close` 一个，不存在 `settings-close` 文字按钮（表单动作「取消」「确认」不算关闭控件）

#### Scenario: 遮罩与关闭图标都能关且不发请求

- **WHEN** 点击遮罩，或点浮窗右上角的 `dialog-close`
- **THEN** 浮窗关闭，网络里没有 `GET /health` 之外的新请求，`localStorage` 里的偏好与关闭前相同；内容面的「取消」动作仍按其既有行为关窗（不算关闭控件）

#### Scenario: Tab 不跑出浮窗

- **WHEN** 设置浮窗打开时连续按 Tab
- **THEN** 焦点在浮窗内首尾回绕，不落到侧栏按钮或画布输入框

#### Scenario: 无密钥值控件

- **WHEN** 打开设置面板并遍历所有输入控件
- **THEN** 不存在任何以密钥值为初值或提交目标的输入；`api_key_env` 只接收变量名

#### Scenario: 档案带最大上下文

- **WHEN** 在设置里保存一条档案，`window` 填 `128000`、`reserve` 填 `4096`，随后新建或切换会话
- **THEN** 新建请求体与 `POST .../model` 请求体都带这两个值；刷新后档案仍保留它们

#### Scenario: 档案预填新建面板

- **WHEN** 在设置中保存档案「验证端点 qwen」并新建任务
- **THEN** 新建面板的 provider/model/base_url/api_key_env/proxy 预填该档案值

#### Scenario: 跟随系统

- **WHEN** 主题为 `system` 且系统配色在浅色与深色间切换
- **THEN** 根元素 `data-theme` 与 `color-scheme` 同步变化，无需刷新

#### Scenario: 主题持久化

- **WHEN** 选择「深色」后刷新页面
- **THEN** 页面仍为深色，且未发出任何与主题相关的请求

#### Scenario: 没有自动折叠开关

- **WHEN** 打开设置面板的「对话显示」组
- **THEN** 只有主题选项，没有「对话流节点自动折叠」开关；localStorage 里不存在该偏好键

#### Scenario: 宿主状态只读

- **WHEN** 打开设置面板查看宿主状态
- **THEN** 数值来自 `GET /health`；缺失字段显示 `—`；`approval_timeout_seconds` 为 0 时显示「无限」；面板内没有修改 host 参数的控件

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

### Requirement: composer 权限选择与会话内切换

composer SHALL 在输入卡底行左侧提供权限控件（`data-testid="permission-select"`），其右侧是模型控件与发送 / 停止按钮。显示的唯一事实源是 durable 投影：**最后一条带 `approval` 的 `turn/start`** 的 `sandbox` / `approval`；没有这样的记录时回落 `session/start.payload` 的同名字段；两者都没有时显示 `—`。MUST NOT 只信本地状态或 POST 响应，刷新后 SHALL 从日志重建。模式 SHALL 由两条轴反查：`read-only` + `ask` → 「只读」，`workspace-write` + `ask` → 「工作区可写」，`danger-full-access` + `auto` → 「完全访问」；其它组合 SHALL 显示两轴文案「<档位名> · <审批名>」（如 `read-only` + `auto` 显示「只读 · 自动」），MUST NOT 归入三种标准模式之一。

控件 SHALL 与模型控件共用同一个 chip 形态（28px 高、无边框、圆角、hover `surface-hover`、16px 图标、13px/500 文案、chevron 打开时旋转、`prefers-reduced-motion: reduce` 下不旋转），聚焦 SHALL 用全局 2px 焦点环（MUST NOT `outline-none` 而无替代），MUST NOT 一个带描边一个无描边。`.composer-tools` 容器宽度 ≤460px 时 SHALL 只保留图标、隐藏文案，`aria-label` 与 `title` 仍给模式全名；宽度 >460px 时文案 SHALL 重新出现。触发器 SHALL 带 `aria-haspopup="menu"` 与 `aria-expanded`（打开为 `true`，关闭为 `false`）。

下拉 SHALL 是锚定在触发器上的浮层（`role="menu"`、`position: fixed`），恰有三项且顺序为「只读」「工作区可写」「完全访问」；候选是壳侧常量，MUST NOT 读 `Settings.profiles`、MUST NOT 因设置里没有档案而减少选项、MUST NOT 出现第四项（没有「自动审查」）。当前模式对应的项 SHALL 高亮并带 `data-active="true"`，其余项 `data-active="false"`；`custom` 组合时三项都是 `data-active="false"`。不可用的项 SHALL `disabled` 并给出 `title` 与行内原因。菜单项 SHALL 是 `role="menuitem"`，命中区高度 ≥ 24px。点击当前模式对应的项 SHALL 只关闭下拉，MUST NOT 发请求、MUST NOT 弹确认。Esc、点击浮层与触发器之外的区域 SHALL 关闭下拉且不改变任何状态；composer 不在侧栏滚动容器内，侧栏滚动 MUST NOT 关闭这个下拉。

选择「只读」SHALL 发 `POST /api/sessions/{id}/permission`，请求体恰为 `{"sandbox":"read-only","approval":"ask"}`；「工作区可写」→ `{"sandbox":"workspace-write","approval":"ask"}`；两者 MUST NOT 出现第三个键。「完全访问」SHALL 先打开风险确认浮窗（`role="dialog"` + `aria-modal="true"`，正文说明会绕过工作区边界与审批，含复选「我已了解这些风险，并愿意继续」），确认按钮在勾选前 SHALL `disabled`；取消、Esc、点遮罩 SHALL 关闭浮窗且 MUST NOT 发出请求；勾选并确认后 SHALL 发 `{"sandbox":"danger-full-access","approval":"auto"}`。切换 MUST NOT 发 `POST /api/sessions`、MUST NOT 新建或重建会话、MUST NOT 清空画布、草稿或回放状态、MUST NOT 改写工作区（分组）默认值。

响应 2xx 后控件 SHALL 显示「待生效」（`data-testid="permission-pending"`），直到该会话出现一条 `seq` 大于响应 `cursor` 的 `turn/start` 才去掉；MUST NOT 在响应返回时把新模式当作已生效。响应失败（`PERMISSION_UNAVAILABLE` / `INVALID_ARGUMENT` / `SESSION_NOT_FOUND`）SHALL 显示人话错误、保留切换前的模式、MUST NOT 渲染「待生效」、MUST NOT 回落、MUST NOT 自动重试（同一次操作只发一次请求）。

「完全访问」项 SHALL 只在 `GET /health` 的 `capabilities.allow_danger_full_access` 与 `allow_auto_approval` 同时为 `true` 时可选；任一为 `false` 或缺失时该项 SHALL `disabled` 并给出 `title` 与行内说明指出缺哪个启动开关，点击 MUST NOT 发请求。`status === "ended"` 的会话（只读回放）SHALL 禁用触发器并给出 `title` 原因，点击 MUST NOT 展开下拉或发请求。会话 `running` 时控件 SHALL 保持可用（切换在下一轮生效），MUST NOT 因此取消当前轮。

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

#### Scenario: 已结束会话禁用

- **WHEN** 当前会话 `status=ended`（只读回放）
- **THEN** 触发器 `disabled`、`title` 说明原因；点击不展开下拉、不发任何请求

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

### Requirement: 会话头

中栏画布顶部、视图 tab 之上 SHALL 常驻当前会话的会话头，取代既有「会话 <title>」那一行；标题元素 SHALL 继续带 `data-testid="canvas-current"`，`status === "ended"` 时 SHALL 继续渲染 `readonly-badge`「只读回放」。`currentSessionId === null` 时 MUST NOT 渲染会话头（空态仍只由 `canvas-empty` 表达）。会话头数据只来自 `projection.records`（MUST NOT 用按回放游标裁剪的记录）与 `GET /api/sessions` 条目，MUST NOT 因渲染会话头发起任何网络请求。

会话头 SHALL 显示：标题（会话条目 `title` → `session_id` 前 8 位 → 「会话」）、`session_id` 短形（前 8 位，等宽，`title` 给完整 id）、工作区（`session/start.payload.workspace` → 会话条目 `workspace` → 「宿主默认目录」）、模型组合（最后一条带 `provider` 的 `model/request` 的 `provider` / `model` → `session/start.payload` 的 `provider` / `model`；`model` 非空显示 `provider/model`，为空时只显示 `provider`）、权限（**最后一条带 `approval` 的 `turn/start`** 的 `sandbox` / `approval` → `session/start.payload` 的同名字段；审批显示 `ask`→「询问」/`auto`→「自动」，沙箱三值照原文）、状态徽标（与左栏同一 `SessionBadge` 分类，传同一 `decidedApprovals` 乐观集合）。字段缺失 SHALL 渲染 `—`（工作区缺失渲染「宿主默认目录」），MUST NOT 用默认值、当前设置或其它会话的值补齐。**同上来源**的 `sandbox === "danger-full-access"` 时 SHALL 另渲染常驻红色「完全访问」徽标（与状态徽标分离，`data-testid="session-header-danger"`）；权限切回非危险档后该徽标 SHALL 消失。每个字段的 `title` SHALL 给出原始值或全文（标题、路径、`approval=` / `sandbox=` 原文），保证界面可追溯到日志。只读与已结束会话 SHALL 同样按历史投影里最后一条带选择的 `model/request`、最后一条带 `approval` 的 `turn/start` → `session/start` 渲染；这些记录不在已加载窗口内时按缺失处理。切换会话时头部 SHALL 随会话重算，MUST NOT 重建画布与 composer 的 DOM 身份。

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
- **THEN** 头部仍显示会话条目里的标题与状态，工作区按条目 `workspace` 或「宿主默认目录」，模型/审批/沙箱显示 `—`，不发起补拉请求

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

### Requirement: 历史回放与列表呈现

选中 `ended` 会话时壳 SHALL 在会话头显示「只读回放」徽标。左栏会话项 SHALL 显示状态点、标题与相对创建时间，MUST NOT 渲染 `turns` 徽标（`session-turns-*` 锚点移除；轮 / 步计数只在打开会话后的 composer 卡下统计行展示，见「会话列表、新建与关闭」）；标题 SHALL 带完整文本的 `title`。首次加载会话列表期间 SHALL 显示加载文案；刷新失败 SHALL 保留已渲染列表（现有行为）。状态点 SHALL 按「会话列表、新建与关闭」的分类（待决交互 ＞ 运行中 ＞ 空闲/已结束）呈现：当前会话可由 durable 投影判待决，非当前会话 MUST NOT 伪造或推断待决态。

#### Scenario: 只读徽标

- **WHEN** 选中一个 `status === "ended"` 的会话
- **THEN** 会话头出现「只读回放」徽标；选中 `idle` 或 `running` 会话时不出现

#### Scenario: 左栏会话项无轮次徽标

- **WHEN** 列表项含 `turns = 3` 的会话与 `turns = 0` 的新会话
- **THEN** 两项都显示状态点、标题与相对时间，不出现「3 轮」或任何轮次徽标；`session-turns-*` 数量为 0

#### Scenario: 加载态

- **WHEN** 首次请求 `GET /sessions` 尚未返回
- **THEN** 左栏显示「正在加载会话…」，不显示「暂无会话」
