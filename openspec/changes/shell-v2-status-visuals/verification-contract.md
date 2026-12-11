# 验证契约

**日期**：2026-12-11。这是人审的那一页；通过后进入 apply。

## 目标

画布上「正在发生什么」不再是一行带边框的灰字：它是一行静默状态——左侧一枚 16px 点阵木棉、相位文案带时长与 `···`、一道中性灰扫光同时掠过文字与点阵，定稿即停；思考行与工具行的图标也有「跑着 / 定了」的区别。状态行只在「等首 token」与「重试」两个相位出现，不跟思考行、工具行或正文抢同一条事实。

## 可观察行为

1. `status-row` 只在 `awaiting` 与 `retry` 相位渲染（审批/问答/思考/规划/生成/工具相位不渲染），是无边框、无圆角、无底色、无阴影的静默行，高度 32px 起；内容顺序为图标 → 相位文案 → `· {n}s` → `···` → 次行 detail → 等待提示。
2. 点阵木棉是六段轮廓的点阵图（与 `docs/kapok-dot-icon.svg` 逐字一致），16px；静态底层 35%，运行中多一层 85% 的高亮，且该层被移动遮罩裁切——视觉上是一道扫光把点从 35% 抬到 85%。
3. 运行中文字与图标同拍扫光：低对比中性灰、1.6s 线性无限循环、无任何色相（不出现蓝紫/琥珀/红），且不出过程区（正文与按钮无扫光）；`prefers-reduced-motion` 下文字回实色、字符图标去遮罩、木棉只剩静态层，`···` 保留。
4. 时长锚定客户端首次看到该相位的时刻（不用日志 `ts`），按 `(phase, seq)` 重新锚定；向上取整到秒、1s 下限、无前导零；时长与 `···` 都是 `aria-hidden`，`aria-live` 只覆盖相位文案。
5. 过程行图标三态：运行中扫光、定稿后静态；展开与折叠不改变图标。字符图标由 `sweepIcon` 显式开启扫光；木棉自带扫光，思考行 MUST NOT 再叠 `icon-sweep`。
6. 思考行：图标为木棉；运行中文案 `正在思考 · {n}s···`，定稿 `已深度思考`；摘要跟随与 141px 上限不变。
7. 同屏最多一条状态行；重试只显示「正在重试（第 n 次）」与已等待时长，没有倒计时、剩余秒数、`∞`，行内也没有第二个计时节点；成功后状态行消失、transcript 出现静态「已重试」。
8. 等首 token 的 10s/30s 提示为中性色（琥珀只留给审批），但被打断尝试行的琥珀文字保持不变。
9. `document.visibilityState === "hidden"` 时时钟不触发重渲染，恢复后按墙钟继续。
10. 两套主题下状态行容器文字色与扫光两端对画布底均 ≥ 4.5:1。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | Playwright：`status-row` 的 `borderTop/Right/Bottom/LeftWidth === "0px"`、`boxShadow === "none"`、`backgroundColor === "rgba(0, 0, 0, 0)"`、`borderRadius === "0px"`、`height` 落在 **[32, 72]**；子节点顺序为 `[kapok-icon, status-text, status-elapsed, …]`。RTL：同一结构断言；容器 `className` 含 `text-fg-muted`；`status-text` 的 `color` **不参与**颜色判据（见下条）。相位白名单：闸门在 `SessionCanvas`（它吃 `records`），用 records 分别构造六种非白名单相位（`thinking` / `planning` / `generating` / `tool` / `approval` / `question`）断言 `queryByTestId("status-row")` 为 `null`，再用 `awaiting` 与 `retry` 两种 records 断言恰为 1。 |
| 1/颜色 | Playwright：`kapok-icon` 的 `color` 等于把 `--fg-muted` 解析成的 `rgb(...)`；`status-row` 容器的 `color` 与之一致。**MUST NOT** 在 jsdom 里比颜色（vitest 不加载 `index.css`，两边都是空串，判据恒真）。 |
| 2 | vitest `tests/components/KapokIcon.test.tsx`：读 `docs/kapok-dot-icon.svg` 抽出六条 `d`，与渲染出的 `clipPath > path` 的 `d` **逐字相等**；静态层 `g` 的 `opacity === "0.35"`；`running` 时存在 `[data-testid="kapok-sweep"]`、其 `g` `opacity === "0.85"` **且该节点 `className` 含 `kapok-sweep`**，`running={false}` 时该节点不存在；整层 `aria-hidden="true"`；两个实例的 `pattern` / `clipPath` id 不同。Playwright：图标宽高均 **16**，且 `[data-testid="kapok-sweep"]` 的 `maskImage` 含 `linear-gradient`。 |
| 3 | vitest `tests/status-shimmer.test.ts`：读 `src/index.css`，断言 `.status-shimmer` / `.icon-sweep` / `.kapok-sweep` 与 `@keyframes status-sweep` / `icon-sweep` 存在；三条声明含 `1.6s linear infinite`；`.status-shimmer` 的 `linear-gradient` 只出现 `var(--fg-muted)` 与 `var(--fg-secondary)`，规则体内无十六进制色值、无 `--a-*` / `--r-*`；`@media (prefers-reduced-motion: reduce)` 块三处退化齐全（文字 `animation: none` + `color: rgb(var(--fg-muted))`、`.icon-sweep` 去 `mask-image`、`.kapok-sweep` `display: none`）。Playwright（**先**量运行态、**后**切 reduced-motion）：`status-text` 的 `backgroundClip` 含 `text`、`animationDuration === "1.6s"`、`animationTimingFunction === "linear"`、`animationIterationCount === "infinite"`；`emulateMedia({ reducedMotion: "reduce" })` 后 `animationName === "none"`、`color` 等于 `--fg-muted` 解析值、`···` 仍在、`[data-testid="kapok-sweep"]` 的 `display === "none"`。反向（正文与按钮都量）：助手正文节点与行内动作按钮（`tool-details` / `message-source`）的 `animationName === "none"` 且 `backgroundClip` 不含 `text`。 |
| 4 | vitest `tests/phase-clock.test.tsx`：`vi.spyOn(Date, "now")` 固定锚点时刻，`key` 由 `"awaiting:5"` 变 `"retry:5"`（**seq 不变**）时时长回到 `1s`；`key` 不变、`nowMs` 前推 12s 时时长 13s；`key=null` 返 `null`。`tests/elapsed.test.ts`：`0 / 999 / 12_400 / -5` ms → `1s / 1s / 13s / 1s`。RTL：`status-elapsed` 与 `···` 的 `aria-hidden === "true"`，`status-text` 的 `aria-live === "polite"`；`nowMs` 从 4s 推到 5s 时 `status-text.textContent` 不变。Playwright：状态行文案匹配 `/· \d+s/`。 |
| 5 | RTL：`ProcessRow` 传 `sweepIcon` 时图标槽 `className` 含 `icon-sweep`，缺省不含；`sweepIcon` 下展开/收起 `aria-expanded` 正常切换且图标槽类不变；**`ReasoningRow` 渲染后图标槽不含 `icon-sweep`**（双遮罩反向断言）。Playwright：运行中 `tool-row` 图标槽 `maskImage` 含 `linear-gradient`，定稿后为 `none`。 |
| 6 | RTL：运行中 `reasoning-row` 摘要匹配 `/正在思考 · \d+s···/`，`data-testid="kapok-icon"` 存在且 `data-running="true"`；定稿后文案为 `已深度思考`，`data-running="false"` 且无 `kapok-sweep`。既有「展开停止跟随 / 141px 上限 / `aria-live`」断言保持绿。 |
| 7 | Playwright：重试场景运行中 `status-row` 计数为 **1**、成功后为 **0**，且 `retry-row` 文本为 `已重试（第 n 次）`、其 `animationName === "none"`。RTL：`retry` 相位整行 `textContent` 匹配 `/^正在重试（第 \d+ 次）\s*· \d+s\s*···$/`（不允许任何第二个数字段，裸 `<span>3s</span>` 也会打破该正则），且 `status-row` 内 `[data-testid$="-elapsed"]` 恰有一个。 |
| 8 | RTL：`awaiting` 相位 `nowMs - anchor >= 10_000` 时 `status-hint` 存在且 `className` 含 `text-fg-muted`、不含 `text-amber-*`；`attempt-row` 的琥珀断言放在 `SessionCanvas.test.tsx`（`StatusRow` 不渲染它）。 |
| 9 | vitest `tests/clock.test.ts`：`vi.useFakeTimers()` + 把 `document.visibilityState` 覆写为 `"hidden"`，推进 3 秒 `onTick` 零调用；改回 `"visible"` 再推进 1 秒 `onTick` 一次；`stop()` 后不再调用。 |
| 10 | vitest `tests/status-shimmer.test.ts`：把渐变两端解析为三元组后，对 `--surface` 的对比度按两套主题分别 ≥ 4.5（复用 `tests/tokens.test.ts` 的解析器）；`tests/tokens.test.ts` 既有判据保持绿。 |

## 坏法清单（变异种子）

1. 状态行去掉 `border` 但保留 `rounded`/底色 —— 计算样式四项一起量，只去一项必红。
2. 木棉用椭圆或多段合并路径近似 —— 「`d` 与基准文件逐字相等」必红。
3. 只用一层（35% 或 85% 二选一）—— 两层断言必红。
4. 高亮层不做遮罩、整枚图标常亮 85% —— 「`sweep` 节点 `className` 含 `kapok-sweep`」+ E2E「该节点 `maskImage` 含 `linear-gradient`」必红。
5. 扫光周期写成 2s 或 `ease` —— `1.6s linear infinite` 判据必红。
6. 扫光加色相（`--a-*` 或蓝紫十六进制）—— CSS「只允许两个语义变量 + 无十六进制」必红。
7. `prefers-reduced-motion` 只停文字不停图标（或反之）—— 三处退化齐全必红。
8. reduced-motion 下把 `···` 一起删掉 —— 「`···` 仍存在」必红。
9. 时长改用日志 `ts` 差值 —— `phase-clock` 的「key 不变时只有 `nowMs` 推进入才变」判据必红。
10. 每秒把时长写进 `aria-live` 容器 —— 「`status-text.textContent` 在 4s→5s 时不变」必红。
11. 重试相位显示倒计时/`∞` —— 正则与「只有一个计时节点」判据必红。
12. 定稿后图标仍在扫（`running` 硬编码 true）—— `data-running="false"` 与无 `kapok-sweep` 必红。
13. 展开/折叠顺带改了图标状态 —— 「展开后图标槽类不变」必红。
14. 隐藏标签页仍每秒 tick —— `clock` 的零调用断言必红。
15. 等待提示用回琥珀 —— `status-hint` 的中性色断言必红。
16. 状态行在所有相位都渲染（旧行为）—— 四相位白名单断言必红。
17. 思考行同时传 `running`（`icon-sweep`）与木棉 —— 「图标槽不含 `icon-sweep`」必红。
18. 扫光蔓延到正文/按钮 —— E2E 正文反向断言必红。
19. 换相位不重锚（只按 `seq` 起键）—— 「seq 不变、key 变相位回到 1s」必红。

## 不验什么

- 不验 V3：画布左缘历史索引轨与 hover card、侧栏时间轴。
- 不验 V4：composer 外形与底行徽标（会话级 `model/provider` 需协议加法，另案人裁）。
- 不验 12px/14px 木棉可辨性（本轮锁 16px，PRD 允许）；不验 DSH Work details 四档、逐字点亮、鲸鱼动图。
- 不验思考行完成态「（用时 n 秒）」（需 transcript 提供时长，记 deferred）。
- 不验 16px 点阵与原图的观感叠图——那是 UAT 场次，由人/独立代理在浏览器里判。
- 不验动画的帧率与 GPU 占用（只动 paint 是设计约束，不做性能门禁）。
- 不验轮分隔线、目标横幅、围栏卡、审批/问答接管条、正文流式光标的视觉。

## 待裁决

- **状态行只覆盖两个相位**：本 change 把状态行限定在 `awaiting` / `retry`，思考/规划/生成/工具/审批/问答相位不再另起状态行（旧代码七相位全渲染）。依据是主规格「MUST NOT 与思考行/正文并存」与 PRD F4「首个 delta 到达即移除，由思考行/正文接管」。若人希望「工具执行中」等相位也在画布尾部有一条状态行，需先改主规格那一条 MUST，再扩渲染条件，判据随之增加白名单。
- **时长锚点口径**：取「客户端首次看到该相位（`phase:seq`）的时刻」；隐藏标签页期间按墙钟计入（只暂停重渲染，不扣时长）。若要求「只计可见时长」，需加一个可见时长累加器。
- **扫光峰值色**：PRD F4 给浅色 `#5F5F5F`、暗色 `#CFCFCF`；本实现用 `--fg-secondary`（浅 82 / 暗 163），比 PRD 低一档亮度，换来与既有 token 同源、两端稳过 AA。若人要求严格照 PRD，把 `.status-shimmer` 的两处变量换掉即可，判据不变。
- **等待提示改中性色**：PRD 颜色纪律写「错误红、审批琥珀是仅有的语义色例外」，但既有实现用了琥珀。本 change 改为 `--fg-muted`；若人希望「等待过久」仍具警示色，改回一处类名即可。
- **状态行文案的 `···` 排布**：取 `正在思考 · 12s` + 空格 + `···`（三个中圆点独立元素）；PRD 只说「以 `···` 收尾」，未钉分隔方式。
- **木棉 ids 用 `useId()`**：同屏多个图标必须互不串台，会引入 `:r1:` 形式的 id 前缀；若人希望 id 可读（便于事件抽屉指认），可换成 `kapok-{seq}`，但要求调用方传 `seq`。
