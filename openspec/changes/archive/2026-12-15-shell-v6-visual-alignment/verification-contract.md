# shell-v6-visual-alignment：验证契约

## 0. 目标与证据等级

**一句话目标**：把壳的 composer、过程行、Markdown 正文、设置浮窗与侧栏会话行收敛到一套与 DSH 一手实现对齐的视觉与排版语言，同时**不改协议、不写日志、不碰内核**。

**可观察行为（按层）**：

1. **设置浮窗单层与齿轮入口**：设置入口 `gear` 为真齿轮（带齿外轮廓 + 内圆）；壳内四个 `Dialog` 浮窗各只有一个 `role="dialog"`（在 `Dialog` 卡片上）、一个关闭图标控件 `dialog-close`（表单动作「取消」「确认」不算关闭控件）；内容面（含 `settings-panel`）无 dialog 语义、四边 padding 为 0、无第二层次卡片 / 第二关闭图标按钮；焦点落入与回焦、Tab 首尾回绕、Esc / 遮罩关闭且无新请求、不撑开侧栏不变（组件 + E2E）。
2. **composer 卡与卡下统计行**：输入卡圆角 8px / 1px 描边 / 底色 `--surface` / 上内距 8px / 行间距 12px；输入在上层（36px min-height、无独立描边、14px/24px）、底行左权限 chip 右模型 chip + 32×32 圆形发送 / 停止，≤460px 两个 chip 只留图标；卡下 `usage-bar` 一行文字显示轮 / 步、速率、四桶合计、缓存命中率、占用百分比，点击开账单；占用条与四桶分项移入账单（组件 + E2E）。
3. **过程行与共享扫光**：摘要行 24px、无圆角、无 hover 底色、hover 只升文字一档；展开体 `ml-6`、`border-left-width: 0`、`py-1 pl-1`、子行间 2px；活跃轮四处扫光共享同一时钟（根 `turn-block` 唯一 animation，四处只读 `--sweep-phase`，同刻相位相同；非活跃轮无动画；reduced-motion 静止）（静态 CSS 测试 + E2E）。
4. **Markdown 节奏与用户消息**：段落 / 标题 / 列表 / 引用 / `hr` / 行内 code 的 margin、padding、border 值与 DSH 一致（圆角偏差见一手对照表）；链接默认无下划线、hover / focus-visible 出点线；用户消息 `rounded-xl`（12px）、内距 10px 16px、底色 `--surface-raised`、无描边，助手正文无底色无边框无圆角（静态 / 组件 + E2E）。
5. **侧栏会话行**：单行 28px、圆角 4px、透明底、hover / focus-within / 菜单打开底色 `--surface-hover`；静置显示相对时间、hover / focus / 菜单打开时同槽位替换为 24×24 菜单按钮；无 `turns` 徽标；菜单项与关闭确认语义不变（组件 + E2E）。
6. **范围**：`git diff --name-only main...HEAD -- src/` 为空；`GET /api/health` 的 `protocol` 仍为 `1`；没有新增 durable 事件类型、`src/mini_harness` 零改动（命令取证）。

**证据等级**：1–5 = 跑到（vitest + Playwright Chromium 计算样式 / 几何）；6 = 跑到（git / 真实 host 子进程 `/api/health`）；真实效果 = 真实端点 + UAT。**安全所依赖的事实**：本 change 不改审批 / 权限语义与协议、不写日志、不触碰 `src/mini_harness`；零协议改动与零 `src/` 改动必须用命令取证（`git diff --name-only main...HEAD -- src/` 为空，`/api/health` 显示 `protocol:1`）。

**判据钉「值」不钉「形状」**：每条先列坏法清单，再写断言；能断言计算样式 / 坐标 / 文本值的地方不靠「存在类名」蒙混。

## 不验什么

- 不验 `src/mini_harness`、host、日志 schema、`protocol` 版本（零改动，只用命令取证未改动）。
- 不验 `UsageBillPanel` 的打开 / 关闭 / 导出（CSV / 事件日志）行为变更（保持既有，只验新增的四桶锚点与占用条落位）。
- 不验 DSH 自身的 dock / 搜索 / 拖拽 / 置顶归档 / 附件 / Plan chip / hero 两态 / 14 行上限 / 嵌套列表 4px（deferred 或不适用）。
- 不验像素级复刻、审美观感（UAT 人跑场次，待填）；不验 28px 卡圆角 / 20px 气泡圆角等已记 simplified 的偏差是否与 DSH 同像素。
- 不验 `prefers-color-scheme` 系统主题之外的浏览器兼容性（`@property` 仅 Chromium Playwright 验证）。
- 不验表格样式变化（明确不改）。
- 不验未列出的 `data-testid` 新增（允许新增统计行锚点；既有锚点除 `session-turns-*` 与 `settings-close` 外不改名）。

## DSH 一手对照点（0.3.0-rc.2 安装包 `app.asar`）

> 每个机制指到一手文件名与规则；无对照项写明「无对照」。结论只用 `aligned / simplified / deferred`。

| 机制 | DSH 一手（文件 / 规则） | mini 取值与结论 |
|---|---|---|
| 输入卡 | `dsh-client-ui-conversation/src/client/skeleton/InputBar.module.css` `.card`（`gap:12px; padding-top:8px; border:0; box-shadow: elevation-soft; border-radius: var(--dsw-radius-panel)=28px; background: specific-input-major`）、`.input`（`min-height:36px; padding:4px 8px 0 14px; font-size:14px; line-height:24px`）、`.row`（`padding:4px 8px 8px; gap:12px; container-type:inline-size`）、`.select`（`height:28px; padding:0 20px 0 8px; font-size:13px; font-weight:500`）、`.primary`（32×32、`999px`） | 内距 / 输入 / 圆形按钮对齐；圆角 8px（DSH 28px）、1px `--line` 边框 + `--surface`（DSH 0 布局边框 + hairline + `specific-input-major`）、底行 gap 8px（DSH 12px）→ `simplified`（proposal「DSH 对齐」simplified） |
| 卡下统计 | `ContextMeter.module.css` `.trigger`（`padding:1px 8px; font-size: calc(13px - 1px)=12px; tabular-nums; label-tertiary`） | 12px / `--fg-muted` / `tabular-nums` / `padding:1px 8px` → `aligned`；四桶与占用条进 `UsageBillPanel` 为 mini 自有（无对照），`aligned`（口径保留） |
| 用户气泡 | `dsh-client-ui-primitives/src/client/UserMessageBubble.module.css` `.bubble`（`border-radius: var(--dsw-radius-xl)=20px; padding:10px 16px; line-height:22px; background: var(--dsw-specific-bubble)`） | 内距 10px 16px、带底色对齐；圆角 12px（DSH 20px）、line-height 20px（DSH 22px）、底色映射 `--surface-raised` → `simplified` |
| 过程行 | `dsh-client-ui-primitives/.../DisclosureRow.module.css` `.row`（`height:24px; color: label-tertiary`、hover 只改 `color`）；`dsh-client-ui-tool/.../ToolRow.module.css` `.title/.summary`；`TurnProcessNodeView.module.css` `.root`（33px 含 8px 下内距 + 0.5px 底线） | 24px 行高、hover 仅升文字、无底色 → `aligned`；不取 33px / 0.5px 底线 → `simplified` |
| 侧栏会话行 | `dsh-client-ui-session-panel/src/client/SessionPanel.module.css` `[data-session-panel-row]`（`min-height:28px; padding:0 6px; border-radius: var(--dsw-radius-sm)=8px`）、`@media (hover:hover)` 下菜单 `opacity:0` → hover / `focus-within` / `[aria-expanded='true']` 时 `opacity:1` 且行底 `interactive-bg-hover` | 28px / `padding:0 6px` / 透明底 / 菜单打开保持底色 → `aligned`；圆角 4px（DSH 8px）、时间与菜单同槽互换（DSH 分列）、不区分 `hover:hover` 媒体 → `simplified` |
| 正文排版 | `dsh-client-ui-primitives/src/client/markdown/MarkdownText.module.css`（`p`/`h1-h3`/`h4`/`ul,ol`/`li+li`/`blockquote`/`hr`/`code`/`a`） | margin / padding / border / offset 对齐；行内 code 圆角 4px（DSH `radius-sm` 8px）→ `simplified`；嵌套列表 4px 不适用（mini 解析器扁平） |
| 圆角 token | `dsh-client-ui-theme/src/styles/base.css`（`--dsw-radius-xs:4px; sm:8px; md:12px; lg:16px; xl:20px; panel:28px`） | mini 用 Tailwind `rounded 4 / rounded-lg 8 / rounded-xl 12`，不与 DSH 同名 token 同值 → 已逐项记 `simplified` |
| 协议 / 日志 / 审批权限语义 | 无对照（本 change 不改） | `deferred`（仅布局移动，语义不变） |

## 判据（按行为）

| 行为 | 坏法清单 | 断言（值） |
|---|---|---|
| 设置单层 | 只删 settings-panel 的 role 但 `ownDialogRole` 还留着；Dialog 仍把语义让给内容面；关闭图标按钮仍两个；焦点仍落到首个输入 | 打开设置：`getAllByRole("dialog")` 长度 1 且 testid 为 `settings-dialog`；`settings-panel` 无 `role` / `aria-modal`；`settings-close` 数量 0、`dialog-close` 数量 1；`document.activeElement` 是 `dialog-close`；Esc 后焦点回 `settings-open`；新建会话 / 新建分组 / 风险确认三处 dialog testid 分别为 `new-session-dialog` / `new-workspace-dialog` / `permission-confirm` 且内容面无 `role="dialog"`；表单「取消」「确认」按钮保留且不计入关闭控件 |
| 设置浮窗交互不回归 | 去掉 Tab 陷阱；遮罩点击不关；打开撑开侧栏；关闭发请求 | Tab 从最后一个可聚焦元素按 Tab 回绕到第一个（仍在本浮窗内，activeElement 不在侧栏 / 画布）；点击遮罩关闭且除 `GET /api/health` 外无新请求；打开前后左栏 `scrollHeight` / `scrollTop` 相等；Esc 关闭后焦点回 `settings-open` |
| 设置内容面去第二层 | 只改设置不改其它三个面；内容面保留自带 `p-1` / `p-2` / border / bg | 四个内容面根节点计算样式：`padding-top/right/bottom/left` 全为 `0px`、`border-width: 0px`、`background-color` 透明或与 Dialog 相同；Dialog 卡片 `padding: 16px`（`p-4`）与 `bg-surface` |
| gear 图标 | 仍画旧圆 + 8 放射线；改了 icon 尺寸或 stroke | `settings-open` 内 svg `width=16 height=16 viewBox="0 0 16 16"`、`stroke="currentColor"`、`stroke-width=1.5`；图标含内圆（`circle` 或等效路径）且不含旧 8 射线路径；`aria-label`/`title` 仍「设置」 |
| composer 卡几何 | 卡仍 `border-t p-3` 根里堆三段；输入仍带独立描边；卡把浮层裁掉；上内距 / gap 写成别的值 | 渲染 composer：`composer-card` 的 `border-radius: 8px`、`border-top-width: 1px`、`background-color == --surface`、`padding-top: 8px`、`row-gap` / `gap: 12px`；`overflow: hidden` 不存在；`composer-input` 四边 `border-*-width: 0px`、`min-height: 36px`、`font-size: 14px`、`line-height: 24px`、`padding: 4px 8px 0 14px`、`width` 占满卡内宽 |
| 卡内上下与卡下统计 | 统计仍在输入上方；卡在接管时还渲染；接管时统计消失 | `composer-input` 的 `bottom` ≤ `.composer-tools` 的 `top`；`usage-bar` 的 `top` ≥ `composer-card` 的 `bottom`；待决时 `composer-card` 数量 0、`approval-bar` 存在、`usage-bar` 的 `top` ≥ 接管条 `bottom` |
| 底行顺序与圆按钮 | 权限 chip 仍在右 / 仍与模型相邻挤在一侧；发送仍是方角 28px；容器查询挪到整卡导致 460 判定漂移 | `permission-select` `x` < `model-select` `x` < `composer-send`（或 `composer-stop`）`x`；按钮 `width=height=32px`、`border-radius: 9999px`；`.composer-tools` 宽 460px 时两个 `.chip-label` `display:none`、461px 时 `display` 非 none；`aria-label` 仍含模式全名 / 「发送」/「停止」 |
| 统计行文本 | 统计行仍渲染占用条 / 四桶；轮 / 步数算错；命中率 / 百分比格式不对；无 usage 仍渲染 `usage-toggle` 或 `usage-folded`；无速率时正则失配 | 有 usage + window（有速率夹具）：`usage-bar` 文本按段断言含 `usage-turns`「\d+ 轮」、`usage-steps`「\d+ 步」、`usage-rate`「\d+ tok/s」、`usage-total`「\d+ tok」、`usage-cache-hit`「缓存 \d+\.\d%」、`usage-occupancy-percent`「◷\d+%」且各锚点间以 ` · ` 连接；无速率夹具（仅 `…` 或已结算无速率）时不含「tok/s」且不出现连续分隔符 ` ·  · `；`usage-turns` = 去重 `turn/start.payload.turn_id` 条数（多轮不同 `turn_id` 与缺 `turn_id` 各一例）、`usage-steps` = `collectUsage(records).steps.length`、`usage-total` = 四桶和、`usage-cache-hit` 按公式 1 位小数（分母 0 → `0.0%`）、`usage-occupancy-percent` = `round(ratio*100)%`；`usage-bar` 内 `usage-occupancy` / `usage-input` / `usage-cache-read` / `usage-cache-write` / `usage-output` 数量均为 0；点击 `usage-toggle` 后面板内这些锚点出现且数值等于 `collectUsage`；无 usage 时 `usage-empty=—`、`usage-toggle` 数量 0、`usage-occupancy-percent` 与 `usage-folded` 均不存在 |
| 占用条迁移到账单 | 占用条仍在画布；账单里不渲染条；reserve 线 / level / title 丢失；红态无 `occupancy-risk` | 打开账单：`usage-occupancy` 有 `data-level` / `data-ratio` / `title`（含已用、window、reserve 三值）与 `reserve-line` 的 `style.left = reserve/window*100%`；有 usage 但无 `window` 时打开账单，`usage-occupancy` 与 `reserve-line` 均不渲染；81% 时统计行百分比 `data-level=amber`、96% 时 `data-level=red` 且 `occupancy-risk` 文本「超窗风险」存在；统计行百分比 `title` 也含三值 |
| 过程行几何 | 行高仍 32px；摘要残留 `rounded-md`；hover 仍出整块底色；展开体仍 `border-l`；子行间距 / 内距不对 | 摘要行高 24±1px；`padding-left/right: 8px`；`border-radius: 0px`；hover 前后 `-surface` `background-color` 都是 `rgba(0,0,0,0)`；hover 后 `-summary` 文字色升一档、图标同色；展开体 `margin-left: 24px`、`border-left-width: 0px`、`padding: 4px 0 4px 4px`、背景透明；展开体内相邻子行 `top` 差 = 子行高 + 2px；chevron 旋转 90°；Esc 收起回焦；reduced-motion `transition-duration: 0s` |
| 共享扫光时钟 | 每个扫光元素仍各挂 animation；四处时间轴不同步；子行挂载晚时从 0 起算；reduced-motion 仍动 | 活跃轮 `turn-block` 的 `animation-name: sweep-phase`、`duration: 1.6s`、`timing-function: linear`、`iteration-count: infinite`；同一时刻读取父标题、子行标题、字符图标槽、木棉高亮层的 `--sweep-phase` 值完全相等；四处元素自身 `animation-name: none`；非活跃轮 `turn-block` 无 animation、标题 `--fg-muted`；chevron 无遮罩；reduced-motion 下根 `animation-name: none`、标题实色、图标无遮罩、木棉高亮层 `display:none`、`···` 仍在 |
| 扫光源码约束 | 四处各自再写一份 `animation: ... 1.6s`；端点引入色相；出现十六进制色值 | 静态读 `index.css`：存在 `@property --sweep-phase`（`inherits: true`）；唯一扫光 animation 声明在时钟宿主规则；`.status-shimmer` / `.icon-sweep` / `.kapok-sweep` 规则体不含 `animation`；渐变端点只引用 `--fg-muted` / `--fg-secondary`；无 `#hex`；两主题对比度仍 ≥4.5（既有 `status-shimmer.test.ts` 口径） |
| Markdown 节奏 | 只改组件类名但值仍是 `my-2` / `pl-5`；hr 仍是 1px border；inline code 没边框；链接仍有默认下划线；标题多出第三级字号 | E2E 计算样式：p margin 16px 0；h2/h3 margin 32px 0 16px；h4 margin 16px 0；ul margin 16px 0、padding-left 18px、相邻 li margin-top 6px；blockquote border-left 2px、padding-left 14px、margin-top 16px；hr height 0.5px、margin 32px 0、border-top-width 0；inline code border 0.5px、左右 padding 5px、radius 4px；链接默认 `text-decoration-line: none`，hover/focus 为 `underline` + `dotted` + offset 3px；h1/h2 同字号、h3/h4 同字号且两组不同；表格 / 安全 / 流式 / 回落测试全绿 |
| 用户消息与助手正文 | 用户消息仍圆角 6px / 内距 12×8 / 无底色；助手正文被误改出底色 / 边框；用户消息加了边框 | 用户消息 `background-color == --surface-raised`、`border-radius: 12px`、`padding: 10px 16px`、四边 border 0px；助手正文 `background-color: rgba(0,0,0,0)`、border 0px、radius 0px |
| 侧栏会话行 | 行高仍两行 / 卡片底；hover 时时间仍在且多出按钮；按钮静置可见；turns 徽标仍在；键盘 focus 不出按钮；菜单打开后时间又出现 | 行 `height: 28±1px`、`border-radius: 4px`；静置 `background-color: rgba(0,0,0,0)`、`session-time-*` `visibility: visible`、`session-menu-*` `visibility: hidden`；hover 后行底 `== --surface-hover`、时间 `visibility: hidden`、菜单触发器 `visibility: visible` 且 24×24；移开后恢复；键盘 Tab 聚焦行内控件后同样置换；打开菜单并移开指针后：菜单触发器仍可见、行底仍是 `--surface-hover`；`session-turns-*` 数量 0；菜单项逐字与 `aria-expanded` 不变 |
| 范围（零协议） | 顺手改 `src/` 或日志字段；新增 durable 事件 | `git diff --name-only main...HEAD -- src/` 输出为空；真实 host `GET /api/health` 的 `protocol == 1`；事件类型集合无新增；`openspec validate --all --strict` 35 项全绿（收尾归档后） |

## 坏法清单（变异种子）

1. **统计行开门条件**：只在 `report.hasUsage` 为真时渲染 `usage-toggle`，但无 usage 时把 `usage-empty` 与「流式 `…` 速率」一起藏掉（或反过来：无 usage 仍渲染 `◷0%` 或仍渲染 `usage-folded`）。
2. **占用条迁移半拉子**：把 `usage-occupancy` 从统计行删了却没在 `UsageBillPanel` 渲染（或渲染了但 `title` 只给两项 / 丢了 `reserve-line`）。
3. **共享扫光假同步**：给四处各自保留 `animation: status-sweep 1.6s linear infinite`，或只在同一容器内用同 `animation-delay: 0s`（元素挂载时刻不同 → 相位漂移）。
4. **会话行 hover 置换漂移**：时间不隐藏只叠加按钮；或只靠 `:hover` 不处理 `focus-within` / 菜单打开；或 hover 隐藏时间导致行内容横向跳动（槽位该叠放却删掉时间节点）。
5. **设置假单层**：删了 `settings-panel` 的 role 但 `Dialog` 的 `ownDialogRole={false}` 仍在、或内容面仍保留 `p-1` / `bg-surface` / 第二个关闭图标按钮。
6. **Markdown 只看类名不看值**：把 `my-2` 换成自定义类但在别处没生效（实测 margin 仍 8px）；或链接把 `underline` 留在静置态。
7. **过程行 hover 底色残留**：去掉了 `rounded-md` 但 `hover:bg-surface-hover` 还在（或残留 `rounded-md` 6px 圆角却只删了底色）。
8. **约束型变异**：统计行在 460px 容器下仍显示 chip 文案；输入卡加 `overflow-hidden` 裁掉 `/` 面板。
9. **内容面内距残留**：`SettingsPanel` 根节点留着 `p-1`（边框与底色都清掉时前述只看 border / bg 的断言测不出）。

## 待裁决

无（2026-12-15 人裁已结，见 proposal「人裁记录」与「开放项」；复核对齐偏差已记 simplified，见 proposal「DSH 对齐」）。
