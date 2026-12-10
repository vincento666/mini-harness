# shell-s2-workbench — 契约与对齐复核

**日期**：2026-12-10。**复核者**：独立上下文子代理（只读，未参与撰写）。**输入**：change 的 proposal / design / tasks / verification-contract / `specs/web-shell/spec.md`、PRD F8/F9/F10 与 §4.3/§4.4/附录 D/OQ4–OQ6、`docs/reference/{plan-and-todo,goal-rounds}.md`、`src/mini_harness/{events/projection.py,tools/fences.py,tools/dispatch.py,tools/file_tools.py,tools/assistant.py,loop/turn_loop.py,goals.py,cli/host.py,cli/web.py}`、`shell/src/{core/transcript.ts,core/reduce.ts,core/events.ts,core/tools.ts,core/paging.ts,stores/app.ts,runtime/controller.ts,components/RightRail.tsx}`、`scripts/shell-gates.sh`、`openspec/specs/web-shell/spec.md`、DSH 十项清单、`docs/process/devops-loop.md` §0.4。

## 裁决与摘要

**GAPS**（`devops-loop` §0.4 六项：可追溯 / 可证伪 / 坏法覆盖 / 范围 / 可读 / 对齐）。

- **blocking 9 条**：全部是「规格里的事实与宿主/壳源码对不上」或「与既有主规格、门禁直接冲突」，不改就会把错误值写进测试或做出不可达的 Scenario。
- **non-blocking 16 条**：判据不钉值、任务漏机制、DSH 锚点不可核对等；apply 前顺手修即可。
- 核心结论：**「零 `src/` 改动」在修掉 B1/B2 后成立**；当前规格里的「停滞横幅」「写前必读围栏卡」两条若保留，反而会逼出 `src/` 改动或编造事实。

## 对照表

| 项 | 结论 | 证据 | 需改什么 |
|---|---|---|---|
| 契约 · `goal/updated` 字段 | aligned | `src/mini_harness/goals.py:52-61`（id/revision/objective/phase/max_rounds/rounds_started/blocked_reason）；`tools/goal.py:107,163` 与 `commands.py:147,166,188` 用 `model_dump(exclude_none=True)`，非 blocked 时无 `blocked_reason` 键 | spec 写「仅 blocked 时存在」已对；壳要容忍字段缺失（`undefined`）而不是 `null` 判断 |
| 契约 · `todo/updated` 形状 | aligned | `loop/turn_loop.py:316-334`：`{items:[{id,text,status}]}`，缺省 `pending` 已规范化；`events/projection.py:39-45` 整表替换、`turn/start` 清空 | tasks 1.1 的「整表替换 / 轮清空」可直接由 durable 事件实现 |
| 契约 · `present/artifact` | aligned | `loop/turn_loop.py:305-313`：`{path,title}`，仅 `present` 成功时落；`tools/assistant.py:69-79` 保证 path 在工作区内且相对 | PRD F10 依赖行写 `present_path/present_title` 是工具 meta 名，不是事件字段；proposal 的写法正确 |
| 契约 · `error/fence` 字段 | aligned | `loop/turn_loop.py:507-520`：`{step_id,tool_call_id,code,path,raw_path,detail}`；配对 `tool/result` 先落、fence 后落（`turn_loop.py:458-462`） | 字段形状无需改 |
| 契约 · `error/fence` 的码表 | **不符** | `tools/fences.py:22-28` 只有 `OUTSIDE_WORKSPACE / SANDBOX_DENIES_WRITE / SANDBOX_UNAVAILABLE / APPROVAL_DENIED / APPROVAL_UNAVAILABLE`；`WRITE_WITHOUT_READ`（`file_tools.py:145`）与 `STALE_EDIT`（`file_tools.py:170`）是 `tool/result.outcome`，`dispatch.py:222-223` 不写 fence；`PATH_OUTSIDE_WORKSPACE` 不存在 | 见 **B1**：重写围栏码表与两个 Scenario |
| 契约 · 围栏触发面 | **不符** | `tools/fences.py:360-361` 对 `mutates=False` 直接 `ALLOWED`；`read` 不判工作区边界，`read` 越界不会落 `error/fence` | 见 **B1**：越界用例必须用 `write`，不能用 `read` |
| 契约 · `turn/start` 是否带轮次 | aligned（proposal 已纠 PRD） | `loop/turn_loop.py:1206`：`{"turn_id": turn_id}` 仅此；`user/message.source.round` 在 `turn_loop.py:1200-1205` | proposal「待确认 3」与 design 3.2 正确；PRD 附录 A「`turn/start` 轮分隔 n=rounds_started」是 PRD 侧待改 |
| 契约 · 轮号来源与 cap | aligned | `goals.py:148-155`（`advance_round` 不递增 revision）；`goals.py:163-172`（exhaust 写 `round-limit`）；`turn_loop.py:1200-1205`（source 带 revision/round） | 保持；N9 补「mid-run edit max_rounds 会让历史 cap 变号」的声明 |
| 契约 · `session/projection(todos)` | **不符**（作为主源） | `cli/host.py:310-313`：帧无 `id`、无 `seq`；`shell/src/core/events.ts:76-87` 归为 ephemeral；`shell/src/core/reduce.ts:14-15` 直接丢弃；`host.py:884-887,937-939` 只在 `todo/updated` 或非空 `turn/start` 时发 | 见 **B3**：durable 事件为唯一源 |
| 契约 · `session/projection` 到达顺序 | **不符** | design 3.1「到达顺序不保证」与 `host.py:880-897` 实际「durable 帧后紧跟 projection 帧」相反；且空表 `turn/start` 不发投影帧 | 见 **B3/N11**：删掉 seq/顺序假设 |
| 契约 · `GET /projections/todos` | **不符**（可达性） | `cli/host.py:725-729` 只查活句柄 `state.sessions`；已结束会话走 `history/events`（`host.py:782-789`）→ 404 `SESSION_NOT_FOUND` | 见 **B4**：删兜底或限定活会话 |
| 契约 · artifacts 端点 | aligned | `cli/host.py:389-394` 路由；`host.py:514-564` 400/403/404/415 与 GET/HEAD；`host.py:182-190` MIME 白名单（图片真 MIME、其余 text/plain、未知 415）；控制面 `cli/web.py:320-341` 原样透传 `/api/*` | 只需修文案歧义（N5）与逐段编码（N2） |
| 契约 · 工作区根 | aligned（未被使用） | `loop/turn_loop.py:1093-1095`：`session/start.workspace` 是绝对路径 | diff 的「工作区外不显示内容」应从这里取根（N16），design 未写 |
| 可达 · Todo 四个 Scenario | 部分不符 | 空表/计数/整表替换可由 `todo/updated` 触发；「刷新后不发起多余投影请求」依赖 REST 兜底（B4） | 见 **B4** |
| 可达 · Goal 轮分隔/进度/用尽/清除 | aligned | 7 轮 goal 会话由 `turn_loop.py:1196-1213` 落 durable；`goal/updated` 同 revision 递增 `rounds_started`（`goals.py:148-155`）；clear 由 `commands.py:147` / `cli/main.py:1330` 写 `{goal:null}` | 保持；补 B5（正文） |
| 可达 · Goal「停滞」 | **不符** | `turn_loop.py:1833-1839`：`stalled` 只清 `armed`/`idle_rounds`，**不写事件、不改相位**；`blocked_reason.code` 只有 `round-limit`（`goals.py:163-172`）与 `model-reported`（`goals.py:260-264`） | 见 **B2**：删停滞分支 |
| 可达 · 围栏两个 Scenario | **不符** | 写前必读不落 fence（B1）；`read` 越界不判边界（B1） | 见 **B1** |
| 可达 · 工件/内链/`@`/右栏 | aligned | present 可读（`host.py:529-564`）；`list_sessions` 含 ended 的索引工作区（`host.py:517-527`）→ 回放里工件可读；`@` 无端点依赖 | 保持；持久化见 **B8** |
| 互斥 · 单一真源 | **不符** | `openspec/specs/web-shell/spec.md:218-221`：所有可见内容只由 durable 事件经纯函数 reducer 派生；S2 把 ephemeral 投影帧当主源 | 见 **B3** |
| 互斥 · 只读回放 | **不符** | 主规格 `spec.md:159-171` 用 `/history/events?from=0`；该端点只发 durable 记录（`host.py:808-814`），不补投影帧；REST 兜底在 ended 会话 404 | 见 **B4** |
| 互斥 · 已结束会话的工件 | aligned | `host.py:517-527` 从索引取 workspace，回放会话也能 GET artifacts | 作为 B4 的对照写明：读文件可用、读投影不可用 |
| 互斥 · 存储边界 | **不符** | `scripts/shell-gates.sh:41-42` 禁止 `stores` 使用 `localStorage`；S2 tasks 5.4 明写 store 内持久化；主规格 `spec.md:189-191` 同禁 | 见 **B8** |
| 互斥 · 工具卡摘要 | 潜在不符 | 主规格 `spec.md:344` 固定 write/edit =「已编辑 N 个文件」；现有 `shell/src/core/tools.ts:72-79` 的 edit `+n −n` 取自 `new_string/old_string` 行数，write 为 `null`；`shell/tests/core/tools.test.ts:31` 钉了 `+3 −2` | 见 **N1**：S2 须显式替换该假统计并改旧测试 |
| 互斥 · 工具详情入口 | 潜在不符 | 主规格 `spec.md:346`：右栏只由独立按钮打开，摘要/chevron 只做行内展开；S2 新增四类入口，未声明这条不变量 | 见 **N14** |
| 值 · Todo 计数 | aligned | 契约 `verification-contract.md:11` 钉 `1 完成 · 2 进行中`，零段省略 | 保持 |
| 值 · 轮号 | aligned | 契约 `:18` 钉 `[轮 1/8]`…`[轮 7/8]` | 保持 |
| 值 · `+n −n` | 部分不符 | 契约 `:27` 钉 `+3 −1`，但 edit 的多处替换前提与工具语义冲突（**B6**）；read 基线窗口未定义（**B7**） | 见 B6/B7 |
| 值 · 终态文案 | **不符** | 契约 `:19`「四类相位各自的横幅文本逐字相等」；「停滞」不可达（B2），文案与 CLI `cli/main.py:1207-1220` 也不一致 | 见 **B2** |
| 值 · 状态码文案 | 部分不符 | 契约 `:48` 只说「四种状态各自文案」，未给逐字值；spec `:98` 同时写「未知类型按源码呈现」与「415 失败说明」 | 见 **B9/N5** |
| 值 · 围栏共存 | 部分不符 | 契约 `:37`「全局横幅数量 0」不是选择器；现有实现只有 `data-testid="error-row"`（`SessionCanvas.tsx:121-132`） | 见 **N6** |
| 任务 · design 机制覆盖 | 部分不符 | design §2 的 `core/*`、五个组件、右栏四页签都有对应 task；design §6 的「diff >2000 行截断」「object URL 复用」「localStorage schema 版本」在 tasks 无切片；「查看变更」入口无 task | 见 **N3/N4/N13** |
| 任务 · 只实现不测试 | aligned | 每个 `[判据]` 后接 `[实现]`（tasks 1.1–6.6）；6.1/6.2、6.3/6.4 成对 | 保持 |
| DSH · TodoDock | unverified | proposal 自称一手是「PRD 附录 D 的 ui-conversation README 摘要」，仓库内无该 README 文本；`docs/dsh-reference/*` grep `TodoDock` 为 0 | 标 `unverified`，不得写 `aligned`（见「DSH 十项」） |
| DSH · Goal 相位 | simplified（DSH 锚 unverified） | mini 侧已核实：`armed/stalled` 不落日志（`goals.py:104-111`、`turn_loop.py:1833-1839`）；DSH 锚只在 `docs/reference/goal-rounds.md` 的二手引用 | 保留 simplified，DSH 列标 unverified |
| DSH · diff 三层 | unverified | 只有 PRD §4.4 / 附录 D 的转述，无一手赋值点 | 同上 |
| DSH · 围栏教学卡 | unverified | PRD F9 说「源自 DSH 教学元素」，无一手锚；且 mini 码表与 spec 不符（B1） | 先改 B1，再标 unverified |
| DSH · 工件预览 | simplified | PRD F10 + OQ4 落地；HTML/SVG 降级源码、无富预览，mini 自定 | 保留 simplified，注明 DSH Preview 多格式 tab 无一手可核 |
| DSH · `@` 提示 | unverified | PRD §3.4 / OQ5 是产品决策，非 DSH 机制 | 标 unverified |
| DSH · 右栏页签 | unverified | PRD §4.4 是对 TRAE 的对照，不是 DSH 一手 | 标 unverified |

## 六项检查逐项结论

### 1) 契约：事件/字段/端点与源码

**GAPS（2 条 blocking：B1、B2；1 条 P1：B4）**。已核对的形状全部正确：`goal/updated`（`goals.py:52-61`）、`todo/updated`（`turn_loop.py:316-334`）、`present/artifact`（`turn_loop.py:305-313`）、`error/fence` 字段（`turn_loop.py:507-520`）、artifacts 路由与状态码（`host.py:389-394,514-564`）、`turn/start` 不带轮次（`turn_loop.py:1206`）。对不上的是**语义/码表**：

- 围栏码表整表错位（B1）。
- 停滞不是 durable 状态（B2）。
- 投影帧无 `seq` 且被 reducer 丢弃（B3）。
- REST 投影只对活句柄（B4）。
- read 结果带行号/窗口/截断，不是全文（B7）。
- edit 的 `replace_all` 语义被写反（B6）。
- 未知扩展名 415 与「按源码呈现」矛盾（B9）。

### 2) 可达：每个 Requirement/Scenario 能否由现有事件或端点触发

除下列外均可达：`goal/updated`/`user/message`/`todo/updated`/`present/artifact`/`error/fence`/artifacts 端点都在。**不可达**：

- 「停滞」横幅（B2）。
- 写前必读围栏（B1）。
- `read` 越界围栏（B1）。
- ended 会话的 `GET /projections/todos`（B4）。
- `session/projection` 按 `seq` 排序（B3，帧里没有 seq）。

**隐藏的 `src/` 依赖**：修掉 B1/B2 后为零。另有一处「不缺数据但需解析」：diff 的「工作区外」判定需要 `session/start.workspace`（`turn_loop.py:1095`），design 未写（N16），但不需要改 `src/`。

### 3) 互斥：与 `openspec/specs/web-shell/spec.md` 的冲突

- **单一真源**（`spec.md:218-221`）与「projection 帧为主源」冲突（B3）。
- **只读回放**（`spec.md:159-171`）与 REST 兜底冲突（B4）；回放只发 durable（`host.py:808-814`）。
- **存储边界**（`spec.md:189-191` + `shell-gates.sh:41-42`）与 store 内 localStorage 冲突（B8）。
- **工具卡摘要**（`spec.md:344`）与 tools.ts 现有假统计、以及 S2 的真实 diff 需要一次显式替换（N1）。
- **工具详情入口**（`spec.md:346`）要求摘要/chevron 不开右栏；S2 的新入口需声明不变（N14）。
- 未冲突：只读回放、流式、审批接管、工具卡四态、分页、安全渲染的其余条款均与 S2 相容；S2 的 `error/fence` 特判不会打断既有 `error/model` 断言（`transcript.test.ts:100-107`）。

### 4) 值：判据是否钉住值

钉得好：计数文案（`verification-contract.md:11`）、轮号 `1/8…7/8`（`:18`）、`+3 −1`（`:27`）、图片 `src` 以 `blob:` 开头（`:47`）、`rel` 含 `noopener`/`noreferrer`（`:57`）。**不钉或钉错**：

- 终态四类文案（`:19`）里有一类不可达、且与 CLI 文案不一致（B2）。
- 4xx 文案（`:48`）没有逐字值，且与 spec 的「端点说明 vs 固定文案」二义（N5）。
- 「全局横幅数量 0」（`:37`）不是可查询的选择器（N6）。
- 截断（`:31`）与 object URL 复用（design §6）没有任务承载（N3）。
- cap 取最新 `max_rounds` 会让历史分隔线随 edit 变号（N9）。

### 5) 可达性与测试：tasks ↔ design

design 的 5 个 core 模块、5 个组件、runtime 读取、右栏四页签、状态映射都有成对切片；「先红后绿」顺序正确。缺口：

- design §6 的「>2000 行截断」「object URL 复用」「schema 版本」没有 task（N3/N4）。
- 「查看变更」入口（PRD §4.4）没有 task；3.3 只做面板与选中态（N13）。
- 3.3 的「无工作区外绝对内容（RTL）」不可执行（N16）。
- 6.3 的「快照稳定」不是可证伪判据（N17）。
- 既有 `tools.test.ts:31` 与 `transcript.test` 的 `turn` 行形状会被 S2 改动，tasks 未列回归更新（N1）。

### 6) DSH 对齐

仓库内**没有** `ui-conversation` / `ui-tool` / `ui-workspace` 的 README 或源码；`docs/dsh-reference/` 是运行时架构与逆向报告，grep `TodoDock`/`右栏`/`待办` 无 UI 细节。因此 proposal/design 里以「PRD 附录 D 摘要」为锚的七项 UI 对齐**不可核对**，只能标 `unverified`；`docs/reference/goal-rounds.md` 与 `plan-and-todo.md` 是 mini 实现笔记（二手引用 DSH 行号），可支撑「armed/stalled 不落日志」的 simplified，但不构成 DSH 一手证据。**不要把 `unverified` 写成 `aligned`**。

**DSH 十项**：

| # | 项 | 结论 | 依据 / 无对照 |
|---|---|---|---|
| 1 | 形状 | aligned（mini 协议）+ unverified（DSH UI） | 事件/字段逐条对 `src/`；DSH UI 无一手 |
| 2 | 机制 | unverified | TodoDock 位置、右栏三层只在 PRD 转述里 |
| 3 | 语义 | simplified | armed/stalled 不落日志，壳只显示 durable phase（`goals.py:104-111`）；DSH 锚 unverified |
| 4 | 不变量 | aligned | 只读投影，不改 A/B/E/F；围栏卡不吞工具卡（`turn_loop.py:507-520`） |
| 5 | 面 | aligned（修 B3/B4 后） | 日志/模型/宿主/壳四面同源；当前投影帧与 REST 破坏这一点 |
| 6 | 失败 | simplified | 无基线、415、404 都有局部降级；DSH 无对照 |
| 7 | 组合 | deferred | 右栏页签与 core 模块均为内置，无插件/多作用域；DSH 包组合无对照 |
| 8 | 资源 | simplified | diff 2000 行截断是壳自定，design §6 有、tasks 无 |
| 9 | 信任 | aligned | artifacts 必带 Bearer、路径必须在工作区（`host.py:535-552`）；diff 不得外泄工作区外内容（N16） |
| 10 | 回放 | simplified | 播放器只靠 durable；但分页会丢旧 read 基线（`shell/src/core/paging.ts:23-58`），刷新后 diff 退化为「无基线」——需声明 |

## 必须修（blocking）清单

### P0

**B1 · 围栏码表与触发点整体不符**

- 位置：`specs/web-shell/spec.md:84-94`、`design.md:50-55`、`tasks.md:25-26`、`verification-contract.md:35-39`。
- 事实：`error/fence.code` 只有 `OUTSIDE_WORKSPACE / SANDBOX_DENIES_WRITE / SANDBOX_UNAVAILABLE / APPROVAL_DENIED / APPROVAL_UNAVAILABLE`（`tools/fences.py:22-28`）；`WRITE_WITHOUT_READ`/`STALE_EDIT` 是 `tool/result.outcome`（`file_tools.py:145,160,170`），不落 fence；`read` 不判边界（`fences.py:360-361`）。
- 改法（二选一，建议 A）：
  - **A（壳侧兼容，零 src）**：教学卡来源 = `error/fence` **或** `tool/result.outcome ∈ {WRITE_WITHOUT_READ, STALE_EDIT}`。码→文案逐条钉：`OUTSIDE_WORKSPACE`→「只能读写会话工作区内的路径」；`SANDBOX_DENIES_WRITE`→「当前只读档位不允许写」；`SANDBOX_UNAVAILABLE`→「没有可用的受限执行器」；`APPROVAL_DENIED`→「人拒绝了这次操作」；`APPROVAL_UNAVAILABLE`→「问不到人，按拒绝处理」；`WRITE_WITHOUT_READ`→「先 read 再 write/edit」；`STALE_EDIT`→「文件已变，先重新 read」。
  - **B（不扩来源）**：删掉「写前必读」教学卡与 Scenario，只保留真实 fence 码。
- Scenario 改：写前必读用 `write` 返回 `WRITE_WITHOUT_READ`（无 `error/fence`）；越界用 `write` + `sandbox=workspace-write` 落 `error/fence(OUTSIDE_WORKSPACE, raw_path=...)`。`read` 不作为围栏触发工具。

**B2 · 「停滞」不可观测，终态文案与 CLI 不一致**

- 位置：`spec.md:32-34,49`、`design.md:31-36`、`tasks.md:14`、`verification-contract.md:19`。
- 事实：`turn_loop.py:1833-1839` 的 `stalled` 只清 `armed/idle_rounds`，不写事件；`blocked_reason` 只有 `round-limit`（`goals.py:163-172`）与 `model-reported`（`goals.py:260-264`）；CLI 文案是 `[轮] 本轮没有工具调用：已停止自动推进…`（`cli/main.py:1207-1212`），不是「停滞（连续 2 轮零工具调用）」，且阈值可配（`goals.py:22-25`）。
- 改法：终态映射改为四类 durable 态——`paused`→「目标已暂停」；`blocked{round-limit}`→「已用尽」+ `rounds_started/max_rounds`；`blocked{model-reported}`→显示 `blocked_reason.message`（标题「目标已阻塞」）；`complete`→「目标已完成」。删除「停滞」横幅与 Scenario；删除「与 CLI stderr 完全一致」的承诺（或改成引用 `cli/main.py:1207-1220` 的原文）。`tasks 2.1/2.3` 同步。

**B3 · Todo 以 ephemeral 投影帧为主源，违反主规格且不可排序**

- 位置：`spec.md:6`、`design.md:20-24,86`、`tasks.md:7-8`、`proposal.md:11`。
- 事实：`session/projection` 帧无 `id`/`seq`（`host.py:310-313`），`core/events.ts:76-87` 判为 ephemeral，`core/reduce.ts:14-15` 丢弃；主规格 `spec.md:218-221` 要求只从 durable 事件派生。
- 改法：todos 唯一源 = durable `todo/updated`（整表替换）+ `turn/start`（清空），`session/projection` 可忽略（或在 core 里当只读提示但**不得**与 durable 竞争）。删掉「按 seq 取新」「到达顺序不保证」「以 projection 为主」三句。`tasks 1.1/1.2` 改为 reducer 派生；`verification-contract.md:9` 的「同 seq 乱序取大」删除。

**B4 · REST 投影兜底在只读回放必 404，且冗余**

- 位置：`spec.md:6,25-28`、`design.md:22-23`、`tasks.md:7`、`verification-contract.md:10`。
- 事实：`host.py:725-729` 只查活句柄；ended 走 `/history/events`（`host.py:782-789`）→ 404；活会话无游标 `/events` 从 seq 0 全量回放（`host.py:821-897`），todos 事件本来就会到。
- 改法：**删除 REST 兜底**。若坚持首屏加速，限定「仅活会话、且本地还没有任何 todo 事件、失败静默」，不写 MUST，并把「刷新后不发起多余投影请求」改为「回放/刷新零投影请求」。`tasks 1.1` 删对应切片。

### P1

**B5 · goal 轮的 `<goal_round>` 正文会被当普通用户气泡**

- 位置：`spec.md:32`、`design.md:87`、`tasks.md:16-17`。
- 事实：goal source 是对象（`turn_loop.py:1200-1205`），`shell/src/core/transcript.ts:190-200` 只过滤字符串 source；正文是 `render_goal_round` 的 `<goal_round>…` 块（`goals.py:130-145`）。
- 改法：spec 增「`source.kind=="goal"` 的消息 MUST NOT 出用户气泡，只出 `[轮 n/cap]` 分隔（可附 objective）」；`tasks 2.3` 增断言「画布无 `<goal_round>` 文本、无该轮用户气泡」。

**B6 · edit 的 `replace_all` 语义写反**

- 位置：`design.md:41`「多次出现按工具语义替换全部」；`verification-contract.md:28`「两处 foo 都变 bar」；`tasks.md:21`。
- 事实：`replace_all` 默认 `False`（`file_tools.py:44`）；多处出现且未开 → `EDIT_TARGET_AMBIGUOUS`（`file_tools.py:180-184`），不写文件。
- 改法：断言分两条——`arguments.replace_all===true` 时两处都变 `bar`；`false` 且两处时工具失败（`EDIT_TARGET_AMBIGUOUS`），不产生 diff。design 改为「按 `arguments.replace_all` 决定替换全部或要求唯一匹配」。

**B7 · read 基线是「窗口」不是全文**

- 位置：`design.md:40-44`、`tasks.md:21`。
- 事实：`read` 返回带 `N: ` 前缀的窗口（`file_tools.py:83-116`），可 `offset>1`、2000 行/单行 2000 字符/51200 字节截断并追加 `(Output capped…)` footer（`:108-115`）。
- 改法：仅当 `tool/call.arguments.offset` 缺省或为 1 **且**结果不含 capped footer（也不发生单行截断）时才作 before 基线；否则一律「没有读取基线，无法比较」。`tasks 3.1` 加两个红证：`offset=2`、超 2000 行 footer。路径键至少归一 `./`（工具侧是 realpath + casefold，`fences.py:140-155`，壳只做词法归一，需在 spec 写明差异）。

**B8 · 右栏持久化落 store，直接撞门禁**

- 位置：`design.md:81`、`tasks.md:42`。
- 事实：`scripts/shell-gates.sh:41-42` 禁 `stores` 用 `localStorage`；主规格 `spec.md:189-191` 同禁。
- 改法：新增 `shell/src/runtime/prefs.ts` 承担 localStorage（仿 `runtime/http.ts:34-42`），store 只保存内存状态并调 runtime；键用 `shell:rightRail:<session_id>:<schema>`。`tasks 5.4` 改为「store 状态 + runtime 持久化」两处。

**B9 · 「未知类型按源码呈现」与 415 自相矛盾**

- 位置：`spec.md:98`、`proposal.md:15`。
- 事实：未知扩展名 `artifact_media_type` 返回 `None` → 415（`host.py:182-190,553-555`），响应没有内容。
- 改法：改为「Markdown/纯文本/HTML/SVG → `text/plain` 源码；未知扩展名 → 只显示 415 失败说明与「在终端打开」指引，不渲染源码」。proposal 同步。

## 建议修（non-blocking）

1. **N1** 工具行既有假统计：`core/tools.ts:72-79` 的 edit `+n −n` 由参数行数算出、write 为 null；`tools.test.ts:31` 钉了 `+3 −2`。tasks 3.3/3.4 明写「替换 describe() 的 stat」并更新旧测试。
2. **N2** URL 编码：design 3.5「`encodeURIComponent(path)`，保留 `/`」自相矛盾；改为逐段编码（split `/` 后 `encodeURIComponent`），测试补空格与中文。
3. **N3** design §6 的「diff >2000 行截断」没有 task/判据；补进 3.3 与契约。
4. **N4** object URL 复用（同一路径重复打开）无 task；右栏默认折叠未定（PRD §4.4 默认折叠，现 `RightRail.tsx:16` 默认展开）。
5. **N5** 4xx 文案二义：spec 说固定「路径越界/拒绝访问/文件不存在/不支持的类型，在终端打开」，Scenario 又说「端点返回的 415 说明」；二选一并逐字钉。
6. **N6** 「全局横幅数量 0」改成可查询断言：`[data-testid="error-row"][data-code="OUTSIDE_WORKSPACE"]` 计数 0 + `fence-card` 可见。
7. **N7** Goal 横幅位置/触发未定（画布轮末 vs 右栏常驻）；契约只钉文本。
8. **N8** Todo「不在轮结束自动展开」未进 task 1.3。
9. **N9** cap 取最新 `max_rounds`：中途 `/goal edit --max-rounds` 会让历史分隔线变号；在 spec 声明「以最新快照为准」，或按 `source.revision` 取当期快照。
10. **N10** 路径键归一（`a.md` vs `./a.md`）需写明，否则壳会误报「无基线」。
11. **N11** projection 帧只在 `todo/updated` 与非空 `turn/start` 时发（`host.py:884-887`）；design 的「投影帧 turn/start 清空」应改为「消费 durable `turn/start`」。
12. **N12** 「到达顺序不保证」与 host 实际顺序相反，删除。
13. **N13** 「查看变更」入口（PRD §4.4）没有 task；四类入口需一一映射到组件动作（3.3 只有面板）。
14. **N14** 在 S2 spec 声明「摘要/chevron 只做行内展开，右栏只由独立按钮/卡片动作打开」（主规格 `spec.md:346`）。
15. **N15** 只读回放里 artifacts 可用（`host.py:517-527`）但投影 REST 不可用；把这条降级路径写进 spec，避免实现者误判「回放里文件打不开」。
16. **N16** diff 的「工作区外不显示内容」需要 `session/start.workspace`（`turn_loop.py:1095`）做前缀判定；tasks 3.3 的「无工作区外绝对内容（RTL）」不是可执行判据，改为「给定 workspace=/ws，write 成功路径 `../x` 不渲染其内容，只显示路径」。

## 备注

- 本文件只做复核，未改 proposal / spec / design / tasks / verification-contract。
- `docs/dsh-reference/` 与仓库内均无 DSH UI 包一手文本；DSH UI 七项一律 `unverified`，不作为 `aligned` 证据。
- 复核引用均为当前工作树（`git status`：仅新增 `openspec/changes/shell-s2-workbench/`）。

## 处置记录（2026-12-10）

| 编号 | 处置 | 位置 |
|---|---|---|
| B1 | 教学卡改为 `error/fence` 五码 ∪ `WRITE_WITHOUT_READ`/`STALE_EDIT`；越界示例改用 `write` | spec 围栏 Requirement、design §3.4、tasks 3.5、contract |
| B2 | 删除「停滞」分支；终态改为 paused / round-limit / model-reported / complete | spec Goal、design §3.2、tasks 2.1、contract |
| B3 | Todo 唯一源改为 durable `todo/updated` + `turn/start`，不消费 projection 帧 | spec Todo、design §3.1/§4、tasks 1.1 |
| B4 | 删除 REST 投影兜底与「回放零投影请求」判据 | spec Todo、design §3.1、tasks 1.1、contract |
| B5 | goal 轮不渲染用户气泡、不显示 `<goal_round>` 原文 | spec Goal、design §3.2、tasks 2.3、contract |
| B6 | `replace_all` 语义分两条断言；`EDIT_TARGET_AMBIGUOUS` 不生成 diff | spec Diff、design §3.3、tasks 3.1、contract |
| B7 | 只有完整 read 作基线；`offset=2`/capped 不作基线；路径词法归一 | spec Diff、design §3.3、tasks 3.1、contract |
| B8 | 持久化移到 `runtime/prefs.ts`，store 不碰 localStorage | spec 右栏、design §2/§3.8、tasks 5.4 |
| B9 | 未知扩展名只显示 415，不渲染源码 | spec 工件、design §3.5、tasks 4.1、contract |
| N1–N16 | 按建议修入：假统计替换、逐段编码、截断/对象 URL/默认折叠/来源入口/选择器/文案逐字/路径前缀等 | proposal/spec/design/tasks/contract 对应节 |
