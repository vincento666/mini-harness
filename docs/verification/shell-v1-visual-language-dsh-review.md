# shell-v1-visual-language：契约与对齐复核

**日期**：2026-12-11（第一轮）／2026-12-11（第二轮）
**复核者**：独立子代理（与 proposal / design / spec / 契约撰写者不共享上下文）；输入只有文件路径，未读 git 历史与会话叙事。

> 第 1–4 节是第一轮记录（针对原稿），保留原样作为历史；撰写者已按 G1–G15 修改，**关闭状态与剩余缺口见第 5 节「第二轮复核」**。

## 结论（PASS 或 GAPS）

**第二轮：仍 GAPS**（7 条 still-open：G5、G6、G8、G15、N1、N2、N3；其中 G15 会让判据永远不绿，其余为判据不可测或恒真）。第一轮结论原为 GAPS 15 条（blocker 2 / major 9 / minor 4）。

第一轮最主要的三条是 G1（`ProcessRow` 的 props 无法表达「静态、无 disclosure」的任务头形态）、G2（hover 判据未钉测量对象）、G3（8 个语义 token 里 6 个与既有 `--n-*` 同值，双轨会漂移而 AA 判据按 `--surface` 计算）。这三条现已闭环。

## 六项检查

（第一轮记录）

### ① 可追溯

目标 1 句 → 5 条可观察行为 → 判据表逐条映射，坏法 10 条，结构成立。缺口：spec 有 4 个 Scenario 在契约里没有对应行为或判据——「减少动效」「任务头的两种形态」「旧 token 不漂移」「教学元素不退」；「字体栈与等宽数字」里的等宽数字无可定位元素。

### ② 可证伪

判据都写了能红的方式（Playwright 计算样式 + RTL 状态断言），坏法也确实是「做完但不对」。但有 3 处会伪绿：只有下界的 `height ≥ 32`；未钉测量对象的 hover 判据；「无阴影」「助手正文无圆角」「图标 16px 且 currentColor」三项 SHALL 没有断言。

### ③ 坏法覆盖

10 条覆盖了三处同源、真实高度、展开体套卡、hover 只改色、字符 chevron、Esc 丢焦点、事件冒泡、层级、AA、残留 border。缺三类：静态/可收起形态互换、`group` 挂在根节点导致悬停展开体也提亮摘要、任务头被统计行撑成 2–3 行。

### ④ 范围

`不验什么` 明确（V2/V3/V4、轮分隔线、目标横幅、触屏 44px、观感评分），但删掉了 PRD 已钉的条款却没有登记（§4.5.2 running 只显「详情」、§4.5.3 `user-select`/tooltip、§4.5.5 `userTouched`、§4.5.6 320px 与「↓ 新内容」、§4.5.7 140ms 与滚动锚点、F4 `8s···`）。

### ⑤ 可读

目标那句非实现者能读懂，合格。

### ⑥ 对齐

proposal 给出了 aligned / simplified / deferred 分类并声明「无对照」；不足是 DSH 引用不带 URL/commit，以及 PRD 的 hex 被替换未留原因。

### 已核实不构成缺口（现成证据）

- 嵌套 button：覆盖按钮是动作按钮的兄弟，HTML 合法。
- `data?: Record<string, string | number | boolean>` 透传 `<div>`：用仓库自带 tsc（strict、react-jsx）实跑编译 API 验证，不报错。
- Tailwind 3.4.14：`size-*`、`motion-reduce:transition-none`、`group/row` 命名组、`min-h-8`、`rounded-md`、`ml-6`、`pl-3`、`py-1`、`tabular-nums`、`max-h-[141px]` 均可用。
- 对比度数值复算无误（暗 5.89 / 4.90 / 7.85，浅 5.74 / 5.04 / 7.82；PRD 的 `#8A8A8A` 3.45、`#A8A8A8` 2.38，design 写的 3.46 / 2.30 属近似）。
- 既有 E2E 的 `page.getByTestId("task-summary").click()` 迁移后仍能命中（覆盖按钮是其后代）。

## DSH 十项

（第一轮结论，未变）

| # | 项 | DSH 怎样 / mini 怎样 | 结论 |
|---|---|---|---|
| 1 | 形状 | DSH 过程行 = [16px 图标][状态文字][chevron]、整行一个 disclosure；mini `ProcessRow` 与 PRD §4.5.1 图一致，props 名 DSH 未公开 | aligned |
| 2 | 机制 | DSH 由 ui-chat 过程行组件统一渲染全部过程行；mini 只迁 3 类，压缩行/披露行/轮摘要/子代理卡仍卡片 | simplified（代价：同屏两种过程行；触发：V2） |
| 3 | 语义 | DSH「tertiary 静置、hover 升 secondary」；mini 静置 `--fg-secondary`、hover 升 `--fg` | simplified（与 DSH 最淡档和 PRD hex 都不同，已在「待裁决」登记） |
| 4 | 不变量 | A：展开态纯客户端；B：失败与成功同高同密度；F：`data-*` 锚点保留 | aligned |
| 5 | 面 | 只改渲染面，模型/日志/宿主投影不变 | aligned（本 change 无对应面） |
| 6 | 失败 | 无新失败路径；`detail=null`、`diff` 未就绪沿用现状 | aligned |
| 7 | 组合 | DSH 组件 slot 注册；mini 单一组件 + `collapsible` 布尔，不做插件化 UI | simplified（有意） |
| 8 | 资源与约束 | 141px 上限、32px 行高、12px chevron 照抄；PRD §4.5.6 的 320px 上限与「↓ 新内容」不在本轮 | deferred（触发：V2） |
| 9 | 信任 | 无审批/权限面变化；行内按钮只开只读右栏 | aligned（本 change 无对应面） |
| 10 | 回放 | 已结束轮按折叠态渲染、不播折叠动画；mini `expanded` 是本地 state | aligned（`userTouched` 规则 deferred） |

## Gaps

（第一轮原表，保留作历史；当前状态见第 5 节）

| # | 位置 | severity（第一轮） | gap |
|---|---|---|---|
| G1 | design §4 `ProcessRowProps` ↔ §5 静态行 | blocker | props 无法表达「无 disclosure」的静态任务头 |
| G2 | 契约 判据 行为 1 | blocker | hover 判据未钉测量对象 |
| G3 | spec Req1 ↔ design §3 ↔ index.css | major | 6/8 语义 token 与 `--n-*` 同值，双轨漂移 + AA 判据失真 |
| G4 | 契约 行为 1 RTL、spec 锚点不退化 | major | 锚点清单与 `ToolRow.tsx` 现状矛盾 |
| G5 | 契约 行为 1（`height ≥ 32`） | major | 只有下界，无上界 |
| G6 | design §4 草图 ↔ §5 ↔ PRD F4 | major | 统计行换行口径三处不一 |
| G7 | design §3 ↔ PRD §3.4/F4 hex | major | 偏离未留原因 |
| G8 | spec Scenario 减少动效 ↔ 契约 不验什么 | major | Scenario 不可证伪 |
| G9 | spec Scenario 任务头两形态 ↔ `SessionCanvas.test.tsx:166` | major | 无判据，`tagName` 断言同义反复 |
| G10 | tasks 3.3 ↔ `SessionCanvas.test.tsx:140` | major | RTL 点击外层 div 不会展开 |
| G11 | 契约 行为 5 | major | 时间元素无锚点 |
| G12 | spec Req2 首句 | major | 总类外延覆盖 6 类却只迁 3 类 |
| G13 | spec Scenario 教学元素不退 ↔ 契约 不验什么 | major | 不可证伪 |
| G14 | tasks 6.2 | major | UAT 场次手册不存在 |
| G15 | 契约 行为 1/2 可执行细节 | minor | 颜色串格式、过渡中 matrix、缺 boxShadow/圆角/图标断言 |

## 无对照项

（第一轮记录，未变）

- **字体栈、`tabular-nums`**：DSH 未公开字体规格；proposal 已声明「无对照」，认可。
- **行内按钮命中区 24px**：PRD 只对触屏给 44×44，桌面 24px 取自 WCAG 2.5.8；已在契约「待裁决」登记。
- **`--line` / `--line-strong` 不做非文本 3:1**：PRD 未给数值；已在「待裁决」登记。
- **`--surface-hover` 取值**（暗 31、浅 240）：PRD 只给变量名；无对照。

## 第二轮复核

复核对象：更新后的 `proposal.md`、`design.md`、`specs/web-shell/spec.md`、`verification-contract.md`、`tasks.md`、`docs/verification/shell-v1-visual-language-uat.md`。`openspec validate --strict` 仍通过。

### 逐条关闭状态

| # | 状态 | 依据 |
|---|---|---|
| G1 | **closed** | design §4 加了 `collapsible?: boolean` 并写明「不渲染覆盖按钮与 chevron、`children` 不渲染、根节点不带 `aria-expanded`」；spec Scenario「任务头的两种形态」与契约 2/静态形态 用 `querySelector("button[aria-expanded]") === null` + 无 chevron + 无 `[role=region]` 判，可实现可判。 |
| G2 | **closed** | design §4 草图与 §5 输出 `-surface`（行容器，承载 `hover:bg-surface-hover` 与圆角/边框判定）与 `-summary`（摘要文字层，承载 `text-fg-secondary` / `group-hover/row:text-fg`）；契约 行为 1 与 1/hover 分别测量，图标同色用「图标 `color` == `-summary` 的 `color`」。 |
| G3 | **closed** | 能别名的 6 个 token 改成 `var(--n-*)`（design §3 表），`body` 改取 `--surface` / `--fg`（design §2、tasks 1.2、spec Req1）；tokens 测试要求解析 `var()` 别名并断言 `--surface === --n-950`、`--fg === --n-100`，双轨漂移被单一真源消除。残留断言缺口见 N2。 |
| G4 | **closed** | design §5 表与 spec Scenario「锚点不退化」已与代码一一对上：`tool-row`（name/status/call-id/subagent + 新增 expanded）、`reasoning-row`（running/expanded/seq）、`task-summary`（running，可收起时 expanded），不再声称三处都有五个锚点。 |
| G5 | **still-open**（minor） | 单行节点 `32 ≤ h ≤ 36` 已闭环；但 design §5「判据只钉它的**首行** ≥ 32px」与契约 行为 1「`task-summary-surface` 高度 ≥ 32」不是一回事——`-surface` 的 `getBoundingClientRect()` 是含统计行的**总高**（48–56），「首行」没有任何可测锚点。修法：删掉「首行」口径，改成 `task-summary-surface` 落在 `[32, 72]`（下界证不是卡片、上界防三行爆炸），或给统计行独立锚点并断言它位于 `-summary` 内。 |
| G6 | **still-open**（minor） | `flex-wrap` 只写在 `-surface` 上，而 design §5 要求统计是「摘要行的 `flex-wrap` 第二行」——按草图统计是 `-summary` 内的 `w-full` 子元素，而 `-summary` 自身是 `flex min-w-0 flex-1 items-center gap-2`、没有 `flex-wrap`，会横向溢出而不是换行。修法：把 `flex-wrap` 加到 `-summary`（或把统计挪成 `-surface` 的第二个子元素）并把 `task-stats` 的位置画进草图；同时补一行「统计恒在第二行，是对 PRD F4『右侧优先，窄屏换行』的简化」并进「待裁决」。 |
| G7 | **closed** | design §3 加了偏离条目并给比值（3.46 / 2.30，复算 3.45 / 2.38），契约「待裁决」登记两条 token 与人裁决路径。 |
| G8 | **still-open**（minor） | 判据已加（`emulateMedia({ reducedMotion: "reduce" })` + `transitionDuration` 含 `0s` + chevron 终态），但「摘要行与展开体的 `transitionDuration` 为 0s」是**恒真**——这两处本来就没有任何 `transition`，不实现 `motion-reduce` 也会绿。修法：断言对象收窄到 chevron（常态 `0.15s`、reduce 下 `0s`），摘要行/展开体不写 transition 就不必进判据。 |
| G9 | **closed** | 契约新增「2/静态形态」行（RTL：无 `button[aria-expanded]`、无 chevron、无 `[role=region]`；可收起时恰一个 disclosure）；design §7 与 tasks 3.3 把 `tagName === "DIV"` 改成「无 `button[aria-expanded]`」，断言不再同义反复。 |
| G10 | **closed** | design §7 与 tasks 3.3 明写「两处 `fireEvent.click(getByTestId("task-summary"))` 改为点行内 `button[aria-expanded]`」，与 `SessionCanvas.test.tsx:140/152` 对得上；`SessionCanvas.test.tsx:166` 的改法也写明。 |
| G11 | **closed** | design §5 规定 `task-timing`（`tabular-nums`）与 `task-stats` 锚点，tasks 3.3 落地，契约 行为 5 指定 `task-timing`；与 `SessionCanvas.tsx:78-81` 的两个 span 对得上。（计数元素仍未纳入断言，见 N2 之一行说明。） |
| G12 | **closed** | spec Req2 改成「本轮 SHALL 把画布内三处…迁到同一 `ProcessRow`」，契约「不验什么」补「压缩行、上下文披露行、轮摘要行、子代理卡仍在 V2 统一，不验其形状」，外延不再自相矛盾。 |
| G13 | **closed** | spec Scenario「教学元素不退」改成可测的「`fence-card` 仍保留边框类」，契约 行为 3 RTL 与 tasks 4.2 同步；`FenceCard.tsx:13-15` 确有 `data-testid="fence-card"` 与 `border border-amber-900`，断言可执行。 |
| G14 | **closed** | `docs/verification/shell-v1-visual-language-uat.md` 已建：5 个场次 + 11 行观察表 + 判决栏，tasks 6.2 指向同一路径。 |
| G15 | **still-open**（major） | 颜色串格式（design §8 `rgb(31, 31, 31)`）与 `boxShadow`/圆角/图标同色已补，但 chevron 判据写的是「等到 `matrix(0, 1, -1, 0, 0, 0)`」——Chromium 对 `rotate(90deg)` 的序列化是 `matrix(6.123233995736766e-17, 1, -1, 6.123233995736766e-17, 0, 0)`，**字面量永远不相等**，`expect.poll` 只会超时（reduce 模式下终态值同样是这个），该判据无法变绿。修法：解析矩阵用 `Math.atan2(b, a)` 换算角度断言 `≈ 90°`（±0.5），或逐字段容差比较（`b ≈ 1`、`c ≈ -1`、`a/d ≈ 0`）。 |

### 第二轮新发现（均为 minor）

| # | 位置 | 问题与一句话修法 |
|---|---|---|
| N1 | spec Req2「摘要行 SHALL 只暴露一个 disclosure 控件」 | 该规范句没加「可收起的」，与 Scenario「静态条 MUST NOT 出现 `button[aria-expanded]`」正面冲突，实现者与复核者可各读一种。修法：改成「**可收起的**摘要行 SHALL 只暴露一个 disclosure 控件」。 |
| N2 | 契约 判据 行为 5 / 坏法 13 | 坏法 13 声称「tokens 测试的『解析值相等 + body 引用』必须红」，但判据行 5 只断言 `--surface`/`--fg` 的**解析值**与 `--n-*` 相等，没有任何断言检查 `body` 规则引用的是 `--surface`/`--fg`——`body` 若仍写 `--n-950`，所有断言照绿（因为别名同值）；Scenario「旧 token 不漂移」的「与 S4 归档时一致」也仍无基线。修法：tokens.test.ts 加一条对 `body` 规则块的正则（`background-color:\s*rgb\(var\(--surface\)\)`、`color:\s*rgb\(var\(--fg\)\)`），并加一份两主题 22 个 `--n-*` 的显式值快照。 |
| N3 | 契约 坏法 12 ↔ 判据表 | 「hover 作用域挂在根节点」这条坏法的反向断言（悬停展开体后摘要**未**提亮）只出现在坏法清单与 tasks 5.1，判据表里没有对应行，第二道复核无处引用。修法：把它并进「1/hover」行，写成「在展开体上 `hover()` 后 `-summary` 仍为 `--fg-secondary`」。 |
