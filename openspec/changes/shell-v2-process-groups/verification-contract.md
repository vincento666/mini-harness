# 验证契约

**日期**：2026-12-11。这是人审的那一页；通过后进入 apply。

## 目标

画布从「平铺过程行 + 会话级任务头 + 尾部状态行」改成 **DSH 式轮级分组**：每轮一个父标题（`已完成分析` / `已执行命令和读取文件`），默认折叠、点开才看到本轮子行；进行中的那一轮父标题与 **composer 上方状态行**同时扫光且高亮带位置一致；相位词只出现在 composer 状态行与运行中的子行标题里，画布尾部不再有第二条状态行。

## 可观察行为

1. 每条 `turn/start` 一个 `turn-group` 父行，插在该轮第一条子行处；不存在会话级任务头；用户消息与助手回答永不被折叠、永不移位。
2. **所有轮默认折叠**（含运行中的最新轮），每个父行都有唯一 disclosure；点开只显示子行标题，每条子行仍保持收起。
3. 父标题构词：运行中有工具取该工具运行标签；无工具但有分类取「结束态聚合 + ，正在思考下一步」；都没有取「正在分析请求」；结束态 0 类「已完成分析」、1 类单标签、2 类 `A和B`（第二个「已」省略，如 `已执行命令和读取文件`）、3 类逗号并列、>3 类前三 + 「等」；标题不含计数。
4. 子行标题：工具运行中「相位词 · 工具名 · 参数摘要」、定稿「结束态标签 · 工具名」（参数进展开体），`data-name` 恒为工具名；思考「正在思考 · {n}s···」→「已深度思考」；等待与重试**不是画布子行**，只在 composer 状态行出现。
5. composer 容器正上方常驻 `composer-status`：木棉 + 相位词 + `· {n}s` + `···`，无进行中相位时不渲染；审批/问答待决时显示「等待你的审批 / 等待你的回答」，画布内不出现任何待决行。
6. 当前轮父标题与 composer 状态行同时扫光且**同拍**（`animationDelay` 换算到 1.6s 周期后差 < 50ms）；非活跃轮标题无动画且为 `--fg-muted`；图标与 chevron 不扫。
7. 每条标题前 16px 图标（父 = 主分类，思考与状态行 = 点阵木棉，工具 = 意图符号）；展开后的子行图标落在展开体左侧 1px 引导线上（图标左缘 = 展开体左缘 + 12 ± 1），竖线不穿过消息。
8. 木棉六段点阵（与 `docs/kapok-dot-icon.svg` 逐字一致），静态 35%、运行中另加 85% 高亮被遮罩裁切。
9. 时长锚客户端首见（父 `turn:{turn}`、状态行 `phase:{phase}:{seq}`、子行 `reasoning:{seq}`），向上取整到秒、1s 下限、无前导零；`document.hidden` 不 tick。
10. 父行元信息：运行中 `· {n}s···`，结束 `用时 {n}s · {steps} 步 · {toolCalls} 次工具调用` + 该轮文件/命令计数（零项省略、编辑按路径去重），`tabular-nums`。
11. 设置面板不再有「对话流节点自动折叠」开关，localStorage 无该键；两套主题下标题与扫光两端对画布底 ≥ 4.5:1。

## 判据（seam 映射）

| 行为 | 判据 |
|---|---|
| 1 | RTL：三轮记录 → `queryAllByTestId("turn-group")` 长度 3；`queryByTestId("task-summary") / ("status-row")` 均为 `null`；父行紧邻该轮首个子行之前。E2E：折叠态下 `tool-row` 不在 DOM，`message-row` 仍在且 `offsetTop` 与展开态相差 ≤ 1px。 |
| 2 | RTL：运行轮 `turn-group` 内恰有一个 `button[aria-expanded="false"]` 且有 chevron；点击后 `tool-row` 出现，其自身 `aria-expanded === "false"` 且无 `role="region"`；`Esc` 后父行回 `false` 且 `document.activeElement` 为该按钮。 |
| 3 | `tests/groups.test.ts` 逐例：运行三种构词；结束 0/1/2/3/4 类；两类断言全等 `已执行命令和读取文件`；四类断言前三 + `等`；任一标题不匹配 `/\d/`；计数乱序下标题稳定。 |
| 4 | RTL：运行中 `tool-row` 标题匹配 `/^正在运行命令 · bash · /`；定稿标题全等 `已执行命令 · bash`；两次 `data-name === "bash"`；展开体含参数原文。思考行 `正在思考 · \d+s···` → `已深度思考`。`waiting-row` / `retry-row` 在画布中 `queryByTestId` 为 `null`（仅静态「已重试」允许存在）。 |
| 5 | RTL：`composer-status` 在 `awaiting` / `thinking` / `tool` / `approval` / `question` / `retry` 六种记录下逐字显示 `derivePhase` 的相位词（`正在等待模型响应` / `正在思考` / `正在运行命令` / `等待你的审批` / `等待你的回答` / `正在重试（第 2 次）`）；空闲与已结束轮不渲染；`awaiting` 超 10s 时 `status-hint` 的 `className` 含 `text-fg-muted`、不含 `text-amber-*`（坏法 23 的杀手），同一测试里 `attempt-row` 的 `className` 仍含 `text-amber-*`（防误伤）。审批待决时画布内 `queryByTestId("status-row")` 为 `null` 且无新增状态节点。 |
| 6 | E2E（**先造时间差**：先渲染上一轮的结束父行，≥ 400ms 后再让本轮进入运行态）：活跃轮 `turn-group-title` 与 `composer-status` 的 `animationName !== "none"`、`animationDuration === "1.6s"`、`animationTimingFunction === "linear"`、`backgroundClip` 含 `text`；两元素 `animationDelay` 均 ≠ `0s` 且换算到 1.6s 周期后 |Δ| < 50ms（都从各自挂载起算时 Δ 会等于挂载间隔，必红）；已结束轮标题 `animationName === "none"`；图标节点 `animationName === "none"` 且 `backgroundClip` 不含 `text`；`emulateMedia({ reducedMotion: "reduce" })` 后活跃标题 `animationName === "none"`、`color` 为 `--fg-muted`、`···` 仍在。 |
| 7 | E2E：展开一轮后，每条子行图标的 `left` 与展开体 `getBoundingClientRect().left + 12` 相差 ≤ 1；展开体 `borderLeftWidth === "1px"`；`message-row` 的 `left` 不在该 x。RTL：每条标题都有 16px 图标节点。 |
| 8 | `KapokIcon.test.tsx`：六条 `clipPath > path` 的 `d` 与基准 SVG 逐字相等；静态层 `0.35`；运行中 `[data-testid="kapok-sweep"]` 存在、`g` `opacity === "0.85"`、`className` 含 `kapok-sweep`；两实例 id 不同；整层 `aria-hidden`。E2E：16×16，`kapok-sweep` 的 `maskImage` 含 `linear-gradient`。 |
| 9 | `phase-clock.test.tsx`（`Date.now` 打桩）：`key` 变即重锚（`turn:1→turn:2`、`phase:thinking:5→phase:tool:9`）；`nowMs` 推进不改锚点；`null` 返 `null`。`elapsed.test.ts`：`0/999/12_400/-5` → `1s/1s/13s/1s`。`clock.test.ts`：`hidden` 推进 3 秒零 tick、`visible` 后一次、`stop()` 后零。RTL：`{n}s` 与 `···` `aria-hidden`，相位词 `aria-live="polite"`，`nowMs` 推进时相位词文本不变。 |
| 10 | RTL：运行轮 `turn-group-meta` 匹配 `/· \d+s···$/`；结束轮匹配 `/用时 \d+s · \d+ 步 · \d+ 次工具调用/`；只跑一次 `read` 时无「已执行 N 条命令」；同一路径两次 `write` → 计 1 个文件；`font-variant-numeric` 含 `tabular-nums`。 |
| 11 | RTL：`Settings` 面板无「自动折叠」开关、`localStorage` 无对应键。`status-shimmer.test.ts`：三个类与两个 keyframes、`1.6s linear infinite`、只引用 `--fg-muted` / `--fg-secondary`、无十六进制、reduced-motion 三处退化、两端对 `--surface` 两主题 ≥ 4.5；`tokens.test.ts` 保持绿。退役彻底：在 `shell/src`、`shell/tests`、`shell/e2e` 内检索 `status-row` / `task-summary` / `turn-row` 命中数为 0（`kapok`、`turn-group` 不计）；`npx vitest run` 与既有 E2E 全绿。 |

## 坏法清单（变异种子）

1. 保留会话级任务头（改名也算）—— 「三个 `turn-group`、无 `task-summary`」必红。
2. 折叠父行时连消息一起藏 —— 「`message-row` 仍在且 `offsetTop` 不变」必红。
3. 运行中的轮默认展开 —— 「运行轮默认 `aria-expanded=false`」必红。
4. 点开父行顺带展开子行 —— 「子行 `aria-expanded === false`」必红。
5. 标题写死「进行中 / 已完成」—— `titleOf` 逐例必红。
6. 两类标题不省略第二个「已」—— 全等 `已执行命令和读取文件` 必红。
7. 超过三类仍全列 —— 「前三 + 等」必红。
8. 标题里塞计数 —— 标题不含 `\d` 必红。
9. 运行中按计数最高取标签 —— 「read×3 + bash 在跑 → 正在运行命令」必红。
10. 子行定稿丢掉工具名 —— 全等 `已执行命令 · bash` 必红。
11. 相位词写进 `data-name` —— `data-name === "bash"` 必红。
12. 画布里再渲染等待/重试行 —— `waiting-row` / 非静态 `retry-row` 为 null 必红。
13. 所有轮都扫光 —— 「旧轮 `animationName === "none"`」必红。
14. 两条标题各自从挂载起算（不同拍）—— 先造 ≥400ms 挂载间隔再断言 `animationDelay` 均非 0 且周期差 < 50ms，必红。
15. 图标跟着标题扫 —— 图标 `animationName === "none"` 且无 `background-clip: text` 必红。
16. 木棉用椭圆近似或只做一层 —— 六段 `d` 逐字相等 / 两层 opacity 必红。
17. 高亮层不遮罩 —— `className` 含 `kapok-sweep` + E2E `maskImage` 必红。
18. 竖线缩进画错（与展开体差 24px）—— 图标 `left` 差 ≤ 1 必红。
19. 时长改用日志 `ts` —— `phase-clock` 的 key/nowMs 判据必红。
20. 每秒把时长写进 `aria-live` —— 相位词文本不变必红。
21. 重试显示倒计时 / `∞` / 第二个计时节点 —— 文案与单计时节点判据必红。
22. 隐藏标签页仍每秒 tick —— `clock` 零调用必红。
23. 等待提示用回琥珀 —— `status-hint` 的 `text-fg-muted` 断言必红。
24. `prefers-reduced-motion` 只停文字不停图标 —— 三处退化齐全必红。
25. 保留「自动折叠」开关或偏好键 —— Settings 判据必红。
26. 退役不彻底（`StatusRow` / `status-row` 测试与 E2E 断言仍在）—— 全量 vitest/E2E 必红。

## 不验什么

- 不验 V3（历史索引轨/侧栏时间轴）与 V4（composer 外形/模型徽标）。
- 不验 DSH 的 step 级分组、Work details 四档、150ms 标题防抖、展开体高度上限、group 级滚动跟随（deferred）。
- 不验英文标题小写规则；只做中文构词。
- 不验 12px/14px 木棉可辨性（锁 16px）；不验鲸鱼动图、逐字点亮。
- 不验观感评分与动画帧率——前者归 UAT，后者不做门禁。
- 不验围栏教学卡、接管条、目标横幅、压缩 checkpoint 行、正文流式光标的视觉。

## 待裁决

- **父标题与 composer 状态行文案重复**：运行中父标题按 DSH 规则取当前工具分类（`正在运行命令`），composer 状态行也显示同一相位词，两处字面相同。DSH 的底部状态是固定「Deep diving」不换词，你要的是换词相位；若介意重复，可让父标题在运行中改显示「已办完的事，正在思考下一步」或只留结束态聚合。
- **会话统计只按轮出现**：没有会话总计；若要总计，需要顶部只读统计条（不折叠、不可点），判据加「总计 = 各轮之和」。
- **失败工具子行标题**：按 DSH「标签描述活动不描述成功」，失败仍显示 `已执行命令 · bash` + 失败色文字；若要「失败 N 条」，需改构词表。
- **展开体的引导线同时作竖线**：DSH 没有子行竖线；本契约按 Trae 式复用展开体引导线（图标左缘 = 展开体左缘 + 12px）。
- **自动折叠开关删除**：偏好键一并移除，既有 `Settings.test.tsx` 与 E2E 里相关断言要删；若希望保留键做兼容（读但不显示），需要额外一条判据。
