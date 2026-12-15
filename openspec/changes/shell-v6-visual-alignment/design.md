# shell-v6-visual-alignment：design

## 1. 范围与 seam

本 change 只改 `shell/`（React 壳）与规格 / PRD / 验收文档：**不触碰 `src/mini_harness/`、host、日志、协议**（`protocol` 仍为 `1`、无新增 durable 事件类型、无 `src/` 改动）。

- 测试层：壳组件测试（`shell/tests/components`，jsdom）+ 壳 E2E（`shell/e2e`，真实 host 子进程 + mock fixture + Chromium 量计算样式 / 几何）。不新增缝。
- 受影响文件（全部在 `shell/`）：`src/components/icons.tsx`、`Dialog.tsx`、`SettingsPanel.tsx`、`NewSessionPanel.tsx`、`NewWorkspacePanel.tsx`、`IconButton.tsx`、`Composer.tsx`、`UsageBar.tsx`、`UsageBillPanel.tsx`、`ProcessRow.tsx`、`TurnGroup.tsx`、`SessionCanvas.tsx`、`SessionSidebar.tsx`、`MarkdownText.tsx`、`src/index.css`、`src/core/metering.ts`（可加纯派生函数）、以及对应 `tests/` 与 `e2e/`。
- 测试策略：值类判据（行高、内距、字号、颜色 token、文案、锚点）优先用组件测试 + 源码扫描；几何 / 布局 / 动画时钟 / hover 置换这类 jsdom 观察不到的，用 Playwright E2E 量 `getBoundingClientRect` / `getComputedStyle`（沿用既有 E2E 与独立配置做法；不新增 E2E 配置文件，若某场触碰变更限流则并入既有独立配置）。
- 主题：只用既有语义 token（`surface` / `surface-raised` / `surface-hover` / `line` / `line-strong` / `fg` / `fg-secondary` / `fg-muted`）与既有 amber / red / emerald 色阶；`index.css` 不新增或修改颜色变量，只新增一个注册的 `--sweep-phase` 动画时钟属性。

## 2. 设置：单层 `Dialog`（谁能关闭 / 谁持语义）

- **唯一拥有者**：`Dialog` 负责遮罩、`role="dialog"`、`aria-modal="true"`、`aria-labelledby`、Esc / 遮罩点击关闭、Tab 焦点陷阱、打开时入焦与关闭回焦、以及右上角唯一的关闭**图标**控件（`data-testid="dialog-close"`，`aria-label` / `title` = 「关闭」）。表单动作按钮（如新建会话 / 风险确认的「取消」「确认」）不算关闭控件、保留既有行为（取消仍关窗且不发请求）。删除 `ownDialogRole` prop（唯一调用点是 `SessionSidebar` 的设置浮窗）。
- **打开入焦规则**：打开后焦点 SHALL 落在 `dialog-close`（该按钮在弹窗内唯一且固定在右上）；若不存在才退回首个可聚焦元素。关闭后焦点还给打开前的触发器。
- **内容面**：`SettingsPanel`、`NewSessionPanel`、`NewWorkspacePanel`、`Composer` 的风险确认内容都不再自带 `role="dialog"` / `aria-modal` / `aria-labelledby`、不自带关闭图标按钮、不再套第二层外框 / 底色 / 外内距——内距、底色、最大高度与内部滚动统一由 `Dialog` 卡片给出（`p-4`、`bg-surface`、`max-h-[80vh]`、`overflow-y-auto`）。内容面根节点四边 padding 必须为 `0px`。
  - `SettingsPanel`：根节点保留 `data-testid="settings-panel"` 与标题 `id="settings-title"`（供 `aria-labelledby`）；删除 `role` / `aria-modal` / `aria-labelledby`、自带「关闭」文字按钮（`settings-close` 移除）与根节点 `bg-surface p-1` 第二层（根节点 padding 四边 `0px`、无边框）；`onClose` prop 随之删除（闭窗由 `Dialog` 的 `onClose` 负责），调用点与测试同步迁移。
  - `NewSessionPanel`：根节点从 `space-y-3 border-b border-line bg-surface-raised p-3` 改为只保留内容间距；表单内既有「取消」按钮保留为表单动作，不是 dialog 关闭控件。
  - `NewWorkspacePanel`：根节点去 `rounded border border-line bg-surface-raised p-2`，只留内容间距。
  - 风险确认：仍由 `Dialog` 包内容；内容本身只有标题、说明、复选与按钮。
- **不动**：`UsageBillPanel` 是独立自管浮层（自己的遮罩、`role="dialog"`、关闭按钮、Esc、导出行为），本 change 不改其开合语义与结构，只在其内部新增四桶与占用条两块。
- **验收**：单测断言设置浮窗里 `role="dialog"` 只有 `settings-dialog` 一个、`settings-panel` 无 role 且根节点四边 `padding: 0px`、`settings-close` 不存在、`dialog-close` 唯一且焦点落在它；四个内容面根节点 padding 四边 `0px`、`border-width: 0px`；E2E 断言打开设置后 Tab 首尾回绕不出浮窗、点击遮罩关闭且无新请求、Esc 关闭回焦、侧栏 `scrollHeight` / `scrollTop` 不变（既有判据沿用并补 Tab 用例）。

## 3. composer：卡内上下两层 + 卡外统计行

### 3.1 DOM 骨架（顺序即语义）

`Composer` 根仍是 `border-t border-line p-3`，内部顺序改为：

1. 既有提示 / 错误行（回放提示 `replay-composer-note`、已结束 `composer-ended` + `composer-resume`、`resume-error`、`composer-error`、`interaction-error`）保持在最上方；
2. 接管态（`pending !== null && !ended`）渲染既有审批 / 问答接管条（原位替换输入区，不渲染输入卡）；否则渲染 `composer-card`；
3. `UsageBar`（卡下统计行）恒在最下方（输入卡或接管条之下），`data-testid="usage-bar"`。

`composer-card` 结构：

- `data-testid="composer-card"`，`rounded-lg border border-line bg-surface pt-2`、`flex flex-col gap-3`（上内距 8px、输入与底行间距 12px）；**不得有 `overflow-hidden`**（否则裁掉浮层 / 焦点环）。圆角 8px、1px 边框与 `--surface` 底色相对 DSH（`radius-panel` 28px、0 布局边框 + hairline 阴影、`specific-input-major`）的偏差见 proposal「DSH 对齐」simplified 与本文 §8。
- 卡内上层：`relative` 包装（保留 `/` 与 `@` 浮层的 `absolute bottom-full` 锚点及既有 `slash-panel` / `at-hint` 节点），内含 `textarea[data-testid="composer-input"]`：无独立边框 / 底色、占满卡宽、`min-h-9`（36px）、`text-sm leading-6`（14px / 24px）、`padding: 4px 8px 0 14px`；禁用态与 placeholder 行为不变。
- 卡内底行：保留 `.composer-tools`（`container-type: inline-size`）、`flex items-center justify-between gap-2 px-2 pt-1 pb-2`；左侧放 `permission-select` chip，右侧 `ml-auto` 放 `model-select` chip 与发送 / 停止按钮。两个 chip 共用既有 `CHIP_CLASS` 形态（28px、无边框、16px 图标、`chip-label` 文案、chevron、pending 标记）；`@container (max-width: 460px)` 既有规则 `.composer-tools .chip-label { display:none }` 继续由底行容器命中，两个 chip 的 `aria-label` / `title` 始终为全名。
- 发送 / 停止：复用 `IconButton`，新增可选 `shape="circle"`（`rounded-full`）；发送保持 `tone="primary"`、停止保持 `tone="danger"`，尺寸 32×32（非 dense），testid / label 不变。
- 权限 / 模型下拉仍走既有 `Popover`（`position: fixed`、`placement="above"`），锚点为触发器 `getBoundingClientRect()`；不随卡结构变化。
- 风险确认 `Dialog` 仍由 `Composer` 渲染（挂载在根节点内，`fixed` 覆盖视口）。

### 3.2 卡下统计行（`UsageBar`）

- 根节点 `data-testid="usage-bar"`：`flex flex-wrap items-center gap-x-2 gap-y-0.5 px-2 py-[1px] text-xs text-fg-muted tabular-nums`（12px、低对比、`padding: 1px 8px`、允许窄屏换行）。
- 文本片段按顺序拼接（缺失片段连分隔符一起省略）：
  1. 轮 / 步：`{轮} 轮 {步} 步`（新锚点 `usage-turns`、`usage-steps`；轮 = 已加载记录里的 `turn/start` 条数，去重键 `payload.turn_id`（缺该字段时按出现顺序编号，与 `core/metering.ts` 的 `turnUsage` 兜底一致）；步 = `collectUsage(records).steps.length`（只计带 usage 的 `model/response`，流式中未响应的步不计））；
  2. 速率：既有 `RateText`（`usage-rate`，`data-state=running|settled`；流式 `…`、分列 `思考 R tok/s · 正文 T tok/s`、单值 `10 tok/s`，口径不变）；
  3. 四桶合计：`{input_uncached + cache_read + cache_write + output} tok`（新锚点 `usage-total`）；
  4. 缓存命中率：`缓存 {hit}%`（新锚点 `usage-cache-hit`；`hit = round(cache_read / (input_uncached + cache_read + cache_write) * 1000) / 10`，保留 1 位小数如 `99.5%`；分母为 0 时 `0.0%`）；
  5. 窗口占用百分比：`◷{round(ratio * 100)}%`（新锚点 `usage-occupancy-percent`，`data-level=normal|amber|red`，`title` 给 `已用 {used} / window {limit} / reserve {reserve} token` 三元组；`occupancy === null` 时整段省略）。`level === "amber"` 文案用琥珀色，`level === "red"` 文案用红色并在其后渲染既有 `occupancy-risk`（「超窗风险」）。
  6. `foldedTurns > 0` 时追加既有 `usage-folded`（「窗口合计 · 已折叠 N 轮」）。
- 无 usage（`!report.hasUsage`）：计量数值位显示既有 `usage-empty`（`—`），不渲染轮 / 步、合计、缓存命中、占用百分比段，也不渲染 `usage-folded`（分页注记）；速率若存在流式 `…` 仍渲染；点击打开账单不可用（不渲染 `usage-toggle`）。
- 有 usage 时：统计行主体包在 `usage-toggle` 按钮内（点击 `setOpen(true)` 打开 `UsageBillPanel`），按钮样式透明无边框、hover 提一档文字色（不得引入新色值）。
- 四桶分项与占用条**迁入 `UsageBillPanel`**（面板顶部汇总区）：
  - 四桶测试锚点保持同名：`usage-input` / `usage-cache-read` / `usage-cache-write` / `usage-output`，以及 `reasoning > 0` 时的 `usage-reasoning`（文本与既有口径一致）；汇总取 `collectUsage(records)`。
  - 占用条保留 `usage-occupancy`（`data-level`、`data-ratio`、`title` 三元组）与 `reserve-line`（`left = reserveRatio * 100%`）；轨道底色改语义类（`bg-surface-hover`）、刻度线用 `--fg-muted` 类、填充按 level 用既有 `emerald` / `amber` / `red` 类；不渲染条件沿用 `windowOccupancy(records) === null` 时省略。
  - 账单既有内容（按轮 / 逐步 / 合计 / CSV / 事件日志导出 / 不完整提示）与开合行为不变。

### 3.3 统计行几何断言

- 卡与统计行的相对位置：E2E 断言 `usage-bar` 的 `top` ≥ `composer-card` 的 `bottom`（垂直相邻、不重叠）；卡内 `composer-input` 的 `bottom` ≤ `.composer-tools` 的 `top`（输入在底行上方）。
- 卡样式：`border-radius: 8px`（`rounded-lg` = 0.5rem）、`border-top-width: 1px`、`background-color == --surface`、`padding-top: 8px`，`gap` 12px。
- 输入：无边框（`border-*-width: 0px`）、`min-height: 36px`、`font-size: 14px`、`line-height: 24px`、左内距 14px。
- 底行：`padding: 4px 8px 8px`；权限 chip 在左、模型 chip 在右、发送按钮在模型右侧（按 `boundingBox().x` 比较）；发送 / 停止按钮 32×32 且 `border-radius: 9999px`；容器 ≤460px 时两个 `.chip-label` 计算 `display: none`、461px 恢复（沿用既有 460/461 判据口径）。
- 统计行：`font-size: 12px`、`padding: 1px 8px`、`color == --fg-muted`、`font-variant-numeric` 含 `tabular-nums`。

## 4. 过程行与共享扫光

### 4.1 过程行几何

- `ProcessRow` 与 `TurnGroup` 摘要行：`min-h-6`（24px）、`px-2`、`leading-6`；去掉 `rounded-md hover:bg-surface-hover` 的整块悬停底与 `py-1` 内距，**摘要行无圆角（`border-radius: 0px`）**；静置与 hover 的 `background-color` 都透明；hover 时 `-summary` 文字色升一档（`--fg-secondary` → `--fg`；非活跃父行 `--fg-muted` → `--fg-secondary`），图标随文字色。chevron 12px 保持常显与 90° 旋转，`prefers-reduced-motion` 下无过渡。
- 展开体：`ml-6`（24px 左缩进）保留，`border-l border-line` 删除（`border-left-width: 0px`），改为 `py-1 pl-1` + `space-y-0.5`（子行之间 2px）；无底色、无圆角。
- 子行图标同轴对齐：`TurnGroup` 展开体 `ml-6 pl-1`（24 + 4）与子行 `ProcessRow` 的 `px-2`（+8）叠加使子行图标左缘 = 展开体左缘 + 12px（±1），仅靠缩进、不画线。
- 不影响顶层画布块间距（`SessionCanvas` 根 `space-y-2` 保留）；不影响状态机 / 自动折叠规则。

### 4.2 共享扫光时钟（CSS 单一时钟，无 JS 定时）

- 在 `index.css` 顶层注册自定义属性：`@property --sweep-phase { syntax: "<percentage>"; inherits: true; initial-value: 100%; }`。
- 唯一时钟：活跃轮根容器（`TurnGroup` 外层 `turn-block`，当 `view.running === true` 时加类 `sweep-host`）声明 `animation: sweep-phase 1.6s linear infinite;`，`@keyframes sweep-phase { from { --sweep-phase: 100%; } to { --sweep-phase: -100%; } }`。非活跃轮不挂 `sweep-host`。
- 四个消费点只消费 `var(--sweep-phase)`，**MUST NOT** 各自声明 `animation` / `animation-duration` / `animation-delay`：
  - `.status-shimmer`：`background-image` 维持既有中性灰渐变（`--fg-muted` / `--fg-secondary`），`background-size: 200% 100%`、`background-clip: text`、`color: transparent`，`background-position: var(--sweep-phase) 0`；
  - `.icon-sweep`、`.kapok-sweep`：`mask-image` 维持既有渐变，`mask-size: 200% 100%`，`mask-position: var(--sweep-phase) 0`（含 `-webkit-mask-*` 对应属性）。
- 因为 `--sweep-phase` 注册为可继承并在祖先上动画，同一时刻活跃轮内所有后代（标题文字、子行标题、字符图标槽、木棉高亮层）解析到**同一个**相位值；后挂载的子行自动继承当前相位，不从 0 起算。木棉静态层 35% 与高亮层 85% 结构不变；chevron 不消费该变量。
- `@media (prefers-reduced-motion: reduce)`：`.sweep-host { animation: none; --sweep-phase: 100%; }`（或直接静止值）、`.status-shimmer` 退回 `--fg-muted` 实色与 `background-image: none`、`.icon-sweep` / `.kapok-sweep` 去遮罩（木棉高亮层 `display: none`），`···` 保留。
- 测试：
  - 静态单测（`status-shimmer.test.ts` 改写）：断言 `@property --sweep-phase` 存在且 inherits；`.sweep-host` 是唯一带 `animation:` 的扫光相关规则；三个类体内不出现 `animation` 声明；渐变端点只引用 `--fg-muted` / `--fg-secondary`；reduced-motion 规则齐全；对比度 ≥4.5 维持。
  - E2E：运行中轮的 `turn-block` 计算 `animation-name: sweep-phase`、`duration: 1.6s`、`timing-function: linear`、`iteration-count: infinite`；同一时刻读取父标题、子行标题、字符图标槽、木棉高亮层四者的 `--sweep-phase` 计算值相等；子行标题的 `animation-name` 为 `none`；上一轮（非活跃）文字无扫光、无动画；`reduced-motion` 下父标题实色无动画、图标无遮罩。

## 5. Markdown 排版节奏（`MarkdownText.tsx`）

| 元素 | 目标计算值 | 实现类（仅渲染层） |
|---|---|---|
| 段落 `p` | `margin: 16px 0` | `my-4 leading-relaxed text-fg` |
| h1 / h2 | `margin: 32px 0 16px`、`font-size: 18px` | `mt-8 mb-4 text-lg font-semibold text-fg` |
| h3 | `margin: 32px 0 16px`、`font-size: 14px` | `mt-8 mb-4 text-sm font-semibold text-fg` |
| h4 | `margin: 16px 0`、`font-size: 14px` | `my-4 text-sm font-semibold text-fg` |
| `ul` / `ol` | `margin: 16px 0`、`padding-left: 18px`（解析器输出扁平列表，不产生嵌套 `ul`，DSH 嵌套 4px 规则不适用、不写类） | `my-4 list-disc\list-decimal pl-[18px] text-fg` |
| 相邻 `li` | `margin-top: 6px` | 列表类加 `[&>li+li]:mt-1.5` |
| `blockquote` | `border-left: 2px solid --line`、`padding-left: 14px`、`margin: 16px 0 0` | `mt-4 border-l-2 border-line pl-[14px] text-fg-secondary` |
| `hr` | `height: 0.5px`、`margin: 32px 0`、无边框、底色 `--line` | `my-8 h-[0.5px] border-0 bg-line` |
| 行内 `code` | `border: 0.5px solid --line`、`padding: 0 5px`、`border-radius: 4px`（DSH `radius-sm` 8px，mini 取 4px） | `rounded border-[0.5px] border-line bg-surface-hover px-[5px] font-mono text-[12px]` |
| 链接 `a` / 内链按钮 | 默认无下划线；hover 与 `focus-visible` 出点线（`dotted`）下划线、offset 3px | `text-sky-400 no-underline hover:underline hover:decoration-dotted hover:underline-offset-[3px] focus-visible:underline focus-visible:decoration-dotted focus-visible:underline-offset-[3px]` |

- 字号两级不变（h1/h2 同字号、h3/h4 同字号，二者不同）；表格样式不动；代码块（`CodeBlock`）不动；解析、安全、流式与回落行为不动（既有测试继续通过）。
- 验收：组件测试迁移 token 断言（标题两级不变）；E2E 量计算样式与值（`margin-top` / `margin-bottom` / `padding-left` / `border-left-width` / `height` / `text-decoration-line` / `text-decoration-style` / `text-underline-offset`），并保底断言流式 / 安全 / 两条路径同构未回归。

## 6. 侧栏会话行：单行 28px + 时间 / 菜单同槽互换

- 行容器（`li`）：去 `rounded bg-surface-raised p-2`、改 `rounded`（4px；DSH `radius-sm` 为 8px，mini 取 4px，已记 simplified）+ 单行 flex；行内容 `min-h-7`（28px）、`px-1.5`（6px）、正文 `text-[13px]`/`text-sm` 与 `gap-2`；默认透明底、hover / `focus-within` / 菜单打开（`data-menu-open="true"`）时行底 `--surface-hover`；当前会话文字 `--fg`、其余 `--fg-secondary`（hover 提亮）。
- 行内容：状态点（既有 `session-status-*` 与无障碍标签不变）+ 标题（`min-w-0 flex-1 truncate`）+ trailing 槽（同一 grid 单元叠放，宽度取时间与 24px 按钮的较大者，避免 hover 跳动）：
  - 静置：显示相对时间 `session-time-<id>`（`text-xs text-fg-muted tabular-nums`）。
  - hover / `focus-within` / 菜单打开：时间 `invisible`（保留占位、读屏仍存在），同槽位显示 `IconButton dense icon="more"`（`session-menu-<id>`，24×24，`invisible group-hover/session:visible group-focus-within/session:visible`，菜单打开时强制可见）；`aria-label` / `title` 仍是「<标题> 会话菜单」。
  - 菜单浮层与动作不变（复制会话 ID / 关闭会话，`ended` 只剩复制；不新增置顶 / 归档项）。
- 会话行**不渲染** `turns` 徽标 / `session-turns-*` 锚点；轮 / 步计数只在打开会话后的 `usage-turns` / `usage-steps` 展示。
- 组头（工作区标题行）保持既有结构，不改 28px 行高与菜单；本次仅顺手确保其图标按钮仍是既有 `IconButton`。
- E2E 判据：行高 28px±1；静置时时间可见、菜单触发器不可见（`invisible` / 不可点）；hover 后时间 `visibility: hidden`、菜单触发器可见且命中区 ≥24×24；移开指针后恢复时间；键盘 Tab 聚焦到行内触发器时同样置换（`focus-within`）；菜单打开时即使指针移开也显示按钮且行保持 hover 底色；菜单项逐字与 `aria-expanded` 不变；沿用「不撑开侧栏」判据。

## 7. 图标与用户消息

- `icons.tsx` 的 `gear` 重画：16×16 viewBox、`fill="none"`、`stroke="currentColor"`、`strokeWidth 1.5`（与 `Icon` 组件默认一致）；外轮廓为带 6–8 齿的齿轮路径 + 内圆（`circle cx=8 cy=8 r=2` 或等效路径）；不含旧版「圆 + 8 条放射线」结构。`settings-open` 的 `aria-label` / `title` / testid 不变；其他图标不动。
- 用户消息（`SessionCanvas.tsx`）：`message-row[data-role="user"]` 容器类由 `rounded-md bg-surface-raised px-3 py-2 text-fg` 改为 `rounded-xl bg-surface-raised px-4 py-2.5 text-fg`（`border-radius: 12px`、`padding: 10px 16px`、底色 `--surface-raised`；DSH 气泡为 `radius-xl` 20px、`line-height: 22px`，mini 取 12px 与 `text-sm` 继承的 20px，已记 simplified）；助手消息容器保持 `text-fg`（无底色、无边框、无圆角）。消息动作、流式、Markdown 渲染不受影响。

## 8. 取舍与已知代价

- 简化：不引入 DSH 的 contenteditable、14 行上限、hero/docked 两态、附件按钮、环状上下文指示器、会话面板 dock / 搜索 / 置顶归档（deferred）。
- 简化：DSH 用户气泡底色 token `--dsw-specific-bubble` 不新造，映射既有 `--surface-raised`（两主题下都用既有角色色）；若未来要独立的用户气泡色，单开 ADR / change。
- 简化：圆角与卡片描边不逐像素照抄 DSH（`base.css` 的 `radius-panel 28 / radius-xl 20 / radius-sm 8` vs mini Tailwind `rounded-lg 8 / rounded-xl 12 / rounded 4`）：composer 卡 8px、用户气泡 12px + line-height 20px、行内 code 与会话行 4px；卡用 `1px --line` 边框 + `--surface` 底色（DSH 0 布局边框 + hairline 阴影 + `specific-input-major`）；底行 `gap` 8px（DSH 12px）。代价：观感比 DSH 更硬、更平；若改值只需改 spec 值与断言，本 change 不做。
- 简化：嵌套列表 4px 规则不适用（`core/markdown.ts` 列表 `items: Inline[][]` 为扁平结构，不产生嵌套 `ul`）。
- 简化：会话行菜单可见性不区分 `@media (hover: hover)`（DSH 触屏常显菜单），统一 `visibility: hidden` + `focus-within` 露出；代价是触屏需先聚焦才见按钮。
- 简化：DSH 会话行 trailing 时间与菜单分列（按钮占独立 16px 栏、静置透明仍占位）；mini 按人裁改为同槽互换（静置时间可见、hover/focus/菜单打开显按钮）。代价：hover 时看不到时间。
- 简化：过程行 24px（DSH `DisclosureRow` 24px）不带 DSH turn 父行的 0.5px 底线与 8px 下内距；展开体不再画引导线（靠缩进对齐子行图标）。
- 简化：共享扫光用 CSS 注册自定义属性时钟（Chromium / 现代浏览器支持），不引入 JS 定时器；`@supports` 之外的旧浏览器不保证自定义属性动画，属已知兼容取舍（Playwright 用 Chromium 验证）。
- 不验：像素级复刻、视觉审美（UAT 人跑场次）、DSH 内部其余面板形态。
