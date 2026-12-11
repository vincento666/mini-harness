# shell-v1-visual-language：proposal

## Why

- 壳（`main@ac0d143`）功能面已到 S4，视觉仍停在 S0 的中性骨架：画布内每个节点都是「带 `border` 的圆角卡片」，展开体再套一层 `border-t`——思考行 [ReasoningRow.tsx:44](shell/src/components/ReasoningRow.tsx#L44)、工具行 [ToolRow.tsx:42](shell/src/components/ToolRow.tsx#L42)、任务头 [SessionCanvas.tsx:73](shell/src/components/SessionCanvas.tsx#L73) 三处同病。
- PRD §4.5.1 已经把过程行的形状钉死（**32px 最小高、左右 8px、6px 圆角、默认无边框无阴影无底色、hover `--surface-hover`、展开体 24px 缩进 + 1px 引导线、chevron 展开顺时针 90°**），当前实现一条都没有。用户侧的直接感受是「整屏卡片堆卡片、没有产品化美感」。
- 助手正文也是卡片（`bg-neutral-800/60`，[SessionCanvas.tsx:400](shell/src/components/SessionCanvas.tsx#L400)）：对话内容是阅读对象，不该和过程行同一视觉重量。
- 语义 token 缺位：组件直接写 `neutral-*`，同一个「hover 底 / 引导线 / 次级文字」在三个组件里各挑一次色。后续 V2（图标与状态）、V3（历史索引轨）、V4（composer）都要用同一组角色，先立 token 再动组件，避免每档重新调色。
- 预期**零 `src/`（Python）、零协议、零新增运行时依赖**；判据全部落在壳的 vitest/RTL 与 Playwright。

## What Changes

- **语义 token 与字体基线**：`index.css` 两套主题各增一组语义变量——`--surface`（画布底）、`--surface-raised`（用户消息/弹层底）、`--surface-hover`（过程行 hover 底）、`--line`（1px 引导线与分隔）、`--line-strong`、`--fg` / `--fg-secondary` / `--fg-muted`；`tailwind.config.js` 暴露 `surface-*` / `line-*` / `fg-*`。显式声明无衬线字体栈、开抗锯齿；耗时与计数用 `tabular-nums`。**既有 `--n-*` 不动**，S3/S4 的对比度判据原样保留。
- **共享过程行结构（新 `ProcessRow`）**：摘要行 32px / 8px / 6px 圆角 / 无边框无阴影无底色 / hover `surface-hover`；图标槽 16px 与文字同色（`currentColor`）；摘要 14px、元信息 12px；chevron 12px，展开顺时针旋转 90°（`prefers-reduced-motion` 下不播动画）；展开体左缩进 24px、左侧 1px `--line` 引导线、上下 4px 内边距、自身不再套卡片底。整行一个 `<button aria-expanded aria-controls>` 覆盖层，行内动作按钮浮在其上并 `stopPropagation`；展开时按 `Esc` 收起并把焦点还给摘要行。
- **三处迁移**：思考行、工具行、任务摘要行改用 `ProcessRow`；`data-*` 锚点（`data-status` / `data-name` / `data-call-id` / `data-running` / `data-expanded`）保持不变，事件来源可追溯性不退。
- **正文与消息层级**：助手正文直接排在画布上（无卡片底、无边框）；用户消息保留单一 `--surface-raised` 圆角块作为「谁在说」的锚；单行状态（重试、被打断、命令结果）去边框，改为静默行（被打断保留琥珀文字，失败仍与成功同权可见，不靠底色）。
- **行内按钮**：「详情」「查看变更」「来源」去边框改 ghost（hover 才出底色），命中区 ≥ 24px，`aria-label` 齐全，点击**不**切换展开态。

## 明确不做

- 不做 V2：点阵木棉 16px 图标、三态步骤图标、`正在X` 相位文案、扫光与 shimmer、TTFT/重试状态行合并。
- 不做 V3：画布左缘历史索引轨与 hover card、侧栏时间轴。
- 不做 V4：composer 外形与底行徽标。**模型徽标需要会话级 `model/provider`**，而 `GET /sessions` 的 `SessionEntry` 没有这两个字段、`model/request` 事件也不带模型——要么壳侧拿本地新建偏好冒充（不可追溯，违反不变量 A），要么给宿主协议加字段（跨出壳层，需人裁）；本 change 不碰。
- 不做 V5：侧栏行 hover 卡、分组折叠、空态插画。
- 本轮不落 PRD §4.5 的其余条款（均已登记，归 V2）：running 态行内按钮只显示「详情」、摘要行 `user-select: none` 与按钮 tooltip、`userTouched` 自动折叠规则、展开体 320px 上限与「↓ 新内容」提示、折叠动画 140ms 与滚动锚点补偿、运行中文案 `8s···` 收尾。
- 不改断点、不改审批/问答接管条、不改围栏教学卡（教学元素保留卡片）、不改轮分隔线（属 V2 轮视觉）。
- 不改 `src/`、不改宿主协议、不新增运行时依赖、不放宽 A–F 不变量。

## DSH 对齐（一手：`ui-chat` process rows / disclosure）

- 一手基线：DSH `ui-chat` 包对过程行的公开口径——「Process rows share one text and icon color…tertiary at rest and secondary on hover」「timed running label ends with a space and '···'」「completion shows 'Completed in'」；完成检查点「静置只留图标，hover 或键盘聚焦才展开 disclosure」。出处：`@deepseek-ai/dsh-client-ui-conversation` README（npm；repo `packages/client/ui-conversation/`），见 [PRD 附录 D](docs/prd-web-shell.md#附录-d-dsh-web-ui-出处对照-dsh-条款的一手来源) 第 1 行；本仓库 `docs/dsh-reference/` 只有逆向报告与图集，未收录该包 README，故不以本地索引冒充一手。PRD §3.4 / §4.5 / F4 已把一手条款落到像素值（32px、6px、24px、90°、141px 上限）。
- 结论只用 aligned / simplified / deferred：
  - **aligned**：摘要行与展开体的形状、单行一个 disclosure、hover 才升色、引导线不嵌套卡片、chevron 旋转、行内动作不改变展开态。
  - **simplified**：DSH 的 tertiary 静置在 mini 落到 `--fg-secondary` 静置 + `--fg-muted` 元信息、hover 升 `--fg`——理由是中文 14px 摘要用最淡档会把「过程行是主要阅读对象之一」压得过低，且两档都守住 AA；DSH 的图标与文字同色照抄（图标 `currentColor`）。
  - **deferred**：鲸鱼动图、Work details 四档、状态行 shimmer（V2）。
  - **无对照**：字体栈与 `tabular-nums`——DSH 未公开字体规格，按 macOS/Windows 系统栈与 PRD「字体轻盈」走。
