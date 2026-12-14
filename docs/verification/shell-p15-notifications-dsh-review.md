# shell-p15-notifications：契约与对齐复核（apply 之前）

GAPS

复核者与 proposal 撰写者不共享上下文；输入只有 proposal / design / tasks / verification-contract / spec delta、`docs/prd-web-shell.md` §4.2 §5 F7 F14 §10 OQ17、`docs/roadmap.md` P1.5 行、`docs/process/devops-loop.md` §0.4、`docs/reference/dsh-alignment-checklist.md`、三份 npm 一手 README（2026-12-14 实读）与既有壳实现（`shell/src/core/pending.ts`、`core/reduce.ts`、`core/paging.ts`、`stores/app.ts`、`runtime/prefs.ts`、`runtime/controller.ts`、`components/Composer.tsx`、`components/SettingsPanel.tsx`、`shell/e2e/s4-history.spec.ts`）。

---

## 六项检查

### ① 可追溯（每条目标有可观察行为，每条行为有判据）

基本成立：三类关注事件、四条件门控、静默基线、权限手势、设置持久化、移动审批都各有判据，且判据钉值（seq 比较、key 前缀、stop_reason 文案表、tag、onclick 回调）。

缺口：

- spec 写「批量生成的通知 MUST 保持到达顺序」（`spec.md:7`），contract 无任何排序判据。
- spec 的响应式条款含「审批/问答接管条」（`spec.md:59`），contract 与 E2E 只测审批条（`verification-contract.md:46-52`、`tasks.md:32`）。
- `attentionSnapshot.detail` 只取工具名（`design.md:22`），而 mini 有一类审批的「工具名」对人无意义（见 G1）。
- 通知标题取会话标题，但来源与空标题回退未定（见 G12）。

### ② 可证伪（每条判据都能失败）

大部分合格：「denied 时构造计数 0」「快照 `last_seq=N` 时 seq≤N 零调用」「同一条 `turn/end` 连续两次调用第二次 0 条」都能被杀。两处偏软：

- `tasks.md:31` 的 E2E「静默基线」用**已结束会话**，该路径 baseline 恒为 `null`（`design.md:82`），它杀不掉「seq 与 baseline 的比较被删/写反」这一变异（G9）。
- 「同一 key 两次 `notify` → 两次构造都带相同 `tag`」是形状断言，但配合「调用方差集只发一次」仍能杀变异，接受。

### ③ 坏法覆盖（至少 3 个「做完但不对」）

每节都有 3–5 条坏法，达标。仍缺三类最可能被「做完但不对」满足的坏法：多轮目标逐轮刷屏（G5）、问答条长文本在 375px 溢出（G6）、快照失败后整场静默且无恢复（G3）。

### ④ 范围（`不验什么` 明确，无实现细节混入）

- proposal 的「明确不做」清晰且零协议可核：请求集合确为 `/api/health`、`/api/sessions*`、`/api/commands`（`shell/src/runtime/http.ts:50` 的统一前缀 + `controller.ts` 各路径），`src/` 无新增需求。
- **契约文件本身缺 §0.3 要求的「不验什么」**，也缺一句话目标与证据等级（G8）。
- 范围缺口：roadmap P1.5 行要求「审批/问答接管条**与左栏状态点**响应式验收」（`docs/roadmap.md:287`），本 change 只写接管条，`明确不做` 里也没有它（G7）。

### ⑤ 可读（非实现者能读懂目标那一句）

`verification-contract.md` 没有「一句话目标」和「3–5 条可观察行为」两节，只有判据表；非实现者读完知道怎么判，但读不出「这一轮到底要交付什么、对应哪个 seam」。其余段落可读，坏法清单的表述质量高于平均。

### ⑥ 对齐（同名机制必须指到一手赋值点，否则写「无对照」）

十项都有结论，但三处记账不准：默认值（G2）、重连语义（G4）、静默基线的归属（G11）。逐项见下表。

---

## DSH 十项

| 项 | 结论 | 一手证据 / 无对照 |
|---|---|---|
| 1 形状 | simplified | <https://www.npmjs.com/package/dsh-ui-attention>：「`attention-engine.ts` is a pure state machine over the session list … `notifications.ts`, `beep.ts`, `title-flash.ts` are the injectable platform wires」。mini 同构拆成 `core/notify.ts`（纯函数）+ `runtime/attention.ts`（线缆），但输入源不同：DSH 读**会话列表的 pendingInteraction 状态**，mini 只能读**当前会话的 durable 投影**（`get().sessions` 的 `SessionEntry` 无该字段，`shell/src/runtime/types.ts:24`）。 |
| 2 机制 | simplified | 同上 README：「client/index.ts assembles them over `ctx.sessions.list` and the `settings.general.item` slot」；以及 <https://www.npmjs.com/package/@lsq64737/dsh-windows-notifications>：「reads the durable Harness `turn/end` result instead of inferring completion from a transient running-state change」。mini 的挂载点是 `store.applyFrame`（`design.md:84-88`），判定公式、点击聚焦并开会话、手势内请求权限与一手一致。 |
| 3 语义 | simplified | 三处分歧：<br>① **默认值**：一手三份都默认开（ui-attention「five iOS-style switches … all default true」）；windows「Enable notifications | On」；web-push「These event types are enabled by default」。mini 缺省关闭（`spec.md:11`）→ 与「正确性前提」冲突，见 G2。<br>② **权限降级**：ui-attention「While permission is `default`, the row shows an enable hint and the plugin falls back to sound + title flash」；mini 无任何替代通道（`design.md:38-45`）。<br>③ **tag / 重复**：web-push「Repeated notifications for the same session and event kind replace the previous row and alert again」；mini 用事件 key 作 tag，逐事件堆叠，见 G5。 |
| 4 不变量 | aligned（无对照于 A–F 执行点） | 一手无对应「日志/可观测」不变量条款，故 A–F 判据在 mini 侧：只读 durable（`design.md:24`）、不发请求（零协议）、不改事件流；执行点 `design.md:87-88` 的四条件门控。**无对照**：DSH 没有任何「通知不得动日志」的明文。 |
| 5 面 | aligned | ui-attention「persist … in the browser under the localStorage key `dsh-ui-attention.settings`」——与 mini 存 `shell:settings:1` 同层。隐私面：windows「Notification text can include the DSH Session title and is therefore visible to Windows and on the lock screen」——与 `design.md:128` 记的 deferred 隐私开关一致。 |
| 6 失败与降级 | simplified | ui-attention：拒绝后降级到声音 + 标题闪烁；windows：「Windows notification unavailable or rejected → In-page card fallback」「A desktop-delivery failure falls back to an in-page error or task card」；web-push：订阅过期由宿主删除记录、面板显示 disabled。mini 全部退化为「设置面板一行文案 + 静默」（`design.md:100`），且快照失败 → 整条连接静默（`design.md:83`）。 |
| 7 组合与扩展 | deferred | 三份 README 都是 `dsh plugin --profile web add <pkg>` 的插件形态；mini 无插件容器（ADR-0035 暂不做），内置进壳。触发条件：插件容器立项时再拆。 |
| 8 资源与约束 | simplified | windows：「Repeated Windows or in-page tests replace the unfinished test of the same kind … real task notifications retain their arrival order」+ 独立 `Task completed` 开关（正为抑制逐轮刷屏）；web-push：push 24h 过期、activity suppression 空闲阈值 1–30 分钟。mini 无节流、无替换上限，只有总开关（G5）。 |
| 9 信任与授权 | aligned（正文脱敏部分无对照） | 一手只规定「文本可含会话标题、锁屏可见」（windows 隐私段）与「payload 加密到 p256dh」（web-push）；**无对照**：DSH 没有「正文不含工具参数/路径」的明文条款，mini 的这条更严（`design.md:49`），属自加约束，不是对齐项。点击通知只做 `window.focus()` + 选中会话，不改变任何授权语义。 |
| 10 回放与确定性 | aligned（重连一处相反，见 G4） | windows：「Initial page load, refresh, and reconnect establish a silent baseline, so old events are not replayed as new notifications」✓；ui-attention 用 running 翻转判完成（瞬时），mini 取 durable `turn/end` + `seq` 基线，与 windows 同路、与 ui-attention 不同。差异只在断线重连：mini 对断线期间的新事件重连后提醒一次（`design.md:90`），ui-attention「Refreshing or reconnecting does not re-alert」。 |

---

## GAPS

> 每条给位置与 severity。`blocker` 指不改就不能进 apply；`major` 指必须在人审时裁决或改判据；`minor` 指顺带修。

| # | severity | 位置 | 问题 |
|---|---|---|---|
| G1 | major | `proposal.md:40`；连带 `design.md:22,48` | 「不做计划审批（plan-review）：mini 的 plan 是事件与前端横幅，没有独立审批语义」与实现不符。`src/mini_harness/loop/turn_loop.py:345-347` 对 `exit_plan_mode` 落 `approval/request` 并带 `purpose="plan-review"`，`src/mini_harness/tools/dispatch.py:112-121` 走 `approval_gate.request(detail="计划复核")`。后果：这类审批会以「需要审批：exit_plan_mode」通知出去（DSH 把它当独立事件类），正文对人无意义。要么在 `attentionSnapshot` 里把 `purpose=plan-review` 映射成「计划复核」，要么在 proposal 里如实写「计划复核按普通审批通知、正文给工具名」并交人裁。 |
| G2 | major | `spec.md:11`（缺省关闭）、`design.md:38-45`（denied/unsupported 只显示文案）、`proposal.md:53` | 缺省关闭 + 被拒无替代通道，与 proposal/PRD 自称的「通知是 `--approval-timeout 0` 的正确性前提」直接冲突。一手三份 README 全部默认开（见上表第 3 项），且 ui-attention 在 `default` 时降级到声音 + 标题闪烁。**判断**：这不是 PRD 措辞问题，是 notifier 的默认值与降级策略问题——正确性前提要求「通道可用」，而当前设计允许「通道存在但默认关、且被拒后完全无声」。需人裁：缺省改为开，或在 `capabilities.approval_timeout_seconds === 0` 时于设置/会话头显式警告「通知未开启」。 |
| G3 | major | `spec.md:9`、`design.md:83,127`、`verification-contract.md:35-44` | 「快照不可得 → 该次连接保持静默」本身自洽：`startStream` 先 `loadSnapshot` 再连流（`shell/src/stores/app.ts:213-239`），宿主 `snapshot=1` 恒返回一帧、空日志 `last_seq=-1`（`src/mini_harness/cli/host.py:842-856`），与「首连无游标 → 全量回放」的既有语义不冲突。但它把「一次快照失败 = 本会话召人通道整段消失」写成了静默契约，恰好命中本 change 要解决的场景（长跑 + 离桌 + 无限等待）。契约里只有「快照缺失 → 0 次」，没有恢复路径判据。需人裁：接受该代价，或加「断线重连时重试快照并在设置面板显示『本轮通知已关闭』」。 |
| G4 | major | `design.md:90`、`proposal.md:52` | 断线期间新出现的待决/轮尾在重连后提醒一次——与一手 windows「reconnect establish a silent baseline」相反。mini 的行为（错过的仍然提醒）可能更好，但这是**语义差**，proposal 的 aligned 清单却把「静默基线」整条记为 aligned，没有记账。结论应改为 simplified/差异 + 理由 + 人裁。 |
| G5 | major | `design.md:68`、`spec.md:7`、`verification-contract.md:16-23` | `tag = 事件 key` ⇒ 每条事件一条常驻通知；而一手 web-push 是「同会话同类替换并再响」，windows 把「完成」单列开关正是为压逐轮通知。mini 单一总开关 + 逐事件 tag ⇒ 目标七轮自动续跑会留七条「本轮已停止/已完成」通知。且 `AttentionEvent.key` 对 `turn-end` 的形状没定义（是 `turn-end:<seq>` 还是常量？前者堆叠、后者替换），判据里也没有「多轮目标」这情形。 |
| G6 | major | `verification-contract.md:46-52`、`tasks.md:32`、`spec.md:59` | 响应式判据只测审批条。`shell/src/components/Composer.tsx:277` 的问答标题行是 `flex items-center gap-2`（**不换行**，审批头 237 行才是 `flex-wrap`），长问题在 375px 会横向溢出，正踩 spec 的 MUST。`design.md:107` 提到过 `question-input`，但 contract 表和 E2E 都没接。口径本身一致（375×812，与 `spec.md:61`、`shell/e2e/s4-history.spec.ts:124-133` 同参数），只是覆盖不足；`question-submit`、`question-option` 的 24px 命中区同样没判据。 |
| G7 | major | `proposal.md:32`、`spec.md:59`、`docs/roadmap.md:287` | roadmap 的 P1.5 行把「审批/问答接管条**与左栏状态点**响应式验收」一起裁进本 change；proposal 的响应式段落与 MODIFIED Requirement 只写接管条，`明确不做` 也没提左栏状态点（`SessionSidebar.tsx:374` 有 `data-status` 状态点，PRD §4.2 定义其待决优先级）。要么补一条判据，要么写 deferred 交人裁。 |
| G8 | major | `verification-contract.md` 全文 | 缺 §0.3 的四段：一句话目标、3–5 条可观察行为（按 seam 映射）、证据等级（读到/推到/跑到/真实应用复现）、「不验什么」。前三段缺失使「可读」这一项无法通过；第四段缺失使「范围」这一项只能靠 proposal 的「明确不做」代偿。 |
| G9 | major | `tasks.md:31` | E2E「静默基线」用已结束会话（`0123…`），该路径走 `replayHistory`、baseline 恒 `null`，杀不掉 `tasks.md:44` 里自己列的变异「基线失效重放历史」。应改为：活会话（历史里有 `turn/end`）刷新 → 历史零通知 → 追加一条新 `turn/end` → 恰 1 条；或明确「该变异由 `tests/stores/app.test.ts` 负责」，E2E 只留 null-baseline 分支。 |
| G10 | major | `proposal.md:53,57-60` | 判为 simplified 的四项（只覆盖当前会话、单一总开关、缺省关闭、无降级兜底）没有任何一条进「人裁记录」——人裁记录只有「页面关闭形态」与「触发集合」。按 AGENTS 与 checklist 用法，simplified/deferred 是建议、由人裁决后才记账。其中「缺省关闭」与「只覆盖当前会话」直接影响正确性前提，不能由 agent 自行定案。 |
| G11 | minor | `proposal.md:49` | 把「刷新/重连建立静默基线」记在 `dsh-ui-attention` 名下。该包 README 的原话是「Refreshing or reconnecting does not re-alert」（去重语义），「silent baseline」是 `@lsq64737/dsh-windows-notifications` 的原话。转述把两家的机制并成一家，应分列。 |
| G12 | minor | `spec.md:7`、`design.md:33` | 通知标题 = 会话标题，但 store 侧取标题的来源（`sessions[]` 查找？`session/start` 投影？）与空标题回退未定义；刚建会话、列表未刷新时 title 可能为空串。 |
| G13 | minor | `design.md:24`、`tasks.md:8` | `AttentionContext.notifyOnDone` 无任何生产调用方会传 `false`（设置只有总开关）。按仓库「不加没被要求过的可配置性」应删，或在 proposal 里写清它是给下一轮分列开关留的位置。 |
| G14 | minor | `design.md:67` | `notify` 只对「权限不 granted」静默；`Notification.permission === "granted"` 时构造仍可能抛（系统策略/企业策略），未规定。一手 windows 用 `windows-notifications:` 前缀记录权限、投递与设置失败（不变量 F 的可观测面）；mini 全静默。 |

---

## 建议但不阻塞

1. `attentionSnapshot` 会在**每一条** durable 帧上重扫 `projection.records`（`assistant/chunk` 也是 durable，且不计入 2000 的分页阈值，见 `core/reduce.ts:17-18`、`core/paging.ts:11-21`），长回答里这是 O(n)/chunk。可在 `attentionSnapshot` 里先按 `context.pending` 与 `lastSeq` 缓存，或只在 `frame.type` 属于四类关注事件时才计算。
2. `design.md:84` 的「`attentionSeen === null` 先以当前投影播种」在语义上是「吞掉第一帧」。实际不可达（任何审批/问答/轮尾都有前置 durable 帧，且 baseline 帧会先播种），但契约没写清播种发生在该帧**之前**还是**之后**，建议一句话钉死。
3. spec 的「断线续读 MUST NOT 把历史事件重放成新通知」建议补一句区分：断线**期间**新落盘的事件重连后提醒一次（即 design §3 的语义），避免读者按字面理解成「重连后一律静默」。
4. UAT 场次表（`docs/verification/shell-p15-notifications-uat.md`）没有「目标七轮自动续跑只留一条通知」的观察项；若 G5 改 tag 授权，这张表要同步。
5. `design.md:46` 说「重启/续聊后新轮一定产生更大 seq」——成立，但 `lastTurnEndSeq` 在分页截头后仍取最后一条 `turn/end`，建议在 core 测试里补一条「记录被 `pageRecords` 截头后仍取到最后一条轮尾」。

---

## 结论

**需先改契约**：G1–G10 中有五条（G2、G4、G5、G10 属人裁项；G3 属代价接受项）必须先由人裁决，G6、G7、G8、G9 属判据/契约结构问题，改完再进人审与 apply。

---

# 第二轮复核（2026-12-14，同一契约的第二轮，也是 §0.4 允许的最后一轮）

GAPS

输入为修改后的 proposal / design / tasks / verification-contract / spec delta / UAT 场次表全文重读；既有壳实现按需复核（`core/pending.ts`、`components/SessionSidebar.tsx`、`runtime/types.ts`）。上一轮的代码与一手资料结论不再重查，只核「是否真改到」。

## 上一轮 GAPS 关闭情况

| # | 上轮 severity | 状态 | 证据位置 |
|---|---|---|---|
| G1 计划复核事实错误 | major | **关闭** | proposal:22,40；design:12,45,49；spec:30-33（新增 Scenario）；contract:33；tasks:1.1,1.2 |
| G2 默认关闭 vs 正确性前提 | major | **关闭**（人裁） | proposal:29,30,63；design:98-103；spec:11；contract:55-57；tasks:3.1,3.2；UAT U1 |
| G3 快照失败整连接静默 | major | **关闭**（人裁接受代价） | proposal:31,64；design:84,131；spec:9；contract:66；tasks:4.1 |
| G4 重连提醒与一手相反 | major | **关闭** | proposal:52,54,64；design:93,132；spec:9,40-43；contract:67；tasks:4.1 |
| G5 tag 逐事件堆叠 | major | **关闭** | proposal:23,53,65；design:30-31,68,135；spec:7,35-38；contract:46；tasks:1.2,2.2,7.3；UAT U6 |
| G6 问答条 375px 判据缺失 | major | **关闭** | proposal:32；design:108-110；spec:74,86-89；contract:79,81；tasks:5.5；UAT U9 |
| G7 左栏状态点未纳入 | major | **关闭** | proposal:32,66；design:112；spec:74,91-94；contract:80；tasks:5.5；UAT U9（`session-status-<id>` 已存在：`SessionSidebar.tsx:387`） |
| G8 契约缺 §0.3 四段 | major | **关闭** | contract:3-23（一句话目标 / 5 条 seam 行为 / 证据等级 / 不验什么） |
| G9 E2E 5.3 名不副实 | major | **关闭** | tasks:31；design:123；contract:65；tasks:7.3（变异措辞已改「基线比较被删/写反」） |
| G10 simplified 未人裁 | major | **关闭** | proposal:59-67（五条裁决 + 四项 simplified 确认） |
| G11 静默基线归属记错包 | minor | **部分关闭** | proposal:52 已按两家原句分列；proposal:49 未改 → R1 |
| G12 标题来源与空回退 | minor | **关闭**（引出 R8） | design:23,91；spec:7；contract:38,72；tasks:1.2,4.2 |
| G13 `notifyOnDone` 死参数 | minor | **关闭** | design:21-24 已删；contract 已删「轮尾开关」行；tasks:1.2 不再提 |
| G14 构造抛错无规定 | minor | **关闭** | proposal:27；design:70；contract:49；tasks:2.2 |

## 五条人裁在四个落点的一致性

| 裁决 | spec | design | contract | tasks | 其它 | 一致 |
|---|---|---|---|---|---|---|
| 默认开 + 待授权提示 | :11 缺省开启/待授权/实际发送以权限为准 | :98 缺省 true；:100-102 勾选 + 「待授权」 | :55,:56 空存储与坏存储均为 true；:55 面板「待授权」 | 3.1,3.2 | proposal:29-30,63；UAT U1 | 是（打开面板的 denied 态另见 R5） |
| 快照失败本轮静默 | :9 MUST 保持静默 | :84；:131 记代价 | :66（标注已接受代价） | 4.1 | proposal:31,64 | 是 |
| 断线新事件重连提醒一次 | :9**MAY** + :40-43 Scenario | :93；:132 记语义差 | :67 断言 1 次 | 4.1 | proposal:54,64 | 否 → R3（词气不一致） |
| tag 同会话同类替换 | :7 + :35-38 Scenario | :30-31,68,135 | :46 | 1.2,2.2,7.3 | proposal:23,53,65；UAT U6 | 是（Scenario THEN 不可观察 → R4） |
| 左栏状态点纳入 | :74,:91-94 | :112 | :80 | 5.5 | proposal:32,66；UAT U9 | 是 |

## 第二轮 GAPS

| # | severity | 位置 | 问题 |
|---|---|---|---|
| R1 | minor | `proposal.md:49` | 来源摘要仍写 `dsh-ui-attention`「刷新/重连建立静默基线」；一手原句是「Refreshing or reconnecting does not re-alert」（去重），「silent baseline」是 windows 插件的原话。:52 已改对，只差这一行；不回改会与 :54 的「语义差」自相矛盾。 |
| R2 | minor | `design.md:45`；`core/pending.ts:32-39,65-72` | 计划复核靠 `purpose === "plan-review"` 判定，但 `PendingApproval` 只有 `kind/id/stepId/name/args/seq`，`pendingInteractions` 不产出 `purpose`。需写明是「扩 `PendingApproval`」还是「按 `name === "exit_plan_mode"` 判定」；`contract.md:33` 的 fixture 同时带 `name`，两种实现都能过，掩住了这个分叉。 |
| R3 | major | `spec.md:9` | 断线重连写「**MAY** 提醒一次」，而人裁（proposal:64）与 `contract.md:67` 都是确定行为（1 次）。规范用 MAY 等于允许实现跳过，与判据相反；且 UAT 没有断线场次兜底。改为 SHALL 即可。 |
| R4 | minor | `spec.md:35-38` | Scenario「多轮任务不堆叠通知」的 THEN 写「系统通知区只保留最近一条」——这是操作系统行为，壳不可观察、测试不可判。可观察事实是「七轮构造七次、`tag` 全为 `<sessionId>:turn-end`」。建议 THEN 改成后者，否则该 Scenario 只能靠人工观感。 |
| R5 | major | `design.md:103`、`contract.md:57`、`tasks.md:3.2` | 「存储里 `enabled=true` + `permission="denied"` 时打开设置面板」这一状态既无机制也无判据：`spec.md:11` 要求 MUST NOT 标记为已开启，Scenario 权限被拒（:60-63）要求「开关保持关闭」，UAT U10 也这么写；但 design 只规定「勾选开关时」的回落，contract 只测点击路径。默认开之后这是**常态**（老用户被撤权）而非边角。需补渲染/加载时的合取规则（或打开面板即把 denied 的 `enabled` 回写 false）与一行判据。 |
| R6 | minor | `design.md:85` | 「播种发生在该帧通知判定之前，因此首帧不会被当成新事件」与 `spec.md:5`「出现关注事件…SHALL 发送」字面冲突。实际不可达（审批/问答/轮尾必有前置 durable 帧），但既没判据也没记入 §7 取舍；建议要么改成「拿到基线时播种」，要么在 §7 明写这条已知偏差。 |
| R7 | minor | `tasks.md:5.5` | 未指定 fixture / seed（5.1 指定了 `s1-tools.json`）。长问题问答需要 mock provider 落一条长 `question/asked`，现有 seed 未必有；不写清该切片会卡在「造不出长问题」。 |
| R8 | minor | `design.md:91` vs `contract.md:38` / `tasks.md:1.2` | 标题空回退两处定义：design 说 store 取 `sessions[].title` 并回退 id8，contract/tasks 把回退钉在 core 的 `attentionEvents`。同一规则两个执行点，容易双写或都不写。建议只钉 core（store 只传可能为空的 `title`），删另一处。 |
| R9 | minor | `proposal.md:53,65,67` | 「tag 同会话同类替换」既写进 simplified，又注「一手 web-push 同款」；web-push 是页面关闭面，windows 一手是「real task notifications retain their arrival order」。结论应写成「与 web-push 对齐、与 windows 不同（替代换）」，并在人裁记录里只留一条（:65 与 :67 重复记同一件事）。 |

## 六项检查（第二轮）

- ① **可追溯**：G8 补齐后，每条行为都有判据；剩 R4（Scenario 不可观察）、R5（一个 MUST NOT 状态无判据）、R8（一条规则两个执行点）。**通过，带 3 处 minor/major 残留。**
- ② **可证伪**：5.3 改成「活会话刷新 + 追加一轮」，能杀「基线比较被删/写反」；全部判据都能失败。**通过。**
- ③ **坏法覆盖**：每节 3+ 条，新增计划复核、多轮堆叠、问答溢出、左栏溢出、构造抛错；仍缺「denied + 打开面板」这一坏法（R5）。**基本通过。**
- ④ **范围**：「不验什么」五条明确；零协议可核（白名单未变）；左栏状态点纳入后与 roadmap P1.5 行一致。**通过。**
- ⑤ **可读**：§0 有一句话目标与 5 条 seam 行为，非实现者可读。**通过。**
- ⑥ **对齐**：十项结论与 proposal:52-57 一致（aligned 的「默认开启」「刷新/首屏不重放」有一手原句支撑；重连记语义差；tag 记 simplified；正文脱敏记无对照）。只差 R1 一处来源摘要。**通过。**

## 判断

**GAPS（2 major + 7 minor）**：两条 major 都是改一两句话——R3 把 `spec.md:9` 的 MAY 改成 SHALL；R5 在 design/contract/tasks 各补一句「打开面板时按 `enabled && permission === "granted"` 决定开关显示」并加一行判据。按 §0.4「同一契约最多复核两轮」，这两处改完**不必再开第三轮复核**，直接进人审与 apply；七条 minor 可同批顺手改。

---

## 第二轮后修订（作者，2026-12-14）

第二轮两条 major 与七条 minor 已按复核意见处理；按 §0.4「同一契约最多复核两轮」不再开第三轮：

- **R3**：`specs/web-shell/spec.md:9` 的「MAY 提醒一次」改为「SHALL 提醒一次」，与 proposal 人裁、contract、tasks 一致。
- **R5**：`design.md` 增加「打开面板时开关显示 = 持久值 && 权限 granted，denied/unsupported 显示为关但不改写持久值」；`verification-contract.md` 增加对应断言；`tasks.md 3.2` 同步；`spec.md` 权限被拒场景与 UAT U10 改为「显示为关、持久值不被改写」。
- **R1**：`proposal.md:49` 改为 `dsh-ui-attention`「刷新与重连不 re-alert」，静默基线只归 `@lsq64737/dsh-windows-notifications`。
- **R2**：`design.md` 写明 `PendingApproval` 不含 `purpose`，由 `attentionSnapshot` 另扫 `approval/request` 建映射。
- **R4**：多轮场景改为「每轮各触发一次通知构造，替换键相同」，可观察值由 tag 判据承担。
- **R6**：`design.md` 明确 `attentionSeen === null` 时用 reduce **之前**的投影播种，避免吞掉连接后的第一条新事件；`verification-contract.md` 增「首帧播种」判据。
- **R7**：`tasks.md 5.5` 改用新增的 `shell/e2e/fixtures/p15-long-question.json` 构造长问题（`s1-question.json` 的问题只有一行，量不出换行）。
- **R8**：标题回退以 `design.md` 为唯一来源，contract/tasks 只引用。
- **R9**：`proposal.md:67` 的人裁记录与 `:53` 的 simplified 各自保留一处，不再重复列出 tag 细节。
