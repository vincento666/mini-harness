# shell-v2-status-visuals 契约与对齐复核（apply 前）

## 1. 结论：**GAPS**

### blocker

1. **【specs/web-shell/spec.md:3-11 + 主规格 263】【blocker】** delta 用 `## ADDED Requirements`，却把状态行扩到「等首 token / 思考 / 规划 / 工具 / 重试」五个相位；主规格 263 仍写「首个 chunk 或 `tool/call` 到达后 SHALL 立即移除，MUST NOT 与思考行/正文并存」。而 `derivePhase`（phases.ts:221-229）在思考/规划/生成时返回非 null，SessionCanvas:447 照常渲染状态行——同一行将与思考行并存。归档后主规格出现两条互斥 MUST。**修法**：改 `## MODIFIED Requirements` 并把「立即移除」重写为「相位推进时同一条行换词，仅当 `derivePhase` 返回 null 时移除」，其余（唯一性、MUST NOT 倒计时）保留。

### major

2. **【spec:11 / design §5.2:95-98 / 判据 4】【major】** 规格要求「切换相位即重新锚定」，但设计只以 `seq` 为键；同一 step 的 awaiting/thinking/planning/generating 共用 `model/request` 的 `flags.seq`（phases.ts:229），换相位不换 seq → 锚点不重置，判据 4 只测 `seq 5→7`，杀不到此例。**修法**：键改为 `(seq, phase)`，并加一条「同 seq 跨相位时长清零」判据。
3. **【判据 2 / 坏法 4】【major】** 坏法「高亮层不做遮罩、整枚常亮 85%」无杀手：判据 2 只查 `kapok-sweep` 节点存在与 `opacity=0.85`，不查遮罩是否挂在它上面；判据 3 只查 `.kapok-sweep` 规则存在。**修法**：断言 sweep 节点 `className` 含 `kapok-sweep` 且 E2E 该节点 `maskImage` 含 `linear-gradient`。
4. **【design §5.1:76-83、§7:123-133 / 判据 1】【major】** 「文案与图标同色」不可成立：行容器无 `text-fg-muted`，图标继承 `--fg`；且 `.status-shimmer` 置 `color: transparent`。判据 1 让 RTL 比 `color` 相等，而 vitest 环境为 `node`、setup 只引 jest-dom、不加载 `index.css`（vitest.config.ts:6-9）→ 两边都无色，恒真。**修法**：行上补 `text-fg-muted`，并把同色判据移入 E2E 比计算色。
5. **【tasks 5.2 / design §4:69、§6:108】【major】** 木棉与 `ProcessRow` 是两条 `running` 通道；设计明令不叠 `icon-sweep`，但 tasks 5.2 未说 ReasoningRow 是否向 `ProcessRow` 传 `running`，判据 5/6 也不禁止叠加 → 双遮罩可全绿。**修法**：钉死「思考行不传 `running`，只由 `KapokIcon` 承担」，加一条「图标槽不含 `icon-sweep`」判据。
6. **【tasks 5.2 / SessionCanvas.tsx:336】【major】** 思考行要 `usePhaseClock(..., nowMs)` 却无 `nowMs` 来源；tasks 只改 StatusRow 的调用点（3.2）。**修法**：5.2 显式包含「给 `ReasoningRow` 增 `nowMs` 并改 SessionCanvas:336 调用」。

### minor

7. **【spec:9】【minor】** 「扫光 MUST NOT 作用于正文、按钮与标题」无判据、无坏法；补一条 className 白名单或 E2E 反向断言。
8. **【verification-contract 行为 10】【minor】** 对比度只有契约判据、spec 无对应 MUST/Scenario；把 ≥4.5 写进 delta。
9. **【spec:5】【minor】** 「语义色只留给错误与审批」与主规格 917「被打断尝试 SHALL 保留琥珀」相抵；收窄为「等首 token 提示 MUST NOT 用琥珀」。
10. **【判据 7】【minor】** 「无倒计时」只靠关键词负断言，而倒计时完全可以写成 `· 3s`；改判「组件不接收 delay / 无第二计时节点」。
11. **【proposal:33-37】【minor】** 思考行的时长与 `···` 在所引 README 无赋值点（该段只讲摘要跟随与定稿回第一行），应转引 PRD F4 的 `ui-chat` 出处或标「无对照」；倒计时那句一手确实存在（README 第 42 段「anchors…client receipt…rounds…up…one-second floor」），但被引文截掉，建议补引。
12. **【design §2:11 vs §5.2:98】【minor】** 「props 不变」与「不再传 `sinceMs`」自相矛盾，删前者。
13. **【判据 3 / tasks 6.1】【minor】** E2E 须先在同一节点断 `1.6s`、再 `emulateMedia`，否则 `animation-name: none` 可因类未生效而虚过；「木棉只有静态层」建议加 `display: none` 断言。

## 2. A 六项检查

| 项 | 结论 | 依据 |
|---|---|---|
| ① 可追溯 | gap | 目标↔行为 1–10 齐；行为 10（对比度）无 spec Scenario，行为 3 的「不作用正文/按钮」无判据（gap 7、8） |
| ② 可证伪 | gap | 判据 1 的 color 相等恒真（gap 4）；判据 7 负断言过弱（gap 10） |
| ③ 坏法覆盖 | gap | 15 条坏法中 #4 无杀手（gap 3）；#11 只被关键词挡住 |
| ④ 范围 | PASS | 「不验什么」8 条明确，未混入实现细节 |
| ⑤ 可读 | PASS | 「目标」一句可独立读懂；行为 2「简直到花开」疑为「直至」笔误，不影响裁决 |
| ⑥ 对齐 | gap | 重试/思考行有 URL；倒计时一手存在但未引原句；思考行时长指不到一手（gap 11）；图标扫光已如实标「无对照」 |

## 3. B 十项对齐

| # | DSH 怎样 | 本 change 怎样 | 结论 |
|---|---|---|---|
| 1 形状 | retry 节点跨轮投影成一条 muted 状态行，成功后静态标签 | 同一 `StatusRow`，锚点 `data-testid/data-phase/data-seq` 保留 | aligned |
| 2 机制 | 客户端 runtime 投影；仅最新未解重试有 shimmer；Host running 位控动画 | `derivePhase` 渲染期投影；`phase!==null` 即有扫光 | aligned |
| 3 语义 | 倒计时锚客户端接收、向上取整、1s 下限、`∞`/有限上限、点开看精确延迟 | 已等待时长、向上取整、1s 下限、无 `∞`、detail 常显 | simplified：无 delay 字段；代价＝无剩余时间与上限；触发＝`model/retry` 增 delay |
| 4 不变量 | 行由事件派生，倒计时属客户端事实 | 同上；重放锚点从 0 起算已写明 | aligned（已披露非日志事实） |
| 5 面 | 模型/日志/宿主不受 UI 影响 | 零协议、零日志字段 | aligned |
| 6 失败与降级 | 取消/成功后静态标签；shimmer 停 | reduced-motion、隐藏页、`derivePhase=null` 退场均有判据 | aligned |
| 7 组合 | ChatNode 注册式扩展相位 | 内置 `derivePhase` 枚举 | simplified（V1 已定）：新增相位要改 phases.ts；本 change 不动 |
| 8 资源 | 未公开 1.6s/35→85 等像素值 | 取 PRD §4.5/F4，只动 paint | simplified：无帧率门禁；触发＝真实端点卡顿 |
| 9 信任 | N/A（纯视觉） | N/A | aligned |
| 10 回放 | 倒计时锚客户端接收，刷新即重算 | 重放从 0 起算，已写进 design/契约 | aligned（口径已有判据） |

## 4. C 三处特别核查

1. **ADDED vs 主规格 261-313**：`MUST NOT 倒计时` 与唯一性无冲突（主规格 263 已写「已等待时长」，delta 只是重复）；**等首 token 退场冲突成立**（见 gap 1），必须改 MODIFIED。另注意 delta:5 的「语义色只留给错误与审批」与 917 相抵（gap 9）。
2. **时长锚点替换是否被 tasks 覆盖**：StatusRow 一侧已覆盖（tasks 3.2 明确改 `SessionCanvas` 停传 `sinceMs`；`phaseRecord/sinceMs` 成孤儿会被 `noUnusedLocals` 抓住，tsconfig:9）。**ReasoningRow 一侧未覆盖**（gap 6）：`SessionCanvas:336` 只传 `text/running/seq`，无 `nowMs`，设计 §6 却要求 `usePhaseClock`。
3. **reduced-motion 判据**：`animation-name: none` 与「`···` 仍在」都可执行且非空（`···` 是独立 `aria-hidden` 文本，删掉即红，能杀坏法 8）；`color` 对 `--fg-muted` 可用 `getPropertyValue('--fg-muted')` 解析后比较。两处需收紧：断言顺序（gap 13）、木棉静态层未被验证（gap 13）。

复核者：独立子代理（非撰写者上下文）
日期：2026-12-11

## 第二轮复核（修订后）

**结论：GAPS（blocker 0 / major 0 / minor 8）**。第一轮 1 个 blocker 与 5 个 major 已全部消除，契约可进入人审；下列 8 条 minor 是判据与规格之间的最后一层对不齐，落盘即可。

### 13 条处置

| # | 判定 | 依据 |
|---|---|---|
| 1 ADDED→MODIFIED | 已修 | spec:3-11 重述整条；收窄到 `awaiting`/`retry` 后与主规格 263 不再互斥，`retry` 发生在首 delta 之前，两者不同时在校；9 条原 Scenario 逐条在位（首 chunk 退场、重试折叠、任务头唯一、进行中的轮、展开粒度、关闭自动折叠、围栏与压缩行、统计去重、轮收尾退场），正文三段与 265/267 逐句一致 |
| 2 锚点键 | 已修 | spec:11「按 `(phase, seq)` 变化重新锚定」+ design:97-99 + 判据 4 + 坏法 19 |
| 3 坏法 #4 杀手 | 已修 | 判据 2 加 `className` 含 `kapok-sweep`，E2E 加 `maskImage` 含 `linear-gradient` |
| 4 同色判据 | 已修 | design:78 容器 `text-fg-muted`、:89 只量图标与容器；判据「1/颜色」迁 E2E 并明写 MUST NOT 在 jsdom 比色 |
| 5 双遮罩 | 已修 | `sweepIcon` 改名（design:66、tasks 5.1）、思考行不传（design:69、tasks 5.2）、反向断言（判据 5）、坏法 17 |
| 6 ReasoningRow `nowMs` | 已修 | design:12/112、tasks 5.2 明写改 `SessionCanvas:336` |
| 7 扫光不出过程区 | 已修 | spec:7 MUST、Scenario:83-86、判据 3 反向、坏法 18 |
| 8 对比度进 spec | 已修 | spec:7 末句 + Scenario:88-91 + 判据 10 |
| 9 语义色收窄 | 修错 | spec:5 已收窄正确；但判据 8 把 `attempt-row` 断言放进 `StatusRow.test.tsx`，该组件不渲染 attempt-row（见下 3） |
| 10 无倒计时 | 已修 | spec:5 + 判据 7 + 坏法 11；残余见下 6 |
| 11 一手引文 | 已修 | proposal:32 补入倒计时原句（与 README 第 42 段逐字一致）；proposal:34 如实标「无赋值点、转引 PRD 附录 D」，该附录确实存在（prd:744） |
| 12 props 矛盾 | 已修 | design:11 改为 props 收缩 |
| 13 断言顺序 | 已修 | design:179、判据 3、tasks 6.1 均写明先量 1.6s 再 `emulateMedia`，并加 `display: none` |

### 仍未修 / 修错（均 minor）

1. **【判据 1 相位白名单】【minor】** 只列 `tool` / `thinking` / `generating` / `approval`，漏 spec:5 明写的 **`planning` 与 `question`**；且「四种 `PhaseView` 渲染 `SessionCanvas`」与实现不符——闸门在 `SessionCanvas`，它吃 `records`（见 `SessionCanvas.test.tsx:9-55`），`StatusRow` 本身无条件渲染。**修法**：改写成「用 records 构造六种非白名单相位」，补齐 `planning` / `question`。
2. **【判据 4】【minor】** 锚点取 `Date.now()`（design:97）而断言只给假 `nowMs`，不钉 `Date.now` 打桩就无法复现「13s」；design:166 有、判据页没有。**修法**：判据 4 补一句 `vi.spyOn(Date, "now")`。
3. **【判据 8 / tasks 3.1】【minor】** `attempt-row` 琥珀断言的落点错位：`StatusRow` 不渲染它，须同文件额外渲染画布或挪入 `SessionCanvas.test.tsx`。
4. **【Scenario 扫光不出过程区 :83-86 vs 判据 3 反向】【minor】** Scenario 说「正文**与按钮**」，判据只断正文。**修法**：补按钮节点，或把 Scenario 的「按钮」删掉。
5. **【Scenario 定稿后停扫 :43-46】【minor】** 新增从句「成功重试留下的静态『已重试』行无动画」无判据（判据 7 只断计数与文本）。**修法**：E2E 对 `retry-row` 断 `animationName: none`。
6. **【判据 7 / 坏法 11】【minor】** 「无倒计时」以 `status-countdown` 与 `*-elapsed` 命名约定为界，手写一个裸 `<span>3s</span>` 即可绕过。**修法**：改断整行拼合文本匹配 `^正在重试（第 \d+ 次）· \d+s···$`。
7. **【design §5.2:103 vs spec:7】【minor】** design 声称「重放/刷新后锚点从 0 起算——规格如实写明」，spec 并无此句。**修法**：把这句（不变量 A 的披露）真的写进 spec:7。
8. **【spec:123-126 保留的 Scenario】【minor】** 收窄后「等审批」不再有状态行，该 Scenario 的「或等审批」前提变成恒真、不再检验任何东西（MUST NOT 仍成立）。**修法**：删掉「或等审批」，或注明审批由 composer 接管条承载。

### 坏法 19 条 × 杀手核对

1→判据 1；2/3→2；4→2+E2E；5/6/7→3；8→3 的 `···`；9→4；10→4；11→7（弱，见上 6）；12→6；13→5；14→9；15→8；16→1 白名单（需补两相位，见上 1）；17→5 反向；18→3 反向；19→4。**19 条均有杀手**，无空挂。

复核者：独立子代理（第二轮）
日期：2026-12-11
