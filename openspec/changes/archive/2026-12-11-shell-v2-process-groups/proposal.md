# shell-v2-process-groups：proposal

## Why

- 画布现在是**平铺**的：`turn/start` 只画一条「轮 n」细线（[SessionCanvas.tsx:377](shell/src/components/SessionCanvas.tsx#L377)），思考行、工具行、重试行全部并列；折叠只有一个**会话级任务头**（[transcript.ts:145](shell/src/core/transcript.ts#L145)「任务是以整个会话为边界」）。用户要的是 DSH 那种**轮级父节点**：一轮结束，该轮过程折叠成一条带聚合标题的父行，点开才看到子行。
- 会话里「正在发生什么」现在是画布尾部一条**带边框的灰字**（[StatusRow.tsx:19](shell/src/components/StatusRow.tsx#L19)）。用户要的是相位词落在**当前正在执行的子行标题**上（`正在运行命令 · bash`），没有独立状态栏，也不在 composer 重复一遍。
- 过程行没有图标与动效：工具行图标是 `$ ▤ ± ⌕ •` 文字符号，运行中与定稿毫无区别；思考行没有图标。用户要的是每行标题前有图标、活跃轮与其子行标题扫光、子行图标用竖线相连（Trae 式）。
- 预期**零 `src/`（Python）、零协议、零新增运行时依赖**；判据落在壳的 vitest/RTL 与 Playwright。

## What Changes

- **轮级父节点（新投影）**：每轮一个父行，恒在该轮内容之后（轮尾），替代现有「轮 n」细线与会话级任务头。父标题分两态：运行中**就是状态行**（`derivePhase` 相位词 + 木棉 + 时长 + `···`），结束时按该轮工具分类聚合（`已完成分析` / `已执行命令和读取文件`）。**所有轮（含运行中的最新一轮）默认折叠**，父行始终带唯一 disclosure；点开只显示子行标题（在父行之前），**子行各自仍是折叠态**。运行中的最新轮父行天然落在输入坞上方、左对齐、随内容滚动，不吸顶。
- **只有一条状态**：DSH 里「底部运行状态」与「活跃轮标题」是同一个元素，本 change 照此合并——画布尾部不再有独立 `StatusRow`，也**不新增** composer 状态行；等待与重试不再是画布子行，而是这条父行的相位。
- **标题构词（对齐 DSH group-title rules）**：运行中——逐字取 `derivePhase` 的相位词（`正在等待模型响应` / `正在思考` / `正在运行命令` / `等待你的审批` / `正在重试（第 n 次）` 等），没有相位词时按在跑工具分类、再退回 `正在分析请求`；结束态——零分类 `已完成分析`，一类用其标签，两类用 `A和B`（两个都以「已」开头时第二个省略「已」），三类逗号并列，超过三类取前三 + `等`。
- **相位词与工具名**：运行中的工具子行标题 = 相位词 + 工具名 + 参数摘要（`正在运行命令 · bash · pnpm test`），定稿后回到「结束态标签 · 工具名」（`已执行命令 · bash`），参数摘要进展开体；`data-name` 恒为工具名（主规格「工具名 MUST NOT 消失」保留）。代价：定稿折叠行**不再显示命令首行**（原先 `命令已执行 {首行}`），要看命令得展开——这是 DSH 的取舍（标签描述活动、不描述内容）。思考子行 `正在思考 · {n}s···` → `已深度思考`。
- **图标与竖线**：每条标题前有 16px 图标（父 = 木棉；子 = 木棉或工具意图图标）；同一轮的子行图标左侧由 1px `--line` 竖线相连，竖线止于最后一条子行，不穿过消息。
- **流光**：只有**最新进行中的活跃轮**及其子行标题扫光（低对比中性灰，1.6s 线性，`background-clip: text`）；非活跃轮的父/子标题用弱化色、无动画；图标与 chevron 不扫。木棉图标的点阵在运行中另有一层 85% 高亮（与文字同拍）。`prefers-reduced-motion` 全部静止，保留 `···`。
- **等待与重试不建画布行**：`等待模型响应` / `正在重试（第 n 次）` 是运行中轮父行的相位（父行即状态行）；成功后该轮出现静态「已重试」子行。
- **时长**：活跃父/子标题与状态行的时间锚定客户端首次看到该事实的时刻（不用日志 `ts`），向上取整到秒、1s 下限、无前导零；`document.visibilityState !== 'visible'` 时时钟不触发重渲染。
- **删除会话级任务头、画布尾部状态行与「对话流节点自动折叠」开关**：会话统计（已编辑/已读取/已执行）与轮次/工具计数迁到父行元信息；折叠始终按轮生效；`StatusRow` 组件与偏好键退役，`derivePhase` 保留为状态行相位与子行标题的输入。

## 明确不做

- 不做 V3：画布左缘历史索引轨与 hover card、侧栏时间轴。
- 不做 V4：composer 外形与底行徽标（会话级 `model/provider` 需协议加法，另案人裁）。
- 不引入 DSH 的 **step 级分组**（`step-runs`、Detailed/Verbose 四档、Work details 设置）——mini 的轮内先按事件行分组，step 边界是下一步。
- 不做 DSH 的 150ms 标题停留防抖、`min(400px, 50vh)` 展开体上限、方向性渐隐、group 级滚动跟随；不做 `∞`/有限重试上限、失败详情展开。
- 不做 12px/14px 木棉（锁 16px）；不做鲸鱼动图、逐字点亮、`/compact` 并入 checkpoint 行。
- 不改正文流式光标、围栏教学卡、审批/问答接管条、目标横幅、压缩 checkpoint 行。
- 不改 `src/`、不改宿主协议、不新增运行时依赖、不放宽 A–F 不变量。

## DSH 对齐（一手：上游仓库 README，commit HEAD）

- **标题构词**（`packages/client/ui-chat/src/client/conversation-nodes/README.md#group-title-rules`）：「A closed group's header names the first three categories from its ranked summary, without displaying counts… A running header names its live tool category; without one it uses the thinking label until a non-Context category is counted, then the completed-work title followed by the next-step phrase.」分类表含 `read`/`search`/`write`/`edit`/`commands`/`subagents`/`plan`/`questions`/`tools` 的运行与结束标签。出处：https://github.com/deepseek-ai/deepseek-harness/blob/HEAD/packages/client/ui-chat/src/client/conversation-nodes/README.md
- **流光范围**（`packages/client/ui-chat/README.md#grouped-rendering`）：「Running group titles, reasoning previews, tool and command rows, the active retry line, and the bottom running status use the shared `TextShimmer`… Each row's text shares one left-to-right highlight, **including collapsed group titles; icons and hover chevrons retain their base appearance**.」出处：https://github.com/deepseek-ai/deepseek-harness/blob/HEAD/packages/client/ui-chat/README.md
- **重试行**（同 README）：重试链是过程流里**一条**共享 DisclosureRow（Wi‑Fi 图标、`正在重试（第 n 次）` 标题、分隔点后的时长），无展开内容时不可点开。
- **子行图标竖线**：DSH README 无此做法（它是分组标题 + 展开体），属 Trae 式**无对照**项，按用户要求实现。
- 结论只用 aligned / simplified / deferred：
  - **aligned**：结束态聚合标题、运行态取当前工具分类、折叠着的标题也扫光、图标不扫、composer 常驻运行状态与标题同面、重试一条相位、回复永不被折叠。
  - **simplified**：DSH 的过程折叠是**两层**——外层「整轮折叠」（whole-Turn folding，跨若干二级分组一起收）+ 内层「二级分组」（`Every reply separates secondary groups`，回答把分组切开）。mini 只做**轮级一层**，不按回答切二级组：代价是同一轮里回答前后的工具仍归同一个父行，收益是投影与折叠状态机少一层。分类聚合按 mini 工具集裁剪；父行元信息显示轮内计数（DSH 标题不显示计数）。
  - **deferred**：Work details 四档、150ms 标题防抖、展开体高度上限、group 级滚动跟随、英文小写规则。
  - **无对照**：子行图标竖线、木棉点阵与 35%→85% 扫光、1.6s 周期与「两条流光同拍」——取自你给的要求与 PRD F4 的像素规格。
