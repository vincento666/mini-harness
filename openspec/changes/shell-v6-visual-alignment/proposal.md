# shell-v6-visual-alignment：proposal

> 基线：`docs/prd-web-shell.md` §3.3（范式取舍）、§4.2（左栏）、§4.3（中栏与 composer）、§4.5（折叠行规范）、§4.6（正文富文本）、§5 F5 / F12 / F16、§6 时序；`docs/roadmap.md`。
>
> **人裁（2026-12-15，本次会话）**：① 侧栏会话行的 hover 操作本轮**只放现有能力**（复制会话 ID / 关闭会话），「置顶 / 归档」只做视觉位置预留，不新增协议、不改存储；② 五项视觉对齐**合成一个 change**；③ 本 change **零协议改动**（`protocol` 仍为 `1`，不新增 durable 事件类型，不改 host / 内核 / 日志）；④ 过程行摘要行高改 **24px**（对齐 DSH `DisclosureRow` / `ToolRow` 实录，不是 28px）；⑤ 卡下统计**只留文字**，窗口占用条与四桶分项数值移入既有用法账单面板（`UsageBillPanel`）；⑥ 用户消息**完全对齐 DSH 带底色的圆角气泡样式**（`rounded-xl`、内距 10px 16px、`--surface-raised` 底色；DSH 源 token 为 `--dsw-specific-bubble`，mini 不增语义 token 故映射到既有 `--surface-raised`）；助手回复正文维持 DSH 的无底色、无边框、无圆角（现状，不改）；⑦ 侧栏会话行去掉 `turns` 徽标，轮 / 步计数只在打开会话后的 composer 卡下统计行展示；会话行静置显示相对时间，hover / 键盘 focus / 菜单打开时**时间隐藏、同一槽位替换为菜单按钮**（对齐 DSH 等主流 harness）。
>
> 上一 change `shell-v5-permission-and-layout` 已把 composer 的模型与权限两个 chip、侧栏标题行图标入口、菜单浮层与设置浮窗落地；本 change 只做**视觉与排版的收敛**，不动它们背后的事实源与请求语义。
>
> **事实勘误（2026-12-15，核对 DSH 0.3.0-rc.2 安装包后修正）**：proposal 初稿称 DSH 用户消息为「无底色、左侧细标记」、过程行为「28px、hover 出中性底」，均与一手源码不符。实际：DSH 用户消息是带 `--dsw-specific-bubble` 底色的圆角气泡（`UserMessageBubble.module.css`：`border-radius: var(--dsw-radius-xl)` = 20px、`padding: 10px 16px`、`line-height: 22px`）；DSH 过程行 `DisclosureRow.row` / `ToolRow` 为 **24px** 行高、hover **只升文字色**（`color: label-tertiary → label-secondary`），无背景底色；「28px」是 `SessionPanel` 会话行的行高。DSH `base.css` 圆角 token 实际为 `xs 4px / sm 8px / md 12px / lg 16px / xl 20px / panel 28px`，与 Tailwind 同名类（`rounded 4px / rounded-lg 8px / rounded-xl 12px`）不同值，本 proposal 的「DSH 对齐」按 token 实际像素标注，mini 取值与偏差逐项写在「DSH 对齐」的 simplified 段。本 proposal 与规格按一手事实重写。

## 术语

- **输入卡（composer card）**：composer 的视觉外框。目标是「一个圆角卡片 + 卡内上下两层 + 卡外一行统计」，取代现在「统计在上、工具行在上、输入行在下」的三段堆叠。
- **底行（toolbar row）**：卡内第二层——左侧权限 chip，右侧模型 chip 与发送 / 停止按钮，输入文本在它上方独占一行。
- **统计行（stats line）**：卡**下方**的一行低对比文字，承载轮 / 步、速率、四桶合计、缓存命中与窗口占用百分比；点击仍打开既有用法账单面板（`UsageBillPanel`）。占用条与四桶分项数值改在该面板内呈现。
- **单层浮窗**：一个 `Dialog` 语义 + 一个关闭图标控件 `dialog-close`（表单动作按钮如「取消」「确认」不算关闭控件，各自保留既有行为）。现在设置是「`Dialog` 外壳 + `SettingsPanel` 自带 `role="dialog"` 与文字『关闭』按钮 `settings-close`」，读起来是两层、有两个关法。
- **过程行（process row）**：画布内的摘要行 + 展开体（PRD §4.5）。摘要行 24px 高、无 hover 底色、hover 只升文字；展开体纯缩进无引导线。
- **共享扫光时钟**：一个活跃轮内四处扫光（轮父行标题、子行标题、字符图标、木棉高亮层）共用的同一条 `1.6s linear infinite` 时间轴；由同一个祖先时钟驱动，后挂载的子元素直接接上当前相位。
- **活跃块**：`running` 的轮父行（`turn-group`）。它现在是唯一承载相位词的状态行（既有规格）。

## Why

五个问题都不是「不好看」，而是**同一屏里出现了两套互相矛盾的视觉语言**，改一处就必须顺手把相邻的同一语义改掉，否则越改越乱。

1. **设置入口的图标是错的。** `shell/src/components/icons.tsx` 的 `gear`（L87-92）画的是「一个圆 + 八条放射线」，读感是太阳 / 星芒，不是齿轮；侧栏唯一一眼要认出的图标却认不出。同一文件里 `close`、`more`、`chevron` 都成立，只有这一个不成形。
2. **设置是两层壳、两个关闭控件。** `SessionSidebar.tsx` L539-547 用 `Dialog`（`ownDialogRole={false}`）包 `SettingsPanel`；而 `SettingsPanel.tsx` L148-166 自己又挂 `role="dialog"` + `aria-modal` + `aria-labelledby` + 文字「关闭」按钮（`settings-close`）；`Dialog.tsx` L78 另有一个右上角 `close` 图标按钮。另外三个浮窗内容面（`NewSessionPanel`、`NewWorkspacePanel`、权限风险确认）各自带有第二层卡片 / 内距 / 背景。语义上 dialog 的拥有者在组件之间来回横跳，焦点陷阱与 `aria-labelledby` 全靠调用方约定。
3. **composer 没有上下分层，功能按钮全在输入框上方。** `Composer.tsx` L282-283 的区域根容器 `border-t border-line p-3` 先渲染 `UsageBar`；L425 的 `.composer-tools`（模型 chip + 权限 chip）在输入区之上，输入与发送在 L630-741 的另一行。结果是：工具按钮离输入文字远、发送按钮与它们分处两行、统计信息比输入框还靠上——和 DSH / WorkBuddy / TRAE 的「框内上方输入、框内底行工具、框下一行统计」正好相反。
4. **过程行的「卡片感」与扫光的「不同步」。** `ProcessRow.tsx` L91 与 `TurnGroup.tsx` L56 是 `min-h-8 rounded-md px-2 hover:bg-surface-hover`（32px 行高 + 整块圆角悬停底），展开体 L127 又有 `border-l` 引导线，与 PRD §4.5.1 的「无边框无背景文字行」不是同一种语言；DSH 一手实现是 24px 行高、hover 只升文字色、无底色。同时活跃态的扫光是三份互不相干的动画：标题 `.status-shimmer`、字符图标 `.icon-sweep`、木棉 `.kapok-sweep`（`index.css` L122-166）虽然都是 `1.6s linear infinite`，但分别从各自挂载 / 各自改 `running` 的时刻起算，**起点与相位不对齐**；既有规格 L1405 写「图标与 chevron MUST NOT 扫光」，而实现里图标已经在扫——规格与实现已经互相矛盾，必须在本 change 一次改口。
5. **Markdown 没有排版节奏。** `MarkdownText.tsx` 现在：h1/h2 都是 `text-lg my-3`、h3/h4 `text-sm my-2`、段落 `my-2`、列表 `my-2 space-y-1 pl-5`、引用 `border-l-2 pl-3`、`hr` 1px 边框 `my-4`、行内 code 无边框 `px-1`。段落间距 8px 比 DSH 的 16px 紧一倍，标题层级在视觉上几乎不可分；长回答读起来是「一坨」。

另有三处同级问题一并收口：

- **侧栏会话行过高、内容过密。** `SessionSidebar.tsx` L374-472：每条会话是 `rounded bg-surface-raised p-2` 的卡片，两行（标题 `text-sm` + 时间 `text-xs`），加状态点、`turns` 徽标和 hover 菜单。DSH 会话行是**单行 28px**（`SessionPanel.module.css` L470-483：`min-height:28px`、`padding:0 6px`、`radius-sm`、13px）；时间在 trailing，hover / 键盘 focus 才露出菜单触发器并替换时间（本 change 按人裁做「静置显示时间、hover / focus / 菜单打开时同槽换按钮」）。卡片底 + 两行 + 内外两层内距是「过高、内容过多」的直接原因；`turns` 徽标按人裁退出会话行。
- **composer 统计的形态与位置都不对。** PRD §4.3 只要求「输入坞常驻」，没规定它必须在输入卡上方；DSH 把统计放在卡片**下方**一行（`ContextMeter.module.css` `.trigger`：`padding:1px 8px`、`font-size: calc(13px - 1px)` = 12px、`label-tertiary`、`tabular-nums`），点击打开明细面板。mini 的数值比 DSH 多（四桶），应当保留数值、压缩形态；按人裁，占用条与四桶分项进入既有 `UsageBillPanel`。
- **用户消息的视觉层级。** 当前是 `rounded-md bg-surface-raised px-3 py-2`（`SessionCanvas.tsx` L188）。DSH 气泡是 `radius-xl` + `10px 16px` 内距 + 带底色（`specific-bubble`）；按人裁本 change 完全对齐 DSH 的带底色气泡样式（用既有 `--surface-raised` 映射底色、`rounded-xl`、`px-4 py-2.5`），助手正文维持无底色、无边框、无圆角（现状），并同步更新「正文与消息层级」的几何判据。

## What Changes

1. **设置入口图标换成真齿轮**：`icons.tsx` 的 `gear` 重画为齿形（外轮廓带齿 + 内圆，仍是 16px viewBox、`stroke="currentColor"`、`stroke-width 1.5`，与其它图标同参数）；`settings-open` 的 `aria-label` / `title` / testid 不变。
2. **设置改成单层浮窗、单一关闭图标控件（四处 `Dialog` 同形）**：
   - `Dialog` 成为壳内使用 `Dialog` 的浮窗（设置、自定义新建、新建分组、完全访问风险确认）的 dialog 语义与关闭图标控件的**唯一**拥有者（表单动作「取消」「确认」不算关闭控件）：`role="dialog"` / `aria-modal` / `aria-labelledby` / Esc / 遮罩 / 焦点陷阱 / 右上角唯一关闭图标按钮（`dialog-close`）都在它这里；删除 `ownDialogRole` 这个二选一开关（唯一调用点是设置）。
   - `SettingsPanel` 退化为纯内容面：不再自己挂 `role="dialog"` / `aria-modal` / `aria-labelledby`，删除自带的「关闭」文字按钮（`settings-close`），标题行只保留标题；其余三个内容面（`NewSessionPanel` / `NewWorkspacePanel` / 风险确认）同步去掉自身的第二层边框 / 底色 / 外内距，统一由 `Dialog` 给内距、底色与滚动。`usage-bill`（UsageBillPanel）不在本 change，维持既有自管浮层与关闭按钮。
3. **composer 改成「卡内两层 + 卡外一行统计」**（对齐 DSH 一手几何，值见「DSH 对齐」）：
   - 外层仍是 `border-t border-line p-3`；其上方的提示 / 错误行（回放提示、已结束与恢复按钮、`resume-error`、`composer-error`、`interaction-error`）保持在卡上方；接管态（审批 / 问答）原位替换输入卡、不渲染卡；`/` 与 `@` 浮层仍锚定在输入框上方。
   - 输入卡 `data-testid="composer-card"`：`rounded-lg`、1px `--line` 描边、底色 `--surface`，上内距 8px（`pt-2`），纵向 `gap 12px`（`gap-3`）；输入框在卡内**上方**、无独立描边与底色、占满卡宽，`min-h-9`（36px）、`text-sm leading-6`（14px / 24px）、内距 `4px 8px 0 14px`。
   - 卡内**底行**（保留 `.composer-tools` 与 `container-type: inline-size`）：`justify-between`、`gap-2`、内距 `4px 8px 8px`；左侧权限 chip（`permission-select`），右侧模型 chip（`model-select`）与发送 / 停止按钮（`composer-send` / `composer-stop`，32×32 圆形，`rounded-full`；发送主色实心、停止既有 danger 样式）；`@container (max-width: 460px)` 时两个 chip 只留图标（沿用 `.composer-tools .chip-label` 规则，不改视口断点）。
   - 卡**下方**一行统计（`data-testid="usage-bar"`）：12px、`--fg-muted`、`tabular-nums`、`padding: 1px 8px`、可换行；文本按顺序为 `{轮} 轮 {步} 步 · {速率} · {四桶合计} tok · 缓存 {命中率}% · ◷{占用百分比}%`（无 usage 时计量位只显示 `—`，流式 `…` 速率若在仍显示，不渲染 `usage-folded`；`foldedTurns > 0` 且已有 usage 时追加既有「窗口合计 · 已折叠 N 轮」注记）；点击整行（`usage-toggle`）打开既有 `UsageBillPanel`。占用百分比在 >80% 用琥珀、>95% 用红并显示「超窗风险」（`occupancy-risk`）。
   - **四桶分项数值**（`usage-input` / `usage-cache-read` / `usage-cache-write` / `usage-output` / `usage-reasoning`）与**窗口占用条**（`usage-occupancy`，含 `data-level` / `data-ratio` / `title` 三元组与 `reserve-line`）从统计行移入 `UsageBillPanel`（打开面板时渲染，锚点名不变）；`usage-rate` 的「思考 R tok/s · 正文 T tok/s」分列口径不变。
   - 轮 / 步计数的口径写清：轮 = 当前已加载记录里 `turn/start` 的条数，去重键为 `payload.turn_id`（缺该字段时按出现顺序编号，与 `core/metering.ts` 的 `turnUsage` 兜底一致）；步 = `collectUsage(records).steps.length`（只计带 usage 的 `model/response`，流式中尚未响应的步不计）。统计行新增 `usage-turns` / `usage-steps` / `usage-total` / `usage-cache-hit` / `usage-occupancy-percent` 锚点。
4. **过程行收敛为 24px 文字行 + 同一支扫光**（对齐 DSH `DisclosureRow` / `ToolRow`）：
   - 摘要行：最小高度 24px、`leading-6`（24px 行高）、`px-2`（8px 左右内距）、**去掉圆角悬停底与整块 hover 底色**（静置与 hover 底色都透明），hover 只把摘要文字升一档；chevron 12px 常显；展开体内子行之间 `space-y-0.5`（2px）；顶层画布块间距 `space-y-2` 不变。
   - 展开体：`ml-6` 保留（24px 缩进）、**去掉 `border-l` 引导线**，改为纯缩进 `py-1 pl-1`（上下 4px、左 4px），不出现任何线条或底色；子行图标仍对齐在「展开体左缘 + 12px」的竖轴上（靠缩进，不靠画线）。
   - 活跃态：轮父行标题、子行标题（含相位词）、字符图标槽、木棉高亮层共用**同一条 1.6s 线性扫光时间轴**（同一方向 100% → -100%、同一端点色 `--fg-muted` ↔ `--fg-secondary`、同一相位）。机制：活跃轮根容器（`turn-block`）挂唯一扫光时钟动画（对注册自定义属性 `--sweep-phase` 做 `1.6s linear infinite` 动画并继承给后代），四处只消费 `var(--sweep-phase)` 做 `background-position` / `mask-position`，**MUST NOT 各自声明 animation**；后挂载的子行直接继承当前相位。`prefers-reduced-motion: reduce` 下时钟停用、四处退回静态；非活跃轮无时钟、无动画；chevron MUST NOT 扫光。
5. **Markdown 排版节奏对齐一手值**：段落 `margin: 16px 0`；h1–h3 上 32 / 下 16，h4 上下 16（字号仍只两级：h1/h2 `text-lg`、h3/h4 `text-sm`）；列表 `margin: 16px 0`、`padding-left: 18px`、项间距 6px（DSH 的嵌套列表上间距 4px：mini 解析器输出扁平列表、不产生嵌套 `ul`，规则不适用，不写）；引用块 `border-left: 2px` + `padding-left: 14px`、`margin: 16px 0 0`；`hr` 高 `0.5px`、无边框、上下 32px；行内 code 加 `0.5px --line` 边框 + 左右 5px 内距 + 圆角 `4px`（DSH 为 `radius-sm`=8px，mini 取 4px 见 simplified；保留既有底色）；链接默认无下划线，hover 与 `focus-visible` 出点线下划线（`dotted`、offset 3px）；表格保持现状。
6. **侧栏会话行压扁 + 时间 / 菜单同槽互换**：每条会话改为 28px 单行——状态点 + 标题（`truncate`）+ 右侧相对时间（`text-xs --fg-muted`、`tabular-nums`）；**去掉卡片底色与 `p-2`**（默认透明，hover / `focus-within` / 菜单打开时行底 `--surface-hover`）；**去掉 `turns` 徽标**（轮 / 步计数只在打开会话后的统计行）。相对时间与菜单按钮占同一 trailing 槽位（`grid` 叠放、宽度取二者较大者避免跳动）：静置显示时间；hover / `focus-within` / 菜单打开时时间隐藏（`invisible`）、同一槽位显示 24×24 的 `IconButton` 菜单触发器（`aria-label`/`title` 按既有「<标题> 会话菜单」规则）。菜单内容仍只有「复制会话 ID」与「关闭会话」（`ended` 只剩复制）；置顶 / 归档不做。
7. **用户消息块**：`SessionCanvas.tsx` L188 的用户消息容器由 `rounded-md bg-surface-raised px-3 py-2` 改为 `rounded-xl bg-surface-raised px-4 py-2.5`（圆角 12px、内距 10px 16px、保留既有 `--surface-raised` 底色、`text-fg`；DSH 气泡 `radius-xl` 为 20px、`line-height` 22px，mini 取 12px / 继承 20px，见 simplified）；助手正文保持无底色、无边框、无圆角（现状）。既有「正文与消息层级」规格与 E2E 判据同步更新为该几何。
8. **规格与 PRD 同步**（`web-shell` 一个能力）：
   - **ADDED**：`composer 输入卡与卡下统计行`（卡几何、底行、容器查询、统计行位置与文本、四桶与占用条进账单）。
   - **MODIFIED**：`设置面板与主题`（单层 dialog、唯一关闭图标控件 `dialog-close`、内容面去第二层）；`会话头`（删除 Requirement 末尾误置的 9 个设置 / 主题残留场景，它们归「设置面板与主题」）；`历史回放与列表呈现`（删除左栏会话项的 `turns` 徽标条款与「轮次徽标与时间」场景，改为相对时间 / 无轮次徽标）；`过程行统一视觉`（24px 行高、无圆角、hover 仅升文字无底色、展开体无引导线、子行间距 2px）；`composer 上方状态行与轮级标题的光、图标与时长`（活跃轮四处共享扫光时钟、子行图标只靠缩进同轴）；`正文 Markdown 子集与流式渲染`（排版节奏值、行内 code 圆角 4px）；`计量、窗口预算与压缩呈现`（卡下统计行形态、轮 / 步计数用 `turn_id`、占用条与四桶进 `UsageBillPanel`、无 usage 形态含不渲染 `usage-folded`）；`会话列表、新建与关闭`（单行 28px 圆角 4px、时间 ↔ 菜单同槽互换、turns 徽标移除）；`正文与消息层级`（用户消息带底色圆角气泡几何：`rounded-xl` 12px、10px 16px、`--surface-raised`）；`composer 权限选择与会话内切换`（权限控件从「模型右侧」改到「底行左侧」，其余语义不变）。
   - **PRD**：`docs/prd-web-shell.md` §4.2（左栏会话行 + 底部「当前会话 token 计量条」句改为卡下统计行）、§4.3（composer 卡与统计行位置）、§4.5.1（过程行行高 / hover / 展开体无引导线）、§4.6（Markdown 节奏与用户消息块）、§5 F5（底行顺序：左权限右模型 + 发送）、§5 F12（计量位置与占用条 / 四桶进账单）按本 change 改口。

## 明确不做

- **不动协议、host、内核、日志**：不新增端点、不新增 / 不改 durable 事件类型、`protocol` 仍为 `1`、不回放兼容。本 change 不产生任何 `src/mini_harness/` 的改动。
- **不做置顶 / 归档**：侧栏 hover 菜单本轮只有「复制会话 ID」「关闭会话」；置顶 / 归档要新存储键与新排序语义，进后续 change。
- **不做侧栏折叠、拖拽排序、搜索、会话面板 dock**：DSH 有，本 change 不扩范围。
- **不做会话行 hover 卡片浮层**：DSH 的 hover 卡（完整路径 / 标题）不做。
- **不重写 Markdown 解析器**：只改渲染层的排版类；解析子集、安全口径（无 `innerHTML`）、流式未闭合围栏行为不变；表格样式不变。
- **不做主题改版、不增删语义 token**：只用既有 `--surface` / `--surface-raised` / `--surface-hover` / `--line` / `--line-strong` / `--fg` / `--fg-secondary` / `--fg-muted`；`index.css` 的色值变量与 `tailwind.config.js` 不改（扫光只新增一个注册的动画时钟变量 `--sweep-phase`）。
- **不改过程行的状态机与自动折叠规则**（PRD §4.5.2 / §4.5.5 原样）；既有 `data-testid` 与 `data-*` 锚点不改名、不删除（例外：设置面板的 `settings-close` 与 `session-turns-*` 移除；`usage-input` 等四桶与 `usage-occupancy` / `reserve-line` 保留锚点，只移到 `UsageBillPanel` 内）。
- **不改右栏、会话头、轨迹页**；不改 `UsageBillPanel` 的打开 / 关闭语义与 CSV / 事件日志导出行为（只在其内部加四桶与占用条两块，供统计行迁移判据落位）。
- **不做像素级复刻**：只对齐行高 / 命中区 / 间距 / 圆角 / 排版节奏这些可量的值，不逐像素抄 DSH。

## DSH 对齐（一手，2026-12-15 二次核对；结论只用 aligned / simplified / deferred）

来源：本机安装的 **DeepSeek Harness 桌面版 0.3.0-rc.2**（`/Applications/DeepSeek Harness.app/Contents/Info.plist` 的 `CFBundleShortVersionString`；`/Applications/DeepSeek Harness.app/Contents/Resources/app.asar`），用 Node/Python 读 asar 目录后按偏移取包内源码：`dsh-client-ui-conversation/src/client/skeleton/InputBar.module.css`、`ContextMeter.module.css`、`dsh-client-ui-session-panel/src/client/SessionPanel.module.css`、`dsh-client-ui-primitives/src/client/DisclosureRow.module.css`、`UserMessageBubble.module.css`、`dsh-client-ui-tool/src/client/tool/components/ToolRow.module.css`、`dsh-client-ui-primitives/src/client/markdown/MarkdownText.module.css`、`dsh-client-ui-theme/src/styles/base.css`（圆角 token：`--dsw-radius-xs: 4px; --dsw-radius-sm: 8px; --dsw-radius-md: 12px; --dsw-radius-lg: 16px; --dsw-radius-xl: 20px; --dsw-radius-panel: 28px`）、`dsh-client-ui-theme/src/styles/design-platform.css`。这是本机安装包而非上游仓库快照，引用按此标注；`docs/dsh-reference/` 未覆盖这几处细节。**圆角口径**：mini 仍用 Tailwind 既有类，其像素值（`rounded` 4px、`rounded-md` 6px、`rounded-lg` 8px、`rounded-xl` 12px）与 DSH 同名 token 不同；下文每个圆角都标明两边的 px 值与取舍。

- **aligned**：
  - composer 卡：`padding-top: 8px`、`gap: 12px`；输入 `min-height: 36px; padding: 4px 8px 0 14px; font-size: 14px; line-height: 24px`；底行 `padding: 4px 8px 8px`、`container-type: inline-size`；发送与附件 32×32 圆形（`.primary` / `.add`）；chip `height: 28px; padding: 0 20px 0 8px; font-size: 13px; line-height: 20px; font-weight: 500`，hover 用 `interactive-bg-hover`。圆角与描边见 simplified（DSH `.card` 为 `border-radius: radius-panel` = 28px、`border: 0` + elevation hairline `border-l2` 阴影、底色 `specific-input-major`；底行 `gap: 12px`）。
  - 卡下统计：`ContextMeter.trigger` `padding: 1px 8px`、`font-size: calc(13px - 1px)`（12px）、`color: label-tertiary`、`font-variant-numeric: tabular-nums`；明细面板 `border-radius: radius-lg`（16px）、`elevation-prominent`、`width: min(264px, 100vw - 24px)`。
  - 侧栏会话行：`min-height: 28px`、`padding: 0 6px`、`border-radius: radius-sm`（8px）、13px；trailing 用 tertiary；行内菜单按钮 24×24、负 4px 外边距、静置 `opacity: 0`、hover / `focus-within` / 菜单打开时显形，菜单打开时整行保持 hover 底。mini 圆角取 4px（见 simplified）。
  - 过程行：`DisclosureRow.row` / `ToolRow` 行高 `24px`（标题行高 24px、13px），静置无边框无底色，hover 只升文字色（`label-tertiary → label-secondary`），无背景；`TurnProcessNodeView.root` 33px 含 8px 下内距 + 0.5px 底线（mini 不取，见 simplified）。
  - 用户消息：`UserMessageBubble.bubble` `border-radius: var(--dsw-radius-xl)` = 20px、`padding: 10px 16px`、`font-size: 14px; line-height: 22px`；底色 token `--dsw-specific-bubble`（浅色 `deepseek-50` / 深色 `neutral-bluish-850`）。mini 几何取值见 simplified。
  - 正文排版：`p { margin: 16px 0 }`；h1–h3 `margin: 32px 0 16px`；h4 `margin: 16px 0`；列表 `margin: 16px 0`、`padding-left: 18px`、项间 `margin-top: 6px`（嵌套列表 `li > :where(ul, ol) { margin-top: 4px }`：mini 解析器输出扁平列表，无嵌套 DOM，不适用）；引用 `border-left: 2px solid`、`padding-left: 14px`、`margin: 16px 0 0`；`hr { height: 0.5px; margin: 32px 0; border: none }`；行内 code `0.5px` 边框 + `padding: 0 5px` + `border-radius: radius-sm`（8px；mini 取 4px 见 simplified）；链接默认 `text-decoration: none`，hover / focus `underline dotted`、`text-underline-offset: 3px`。
- **simplified**：
  - 圆角与卡片描边（mini 用既有 Tailwind 类，不引入 DSH 圆角 token）：composer 卡 DSH `radius-panel` 28px → mini `rounded-lg` 8px；用户气泡 DSH `radius-xl` 20px → mini `rounded-xl` 12px，`line-height` DSH 22px → mini 继承 `text-sm` 20px；行内 code 与侧栏会话行 DSH `radius-sm` 8px → mini `rounded` 4px。composer 卡 DSH `border: 0` + elevation hairline + `box-shadow: elevation-soft` + 底色 `specific-input-major` → mini `1px solid --line` 边框 + 底色 `--surface`（不新增阴影 / 新底色 token）；底行 `gap` DSH 12px → mini `gap-2` 8px。代价：mini 卡片圆角 / 描边比 DSH 更硬、更平；如需与 DSH 完全同像素，另开一次值替换（改 spec 值与测试断言即可），本 change 不做。
  - DSH 的输入是 contenteditable + 独立滚动槽 + 14 行高度上限；mini 仍是 `textarea`，没有 14 行上限与「hero / docked」两态。代价：卡的自增高上限由 `rows` 与外部滚动决定，不引入 DSH 的 `--dsh-composer-text-max-height`。
  - DSH 的统计触发器是「图形环 + 百分比」，明细是它自己的结构；mini 保留既有四桶数值与占用条（规格与锚点钉死判据），按人裁把占用条与四桶分项移到既有 `UsageBillPanel` 内，卡下统计行只留一行文字。
  - DSH 的会话行是「浮在 Chat 视口右侧 aside 层里的面板」（可 dock、最小 300px）；mini 保持 240px 固定左栏，只借它的**行**几何与 hover 规则。DSH 的 trailing 时间与菜单分列（菜单占独立 16px 栏、静置 `opacity: 0` 仍占位）；mini 按人裁把时间与菜单放进**同一槽位**互换（静置时间可见、hover / focus / 菜单打开换成按钮），这是与 DSH 的已知形态差异（代价：hover 时时间不可见）。会话行菜单可见性：DSH 仅在 `@media (hover: hover)` 下把静置菜单置隐形（触屏常显），mini 不区分指针类型、统一 `visibility: hidden` + `focus-within` 露出（触屏需先聚焦，代价已记）。
  - DSH 的扫光是它自己的一套动效常量；mini 沿用既有 1.6s / 中性灰 / `background-clip: text`，改为「活跃轮一个共享 CSS 时钟 + 后代消费变量」，四处不再各自起算。
  - 用户消息：底色不引入 DSH 的 `--dsw-specific-bubble` 新 token，按人裁映射到既有 `--surface-raised`（DSH 实录浅色 `deepseek-50` / 深色 `neutral-bluish-850`）；气泡形态保留（底色 + 圆角 + 内距），助手回复维持无底色无边框。
  - 过程行：行高取 DSH 的 24px；DSH 的 turn process 父行还有 0.5px 底线与 8px 下内距，mini 不引入底线（保持迷你版 24px 行 + 既有轮间距）；hover 只升文字色对齐 DSH。
- **deferred**：composer 的附件按钮、Plan 模式 chip、hero / docked 两态与 14 行上限、DSH 的环状上下文指示器、会话面板 dock / 拖拽 / 搜索、置顶与归档、会话行 hover 卡片浮层、嵌套列表 4px（mini 解析器扁平，无 DOM 可落）。

## 人裁记录（2026-12-15）

- **侧栏 hover 操作**：本轮只放现有能力（复制会话 ID / 关闭会话），置顶 / 归档只预留视觉位置，不新增协议与存储。
- **范围**：五项（图标、设置单层、composer 分层、过程行与扫光、Markdown）合成一个 change；侧栏会话行压扁随同一 change 做（同一段 DOM）。
- **零协议**：本 change 不碰 `src/mini_harness/`，`protocol` 仍为 `1`。
- **过程行行高**：24px（对齐 DSH 实录；取代初稿 28px 的说法，既有 32px 规格与 UAT/E2E 判据同步改）。
- **统计行与占用条**：卡下统计只留文字（含 ◷ 占用百分比与超窗风险文字）；窗口占用条（含 reserve 刻线、title 三元组）与四桶分项数值移入 `UsageBillPanel`。
- **用户消息**：完全对齐 DSH 带底色气泡样式（`rounded-xl`、10px 16px 内距、底色映射既有 `--surface-raised`）；助手回复正文保持无底色、无边框、无圆角；同步改「正文与消息层级」与 E2E 几何判据。
- **侧栏 turns 徽标与时间**：会话行不显示 `turns` 徽标（轮 / 步计数只在打开会话后的卡下统计行）；静置显示相对时间，hover / focus / 菜单打开时隐藏时间、同槽位替换为菜单按钮。

## 开放项

已全部裁决（见上「人裁记录（2026-12-15）」），无剩余开放项。
