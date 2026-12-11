# shell-v1-visual-language：design

## 1. 边界

纯壳改动：`shell/src/**`、`shell/tailwind.config.js`、`shell/tests/**`、`shell/e2e/**`。零 `src/`（Python）、零协议、零依赖。只改渲染层与样式 token，不动 reducer、store 切片、连接状态机——所有既有 `data-*` 锚点与 `data-testid` 保留，S0–S4 的 E2E 判据继续可跑。

## 2. 楼层与接缝

- `src/index.css`：语义 token（两主题各一组，能别名的用 `var(--n-*)`）+ 字体栈 + 抗锯齿；`body` 底色/前景改取 `--surface` / `--fg`，让 AA 判据量的是真实画布。`--n-*` 取值不动。
- `tailwind.config.js`：把语义 token 暴露成 `surface` / `surface-hover` / `surface-raised` / `line` / `line-strong` / `fg` / `fg-secondary` / `fg-muted`。
- `src/components/ProcessRow.tsx`（新）：唯一的过程行结构，承载「摘要行 + 展开体」的几何、状态与可访问性，并支持不可收起的静态形态。
- `src/components/ReasoningRow.tsx`、`ToolRow.tsx`、`SessionCanvas.tsx`（`TaskSummaryRow`、消息与单行状态）：改用 `ProcessRow` 或去卡片化。
- 测试：`tests/tokens.test.ts`（新，读 CSS 守 token 与对比度）、`tests/components/ProcessRow.test.tsx`（新）、`e2e/v1-visual.spec.ts`（新，几何与计算样式）。

不新增 store 字段、不新增 reducer 分支、不在组件里 fetch。

## 3. 语义 token

能直接别名到既有色阶的用 `var(--n-*)`，避免两处真源漂移；只有调色板里没有的两档给字面值。

| 角色 | 暗色 | 浅色 | 用途 | 对 `--surface` 对比 |
|---|---|---|---|---|
| `--surface` | `var(--n-950)` = 10 | `var(--n-950)` = 255 | 画布底（`body` 也用它） | — |
| `--surface-raised` | `var(--n-900)` = 23 | `var(--n-900)` = 245 | 用户消息块、弹层 | — |
| `--surface-hover` | `31 31 31` | `240 240 240` | 过程行 hover（调色板无此档） | — |
| `--line` | `45 45 45` | `226 226 226` | 展开体引导线、细分隔（调色板无此档） | 非文本，不做 AA |
| `--line-strong` | `var(--n-700)` = 64 | `var(--n-700)` = 212 | 强调分隔（会话头底边） | 非文本 |
| `--fg` | `var(--n-100)` = 245 | `var(--n-100)` = 10 | 正文 | 暗 18.2 / 浅 19.8 |
| `--fg-secondary` | `var(--n-400)` = 163 | `var(--n-500)` = 82 | 摘要行静置、次级 | 暗 7.85 / 浅 7.82 |
| `--fg-muted` | `var(--n-500)` = 140 | `var(--n-600)` = 102 | 元信息、静默状态 | 暗 5.89 / 浅 5.74 |

- 元信息在 `--surface-hover` 上仍须 ≥ 4.5：暗 4.90 / 浅 5.04（`tests/tokens.test.ts` 守门，测试需解析 `var()` 别名到具体三元组）。
- **偏离 PRD 的一处，留原因**：PRD §3.4 / F4 给的浅色 `#8A8A8A`（138）对白底只有 3.46:1、`#A8A8A8`（168）只有 2.30:1，都不达 AA；本轮取 `#525252`（82，7.82:1）与 `#666666`（102，5.74:1）两档，比 PRD 暗一档。这是「AA 优先于 PRD 指定 hex」的取舍，写入契约「待裁决」由人确认；若人要求严格照 PRD，改两个 token 即可，判据与结构不受影响。
- 字体：`:root { --font-sans: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif; }`，`body` 用 `var(--font-sans)` + `-webkit-font-smoothing: antialiased` + `text-rendering: optimizeLegibility`。Tailwind `fontFamily.sans` 指向同一变量。
- 数字：耗时、计数、行号用 `tabular-nums`（`font-variant-numeric: tabular-nums`）。

## 4. ProcessRow

```tsx
interface ProcessRowProps {
  testId: string;
  data?: Record<string, string | number | boolean>;   // 渲染为 data-*
  icon?: ReactNode;                                    // 16px 槽，currentColor
  summary: ReactNode;                                  // 14px
  meta?: ReactNode;                                    // 12px，--fg-muted
  actions?: ReactNode;                                 // 行内 ghost 按钮，浮在覆盖层之上
  collapsible?: boolean;                               // 默认 true；false = 静态行
  toggleLabel?: string;                                // 覆盖层按钮可访问名；collapsible 时必填
  expanded?: boolean;
  onToggle?: () => void;
  children?: ReactNode;                                // 展开体；collapsible 且有内容时渲染
}
```

DOM 与几何（`collapsible = true`）：

```
<div data-testid data-*>
  <div data-testid="<testId>-surface" class="group/row relative flex min-h-8 items-center rounded-md px-2 hover:bg-surface-hover">
    <button aria-expanded aria-controls class="absolute inset-0 rounded-md" />
    <span data-testid="<testId>-summary" class="pointer-events-none flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-1 py-1 text-sm text-fg-secondary group-hover/row:text-fg">
      <span aria-hidden class="size-4 shrink-0">{icon}</span>
      <span class="truncate">{summary}</span>
      <span class="shrink-0 text-xs tabular-nums text-fg-muted">{meta}</span>
    </span>
    <span class="relative z-10 flex items-center gap-1">{actions}</span>
    <svg aria-hidden class="size-3 shrink-0 text-fg-muted ... rotate-90? transition-transform motion-reduce:transition-none" />
  </div>
  {expanded ? <div id role="region" class="ml-6 border-l border-line py-1 pl-3">{children}</div> : null}
</div>
```

`collapsible = false`：同一容器与摘要内容，但**不渲染**覆盖按钮与 chevron，`children` 不渲染，根节点也不带 `aria-expanded`——它是统计条，不是 disclosure。

- **一个 disclosure**：透明覆盖按钮承载整行点击与键盘（原生 `Enter`/`Space`）；文字层 `pointer-events-none`；动作按钮 `relative z-10` 并 `stopPropagation`（不改变 `expanded`）。
- **hover 作用域在摘要行容器**（`group/row`），不挂根节点——否则悬停展开体也会把摘要提亮。
- **chevron**：12px 内联 SVG，`aria-hidden`；展开加 `rotate-90`，`transition-transform 150ms`，`motion-reduce:transition-none`。
- **展开体**：`ml-6`（= 图标 16 + 间距 8）、`border-l`、`pl-3`、`py-1`；`role="region"`；自身无底色、无圆角、无阴影。
- **Esc**：展开时在行内按 `Esc` 收起，焦点回覆盖层按钮。
- **焦点**：沿用全局 `:focus-visible` 2px 环；覆盖层按钮 `rounded-md` 使环随圆角走。
- **测量锚点**：每个 `ProcessRow` 额外输出 `<testId>-surface`（行容器）与 `<testId>-summary`（摘要文字层），供「底色归容器、文字色归摘要」的判据分别测量。

## 5. 三处迁移

| 节点 | 现状锚点 | 迁移后 |
|---|---|---|
| 思考行 [ReasoningRow.tsx:44](shell/src/components/ReasoningRow.tsx#L44) | `reasoning-row`、`data-running`、`data-expanded`、`data-seq` | `ProcessRow`：摘要 =「正在思考 / 已深度思考」+ 跟随摘要；展开体 `max-h-[141px]` 滚动、12px；`aria-live="polite"` 仍在状态文字上；锚点原样 |
| 工具行 [ToolRow.tsx:42](shell/src/components/ToolRow.tsx#L42) | `tool-row`、`data-name`、`data-status`、`data-call-id`、`data-subagent` | `ProcessRow`：图标槽放现有意图符号，摘要 = 工具名 + 摘要，元信息 = detail/stat；`查看变更`/`详情` 为 ghost 动作按钮；展开体保留参数/结果/超时提示且不再 `border-t`；**新增** `data-expanded`（与 `aria-expanded` 同步，便于判据） |
| 任务头 [SessionCanvas.tsx:73](shell/src/components/SessionCanvas.tsx#L73) | `task-summary`、`data-running`；可收起时 `data-expanded` | 可收起 → `collapsible` 形态；`autoCollapse=false` → `collapsible={false}` 静态条（无 disclosure、无 chevron）。统计行（`已编辑/已读取/已执行`）作为摘要行的 `flex-wrap` 第二行，用 `data-testid="task-stats"`；时间用 `data-testid="task-timing"` 并带 `tabular-nums` |

- 任务头统计行留在摘要行内（`-summary` 的 `flex-wrap` 第二行，`w-full`），不进展开体：收起时也要能看到统计；因此任务头的 `-surface` 总高允许到 72px，判据只钉它落在 `[32, 72]`，不钉单行。
- 单行过程行（思考行、工具行）判据钉 `32 ≤ height ≤ 36`，防止撑成两行。

## 6. 正文与单行状态

- 助手正文：`whitespace-pre-wrap text-sm text-fg`，无底、无边框、无圆角；「来源」按钮 ghost（`text-xs text-fg-muted hover:text-fg-secondary`）。
- 用户消息：`rounded-md bg-surface-raised px-3 py-2 text-sm text-fg`（保留单一底色块用来区分说话人）。
- 单行状态去卡片：`retry-row`、`attempt-row`、`command-result` 去掉 `rounded border`；`retry-row` 与 `command-result` 用静默行（`text-fg-muted`，无底）；`attempt-row` 保留琥珀文字且不加底色。
- 保留卡片：围栏教学卡（`FenceCard`）、错误行、审批/问答接管条、目标横幅、工件卡。它们是「需要打断阅读的语义元素」；本 change 只给围栏卡加一条「仍有边框」的 RTL 断言，防误删。

## 7. 测试与门禁

- `tests/tokens.test.ts`：解析 `index.css` 两主题块并**解析 `var(--n-*)` 别名**，断言八个语义 token 存在；`--surface`/`--fg` 解析值分别等于 `--n-950`/`--n-100`（`body` 用的就是它们，双轨不漂移）；`--fg-muted` 对 `--surface` 与 `--surface-hover`、`--fg-secondary` 对 `--surface` 均 ≥ 4.5；`--surface-hover ≠ --surface`；`--font-sans` 声明且 `body` 引用。
- `tests/components/ProcessRow.test.tsx`：收起不渲染展开体、`aria-expanded` 正确；点覆盖按钮展开；动作按钮不展开且回调执行；Esc 收起并回焦；`data-*` 透传；`collapsible={false}` 时无 `button[aria-expanded]`、无 chevron、无 `role="region"`。
- `tests/components/ToolRow.test.tsx` / `ReasoningRow.test.tsx`：既有断言保持；`SessionCanvas.test.tsx` 两处 `fireEvent.click(getByTestId("task-summary"))` 改为点该行内的 `button[aria-expanded]`，静态形态断言由 `tagName === "DIV"` 改为「无 `button[aria-expanded]`」，不降覆盖。
- `e2e/v1-visual.spec.ts`：用现有 mock fixture 打开含思考行/工具行/任务头的会话，按 §8 的判据测计算样式与几何；`.click()` 命中后代覆盖按钮不受影响。
- 门禁不变：`cd shell && npx vitest run`、`npm run typecheck`、`SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh`；Python 侧四道门禁不受影响（零 `src/` 改动）。

## 8. 判据的可执行细节

- Chromium 的 `getComputedStyle` 返回 `rgb(31, 31, 31)` 形式；判据先把 CSS 变量解析成 `rgb(...)` 再比对，不直接比 `31 31 31`。
- chevron 展开后有 150ms 过渡：用 `expect.poll(() => transform)` 等到 `matrix(0, 1, -1, 0, 0, 0)`（90°），或先 `emulateMedia({ reducedMotion: "reduce" })` 再断言 `transitionDuration === "0s"` 与终态角度。
- 「无阴影」断言 `boxShadow === "none"`；「图标与文字同色」断言图标元素 `color` 等于摘要元素 `color`（`currentColor` 继承）。
- 行动作用按钮命中区用 `getBoundingClientRect().height ≥ 24`。

## 9. 不新增的机制

- 不加主题切换 UI、不加 motion 库、不加 CSS-in-JS、不引设计系统依赖。
- 不为 ProcessRow 加「变体」枚举——`collapsible` 一个布尔即可；三处差异用 props 表达。
- 不在本轮改 `turn-row`、`StatusRow`、`GoalBanner`、`FenceCard` 的视觉（V2/V3 的职责），避免同一处反复改。
