# shell-v2-status-visuals：design

## 1. 边界

纯壳改动：`shell/src/{components,core,runtime}`、`shell/src/index.css`、`shell/tests/**`、`shell/e2e/**`。零 `src/`（Python）、零协议、零依赖。不动 reducer、store 切片、连接状态机；所有既有 `data-testid` / `data-*` 锚点保留（`status-row` 的 `data-phase` / `data-seq` 不变），S0–S4 与 V1 的判据继续可跑。

## 2. 楼层与接缝

- `src/components/KapokIcon.tsx`（新）：点阵木棉，唯一图形真源。
- `src/components/ProcessRow.tsx`：增 `sweepIcon?: boolean`，只作用于图标槽。
- `src/components/StatusRow.tsx`：重写渲染层（相位文案 + 时长 + detail + 提示 + 图标）；props 收缩为 `view` 与 `nowMs`——`sinceMs` 由组件内部的客户端锚点取代（见 §5.2），`SessionCanvas` 相应停传。
- `src/components/ReasoningRow.tsx`：图标槽放木棉；运行中文案带时长与 `···`；新增 `nowMs` prop（由 `SessionCanvas` 已有的 store 值传入，与 `TaskSummaryRow` 同源）。
- `src/components/ToolRow.tsx`：把 `card.status === "running"` 传给 `ProcessRow`。
- `src/core/elapsed.ts`（新）：`formatElapsed(ms)`（向上取整到秒、无前导零）与 `formatWait` 一类纯函数。
- `src/runtime/phase-clock.ts`（新）：`usePhaseClock(seq, nowMs)`——把「当前相位首次被客户端看到的时刻」记在 ref 里，`seq` 变化即重置。
- `src/runtime/clock.ts`：`document.visibilityState === "hidden"` 时跳过 tick。
- `src/index.css`：`.status-shimmer`（文字扫光）、`.icon-sweep`（字符图标扫光）、`.kapok-sweep`（木棉高亮层遮罩）与 `@media (prefers-reduced-motion: reduce)` 的静态退化。
- 测试：`tests/components/KapokIcon.test.tsx`、`tests/components/StatusRow.test.tsx`、`tests/elapsed.test.ts`、`tests/phase-clock.test.tsx`、`tests/clock.test.ts`、`tests/status-shimmer.test.ts`（读 CSS 守规则），`e2e/v2-status.spec.ts`。

## 3. KapokIcon

```tsx
interface KapokIconProps {
  running: boolean;          // true = 高亮层扫光；false = 只有静态底层
}
```

DOM：

```
<span data-testid="kapok-icon" data-running={running} class="relative inline-block size-4 shrink-0">
  <svg aria-hidden viewBox="0 0 106 102" class="absolute inset-0 size-full">
    <defs>
      <pattern id="{uid}-dots" width="5" height="5" patternUnits="userSpaceOnUse">
        <circle cx="2.5" cy="2.5" r="2.1" fill="currentColor" />
      </pattern>
      <clipPath id="{uid}-clip" clipPathUnits="userSpaceOnUse">…六段 path…</clipPath>
    </defs>
    <g clip-path="url(#{uid}-clip)" opacity="0.35"><rect width="106" height="102" fill="url(#{uid}-dots)" /></g>
  </svg>
  {running ? (
    <span data-testid="kapok-sweep" class="kapok-sweep absolute inset-0">
      <svg aria-hidden viewBox="0 0 106 102" class="size-full">…同 pattern/clip，g opacity="0.85"…</svg>
    </span>
  ) : null}
</span>
```

- 六段 `d` 与 `pattern` 参数**逐字复制** [kapok-dot-icon.svg](docs/kapok-dot-icon.svg)，不重画、不合并、不删花蕊；`fill="currentColor"` 保证颜色随行文字。
- `id` 用 `useId()` 加后缀（同一画布可能有几十个图标，重复 id 会让 `clipPath` 串台）。
- 两层：静态层 `opacity="0.35"` 常驻；高亮层 `opacity="0.85"` 只在 `running` 时挂载，且整层被 `.kapok-sweep` 的移动渐变遮罩裁切——视觉上是一道扫光把点从 35% 抬到 85%。
- `running` 用 `data-running` 暴露，判据与 UAT 都可读；`aria-hidden` 全层不放可访问名（图标是装饰，语义在状态文字上）。
- 尺寸锁 16px（`size-4`）；PRD 允许 12px 不可辨时锁 16px，本轮不做更小尺寸。

## 4. 图标三态与 ProcessRow

| 态 | 图标 | 判据锚点 |
|---|---|---|
| running（未定稿） | 木棉高亮层扫光 / 字符图标被扫光遮罩裁切 | `data-running="true"`，图标槽带 `icon-sweep` 或木棉带 `kapok-sweep` |
| settled + expanded | 静态（仅 35% 底层 / 无遮罩） | `data-running="false"`，无动画类 |
| settled + folded | 与 expanded 同（折叠不改图标状态） | 同上 |

`ProcessRow` 只增一个 prop：

```tsx
sweepIcon?: boolean;   // 默认 false；只作用图标槽，不影响 hover / 展开 / 动作按钮
```

图标槽渲染为 `<span aria-hidden class={sweepIcon ? "icon-sweep" : ""}>`。**两条通道必须钉死、不许重叠**：字符图标由调用方传 `sweepIcon`；点阵木棉自带两层扫光，调用它的行（思考行）**不传** `sweepIcon`——否则两道遮罩相乘，视觉与判据都会含糊。判据里有一条专测「思考行图标槽不含 `icon-sweep`」。

## 5. 状态行

### 5.1 形状与内容

**渲染条件**：`SessionCanvas` 只在 `phase.phase` 为 `awaiting` 或 `retry` 时渲染 `StatusRow`；思考 / 规划 / 生成 / 工具 / 审批 / 问答相位 MUST NOT 渲染它（前四者已有过程行或正文，后两者由 composer 接管条承载）。这是主规格「MUST NOT 与思考行/正文并存」的执行点，也是本轮修掉的既有越界（`derivePhase` 能返回七种相位，旧代码全部灌给 `StatusRow`）。

```
<div data-testid="status-row" data-phase data-seq class="flex min-h-8 flex-wrap items-center gap-x-2 gap-y-1 px-2 text-sm text-fg-muted">
  <KapokIcon running />
  <span data-testid="status-text" aria-live="polite" class="status-shimmer">{view.text}</span>
  <span data-testid="status-elapsed" aria-hidden="true" class="text-xs tabular-nums">· {n}s</span>
  <span aria-hidden="true">···</span>
  {detail && <span data-testid="status-detail" class="min-w-0 truncate text-xs">{detail}</span>}
  {hint && <span data-testid="status-hint" class="text-xs">{hint}</span>}
</div>
```

- 无边框、无圆角、无底色、无阴影；高度 `min-h-8`（32px 起，detail 换行可更高，判据钉 `[32, 72]`）。
- 颜色：容器 `text-fg-muted`，图标 `currentColor` 继承它；相位文案因 `background-clip: text` 计算色为透明，**所以「同色」判据量的是图标与容器的 `color`，不量文字**（见 §9）。扫光峰值 `--fg-secondary`；两端对 `--surface` 都 ≥ 4.5（暗 5.89/7.85，浅 5.74/7.82）。
- `···` 是**独立文本**（不是动画的一部分），reduced-motion 下仍在；`aria-hidden` 防读屏念点。
- 时长与 `···` 都是 `aria-hidden`：`aria-live` 只覆盖 `status-text`，每秒重渲染不触发播报。
- 相位判定（`derivePhase`）与优先级不变，本 change 只改「哪些相位允许出状态行」与渲染层。
- 等首 token 的 10s/30s 提示由琥珀改 `--fg-muted`（颜色纪律；不再用语义色提示「还没来」）。

### 5.2 时长锚点（客户端接收）

- `usePhaseClock(key: string | null, nowMs): number | null`：ref 记住 `{key, at}`；`key` 变则 `at = Date.now()`；返回 `at`。`key === null` 返回 `null`。
- 键是 **`phase:seq`**，不是单独的 `seq`：同一个 `model/request` 的 `seq` 会先后承载 awaiting 与 retry 两种相位（`derivePhase` 复用 `flags.seq`），只按 `seq` 起键会让换相位不重锚。
- 状态行传 `view.phase + ":" + view.seq`；思考行传 `running ? "reasoning:" + seq : null`。
- 时长 = `nowMs - at`，`formatElapsed` 向上取整到秒（`0.4s → 1s`，1s 下限），无前导零。
- 不用记录里的服务端 `ts`：主机与浏览器时钟可能偏差（DSH 的同一条理由），且 `ts` 是事件产生时刻而非客户端可见时刻。
- `StatusRow` 的 props 因此收缩为 `view` + `nowMs`：`SessionCanvas` 不再传 `sinceMs`（`phaseRecord` 随之成为孤儿，`noUnusedLocals` 会抓住），`waitHint` 用内部锚点判定。
- 重放/刷新后锚点从 0 起算——这是「客户端看到多久」的口径，不是日志事实，规格如实写明。

### 5.3 时钟与可见性

`runtime/clock.ts` 的 `startClock` 每秒触发一次 `onTick(Date.now())`；本 change 在回调前判 `document.visibilityState === "hidden"` 则跳过——不重渲染、不推进时长显示、扫光仍在 CSS 层继续跑（回来即对齐墙钟）。理由：后台标签页的每秒 setState 是纯浪费；PRD 要求「隐藏时暂停计时器」。

## 6. 思考行与重试

- 思考行：`icon={<KapokIcon running={running} />}`，且**不传** `sweepIcon`；摘要 = `正在思考 · {n}s···`（运行中）或 `已深度思考`（定稿）；`aria-live="polite"` 仍只挂在状态词上，摘要跟随与 141px 上限沿用 V1。
- 思考行的时长锚点用 `"reasoning:" + row.seq`，`nowMs` 由 `SessionCanvas` 传入（它已从 store 取 `nowMs` 并传给 `TaskSummaryRow`）。
- 重试：相位仍由 `derivePhase` 给出 `retry`，文案 `正在重试（第 n 次）`，时长锚定 `"retry:" + seq`（该 `model/retry` 记录）；**不显示倒计时**（无 delay 字段）。
- 成功后 `model/response` 让相位退场、transcript 出静态 `retry-row`「已重试」，两处不并存；`derivePhase` 的单值返回保证同屏最多一条状态行，本 change 另加一条 E2E 反向断言（重试成功后 `status-row` 计数为 0）。

## 7. CSS 动效

```css
@keyframes status-sweep {
  from { background-position: 120% 0; }
  to   { background-position: -20% 0; }
}
@keyframes icon-sweep {
  from { -webkit-mask-position: 120% 0; mask-position: 120% 0; }
  to   { -webkit-mask-position: -20% 0; mask-position: -20% 0; }
}
.status-shimmer {
  background-image: linear-gradient(100deg,
    rgb(var(--fg-muted)) 0 40%,
    rgb(var(--fg-secondary)) 50%,
    rgb(var(--fg-muted)) 60% 100%);
  background-size: 220% 100%;
  background-clip: text;
  -webkit-background-clip: text;
  color: transparent;
  animation: status-sweep 1.6s linear infinite;
}
.icon-sweep {
  -webkit-mask-image: linear-gradient(100deg, rgba(0,0,0,.35) 0 40%, #000 50%, rgba(0,0,0,.35) 60% 100%);
  mask-image: linear-gradient(100deg, rgba(0,0,0,.35) 0 40%, #000 50%, rgba(0,0,0,.35) 60% 100%);
  -webkit-mask-size: 220% 100%;
  mask-size: 220% 100%;
  animation: icon-sweep 1.6s linear infinite;
}
.kapok-sweep {
  -webkit-mask-image: linear-gradient(100deg, transparent 0 40%, #000 50%, transparent 60% 100%);
  mask-image: linear-gradient(100deg, transparent 0 40%, #000 50%, transparent 60% 100%);
  -webkit-mask-size: 220% 100%;
  mask-size: 220% 100%;
  animation: icon-sweep 1.6s linear infinite;
}
@media (prefers-reduced-motion: reduce) {
  .status-shimmer { animation: none; background-image: none; color: rgb(var(--fg-muted)); }
  .icon-sweep { animation: none; -webkit-mask-image: none; mask-image: none; }
  .kapok-sweep { display: none; }
}
```

- 只动 paint（`background-position` / `mask-position`），不逐字拆 DOM；渐变端点只用语义变量，**不引入色相**（浅色主题峰值更深、暗色更亮，都是同一中性色阶）。
- reduced-motion：文字回到 `--fg-muted` 实色、字符图标去掉遮罩、木棉只留静态底层（PRD「只渲染静态层」）。
- `.kapok-sweep` 放在 `index.css` 的 `@layer components` 之前（与既有 `body` 规则同级），避免 Tailwind 层序把它冲掉。

## 8. 测试

- `tests/elapsed.test.ts`：`formatElapsed` 的取整（0/1/999ms → `1s`）、无前导零、负值夹 0。
- `tests/phase-clock.test.tsx`：`key` 变则重锚（`seq` 不变、`key` 换相位也要重锚，这是 blocker 的回归判据）、`null` 返 `null`、`nowMs` 推进只改时长不改锚点（用 `renderHook` + `Date.now` 打桩）。
- `tests/clock.test.ts`：`visibilityState === "hidden"` 时 3 秒内 `onTick` 零调用；切回 `visible` 后继续（假定时器 + `Object.defineProperty` 改写 `visibilityState`）。
- `tests/components/KapokIcon.test.tsx`：六条 `clipPath` 子 `path`、`d` 与基准文件逐字相等（读 `docs/kapok-dot-icon.svg` 比对）、`data-running` 反映 `running`、静态层 `opacity=0.35`、高亮层只在 `running` 时出现、其 `opacity=0.85` **且节点 `className` 含 `kapok-sweep`**（遮罩挂在它身上才算）、`aria-hidden`。
- `tests/components/StatusRow.test.tsx`：静默行（无 `border` / `rounded` 类）、容器带 `text-fg-muted`、`status-text` 有 `aria-live="polite"`、`status-elapsed` 与 `···` 均 `aria-hidden`、时长文案 `· 12s`、detail 截断类、`awaiting` 相位 10s/30s 提示为中性（不带 `text-amber-*`）、`retry` 相位文案匹配 `/^正在重试（第 \d+ 次）$/` 且行内只有一个计时节点（无 `status-countdown`）、图标 `data-running="true"`；**不做颜色相等断言**（jsdom 不加载 `index.css`，比不出色）。
- `tests/status-shimmer.test.ts`：读 `index.css`，断言三个类名与两个 keyframes 存在、三条声明均含 `1.6s linear infinite`、`.status-shimmer` 的渐变只引用 `--fg-muted` / `--fg-secondary`（规则体无十六进制、无 `--a-*` / `--r-*`）、`prefers-reduced-motion` 块三处退化齐全（文字 `animation: none` + `color: rgb(var(--fg-muted))`、`.icon-sweep` 去 `mask-image`、`.kapok-sweep` `display: none`），并复用 tokens 测试的解析器把两端对 `--surface` 的对比度按两主题 ≥ 4.5 算一遍。
- `tests/components/ProcessRow.test.tsx` 追加：`sweepIcon` 时图标槽带 `icon-sweep`、默认不带、`data-*` 与展开态不受影响；`ReasoningRow` 渲染后其图标槽**不含** `icon-sweep`（双遮罩的反向断言）。
- `e2e/v2-status.spec.ts`：先在状态行节点上量「无卡片」几何（四边 `0px`、`boxShadow: none`、透明底、高度 `[32, 72]`、图标 16×16 且 `data-running="true"`）与「扫光在跑」（`backgroundClip` 含 `text`、`animationDuration === "1.6s"`、`animationTimingFunction === "linear"`、`animationIterationCount === "infinite"`、`[data-testid="kapok-sweep"]` 的 `maskImage` 含 `linear-gradient`）；**之后**再 `emulateMedia({ reducedMotion: "reduce" })` 断 `animationName === "none"`、图标 `color` 等于解析后的 `--fg-muted`、`···` 仍在、木棉高亮层 `display === "none"`；最后断重试成功场景 `status-row` 计数为 0、`retry-row` 出现，以及助手正文 `animationName === "none"` 且 `backgroundClip` 不含 `text`。

## 9. 判据的可执行细节

- 「静默行」不判 className，判**计算样式**：`borderTopWidth` 等四项为 `"0px"`、`boxShadow === "none"`、`backgroundColor === "rgba(0, 0, 0, 0)"`。
- **颜色判据只放 E2E**：`.status-shimmer` 把文字色置透明，比 `status-text` 的 `color` 没有意义；「图标与文案同源」量的是 `kapok-icon` 的 `color` 等于 `getComputedStyle(document.documentElement).getPropertyValue("--fg-muted")` 解析出的 `rgb(...)`，以及在 reduced-motion 下文案 `color` 回到同一个值。RTL（jsdom，不加载 `index.css`）只断结构与文案，不断颜色。
- `.status-shimmer` 在 reduced-motion 下**类名仍在**（样式由媒体查询退化），所以 E2E 断言的是 `animation-name === "none"` 与 `color` 回到 `--fg-muted`，不是类名消失。
- **断言顺序**：先在同一节点断言 `1.6s` / `linear` / `infinite`，再 `emulateMedia({ reducedMotion: "reduce" })` 断 `animation-name: none`——反序会让「类未生效」也蒙混过关。
- 木棉与基准文件的逐字比对放在 vitest（读文件），不放 E2E；「16px 是否可辨」属观感，留给 UAT。
- 时长判据用假时钟：`nowMs` 由测试直接给，不用真实等待；E2E 里只断言文案匹配 `/· \d+s/`，不钉具体秒数。
- 时钟可见性判据在 jsdom 里用 `Object.defineProperty(document, "visibilityState", { configurable: true, get: () => "hidden" })` + `vi.useFakeTimers()`；恢复时把 getter 改回 `"visible"`。
- 「扫光不出过程区」的反向判据放在 E2E：助手正文节点与行内动作按钮的 `animationName === "none"` 且 `backgroundClip` 不含 `text`。

## 10. 不新增的机制

- 不引 motion 库、不引 CSS-in-JS、不加主题 token（扫光两端复用 `--fg-muted` / `--fg-secondary`）、不加 `prefers-reduced-motion` 之外的用户开关。
- 不为图标做尺寸枚举（固定 16px）、不做 SVG 精灵表、不做图标缓存。
- 不改 `derivePhase` 的相位判定与优先级；改变的是**谁允许渲染状态行**——`SessionCanvas` 只在 `awaiting` / `retry` 时挂 `StatusRow`（主规格「MUST NOT 与思考行/正文并存」的执行点）。
- 不改 transcript 的行结构（思考行完成态「（用时 n 秒）」不在本轮）。
- 不在本轮改 `turn-row`、`GoalBanner`、`FenceCard`、`Composer` 的视觉。
