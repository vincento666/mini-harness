# 08 · 日程融合契约（R-UI-19：壳右栏日程 + 日程助手 + Schedule API / SSE / 工具）

**日期**：2026-12-28 · **状态**：契约草案 v0.1，待人审；本文只改文档，不含实现代码
**基线**：mini-harness `origin/exp/agent-team-0.1.5` @ `defec11b`；schedule-workbench `main` @ `9d51e01`（实测）
**输入**：R-UI-19 融合原型单文件 HTML · `01-roadmap.md` / `05-super-agent-confirmed-2026-12-26.md` / `06-step3-contract-cards-2026-12-27.md` · schedule-workbench `packages/core`（`schedule-service.ts`、`itemSchema`、`aiWritePolicy`、proposal/audit）与 `web/app/api` · #222 分支 `docs/agent-team-05-sync-ui-shell`（只读参考，不触碰）
**同步记录（2027-01-01，只改文档）**：按 ADR-0083 §9.3 同步 §8 第 10 条与 §9 SHELL-7（确认卡路径不弹审批条、仍须 `approval/*` 落盘与凭证消费记录）；并按 2027-01-01 复核口径补 §3 错误表 `SCHEDULE_UNDO_FAILED` / `SCHEDULE_REDO_FAILED` 与 §3 `PATCH /api/workspace` 的 `aiWritePolicy` 不开放改写、缺省成员名 `"Member"` 注记。本契约整体状态与其余条款不变。
**证据标注**：`measured` = 本次在仓库/源码/原型行段实测；`inferred` = 由实测推断；`待核` = 未核实，需人确认；行数为 `guess`（拆分估算）或标 `measured`（原型行段）。

## 0. 一句话结论与基线偏差

- R-UI-19 把日程工作台收进壳的目标形态：**右栏新增「日程」面板**、**主区新增「日程助手」视图**，任务/团队与日程共用一份投影；真实落地**不改** schedule-workbench 既有数据语义，也**不把排班数据写进会话事件日志**（对齐 `05` §3.4）。**schedule-workbench 不再维护旧 UI**：其仓库只作 core 库与排期服务来源，#6/#7 仅补底层能力，不新增 workbench 侧 UI 功能；对接与迁移一律以 mini-harness `exp/agent-team-0.1.5` 为落点。
- **基线偏差（measured）**：`exp/agent-team-0.1.5@defec11b` 的树里**没有** `docs/prototype-agent-team-schedule-2026-12-24.html`（`git ls-tree -r --name-only` 实测为空；全远端分支扫描也未找到；#222 的 07 文档提到 v10.1/v10.2 口径，但 HTML 未入库）。本分支按 R-UI-19 附件新建该路径并加 R-UI-19 版本注记；与旧版的逐行 diff 标 `待核`，差异以 07 文档描述 + workbench 源码 + 当前壳源码为参照。

## 1. R-UI-19 原型逐模块差异清单

原型单文件 6961 行（measured）：CSS 8–1026；静态 DOM 1028–1089；JS 1090–6951。下表行段为**附件原始行号**（入库文件顶部加了 R-UI-19 版本注记/meta，正文行号整体 +8；尾部水印已去除；修正项附入库行号），行数为量级；"变化"相对当前壳（无日程）与 workbench（独立 Web 应用）而言。

| 模块 | R-UI-19 实测行段/行数 | 行为变化 | 现有实现对照 / 差距 | 量级 | 标注 |
| --- | --- | --- | --- | --- | --- |
| 壳框架 / 侧栏入口 | 1599–1732 / 134 行；CSS 39–80、165–175 | 侧栏新增「日程」入口；主区可在会话与「日程助手」间切换；右栏常驻可开合 | 当前壳无日程入口；`SessionSidebar.tsx` 只有工作区/会话分组 | 中（~80–120 行改动） | measured（原型）/ inferred（增量） |
| 右栏标签与日程 tab | 1528–1598 / 71 行；2211–2290 / 80 行；CSS 211–233 | 右栏 tab 增加 `schedule`；会话上下文 `team/files/tasks/schedule`，日程上下文 `schedule/files`；日程 tab 渲染紧凑日程面板 | 当前壳 `RightRailTab` 只有 `file/changes/artifact/tool`（`runtime/prefs.ts:11`）；无 team/tasks tab | 中（~100–160 行） | measured（原型/壳现状） |
| 主区「日程助手」 | 3113–3173 / 61 行；4225–4370 / 146 行；CSS 394–420 | 主区显示日程助手对话（复用普通会话气泡/输入框结构）；本地 `runSchedAi` 支持撤销、待验收排期、改期、删除、查询、新建 | 当前壳主区只有会话/portal；workbench 无 AI 对话；原型用本地规则而非模型/工具 | 大（~200–300 行；真实接入走普通会话+工具） | measured（原型）/ inferred（接线） |
| 右栏日程面板（五视图） | 3174–3569 / 396 行；CSS 420–486 | 同屏切换矩阵 / 日历（月·周·时间线）/ 甘特 / 表格 / 看板；范围段「个人 / 团队 / 全部」；收件箱弹层；检查器浮层；撤销栈；工具菜单（导入导出/新建项目/阶段/设置/主题/顺延） | workbench 已有这些视图但独立路由/组件；原型紧凑化并支持项目泳道；看板仅「我/未分配」两泳道 × 4 列（`SW_COLS`），非 workbench 的成员×自定义阶段 | 大（React 重写估计 500–700 行，需拆 2 PR） | measured（原型）/ inferred（移植量） |
| 检查器 / 收件箱 / 计时 / 撤销 | 3292–3311 / 20 行（收件箱；入库 3300–3319）；3514–3569 / 56 行（检查器）；CSS 486–520 | 检查器可编辑标题/类型/状态/日期/结束日期/开始时间/预估分钟/项目；收件箱列未排期项；计时器开始/暂停/停止回写实际分钟；撤销栈快照 | workbench 已有同类字段/计时/收件箱；原型把 `time` 开放给所有 kind（core 只允许 `time_block` 或跨天 span 带时间）；撤销为本地快照 | 中（~150–200 行） | measured（原型）/ 待核（时间字段映射） |
| 数据模型融合（`items`） | 1090–1336 / 247 行（夹具+状态） | `items` 同时承载排期字段与团队任务字段：`kind:'review'`、`stage: unassigned/todo/in_progress/waiting/blocked/done`、`owner/memberId/memberName/writeScope/assigneeModel/verifierRunning`、`checks/artifacts/acceptance/blocker/refTaskId`、`originSessionId` | workbench `itemSchema` 仅 3 种 kind（milestone/task/time_block）、3 种 status、可选 `stageId/assigneeId`；无 review/waiting/blocked/团队元数据；原型把两套真相合成一个数组 | 大（语义边界，见 §2） | measured（原型/核心 schema）/ 待核（映射裁决） |
| 项目与范围 | 1144–1153、1154+；`inSchedScope` 3120–3125（入库 3128–3133） | 项目含 `personal` 与团队项目；项目字段含 `path/goal/milestone/msDue/baselineCount/permMode`；范围过滤按 `projectId === 'personal'` | workbench `Project` 只有 `id/title/colorToken/version/...`；项目与 mini-harness workspace 无关联字段 | 中（~60–100 行映射/初始化） | measured（原型/workbench）/ 待核（项目身份） |
| 日程 AI 排期（验收块） | 4244–4269 / 26 行（入库 4252–4277） | 对 `stage === 'waiting'` 且尚无 review 块的任务生成 30m 验收时间块（`kind:'review'`、`projectId:'personal'`、`refTaskId`），不改原任务截止日；给出可撤销动作 | workbench 无 review kind/task 关联；任务 waiting 状态在 mini-harness 团队投影（Phase 3 账本未落） | 中（~80–120 行） | measured（原型）/ 待核（账本未落时的 waiting 来源） |
| 团队 tab / 任务板 / 项目总览 | 2619–3112 / 494 行 | 团队 tab、项目任务总览、任务 tab 与日程共用 `items` 的日期/阶段/验收块；任务卡可跳日程定位 | 当前壳无 team 组件（`05` 实测）；workbench 无团队任务板；属 Phase 4 UI 闸门 | 中（融合接线；基线保留） | measured（原型）/ 待核（与 v10.2 差异） |
| 交互卡（日程卡） | 4977–5143 / 167 行（日程卡约 5040–5100） | Lead 会话中的日程卡可改期/撤销/在右栏日程 tab 定位选中项 | 当前壳有审批/问题交互卡；无日程卡；原型卡片为本地状态 | 小–中（~50–80 行） | measured（原型）/ inferred |
| 弹窗 / 设置 / 阶段 / 导入导出 | 3570–4029 / 460 行；3274–3290 / 17 行（伪菜单；入库 3282–3298） | 新建节点/项目、阶段、设置、导入导出、顺延逾期项；其中阶段/设置为静态说明文字，导入导出/顺延主要为本地提示 | workbench 已有真实阶段/设置/导入导出 API；壳无这些弹窗；原型菜单不可当生产行为 | 中（按需复用 API，不新增文案） | measured（原型）/ 待核（是否全迁） |
| 事件分发 / 拖拽 / 宽度 / 渲染收口 | 5144–6950 / 1807 行（入库 5152–6958，含大量基线模拟） | 日程特定分支：卡片拖日期、甘特条横拖、看板拖列、检查器字段写入、计时器、撤销、右栏 tab 定位 | 当前壳有通用拖拽/宽度；workbench 已有视图内拖拽；原型把两者合在 `items` | 中（日程相关约 250–350 行） | measured（行段）/ inferred（交集） |
| 主题 / CSS | 602–1026（v10 样式 ~425 行）；394–486（日程样式 93 行） | 深/浅主题、日程面板紧凑布局、右栏宽度 620px 档 | 壳已有 token/主题；workbench 有独立样式；不能直接复制 CSS 变量到壳 token | 小–中（~80–120 行样式适配） | measured（行段）/ inferred |

**差异要点（评审速览）**

1. **新增的是入口与投影，不是第二套真相**：右栏日程 tab + 主区日程助手 + 侧栏入口是壳层新增；数据仍归 workbench workspace、团队/任务仍归 mini-harness。
2. **原型把任务和日程合成一份 `items`**（`review` kind、`waiting/blocked` stage、团队元数据都在同一对象）；真实落地必须按 §2 拆成「日程 item」与「任务/团队投影」，只通过 `refTaskId` / 同 id 关联。
3. **原型的 AI 是本地规则**（`runSchedAi`）且 `TODAY` 固定 `2026-12-25`；真实接入走普通会话 + `schedule_*` 工具 + `/api/state` 的 `today`，不移植规则字符串。
4. **原型有 mock/静态控件**：阶段/设置菜单是说明文字（3274–3290，入库 3282–3298），模型 chip、审批/模拟引擎为演示；落地不新增原型外的文案/控件，也不照搬 mock 行为。
5. **UI 仍挂起**：按 12-21 决策，UI 侧不作为 exp 阻塞条件；三支任务只是并行准备，draft PR 等人审。

## 2. 名词、真相边界与字段映射

**名词固定**（对齐 `05` §3.4）：业务侧叫**排班/日程（schedule）**，Agent 任务侧叫**调度器（scheduler）**，不混用。

| 真相 | 存放/入口 | 归属 | 约束 |
| --- | --- | --- | --- |
| 日程/排班 | schedule-workbench 工作区文件：`workspace.json`、`items/*.json`、`projects/*.json`、`proposals/*.json`、`audit/**` | schedule-workbench `packages/core` 的唯一写漏斗（`putItem`/`deleteItem`/项目/阶段/计时/工作区服务） | shell 与工具只经内部 Schedule API 访问；**不进会话事件日志** |
| 任务/团队 | mini-harness 会话日志与会话树派生（Phase 2 B 案；Phase 3 若上账本才走 `task/changed`） | mini-harness | 不改协议、不新增 durable 事件（Phase 1–2） |
| 壳投影 | shell store 合并两者用于渲染 | shell | 只读合并；写日程走 Schedule API，写任务走既有入口 |

**字段映射（不改 core 既有语义；唯一加法标出）**

| 原型字段 | Schedule API / core 字段 | 规则 |
| --- | --- | --- |
| `id` | `id` | 同一 `recordId` 规则 `^[A-Za-z0-9][A-Za-z0-9_-]*$`；任务关联时允许 schedule `id === task.id` |
| `projectId`（含 `personal`） | `projectId` | 用 workbench 既有 project；v1 保留项目 id `personal`（缺失时由壳经既有 `POST /api/projects` 初始化一次，标题「个人」，不改 core 默认种子） |
| `title` | `title` | 沿用创建路由 1–80 字符规则 |
| `kind: milestone/task/time_block` | 同名枚举 | 不变 |
| `kind: 'review'` | `kind: 'time_block'` + `refTaskId` | 验收块=时间块；UI 以 `refTaskId != null` 渲染 ✦/「验收 ·」 |
| `refTaskId` | **新增可选字段** `refTaskId?: string`（`itemBaseSchema`，`schemaVersion` 仍 1，无迁移） | 唯一建议的 item schema 加法；校验 `recordIdSchema`；缺省=无关联；旧工作区/旧 item 原样可读 |
| `date` / `endDate` | `plainDate` / `endsDate` | 日期格式 `YYYY-MM-DD`；`endsDate` 仅 task/milestone（core 既有规则）；无 `plainDate`=收件箱 |
| `time` | `startsAt` / `endsAt` | 仅 `time_block`（含验收块）可带；单日 task/milestone 的 `time` **v1 不落库**（core 既有校验拒绝；壳检查器对非 `time_block` 不显示时间输入，AI 建带时段的项应建 `time_block`） |
| `estimatedMinutes` / `actualMinutes` | 同名 | 不变；计时停止由 core 回写 `actualMinutes` |
| `status` | `status: planned/in_progress/done` | 不变；原型 `waiting/blocked` 不入日程 item，由任务/团队投影派生显示 |
| `stage` | `stageId`（可选） | 看板列使用 workspace `stages`（`/api/state` 下发）；无 `stageId`=未归类；原型的 5 个任务 stage 与 workbench 4 列不一一对应，按 §8 #5 默认拆开 |
| `owner/memberId/memberName/writeScope/assigneeModel/verifierRunning` | 不入 Schedule item | 来自 mini-harness 任务/团队投影；shell 按 `id`/`refTaskId` 合并显示 |
| `checks/artifacts/acceptance/brief/blocker/originSessionId` | 不入 Schedule item | 同上；Phase 3 账本落定后再定投影字段 |
| `assigneeId` | `assigneeId`（可选） | 引用 workbench `workspace.members[]` 的 member id；与 agent team `memberId` 不是同一 ID 空间 |
| `timelineRank` | `timelineRank`（可选） | 沿用 core 既有字段 |

**AI 写策略/提案/审计（沿用核心，不新增语义）**

- `actor=human`：直接写入 item，不建 proposal、不写 audit（现有语义）。
- `actor=ai` 且 `aiWritePolicy=manual_each`：不写 item，写 `proposals/<id>.json`，返回 `pending`；人工 approve 后才写 item 并写 `audit/**`（`policy=manual_each`）；reject 仅改 proposal 状态，不写 item/audit。
- `actor=ai` 且 `aiWritePolicy=auto_apply`：直接写 item 并写 `audit/**`（`policy=auto_apply`）。
- AI 删除：`manual_each` 下返回 409 `SCHEDULE_APPROVAL_REQUIRED`（不删、不建 proposal，v1 不扩 delete proposal 操作）；`auto_apply` 下删除并广播事件（沿用既有 delete 不写 audit 的语义，不新增 audit 动作）。
- proposal 新增 `rejectProposalOperation(root, proposalId, operationId)`（core 加法）：操作置 `rejected`；proposal 状态：全 applied→`applied`，全 rejected→`rejected`，仍有 pending→`pending`，否则 `partially_applied`；不写 audit。

## 3. 内部 Schedule API 清单

**位置与连接**（实测当前架构）：

- Node 服务端：schedule-workbench 现有 Next API（`web/app/api/**`，已跑在 3210），核心函数只在 `packages/core/src/application/schedule-service.ts`。本文所有路径以 workbench 为源；**既有路由响应体不变**。
- 壳访问：`minihns web` 同源暴露 `/api/schedule/*`，由 `src/mini_harness/cli/host.py` 实现 `/schedule/*` 代理（web 剥 `/api` 前缀后转发）到 `${MINIHNS_SCHEDULE_URL}/api/*`；沿用现有 Host/Origin/Bearer 校验，SSE 原始流转发不缓冲。
- Python 工具：host 内 `httpx`（`trust_env=False`，不读环境代理，遵循 ADR-0006/`--proxy` 规则）直连 `MINIHNS_SCHEDULE_URL`；默认 `http://127.0.0.1:3210`；v1 只接受 loopback（`127.0.0.1`/`localhost`/`::1`），无鉴权、不对外暴露。
- 时间/版本：每个响应（含既有路由）新增响应头 `X-Schedule-Epoch`、`X-Schedule-Revision`，**不改 JSON 体**；SSE 与错误详情复用同一对值。

**既有路由（复用；不改语义）**

| 方法与路径 | 用途 | 本契约的加法 |
| --- | --- | --- |
| `GET /api/state` | 全量快照：`workspace/today/rangeStart/rangeEnd/projects/items/stages/activeTimer` | 响应头 epoch/revision |
| `GET /api/items/{id}` | 取单条 item（新增 GET，放在既有 `items/[id]/route.ts`） | 返回 `{item}`；404 `SCHEDULE_ITEM_NOT_FOUND`；响应头 |
| `POST /api/items` | 新建 item | `X-Schedule-Actor: ai` 时走 `putItem(...,"ai",...)`；`expectedVersion` 不适用于创建；响应见下 |
| `PUT /api/items/{id}` | 部分更新（字段规则沿用现有合并逻辑，含 `refTaskId` 传入/清空） | 可选 `expectedVersion`；`X-Schedule-Actor: ai`；响应头/202 |
| `DELETE /api/items/{id}` | 删除 item | 可选查询 `expectedVersion`；`X-Schedule-Actor: ai` 时按 §2 AI 删除策略；人类请求仍返回 204 空体 |
| `POST/PUT/DELETE /api/projects...` | 项目 CRUD | 仅发 SSE + 响应头；JSON 不变 |
| `POST/PUT/DELETE /api/stages...` | 阶段 CRUD | 同上 |
| `POST /api/timer/{start,pause,resume,stop}` | 计时与回写 | 同上；停止时先发 item 更新事件再发 timer 事件 |
| `PATCH /api/workspace` | `dailyCapacityMinutes`/`weekStart`/`enableTeam`/`memberName` | 允许 `aiWritePolicy: "manual_each" \| "auto_apply"`（调用既有 `setAiWritePolicy`）；仅发 SSE/响应头。**适配层口径（11 契约 §2／§9.1、ADR-0082 P6 已裁）：`aiWritePolicy` 不开放改写**（带该字段即忽略；仅带 `aiWritePolicy` 回 400 `SCHEDULE_INVALID_INPUT` 且零写入）；**未传 `memberName` 且开启团队维度时给 `"Member"`**（不追随冻结源「我」，有意为之）；多字段按 `dailyCapacityMinutes → weekStart → enableTeam` 顺序各推进一次 revision（11 契约 §2.1／§9.1） |
| `GET /api/export`、`POST /api/import` | 导出/导入 | 导入后发 `schedule/changed`（entity=workspace、reason=import、`requiresResync: true`） |

**新增路由**

| 方法与路径 | 请求 | 成功响应 | 错误 |
| --- | --- | --- | --- |
| `GET /api/events` | 头 `Accept: text/event-stream`；可选 `Last-Event-ID: <epoch>:<revision>` | `200 text/event-stream`；帧见下 | 503 `SCHEDULE_UNAVAILABLE` |
| `GET /api/proposals?state=pending` | 查询 `state=pending`（省略=全部） | `200 {proposals: Proposal[]}` | 400 `SCHEDULE_INVALID_ARGUMENT` |
| `POST /api/proposals/{proposalId}/operations/{operationId}/approve` | 无体 | `200 {proposalId, operationId, item: ScheduleItem, proposal: Proposal}` | 404/409，见错误表 |
| `POST /api/proposals/{proposalId}/operations/{operationId}/reject` | 无体 | `200 {proposalId, operationId, item: null, proposal: Proposal}` | 404/409 |

> **口径（2027-01-02 07:32 用户裁，F7）**：上表 proposals 三行在 workbench 与适配进程上**都不存在**（11 契约 §2「不启用」已裁）。适配进程不暴露它们，mini 侧工具也不再请求（`includePending` 已移除）。本表保留为 workbench 侧历史设计的记载，不得据此认为适配进程会暴露该路由。

**AI 写路由响应（既有路由按头分支）**

- `POST /api/items` + `X-Schedule-Actor: ai`：applied→`201 {status:"applied", item}`；pending→`202 {status:"pending", item, proposalId, operationId}`；人类无头仍 `201 {item}`。
- `PUT /api/items/{id}` + `X-Schedule-Actor: ai`：applied→`200 {status:"applied", item}`；pending→`202 {status:"pending", item, proposalId, operationId}`；人类无头仍 `200 {item}`。
- `DELETE /api/items/{id}` + `X-Schedule-Actor: ai`：`auto_apply`→`200 {deleted:true, id}`；`manual_each`→409；人类无头仍 `204`。
- `expectedVersion`：PUT 放 JSON 体、DELETE 放查询参数（正整数）；匹配 `existing.version` 才写；不匹配→409 `SCHEDULE_VERSION_CONFLICT`，不落盘不写 audit、不推进 revision。省略时保持现有 last-write-wins 语义（旧 UI 不变）。
- **适配层已实现（2027-01-02，`schedule-adapter-cas` change；人审 D-1…D-7）**：适配进程按本条执行 CAS——带 `expectedVersion` 的 `PUT`／`DELETE` 与目标 item 当前 `version` 不等时回 **409 `SCHEDULE_VERSION_CONFLICT`**（`details={expectedVersion,actualVersion}`、`field="expectedVersion"`、`retryable=false`），**不落盘、不写 audit、不推进 revision、不发 SSE `schedule/changed`**；省略即 LWW（零回归）；`expectedVersion` 非法（非正整数）回 400、零写入；创建态 `POST /api/items` 带 `expectedVersion` 回 400、零写入（不静默忽略）。落点＝**core 副本补丁 P8**（比较与写落在 core 的 per-root 串行队列内，原子）。
- **词不一致（不在本 change 范围，另记）**：本契约 400 用 `SCHEDULE_INVALID_ARGUMENT`，适配层用 `SCHEDULE_INVALID_INPUT`（11 契约 §9.1 已钉适配层口径）；本 change 不统一这两个词，只在适配层按 `SCHEDULE_INVALID_INPUT` 回。

**SSE 语义**

- 连接即发：
  - `event: schedule/ready`，`data: {"type":"schedule/ready","epoch":"<uuid>","revision":0}`，`id: <epoch>:<revision>`。
  - 重连带 `Last-Event-ID`：同 epoch 且在 256 帧环形缓冲内→按序重放缺失的 `schedule/changed`（`revision > last`）再转直播；epoch 不同或已越出缓冲→发 `event: schedule/resync`，`data: {"type":"schedule/resync","epoch":"<uuid>","revision":N,"reason":"epoch_mismatch"|"buffer_overflow"}`；客户端收到后重拉 `GET /api/state`。
  - 心跳：每 15s 注释帧 `: ping\n\n`；建议 `retry: 3000`。
- `epoch`：workbench 进程启动时生成一次（UUID）；进程重启即变化；**SSE 不持久化、不是真相**，真相是工作区文件与 `GET /api/state`。
- `revision`：每个 epoch 内从 0 开始，**每提交一次状态变更恰好 +1**；校验失败、版本冲突、未产生写入的请求不推进；proposal 创建属于已提交状态变更，推进 1；所有成功写入返回响应头当前 revision；事件 `id` 与 data 的 revision 一致。客户端按 `revision` 去重/顺序应用，遇不连续或 epoch 变化即 `GET /api/state` 重同步。
- `event: schedule/changed` 固定载荷：

```json
{
  "type": "schedule/changed",
  "epoch": "8b1c5e0e-4b7a-4c55-9c1e-2f0d9d2f6a10",
  "revision": 17,
  "at": "2026-12-28T09:12:33.123Z",
  "actor": "human",
  "entity": "item",
  "action": "updated",
  "id": "T03",
  "version": 4,
  "reason": "human_direct",
  "proposalId": null,
  "operationId": null,
  "item": { "id": "T03", "schemaVersion": 1, "version": 4 },
  "requiresResync": false
}
```

  - 字段：`entity ∈ {item,project,stage,workspace,timer,proposal}`；`action ∈ {created,updated,deleted}`；`id` 为该实体 id（proposal 事件为 proposalId）；`version` 为变更后版本（删除为 null）；快照字段按 entity 只填对应一个：`item`/`project`/`stage`/`workspace`/`activeTimer`（timer）/`proposal`，其余省略；删除时快照为 null；`reason ∈ {human_direct, ai_auto_apply, ai_proposal_created, ai_proposal_applied, ai_proposal_rejected, timer_credit, import, cascade_cleanup}`。
  - 触发点：item 创建/更新/删除（含 AI 应用/批准/计时回写/项目删除级联）；project/stage 增删改；workspace PATCH/成员/导入；timer 开始/暂停/继续/停止；proposal 创建/批准/拒绝。一次请求改多个实体按落盘顺序逐实体发事件、逐次 +1（如 approve：先 item，后 proposal；timer stop：先 item，后 timer）；导入发一条 workspace 事件并置 `requiresResync: true`。
  - 边界：只覆盖**同一 workbench 服务进程内经 HTTP API 的写**；CLI/进程外直接改文件不广播，客户端重连/重拉即一致。

**结构化错误返回**

既有路由的 `{"error": "..."}` 字符串保留（旧 UI 依赖）；同时追加 `errorDetail`：

```json
{
  "error": "item not found",
  "errorDetail": {
    "code": "SCHEDULE_ITEM_NOT_FOUND",
    "detail": "item not found",
    "retryable": false,
    "field": "id",
    "details": {},
    "epoch": "8b1c...",
    "revision": 17
  }
}
```

| HTTP | code | retryable | 触发 |
| --- | --- | --- | --- |
| 400 | `SCHEDULE_INVALID_ARGUMENT` | false | 校验失败/非法 id/非法 actor/非法 `expectedVersion`；`field` 指明字段 |
| 404 | `SCHEDULE_ITEM_NOT_FOUND` / `SCHEDULE_PROPOSAL_NOT_FOUND` / `SCHEDULE_OPERATION_NOT_FOUND` | false | 资源不存在 |
| 409 | `SCHEDULE_VERSION_CONFLICT` | false | `expectedVersion`/proposal baseVersion 冲突；`details={expectedVersion,actualVersion}`（proposal 用 `baseVersion`/`currentVersion`）。**适配层已实现（2027-01-02 CAS change）：带 `expectedVersion` 的 items 写与目标 item 当前 `version` 不等即回本行，零写入、不推进 revision** |
| 409 | `SCHEDULE_OPERATION_NOT_PENDING` | false | 批准/拒绝非 pending 操作 |
| 409 | `SCHEDULE_APPROVAL_REQUIRED` | false | AI 删除撞上 `manual_each` |
| 409 | `SCHEDULE_PROJECT_DUPLICATE` | false | 既有项目重名/重 id（原 409 字符串保留） |
| 409 | `SCHEDULE_UNDO_FAILED` | false | `POST /undo` 逆写中途失败（停在中间态，不自动回滚；11 契约 §4／§9.1 第 2 条） |
| 409 | `SCHEDULE_REDO_FAILED` | false | `POST /redo` 逆写中途失败（同上） |
| 503 | `SCHEDULE_UNAVAILABLE` | true | workbench 不可达/SSE 上游断开 |
| 500 | `SCHEDULE_INTERNAL` | false | 未预期错误（不泄露路径） |

## 4. `schedule_*` 工具 JSON Schema 与错误返回

**注册与客户端约定**

- Python 模块：新建 `src/mini_harness/tools/schedule_tools.py`，导出 `schedule_tool_definitions() -> list[ToolDefinition]`，在 `src/mini_harness/config/assembly.py` 默认工具表注册（与 file/bash 等并列；无新 capability，不区分入口）。
- 客户端：`httpx.AsyncClient(trust_env=False, timeout=Timeout(connect=2, read=10, write=5, pool=2))`；base 取 `MINIHNS_SCHEDULE_URL`（默认 `http://127.0.0.1:3210`，只接受 loopback）；写工具带 `X-Schedule-Actor: ai`，`additionalProperties: false`；工具 schema **不含** `model/tier`（对齐 D4），不新增框架/依赖。
- 并发/围栏：读工具 `mutates=False`、`concurrency="parallel"`；写工具 `mutates=True`（走既有审批/围栏策略，不加旁路；workbench 的 `aiWritePolicy` 独立生效）；`requires_network=False`（本地 loopback 服务，非外网出口）。
- 工具结果：始终返回 `ToolResult`（失败也是结果，不抛异常）；成功 `outcome="OK"`，`content` 为单段 JSON。API 业务/4xx 错误 `outcome="TOOL_IO_FAILED"`（本地参数校验仍由既有管线给 `TOOL_ARGS_INVALID`）；连接/超时/5xx `outcome="NETWORK_ERROR"`（若管线无该词，用 `TOOL_IO_FAILED` 但 content 保留代码）；`content` 结构：

```json
{"ok": false, "tool": "schedule_update_item", "error": {"code": "SCHEDULE_VERSION_CONFLICT", "detail": "version conflict for T03: expected 2, found 3", "retryable": false, "field": "expectedVersion", "details": {"expectedVersion": 2, "actualVersion": 3}, "epoch": "8b1c...", "revision": 17}}
```

- 成功 `content`：
  - 写：`{"ok":true,"tool":"schedule_create_item","status":"applied"|"pending","epoch":"...","revision":N,"item":{...},"proposalId":"...","operationId":"..."}`（pending 时带后两项；pending **不是错误**）。
  - 读：`{"ok":true,"tool":"schedule_get_state","epoch":"...","revision":N,"state":{...}}` / `{"ok":true,"tool":"schedule_list_items","epoch":"...","revision":N,"items":[...]}` / `{"ok":true,"tool":"schedule_get_item","epoch":"...","revision":N,"item":{...}}`。（`pendingProposals` 与 `includePending` 已移除，见下方 §4 `schedule_get_state`。）

**六个工具（`schedule_get_state` / `schedule_list_items` / `schedule_get_item` / `schedule_create_item` / `schedule_update_item` / `schedule_delete_item`）**

1. `schedule_get_state`

```json
{"type":"object","properties":{},"additionalProperties":false}
```

调用 canonical `GET /api/state`（壳侧经代理映射为 `/api/schedule/state`）。返回 `state` 即现有 state 体；`epoch/revision` 取自响应头。

**口径（2027-01-02 07:32 用户裁，本轮实现落地）**：

1. **canonical 上游路径 = `/api/*`**：本契约 §4 的工具调用路径（`/api/state`、`/api/items` …）就是上游服务应暴露的路径。适配进程**同时暴露 `/api/*` 与 `/schedule/*`**：两条前缀剥前缀后落同一张路由表（同一份实现），端点集合不随前缀变化；旧的 `/schedule/*` 不废弃、不回归。
2. **`includePending` 已移除**：`/api/proposals` 这条路由在 workbench 与适配进程上都不存在，`schedule_get_state` 不再接受 `includePending` 入参，也不再请求 `/api/proposals`、不再回填 `pendingProposals`。协议面减法，工具契约描述同步改写。

2. `schedule_list_items`（过滤在工具侧对 state 内存过滤，排序：`plainDate` 空值最后，然后 `plainDate`、`startsAt`、`id` 升序；`limit` 默认 100）

```json
{"type":"object","properties":{"projectId":{"type":["string","null"],"description":"按项目过滤；null 表示仅 null 项目"},"kind":{"type":"string","enum":["milestone","task","time_block"]},"status":{"type":"string","enum":["planned","in_progress","done"]},"stageId":{"type":["string","null"]},"assigneeId":{"type":["string","null"]},"dateFrom":{"type":"string","format":"date"},"dateTo":{"type":"string","format":"date"},"includeUndated":{"type":"boolean","default":true},"includeReview":{"type":"boolean","default":true,"description":"false 排除 refTaskId 非空的验收块"},"limit":{"type":"integer","minimum":1,"maximum":200,"default":100}},"additionalProperties":false}
```

3. `schedule_get_item`

```json
{"type":"object","properties":{"id":{"type":"string","pattern":"^[A-Za-z0-9][A-Za-z0-9_-]*$"}},"required":["id"],"additionalProperties":false}
```

4. `schedule_create_item`

```json
{"type":"object","properties":{"id":{"type":"string","pattern":"^[A-Za-z0-9][A-Za-z0-9_-]*$"},"title":{"type":"string","minLength":1,"maxLength":80},"kind":{"type":"string","enum":["milestone","task","time_block"]},"projectId":{"type":"string","pattern":"^[A-Za-z0-9][A-Za-z0-9_-]*$"},"plainDate":{"type":["string","null"],"format":"date"},"endsDate":{"type":["string","null"],"format":"date"},"startsAt":{"type":["string","null"],"pattern":"^([01][0-9]|2[0-3]):[0-5][0-9]$"},"endsAt":{"type":["string","null"],"pattern":"^(([01][0-9]|2[0-3]):[0-5][0-9]|24:00)$"},"stageId":{"type":["string","null"]},"status":{"type":"string","enum":["planned","in_progress","done"]},"estimatedMinutes":{"type":"integer","minimum":0},"timelineRank":{"type":["string","null"]},"assigneeId":{"type":["string","null"]},"refTaskId":{"type":["string","null"],"pattern":"^[A-Za-z0-9][A-Za-z0-9_-]*$"}},"required":["title","kind","projectId"],"additionalProperties":false}
```

调用 canonical `POST /api/items`（壳侧代理路径 `/api/schedule/items`），头 `X-Schedule-Actor: ai`。

5. `schedule_update_item`（部分更新；显式 `null` 清空可清字段，省略=保留；字段规则沿用现有 PUT）

```json
{"type":"object","properties":{"id":{"type":"string","pattern":"^[A-Za-z0-9][A-Za-z0-9_-]*$"},"expectedVersion":{"type":"integer","minimum":1},"title":{"type":"string","minLength":1,"maxLength":80},"kind":{"type":"string","enum":["milestone","task","time_block"]},"status":{"type":"string","enum":["planned","in_progress","done"]},"projectId":{"type":"string","pattern":"^[A-Za-z0-9][A-Za-z0-9_-]*$"},"stageId":{"type":["string","null"]},"plainDate":{"type":["string","null"],"format":"date"},"endsDate":{"type":["string","null"],"format":"date"},"startsAt":{"type":["string","null"]},"endsAt":{"type":["string","null"]},"estimatedMinutes":{"type":["integer","null"],"minimum":0},"timelineRank":{"type":["string","null"]},"assigneeId":{"type":["string","null"]},"refTaskId":{"type":["string","null"],"pattern":"^[A-Za-z0-9][A-Za-z0-9_-]*$"}},"required":["id"],"additionalProperties":false}
```

调用 canonical `PUT /api/items/{id}`（壳侧代理 `/api/schedule/items/{id}`），头 `X-Schedule-Actor: ai`，`expectedVersion` 入 JSON 体。

6. `schedule_delete_item`

```json
{"type":"object","properties":{"id":{"type":"string","pattern":"^[A-Za-z0-9][A-Za-z0-9_-]*$"},"expectedVersion":{"type":"integer","minimum":1}},"required":["id"],"additionalProperties":false}
```

调用 canonical `DELETE /api/items/{id}?expectedVersion=N`（若给；壳侧代理 `/api/schedule/items/{id}`），头 `X-Schedule-Actor: ai`。`manual_each` 返回 `SCHEDULE_APPROVAL_REQUIRED`；模型应转告人去 UI 确认，不自造删除。

## 5. 壳连接点（右栏日程栏 / 主区引用处）

**既有文件改动（measured 位置）**

| 位置 | 改动 |
| --- | --- |
| `shell/src/runtime/prefs.ts:11` | `RightRailTab` 并集加入 `"schedule"`；`TABS` 数组加入 `"schedule"`；`isTab` 已能兜住旧 localStorage 无效值（旧值回退默认，不改默认 tab） |
| `shell/src/components/RightRail.tsx:13` | `TAB_LABELS` 加 `schedule: "日程"`；tab body 渲染 `<SchedulePane />`；复用既有 tab 按钮/宽度拖拽，不新增展开控件 |
| `shell/src/components/SessionSidebar.tsx` | 会话分组上方新增一行「日程」（复用现有 `Icon`/行样式；如缺图标在 `icons.tsx` 加一个 path，不加依赖）；点击调用 `openSchedule()` 并收起移动端侧栏 |
| `shell/src/App.tsx:475-573` | 主区分支：`ScheduleMain` 打开时渲染日程助手（复用会话画布/输入框/顶部栏组件），否则保持现有 portal/SessionCanvas；不隐藏/不重排既有组件语义；**换皮不换能力**：文档上传、附件、图片、`@` 引用、审批问答、子代理目录等既有入口一律保留，不得删除或禁用 |
| `shell/src/runtime/http.ts` / `runtime/sse.ts` | 复用 `request`（自带 `/api` 前缀与 Bearer）与 `readSse`；不新建 fetch 封装、不加第二 token |
| `src/mini_harness/cli/host.py` | 同源 `/schedule/*` 代理到 `MINIHNS_SCHEDULE_URL/api/*`（web 剥 `/api` 前缀后转发；保留现有 Host/Origin/Bearer 守卫；SSE 用流式响应转发，不聚包；路径解码后拒绝 `..` 越界；上游不可达 503 `SCHEDULE_UNAVAILABLE`，地址/端口无效 400 `SCHEDULE_INVALID_ARGUMENT`） |

**新增文件（壳）**

- `shell/src/runtime/schedule.ts`：经 `request` 调 `/schedule/*`；读 `X-Schedule-Epoch`/`X-Schedule-Revision`；`subscribeScheduleEvents({lastEventId, signal, onReady, onChanged, onResync})` 用 `readSse` 解析 `/api/schedule/events`。
- `shell/src/stores/schedule.ts`（zustand，独立于巨大的 `stores/app.ts`）：保存 `{open, assistantSessionId, epoch, revision, workspace, today, rangeStart, rangeEnd, projects, items, stages, activeTimer, pendingProposals, selectedId, view, calMode, scope}`；reducer 按 revision 去重；`schedule/ready`/`schedule/resync` 或 epoch 变化 → 重拉 state；写操作后用响应头/revision 更新。
- `shell/src/components/schedule/`：`ScheduleMain.tsx`（日程助手）、`SchedulePane.tsx`（右栏紧凑面板）、`MatrixView.tsx`、`CalendarView.tsx`（月/周/时间线）、`GanttView.tsx`、`TableView.tsx`、`BoardView.tsx`、`Inspector.tsx`、`Inbox.tsx`、`PendingProposals.tsx`（仅批准/拒绝，接 `manual_each`）。

**主区引用处与关联规则**

- **日程助手**：主区不是新协议/新实体——首次从侧栏进入时用现有 `POST /api/sessions` 建一个普通会话并在 prefs 记录 `assistantSessionId`（下次复用）；复用 `SessionCanvas`/`Composer`/`SessionTopBar` 与现有会话流；模型通过 `schedule_*` 工具读写 Schedule API；不新增 durable 事件、不把 schedule 数据塞进日志；不移植原型的 `runSchedAi` 规则与静态模型 chip。
- **任务 ↔ 日程关联**：任务卡日期/时段取 `items` 中 `id === task.id` 的日程项；验收块取 `items` 中 `refTaskId === task.id` 的项（UI 标 ✦）；任务/团队成员等字段只读自 mini-harness 投影，不写回 Schedule item。
- **跳转**：点击任务卡/周报/日程卡中的日程引用 → `openRightRail("schedule")` + `selectScheduleItem(id)` + `inspectorOpen`（即原型 5069–5079 行为）；不新增页面或路由。
- **待确认 proposal**：`manual_each` 下 `schedule_*` 新建/更新返回 pending；右栏日程面板的收件箱/待确认区列出 `pendingProposals`，提供批准/拒绝（`POST /api/proposals/.../approve|reject`）；批准/拒绝后由 SSE 更新；除这两个动作外不加额外文案/控件。
- **主区日程卡**：Lead 会话中的日程卡读 `items`/`pendingProposals` 展示改期/撤销/定位；动作写 Schedule API（或批准 proposal），不新增 durable 事件类型。

## 6. 验收与测试计划

**测试分层与门禁**

- Node/core（schedule-workbench）：`pnpm run test`、`pnpm run typecheck`、`pnpm --filter web run typecheck`；E2E 只在需要时跑 `pnpm --filter web exec playwright test e2e/<spec>`，遵守 3210 只看、3211 用完释放、`SCHEDULE_WORKBENCH_ROOT` 独立根。
- Python（mini-harness）：四道门禁 `uv run ruff format --diff src tests && uv run ruff check src tests && uv run mypy --strict src && uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine && uv run coverage report --fail-under=94 --show-missing`；工具单测用 `httpx.MockTransport`（沿用 provider 测法，不发真网络）。
- 壳（mini-harness）：`cd shell && npx tsc --noEmit && npx vitest run --reporter=basic`；集成/截图跑独立 Playwright 配置（不改进默认门禁的 19411/19421 与 workbench 3210/3211 端口；建议 workbench 用 19451 + 独立临时 `SCHEDULE_WORKBENCH_ROOT`）。
- 证据标注沿用仓库口径：只认命令输出；每条 acceptance 写进任务/验收记录。

**关键判据（钉值，不钉形状）**

| 编号 | 层 | 场景与钉值 |
| --- | --- | --- |
| API-1 | Node | 旧工作区（无 `refTaskId`）经 `itemSchema` 解析/序列化后字段逐项相等，`schemaVersion===1`；带 `refTaskId:"T01"` 创建→回读同值；非法 `refTaskId:"../x"` → 400 `SCHEDULE_INVALID_ARGUMENT` |
| API-2 | Node | `POST /api/items` 无 `X-Schedule-Actor` 仍 201 `{item}` 且无 proposal 文件；带 `X-Schedule-Actor: ai` + `manual_each` → 202 `{status:"pending",proposalId,operationId}`，`/api/state` items 数不变、items 目录无该文件、audit 数不变；`/api/proposals?state=pending` 含该 operation |
| API-3 | Node | approve 后：items/<id>.json 存在且 `version===1`；proposal 状态 `applied`、operation `applied`；audit 新增 1 份且 `actor==="ai"`、`policy==="manual_each"`、`before===null`、`after.version===1`；SSE 依次收到 item created（reason `ai_proposal_applied`）与 proposal updated 两帧，revision 各 +1 |
| API-4 | Node | reject 后：item 文件不存在、audit 数不变、operation `rejected`、单操作 proposal 状态 `rejected`；混合 2 操作（1 applied + 1 rejected）状态 `partially_applied` |
| API-5 | Node | `aiWritePolicy=auto_apply` 下 AI create → 201 `{status:"applied"}`、audit 1 份 `policy==="auto_apply"`；AI delete manual_each → 409 `SCHEDULE_APPROVAL_REQUIRED` 且 item 仍在；auto_apply → 200 `{deleted:true}` 且 item 文件消失；人类 DELETE 仍 204 空体 |
| API-6 | Node | 带 `expectedVersion` 但过期：PUT/DELETE 均 409 `SCHEDULE_VERSION_CONFLICT`，`details={expectedVersion,actualVersion}`；item 文件字节不变、audit 数不变、revision 不前进 |
| API-7 | Node | `PATCH /api/workspace {aiWritePolicy:"auto_apply"}` → 200 `{workspace}` 且 version+1；非法值 400 且 workspace 字节不变；既有 `dailyCapacityMinutes` 判据不回归 |
| API-8 | Node | SSE：连接收 `schedule/ready`（epoch 非空、revision 整数）；连续 3 次写收 3 帧 revision 严格 +1、`id==="<epoch>:<rev>"`；断开后以 `Last-Event-ID` 重连同 epoch 补齐；旧 epoch → `schedule/resync`；心跳 `: ping` 存在；响应头 `content-type: text/event-stream` |
| API-9 | Node | 既有写路径 pin `tests/harness/board-move-write-paths.test.ts` 的 `putItem` 调用者集合**不变**（新增路由不调 `putItem`，仅既有 items 路由按头调）；既有 002 截图 PNG 字节不变 |
| TOOL-1 | Python | 工具 schema 快照与 §4 逐字段一致（`additionalProperties:false`，无 `model/tier`）；6 个工具名固定；`mutates`/并发类别符合 §4 |
| TOOL-2 | Python | `schedule_create_item` 遇 manual_each 202 → `outcome==="OK"`、content `{ok:true,status:"pending",proposalId,...}`；`schedule_update_item` 409 → `outcome==="TOOL_IO_FAILED"`、content `{ok:false,error:{code:"SCHEDULE_VERSION_CONFLICT",retryable:false,...}}`；连接拒绝/503 → `outcome==="NETWORK_ERROR"`（或管线等价）、`code==="SCHEDULE_UNAVAILABLE"`、`retryable:true` |
| TOOL-3 | Python | `trust_env=False`：设 `HTTP_PROXY=http://127.0.0.1:1` 仍只连 `MINIHNS_SCHEDULE_URL`；非 loopback base 在装配/调用前拒绝为 `SCHEDULE_INVALID_ARGUMENT` |
| WEB-1 | Python | `minihns web` 代理：带 Bearer 的 `/api/schedule/state` 返回 workbench state；无 Bearer 401（沿用既有）；上游停机 503 `SCHEDULE_UNAVAILABLE`；SSE 帧按原样流式转发（不缓冲，首个 `schedule/ready` 在连接后立即到达） |
| SHELL-1 | Shell | prefs 旧值（无 schedule）正常加载且默认 tab 不变；点击侧栏「日程」→ 主区日程助手、右栏 `schedule` tab 激活；点击会话返回会话视图；right rail tab 刷新后保持 |
| SHELL-2 | Shell | 用 fixture state：矩阵渲染 `rangeStart` 起 28 天、5 个视图可切换、表格只读且行可选、检查器编辑标题发出 `PUT /api/schedule/items/<id>` 带 `expectedVersion`；review 项显示 ✦；`manual_each` pending 出现批准/拒绝两动作 |
| SHELL-3 | Shell | SSE 到达 `schedule/changed` 更新选中项；revision 跳号/epoch 变化触发 `GET /api/schedule/state` 重拉；API 409 显示错误且不静默覆盖本地编辑 |
| SHOT-1 | Shell/行 | 独立 Playwright 配置：启动隔离 workbench（独立 root，`SCHEDULE_WORKBENCH_TODAY=2026-12-25`），1440×900 截图右栏矩阵/日历/甘特/表格/看板 + 主区日程助手 + pending 批准；截图存 `docs/verification/schedule-fusion-screenshots/`；与原型逐模块对照表填全（含「无多余控件/文案」检查）；不触碰 002 基线 PNG |

**验证顺序**：mock 四道门禁 → 真 workbench 进程跑 API/SSE 判据 → 壳单测 + 隔离 E2E 截图 → 独立验收（新会话、只读、实跑命令）→ UAT/变异/Learning Gate 按各 change 收尾。

## 7. 三支可并行任务拆分（每 PR ≤400 改动行且 ≤20 文件）

> 行数均为 `guess`，开工前以 `git diff --shortstat` 实测；超限继续拆 PR，不申请豁免。三支开 draft PR，branch 只推远端，不自行合并/不改 main。

| 支 | 仓库 / 建议分支（base） | 改动白名单 | 交付 | 验收标准（命令 + 判据） | 预估行数 / PR | 依赖 |
| --- | --- | --- | --- | --- | --- | --- |
| **A 前端壳接入** | mini-harness / `feat/shell-schedule-fusion`（base `exp/agent-team-0.1.5`） | `shell/src/runtime/prefs.ts`、`shell/src/runtime/schedule.ts`（新）、`shell/src/stores/schedule.ts`（新）、`shell/src/components/RightRail.tsx`、`shell/src/components/SessionSidebar.tsx`、`shell/src/App.tsx`、`shell/src/components/schedule/**`（新）、`shell/src/components/icons.tsx`（仅缺图标时）、`shell/tests/schedule-*.test.*`（新） | **A1** 入口+右栏 `schedule` tab+主区日程助手壳+矩阵/表格/检查器只读+SSE 客户端/store；**A2** 日历（月/周/时间线）/甘特/看板+收件箱/待确认批准+检查器写入+计时/撤销/任务跳日程 | `cd shell && npx tsc --noEmit && npx vitest run --reporter=basic` 退出码 0；A1 覆盖 SHELL-1、SHELL-3 单测；A2 覆盖 SHELL-2、SHELL-4、SHELL-5 单测；SHELL-6/7 为既有能力复用回归（C 跑）；SHELL-8 另开 W1 小 PR；不新增原型外文案/控件；默认门禁 E2E 不回归（A 不改 e2e） | A1 ~360 行 / 12 文件；A2 ~380 行 / 10 文件 | 契约（本文）即可开工；真实联调等 B2；A2 依赖 A1 合并 |
| **B Schedule API+SSE+工具** | schedule-workbench / `feat/schedule-api-sse`（base `trial/agent-rd`）+ mini-harness / `feat/schedule-tools-proxy`（base `exp/agent-team-0.1.5`） | **B1a**（workbench）：`packages/core/src/domain/item.ts`、`packages/core/src/domain/proposal.ts`（如需类型）、`packages/core/src/application/schedule-service.ts`、`packages/core/src/application/schedule-events.ts`（新）、`packages/core/src/index.ts`、`tests/core/**`；**B1b**（workbench）：`web/app/api/items/route.ts`、`web/app/api/items/[id]/route.ts`、`web/app/api/events/route.ts`（新）、`web/app/api/proposals/**`（新）、`web/app/api/workspace/route.ts`、`web/app/api/state/route.ts`（仅头）、`tests/web/**`、`tests/harness/**`；**B2**（mini-harness）：`src/mini_harness/tools/schedule_tools.py`（新）、`src/mini_harness/config/assembly.py`、`src/mini_harness/cli/host.py`、`src/mini_harness/cli/web.py`、`tests/test_schedule_tools.py`（新）、`tests/test_cli_config.py`、`tests/test_cli_run.py`、`tests/test_session_assembly.py`、`tests/test_tool_registry.py` | **B1a** `refTaskId` 可选字段、reject 操作、epoch/revision 事件总线与各写点广播、core 测试；**B1b** AI 头/expectedVersion/GET item/SSE/提案/`aiWritePolicy` PATCH/错误详情/路由测试；**B2** httpx 客户端+6 工具+结构化错误+host proxy 与流式 SSE | workbench：`pnpm run test && pnpm run typecheck` 退出码 0，覆盖 API-1–API-9；mini-harness：四道门禁退出码 0，覆盖 TOOL-1–TOOL-3、WEB-1；既有写路径 pin 不变（不新增 `putItem` 调用者） | B1a ~260 行 / 7 文件；B1b ~360 行 / 14 文件；B2 ~400 行 / 9 文件（实测 398+2，≤400） | B1a → B1b → B2（同支顺序）；B 不改 `shell/`，与 A 可并行；A 真实联调等 B2 |
| **C 测试与截图自检** | mini-harness / `test/schedule-fusion-verification`（base `exp/agent-team-0.1.5`） | `shell/e2e/playwright.schedule.config.ts`（新，独立端口/隔离 root）、`shell/e2e/schedule-fusion.spec.ts`（新）、`shell/e2e/fixtures/schedule-fusion*`（如需）、`docs/verification/schedule-fusion-screenshots/**`、`docs/verification/schedule-fusion-self-check.md`（新） | 独立 Playwright 配置启动真实 workbench + host/web 代理；全链路脚本（侧栏日程→日程助手→右栏五视图→AI 建/改→pending 批准/拒绝→SSE 同步）；1440×900 截图与逐模块自检表；记录命令/输出/证据标注 | 独立运行 `cd shell && npx playwright test --config=e2e/playwright.schedule.config.ts` 退出码 0；SHOT-1 全项；SHELL-6、SHELL-7 复用回归通过；截图文件存在且非空；自检表每模块有 measured 证据；不触碰 002 基线 PNG、不占用 3210/3211 | ~370 行 / 4 文本文件 + 8 张截图（实测 370 行） | 依赖 B2（proxy/API）与 A2（UI）；可在契约后先写 fixture/骨架，最终截图在 A+B 合并后由独立上下文执行 |

**依赖顺序与并行边界**

1. **契约定稿（本文）** → A1、B1a 可同时开工；写域不重叠（A 只 `shell/src` + `shell/tests`；B1 只 schedule-workbench 仓库；B2 只 mini-harness Python 侧）。
2. **B1a → B1b → B2**（同支内串行；B1a 的 epoch/revision 接口先定，B1b 路由依赖它；B2 依赖 B1b 的 `/api/schedule/*` 与 SSE 形状）。
3. **A1 → A2**（同支内串行；A 用契约 mock 单测，不等 B 运行；真实联调在 B2 后）。
4. **C** 可在契约后先落 fixture/配置骨架；最终判定/截图必须等 A2 + B2 都可用，且由独立上下文执行/判决。
5. 合并顺序建议：B1a/B1b（workbench，draft PR 等人审）→ B2 → A1/A2 → C（证据回填后）；UI 闸门未过前不阻塞 exp。

## 8. 本轮采用的默认决策（固化原 10 项待核）

以下 10 条是起草推荐的**本轮默认值**，A/B/C 按此开工；最终决策摘要可直接引用本表。人审若推翻任一条，按「代价 / 影响」列回退，不阻塞其余条目。

| # | 原待核决策点 | 本轮采用的默认 | 代价 / 影响（接受什么） |
| --- | --- | --- | --- |
| 1 | `refTaskId` 是否作为 item schema 唯一可选加法 | **接受**。`itemBaseSchema` 加可选 `refTaskId?: recordId`；`schemaVersion` 仍 1、无迁移；仅验收块（`time_block` + `refTaskId`）使用；旧 item/工作区原样可读 | 多一个可选字段要进 schema/类型/测试/审计快照；不提供双向强关联；若后续任务 ID 规则变化需兼容。不接受则原型「待验收→排日历」的验收块无法关联任务，需降级为无关联时间块 |
| 2 | AI 删除在 `manual_each` 下的语义 | **409 `SCHEDULE_APPROVAL_REQUIRED` 拒绝**，v1 不扩 delete proposal 操作；`auto_apply` 下直接删（沿用既有 delete 不写 audit） | `manual_each` 下 AI 不能删，只能请人去 UI 删；既有无 audit 的删除语义保留；以后要 AI 删除进审批需扩 proposal/audit schema 并新 ADR |
| 3 | 单日 task/milestone 的 `time` 是否落库 | **不落库**。仅 `time_block`（含验收块）可带 `startsAt`/`endsAt`；单日 task/milestone 的 `time` 不持久化，壳检查器对非 `time_block` 不显示时间输入；AI 带时段建 `time_block` | 原型的 task/milestone 带时钟能力降级；要放宽须改 core `validateTimeRange` 并回归既有时间规则测试；跨天 span 仍按 core 既有规则 |
| 4 | 个人范围与 `personal` 项目 | **保留项目 id `personal`**。壳首次进入日程若缺该项目，经既有 `POST /api/projects` 幂等初始化（标题「个人」），不改 core 默认种子；范围：`mine`=`projectId==='personal'`、`team`=`projectId!=='personal'`、`all`=全部 | workbench 工作区会多一个项目；用户删除后壳会重建；若已有同名/同 id 冲突按既有项目接口报错人工处理（必要时回退展示 `projectId===null`） |
| 5 | 任务 stage 与 workbench `stages` 的关系 | **拆开**。日程看板列用 workspace `stages`（无 `stageId`=未归类）；`waiting/blocked/unassigned` 只存在于任务/团队投影；不改 workbench stage 语义，不把 5 个任务 stage 逐一映射成日程 stage | 日程看板与原型 4 列视觉不同；任务 stage 依赖 Phase 2 B/Phase 3 投影；两类看板列语义不同，UI 需按 §2 标明来源 |
| 6 | `waiting` 任务来源（Phase 3 账本未落前） | **不编造**。仅从现有会话/团队派生投影取 `stage==='waiting'`；没有则不生成验收块（返回空/不置入虚假任务），不造 `waiting` 日程 item | 原型「待验收→自动排 30m 验收块」在账本落地前基本不可用，AI 需明确告知无待验收任务；这是能力降级，不是缺陷 |
| 7 | mini-harness workspace 与 workbench Project 的身份关联 | **v1 不建强关联、不加 `workspaceId`**。日程项目只展示 workbench `title/color`（personal 除外）；壳项目/项目总览按 `projectId` 过滤日程，不做双向同步 | 两个项目的名称/生命周期不自动同步；项目总览跳日程只能按 id 过滤；未来若需强关联要加字段 + 迁移/回填 |
| 8 | 主区日程助手的承载形态 | **普通 mini-harness 会话 + `schedule_*` 工具**。首次从侧栏进入时用现有 `POST /api/sessions` 创建并 prefs 存 `assistantSessionId`；复用 `SessionCanvas/Composer/SessionTopBar`；不新增会话类型、协议、durable 事件，不移植 `runSchedAi` 本地规则 | 会多一个普通根会话（后续可命名/过滤以减轻列表噪声）；能力取决于默认工具集和模型；schedule 工具对所有会话可见；模型不调工具就没有日程动作；写工具可能触发既有审批门 |
| 9 | 旧原型 v10.1/v10.2 的逐行差异 | **以 #222 只读 07 文档口径（v10.2/v10.3、R-UI-19/20）+ workbench/壳源码为基线**；不重建旧 HTML、不猜测精确行 diff；以后若提供旧 HTML 再单独补 diff | §1「基线列」保留 inferred/待核；无法证明相对 v10.2 零回归；用 C 的新截图/自检表补视觉证据；不触碰 #222 分支 |
| 10 | `manual_each` 待确认 proposal 的批准/拒绝入口 | **日程收件箱弹层内最小「待确认」区，仅批准/拒绝两动作**；根会话工具审批继续复用既有 `approval-bar`；v1 不把 schedule pending 合并进通用审批卡。**2026-12-31 补充（ADR-0083 §9.3）：确认卡路径（`mode:'plan'`）下不弹审批条，但仍须有 `approval/*` 落盘记录与凭证消费记录（人在卡上勾选＝批准，审批门凭确认卡凭证返回批准；审批门成立的前提＝人逐行可见待审条目本身 + G0–G2、G4–G5，G3 已取消）** | 同上；确认卡路径的审批留痕见 11 契约 §1／§7.1 与 ADR-0083 §3 |

## 9. 控件↔能力对照与增补清单

**口径**：以 `exp/agent-team-0.1.5@defec11b` 与 schedule-workbench `9d51e01` 实测为锚点；`#222` 只读引用其 07 文档的分波次结论，不触碰分支。状态列只用四种标签：**已有能力** / **契约已覆盖** / **内核未实现** / **待核**（可并列，如「已有能力 + 契约已覆盖」）。规则：**有真实能力支撑的才补控件并列测试点**；没有的标**待补**，不画死交互、不加多余文案。

| 控件 | 已有能力（代码锚点） | 状态 / 契约覆盖 | 本轮处理（补控件 + 测试点 / 待补） |
| --- | --- | --- | --- |
| 左栏日程入口 | workbench 已有完整日程视图与写 API：`web/app/prototype/workspace.tsx:2259-2435`（挂载视图/检查器）、`:441` `createHttpScheduleAdapter()`、`web/app/adapters/http-adapter.ts:59`；壳侧栏 `shell/src/components/SessionSidebar.tsx:236-281`（新会话/工作区行）与 `App.tsx:475-573`（主区分支），**无日程入口** | **已有能力（workbench）+ 契约已覆盖**（§5、A1、SHELL-1） | 补控件：侧栏加一行「日程」（复用现有行样式/Icon，无额外文案）；点击打开日程主视图并切右栏 `schedule`；测试 **SHELL-1** |
| 右栏日程 tab | 壳右栏骨架：`shell/src/runtime/prefs.ts:11`（当前仅 `file/changes/artifact/tool`）、`RightRail.tsx:13-18` `TAB_LABELS`、`:40-75` 标签渲染、`App.tsx:513-563` 右栏布局；workbench 日程面板能力成立（同上一行） | **已有能力 + 契约已覆盖**（§5、A1、SHELL-1/SHELL-2） | 补控件：`RightRailTab` 加 `schedule`、`TAB_LABELS.schedule="日程"`、tab body 渲染 `SchedulePane`；复用现有宽度拖拽/标签按钮，不新增展开控件；测试 **SHELL-1** |
| 五个视图 | workbench 组件实测：`schedule-matrix.tsx:85`、`month-calendar.tsx:247`、`week-agenda.tsx:338`、`timeline-view.tsx:314`、`table-view.tsx:38`、`board-view.tsx:30`；挂载点 `workspace.tsx:2279-2402`；写/读能力同左栏行 | **已有能力 + 契约已覆盖**（§5、A1 矩阵/表格、A2 其余、SHELL-2） | 补控件：五视图切换与原型一致（矩阵/日历月周时间线/甘特/表格/看板）；看板列按 §8-5 用 workspace `stages` + 未归类，不照搬原型 4 列；测试 **SHELL-2 + SHOT-1**；不加原型外视图/文案 |
| 检查器 | workbench 检查器：`inspector.tsx:24`（字段表单）、`workspace.tsx:2423`（挂载）、`workspace.tsx:1820`（提交快照）；核心写入 `schedule-service.ts putItem` 与既有 `PUT /api/items/[id]` | **已有能力 + 契约已覆盖**（§5、A2、SHELL-2/SHELL-3；CAS 由 B1b 补） | 补控件：右栏检查器浮层，字段按 §2 映射；非 `time_block` 不显示时间输入（§8-3）；提交带 `expectedVersion`；测试 **SHELL-2**（编辑/清空字段）与 **SHELL-3**（409 冲突不覆盖） |
| 收件箱 | workbench 未排期收件栏：`inbox.tsx:65 InboxRail`、`workspace.tsx:2259`；核心 `plainDate` 可选（无日期=收件箱）；待确认 proposal 为 B1b 加法（`GET /api/proposals`） | **已有能力 + 契约已覆盖**（§5、§8-10、A2 + B1b、SHELL-2） | 补控件：复用收件箱弹层；最小「待确认」区仅批准/拒绝两动作（§8-10）；展示未排期项与验收块标记；测试 **SHELL-2**（含 pending 批准/拒绝后消失） |
| 撤销 | workbench 客户端快照撤销：`workspace.tsx:433` `undoStack`、`:630` `undo()`（按快照逆写）、`:1820`（检查器逆写）；底层已有 PUT/DELETE，无服务端 undo 端点 | **已有能力 + 契约已覆盖**（§5、A2；新增测试点 **SHELL-4**） | 补控件：仅在日程面板内撤销最近一次本面板写操作（栈深度≥1，沿用 workbench 栈式快照），逆写带 `expectedVersion`；测试 **SHELL-4**（撤销恢复字段；409 冲突不覆盖本地状态）；不新增 undo API/协议 |
| 计时 | workbench 计时条与核心：`timer-bar.tsx:45 TimerBar`、`workspace.tsx:2157`、`workspace.tsx:2432` `onStartTimer`、`inspector.tsx:410`（开始计时按钮）；core `schedule-service.ts` 的 timer 函数与 `/api/timer/{start,pause,resume,stop}`，停止回写 `actualMinutes` | **已有能力 + 契约已覆盖**（§5、A2 + B1b 事件顺序；新增测试点 **SHELL-5**） | 补控件：复用检查器/面板计时条（开始/暂停/继续/停止四动作）；停止后接受 SSE item 先于 timer 更新；测试 **SHELL-5**（start→activeTimer；stop→`actualMinutes` 增加且 `activeTimer=null`）；不新增文案/节奏 |
| 成员气泡引用按钮 | **无**：`shell/src/components/MessageActions.tsx:1-100` 只有复制/跳转/时间/token；`Composer.tsx` 无引用条/`quote_seq`；`06` 卡 5（S3-D）明确**未开工**（`docs/agent-team/06-step3-contract-cards-2026-12-27.md` 卡 5，L415+），无 quote 端点/特征位 | **内核未实现**（依赖 S3-D，未开工）；契约未覆盖 | **待补**：不画引用按钮/引用条/引用块，不加文案；等 S3-D 合入且 `features` 含 `quote`、`depth===0` 后按 #222 07 §4.6 另开壳支，本契约不设测试点 |
| 回执折叠 | 单条回执已发：`session/host.py:683` `notify_lead`、`:705` `member_turn_receipt`；`loop/turn_loop.py:2127` 写 `user/message(source.kind="agent")`；但壳把 agent 消息当人话（`shell/src/core/transcript.ts:237-252`、`interactions.ts:36-44`），回执合并/分组 D-2（`team-receipt-batch`）**未开工**（05 §3.3；#222 07 §5 实测） | **内核未实现**（回执合并 D-2 未开工；现有单条回执≠折叠能力）；契约未覆盖 | **待补**：不画折叠组/不照搬原型 `.receipt-grp`、不加折叠文案；后续 W0 身份纠偏（另立项）只做「agent 不当人话」，折叠等 `team-receipt-batch`；本契约不设测试点 |
| 收件箱 429 提示 | 真实能力已存在：`session/host.py:528-535` 超 `AGENT_INBOX_DEPTH=64` 返回 `TEAM_QUEUE_FULL`（detail 含「收件箱已满 64 条」）；`cli/host.py:830-832` 根会话 429 `SESSION_BUSY`、`:859-860` 成员收件箱满 429 `TEAM_QUEUE_FULL`（#229）；壳错误位 `Composer.tsx:396-398`、`stores/app.ts:972-976` 按 code 分流 `TEAM_QUEUE_FULL`/`SESSION_BUSY`（#226） | **已有能力 + 契约未覆盖**（属成员对话 W1 壳支，不在本日程契约；文案待最终人审）→ 本轮增补 | 补控件（不新增组件/只改现有 `composer-error` 文案判据）：429 `TEAM_QUEUE_FULL` 或 `SESSION_BUSY` + detail 含「收件箱已满」时显示「收件箱队列已满」，普通 `SESSION_BUSY` 显示「上一条还在跑」，保留草稿、不产生乐观气泡；测试 **SHELL-8**；归属：W1 独立小 PR（~25–50 行），不塞进 A/B/C 预算 |
| 模型热切 | **根会话已有**：`Composer.tsx:749-770` `model-select`（含 `model-pending`「待生效」）、`:992-1030` `model-menu`、`stores/app.ts:1000` `switchModel` → 既有 `POST /sessions/{id}/model`（`applies:"next_turn"`）；`shell/e2e/model-switch.spec.ts`（不在默认门禁，独立/UAT 跑）。**成员热切未实现**：`cli/host.py:880-884` `_post_model` 只查根会话；#222 07 §3.3 的 `member-model-hot-swap` 未实施 | **根：已有能力 + 契约已覆盖**（§5 复用现有 Composer，不移植原型静态 chip）；**成员：内核未实现**（待补） | 根会话：不新增控件，日程助手复用现有模型菜单；测试 **SHELL-6**（切模型只调现有端点、显示待生效；不出现原型静态模型 chip；回归现有 `model-switch.spec.ts`）。成员：**待补**，不画成员模型选择/热切角标，等 `member-model-hot-swap` 另立项 |
| 审批卡 | **根会话已有**：`Composer.tsx:434-486` `approval-bar`（批准/拒绝/倒计时）、`core/pending.ts:56-110` `pendingInteractions`（approval/question）；`schedule_*` 写工具按契约 `mutates=True` 走既有审批门。**成员审批上抛未实现**：S3-A 卡 1 未开工（`06` 卡 1；#222 07 §4.5/§6 W4；成员审批在 Lead 页不可见） | **根：已有能力 + 契约已覆盖**（§5、§8-10；复用现有 `approval-bar`）；**成员：内核未实现**（待补） | 根会话：不新增审批卡/文案，测试 **SHELL-7**（`schedule_create_item` 在 approval=ask 下弹既有审批条；批准才写 API，拒绝无写入）。成员：**待补**，不画 `.appr-mini`/成员审批卡，等 S3-A 另开 W4 |

### 9.1 增补测试点（有真实能力支撑，接 §6）

| 测试点 | 归属 | 判据（钉值） |
| --- | --- | --- |
| **SHELL-4 撤销** | A2 | 日程面板完成一次编辑/移动后撤销：逆写请求带当前 `expectedVersion`，界面字段回到写前值；模拟 409 `SCHEDULE_VERSION_CONFLICT` 时本地值不被覆盖且显示既有错误区 |
| **SHELL-5 计时** | A2（C 真服务复核） | 点开始 → 请求 `/api/schedule/timer/start`、`activeTimer` 渲染；停止 → 请求 `/api/schedule/timer/stop`，收到 SSE 后 `activeTimer===null` 且 item `actualMinutes` 增大（精确值由 workbench 核心判据钉） |
| **SHELL-6 模型热切（根）** | C（复用既有） | 日程助手会话点现有模型菜单 → 只调 `POST /sessions/{id}/model`，显示现有「待生效」，保存/刷新后恢复；DOM 无原型静态模型 chip；`shell/e2e/model-switch.spec.ts` 按原配置回归 |
| **SHELL-7 审批卡（根）** | C | approval=ask 下 `schedule_create_item` 触发 `approval/request` 时显示现有 `approval-bar`；批准后 Schedule API 才收到 POST，拒绝后无写请求；无新审批组件/文案。**确认卡路径（`mode:'plan'`，2026-12-31 补充，ADR-0083 §9.3）：不弹审批条，但 `approval/*` 仍须落盘记录与凭证消费记录**（`approval/request` 载荷带 `source: "plan_card"` 等字段，`approval/response` 落盘且 `decision == "APPROVED"`）；确认卡本身按 ADR-0083 §7 呈现，不新增审批组件/文案 |
| **SHELL-8 收件箱 429 提示** | W1 独立小 PR（非 A/B/C） | mock 成员 `POST /messages` 返回 429 `SESSION_BUSY`（detail 含「收件箱已满 64 条」）→ `composer-error` 含「收件箱已满」，draft 保留，不追加乐观消息 |

### 9.2 标待补清单（无内核能力支撑；不画死交互、不加多余文案）

- **成员气泡引用按钮**：依赖 S3-D（卡 5，未开工）与 `features.quote`、`depth===0`；不显示按钮/引用条/引用块，不新增文案。
- **回执折叠**：依赖 D-2 `team-receipt-batch`（未开工）；现有单条回执与 W0 纠偏不构成折叠能力，不渲染 `.receipt-grp`，不加折叠提示。
- **模型热切·成员**：依赖 `member-model-hot-swap`（未实施）；`_post_model` 仅根会话可用，不画成员模型 chip/热切角标，不在日程面板放成员模型控件。
- **审批卡·成员上抛**：依赖 S3-A 卡 1（未开工）；不在 Lead 页画 `.appr-mini`/成员审批卡，不新增审批文案；根会话既有审批卡继续用。
- **其余原型 mock 控件**（阶段/设置伪菜单、导入导出/顺延提示等）：无对应壳能力或已由 workbench 现有 API 承接，按 §1 差异要点不照搬；若后续纳入，另行立契约与测试点，不在本波画死。
