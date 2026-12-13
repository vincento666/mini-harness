# shell-s6-session-mgmt：proposal

> 基线：`docs/prd-web-shell.md` §4.2（左栏会话与导航）、§4.3（会话头）、§5 F2（会话管理 P0）、§4.6.2（按钮图标化）。**PRD 没有编号 S6 的里程碑**，本轮取 F2 在 S0/V4 之后剩下的三个壳侧缺口：会话头、会话状态语义、会话项菜单图标化。零协议改动，只动 `shell/`。

## 术语

- **会话状态**：宿主 `GET /sessions` 给出的 `status` 三值 `running` / `idle` / `ended`。
- **待决状态**：当前会话的 durable 投影里存在未闭合的 `approval/request` 或 `question/asked`，复用 `core/phases.ts` 的 `derivePhase` 判定，不是新数据源。
- **会话头**：中栏画布上方、视图 tab 之上的常驻信息条（标题、`session_id` 短形、工作区、模型组合、审批/沙箱、状态徽标）。

## Why

- **画布不知道自己在哪个会话里**：切会话只换内容，画布上没有任何会话身份、工作区或权限信息；只读回放时也无法确认「看的是哪个会话、按什么权限跑的」。PRD §4.3 明确会话头应给出 `session_id` 短形、标题、工作区路径、模型组合、审批模式与 status 徽标，目前整段缺失。
- **左栏状态点丢掉了最该看的一类**：现在只有 `running` / `idle` / `ended` 三色（[SessionSidebar.tsx:11-15](shell/src/components/SessionSidebar.tsx#L11-L15)）。等审批/等回答时当前会话看起来和「空闲」一样，用户必须点进去才知道卡在人身上；PRD §4.2 已定「待决交互（琥珀）＞运行中（蓝）＞空闲/已结束（灰）」，并要 hover 显示完整状态文案。
- **会话项没有菜单**：每行只有一行文字「关闭」，既不符合 §4.6.2 的图标化要求，也没法承载「复制会话 ID」这类零协议动作；关闭入口和整行点击挤在一起，误触风险高。
- **规格层面**：主规格「会话列表、新建与关闭」只写了「每项显示 title 与状态点（`running`/`idle`/`ended`）」，没有状态优先级、状态文案与会话头要求，必须先改规格再动实现。

## What Changes

- **新增 `shell/src/core/session-view.ts`（纯 TS，node 环境可测）**：
  - `sessionBadge(status, phase)` → `{tone, label, detail}`。优先级：`ended` 最高（会话结束后不再有待决）→ `phase === "approval"` 琥珀「等待审批」→ `phase === "question"` 琥珀「等待回答」→ `status === "running"` 蓝「运行中」→ 灰「空闲」；`detail` 给相位首行（审批工具名 / 问题首行），没有则 `null`。
  - `deriveSessionHeader(records, session)` → `{title, shortId, workspace, model, approval, sandbox, badge}`。`session/start.payload` 取 `provider` / `model` / `sandbox` / `approval` / `workspace`；工作区回退顺序 `payload.workspace` → 会话条目 `workspace` → `null`（渲染「宿主默认目录」）；标题回退条目 `title` → `id` 前 8 位 → 「会话」；字段缺失一律 `null`，由组件渲染 `—`，不猜测。参数名用 `session`（会话条目），避免与 `session/start.payload.entry`（入口名）撞名。
  - 两个函数只读 durable 记录与会话条目，MUST NOT 发请求、MUST NOT 读磁盘。
- **新增 `shell/src/components/SessionHeader.tsx`**：渲染在 `SessionCanvas` 顶部、视图 tab 之上，**取代现有那行「会话 <title>」**，但保留 `canvas-current`（标题锚点）与 `readonly-badge`（已结束时「只读回放」角标）两个既有 testid，避免出现两个标题。标题（`title` 给全文）、`session_id` 前 8 位（等宽，`title` 给全 id）、工作区路径（截断，`title` 给全路径）、`provider/model`、权限（`ask` → 询问、`auto` → 自动；`read-only` → 只读、`workspace-write` → 工作区可写、`danger-full-access` → 完全访问；`title` 给原始值）、状态徽标（琥珀待决 / 蓝运行 / 灰空闲或已结束）。`sandbox === "danger-full-access"` 时 SHALL 另出常驻红色「完全访问」安全徽标（PRD §10 R4），与状态徽标分离。`currentSessionId === null` 时 MUST NOT 渲染会话头（空态仍只显示 `canvas-empty`）。切换会话时头部随会话重渲染，画布与 composer 的 DOM 身份不变。
- **侧栏状态点升级**：当前会话用 `derivePhase(projection.records, decidedApprovals)` 判待决（与画布同一乐观集合，避免「批准后画布已收起、状态点仍琥珀」），其它会话没有投影，只按宿主 `status` 分类（MUST NOT 伪造待决）。状态点带 `data-tone`，行 `title` 为「状态文案 · 标题」，状态文案同时以 `sr-only` 文本提供读屏可访问名；状态槽位常驻宽度，避免行抖动（布局判据走 E2E，jsdom 只断言槽位存在）。
- **会话项菜单**：每行 hover / focus-within 出现 `IconButton`（icon=`more`，`aria-label` = 「<标题>」会话菜单）。菜单项：`复制会话 ID`（`navigator.clipboard.writeText`，失败静默、不阻塞）与 `关闭会话`（仅 `status !== "ended"`；复用既有二次确认 `delete-confirm-<id>` 与 `DELETE` 语义）。退役文字「关闭」按钮；Esc 与点击行外关闭菜单，同一行重复点击开合。
- **规格**：MODIFIED「会话列表、新建与关闭」（状态点优先级、状态文案、菜单与关闭入口）；ADDED「会话头」。

## 明确不做

- 不做跨会话的待决状态：宿主 `GET /sessions` 没有 `pendingInteraction` 字段，本轮零协议，只有当前会话能判待决。宿主扩展记 PRD B 账新增一条（原 10 条 → 11 条）。
- 不做「后代运行」与「未读完成（绿点）」两级：PRD §3.4 吸收表列了它们、§4.2 的四级优先级没列，本轮按 §4.2；这条口径分叉留人裁，后代运行需宿主返回父子聚合状态，未读完成需客户端持久化已读位。
- 不做会话重命名 / 归档 / fork（PRD OQ2 明确 v1 无改名 API；OQ10 归档不进 v1）。
- 不做「隐藏已结束」过滤、占位新会话行、子会话缩进挂父行下（前者用户本轮未选，后两者已在 V4/画布内各有替代）。
- 不让会话头发起新请求（不拉 `/sessions/{id}` 详情、不读文件）；不改 `GET /sessions` 形状、不新增路由、不改 `src/`（Python）。
- 不把状态点做成可点击过滤，不做行右键菜单。
- 不新增 ADR：本轮取舍（头部平铺 vs 浮动 panel、idle 灰点 vs 空槽）可逆、无上下文不乱，代价写在 design §7；红色「完全访问」徽标按 PRD §10 R4 直接实现，不构成新决策。

## DSH 对齐（一手，2026-12-13 调研；结论只用 aligned / simplified / deferred）

- **aligned**：待决交互的琥珀点优先于运行中蓝点，读屏用视觉隐藏标签（`@deepseek-ai/dsh-client-ui-workspace` README）；会话行菜单项是行级动作（Rename / Archive / Fork）；会话头与视图 tab 是常驻 chrome（`@deepseek-ai/dsh-client-ui-conversation` README「session header shows only the current session title and view tabs」）。
- **simplified**：DSH 的待决分类来自 runtime 对 `SessionSummary` 的 `pendingInteraction`，mini 只对当前会话由投影推导（**「含从未实例化的会话」是推断，一手 README 未写**）；DSH 的会话头只放标题 + tab、事实放进可折叠 Session panel（`dsh-client-ui-session-panel` 的 Environment 区，section 顺序持久化），mini 按 PRD 把事实直接铺在头部，不引入浮动面板与 section 排序/持久化；DSH 的 `idle` 行留空状态槽，mini 按 PRD 显示灰点；DSH 行菜单的 Rename/Archive/Fork 在 mini 无协议，降为「复制会话 ID / 关闭会话」（**「菜单走图标入口」是实现选择，一手 README 未写**）；DSH 的状态文案是 hover **卡**，mini 用原生 `title` tooltip。
- **deferred**：宿主 `/sessions` 增 `pending_interaction`（跨会话待决）；会话重命名 pin、归档、fork；行 hover 卡复制完整路径/标题（DSH `ui-workspace` 的 clipboard 行为）；后代运行聚合（父行继承蓝点）与未读完成绿点。
- **语义差**：DSH 的 Archive 是非破坏收纳、行从所有分组面消失；mini 的「关闭会话」写 `session/end` 且行保留为 `ended`，两者不是同一动作的简化，本轮不提供归档语义。
- **无对照（主动加法）**：把 `session/start` 的 `sandbox` / `approval` 原始值以中文标签 + `title` 原文呈现——DSH 把权限放在 composer 的 Access 座位，不在头部。

## 人裁记录（2026-12-13）

- 范围只取「会话头 + 状态语义」与「会话项菜单图标化」；「隐藏已结束过滤」与「占位新会话行」本轮不做。
- 「子会话缩进挂父行下」本轮不做（画布内已有子代理目录）。
