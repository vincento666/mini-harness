旧范围复核已作废（范围重写，2026-12-11）

# shell-v2-process-groups 契约与对齐复核（apply 前）

简称：P=proposal、D=design、S=delta spec、T=tasks、VC=verification-contract、M=`openspec/specs/web-shell/spec.md`、N=`/tmp/ui-chat-nodes.md`、R=`/tmp/ui-chat-readme.md`。

## 1. 结论：**GAPS**（blocker 6 / major 8 / minor 4）

| # | 位置 | sev | 问题 → 修法 |
|---|---|---|---|
|1|S:116、D:79、VC:28、VC:44|blocker|两类标题用例写成「已执行命令和已读取文件」，却自称「第二个『已』省略」。一手规则（N:186）是两标签都以「已」开头时第二个去「已」，正确串为「已执行命令和读取文件」；D:79 例子也写反。现文下正确实现红、错误实现绿 → 改三处期望值|
|2|S:7、S:26-28、D:46-51|blocker|一轮一个 group 条目、子行全在条目体内；消息夹在子行之间时，`CanvasEntry = {group}\|{row}` 只能把消息排到整组之后，违反 S:7「MUST NOT 让消息移位」与 S:28「原位置」。DSH 以 reply 切组正为此（N:213-216）→ 按非子行切段，或子行与消息同层排序|
|3|D:106 vs D:141、VC:30|blocker|判据要子行图标 `left = surface.left+24±1`，但展开体是 `ml-6 border-l pl-3`（+37）、子行 `px-2`（+45），正确实现必红 → 改断展开体 `border-left` 的 x = +24|
|4|M:717|blocker|设置条仍写「关闭时任务头退化为只读统计条」，未 MODIFY；归档后与 S:7「MUST NOT 再出现会话级任务头」互斥，`autoCollapse=false` 也无规格无判据 → MODIFY 并补关闭态 Scenario|
|5|M:366|blocker|「折叠行 SHALL 给图标、工具名与人话摘要」「工具名 MUST NOT 从卡片中消失」；S:111、D:89 把工具名移进展开体，未 MODIFY → 同步改或保留工具名|
|6|T:19、T:35、T:36|blocker|退役 `task-summary`/`status-row`/`turn-row` 会打红既有引用：s1-conversation:73/99/125/144/159/199/201、session-stream:126-128/137/151/216-217、v1-visual:105/135/222-224/286、s2-workbench:81/134；Settings.test:123/129、stream.test:227-284、transcript.test:35。T 只点 SessionCanvas.test，6.2 既有 E2E 回归必红 → 加 task 列文件改|
|7|P:38、D:52|major|「轮级分组」标 aligned 不成立：DSH 以 reply/输入切组（一个 Turn 可 G1/G2，N:213-216）、取消/失败轮保持展开（N:90-91）；一轮一组、取消轮折叠 → 改 simplified 并写代价|
|8|S:77|major|「由 `--fg-secondary` 升 `--fg`」与 D:122 非活跃标题底 `--fg-muted`、hover 才 `--fg` 冲突 → 按节点类型分别写取值|
|9|S:67（删 M:913）|major|MODIFIED 顺手删掉主规格「锚点不退化」Scenario；工具行/reasoning 行的 `data-name/data-status/data-call-id/data-subagent/data-running/data-seq` 再无判据 → 补 Scenario 与 RTL 断言|
|10|M:265 随 MODIFIED 丢失|major|统计口径（编辑按路径去重、读取/命令按次数）没了；S:103 只说「文件/命令计数」，VC:34 不验去重 → 新条保留口径并加「同路径两次 write → 1 个文件」|
|11|VC:30|major|「`message-row` 的 left 不在竖线 x 上」恒真（消息不在展开体内），杀不死「引导线穿消息」→ 改断消息行与展开体 border 不相交|
|12|VC:31、VC:35|major|坏法 22（等待提示用琥珀）无杀手：jsdom 不加载 CSS，判据 4/10 无颜色断言，E2E 未列 → 挪进 E2E 比解析后的 `--fg-muted`|
|13|VC:39-61|major|「退役 `StatusRow` 后仍有尾部状态行」不在坏法清单，唯一相关断言 s1:99/199 是 `toHaveCount(0)`（退役后恒真）→ 补第 24 条与 running 会话 E2E|
|14|T:13|major|孤儿无 task 覆盖：`transcript()` 的 `fold`（transcript.ts:126）、`isProcessRow`（:132）、store 的 `taskExpanded`/`toggleTask`（app.ts:87/122/257/500）→ 2.2/3.2 明写删除并改 store 与 SessionCanvas.test|
|15|VC:28|minor|「标题不含 `\d`」须限定 `turn-group-title`，整行含秒数|
|16|VC:31、T:35|minor|判据 6「已结束轮」需两轮 fixture，T:35 未要求|
|17|S:9|minor|分类映射/排序/元信息格式指给 `docs/prd-web-shell.md`，该文档无分类表（prd:397 只有过程统计）|
|18|S:3、M:316、VC:7|minor|requirement 标题已无「状态行」；M:316 仍写「轮摘要」；目标例「已调用工具并执行了命令」用「并」，不合 `A和B`|

## 2. A 六项检查

| 项 | 结论 | 依据 |
|---|---|---|
|① 可追溯|gap|目标↔判据基本对上；「删状态行」「`autoCollapse=false`」只有目标（#13、#4）|
|② 可证伪|gap|判据 5 后半恒真（#11）、判据 3 期望值写反（#1）、判据 10 想验色却落在 jsdom（#12）|
|③ 坏法覆盖|gap|6、17、22 无有效杀手，且缺「状态行未退役」一条（#13）|
|④ 范围|PASS|「不验什么」明确；判据 7 用 `kapok-sweep` 类名有轻微实现耦合|
|⑤ 可读|gap|目标可读，结尾例子不合构词规则（#18）|
|⑥ 对齐|gap|标题构词、TextShimmer、重试行都指到赋值点；「轮级分组」误标 aligned（#7）；竖线已自标无对照（P:36）|

## 3. B 十项对齐

| # | 项 | 结论 |
|---|---|---|
|1|形状|simplified：DSH 组在 Turn 内可切多段、有 `closed` 位；mini 一轮一组，代价=消息夹层不可表达（#2）|
|2|机制|simplified：DSH `process-groups.ts`+Group 座位+per-group `useDisclosure`；mini 纯函数+组件 state|
|3|语义|simplified：结束轮折叠、运行轮不折叠同 DSH；取消/失败轮 DSH 保持展开（N:90-91），mini 折叠（#7）|
|4|不变量|aligned：展开态纯客户端、不写日志、不改 `seq`，符合 A；子行归属渲染期推导未新增可写状态|
|5|面|aligned：模型/宿主面零变化，画布只读同一份日志投影|
|6|失败降级|deferred：DSH 对 stopped/failed/中途输入保过程可见；触发条件=引入 steering 时重审|
|7|组合扩展|simplified：DSH 靠 `uiConversation.groups` 注册；mini 内置单投影，触发条件=插件里程碑|
|8|资源上限|deferred：`min(400px,50vh)`、方向性渐隐、150ms 防抖不做；触发条件=折叠体超画布或标题抖动被实测|
|9|信任授权|aligned：审批/问答只走 composer 接管条（S:5、S:50）|
|10|回放确定性|simplified：DSH 保留手动展开选择（含 paging）；mini 刷新后统一折叠，代价=选择不持久|

## 4. C 特别核查

1. **主规格冲突**：除 #4、#5、#9、#10 外，其余 requirement 无 `task-summary`/`turn-row`/`status-row` 依赖（M:316 仅「轮摘要」措辞，#18）；M:905-908「任务头两种形态」随 MODIFIED 消失属预期。删掉的 Scenario 里四条被新语义替代，「锚点不退化」「过程统计去重」是真丢（#9、#10）。
2. **投影接缝**：消息夹层不可表达（#2）；「运行轮恒 open / 结束轮 open 由集合定」可用同一 `expanded` 集合表达（`running` 在行上覆盖，D:46/52），PASS；`fold`/`isProcessRow`/`taskExpanded` 成孤儿（#14）。
3. **组件退役**：`StatusRow` 退役的测试引用未覆盖（#6），`status-row` 断言退役后恒真（#13）；`SessionCanvas.test.tsx:126` 的 `task-summary` 首行断言只在 T:19 泛写。
4. **判据一致性**：判据 3 单位级不涉秒数 PASS，RTL 断整行会撞秒数（#15）；判据 5 几何不可达（#3）；判据 6 必须两轮（#16）。
5. **引文**：两处引文与原文逐字一致（N:156、R:142）；「第二个『已』省略」确为一手（N:186），契约用例写反（#1）；竖线/木棉扫光已自标「无对照」（P:36）。

## 5. 坏法 23 条 × 杀手

|#|杀手|结论|
|---|---|---|
|1|判据1 RTL 三轮计数 + `task-summary` 为 null|✓|
|2|判据1 `message-row` 仍在|✓|
|3|判据2 运行轮无 `button[aria-expanded]`|✓|
|4|判据2 子行 `aria-expanded=false`|✓|
|5|判据3 逐例构词|✓|
|6|判据3 两类字符串|✗ 期望值写反（#1）|
|7|判据3 前三 + 等|✓|
|8|判据3 标题不匹配 `\d`|✓|
|9|S:125 + T:7「live 优先」|△ 判据 3 未列 read×3+bash 反例|
|10|判据4 标题含相位词|✓|
|11|判据4 `data-name` 仍为 bash|✓|
|12|判据4 无 button/无 region|✓|
|13|判据6 旧轮 `none`|✓（需两轮）|
|14|判据6 图标 `animationName=none`|✓|
|15|判据7 六条 `d` + 两层 opacity|✓|
|16|判据7 `kapok-sweep` + `maskImage`|✓|
|17|判据5 图标 left = +24±1|✗ 判据本身不可达（#3）|
|18|判据8 锚点不随 `nowMs` 变|✓|
|19|判据8 状态词文本不变|✓|
|20|判据4 + S:48 文案/单计时节点|✓|
|21|判据8 hidden 零 tick|✓|
|22|—（jsdom 不量色）|✗ 无杀手（#12）|
|23|判据6 reduced-motion 三处退化|✓|

复核者：独立子代理（非撰写者上下文）　2026-12-11

## 第二轮复核（修订后）

### 结论：**GAPS**（blocker 4 / major 10 / minor 5）

### 1. 仍未修 / 修错

**blocker**

1. **【S:5 vs S:11、S:35-38、S:48】【blocker】** 同一条 requirement 内三处互斥：S:5 仍写「思考行、工具行、**等待行、重试行** SHALL 作为它的子行」；S:11 与 Scenario「等待与重试只在 composer 状态行」写「画布内没有等待/重试子行」；Scenario「重试不编倒计时」又要求成功后出现静态「已重试」子行。**修法**：S:5 改为「思考行、工具行、被打断尝试行（及成功后静态『已重试』行）」；S:36 的「重试」限定为动态相位。
2. **【VC:32（判据 6）、T:30、D:108】【blocker】**「同拍」判据测的是 `animationDelay` 差值，而**两边都不设 delay 时两者同为 `0s`、Δ=0**；即使实现从挂载起算（坏法 14），只要两元素在同一提交挂载也照样通过。它验的不是相位，而是「两个值相等」→ 坏法 14 必存活。**修法**：断言至少一方 `animationDelay !== "0s"`（∈ `(-1600ms, 0)`），并把父标题与状态行的挂载拉开 ≥400ms（先出状态行再开轮）后仍 |Δ|<50ms。
3. **【S:192、S:256-259、VC:33、D:100/D:126】【blocker】** 竖线仍自相矛盾：S:192 说「子行图标 SHALL 落在展开体 24px 处的 1px 引导线上」；Scenario 256-259 说「落在同一条 1px 引导线上（展开体左缘 + 内边距）」——引导线在展开体左缘、图标在 +12px，**二者差 12px，不可能同时成立**。判据（+12±1）可执行，但按 S:192 实现（`pl-0` 压线）会打红判据。**修法**：删「落在引导线上」，改「图标左缘 = 引导线 + 12px」；若要图标压线则改 `pl-0` 并重算判据——需人裁哪条是需求。
4. **【S:188 第二句】【blocker】**「第 n 步结束后为已结束轮时，该行 SHALL 显示本轮结束态聚合标题的静置形态（无扫光）**或**按当前相位退场；无任何进行中相位时 SHALL 不渲染该行」——「或」给两种读法，且前半与后半互斥（结束轮无进行中相位），与 Scenario「无进行中相位不渲染」冲突，还与父行标题重复。**修法**：删「显示聚合标题」分支，只留退场。

**major**

5. **【S:188 相位表 vs phases.ts:44-62、D:5「不改 `derivePhase` 判定」、T:20-23】【major】** spec 列「正在搜索代码 / 正在编辑文件 / 正在协调子代理 / 正在更新计划 / 正在调用工具 / 等待你的操作」，现有 `derivePhase` 给的是「正在搜索 / 正在写入文件（write 与 edit 同词）/ 子代理执行中 / 正在执行 {name}」，`todo_write`、`ask_user` 也走「正在执行」。无 task 改文案，判据 5 只断「对应相位词」不钉字符串 → 差异不会被门禁发现。**修法**：加一条 task 把相位文案表落到 `derivePhase`，判据 5 逐字断言。
6. **【M:263 主规格条款丢失】【major】** 原条「已见 `model/request` 且该步尚无任何 chunk / `tool/call` 时显示等待行，首个 chunk 或 `tool/call` 到达即移除」在新条只剩「等首 token 超过 10s 追加提示」，**等待相位的出现条件没重述**（`derivePhase` 的 `awaiting` 依赖它）。**修法**：在新条补回该条件，主体改为 composer 状态行。
7. **【S:62、S:89-92】【major】** 《过程行统一视觉》丢失原文「摘要行只暴露一个 disclosure（**覆盖整行**的 `<button aria-expanded aria-controls>`）」与「工具行新增 `data-expanded` 与 `aria-expanded` 同步」；恢复的「锚点不退化」Scenario 只断 `data-testid`/`-surface`/`-summary`/`data-name`，主规格 M:913 的 `data-status`/`data-call-id`/`data-subagent`/`data-running`/`data-seq`/`data-expanded` 全丢，而这些锚点在 `s1-conversation.spec.ts`、`session-stream.spec.ts`、`ToolRow.test` 里仍在用。**修法**：补回两条原文与锚点断言。
8. **【S:236-239】【major】** Scenario「只有活跃轮扫光」的 THEN 断言「本轮父/子标题与 composer 状态行有扫光」，但所有轮默认折叠，子标题不在 DOM → THEN 不可达。**修法**：加「展开该轮后」前提，或删「子标题」。
9. **【VC:33、D:126】【major】** 判据 7 仍带「`message-row` 的 `left` 不在该 x」——消息条目不属展开体，左缘恒为画布左缘，恒真；杀不死「引导线穿过消息」。**修法**：断消息行矩形与展开体 border 不相交，或取消息上下两条子行图标比对 x。（第一轮 #11 未修）
10. **【VC:66 坏法 26】【major】**「退役不彻底 —— 全量 vitest/E2E 必红」不成立：退役后残留的 `status-row` 断言是 `toHaveCount(0)`（恒真，见 `e2e/s1-conversation.spec.ts:99/199`），`task-summary` 断言删掉后也无从失败；「组件还在但没人断言」本身不可观察，是 dud mutant。**修法**：改成 mid-turn E2E 断言「画布内无相位行、只剩 `composer-status`」，并加一条源码级 grep/lint 门禁。
11. **【VC:63 坏法 23】【major】**「等待提示用回琥珀」仍无杀手：判据 5 不断颜色，判据 6 的 `--fg-muted` 属 reduced-motion 分支，E2E 没有 >10s 提示的颜色断言。**修法**：把 S:40-43 的 Scenario 落成 E2E（假时钟推 10s，断计算色等于解析后的 `--fg-muted`）。
12. **【P:40】【major】** 引文「A group closes when a reply, pending question, or error arrives」在一手文档查无此句（N:237 原文为 "Replies and independent separators close preceding groups immediately…"，且切组输入不含 pending question）。**修法**：换回逐字引文或改述并标来源。
13. **【P:39】【major】**「composer 常驻运行状态与标题同面」标 aligned 不成立：DSH 的运行状态是 **transcript 尾部指示器**（N:106：whale tail + shimmering elapsed，固定不换词），位置与换词都偏离一手。**修法**：改 simplified 或「无对照（用户裁决）」。
14. **【T:8、T:13、T:35】【major】** 孤儿清理仍不完整：`transcript()` 的 `fold` 参数（transcript.ts:126）与 `isProcessRow`（:132）无调用方，`store` 的 `taskExpanded`/`toggleTask`（app.ts:87/122/257/500）随任务头消失后也成死码；T:8 只说「同步改 `visibleCanvas` 调用方」，T:35 只删开关。**修法**：在 1.4 / 6.1 明写删除这三处。

**minor**

15. **【VC:27】【minor】** 判据 1「父行紧邻该轮首个子行之前」在默认全折叠下子行不在 DOM，需先展开；同行的 `offsetTop` 差 ≤1px 在「消息夹在子行之间」的 fixture 上对正确实现也过强。
16. **【T:35】【minor】** 要删的 `StatusRow.test.tsx` 不存在；实际引用埋在 `SessionCanvas.test.tsx:126`、`Settings.test.tsx:123` 与 E2E 里。
17. **【S:234】【minor】** 过程统计去重只剩另一 Scenario 的括注（WHEN read 五次，触发不了 write 去重）；判据 10 补了，spec 缺独立示例。
18. **【S:53】【minor】** 取消场景只留「等首 token」，主规格还包括「等审批」被取消的退场。
19. **【S:96】【minor】** 成功 `bash` 折叠行由「命令已执行 {首行}」改为「已执行命令 · bash」，命令首行移进展开体——超出用户裁决 2（只要求保留工具名），proposal/contract 未把它列为可见行为变更。

### 2. 已修（一行汇总）

| 项 | 判定 |
|---|---|
| B1「第二个已」示例与坏法 6 | 已修（S:214、D:71、VC:29/46、T:6 一致）|
| B2 `groupCanvas` 平铺结构 | 已修（D:37-46 `row`/`group-header`/`group-child`，消息独立条目，折叠时照旧产出）|
| B3 设置条任务头 | 已修（S:125-133 整条重写 + Scenario「没有自动折叠开关」）|
| B4 工具卡片 MODIFIED 是否过度 | 不算过度：与用户裁决直接冲突，必须改；条款与 5 个 Scenario 全保留（首行变更见 #19）|
| B5 退役测试引用 | 基本已修（T:35-36；文件名见 #16）|
| B6 审批条状态行 | 已修（S:167 改 composer 状态行；两个 Scenario 保留，「一次点击即受理」可执行）|
| 对齐标签 / hover 基色 / 统计去重 | 已修（P:40、S:72、S:234 + VC:36）|
| 坏法 23 / 26 的杀手 | 未修（#11、#10）|
| 锚点 Scenario | 修错/收窄（#7）|

复核者：独立子代理（第二轮）　2026-12-11
