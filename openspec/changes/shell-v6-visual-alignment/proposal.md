# shell-v6-visual-alignment：proposal

> 基线：`docs/prd-web-shell.md` §3.3（范式取舍）、§4.2（左栏）、§4.3（中栏与 composer）、§4.5（折叠行规范）、§4.6（正文富文本）、§5 F5 / F12 / F16、§6 时序；`docs/roadmap.md`。
>
> **人裁（2026-12-15，本次会话）**：① 侧栏会话行的 hover 操作本轮**只放现有能力**（复制会话 ID / 关闭会话），「置顶 / 归档」只做视觉位置预留，不新增协议、不改存储；② 五项视觉对齐**合成一个 change**；③ 本 change **零协议改动**（`protocol` 仍为 `1`，不新增 durable 事件类型，不改 host / 内核 / 日志）。
>
> 上一 change `shell-v5-permission-and-layout` 已把 composer 的模型与权限两个 chip、侧栏标题行图标入口、菜单浮层与设置浮窗落地；本 change 只做**视觉与排版的收敛**，不动它们背后的事实源与请求语义。

## 术语

- **输入卡（composer card）**：composer 的视觉外框。目标是「一个圆角卡片 + 卡内上下两层 + 卡外一行统计」，取代现在「统计在上、工具行在上、输入行在下」的三段堆叠。
- **底行（toolbar row）**：卡内第二层——左侧权限 chip，右侧模型 chip 与发送 / 停止按钮，输入文本在它上方独占一行。
- **统计行（stats line）**：卡**下方**的一行低对比文字，承载轮/步、速率、token 总量、缓存命中与上下文占用；点击仍打开既有账单面板。
- **单层浮窗**：一个 dialog 语义 + 一个关闭控件。现在设置是「Dialog 外壳 + 面板自带 `role="dialog"` 与文字『关闭』」，读起来是两层、有两个关法。
- **过程行（process row）**：画布内的摘要行 + 展开体（PRD §4.5）。本 change 只改它的行距、命中区与活跃态扫光，不改结构与状态机。
- **活跃块**：`running` 的轮父行（`turn-group`）。它现在是唯一承载相位词的状态行（既有规格）。

## Why

五个问题都不是「不好看」，而是**同一屏里出现了两套互相矛盾的视觉语言**，改一处就必须顺手把相邻的同一语义改掉，否则越改越乱。

1. **设置入口的图标是错的。** `shell/src/components/icons.tsx` 里 `gear` 画的是「一个圆 + 八条放射线」，读感是太阳 / 星芒，不是齿轮；侧栏唯一一眼要认出的图标却认不出。同一文件里 `close`、`more`、`chevron` 都成立，只有这一个不成形。
2. **设置是两层壳、两个关闭控件。** `SessionSidebar.tsx` L540-547 用 `Dialog`（`ownDialogRole={false}`）包 `SettingsPanel`；而 `SettingsPanel.tsx` L147-165 自己又挂 `role="dialog"` + `aria-modal` + 标题，还带一个「关闭」文字按钮；`Dialog.tsx` L76-79 另有一个右上角 `close` 图标按钮。于是：视觉上两层内边距（`p-4` 套 `p-1`）＋两个关法；语义上 dialog 的拥有者在两个组件之间来回横跳，焦点陷阱与 `aria-labelledby` 全靠调用方约定。
3. **composer 没有上下分层，功能按钮全在输入框上方。** `Composer.tsx` L425 的 `.composer-tools`（模型 chip + 权限 chip）在输入区之上，输入与发送在 L630-741 的另一行；`UsageBar` 在 L283 位于整个 composer 区域的**顶部**（容器还是 `border-t border-line p-3`）。结果是：工具按钮离输入文字远、发送按钮与它们分处两行、统计信息比输入框还靠上——和 DSH / WorkBuddy / TRAE 的「框内上方输入、框内底行工具、框下一行统计」正好相反。
4. **过程行的「卡片感」与扫光的「不同步」。** `ProcessRow.tsx` L91 与 `TurnGroup.tsx` L56 是 `min-h-8 rounded-md px-2 hover:bg-surface-hover`：静置虽无边框，但 32px 行高 + 整块圆角悬停底 + `space-y-2` 的行距，让每个折叠项看起来像一排小卡片；展开体 L127 又是 `ml-6 border-l py-1 pl-3`，与 PRD §4.5.1 的「无边框无背景文字行 + 箭头」不是同一种语言。同时活跃态的扫光是三份互不相干的动画：标题 `.status-shimmer`（`index.css` L122-134）、字符图标 `.icon-sweep`、木棉 `.kapok-sweep`（L136-148）虽然都是 `1.6s linear infinite`，但分别从各自挂载 / 各自改 `running` 的时刻起算，**起点与相位不对齐**；更麻烦的是既有规格 L1405 写「图标与 chevron MUST NOT 扫光」，而实现里图标已经在扫——规格与实现已经互相矛盾，必须在本 change 一次改口。
5. **Markdown 没有排版节奏。** `MarkdownText.tsx` 现在：h1/h2 都是 `text-lg my-3`、h3/h4 `text-sm my-2`、段落 `my-2`、列表 `my-2 space-y-1 pl-5`、引用 `border-l-2 pl-3`。段落与块之间的间距全凭 Tailwind 的默认值拼，段间距（8px）比 DSH（16px）紧一倍，标题层级在视觉上几乎不可分；长回答读起来是「一坨」。

另有两处同级问题一并收口（不入规格，只是同一次 DOM 触碰）：

- **侧栏会话行过高、内容过密。** `SessionSidebar.tsx` L374-472：每条会话是 `rounded bg-surface-raised p-2` 的卡片，两行（标题 `text-sm` + 时间 `text-xs`），加状态点、`turns` 徽标和 hover 菜单。DSH 的会话行是**单行 28px**（`SessionPanel.css` L470-483：`min-height:28px`、`padding:0 6px`、`radius-sm`、13px），时间与计数都退到 trailing 位置、悬停才出菜单（L634-640：`opacity 0 → 1`）。卡片底 + 两行 + 内外两层内距是「过高、内容过多」的直接原因。
- **composer 统计的形态与位置都不对。** §4.3 要求「输入坞常驻」，但没规定它必须在输入卡上方；DSH 把统计放在卡片**下方**一行（截图 `~/Desktop/截屏2026-12-15 13.18.08.png`：`44 轮 726 步 · 189 tok/s 268M tok · 缓存 99.5% ◷61%`），并用一个 `1px 8px` 的 12px 触发器打开明细面板（`ContextMeter.css` L9-26）。mini 的数值比 DSH 多（四桶 token），应当保留数值、压缩形态。

## What Changes

1. **设置入口图标换成真齿轮**：`icons.tsx` 的 `gear` 重画为齿形（外轮廓带齿 + 内圆），16px、`stroke="currentColor"`、`stroke-width 1.5`，与其它图标同参数；`settings-open` 的 `aria-label` / `title` / testid 不变。
2. **设置改成单层浮窗、单一关闭控件**：
   - `Dialog` 成为 dialog 语义与关闭控件的**唯一**拥有者（`role` / `aria-modal` / `aria-labelledby` / Esc / 遮罩 / 焦点陷阱 / 关闭按钮都在它这里），删除 `ownDialogRole` 这个二选一开关。
   - `SettingsPanel` 退化为纯内容面：不再自己挂 `role="dialog"` / `aria-modal` / `aria-labelledby`，删除自带的「关闭」文字按钮，标题行只保留标题；内边距由 `Dialog` 统一给出，面板不再套第二层 padding 与底色。
   - 其余三处浮窗（新建会话自定义、新建分组、完全访问风险确认）同步改成「Dialog 拥有语义」的同一种形状。
3. **composer 改成「卡内两层 + 卡外一行统计」**（对齐 DSH 一手几何）：
   - 外层是一个 `rounded-lg`（= DSH `radius-panel` 语义）输入卡：静置 `border` 走 `--line`、底色 `--surface`、`p-2` 上内距；输入框在卡内**上方**（无独立描边，占满卡宽，`min-h-9`、`text-sm leading-6`）。
   - 卡内**底行**：左侧权限 chip，右侧模型 chip + 发送 / 停止按钮（32×32 圆形，主色实心），`gap-2`、`justify-between`；工具行声明 `container-type: inline-size`，`@container (max-width: 460px)` 时两个 chip 只留图标（沿用既有窄容器规则，不改成视口断点）。
   - 卡**下方**一行统计（`usage-bar` testid 保留）：`{轮} 轮 {步} 步 · {速率} · {四桶合计} tok · 缓存 {命中率}% · ◷{占用%}`，12px、`--fg-muted`、`tabular-nums`、`padding: 1px 8px`；点击打开既有 `UsageBillPanel`（浮层形态不变）。四桶分项数值（`usage-input` / `usage-cache-read` / `usage-cache-write` / `usage-output`）与占用条判据**一个都不删**，只是不再默认铺满一行。
   - 回放 / 已结束 / 审批接管条 / `/` 与 `@` 面板的位置与语义不变；权限「待生效」、模型「待生效」、错误行的锚点与文案不变。
4. **过程行收敛为文字行 + 同一支扫光**：
   - 摘要行：高度 28px（对齐 DSH 行高与侧栏行），`px-2`，**去掉圆角悬停底**，hover 只升文字一档；chevron 12px 常显；行距从 `space-y-2` 收到 `space-y-0.5`。
   - 展开体：`ml-6` 保留，**去掉 `border-l` 引导线**，改为纯缩进 + `py-1 pl-1`，不再出现任何线条或底色（与 PRD §4.5.1「无边框无背景」一致）。
   - 活跃态：标题、相位词、字符图标、木棉图标共用**同一条 1.6s 线性扫光时间轴**（同一 `animation-delay` 起点、同一方向、同一端点色），`prefers-reduced-motion: reduce` 下同时静止；非活跃轮无动画。为此用 CSS 变量把这四处绑到同一组 `animation-name` / `duration` / `delay` 上，MUST NOT 各写一份。
5. **Markdown 排版节奏对齐一手值**：段落 `margin: 16px 0`；h1–h3 上 32 / 下 16，h4 上下 16；列表 `padding-left: 18px`、项间距 6px、嵌套列表上 4px；引用块 `border-l-2` + `padding-left: 14px`；`hr` 0.5px、上下 32px；行内 code 加 0.5px `--line` 边框 + 横向 5px 内距 + 圆角；链接默认无下划线、hover 与 `focus-visible` 出点线下划线；标题仍只降级为**两级字号**（PRD §4.6 约束不变）。
6. **侧栏会话行压扁**：每条会话改为 28px 单行——状态点 + 标题（`truncate`）+ 右侧相对时间（`text-xs --fg-muted`，`tabular-nums`）；`turns` 徽标移进悬停菜单或与时间同侧弱化；**去掉卡片底色与 `p-2`**，默认透明、hover 出 `--surface-hover`，`focus-within` 同效；菜单触发器 `24×24`、默认 `opacity-0`，hover / 焦点 / 菜单打开时显形（DSH：`SessionPanel.css` L634-657）。菜单项**只保留**「复制会话 ID」「关闭会话」——置顶 / 归档本轮不做（人裁）。
7. **规格与 PRD 同步**（`web-shell` 一个能力）：
   - **ADDED**：`composer 输入卡结构`（上下分层、底行、容器查询、卡下统计行的位置与几何）。
   - **MODIFIED**：`设置面板与主题`（单层 dialog、唯一关闭控件、面板不再自带语义与内距）；`composer 上方状态行与轮级标题的光、图标与时长`（活跃态四处扫光同一条时间轴；删除「图标 MUST NOT 扫光」的旧口径）；`正文 Markdown 子集与流式渲染`（排版节奏）；`计量、窗口预算与压缩呈现`（统计行位置与紧凑形态，判据值不变）；`会话列表、新建与关闭`（会话行单行 28px、hover 菜单、不再用卡片底）；`过程行统一视觉`（28px 行高、无圆角悬停底、展开体去掉引导线）。
   - **PRD**：`docs/prd-web-shell.md` §4.5.1 的行高 / 引导线与 §4.6 的 Markdown 口径按本 change 改口；§4.3 补一句 composer 的分层与统计行位置。

## 明确不做

- **不动协议、host、内核、日志**：不新增端点、不新增 / 不改 durable 事件类型、`protocol` 仍为 `1`、不回放兼容。本 change 不产生任何 `src/mini_harness/` 的改动。
- **不做置顶 / 归档**：侧栏 hover 菜单本轮只有「复制会话 ID」「关闭会话」；置顶 / 归档要新存储键与新排序语义，进后续 change。
- **不做侧栏折叠、拖拽排序、搜索、会话面板 dock**：DSH 有，本 change 不扩范围。
- **不重写 Markdown 解析器**：只改渲染层的排版类；解析子集、安全口径（无 `innerHTML`）、流式未闭合围栏行为不变。
- **不做主题改版、不增删语义 token**：只用既有 `--surface` / `--surface-raised` / `--surface-hover` / `--line` / `--line-strong` / `--fg` / `--fg-secondary` / `--fg-muted`；`index.css` 的变量值与 `tailwind.config.js` 不改（扫光只新增一组把既有 keyframes 绑到同一时间轴的变量）。
- **不改过程行的状态机与自动折叠规则**（PRD §4.5.2 / §4.5.5 原样）；不改 `data-testid` 与 `data-*` 锚点。
- **不改右栏、会话头、轨迹页**。
- **不做像素级复刻**：只对齐行高 / 命中区 / 间距 / 圆角 / 排版节奏这些可量的值，不逐像素抄 DSH。

## DSH 对齐（一手，2026-12-15 调研；结论只用 aligned / simplified / deferred）

来源：本机安装的 **DeepSeek Harness 桌面版**（`/Applications/DeepSeek Harness.app/Contents/Resources/app.asar`），用 `npx @electron/asar extract-file` 取包内 CSS modules：`InputBar.css`（composer 卡与底行）、`ContextMeter.css`（卡下统计触发器与面板）、`ConversationRoot.css`（列宽与 composer 座位）、`SessionPanel.css` / `ProjectRow.css`（会话行）、`MarkdownText.css`（正文排版）；界面形态另以上述截图为准。这是「本机安装包」而非上游仓库快照，引用按此标注；`docs/dsh-reference/` 未覆盖这几处细节。

- **aligned**：
  - composer 卡：`padding-top: 8px`、`gap: 12px`、`border-radius: var(--dsw-radius-panel)`、`box-shadow: var(--dsw-elevation-soft)`，描边用 `--dsw-elevation-stroke-color: border-l2`（0 布局边框）；输入 `min-height: 36px; padding: 4px 8px 0 14px; font-size: 14px; line-height: 24px`；底行 `padding: 4px 8px 8px`、`container-type: inline-size`；发送与附件是 32×32 圆形（`.add` / `.primary`）；chip 是 `height: 28px; padding: 0 20px 0 8px; font-size: 13px; line-height: 20px; font-weight: 500`，hover 用 `interactive-bg-hover`。
  - 卡下统计：`ContextMeter` 的触发器是 `font-size: 13px - 1px`、`padding: 1px 8px`、`color: label-tertiary`、`font-variant-numeric: tabular-nums`，点击开一个 `border-radius: radius-lg` + `elevation-prominent` 的固定定位面板（`width: min(264px, 100vw - 24px)`）。
  - 侧栏会话行：`min-height: 28px`、`padding: 0 6px`、`radius-sm`、13px；trailing 用 tertiary；行内菜单按钮 24×24、负 4px 外边距、默认 `opacity: 0`，hover / `focus-within` / 菜单打开时 `opacity: 1`，菜单打开时整行保持 hover 底。
  - 过程行与正文：过程行静置无边框无底色、hover 才出中性底（PRD §4.5 已按此写）；正文 `p { margin: 16px 0 }`、h1–h3 `32px 0 16px`、h4 `16px 0`、列表 `padding-left: 18px` + 项间 6px、引用 2px 左线 + `padding-left: 14px`、`hr` 0.5px / 32px、行内 code 0.5px 边框 + 0 5px 内距 + `radius-sm`、链接默认无下划线（hover 与焦点出点线）。
- **simplified**：
  - DSH 的输入是 contenteditable + 独立滚动槽 + 14 行高度上限；mini 仍是 `textarea`，没有 14 行上限与「hero / docked」两态。代价：卡的自增高上限由 `rows` 与外部滚动决定，不引入 DSH 的 `--dsh-composer-text-max-height`。
  - DSH 的统计触发器是「图形环 + 百分比」，明细是它自己的结构；mini 保留既有四桶数值与占用条（规格已钉死判据），只把形态压成一行、把明细交给既有 `UsageBillPanel`。
  - DSH 的会话行是「浮在 Chat 视口右侧 aside 层里的面板」（可 dock、最小 300px）；mini 保持 240px 固定左栏，只借它的**行**几何与 hover 规则。
  - DSH 的扫光是它自己的一套动效常量；mini 沿用既有 1.6s / 中性灰 / `background-clip: text`，只把它们绑到同一条时间轴。
- **deferred**：composer 的附件按钮、Plan 模式 chip、hero / docked 两态与 14 行上限、DSH 的环状上下文指示器、会话面板 dock / 拖拽 / 搜索、置顶与归档。

## 人裁记录（2026-12-15）

- **侧栏 hover 操作**：本轮只放现有能力（复制会话 ID / 关闭会话），置顶 / 归档只预留视觉位置，不新增协议与存储。
- **范围**：五项（图标、设置单层、composer 分层、过程行与扫光、Markdown）合成一个 change；侧栏会话行压扁随同一 change 做（同一段 DOM）。
- **零协议**：本 change 不碰 `src/mini_harness/`，`protocol` 仍为 `1`。

## 开放项（apply 前需裁决，不影响 proposal 定稿）

1. **过程行高度 32px → 28px**：28px 是 DSH 行高，但既有规格（`过程行统一视觉`）写的是「32px、高度落在 32–36px」，且 v2 的 UAT 证据按 32px 判过。本 proposal 主张改到 28px 并同步改规格与 UAT 判据；若要保持 32px，只做「去圆角悬停底 + 去引导线 + 扫光同步」，规格改动更小。
2. **统计行 + 占用条的共存形态**：一行里同时放四桶合计、缓存命中率与占用百分比，是否还需要可视占用条（现为 1.5px 高、带 reserve 刻线）。proposal 主张「默认只要百分比文字，占用条进明细面板」，但这会删掉画布上的可见占用条，属判据口径变化，需人裁。
3. **用户消息气泡**：当前是 `--surface-raised` 圆角块（既有规格「正文与消息层级」明确要求），与 DSH 的「无底色、左侧细标记」不同。本 change **不改**；若要对齐 DSH，需单开一条改判据。
