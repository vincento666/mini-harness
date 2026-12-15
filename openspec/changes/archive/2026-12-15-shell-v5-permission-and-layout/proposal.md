# shell-v5-permission-and-layout：proposal

> 基线：`docs/prd-web-shell.md` §3.3（F5 composer）、§4.2（左栏）、§5 F5、`docs/roadmap.md`。**人裁（2026-12-14，本次会话）：① composer 的审批等级要「会话内可切换」；② 设置改成居中浮窗；③ 侧栏实体的界面文案改叫「分组」；④ 本轮一个 change 收口。** 上一 change `session-model-switch` 已把模型轴做成会话内可切换，并明确把审批轴留给 V5b（本 change）。

## 术语

- **权限模式（permission preset）**：壳侧给用户看的单一选择，取值为 `只读` / `工作区可写` / `完全访问`；每个模式映射到围栏的**两条独立轴** `sandbox` 与 `approval`（`readonly → read-only+ask`、`standard → workspace-write+ask`、`full → danger-full-access+auto`）。它是**壳侧名词**，宿主只认两条轴。
- **生效轮**：权限切换在轮边界装到 `SessionSettings.sandbox/approval` 上；正在跑的那一轮整轮仍用旧值。与模型切换同一条时间语义。
- **每轮真相**：`turn/start.payload` 里的 `sandbox` / `approval`。一条轮记录它**实际用了**什么；切换本身不另落事件（同 ADR-0065 的取舍）。
- **分组**：界面文案对「工作区」（目录 + 它的新建默认值）的称呼；规格与代码里的实体名仍是 `Workspace`，存储键不变。

## Why

- **权限烘焙在装配期，改一次要关会话**：`approval` / `sandbox` 只在 `POST /sessions` 与 `session/start` 里定；模型已经能在会话内切（`POST /sessions/{id}/model`），权限却还得重建会话——用户要停下来是因为「先只读看一遍，再放手让它改」这种节奏在 DSH / Claude Code / TRAE 里都是一次点击。
- **composer 缺这一项就是半成品**：PRD §5 F5 与 §4.1 的 composer 图里写着「权限」，模型控件已在同一行落地；不补权限，用户只能去会话头看只读徽标、回设置改默认值再新建会话。
- **侧栏三处交互和主流形态不一致**（用户原话）：新建会话 / 新建分组的入口跑到侧栏底部、设置会撑开侧栏继续滚动、「…」菜单是文档流内展开而不是浮层；按钮还是文字而不是图标。这几处不改，后面每一批视觉调整都要再碰同一段 DOM。
- **规格必须先改口**：`web-shell` 现在写「底部常驻：审批模式徽标（会话级，只读展示）」与「不做 composer 内切审批」，`host-protocol` 的冻结端点清单也没有权限端点；不改规格就动实现会两轴不一致。

## What Changes

- **宿主新端点（加法，`protocol` 仍 1）**：`POST /sessions/{id}/permission`，请求体 `{sandbox, approval}`（两键都必填，显式两条轴），返回 `{permission: {sandbox, approval}, applies: "next_turn", cursor}`。运行中的会话 SHALL 接受；已结束 / 不存在 → `404 SESSION_NOT_FOUND`；形状或取值非法 → `400 INVALID_ARGUMENT`；`danger-full-access` 或 `auto` 未被宿主启动开关放行 → `400 PERMISSION_UNAVAILABLE`（新错误码，带通用兜底，属加法演进）。失败 MUST NOT 改变任何状态。
- **内核**：`HostSession` 记 `pending_permission`；`_begin_turn` 在轮边界把两条轴装进 `env.settings`（与模型选择同一处、同一时刻）。围栏、子代理宽度、bash 沙箱参数都只读 `settings`，不新增判定路径。已结束会话的 `pending_permission` 与模型 pending 同寿命。
- **日志**：`turn/start` 补 `sandbox` / `approval`（该轮实际生效值）；旧记录缺字段时读取方回落 `session/start`。切换本身不落独立事件。`replay` 逐点不变。
- **resume**：`_reassemble_session` 用最后一条带 `approval` 的 `turn/start` 覆盖 `session/start` 的 `sandbox` / `approval`；没有则沿用 `session/start`。
- **壳 composer**：模型控件右侧新增权限控件（同形状：图标 + 文案 + chevron 的 28px chip，浮层下拉）；显示当前模式（最后一条带 `approval` 的 `turn/start` → `session/start` 按两轴反查模式），选中后 `POST /api/sessions/{id}/permission`，在新 `turn/start` 落地前显示「待生效」；选「完全访问」先弹风险确认（复选「我已了解风险，并愿意继续」）；宿主未双开对应开关时该项禁用并给原因；已结束会话禁用。
- **壳侧栏**：
  - 顶部标题行「会话」+ 四个图标按钮：新建会话（`plus`）、自定义新建会话（`edit`）、新建分组（`folder-plus`）、设置（`gear`）；删除底部「新建工作区」「设置」两个文字按钮。保留「自定义…」入口是因为它仍是唯一能覆盖全部请求体字段的表单（主规格既有约束），不能因图标化丢掉。
  - 「工作区」文案统一改为「分组」（含 `aria-label`、菜单项、空态与组头提示）；存储键与代码实体名不变。
  - 分组菜单、会话菜单从文档流内展开改成**锚定浮层**（绝对定位、圆角、阴影、点击外部 / Esc 关闭、打开时触发器保持高亮）；`+` / `…` 仍是 hover 才显形的纯图标按钮。
  - 新建会话（自定义）/ 新建分组表单与设置一起进**居中浮窗**（共用同一个 `Dialog` 组件：遮罩、Esc、焦点陷阱、内部滚动），侧栏高度与滚动不再被撑开。
- **视觉 token 对齐**：本 change 触碰的组件一律改用语义角色（`surface` / `surface-raised` / `surface-hover` / `line` / `line-strong` / `fg` / `fg-secondary` / `fg-muted`）与既有 CSS 变量，禁止一次性色值；行高、命中区、圆角、间距按 DSH 实测值（行 28px、行内菜单按钮 24×24、glyph 列 16px、面板圆角 `radius-lg`、浮层 160ms ease）。
- **ADR**：新增 `0067`（权限切换以 `turn/start` 为每轮真相，双轴显式、不新增 durable 事件类型）。
- **规格**：`host-api` ADDED（权限端点）+ MODIFIED（错误码固定映射补 `PERMISSION_UNAVAILABLE` 400、`auto` 审批约束限定为「该轮」）；`host-protocol` MODIFIED（冻结端点清单补一条加法端点）；`event-log` ADDED（`turn/start` 记录当轮权限）；`session` ADDED（会话内权限切换）+ MODIFIED（「唯一例外」改为「第一条例外」）；`web-shell` ADDED（composer 权限控件、分组文案）+ MODIFIED（左栏结构、会话头权限来源、设置面板形态）。
- **PRD 同步**：`docs/prd-web-shell.md` 的 §3.3 / §4.2 / §4.4 / §5 F5 与 R1 里「审批徽标只读展示」「不做 composer 内切审批」的口径要按本次人裁改掉，否则规格与 PRD 互相矛盾。

## 明确不做

- **不做 `auto-review`（自动审查）模式**：DSH 的第四档要「同一模型审查每次调用」，mini 没有这条管线；记 deferred，不伪造选项。
- **不做两条轴各自独立的 composer 控件**：composer 只给用户一个「权限模式」三选一；双轴是协议与内核的形状。要独立调轴走 API（登记为后续能力，不在本 change 出 UI）。
- **不做服务端权限目录**：宿主不提供 `GET /permission` 或 catalog；当前值由 durable 记录派生，候选是壳侧常量。
- **不做权限切换历史视图**：可观测性靠 `turn/start` 逐轮记录，不另做时间线条目与通知。
- **不做侧栏折叠 / 拖拽排序 / 搜索**：DSH 会话面板有这些，本 change 只收用户点名的三处。
- **不做新建分组的目录选择器**：仍是手填路径（既有表单字段不变）。
- **不碰右栏**：右栏页签与抽屉行为不变。

## DSH 对齐（一手，2026-12-14 调研；结论只用 aligned / simplified / deferred）

来源：本机安装的 **DeepSeek Harness 桌面版 0.3.0-rc.1**（`/Applications/DeepSeek Harness.app/Contents/Resources/app.asar`，版本取自 `Info.plist`），读取包内源码：`@deepseek-ai/dsh-client-ui-permission-presets`（`lib/client.js`、`src/client/PermissionSelect.module.css`、`PermissionRow.module.css`）、`@deepseek-ai/dsh-client-ui-session-panel`（`SessionPanel.module.css`、`ProjectRow.module.css`、`lib/client.js`）、`@deepseek-ai/dsh-client-ui-theme`（`src/styles/design-platform.css`）。这不是上游仓库快照，引用时按「本机安装包」标注；`docs/dsh-reference/` 未提供这几处细节。

- **aligned**：
  - 权限是**会话级、会话内可变**的状态，入口在 composer 输入区（`slot: conversation.input.permission`）与会话默认设置（`settings.general.group.display.item: permission`）两处；切换是每会话一次提交，不需要重建会话。
  - 模式词表 `read-only` / `workspace-write` / `danger-full-access` / `auto`；前三个的文案键是 `preset.readOnly` / `preset.workspaceWrite` / `preset.fullAccess`。
  - **危险档要二次确认**：选 `danger-full-access` 时先弹确认（标题「确认启用完全权限？」、正文说明风险、复选「我已了解这些风险，并愿意继续」，确认后才提交）；`auto` 档的确认文案是另一套（「这些风险」，措辞更强调实验性）。mini 没有 `auto` 档，只取前一套。
  - composer 触发器形状：`height:28px`、`border-radius: var(--dsw-radius-sm)`、`gap:4px`、`padding:0 4px 0 12px`、`font-size:13px/500`、`color:label-secondary`、hover 用 `interactive-bg-hover`、focus-visible 用 2px ring；16px 图标 + 省略文案 + 旋转 chevron；容器宽度 ≤460px 时**只丢文案保留图标**。
  - 行与菜单的几何：会话/面板行高 `28px`、行内边距 `0 6px`、圆角 `radius-sm`、图标列 `16px`、行尾「…」按钮 `24×24`（负 4px 外边距保持字形不动），hover 才显形，菜单打开时该行保持 hover 底色、触发器保持可见。
  - 浮层形态：会话面板用 `border-radius: radius-lg` + `elevation-panel`、进出 160ms `cubic-bezier(0.4,0,0.2,1)`，离开的浮层不再接收点击；普通行内菜单的动画更短（实测 40ms 进 / 80ms 出 / 10ms 位移），mini 统一用 160ms 一组时长。
  - 设计 token 分层：静态色阶（`--dsw-static-*`）→ 语义别名（`--dsw-alias-*`：`label-primary/secondary/tertiary`、`bg-layer-1`、`interactive-bg-hover/active`、`border-l2`、`state-business-primary`）；组件只读别名层。
- **simplified**：
  - DSH 的权限目录来自宿主（`permissionPresets.catalog()` 回 `defaultPreset` + `defaultOptions`，默认值可写回设置），壳提交的是**单个 preset id**；mini 把 preset 拆成两条轴提交，宿主只认 `sandbox` / `approval`，候选是壳侧三常量，无 catalog、无读端点（记 simplified + deferred）。
  - DSH 有第四档 `auto`（同模型审查）；mini 不做（deferred）。
  - DSH 的会话列表是「浮在 Chat 视口右侧 aside 层里的面板」（`--panel-clear: 40px`、最小 300px、可 dock）；mini 保持既有 240px 固定左栏，只把**组头 / 行内菜单**做成浮层。代价记 design §8。
  - DSH 的确认框与设置是它自己的组件体系；mini 用仓库现有的 `Dialog` 形态（遮罩 + 居中卡片），视觉参数取 DSH 的 token 语义，不逐像素照抄。
- **deferred**：`auto` 档、宿主权限目录与可写默认值、面板 dock / 拖拽 / 搜索、独立两轴 UI。

## 人裁记录（2026-12-14）

- **审批等级**：会话内可切换（不是只读展示）；后端要落端点，不是壳侧假开关。
- **设置**：居中浮窗（modal），不改侧栏高度。
- **命名**：界面文案用「分组」，规格与代码实体名保持 `Workspace`。
- **范围**：一个 change。
- **待裁（本 proposal 的开放项）**：composer 只给「权限模式」三选一（本 proposal 的口径，对齐 DSH），还是同时给两条轴各自的控件？默认按前者写规格，若要后者在 apply 前改 design。
