# 验证契约

**日期**：2026-12-11。这是人审的那一页；通过后进入 apply。

## 目标

画布里的「过程行」不再是一张张带边框的小卡片：一行 32px 的摘要、hover 才有底、展开用左侧引导线；助手正文回到画布上，用户消息仍可辨；这些形状由一组语义 token 锁住，后面几档视觉不用重新挑色。

## 可观察行为

1. 思考行、工具行、任务头三处摘要行：单行节点高度 32–36px、四周无边框、无阴影、静置透明底、6px 圆角；hover 时行容器出现中性底色、摘要文字提亮一档，图标与文字同色。
2. 三处展开体：左缩进 24px、左侧 1px 引导线、上下 4px 内边距、自身无底色，chevron 展开时顺时针转 90°；`Esc` 收起并回焦；静态任务头没有 disclosure。
3. 助手正文无底色无边框无圆角；用户消息是一块单一底色；重试 / 被打断 / 命令结果三行去边框，被打断仍为琥珀文字；围栏教学卡仍有边框。
4. 工具行「详情」「查看变更」、消息「来源」是 ghost 按钮（静置无边框，hover 才出底色），点击不改变行的展开态，命中区 ≥ 24px。
5. 两套主题下 `--fg-muted` 在画布底与 hover 底上都 ≥ 4.5:1；`body` 用 `--surface` / `--fg` 与显式系统字体栈；时间/计数用等宽数字。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | Playwright：`tool-row-surface` 与 `reasoning-row-surface` 的 `getBoundingClientRect().height` 在 **[32, 36]**、`borderTop/Right/Bottom/LeftWidth === "0px"`、`borderRadius === "6px"`、`boxShadow === "none"`、静置 `backgroundColor` 为 `rgba(0, 0, 0, 0)`；`task-summary-surface` 高度在 **[32, 72]**（统计行换行允许更高，不许更矮）。RTL：三处仍渲染各自 `data-testid`，工具行 `data-expanded` 与 `aria-expanded` 同步。 |
| 1/hover | Playwright：`hover()` 摘要行容器后，`tool-row-surface` 的 `backgroundColor` 等于把 `--surface-hover` 解析成 `rgb(...)` 的值；`tool-row-summary` 的 `color` 等于 `--fg` 解析值；该行内图标元素 `color` 与 `tool-row-summary` 的 `color` 相等。**反向**：把指针移到已展开的展开体上，`tool-row-summary` 的 `color` 仍为 `--fg-secondary`、`tool-row-surface` 底色仍透明。 |
| 2 | Playwright：展开后展开体 `marginLeft === "24px"`、`borderLeftWidth === "1px"`、`paddingTop === "4px"`、`paddingBottom === "4px"`、`backgroundColor` 透明、`borderRadius === "0px"`；chevron 用 `expect.poll` 取 `transform` 矩阵，按 `atan2(b, a)` 算角度并断言在 90° ± 1°（Chromium 会把 `rotate(90deg)` 序列化成 `6.12e-17`，不可与字面量比较）。RTL：`Esc` 后 `aria-expanded="false"` 且 `document.activeElement` 是该行的 disclosure 按钮。 |
| 2/静态形态 | RTL：`autoCollapse=false` 时 `task-summary` 内 `querySelector("button[aria-expanded]") === null`、无 chevron、无 `[role=region]`；`autoCollapse=true` 时恰有一个 disclosure。Playwright：两种形态的 `task-summary-surface` 高度均在 `[32, 72]`。 |
| 2/减少动效 | Playwright：`emulateMedia({ reducedMotion: "reduce" })` 后摘要行与展开体的 `transitionDuration` 含 `0s`，chevron 仍能到 90° 终态。 |
| 3 | Playwright：`assistant` 消息 `backgroundColor` 透明、`borderWidth === "0px"`、`borderRadius === "0px"`；`user` 消息 `backgroundColor` 等于 `--surface-raised` 解析值；`retry-row` / `attempt-row` / `command-result` 四边 `borderWidth === "0px"` 且 `backgroundColor` 透明，`attempt-row` 文字色为琥珀。RTL：`fence-card` 根节点 `className` 仍含边框类。 |
| 4 | RTL：收起态点「详情」后 `aria-expanded` 仍 `false`，`selectedToolCallId` 被设置；点「查看变更」后右栏为 `changes`、行不展开。Playwright：动作按钮 `getBoundingClientRect().height ≥ 24`、静置 `borderWidth === "0px"`。 |
| 5 | vitest `tests/tokens.test.ts`：解析 `index.css` 两主题块（`var(--n-*)` 别名解析成三元组），断言八 token 存在、`--surface` 解析值 `=== --n-950`、`--fg` 解析值 `=== --n-100`、`ratio(fg-muted, surface) ≥ 4.5`、`ratio(fg-muted, surface-hover) ≥ 4.5`、`ratio(fg-secondary, surface) ≥ 4.5`、`surface-hover ≠ surface`、`--font-sans` 声明；`body` 规则体里 `background-color` 引用 `var(--surface)`、`color` 引用 `var(--fg)`。Playwright：`task-timing` 的 `fontVariantNumeric` 含 `tabular-nums`。 |

## 坏法清单（变异种子）

1. 只把工具行去边框，思考行与任务头仍是卡片 —— 三处必须同源同形。
2. 摘要行最小高写成 28px 或靠 `py-1` 撑 —— 判据量的是真实 `getBoundingClientRect().height`；工具行撑成两行（>36px）也必须红。
3. 展开体仍套 `bg-surface` + `rounded`，只是把 `border` 换成引导线 —— 展开体必须与画布同底、无圆角。
4. hover 只改文字色、不改底色，或 hover 底色用品牌色 —— 底色解析值必须变成 `--surface-hover`。
5. chevron 用 `▸/▾` 字符替换而不旋转 —— transform 判据必须看到 90°。
6. `Esc` 收起但焦点丢到 `body` —— 回焦断言必须失败。
7. 动作按钮点击冒泡到行，顺手把行展开 —— 「详情」后 `aria-expanded` 必须仍为 `false`。
8. 助手正文与用户消息同一底色（层级丢失）—— 两者计算样式必须不同。
9. `--fg-muted` 调到 4.4:1 —— tokens 测试必须红。
10. 重试/命令结果仍带 `border` —— 只去掉 `rounded` 不算完成。
11. 静态任务头也渲染 disclosure（`collapsible=false` 被忽略）—— 静态形态判据必须红。
12. hover 作用域挂在根节点，悬停展开体也把摘要提亮 —— hover 判据要在展开体上悬停再断言摘要**未**提亮（补一条反向断言）。
13. 语义 token 抄成字面值、`body` 仍用 `--n-950`/`--n-100` —— tokens 测试的「解析值相等 + body 引用」必须红。

## 不验什么

- 不验 V2：点阵木棉图标、三态步骤图标、`正在X` 相位文案、扫光/shimmer、TTFT 与重试状态行合并。
- 不验 V3：历史索引轨、侧栏时间轴；不验 V4：composer 外形与模型徽标（会话级 `model/provider` 字段需协议加法，另案人裁）。
- 本轮只迁思考行、工具行、任务头三类过程行节点；压缩行、上下文披露行、轮摘要行、子代理卡仍在 V2 统一，不验其形状。
- 不验轮分隔线、目标横幅、围栏卡与接管条的视觉（只验 `fence-card` 仍有边框类，防误删）。
- 不验移动端触屏与 44px 命中区（PRD 桌面优先）；不验动画时长之外的动效细节。
- 不验观感评分（UAT 场次另立，由人在浏览器里看）。

## 待裁决

- **PRD hex 与 AA 冲突**：PRD §3.4/F4 指定浅色过程行文字 `#8A8A8A` / 次行 `#A8A8A8`（对白底 3.46:1 / 2.30:1），不达 AA；本契约取 `#525252` / `#666666`（7.82:1 / 5.74:1），比 PRD 暗一档。若人要求严格照 PRD，改两个 token 即可，其余判据不变。
- **24px 命中区**：PRD §4.5.3 只对触屏给了 44×44，桌面 24px 取自 WCAG 2.5.8，无 DSH/PRD 一手对照，属提案扩展。
- **`--line` 取值与 1px 引导线不设非文本 3:1**：PRD 未给数值，取「可见但不抢阅读」的弱分隔；若人要求 3:1 需重取。
