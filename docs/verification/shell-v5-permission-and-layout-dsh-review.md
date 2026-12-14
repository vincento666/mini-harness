# shell-v5-permission-and-layout：契约与对齐复核（apply 之前）

- **复核者**：独立子代理（不参与实现，只读 + 写本文件）
- **输入**：`openspec/changes/shell-v5-permission-and-layout/{proposal,design,tasks,verification-contract}.md` + `specs/{host-api,host-protocol,event-log,session,web-shell}/spec.md`；主规格 `openspec/specs/*`；一手 DSH 桌面版 0.3.0-rc.1 包内源码（`/tmp/dshref/...`）。
- **结构校验**：`uv run openspec validate shell-v5-permission-and-layout --strict` → `Change ... is valid`（形状合规，不代表语义正确）。

## 结论

**BLOCKER**（不进 apply）。规格骨架、加法演进方向与 DSH 一手对照都站得住，但有 4 条硬冲突与 6 条覆盖缺口，其中「标题行到底三个还是四个图标」会直接删掉一条既有能力，必须先由人裁；两处主规格的绝对句（`session`「唯一例外」、`host-api`「auto 会话 MUST NOT 产生 approval 记录」）在归档后会与新规格同时成立，属规格自相矛盾。

---

## 一、六项检查（`docs/process/devops-loop.md` §0.4）

### ① 可追溯 — GAPS

| 目标 | 可观察行为 | 判据 | 结果 |
|---|---|---|---|
| 轮边界切围栏、日志可查当轮档位 | 契约 §0 行为 1、2、5 | 日志表 4 行、端点表 6 行 | 通过 |
| 加法端点、失败不改状态 | 契约 §0 行为 3 | 端点表 6 行 | 通过 |
| composer 能显示与切换 | 契约 §0 行为 4 | 壳表 8 行 | 部分 |
| 侧栏三处交互 + 文案「分组」 | 契约 §0 行为 4 只写「侧栏入口与菜单/设置是浮层」 | **无判据** | **缺** |

- **缺 1（major）**：`specs/web-shell/spec.md:5-7`（ADDED「界面文案：分组」）自带 3 个 Scenario，但 `tasks.md` 没有任何一条 task，`verification-contract.md` 也没有对应行。人裁第 ③ 项（界面文案改「分组」）在 apply 时会被漏做。
- **缺 2（major）**：`specs/web-shell/spec.md:30` 的「composer 容器宽度 ≤460px 只留图标」在 `tasks.md:28`（4.1）有 task，但契约壳表没有 460/461 边界行——判据事实只活在 task 的一句话里。
- **缺 3（minor）**：`tasks.md:16`（2.3）的「两次切换后者胜」在端点表没有对应判据行。

### ② 可证伪 — GAPS（两条软判据）

- `verification-contract.md:59`（主题行）「明暗两主题下控件/菜单文字对比度**与既有判据一致**」——没给阈值，也没有指到 `tests/theme-contrast.test.ts` 的具体断言；坏实现（只在一个主题下可读）能否失败取决于既有测试覆盖范围。
- `verification-contract.md:54`（待生效行）「失败无 `permission-pending` 且显示错误」可证伪；但「显示人话错误」（`specs/web-shell/spec.md:36`）没有可断言的值（文案未钉），只能断言「存在错误节点」。
- 其余判据都钉了值（`applies:"next_turn"`、`cursor == last_seq`、460/461、28±1、≥24×24、`seq > cursor`），可证伪。

### ③ 坏法覆盖 — 基本达标，端点表缺两处

- 日志/端点/壳三张表每行 2–3 个坏法，覆盖了「只写首轮」「抄创建值」「回显旧值」「`applies: "immediate"`」「不看启动开关」「接受多余键」「顺手加 GET」「只读 `session/start`」「响应即宣称生效」「勾选前可确认」「菜单仍在文档流」——这些都是会真实发生的实现错误。
- **缺（minor）**：端点表没有「切换成功但 `pending_permission` 被后续失败请求清掉」的坏法（`session/spec.md:9` 明写失败 MUST NOT 留下待生效状态，判据只测了「下一轮仍是旧值」，测不到 pending 被清）。
- **缺（minor）**：壳表没有「刷新后用本地状态覆盖日志」的坏法（`specs/web-shell/spec.md:28` 明写 MUST NOT 只信本地状态）。

### ④ 范围 — 通过

`verification-contract.md:17-24`「不验什么」6 条覆盖了 `auto-review`、两轴独立 UI、服务端目录、切换回放、DSH 面板 dock/拖拽/搜索、像素级复刻；没有混入实现细节（Popover/Dialog 的 props 只在 design 里，未进契约判据）。一处小漂移：`specs/web-shell/spec.md:9` 顺带要求「会话头的『工作区』字段保持原文案」，属范围解释，不是特征。

### ⑤ 可读 — 通过

契约 §0 一句话目标（`verification-contract.md:5`）非实现者可读懂；三张表的「判据 / 坏法 / 断言」三段式一致。

### ⑥ 对齐 — GAPS（三处「aligned」被夸大，见第三节）

- `proposal.md:55`「面板/菜单…进出 160ms cubic-bezier(0.4,0,0.2,1)」：160ms 是**会话面板**的进出动画（`SessionPanel.module.css:112,116`）；**菜单**的过渡是 enter 40ms / dismiss 80ms / replace 10ms（primitives `lib/client.js` `MENU_TRANSITION_MS`），且菜单没有自定义进出动画，只有 `data-menu-phase=dismiss/replace` 时 `pointer-events:none`（`Menu.module.css:491`）。「离开的浮层不再接收点击」这半句对菜单成立，160ms 对菜单不成立。
- `proposal.md:52`「复选『我已了解**这些**风险，并愿意继续』」：这是 `auto`（自动审查）对话框的文案；`danger-full-access` 对话框是「我已了解风险，并愿意继续」（`permission-presets` client.js `confirm.acknowledge` / `auto.confirm.acknowledge`）。且 DSH 的 `danger-full-access` 标题是「确认启用完全权限？」，`auto` 的标题是「确认启用自动审查（实验）？」——提案把两者合并成一句，引文不准。
- `design.md:159`「与 DSH 的 preset 形状一致」：DSH 壳提交给宿主的是**一个 preset id**（`PermissionSelect` 的 `select(id)`，取值 `read-only`/`workspace-write`/`danger-full-access`/`auto`），preset→双轴映射不在壳侧；mini 提交的是**两条轴**，映射在壳侧常量。这是**形状差异**，不只是「同值」。

---

## 二、DSH 十项（`docs/reference/dsh-alignment-checklist.md`）

| # | 项 | DSH（一手锚点） | mini（本 change） | 结论 |
|---|---|---|---|---|
| 1 | 形状 | 壳 ↔ 宿主的提交单位是 preset id：`PRESET_LABEL_KEYS`(`read-only`/`workspace-write`)、`FULL_ACCESS_PRESET='danger-full-access'`、`AUTO_REVIEW_PRESET='auto'`；词表与提案一致（`permission-presets/lib/client.js`） | 端点体是 `{sandbox, approval}` 两键；壳只暴露三模式；双轴映射在壳侧 | **simplified**（映射从宿主/内核移到壳常量；代价：宿主新增档位时壳不同步，且无 `catalog-changed` 通知） |
| 2 | 机制 | composer 用 `useProjection('permissions')` 读**活投影** + `select(id)` 提交；设置行用 `settings.mutate('permission',[{op:'set',path:['defaultPreset']}])` 写**新会话默认值**；两者是两条独立路径 | 端点 → `pending_permission` → `_begin_turn`/`_apply_pending`（`session/host.py:778,798`，模型 pending 同一处）→ 下一轮 `turn/start` | **simplified**（mini 无 projection，必须等一轮才「生效」，因此新增 DSH 没有的「待生效」UX；代价：切换的即时反馈弱于 DSH） |
| 3 | 语义 | 危险档**两档都确认**（`danger-full-access` 与 `auto`），且 `id === currentValue` 时**直接 return 不确认**；未确认时确认键 `disabled`；`locked`/`!writable` 时禁用（`permission-presets` client.js `choose`/`RiskConfirmation`） | 只有「完全访问」要确认；选当前项是否发请求/弹确认**未写** | **simplified**（`auto` deferred）＋**规格缺一条边界**（选当前项） |
| 4 | 不变量 | DSH 的 preset 与双轴是分层事实（壳只认 preset，宿主认轴） | E 的两条轴独立：六种组合都合法，`read-only+auto`、`danger-full-access+ask` 都写明；执行点在 `tools/fences.py:110-111`（每调用读 `settings`），无新增判定路径 | **aligned** |
| 5 | 面 | 用户面（composer/设置）、宿主面（projection/catalog）一致 | 日志面（`turn/start`）与 composer 一致；**会话头仍取 `session/start`**（`openspec/specs/web-shell/spec.md:141,168-171`），与 composer 分手 | **simplified 但有缝**（见冲突 C4） |
| 6 | 失败与降级 | catalog 加载中/不可用有 `loading`/`unavailable` 文案；`select` 失败清 `pick`（乐观值回滚）；`locked` 或 `!writable` 时触发器/确认禁用 | 400/404 显示人话、保留原值、不重试、`permission-pending` 不渲染（`specs/web-shell/spec.md:36`） | **aligned**（mini 用 durable 派生替代乐观值，失败面更简单） |
| 7 | 组合与扩展 | 插件 + slot（`conversation.input.permission`、`settings.general.group.display.item: permission`）+ 宿主 catalog | 内建 `permission-select` + 壳侧三常量，无 slot/catalog | **simplified**（已在「明确不做」记账；代价：多实例/多主题扩展点为零） |
| 8 | 资源与约束 | trigger `max-width:220px` + 文案 ellipsis；容器查询 `@container (max-width:460px)` 只藏带 glyph 的文案（`PermissionSelect.module.css:6,47-52,93-97`）；菜单行高用 `--dsh-menu-row-height` | 只写 460px 与 28px，无 max-width/ellipsis；design 的 `max-[460px]` 是**视口**断点，不是容器查询 | **simplified**＋**机制偏差**（见冲突 C6） |
| 9 | 信任与授权 | `RiskConfirmation` = Modal + 复选（autofocus）+ 确认键 `disabled` 直到勾选；完全权限可用性由 catalog 决定 | 确认浮窗语义一致；可用性由宿主启动双开关门控，宿主仍 MUST 拒绝越权（`specs/host-api/spec.md:7`） | **aligned**（门控位置不同：catalog vs 启动 flag，属 mini 既有口径） |
| 10 | 回放与确定性 | 权限是活投影，不进 durable 日志；切了没发消息**无痕迹可回放** | 每轮把两条轴写进 `turn/start`（`specs/event-log/spec.md:5-7`），比 DSH 多一份可回放事实；切换本身不落事件（ADR-0067） | **aligned**（mini 在日志面更严；代价见 `design.md:158`） |

**提案与一手资料的偏差汇总**：`proposal.md:52`（确认文案/标题张冠李戴）、`proposal.md:55`（菜单 160ms）、`design.md:159`（「preset 形状一致」）、`design.md:125`（标题行三个图标，与 DSH 的「38px 全宽新会话行 + 底部 `footArea`/`settingsArea`」也不是同一形态——这条**不是** DSH 对齐，属用户点名的偏离，提案应写明「偏离 DSH」而非默认读者以为对齐；锚点 `sidebar/lib/client.js` 的 `newSessionRow`/`newSession{height:38px}`、`footArea`）。

---

## 三、冲突清单（文件 + 行号 + 原文 + 建议改法）

### C1（BLOCKER）标题行是三个还是四个图标

- `openspec/changes/shell-v5-permission-and-layout/specs/web-shell/spec.md:125`：「右侧**恰有四个纯图标按钮**——`new-session-open`、`new-session-custom`、`new-workspace-open`、`settings-open`」；`:161` 的 Scenario 同样写「恰有四个」。
- 冲突方：`proposal.md:27`「三个图标按钮」；`design.md:118/125`「`[+] [▣+] [⚙]`」「右侧三个 `IconButton`」；`tasks.md:34`（5.1）「标题行三个图标按钮（`new-session-open` / `new-workspace-open` / `settings-open`）」；`verification-contract.md:65`（U1）「三个图标按钮」；`docs/verification/shell-v5-permission-and-layout-uat.md:7` 又写「四个」。
- 事实：现实现有四个入口——顶部 `new-session-open` + `new-session-custom`（`shell/src/components/SessionSidebar.tsx:139,147`），底部 `new-workspace-open` + `settings-open`（`:509,520`）。按 tasks 5.1 做完会**删掉「自定义新建会话」入口**，而 `openspec/specs/web-shell/spec.md:33` 要求该面板是唯一能覆盖全部请求体字段的入口。
- 建议：**人裁一次**（这是 §1.1 第 2 类：范围/优先级），推荐按 spec delta 的四图标；然后把 proposal 第 27 行、design 第 118/125 行、tasks 5.1、contract U1 四处一并改成四个，并写明「自定义新建会话保留为第四个图标（超出人裁原文，理由：既有入口不可或缺）」。

### C2（BLOCKER）`session` 主规格的「唯一例外」会与新规格同时成立

- `openspec/specs/session/spec.md:244`：「本 Requirement 是『会话级组件组合与清单』中『组合只在会话开始时发生；运行中的会话 MUST NOT 受后续替换影响』的**唯一例外**」。
- 冲突方：`openspec/changes/shell-v5-permission-and-layout/specs/session/spec.md:11`：「本 Requirement 是…的**第二条例外**（第一条是会话内模型选择）」。
- delta 只 ADDED 新 Requirement，没有 MODIFY 上面那条 → 归档后主规格同时说「唯一例外」与「第二条例外」。
- 建议：在 `specs/session/spec.md` 增加 MODIFIED 段，把 244 行的「**唯一例外**」改为「**第一条例外**」，并补一句「第二条例外是『会话内权限切换与每轮重建』」。

### C3（BLOCKER）`host-api` 的 auto 绝对句与「auto → ask」切换互斥

- `openspec/specs/host-api/spec.md:50`：「…允许后**该会话的** `write` / `edit` MUST NOT 产生 `approval/request` 或 `approval/response`。」
- 冲突方：`specs/session/spec.md:30-33`（delta）明确要求「从 auto 切回 ask，下一轮 write 出现 `approval/request`」。
- 建议：把 50 行改限定为「该会话在该轮 `approval == "auto"` 时」；在 host-api 加 MODIFIED 段（一句话），否则「该会话」读成整会话生命周期就是互斥。

### C4（BLOCKER）会话头的权限与「完全访问」红徽标仍是创建快照

- `openspec/specs/web-shell/spec.md:141`：会话头「权限（审批 `ask`/`auto` 与沙箱三值）」；`:168-171`：「`session/start.payload.sandbox` 为 `danger-full-access` 时…出现红色『完全访问』徽标」；`:145-146` 的 Scenario 明写数据来自 `session/start.payload`。
- delta 的 web-shell 只改了「会话列表、新建与关闭」和「设置面板与主题」，**没有触碰会话头**。结果：切到「完全访问」后，composer 显示「完全访问」、日志记 `danger-full-access`，而会话头显示旧档位且**不出现红色危险徽标**——安全可见性倒退，且与 `specs/web-shell/spec.md:28` 的「唯一事实源是 durable 投影」互相打脸。
- 建议：在 web-shell delta 加 MODIFIED「会话头」段：权限两值改用与 composer 同一派生（最后一条带 `approval` 的 `turn/start` → `session/start`），危险徽标同源；或**显式写明「头保持创建快照」并由人裁**（推荐前者）。

### C5（需修改）PRD 仍写「不做会话内切审批」，提案把出处记错

- `docs/prd-web-shell.md:428`：「**不做 composer 内切模型 / 切审批**」；`:555`「底部常驻：审批模式徽标（会话级，只读展示）」；`:578`「mini 会话级不可变（F2），芯片 v1 只读展示…不做会话内切换」。
- `proposal.md:17` 把这些话记成「`web-shell` 现在写…」——实际 `openspec/specs/web-shell/spec.md` 里没有这些句子（`grep 底部常驻/内切审批 openspec/specs` 零命中），出处是 PRD。
- 建议：改 `proposal.md:17` 的出处为 `docs/prd-web-shell.md:428/555/578`，并在同 change 更新这三行（人裁 2026-12-14 已推翻），否则归档后 PRD 与规格对立、下一个 agent 会照 PRD 回滚。

### C6（需修改）`max-[460px]` 是视口断点，不是容器查询

- `design.md:100`：「容器 ≤460px 时只留图标（`max-[460px]:hidden` 文案）」；`specs/web-shell/spec.md:30` 写的是「composer **容器**宽度 ≤460px」；DSH 一手是 `@container (max-width:460px)` 且只对**带 glyph** 的触发器生效（`PermissionSelect.module.css:93-97`）。
- 现状：`shell/src` 全仓无 `@container`，Tailwind 的 `max-[460px]:` 编译成 `@media (max-width:460px)`。按 design 写，窄**视口**会藏文案，而窄**侧栏撑开的 composer** 不会——判据（460/461）在浏览器里量的是哪个盒子也没钉。
- 建议：design 改成容器查询（需要给 composer 行加 `@container` 与 `@max-[460px]:hidden`），契约的 460/461 行写明「量 composer 行的内容盒宽度，不是 `window.innerWidth`」。

### C7（需修改）权限 chip 与相邻模型 chip 形态不同，却声称「同形状」

- `proposal.md:25`「模型控件右侧新增权限控件（**同形状**：图标 + 文案 + chevron 的 28px chip）」；`design.md:100` 的 28px/`pl-3 pr-1`/无边框来自 DSH。而现模型控件是带边框的 `text-xs` 按钮、14px 图标（`shell/src/components/Composer.tsx:355-372`）。
- 建议：二选一并写进范围与判据——(a) 本 change 顺带把模型控件改成同款 28px 无边框 chip（要加进 tasks 与视觉 token 判据，属范围扩大，需人裁）；(b) 权限 chip 跟随现有模型控件的边框/字号，只借 DSH 的 28px 命中区与 16px 图标。

### C8（需修改）能力门控「同源」同的是 flag，不同是错误码

- `specs/host-api/spec.md:7`「能力门控 MUST 与创建会话同源」；创建路径的拒绝是 `400 INVALID_ARGUMENT`（`openspec/specs/host-api/spec.md:36,50`），切换路径是 `400 PERMISSION_UNAVAILABLE`（delta `:7`）。
- 读法有二：(a) 只同源 flag，码故意不同；(b) 同源含码。规格没裁决，测试（tasks 2.2）却只钉了 (a)。
- 建议：在 delta 的 host-api 里加半句「同源指同一对启动开关；错误码不同（创建 `INVALID_ARGUMENT`、切换 `PERMISSION_UNAVAILABLE`）」，并把这句同时写进 `host-protocol` 的兼容说明，避免下一个 agent 去「统一」它。

### C9（需修改）语义缺口三处

1. **选当前项**：DSH 在 `id === currentValue` 时直接 return（不弹确认、不提交）；delta 没写（`specs/web-shell/spec.md:34-36`）。→ 补一句「选当前项不弹确认、不发请求」或反之，并进判据。
2. **resume 落到未开启动开关的宿主**：delta 要求 resume 取最后一条 `turn/start`（`specs/session/spec.md:13`），但 `assemble()` 会用 `allow_danger_full_access`/`allow_auto_approval` 再校验（`src/mini_harness/session/host.py:1012-1019`）→ 恢复 `danger-full-access` 会话时宿主没开 flag 会以 `INVALID_ARGUMENT` 失败。规格没写这个边界（人的预期多半是「回落 + 说明」）。
3. **权限下拉的关闭条件抄了侧栏菜单**：`specs/web-shell/spec.md:32` 写「**侧栏**滚动 SHALL 关闭下拉」，而该下拉锚在 composer，与侧栏无关。→ 改成「画布或任意祖先滚动容器滚动」。

### C10（minor）结构/流程性

- `check-change.sh` 在归档时要求 UAT 表有「**原始证据**」列（`docs/verification/shell-v5-permission-and-layout-uat.md:5` 只有「证据」）与 Attention 段，会拦归档；另 UAT 表没有「视觉 token / 明暗两主题」与「分组文案全览」场次（人裁点名的六件事里缺两件），现在补比归档前补便宜。
- `openspec/specs/fences/spec.md:101` 只有「`--yes` 全自动且不产生 approval 记录」，没有「`approval == auto`（会话设置）也不产生」的条目；新机制扩大到「每轮可换 approval 轴」后，fences 规格该有一条（或由 delta 明写「fences 不新增条目，语义由 `session` 承载」的理由）。AGENTS「引用纪律」要求外延扩大逐条找赋值点，这里赋值点在 `tools/fences.py:374,388`。
- `design.md:161` 承认「三个表单的 E2E 要按 dialog 作用域改一遍」，但 `tasks.md` 没有对应 task；现存的 `shell/tests/components/SessionSidebar.test.tsx:186,223-231,354,488` 与 `shell/e2e/sessions.spec.ts:171`、`s6-session.spec.ts:142,148`、`v4-workspaces.spec.ts:62` 都依赖行内面板/菜单，不迁移会直接红掉门禁 8.3/8.4。

---

## 四、必须在 apply 前修的项（10 条）

1. **C1 图标数**：把人裁的「三个」与 spec delta 的「四个」裁决成一种（推荐四个），同步 `proposal.md:27`、`design.md:118/125`、`tasks.md:34`、`verification-contract.md:65`。
2. **C2 `session` 例外**：给 `openspec/specs/session/spec.md:244` 加 MODIFIED delta，把「唯一例外」改为「第一条例外」。
3. **C3 `host-api` auto 绝对句**：把 `openspec/specs/host-api/spec.md:50` 的「该会话…MUST NOT 产生 approval」限定为「该轮 `approval == "auto"` 时」。
4. **C4 会话头**：给 web-shell 加 MODIFIED「会话头」段，权限两值与红色「完全访问」徽标改用与 composer 同一派生（或显式由人裁「头保持创建快照」）。
5. **C5 PRD/出处**：修正 `proposal.md:17` 的引用出处为 PRD 428/555/578，并在本 change 更新那三行。
6. **C6 容器查询**：`design.md:100` 改用 `@container`（不是 `max-[460px]` 视口断点），契约补 460/461 的「量哪个盒子」。
7. **覆盖缺口**：`tasks.md` 补三条 task——「左栏/组头/菜单/空态文案改『分组』」、`components/icons.tsx` 补 `folder-plus`/`gear`/`edit` 与三种权限模式 glyph（现只有 `plus`/`more`/`folder`/`model` 等 12 个）、既有组件测试与 E2E 定位器迁到 dialog 作用域；契约补「分组文案」与 460px 两行判据。
8. **C7 chip 形态**：写明是「本批同时改模型控件」还是「权限 chip 跟随现有模型控件」，并落到 tasks 与判据（不能只写在 design 的形容词里）。
9. **C8 错误码同源口径**：在 host-api/host-protocol delta 里明写「同源指同一对启动开关，错误码不同」，并让 tasks 2.2 的判据与之一致。
10. **C9 三处语义**：补「选当前项」的行为、resume 在宿主缺启动开关时的失败/回落路径、权限下拉的滚动关闭改指 composer/画布。

> 复核者未在 apply 前发现的问题（留给第二道对照门禁）：真实端点证据、UAT 判决、变异结果、`check-change.sh` 全绿。
