# shell-s6-session-mgmt：契约与 DSH 对齐复核

日期 2026-12-13；复核者（独立子代理，只读审查，未改任何源码与规格）

复核对象：`openspec/changes/shell-s6-session-mgmt/`（proposal / design / tasks / verification-contract / specs/web-shell）+ 工作区里的 `docs/prd-web-shell.md`（v0.15，未提交）。
仓库现状：分支 `change/shell-s6-session-mgmt`；`openspec validate shell-s6-session-mgmt --strict` 通过；PRD 的 B 账已改成 11 条（`docs/prd-web-shell.md:745`，与 proposal 的「10 → 11」一致）。

## 六项检查

### 1. 范围：通过

- 基线只取 §4.2（状态点语义与优先级，`docs/prd-web-shell.md:204`）、§4.3（会话头字段，`:212`）、§5 F2（`:456-468`）、§4.6.2（会话项菜单图标化，`:336`）；proposal 自己写明「PRD 没有编号 S6 的里程碑」（`proposal.md:3`）。
- 三件被排除的事都有显式决定：隐藏已结束 / 占位新会话行（`proposal.md:33`，对应 PRD `:206`）、子会话缩进挂父行（`proposal.md:33,46`，对应 PRD `:205`）、重命名 / 归档 / fork（`proposal.md:32`，对应 PRD OQ2 `:761`、OQ10 `:769`）。
- spec delta 没有偷带：Scenario 仍保留「已结束会话仍可见」（`specs/web-shell/spec.md:20-23`），`depth > 0` 过滤仍在分组函数内（`:5`），没有占位行、没有缩进、没有 rename 菜单项。
- 唯一「主动加法」是 `sandbox` / `approval` 原始值在头部中文标签化（`proposal.md:42`），已自评为「无对照」，不算范围外。
- 但 PRD §3.4 吸收表比 §4.2 多两级（「后代运行」「未读完成（绿）」，`docs/prd-web-shell.md:162`）与本 change 的四级优先级不一致，见 R10；PRD §10 R4 要求「会话头常驻红徽标」（`:755`）与本 design 的「红不进入状态点」（`design.md:80`）冲突，见 B3。

### 2. 不变量 A–F：通过（零协议、只读投影）

- A（日志唯一真源）：头部与状态点都只读 `projection.records` 与 `GET /api/sessions` 条目（`specs/web-shell/spec.md:114`），不发请求、不写日志；关闭仍走既有 `DELETE /api/sessions/{id}`（`:13`，主规格 `openspec/specs/web-shell/spec.md:35`）。
- B / C / D / E：本 change 不碰工具注册、回合主循环、窗口预算、围栏两轴与写前 CAS —— 没有一条 delta 触及这四面的数据或接口。
- F（全程可观测）：新增字段的 `title` 必须给原文/全值（`specs/web-shell/spec.md:116`），比现状更可追溯；剪贴板失败静默不产生任何日志，符合「只读动作不 invent 事件」。
- 无新工具、无新事件类型、无 `SessionEntry` 字段（`verification-contract.md:42`）、无新运行时依赖（`shell/package.json` 未动）。

### 3. 规格 ↔ 实现可行性：通过，但有四处需钉

可在现有事件与字段上实现，逐条核对：

- 「当前会话用 `derivePhase` 判待决」可行：`derivePhase` 已返回 `phase: "approval" | "question"` 与 `detail`（审批工具名 / 问题首行，`shell/src/core/phases.ts:194-206`）；`turn/end` 会清空未闭合集合（`:89-97`），所以「轮收尾后不再是待决」天然成立。
- 「非当前会话只按 status」可行：投影只属于当前会话（`shell/src/stores/app.ts:94`，`initialProjection` 在切会话时重置 `:419-441`），其它行没有记录来源。
- 「ended 优先」可行：`entry.status` 三值来自 `SessionEntry`（`shell/src/runtime/types.ts:22-34`）。
- 「工作区回退 payload → entry.workspace → 宿主默认目录」可行且有必要：`session/start.payload.workspace` 是 `resolve()` 后的绝对路径（`src/mini_harness/loop/turn_loop.py:1095`），而磁盘索引条目在缺该字段时会回落空串（`src/mini_harness/session/host.py:175`），所以「空串 = 缺失」这条必须实现。
- 「模型组合」的缺失路径是真实的：`model` / `base_url` 只在有 endpoint 时写进 payload（`turn_loop.py:1154-1158`），mock/无 endpoint 会话确实只有 `provider`，`—` 占位不可省。
- 「标题回退 entry.title → id8」可行（宿主 §5 F2 已保证 title 兜底 id8，`docs/prd-web-shell.md:459`），但缺「没有条目也没有 `session/start`」这一档的口径（R7）。
- 需钉的四处：`decidedApprovals` 是否参与（R1）、头部必须用 `projection.records` 而不是画布已按回放裁剪的 `shownRecords`（`shell/src/components/SessionCanvas.tsx:59-62`，R8）、无当前会话时的渲染（B2）、顶栏 `canvas-current` / `readonly-badge` 的落位（B1）。
- 键盘 focus 显示菜单这条 SHALL 可实现，但现有工作区组头只用了 `group-hover:flex`（`SessionSidebar.tsx:186`），`display:none` 的元素无法获得焦点，行容器需要 `focus-within` 变体（R12）。

### 4. 测试接缝：不通过（一处接缝错位 + 一处判据错）

- 接缝落点正确：core（`tests/core/session-view.test.ts`，node）、components（`tests/components/SessionHeader.test.tsx` / `SessionSidebar.test.tsx`，jsdom）、E2E（`shell/e2e/s6-session.spec.ts`）三层与 `shell/ARCHITECTURE.md:23` 的「core 纯单测 / 组件只断言可观察输出 / E2E 只依赖 data-testid 与用户可见行为」一致。
- 判据大多钉值：`tone=pending`、`label=等待审批`、`mock/mock`、`/tmp/ws`、`title` 含 `approval=ask`、剪贴板写**完整** id（`verification-contract.md:9-35`），且多数先列了坏法清单。
- 错位一：「布局稳定」写「三次渲染中 `offsetHeight` 相同」（`verification-contract.md:14`），但没指定接缝；jsdom 不计算布局，`offsetHeight` 恒为 0，落组件测试就是自证绿。L-183（`docs/lessons.md:47-58`）明确要求几何/布局判据走 E2E，而 tasks 4.x 没有这一项 → B6。
- 错位二：「零协议」判据要求「打开/切换会话时除既有列表与 `/events` 外无新增请求」（`verification-contract.md:41`，`tasks.md:29`），但切会话本身还会发 `GET .../events?snapshot=1`（`app.ts:213-219`）与 `GET .../commands`（`app.ts:442-445`），照字面断言必红 → B4。
- 判据偏弱处：状态点颜色没有任何断言（pending 画成灰点可存活，R5）；菜单 `aria-label` 只要求非空（`verification-contract.md:31`），弱于规格的「<标题>」会话菜单（`specs/web-shell/spec.md:13`，R6）；标题的「会话」兜底无判据（R7）；复制成功后「菜单关闭」与剪贴板拒绝静默无判据（R13）。
- 变异清单（`tasks.md:44`）覆盖了待决优先、ended 优先、非当前伪造、回退顺序、全局默认补值、ended 行关闭、复制截断 —— 这七条都能被现有判据杀；缺「pending 不换色」与「头部跟随回放游标」两条。

### 5. 协议与依赖：通过

- 无新增网络请求或路由：头部/状态点只读 store，delta 写明 MUST NOT 因渲染会话头发请求（`specs/web-shell/spec.md:114`）。
- `SessionEntry` 不加字段（`shell/src/runtime/types.ts:24-34` 保持不变，判据见 `verification-contract.md:42`）。
- 无 Python 依赖、无 npm 依赖变化（`shell/package.json` 未改）。
- **澄清一处题干**：本 change 必然有 `shell/src` 的 diff（新增 `core/session-view.ts` 与 `components/SessionHeader.tsx`，改 `SessionSidebar.tsx` / `SessionCanvas.tsx`）。可核的「零 diff」指 **Python `src/` 与 `shell/src/runtime/types.ts`**，tasks 5.3 与 verification-contract 已按后者写（`tasks.md:38`、`verification-contract.md:42`），口径正确。

### 6. 一致性：不通过（三处互相矛盾）

一致的部分：`data-tone` 取值 `pending|running|idle|ended` 在 design（`:10`、`:81`）与 contract（`:12`）一致；四个 test id（`session-menu-<id>` / `-panel-` / `-copy-` / `-close-`、`session-status-label-<id>`、`delete-confirm-<id>`）在 design、tasks、contract 三处一致；文案「等待审批 / 等待回答 / 运行中 / 空闲 / 已结束」在 proposal（`:21`）、design（`:14`）、spec（`:71`）、contract（`:9-11`）一致；回退顺序（payload → entry → 宿主默认目录）在 proposal（`:22`）、design（`:61`）、spec（`:116`）、contract（`:21`）一致。

矛盾的部分：

1. 行 `title` 格式：proposal 定「状态文案 · 标题」（`proposal.md:25`），而现有单测精确断言 `title === "多轮任务"`（`shell/tests/components/SessionSidebar.test.tsx:94-97`），tasks 3.x 没写这条迁移（R2）。
2. 标题兜底：design 有第三档「会话」（`design.md:39`、`:59`），spec 只写到 id8（`specs/web-shell/spec.md:116`），contract 无对应判据（R7）。
3. 主规格自相矛盾：本 change 给会话行加图标菜单，但主规格「图标按钮与可访问名」把图标化范围写成了穷举 SHALL 列表（`openspec/specs/web-shell/spec.md:1277`），列表里没有「会话项菜单」（PRD §4.6.2 `docs/prd-web-shell.md:336` 有），同一 change 没 MODIFIED 它（B5）。
4. `tasks.md:32` 说 `s4-history.spec.ts` 用 `session-close-<id>` 关闭会话，实际那里用的是 API `close()`（`shell/e2e/s4-history.spec.ts:21`），只有 `sessions.spec.ts:264` 走 DOM（R3）。

## DSH 十项

只用给定的一手事实 1–3 加仓库内资料；「无对照」单独标。

| # | 项 | 结论 | 证据与差距 |
|---|---|---|---|
| 1 | 待决交互（琥珀）优先于 running（蓝） | **aligned** | 事实 1「琥珀警示点优先于 running 指示」；delta 写成 `ended > approval > question > running > idle`（`specs/web-shell/spec.md:5`），比 DSH 多一条 `ended` 优先，属 mini 自有的「结束后不再有待决」语义（`design.md:51`），不冲突。 |
| 2 | 普通行 hover 重复完整本地化状态 | **simplified** | 事实 1 是 hover **卡**；mini 用行 `title` 原生 tooltip（`proposal.md:25`），没有卡片内容、没有延迟控制。语义对齐、机制简化，代价应在 proposal 写明「hover 卡（含复制完整路径/标题）deferred」，现在只有 `proposal.md:41` 的 deferred 一行，把它记成 `aligned` 属越级（R9）。 |
| 3 | 读屏视觉隐藏标签 | **aligned** | 事实 1「普通行与搜索结果行都带视觉隐藏标签」；delta 要求状态文案进读屏可访问名（`specs/web-shell/spec.md:5`），contract 钉 `sr-only` 文本等于状态文案（`verification-contract.md:13`）。 |
| 4 | 会话行菜单 | **simplified（证据不足一处）** | 事实 1 只说「Session 行有 Rename / Archive / Fork」，没有说触发入口是图标；proposal 的「菜单走图标入口」把推断写成一手结论（`proposal.md:39`，R9）。「菜单项是行级动作」与「纯占位行无行菜单」两条对齐（delta 只对真实会话行渲染菜单）。 |
| 5 | 会话头 + 视图 tab 是常驻 chrome，只显示当前会话 | **aligned** | 事实 2「session header shows only the current session title and view tabs」；design 把头部放在 tablist 之前、切会话只换内容（`design.md:73`、`:82`），delta 要求不重建画布与 composer 的 DOM 身份（`specs/web-shell/spec.md:116`）。 |
| 6 | 待决分类来自 runtime 的 `pendingInteraction` | **simplified** | mini 只对当前会话由投影推导，其它行不伪造（`specs/web-shell/spec.md:5`、`proposal.md:31`）；宿主字段记 B 账 11 条（`docs/prd-web-shell.md:745`）。代价（多会话并跑时别处待决不可见）写在 `design.md:101`，成立。但 proposal 的「含从未实例化的会话」（`proposal.md:40`）在给定事实里没有出处（R9）。 |
| 7 | 会话事实在可折叠 Session panel（Environment 区 + working folder 行，section 顺序持久化） | **simplified** | 事实 3；mini 把头内平铺（`design.md:73-81`）。代价写了「信息密度更高、窄屏换行」（`design.md:102`），但没写「不引入 section 排序与 localStorage 持久化」这一条代价（事实 3 的机制被整体放弃），建议补一句（R9）。 |
| 8 | idle 行留空状态槽 | **simplified** | 事实 1「idle 行留空状态槽」；PRD 要灰点（`docs/prd-web-shell.md:204`），design 记代价「空槽更安静但丢存在感」（`design.md:103`）。mini 用「槽位常驻 + 灰点」保住了 DSH 空槽的真正动机（行不抖），判据见 `verification-contract.md:14`（接缝问题见 B6）。 |
| 9 | 行菜单 Rename / Archive / Fork | **simplified** | mini 无 rename/archive/fork 协议（PRD OQ2/OQ10），降为「复制会话 ID / 关闭会话」（`proposal.md:40`）。代价反应写清：DSH 的 Archive 是**非破坏收纳、行从所有工作区消失**，mini 的「关闭会话」写 `session/end`、**行保留为 ended**（`specs/web-shell/spec.md:13`）——两者语义不同，不该被读成「同一动作的简化」（R11）。 |
| 10 | deferred 三项：`/sessions` 增 `pendingInteraction`、重命名 pin / 归档 / fork、hover 卡复制 | **deferred** | 与 PRD B 账、OQ2、OQ10 一致（`docs/prd-web-shell.md:745,761,769`）。但给定事实 1 的最后一条（`origin: 'subagent'` 行隐藏、父行在子会话运行时继承蓝点）在 proposal 的 DSH 清单里没有任何处置；mini 只做了前半（`depth > 0` 不进左栏，`specs/web-shell/spec.md:5`），后半（父行继承蓝点）属 PRD §3.4 `:162` 的「后代运行」一级，本轮未覆盖也未记 deferred（R10）。 |
| — | 无对照（主动加法）：`sandbox` / `approval` 原始值在头部 | **simplified / added** | 事实 2 说审批与问题由 composer 接管、不留在消息流（不冲突）；事实 3 把事实放 Session panel。mini 把两轴原文搬进头部（`proposal.md:42`），属主动加法；PRD §10 R4 要求 `danger-full-access` 有红徽标（`docs/prd-web-shell.md:755`），design 却写「红不进入状态点」（`design.md:80`），见 B3。 |

## 发现

### 阻断

- **B1 会话头与既有画布顶栏的关系未定义**：design 只说「放在 `SessionCanvas` 的 tablist 之前」（`design.md:73`），但现有顶栏已经在同一位置渲染「会话 <title>」与「只读回放」（`shell/src/components/SessionCanvas.tsx:228-246`），于是会出现两个标题、两个 ended 指示。`canvas-current` 被 3 条 E2E 依赖（`v3-render.spec.ts:79`、`s4-history.spec.ts:47`、`v1-visual.spec.ts:52`），`readonly-badge` 被组件测试与 E2E 断言（`tests/components/SessionCanvas.test.tsx:55`、`s4-history.spec.ts:74,88`），而 tasks 完全没有迁移/退役项。**最小修法**：design 与 spec 明确「`canvas-current` 保留为 DOM 锚、新头部只增事实字段」或「退役它并在 tasks 里列出这 5 处迁移」，并在 spec 写清 ended 时状态徽标与「只读回放」角标共存的关系。
- **B2 无当前会话时的渲染未规定**：`currentSessionId` 可为 null（`app.ts:92`，删除当前会话后置空 `:546-563`），此时 `entry` 与 `records` 都没有，design 只覆盖了「`entry === null`（列表尚未刷新）」而没覆盖「没有会话」（`design.md:39`）；spec 也只写「常驻当前会话的会话头」（`specs/web-shell/spec.md:114`）。`sessions.spec.ts:273` 明确断言删除后出现 `canvas-empty`，无条件渲染会让空态多出一条「会话 / —」头部。**最小修法**：spec 增「`currentSessionId === null` 时 MUST NOT 渲染会话头」，tasks 2.x 补一条 null 断言（L-192 的退役/空态纪律）。
- **B3 `danger-full-access` 的红色标识缺失且与 PRD 冲突**：PRD §10 R4 写明「会话头常驻红徽标」（`docs/prd-web-shell.md:755`），design 写「红不进入状态点」（`design.md:80`），proposal 的「明确不做」也没记这一项（`proposal.md:29-36`）。会话头是本 change 新建的组件，安全档位没有视觉区分会被当成已实现。**最小修法**：要么在头部给 `danger-full-access` 一个红色徽标（`data-tone="danger"` 或等价），要么在 proposal 的「明确不做」写明由哪个 change 落并说明本轮理由（人裁）。
- **B4 「零协议」判据的请求白名单写错**：`verification-contract.md:41` 与 `tasks.md:29` 写「除既有列表与 `/events` 外无新增请求」，但切会话本身会发 `?snapshot=1`（`app.ts:213-219`）与 `/commands`（`app.ts:442-445`），ended 会话还会走 `/history/events`（`app.ts:196-204`）。照字面实现必红，实现者只能自己改判据。**最小修法**：白名单写成 `/api/sessions`、`/api/sessions/{id}/events`（含 `snapshot=1`）、`/api/sessions/{id}/commands`、`/api/sessions/{id}/history/events`、`/api/health`，判据改为「请求的 method+path 集合与本 change 前同一操作序列一致」。
- **B5 主规格的另一条 Requirement 未同步**：主规格「图标按钮与可访问名」把图标化范围写成穷举 SHALL（`openspec/specs/web-shell/spec.md:1277`），不含「会话项菜单」与「左栏折叠」，而 PRD §4.6.2 列了它们（`docs/prd-web-shell.md:336`）。本 change 只 MODIFIED「会话列表、新建与关闭」，归档后会留下两条互斥的 Requirement（正是 Active Lesson 2 的形状，`docs/lessons.md:14`）。**最小修法**：本 change 增一条 MODIFIED，把「会话项菜单」加进该 SHALL 列表（命中区按既有分级 24px 即可，`specs/web-shell/spec.md:1275`，不需要 32px）。
- **B6 「行高不变」判据的接缝错位**：`verification-contract.md:14` 用 `offsetHeight` 三次渲染相等，但没写在哪一层；jsdom 不计算布局，组件测试里三个 0 相等是自证绿（「断言里不得出现待判值自身」）。L-183 要求几何判据走 E2E（`docs/lessons.md:47-58`），tasks 4.x 无此场次。**最小修法**：把「状态槽位常驻、切换 tone 时行高与状态点横坐标不变」挪进 E2E（量 `boundingBox`），jsdom 只断言状态槽元素常驻存在。

### 建议

- **R1 `derivePhase` 是否带 `decidedApprovals`**：画布已传（`SessionCanvas.tsx:103`），侧栏/头部按 `derivePhase(projection.records)` 不传（`tasks.md:22`、`design.md:52`），于是「点了批准、durable `approval/response` 未到」的窗口里 composer 接管条消失而头部仍显示琥珀。spec 的字面是「未闭合」（`specs/web-shell/spec.md:5`），设计上也自洽，但同一时刻两个相位视图不一致。建议把 `decidedApprovals` 一并传入并在 design/spec 写明，或显式声明「徽标是 durable 事实、允许滞后一个往返」。
- **R2 现有单测会红**：`tests/components/SessionSidebar.test.tsx:94-97` 断言 `title === "多轮任务"`，与「状态文案 · 标题」冲突。tasks 3.1 应写明「同时把该断言改为 `toContain`」。
- **R3 `tasks.md:32` 描述失真**：`s4-history.spec.ts:21` 用的是 API `close()`，不点 DOM；4.4 只需迁移 `sessions.spec.ts:264`（并注意菜单触发器是 hover 才出现，需先 `row.hover()`，参照 `v4-workspaces.spec.ts:75`）。
- **R4 E2E 4.2 的时序不稳**：`status` 来自 `GET /sessions` 轮询，间隔 5000ms（`shell/src/runtime/controller.ts:339`），而 Playwright 默认 `expect` 超时 5s；「批准后转蓝」「`turn/end` 后转灰」都可能 flaky。建议判据写等待窗口（`expect.poll` 或显式 `timeout: 12_000`），并在 contract 注明「状态点颜色变化的判据依赖列表轮询」。
- **R5 状态颜色无判据**：只有 `data-tone`，没有任何 assertion 保证 `pending` 是琥珀、`running` 是天蓝（`design.md:81`）。变异「pending 仍画灰」可存活。建议补一条类名或计算色断言（jsdom 断言 class，E2E 断言 `getComputedStyle`）。
- **R6 菜单可访问名判据偏弱**：`verification-contract.md:31` 只要求 `aria-label` 非空，spec 要求「<标题>」会话菜单（`specs/web-shell/spec.md:13`）。建议断言 `aria-label` 含标题且以「会话菜单」结尾，并补一条「标题为空时用 id8」的坏法。
- **R7 标题第三档兜底缺规格**：`design.md:39` 的「会话」兜底不在 spec（`specs/web-shell/spec.md:116`）也不在 contract；建议要么删掉这一档（写 `—`），要么写进 spec 的「缺失渲染」表并补判据，避免实现与规格各说一套。
- **R8 头部读哪份 records 未点名**：`design.md:82` 写「头部只读 store（`sessions` / `projection`）」，但 `SessionCanvas` 同一作用域里还有按回放裁剪的 `shownRecords`（`SessionCanvas.tsx:59-62`）。建议 design 明确「必须用 `projection.records`，MUST NOT 用 `shownRecords`」，否则「回放不影响会话头」这条判据（`verification-contract.md:25`）容易在实现时写反。
- **R9 DSH 引用有三处越界**：①「菜单走图标入口」事实 1 未写；②「`pendingInteraction` 含从未实例化的会话」事实 1 未写；③ hover 卡 vs 原生 `title` 记成了 `aligned` 而不是 `simplified`（`proposal.md:39-40`）。另外事实 3 除了「不引入浮动面板」还放弃了 section 顺序持久化，这条代价没写（`design.md:102`）。建议按「一手事实 / 推断 / PRD 要求」三分改写这三处。
- **R10 「后代运行 / 未读完成」两级无处置**：事实 1 的「父行在子会话运行时继承蓝点」与 PRD §3.4 的「后代运行 > 未读完成（绿）」（`docs/prd-web-shell.md:162`）都不在本轮四级优先级里，也没写 deferred。建议在 proposal 的「明确不做 / deferred」显式列出，并指出 PRD §3.4 与 §4.2 的这句口径分叉由人裁。
- **R11 「关闭」与 Archive 的语义差**：DSH 的 Archive 是非破坏收纳（行消失、可恢复面另说）；mini 的关闭写 `session/end`、行仍可见为 ended（`specs/web-shell/spec.md:13`）。proposal 把两者写成同一格的简化（`proposal.md:40`），建议加一句「取消归档语义，避免被读成等价动作」。
- **R12 键盘可见的机制未写**：`display:none` 的元素不可聚焦，现有工作区组头只用了 `group-hover:flex`（`SessionSidebar.tsx:186`）；会话行需要 `group-focus-within` 才能满足「hover 或键盘 focus 时显示」（`specs/web-shell/spec.md:13`）。建议 design 写清，并在 E2E 里补一条 Tab 到菜单的用例（或显式声明该项由人跑 UAT）。
- **R13 复制的两条行为无判据**：spec 要求「成功后菜单关闭」「剪贴板拒绝时无错误弹窗」（`specs/web-shell/spec.md:93`），contract 的「复制」行只测写入值与零网络（`verification-contract.md:32`）。建议各补一条（组件测试里 mock 拒绝即可）。
- **R14 命名撞车**：`deriveSessionHeader(records, entry)` 的 `entry`（列表条目）与 `session/start.payload.entry`（入口，取值 `chat`/`run`/`host`）同名，同一函数体内两者都会出现（`design.md:33-36`）。建议参数改名 `session` 或 `item`，与 `core/workspaces.ts:163` 的 `SessionLike` 命名一致。
- **R15 简化是否需要 ADR**：`docs/prd-web-shell.md:755` 与 `design.md:80` 的红色语义、以及「头部铺事实 vs Session panel」都是难回退的界面取舍。按 AGENTS.md「简化处必须在 `docs/adr/` 写明代价」，请人裁是否需按 `ADR-FORMAT` 补一份；若判为「可逆、无上下文不困惑」，就在 design §7 保留代价说明并在 proposal 指向它。

## 判决

判决：BLOCK —— 六条阻断（B1 顶栏落位与 `canvas-current`/`readonly-badge` 迁移、B2 无当前会话的空态、B3 危险档位红标识与 PRD R4 冲突、B4 零协议判据的请求白名单、B5 主规格「图标按钮与可访问名」未同步、B6 行高判据错落在 jsdom）各自都是「照现状写会在 apply 时漂或写出一条自证绿的判据」；骨架形状（零协议、只读投影、core/组件/E2E 三缝）与 DSH 三条一手事实对得上，改完这六处即可进 apply。

## 第二轮复核

日期 2026-12-13；同一复核者（只读）。重读五个文件（proposal / design / specs/web-shell / tasks / verification-contract）与相关实现，不采信口头描述。`openspec validate shell-s6-session-mgmt --strict` 仍通过（两段 MODIFIED 并存被接受）。

### B1–B6 关闭状态

| 编号 | 状态 | 证据 | 余项 |
|---|---|---|---|
| B1 顶栏落位 | **已关闭** | `specs/web-shell/spec.md:119`（取代「会话 <title>」行、保留 `canvas-current` 与 `readonly-badge`）、`design.md:74`、`tasks.md:16` 三处一致；既有使用点都是存在性/文本断言：`v3-render.spec.ts:79,161`（只取 testid 与 `scrollTop`）、`v1-visual.spec.ts:52`、`s4-history.spec.ts:47,74`（`toBeVisible` 与「只读回放」文本），保留锚点即兼容；`tasks.md:32` 只迁 `sessions.spec.ts:264` 且要求先 `hover`（与 `v4-workspaces.spec.ts:75` 同法） | R16 |
| B2 空态 | **已关闭** | `specs/web-shell/spec.md:119` + Scenario `:148-151`、`tasks.md:15`；结构上成立：`shell/src/App.tsx:146-152` 只在 `currentSessionId !== null` 时渲染 `SessionCanvas`，头部无处渲染 | R17 |
| B3 危险档位红徽标 | **已关闭** | `proposal.md:24`、`design.md:78,81,82`（独立 `session-header-danger`，明确「不借用状态 `data-tone`」）、`specs:121,143-146`、`verification-contract.md:25`、`tasks.md:14` 齐；`design.md:81` 把红限定在安全徽标，不再与「红不进状态点」互斥 | R18 |
| B4 零协议判据 | **未关闭** | 方向对（`verification-contract.md:45` 改成「方法+路径集合 ⊆ 改动前」并列出白名单），但白名单有一条不存在：`POST /api/sessions/{id}/commands`。真实请求是 `GET /api/commands?session_id=<id>`（`shell/src/runtime/controller.ts:71-73`，base 为 `/api` 见 `src/runtime/http.ts:50`）。把白名单写死成常量后，切会话发出的合法 `GET /api/commands` 会落在集合外 → 复现原 B4「照字面必红」 | 见下 |
| B5 图标化范围 | **已关闭** | delta 新增第二个 MODIFIED「图标按钮与可访问名」（`specs:155-188`）：会话项菜单触发器写进 24px 档（`:157`）与图标化范围（`:159`），「会话菜单内的动作项」写进保留文字（`:159`），原 5 个 Scenario 全保留；与 `specs:13` 的「命中区 ≥ 24px」不再互斥 | — |
| B6 行高判据接缝 | **已关闭** | `verification-contract.md:15` 改成 E2E 量 `boundingBox().height` 与状态点 `x`，同一行注明「jsdom 只断言槽位存在」；`design.md:97`、`tasks.md:22,31` 一致（L-183） | R19 |

B4 还差一句：把白名单那条改成 `GET /api/commands?session_id=<id>`，并写明该集合是「改动前实测后写死的常量」，不是运行时跑两遍对比得出（否则判据无法在 CI 复现）。

### 抽查建议项

- **R1 部分关闭**：`proposal.md:25`、`design.md:52`、`specs:121`、`tasks.md:16,22` 都传 `decidedApprovals`，方向对；但 `specs:5` 的侧栏句仍只写「未闭合的 `approval/request`」，与 `verification-contract.md:27` 的「两侧 `data-tone` 相等」在「本地已裁决、durable 未到」的窗口里互斥。还差：`specs:5` 补「（与头部同一 `decidedApprovals` 乐观集合）」。另 `design.md:66` 的字段表仍写 `sessionBadge(entry.status, derivePhase(records))`，漏 `decidedApprovals` 且参数名仍是 `entry`。
- **R2 已关闭**：`tasks.md:22` 明写把既有 `title === "多轮任务"` 改 `toContain`，`verification-contract.md:13` 也改成 `toContain`（对应 `tests/components/SessionSidebar.test.tsx:94-97`）。
- **R5 部分关闭**：`verification-contract.md:14` 与 `tasks.md:22` 加了颜色类断言，但类名未钉（`design.md:82` 只说「琥珀/天蓝/中性」）。建议钉成 `bg-amber-400` / `bg-sky-400` / `bg-neutral-500`（沿用 `SessionSidebar.tsx:11-15` 已有的天蓝与中性），否则「含 amber 子串」这类写法既可能假红也可能假绿。
- **R7 部分关闭**：`specs:121` 与 `verification-contract.md:24` 三档齐（`title → id8 → 「会话」`），`tasks.md:15` 也对；但 `tasks.md:8`（core 的 1.2）仍只写 `entry.title → id8`，缺第三档。
- **R9 已关闭**：`proposal.md:42-43` 把「含从未实例化的会话」「菜单走图标入口」显式标成推断（「一手 README 未写」），hover 卡降为 `simplified`，section 顺序持久化写进 `design.md:103` 的代价。
- **R10 已关闭**：`proposal.md:32`（不做 + 两级各自的理由）与 `:43`（deferred 含「后代运行聚合（父行继承蓝点）与未读完成绿点」）。
- **R11 已关闭**：`proposal.md:44` 单列「语义差」，写明 Archive 是非破坏收纳、mini 的关闭写 `session/end` 且行保留。
- **R12 已关闭**：`proposal.md:26`、`design.md:87`（`group-hover` + `group-focus-within`，并写明「`display:none` 的元素不可聚焦」）、`specs:13`、`tasks.md:23`、`verification-contract.md:38`，并新增 Scenario「菜单可访问名与键盘可达」（`specs:85-88`）。
- **R13 已关闭**：`design.md:89`、`specs:13,98`、`verification-contract.md:35`、`tasks.md:23` 四处都写「成功或失败都关闭菜单、失败无错误 UI」。
- **R14 部分关闭**：`proposal.md:22` 与 `design.md:33-36` 已改成 `session` 并说明理由；`tasks.md:8` 仍写 `deriveSessionHeader(records, entry)`。
- **R15 已关闭（待人审确认）**：`proposal.md:37` 与 `design.md:105` 给出「可逆 / 无上下文不困惑 / 代价写在 §7」三条理由，红色徽标归 PRD §10 R4 而非新决策。

### 第二轮新发现

- **R16 `tasks.md:32` 的确认清单不全**：除 `sessions.spec.ts` 外，`v3-render.spec.ts:79,161` 与 `v1-visual.spec.ts:52` 也用 `canvas-current`。本轮保留锚点故无需改，但任务里应把它们列进「只做确认」，否则 apply 时容易漏看。
- **R17 会话头缺 `data-testid`**：`session-header` 只出现在 Scenario 文本（`specs:151`），design 与 contract 都没声明这个 id；要断言「不渲染会话头」得有它。建议在 design §4 与 contract 的「空态」行补 `data-testid="session-header"`。
- **R18 红徽标只有存在/文案判据**：`verification-contract.md:25` 断言 `session-header-danger` 存在且文案是「完全访问」、`workspace-write` 时不存在，但没有一条断言它是红（与 R5 同类）。建议与状态点颜色一起钉类名。
- **R19 态数不一致**：`verification-contract.md:15` 要 idle → pending → running 三态，`tasks.md:31` 只写「idle → pending」两态。建议 tasks 补第三态，或 contract 降到两态并说明理由（第三态还要等 `turn/end` 之外的 running 窗口，构造成本更高）。
- **R20 `design.md` §4 删掉了「窄屏允许换行」**：新头部与右侧 `MemoryBadge` / `SubagentDirectory` 同处一行（`SessionCanvas.tsx:228-246` 是 `justify-between`），替换左半后标题+短 id+路径+模型+权限+两个徽标会挤；建议写回「该行 `flex-wrap`，窄屏换行」，否则窄屏行为由实现自行决定。
- **R21 `proposal.md:41` 与 `:42` 对同一事实给了两个结论**：aligned 写「普通行 hover 重复完整状态文案」，simplified 写「DSH 是 hover 卡，mini 用原生 `title`」。建议 aligned 只留「琥珀优先」与「读屏标签」两条，hover 那条整体归 simplified，避免同一句两处结论。

### 第二轮判决

判决：BLOCK —— B1 / B2 / B3 / B5 / B6 已按最小修法关闭（证据见上表）；**B4 未关闭**：白名单里的 `POST /api/sessions/{id}/commands` 实际是 `GET /api/commands?session_id=<id>`（`shell/src/runtime/controller.ts:71-73`），照字面仍会红。另 R1（`specs:5` 缺 `decidedApprovals` 一句）与 R7 / R14（`tasks.md:8` 未跟 design 的 `session` 参数名与标题第三档）是三处一句话级残留。改完 B4 这一条并顺手对齐 R1 / R7 / R14，即可给 PASS 进 apply。

## 第三轮复核

日期 2026-12-13；同一复核者（只读）。只核对上一轮未关闭项与 R16–R21，重读 `verification-contract.md`、`tasks.md`、`specs/web-shell/spec.md:5,13`、`design.md:58-83`、`proposal.md:41-45`；`openspec validate shell-s6-session-mgmt --strict` 仍通过。

| 项 | 状态 | 证据 |
|---|---|---|
| **B4** 零协议白名单 | **已关闭** | `verification-contract.md:46` 改成「⊆ 白名单常量（改动前实测后写死）」，条目为 `GET /api/health`、`GET/POST /api/sessions`、`GET /api/sessions/{id}/events`（含 `snapshot=1`）、`GET /api/commands?session_id=<id>`、`GET /api/sessions/{id}/history/events`，与真实调用一致（`shell/src/runtime/controller.ts:71-73` 的 `GET /commands?session_id=`，`http.ts:50` 的 `/api` 前缀） |
| R1 侧栏同源 | **已关闭（`specs` 侧）** | `specs/web-shell/spec.md:5` 已补「琥珀，传与画布同一 `decidedApprovals` 乐观集合」，与 `design.md:52,83`、`specs:121`、`verification-contract.md:27` 口径一致 |
| R7 / R14 `tasks.md:8` | **已关闭** | `tasks.md:8` 已改为 `deriveSessionHeader(records, session)` 并写明「避免与 `session/start.payload.entry` 撞名」，标题回退写成三档 `session.title → id8 → 「会话」` |
| **R16** 确认清单 | **已关闭** | `tasks.md:32` 已列 `v3-render.spec.ts:79,161`、`v1-visual.spec.ts:52`、`v2-groups`、`s4-history` 为「只做确认」，并注明 `canvas-current` 锚点保留 |
| **R17** 会话头 testid | **已关闭** | `design.md:74` 给根节点 `data-testid="session-header"`；`verification-contract.md:29` 增「空态」行：只有 `canvas-empty`，不出现 `session-header` |
| **R18** 红徽标颜色 | **已关闭** | `verification-contract.md:25` 增「颜色类含红色 token」，且保留 `workspace-write` 时节点不存在 |
| **R19** 三态 | **已关闭** | `tasks.md:31` 已改「idle → pending → running 三态」，并写清 running 窗口的抓取时机（点批准后、`turn/end` 前） |
| **R20** 窄屏换行 | **已关闭** | `design.md:74` 写回「该行 SHALL `flex-wrap`，窄屏换行而不挤压标题」 |
| **R21** aligned 去重 | **已关闭** | `proposal.md:41` 的 aligned 只剩「琥珀优先 / 读屏隐藏标签 / 行级动作 / 常驻 chrome」，hover 卡只在 `:42` 的 simplified 出现 |

### 遗留（不阻断，apply 时顺手改）

- **R1 残留（design 内部）**：`design.md:66` 的字段来源表仍写 `sessionBadge(entry.status, derivePhase(records))`，既漏 `decidedApprovals`、又仍用旧参数名 `entry`，与同文件 `:35`（签名为 `session`）、`:52`、`:83` 不一致；`design.md:21` 的注释也仍是 `entry.workspace`。规格与 contract 已不依赖这句，故不提升为阻断。
- **R22 `tasks.md:29` 写「请求集合与改动前同一操作序列一致」**：应为 **⊆ 白名单**（与 `verification-contract.md:46` 一致）。该场次不会发出 `POST /api/sessions` 与 `GET /api/sessions/{id}/history/events`，写成「一致」会要求这两个必须出现而必红；contract 已是权威口径，故按一句话级处理。

### 第三轮判决

判决：PASS —— B1–B6 全部关闭，R16–R21 全部关闭；仅剩 R1（`design.md:66/21` 名称与 `decidedApprovals` 残留）与 R22（`tasks.md:29` 的「一致」→「⊆」）两处不改变判据的文档残留，建议在 apply 的第一个提交里顺手改掉。
