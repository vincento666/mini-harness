## ADDED Requirements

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

composer SHALL 在模型控件右侧的工具行提供权限控件（`data-testid="permission-select"`）。显示的唯一事实源是 durable 投影：**最后一条带 `approval` 的 `turn/start`** 的 `sandbox` / `approval`；没有这样的记录时回落 `session/start.payload` 的同名字段；两者都没有时显示 `—`。MUST NOT 只信本地状态或 POST 响应，刷新后 SHALL 从日志重建。模式 SHALL 由两条轴反查：`read-only` + `ask` → 「只读」，`workspace-write` + `ask` → 「工作区可写」，`danger-full-access` + `auto` → 「完全访问」；其它组合 SHALL 显示两轴文案「<档位名> · <审批名>」（如 `read-only` + `auto` 显示「只读 · 自动」），MUST NOT 归入三种标准模式之一。

控件 SHALL 与相邻的模型控件共用同一个 chip 形态（28px 高、无边框、圆角、hover `surface-hover`、16px 图标、13px/500 文案、chevron 打开时旋转、`prefers-reduced-motion: reduce` 下不旋转），聚焦 SHALL 用全局 2px 焦点环（MUST NOT `outline-none` 而无替代），MUST NOT 一个带描边一个无描边。composer 容器宽度 ≤460px 时 SHALL 只保留图标、隐藏文案，`aria-label` 与 `title` 仍给模式全名；宽度 >460px 时文案 SHALL 重新出现。触发器 SHALL 带 `aria-haspopup="menu"` 与 `aria-expanded`（打开为 `true`，关闭为 `false`）。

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

- **WHEN** 会话当前模式是「工作区可写」，composer 容器宽度为 460px，随后变宽到 461px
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

## MODIFIED Requirements

### Requirement: 会话列表、新建与关闭

壳 SHALL 用 `GET /api/sessions` 渲染左栏，分两段：**各工作区**（按 `order`）与末尾的**「未分组」组**。工作区 SHALL 是壳侧持久实体「一个目录 + 它自己的新建会话默认值」（见「工作区与工作区默认值」）；「未分组」组 SHALL 由会话的 `workspace` 字段不匹配任何工作区 `path` 的会话（含没有该字段的会话）派生，标题恒为「未分组」、恒排最后；它 MUST NOT 有**任何按钮**（没有「＋」、没有「…」菜单），MUST NOT 作为实体出现在 `workspaceState.workspaces[]` / `order[]` 里；点它的组头 SHALL 等价于「取消选中工作区」。两段组内均按 `created_at` 倒序；每项 SHALL 显示 `title` 与状态点，状态点与状态文案按「待决交互 ＞ 运行中 ＞ 空闲/已结束」分类：当前会话 SHALL 由 durable 投影里的未闭合 `approval/request` 与 `question/asked` 判出「等待审批」/「等待回答」（琥珀，传与画布同一 `decidedApprovals` 乐观集合），否则 `status === "running"` 为「运行中」（蓝），`idle` / `ended` 为灰；`status === "ended"` SHALL 优先于任何待决相位。**非当前会话没有 durable 投影，SHALL 只按宿主 `status` 分类，MUST NOT 伪造或推断其它会话的待决状态。** 状态文案 SHALL 进入行的 `title` 与读屏可访问名，状态点在两种状态间切换时 MUST NOT 改变行布局高度。`depth > 0` 的子会话 MUST NOT 出现在左栏（父会话目录属 S1），过滤 SHALL 发生在分组函数内（唯一落点）。页面可见时 SHALL 定期刷新列表（间隔不超过 10 秒），刷新失败 MUST NOT 清空已渲染列表。每组 SHALL 首屏最多显示 5 条并提供「显示更多」入口（每次增加 5 条），该展开状态 MUST NOT 持久化。

工作区组头 SHALL 是「文件夹图标 + 标题」（标题为空时取 `path` 末段），SHALL 可点选并带 `data-selected`；组头 MUST NOT 可折叠或展开（MUST NOT 渲染 chevron，MUST NOT 持有 collapse 状态）。组头右侧 SHALL 在 hover 时出现「＋」（`data-testid="new-session-in-<id>"`）与「…」菜单（「改分组名」「改分组默认值」「设为默认分组」「移除」）；这些图标按钮 SHALL 复用既有 `IconButton` 并同时提供 `aria-label` 与 `title`，MUST NOT 新造图标按钮组件。

左栏顶部 SHALL 是标题行（`data-testid="sidebar-header"`）：左侧标题文案为「会话」，右侧**恰有四个纯图标按钮**——`new-session-open`（`plus`）、`new-session-custom`（`edit`）、`new-workspace-open`（`folder-plus`）、`settings-open`（`gear`）；四个按钮 SHALL 复用既有 `IconButton`，各自同时提供 `aria-label` 与 `title`（依次为「新建会话」「自定义新建会话」「新建分组」「设置」），命中区 ≥ 24×24。左栏 MUST NOT 再有底部动作区——没有「新建工作区」「设置」两个文字按钮，也没有它们的占位容器。点 `new-session-open` SHALL **零表单**创建会话，落点为**最后一次选中的工作区**；选中态 SHALL 跨刷新保留（`workspaceState.lastSelectedWorkspaceId`，与工作区清单同一份持久化状态）。没有任何自建工作区、或从未选中过任何工作区时，落点 SHALL 是「未分组」组，此时请求体 MUST NOT 携带 `workspace` 键（宿主落到用户目录下的会话目录）。工作区组头的「＋」SHALL 等价于「选中该工作区 + 点 `new-session-open`」，请求体带 `workspace = workspace.path`（见「工作区内新建会话」）。

`new-session-custom` SHALL 打开既有「新建」面板（`data-testid="new-session-panel"`），且该面板 SHALL 渲染在**居中浮窗**里（`role="dialog"` + `aria-modal="true"`；浮窗的遮罩、关闭、焦点与滚动约束见「设置面板与主题」），MUST NOT 以行内或文档流内展开的方式出现、MUST NOT 撑开左栏。面板是唯一能覆盖全部请求体字段的入口（`provider` / `model` / `base_url` / `api_key_env` / `proxy` / `fixture` / `workspace` / `sandbox` / `approval` / `max_steps` / `window` / `reserve` / `append_system_prompt`），其目标工作区初始值 SHALL 是当前选中工作区（无选中时为「未分组」），字段按「工作区默认值 → 全局默认 `Settings`」的顺序预填，覆盖值 MUST NOT 写回工作区默认值。面板在没有任何工作区时 SHALL 在浮窗内联「先建分组」区块（含绝对路径与预设），MUST NOT 在未确定目标目录的情况下发出创建请求。空字段 SHALL 视为交给宿主默认。权限预设 SHALL 映射双轴：标准 = `workspace-write` + `ask`、只读 = `read-only` + `ask`、完全访问 = `danger-full-access` + `auto`；`health.capabilities` 未允许的档位 SHALL 禁用并写明原因，MUST NOT 仅靠 400 事后报错；工作区默认值里存了未获允许的档位时，新建 SHALL 回落「标准」，并在工作区组头显示回落角标（`title` 给原因）且面板顶部显示原因。

`new-workspace-open` SHALL 在同一个居中浮窗里打开新建分组表单（`data-testid="new-workspace-panel"`）：字段仍是 `path` / `title` / `preset` / `profile`，MUST NOT 增加目录选择器或其它字段；`path` 必须是绝对路径，提交后按「同路径复用 + 按键合并」写回 `shell:workspaces:1`（见「工作区与工作区默认值」），MUST NOT 发出 `POST /api/sessions`。三个浮窗面（设置、新建会话自定义、新建分组）SHALL 共用同一套浮窗外壳与关闭/焦点语义。

每个会话行 SHALL 在 hover 或键盘 focus 时显示图标化的会话项菜单（`IconButton`，`icon="more"`，命中区 ≥ 24px，`aria-label` 与 `title` 均为「<标题>」会话菜单，标题为空时用 `session_id` 前 8 位），MUST NOT 再渲染行内文字「关闭」按钮；菜单触发器所在行容器 SHALL 用 `focus-within` 保证键盘可达。分组菜单与会话项菜单 SHALL 都是**锚定浮层**：根节点 `position: fixed`、`role="menu"`，不参与文档流，MUST NOT 在列表里展开出一块行内容器、MUST NOT 挤压或推移相邻行；打开时触发器 SHALL `aria-expanded="true"` 并保持高亮底，关闭时 `aria-expanded="false"`；关闭方式 SHALL 是 Esc、点击浮层与触发器之外的区域、侧栏滚动、再次点触发器；打开与关闭 MUST NOT 改变左栏的高度、`scrollHeight` 或 `scrollTop`。菜单项 SHALL 是 `role="menuitem"`。菜单 SHALL 含「复制会话 ID」（写剪贴板；成功或失败都关闭菜单，失败静默、MUST NOT 阻塞或弹错）与「关闭会话」；「关闭会话」SHALL 只在 `status !== "ended"` 时出现。关闭会话 SHALL 先二次确认，文案写明「日志仍留在磁盘」。关闭走 `DELETE /api/sessions/{id}`，它只写 `session/end` 并保留句柄与日志：成功后壳 SHALL 刷新列表，该会话仍可见但状态为 `ended`（不得假定它会消失），若为当前会话则选中态回到空态。移除工作区 SHALL 只解除归属，MUST NOT 发送任何 `DELETE`、MUST NOT 删除目录、MUST NOT 影响该工作区下的会话（它们 SHALL 回到「未分组」组）。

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

### Requirement: 设置面板与主题

壳 SHALL 在左栏标题行的「设置」图标按钮（`data-testid="settings-open"`，`gear`）提供设置入口，打开**居中浮窗**（`data-testid="settings-panel"`，`role="dialog"` + `aria-modal="true"` + `aria-labelledby`）：遮罩 SHALL 覆盖整个视口；Esc、点击遮罩、浮窗右上角的关闭图标按钮 SHALL 关闭浮窗；打开时焦点 SHALL 进入浮窗（落在关闭按钮），关闭后 SHALL 还给 `settings-open`；Tab SHALL 在浮窗内首尾回绕，MUST NOT 跑出到侧栏或画布；内容超出时 SHALL 在浮窗内部滚动。打开与关闭 MUST NOT 改变左栏的高度、`scrollHeight` 或 `scrollTop`。浮窗至少包含四组：模型组合档案（`provider` / `model` / `base_url` / `api_key_env` / `proxy` / `window` / `reserve` 的具名组合，其中 `window` 是该模型的最大上下文、`reserve` 是保留预算）、新建默认值（审批预设、`max_steps`、`window`、`reserve`、workspace）、对话显示（主题）、宿主状态（`GET /health` 的 `protocol` / `features` / `capabilities`）。档案与默认值 SHALL 只存客户端 localStorage，且必须经 `runtime/prefs.ts`，`stores` MUST NOT 直接访问 localStorage。设置面板 MUST NOT 出现任何密钥值输入控件；`api_key_env` 只允许变量名。档案里的 `window` / `reserve` 坏值（非正整数、`window <= reserve`）SHALL 在读取时丢弃该键、保留档案其余字段，MUST NOT 阻塞加载。设置 MUST NOT 修改 host 启动参数；新建任务面板 SHALL 用选中档案与默认值预填，且允许逐次覆盖。宿主状态 SHALL 如实显示 `capabilities`；缺失字段显示 `—`，`approval_timeout_seconds == 0` 显示「无限」。「流式回到底部」偏好不在本 change（deferred）。

主题 SHALL 支持 `system` / `light` / `dark`，默认 `system`；`system` SHALL 通过 `prefers-color-scheme` 解析并在系统变化时实时响应；解析结果 SHALL 施加到根元素（`data-theme` 与 `color-scheme`），且 SHALL 持久化。坏值或缺键 SHALL 回落默认。主题切换 MUST NOT 写会话日志、MUST NOT 发请求。

过程折叠 SHALL 始终按轮生效（结束轮默认折叠、运行轮默认折叠、父行可手动展开），MUST NOT 提供「对话流节点自动折叠」开关；该开关及其存储键 SHALL 从设置面板与偏好中移除。

「显示原始状态码（调试）」默认关闭：关闭时围栏卡 MUST NOT 渲染 `<code>` 状态码块，只讲人话；开启后才在卡内露出 `code`。浅色主题下围栏卡的前景/背景 SHALL 由主题变量给出（`amber` 也走 CSS 变量），正文对比度 MUST NOT 低于中性正文。

#### Scenario: 设置是居中浮窗

- **WHEN** 点击标题行的 `settings-open`
- **THEN** 出现带遮罩的 `role="dialog"` + `aria-modal="true"` 浮窗，焦点落在关闭按钮；左栏的 `scrollHeight` 与 `scrollTop` 与打开前相同；按 Esc 后浮窗关闭且焦点回到 `settings-open`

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

过程折叠 SHALL 始终按轮生效（结束轮默认折叠、运行轮默认折叠、父行可手动展开），MUST NOT 提供「对话流节点自动折叠」开关；该开关及其存储键 SHALL 从设置面板与偏好中移除。

「显示原始状态码（调试）」默认关闭：关闭时围栏卡 MUST NOT 渲染 `<code>` 状态码块，只讲人话；开启后才在卡内露出 `code`。浅色主题下围栏卡的前景/背景 SHALL 由主题变量给出（`amber` 也走 CSS 变量），正文对比度 MUST NOT 低于中性正文。

#### Scenario: 无密钥值控件

- **WHEN** 打开设置面板并遍历所有输入控件
- **THEN** 不存在任何以密钥值为初值或提交目标的输入；`api_key_env` 只接收变量名

#### Scenario: 档案带最大上下文

- **WHEN** 在设置里保存一条档案，`window` 填 `128000`、`reserve` 填 `4096`，随后新建或切换会话
- **THEN** 新建请求体与 `POST .../model` 请求体都带这两个值；刷新后档案仍保留它们

#### Scenario: 档案预填新建面板

- **WHEN** 在设置中保存档案「验证端点 qwen」并新建任务
- **THEN** 新建面板的 provider/model/base_url/api_key_env/proxy 预填该档案值

#### Scenario: 设置浮窗不撑开侧栏

- **WHEN** 点击 `settings-open`
- **THEN** 出现 `role="dialog"`、`aria-modal="true"` 的 `settings-panel` 与遮罩；左栏的 `scrollHeight` 与 `scrollTop` 与点击前相同

#### Scenario: 焦点进入与归还

- **WHEN** 打开设置浮窗后按 Esc
- **THEN** 浮窗关闭，`document.activeElement` 是 `settings-open`；打开瞬间焦点已在浮窗内

#### Scenario: 遮罩与关闭按钮都能关且不发请求

- **WHEN** 点击遮罩，或点浮窗右上角的关闭图标按钮
- **THEN** 浮窗关闭，网络里没有 `GET /health` 之外的新请求，`localStorage` 里的偏好与关闭前相同

#### Scenario: Tab 在浮窗内回绕

- **WHEN** 焦点在浮窗内最后一个可聚焦元素上按 Tab
- **THEN** 焦点回到浮窗内第一个可聚焦元素，始终不落在左栏或画布上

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
