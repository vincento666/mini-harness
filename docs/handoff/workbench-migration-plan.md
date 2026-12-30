# schedule-workbench → sunday（mini-harness 壳）迁移规划

- 日期：2026-12-29
- 角色：架构规划师
- 性质：**只做规划**；不改代码、不建产品分支、不合并。两个仓库工作树保持干净（measured）。
- 冻结源基线：`schedule-workbench` `trial/agent-rd@690eed0`（2026-12-28）；产品源码与 `main@9d51e01`（2026-12-16）一致（measured）。
- sunday 目标基线：`mini-harness` `exp/agent-team-0.1.5@1d6c1b81`（2026-12-29 17:22，含 S8a `2eb14e89`、S9a `1d6c1b81`，measured）。
- 证据标注：`measured` = 本次在仓库/命令实测；`inferred` = 由实测推断；`待核` = 需人确认或本轮未实跑。

---

## 0. 结论先行

1. **取 `trial/agent-rd@690eed0` 作为冻结源基线**。它与 `main@9d51e01` 的差异只在 CI/跨平台 harness 测试/PR 文档（11 文件，+347/−36，measured），`packages/core`、`web/app`、`src`、`tests/core`、`tests/web`、`tests/cli`、`tests/skill` 完全一致；取 690eed0 可同时拿到三端 CI 配置与跨平台测试修正，不需要改 workbench 源码（measured）。
2. **原项目测试基线已实测**：`pnpm run test` = 38 文件 / 260 测试全绿（12.83s）；三个 typecheck 退出码 0。E2E 共 54 个 spec 文件 / 362 个 `test(` 调用，但需 3211 隔离端口 + `.next-e2e` 构建，本轮未跑（待核，命令与配置已核对）。
3. **sunday 现有 S8a/S9a 只是“壳 + 客户端 + 薄视图”**（runtime 118 行、store 119 行、12 个组件共 464 行），数据经 `/api/schedule/*` → host `/schedule/*` 代理到**外部冻结 workbench 的 Node 服务**（默认 `http://127.0.0.1:3210`）。这依赖与“workbench 只作迁移源、不再继续开发/运行”的新方向冲突，迁移后应改为 sunday 自持的 schedule 模块 + 宿主 API，且不依赖 mini-harness 内核（measured）。
4. **关键缺口（measured）**：S8a/S9a 已按 08 契约写了 `expectedVersion`、`GET /items/{id}`、`/proposals`、SSE `/events`、`X-Schedule-Epoch/Revision`、`refTaskId`、`X-Schedule-Actor: ai`，但冻结 workbench（`690eed0`）**没有**这些能力——它们都在已关闭不合入的 PR #6/#7 里。因此不能靠“启动冻结 workbench”满足现有壳；必须在 sunday 侧自持实现（或显式降级壳契约）。
5. **对“纯前端项目”的核实偏差**：workbench 不是纯前端——`packages/core` 使用 `node:fs` / `node:crypto` / `zod`，`web/app/api/**` 有 16 个 Next API route；workbench 侧也没有 `stores/` 或 `对话` 模块（状态集中在 `web/app/prototype/workspace.tsx` 的 React state，API client 是 `web/app/adapters/http-adapter.ts`；`对话/日程助手` 只存在于 sunday S9a 的 `ScheduleMain/ScheduleChatList` 本地演示）。这决定了“复制核心模块”前必须先裁决宿主 API 的运行载体（见 §4.3 与 §7 D-1）。
6. **推荐目标形态**：`shell/src/schedule/**` 作为独立前端模块（纯计算库 + 视图 + runtime/store），`src/mini_harness/schedule_workbench/**` 作为宿主侧独立排班模块（权威写漏斗 + JSON 工作区存储 + `/schedule/*` 路由，经 web 暴露为 `/api/schedule/*`），`tools/schedule_tools.py` 在同一契约上扩展排期/回收/顺延工具。排班数据与内核会话事件日志隔离，只有 UI 壳与宿主 API 边界共享（`inferred`，需人确认，见 §7）。
7. **第一片**：复制 4 个零依赖纯时间/日历函数库及其测试到 `shell/src/schedule/core/`，加边界测试与来源清单，约 **352 行 / 10 文件**（实测基线：源+测 317 行），可独立用 shell 的 tsc/vitest 验收，不碰 workbench 源码、不碰宿主 API、不新增依赖（见 §6）。

---

## 1. 基线与仓库实况

| 项 | 实况 | 标注 |
| --- | --- | --- |
| workbench 冻结提交 | `trial/agent-rd@690eed0`（2026-12-28 07:46，`test(harness): make Windows gate baseline cross-platform (#8)`） | measured |
| workbench main | `9d51e01`（2026-12-16）；本地 clone 为浅历史，仅 main；`trial/agent-rd` 通过 fetch 读取 | measured |
| main → trial 差异 | 11 文件，+347/−36：`.github/workflows/gates.yml`、`artifacts/pr/trial-agent-rd-to-main-pr-body.md`、`tests/harness/{board-move-truth-layer,board-move-write-paths,e2e-artifact-write-isolation,e2e-distdir-restore,team-dimension-not-enforced,team-dimension-truth-layer}.test.ts`、`tests/harness/cross-platform.ts`（新）、`tests/harness/fixtures/build-failure-preload.cjs`（新）、`tests/harness/windows-semantics.test.ts`（新）；**无 `packages/`、`web/`、`src/` 产品改动** | measured |
| sunday 基线 | `exp/agent-team-0.1.5@1d6c1b81`，含 `2eb14e89 feat(shell): 日程面板 UI 补齐（S8a） (#260)` 与 `1d6c1b81 [auto] change/shell-ui-v10.3-s9a (#261)` | measured |
| 本地工作树 | mini-harness 当前分支 `trae/agent-9d19a830dc7784f1@dd45448`（main 浅 clone，无 schedule 模块）；workbench 当前分支 `trae/agent-c299d1a3a5b5b861@9d51e01`；两者 `git status --short` 均为空 | measured |
| 本次产生的非源码副作用 | workbench 为跑基线执行了 `pnpm install --frozen-lockfile`，仅生成 gitignored 的 `node_modules/`、`packages/core/dist/`、`web/tsconfig.tsbuildinfo`；未改任何受版本控制文件 | measured |

**结论**：迁移冻结源统一记为 `schedule-workbench trial/agent-rd@690eed0`；正文引用 `main@9d51e01` 时说明产品源码等价。

---

## 2. workbench 核心模块盘点（冻结提交 `690eed0`）

### 2.1 `packages/core`（13 文件 / 1,494 行，measured）

| 模块 | 文件 | 行数 | 职责 |
| --- | --- | ---: | --- |
| 数据模型 | `domain/item.ts` | 160 | `itemBase/itemInput/itemSchema`：kind（milestone/task/time_block）、status（planned/in_progress/done）、时间/跨天/排序/负责人规则，`schemaVersion: 1` |
| 数据模型 | `domain/workspace.ts` | 113 | workspace、aiWritePolicy、weekStart、timerMode/activeTimer、member/members（012.1）、默认容量 480 |
| 数据模型 | `domain/stage.ts` | 68 | stage、8 色板、默认四阶段、幂等种子、`wipLimit`（013.2） |
| 数据模型 | `domain/project.ts` | 25 | project、6 色板 |
| 数据模型 | `domain/proposal.ts` | 23 | AI 提案与 `put_item` 操作（pending/applied/rejected） |
| 数据模型 | `domain/audit.ts` | 16 | AI 写审计事件（human/ai、policy、before/after） |
| 写漏斗/服务 | `application/schedule-service.ts` | 827 | 唯一写漏斗 `putItem`（human 直写 / ai manual_each 建 proposal / auto_apply 直写+audit）、item/项目/阶段/成员/计时/容量/weekStart/团队维度服务 |
| 导入导出 | `application/transfer.ts` | 76 | 导出校验、导入前备份、整目录替换、重复 id 拒绝 |
| 存储 | `storage/json-files.ts` | 51 | JSON 原子写（temp+rename）、目录读取、工作区目录初始化（projects/items/proposals/audit） |
| 计算/工具 | `timeline-rank.ts` 54、`wall-clock.ts` 15、`today.ts` 16 | 85 | 时间线行序 rank 校验、HH:mm 墙钟判定（`24:00` 仅可作 endsAt）、时区今天 |
| 出口 | `index.ts` | 50 | 统一导出 |

### 2.2 `web/app`（59 文件，measured；TS/TSX 主模块约 11.7k 行）

| 分类 | 文件（行数） | 说明 |
| --- | --- | --- |
| 页面编排 / 状态 | `prototype/workspace.tsx`（2,583）、`prototype/use-rollover.ts`（153）、`prototype/use-focus-timer.ts`（61）、`prototype/page.tsx`（5） | 工作台主壳：`useState` 管理 nodes/projects/stages/选择/撤销栈/弹层/拖拽/计时/顺延；**无独立 stores/**。`use-rollover` 实现 005.5 顺延四处置（改期今天/明天/标记完成/收回收件箱，007.4 跨天保长） |
| 矩阵视图 | `components/schedule-matrix.tsx`（619） | 项目 × 28 天矩阵、周起始、安全拖拽/键盘移动、新建/删除节点 |
| 日历视图 | `components/month-calendar.tsx`（389）、`components/week-agenda.tsx`（635）、`components/timeline-view.tsx`（604）、`components/week-agenda-layout.ts`（110） | 月/周/时间线/甘特；经 `lib/timeline-layout.ts`（620）做墙面时钟轴与几何 |
| 表格/看板 | `components/table-view.tsx`（255）、`components/board-view.tsx`（403）、`lib/board-view.ts`（429）、`lib/table-view.ts`（174） | 表格排序/搜索；看板列为 workspace stages + 未归类，成员泳道、WIP 仅强调不隐藏、单条 `stageId` 移动走既有 PUT |
| 收件箱/检查器/弹窗 | `components/inbox.tsx`（177）、`components/inspector.tsx`（431）、`components/rollover-dialog.tsx`（125）、`components/timer-bar.tsx`（164）、`components/stage-manager.tsx`（185）、`components/settings-popover.tsx`（201）、`components/new-node-popover.tsx`（239）、`components/new-project-popover.tsx`（85）、`components/date-field.tsx`（239）、`components/time-range-track.tsx`（282）、`components/popover.tsx`（76）、`components/theme-toggle.tsx`（22） | 未排期收件箱、检查器字段编辑/进度/计时、顺延弹层、阶段/设置/新建节点/项目、日期与时间范围控件 |
| 纯函数库（`web/app/lib`） | `timeline-layout.ts`（620）、`board-view.ts`（429）、`strings.ts`（386）、`timer-math.ts`（198）、`table-view.ts`（174）、`week-start.ts`（87）、`month-slots.ts`（67）、`capacity.ts`（56）、`month-grid.ts`（52）、`format-minutes.ts`（35）、`time-track.ts`（34）、`timer-errors.ts`（23）、`workspace-root.ts`（13）、`test-endpoints.ts`（10） | 零/低依赖计算与中文文案；部分（board/view/timeline layout）依赖 core 类型 |
| API client / 适配层 | `actions.ts`（150）、`adapters/http-adapter.ts`（285） | `ScheduleAdapter` 接口（UI 只依赖此 seam，不直接 import `node:fs`）；HTTP 实现包含**同 item 写串行队列**、对 `/api/*` 的 16 类调用 |
| Next API routes | 16 文件 / 1,023 行（`api/state` 67、`api/items` 119、`api/items/[id]` 243、`api/projects` 61、`api/projects/[id]` 48、`api/stages` 53、`api/stages/[id]` 105、`api/timer/{start,pause,resume,stop}` 89、`api/workspace` 100、`api/export` 14、`api/import` 21、`api/clear-workspace` 10、`api/seed-fixtures` 93） | 当前唯一服务端入口；**不是纯前端** |

**对话 / stores 缺口说明（measured）**：

- workbench 侧没有 `stores/` 目录，也没有会话/对话模块；所有客户端状态在 `prototype/workspace.tsx`。需求中提到的“对话、stores”实际对应 sunday 侧：`shell/src/components/schedule/ScheduleMain.tsx` + `ScheduleChatList.tsx`（S9a 本地演示）与 `shell/src/stores/schedule.ts`（zustand）。
- workbench 的“API client”是 `web/app/adapters/http-adapter.ts`（285 行），另有类型 seam `web/app/actions.ts`。

### 2.3 测试资产（measured）

| 层 | 文件 | 用例数 | 覆盖 |
| --- | ---: | ---: | --- |
| `tests/core` | 17 | 92 | 域 schema 与校验（time/endsDate/估算/实际分钟/阶段/WIP/成员/workspace 字段）、服务（阶段创建/重命名/换色/移动/删除级联、项目创建/删除级联、计时会话、容量、weekStart、团队维度） |
| `tests/web` | 13 | 116 | 周起始、月网格/月槽、表格排序搜索、时间线布局/多日/拖拽/墙钟轴、周议程泳道、容量、计时余量/进度、分钟格式化、中文文案 |
| `tests/harness` | 6 | 38 | 真值层/写路径 pin/隔离、E2E 产物与 distDir 恢复、团队维度未强制 |
| `tests/cli` | 1 | 13 | CLI 初始化/提案/审批/审计/policy 切换 |
| `tests/skill` | 1 | 1 | skill 包装器返回 CLI JSON 且无包管理噪声 |
| 合计 unit | **38** | **260**（实测全绿） | |
| `web/e2e` | 54 spec 文件 | 362 个 `test(` 调用（默认配置忽略 2 个截图 spec） | 交互、可访问性、本地化、撤销、看板拖拽、顺延、计时、导入导出、截图基线等 |

---

## 3. 原项目测试基线

### 3.1 怎么跑（冻结提交，本地实测）

```bash
# 在 schedule-workbench 根目录（冻结 690eed0；本次本地实测在 9d51e01 等价产品树）
pnpm install --frozen-lockfile        # measured: Done in 11.1s
pnpm run test                         # pretest 先构建 @schedule-workbench/core；measured: 38 files / 260 tests passed (12.83s)
pnpm run typecheck                    # measured: exit 0
pnpm --filter @schedule-workbench/core run typecheck   # measured: exit 0
pnpm --filter web run typecheck       # measured: exit 0

# 以下本轮未跑（命令与配置从仓库读取核对）
pnpm --filter web exec playwright test                 # 独立 3211、根 .local-data/e2e-workspace、.next-e2e、TZ=Asia/Shanghai、今天固定 2026-07-22
pnpm --filter web run build:gate                       # .next-gate 私有 distDir + 工作树守卫
```

- E2E 隔离约束（measured）：e2e 只用 3211，3210 是人工 UAT（只看不写）；`testIgnore` 排除 `screenshots.spec.ts` 与 `board-screenshots.spec.ts`；需 `web/scripts/distdir-guard.mjs` 守卫 `next-env.d.ts`/`tsconfig.json` 两处受控改写。
- CI（trial 新增 `.github/workflows/gates.yml`）：三端 install → lint 检测（仓库无 linter 时告警不假绿）→ typecheck（root/web/core）→ vitest → next build；明确排除 Playwright E2E 与 build:gate（20 分钟单 job 限制）。

### 3.2 覆盖哪些功能

- **模型/校验**：item 时间范围配对、`24:00` 仅 endsAt、跨天 span 规则、endsDate 依赖 plainDate/不得早于、kind 约束、assignee 引用必须存在成员、schemaVersion 保持 1 的“可选字段加法”模式、旧 workspace 兼容解析。
- **写漏斗与权限**：`putItem(actor=human)` 直写不建 proposal/audit；`actor=ai + manual_each` 建 pending proposal 不改 canonical；批准后写 item + 写 audit（before/after/version+1/保留 createdAt）；`auto_apply` 直写 + audit；policy 只能显式改。
- **阶段/项目/成员**：默认阶段幂等种子；阶段增删改移、WIP limit 保留/清除；删除阶段清空引用 item 的 stageId；删除项目级联删除其所有 item；成员唯一 id、删最后成员即关闭团队维度（移除字段而非空数组）；角色字段只存不判权。
- **计时**：单活跃计时器、切换先结算前一个、暂停折叠墙钟秒数、恢复保留基数、停止按整分钟回写 `actualMinutes`、负时钟钳零、item 被删时仍能停止/切换。
- **视图几何**：矩阵 28 天按 workspace weekStart 起；月网格周一/周日一致；时间线 7 天连续墙钟轴（00:00–24:00）、行序与手动排序 rank、跨天 span 覆盖/过期按结束日；周议程泳道等分/粘滞；表格排序 nulls last；看板列=stages+未归类、无 stage 也可见。
- **容量/顺延/导入导出/撤销**：日容量 480 默认与超限仅警告；顺延四处置（含跨天平移保长、收回收件箱清空 date/endsDate/times）；导入前备份 + 重复 id 拒绝；客户端撤销栈逆写（带 expectedVersion 是 sunday 侧新增语义，workbench 原版无 CAS）。

### 3.3 迁移必须保持的行为（硬判据）

| # | 必须保持 | 原判据来源 |
| --- | --- | --- |
| B1 | 所有旧工作区/旧 item 原样可读；新增字段均为可选，`schemaVersion` 仍为 1，无强制迁移 | `tests/core/item-{time,ends-date,actual-minutes,estimated-minutes}.test.ts`、`workspace-*.test.ts` |
| B2 | 写 item 只走单一漏斗；human 直写；AI 在 `manual_each` 下只产 pending proposal（不落 canonical、不改 audit），批准才写并写 audit；`auto_apply` 直写+audit | `tests/cli/workspace-init.test.ts`、`tests/core/*` |
| B3 | 每次写 version+1（保留 createdAt），CAS（sunday 新契约）基于 version；冲突不写、不推进 revision | `tests/cli/workspace-init.test.ts` + 08 契约 |
| B4 | item 校验：kind/status 枚举；startsAt/endsAt 成对、仅 time_block 或跨天 span 可带；endsAt 可 `24:00`、startsAt 不可；endsDate 仅 task/milestone、需 plainDate、不得早于；assigneeId 必须引用存在成员 | `tests/core/item-time.test.ts`、`item-ends-date.test.ts`、`team-dimension.test.ts` |
| B5 | 删除 item 不写 audit；删除阶段清 stageId 级联；删除项目级联删 items；删除最后成员移除 members 字段且保留 stages | `tests/core/stages.test.ts`、`delete-project.test.ts`、`team-dimension.test.ts` |
| B6 | 计时单例、整分钟回写、暂停/恢复基数、item 被删后不卡死 | `tests/core/timer.test.ts` |
| B7 | 顺延：以 `endsDate ?? plainDate < today` 且 status != done 判定；四处置（改期今天/明天/标记完成/收回收件箱）；跨天段平移保长；收回收件箱同时清空 date/endsDate/startsAt/endsAt | `openspec/specs/rollover/spec.md`、`tests/web/timeline-layout.test.ts`、`web/e2e/rollover.spec.ts` |
| B8 | 视图一致性：weekStart（monday/sunday）在矩阵/月/周/时间线一致；矩阵 28 天；时间线连续墙钟轴；表格排序/搜索规则；看板列=stages+未归类、WIP 只提示不隐藏 | `tests/web/{week-start,month-grid,month-slots,table-view,timeline-layout,week-agenda-layout}.test.ts`、`openspec/specs/{matrix-view,timeline-view,board-view}/spec.md` |
| B9 | 容量默认 480、超限仅提示不阻断；导入先备份、重复 id 拒绝、替换后 canonical 一致 | `tests/web/capacity.test.ts`、`tests/core/workspace-capacity.test.ts`、`openspec/specs/workspace-settings/spec.md` |
| B10 | 阶段/项目/设置/团队维度行为与版本号语义不回归 | 见 §2.3 对应测试 |

---

## 4. 映射到 sunday shell 现有 schedule 模块（S8a/S9a）与宿主 API

### 4.1 现状（sunday `exp/agent-team-0.1.5@1d6c1b81`，measured）

| 模块 | 文件 | 行数 | 现状 |
| --- | --- | ---: | --- |
| 客户端 | `shell/src/runtime/schedule.ts` | 118 | 经 `request()` 调 `/schedule/*`（浏览器实际 `/api/schedule/*`）；含 epoch/revision 头解析、SSE `subscribeScheduleEvents/connectScheduleStream`、`inScheduleScope/isReview/scheduleDate/...` 与中文标签/颜色 |
| 状态 | `shell/src/stores/schedule.ts` | 119 | zustand：state/items/projects/stages/activeTimer/pendingProposals/undoStack/selectedId/view/calMode/scope；`applyChanged` 按 revision 去重、跳号/epoch 变化重拉 state |
| 视图/面板 | `shell/src/components/schedule/*` 12 文件 | 464 | `SchedulePane`（五视图切换 + scope + 收件箱 + 撤销 + 新建 + 更多菜单占位“导入/导出/新建项目/阶段/设置/主题/顺延”）、`MatrixView`/`CalendarView`(月周+时间线转 Gantt)/`GanttView`/`TableView`(只读)/`BoardView`/`Inbox`(含待确认批准拒绝)/`Inspector`(字段/估算/回收/计时)/`NewNodeDialog`/`ScheduleChip`/`ScheduleMain`+`ScheduleChatList`(S9a 本地演示对话) |
| 壳接入 | `App.tsx`、`RightRail.tsx`、`SessionSidebar.tsx`、`runtime/prefs.ts` | — | 侧栏“日程”入口、右栏 `schedule` tab、主区 `ScheduleMain`；右栏宽度 `min(620px,100vw)` |
| 测试 | `shell/tests/schedule-store.test.ts`(60)、`schedule-views.test.tsx`(118)、`schedule-assistant.test.tsx`(63) | 241 | 全部用 mock fetch/fixture，覆盖 store/SSE 去重/视图/写入/计时/撤销/待确认/本地对话 |
| 宿主 API | `src/mini_harness/cli/host.py` `_schedule_proxy`、`cli/web.py` `/api` 前缀剥离 | — | host 路由 `/schedule/{tail:*}` 代理到 `MINIHNS_SCHEDULE_URL`（默认 `http://127.0.0.1:3210`）的 `/api/{tail}`；仅 loopback；注入本机 bearer token；透传 epoch/revision 与 SSE 原始流；`web.py` 把浏览器 `/api/schedule/*` 转到 host `/schedule/*` |
| AI 工具 | `src/mini_harness/tools/schedule_tools.py` | 218 | 6 个工具：`schedule_get_state`、`schedule_list_items`、`schedule_get_item`、`schedule_create_item`、`schedule_update_item`、`schedule_delete_item`；pydantic 参数、`extra=forbid`；结构化 `ToolResult`；写工具带 `X-Schedule-Actor: ai`；`trust_env=False`；默认注册在 `config/assembly.py`；测试 `tests/test_schedule_tools.py` 114 行用 `httpx.MockTransport` + 真 aiohttp 代理测试 |

### 4.2 现状与冻结 workbench 的契约缺口（关键，measured）

| 壳/工具已依赖 | 冻结 workbench `690eed0` 实际 | 影响 |
| --- | --- | --- |
| `GET /api/items/{id}` | 无（只有 state 全量） | `schedule_get_item` 真实调用必 404，仅 mock 测试过 |
| `X-Schedule-Actor: ai` + 202 pending proposal | 无（HTTP 路由写死 `actor=human`；AI 写入只在 CLI） | 工具写请求在真实 workbench 上会直接落 canonical，绕过 proposal/audit |
| `expectedVersion` CAS + 409 `SCHEDULE_VERSION_CONFLICT` | 无（PUT/DELETE 均 last-write-wins） | 冲突语义只在 mock 中存在，真实并发会静默覆盖 |
| `DELETE` manual_each → 409 `SCHEDULE_APPROVAL_REQUIRED` | 无 | AI 删除在真实服务会被当 human 直接删 |
| `/api/proposals`、approve/reject 路由 | 无（core 只有 approve，无 reject 路由） | `Inbox` 待确认区与工具 pending 流程无法真实闭环 |
| `/api/events` SSE、`X-Schedule-Epoch/Revision`、`Last-Event-ID` | 无（PR #6/#7 已关闭不合入） | store 的 SSE 连接、revision 去重、epoch 重同步无法真实驱动 |
| `refTaskId` 可选字段 | 无 | 壳的“验收块 ✦ / `data-kind=review`”无法持久化；ListItems 的 `includeReview` 失效 |
| 结构化 `errorDetail`、`GET /api/proposals?state=pending` | 无 | 工具错误码回落为字符串/HTTP 状态 |

**结论**：迁移目标不是“把外部 workbench 服务接上”，而是 **sunday 自持实现这些契约**；冻结 workbench 只作为算法/行为/测试来源，源码不改。

### 4.3 目标架构（推荐，待人确认 D-1/D-2）

```
sunday shell（React / TS）                 sunday host（Python aiohttp）
┌──────────────────────────────┐          ┌─────────────────────────────────────┐
│ shell/src/schedule/** (新)    │  /api/   │ src/mini_harness/schedule_workbench/ │
│  core/  纯类型+计算库(复制/适配)│ schedule │  - workspace JSON store（workbench 格式）│
│  components/ 视图(合并 S8a/S9a)│ ───────► │  - item/project/stage/member/timer 服务│
│  runtime/ 客户端(现有 schedule)│          │  - proposal/audit/epoch/revision/SSE │
│  stores/ 独立 store(现有)      │          │  - /schedule/* 路由（web 暴露 /api/schedule）│
└──────────────────────────────┘          └─────────────────────────────────────┘
         │ 只共用 shell UI 壳（RightRail/App/Sidebar/Dialog/tokens）        ▲
         └──────────── 不 import shell/src/core 会话内核 ─────────────────┘
                                                     ▲ 本地 loopback（trust_env=False）
                                          src/mini_harness/tools/schedule_tools.py
                                          （6 个既有工具 + 排期/回收/顺延工具）
```

- **独立性**：排班数据放独立 schedule workspace 根（workbench JSON 布局），不写 mini-harness 会话事件日志；`schedule_workbench` 模块不 import `loop`/`session`/`event_log`；shell schedule 模块不 import `shell/src/core` 会话归约器（仅复用通用 UI 组件与样式 token）。用边界测试/import 检查固化。
- **宿主 API 载体（待裁决）**：
  - **方案 A（推荐，inferred）**：Python 宿主模块 `schedule_workbench` 作为权威实现（校验、写漏斗、proposal/audit、epoch/revision/SSE、CAS），shell 仅复制/适配纯前端计算库与视图。理由：mini-harness 只有 Python 运行时，不引入 Node/tsx 运行依赖；workbench 源头已冻结只作对照；门禁统一走 Python 四道门 + shell tsc/vitest。代价：core 827 行服务与 260 条测试需按契约移植为 Python，存在“双实现漂移”风险，用共享 JSON 夹具 + 契约测试钉住。
  - **方案 B（字面“复制 core”）**：把 `packages/core` 原样 vendored 进 `shell/` 或 sidecar，并引入 Node/tsx 运行子进程；与 09 文档“不选 vendored、双运行时”相反，且单文件/整套 core 1,494 行远超 400 行 PR 上限，需人裁豁免。
  - **方案 C（不选）**：继续要求外部运行冻结 workbench 服务；与“只作迁移源、不再开发”的本次澄清及 §4.2 缺口冲突。
- **workbench 源码不改**：只读 `690eed0`；所有缺口/bug/新能力都在 sunday 侧实现；复制文件在 `SOURCE` 清单里记录源路径 + 源提交 + SHA256；禁止向 workbench 开 PR/分支或回写。

### 4.4 复制 / 适配 / 重写清单

| workbench 源模块 | 行数 | 处置 | sunday 落点与说明 |
| --- | ---: | --- | --- |
| `web/app/lib/{week-start,month-grid,month-slots,format-minutes,time-track,capacity,timer-math}.ts` | 87/52/67/35/34/56/198 | **复制**（逐字节，改 import 路径） | `shell/src/schedule/core/`；无/低依赖纯函数；对应 `tests/web/*` 复制进 `shell/tests/schedule/` |
| `web/app/lib/{timeline-layout,table-view,board-view}.ts` | 620/174/429 | **复制+拆分适配** | 三者 >400 行或接近，不能整文件单 PR 复制；按纯函数分段（日期/跨度、泳道、排序、聚合）拆成多个 ≤400 行 PR；依赖 core 类型改为 `shell/src/schedule/core/types.ts` |
| `packages/core/src/{wall-clock,timeline-rank,today}.ts` | 15/54/16 | **复制** | `shell/src/schedule/core/`；零依赖 |
| `packages/core/src/domain/*`（item/workspace/project/stage/proposal/audit） | 405 | **适配（TS 类型）** | shell 侧只保留 TS 类型/轻量显示校验；权威校验在宿主；若复制 zod schema 需新增 `zod` 运行时依赖（待裁 D-2） |
| `packages/core/src/application/schedule-service.ts` | 827 | **重写（宿主权威）** | `src/mini_harness/schedule_workbench/service.py`：单写漏斗、CAS、proposal/audit、版本/时间戳、级联、timer、阶段/成员/项目、`refTaskId` 加法；按 workbench 测试场景逐条转 pytest |
| `packages/core/src/application/transfer.ts`、`storage/json-files.ts` | 76/51 | **重写（宿主）** | JSON 原子写 + 导入备份/重复 id 拒绝；工作区目录契约保持 `workspace.json / items / projects / proposals / audit` |
| `web/app/api/**` 16 routes | 1,023 | **重写（宿主路由）** | host `/schedule/*` 自持；web 继续暴露 `/api/schedule/*`；补齐 08 契约的 SSE/proposals/CAS/actor/errorDetail/`refTaskId`/GET item；保留现有路径响应兼容 |
| `web/app/actions.ts` + `adapters/http-adapter.ts` | 150/285 | **适配** | 合并进现有 `shell/src/runtime/schedule.ts`（扩展项目/阶段/计时/顺延/导入导出/重排/回收）；保留 `request()` 的 `/api` 前缀与 Bearer；item 写串行队列保留 |
| `web/app/prototype/workspace.tsx`、`use-rollover.ts`、`use-focus-timer.ts` | 2,583/153/61 | **重写/拆分** | 不整文件复制；状态进 `shell/src/stores/schedule.ts`（含 undoStack/rollover/计时/弹层），顺延四处置做成 store action；复用 S8a/S9a store/model 契约 |
| `web/app/components/*` 18 文件（矩阵/月/周/时间线/表格/看板/收件箱/检查器/顺延/计时/阶段/设置/新建等） | 5,241 | **复制→适配合并** | 落 `shell/src/components/schedule/*`；去 Next 专有封装（popover/theme 等），改用 shell token/组件；与 S8a/S9a 现有精简版逐项对齐（保留现有 testid/测试或同步迁移）；大组件按视图拆片 |
| `web/app/lib/strings.ts` | 386 | **复制/适配** | 文案集中保留；schema 枚举值仍英文；不进内核 |
| `web/app/api` 之外的 Next 配置（layout/theme/globals） | — | **不迁** | 用 sunday shell 现有壳样式与主题 |
| `web/e2e/*` 54 spec / 362 tests | — | **参考，不整体复制** | 关键场景转成 shell Playwright/独立 UAT 场次；screenshot 基线 PNG 不迁 |
| `tests/core` + `tests/cli` + `tests/harness` | 约 3,000+ | **转译** | 值级判据转成宿主 pytest（尤其 AI 策略/审计/级联/成员/计时/容量）；`tests/web` 纯函数测试复制为 shell vitest |
| S8a/S9a 现有 `shell/src/components/schedule/*` + `runtime` + `stores` | 701 | **保留为壳骨架，补能力** | 现有入口/右栏/主区/五视图/检查器/收件箱/计时不再重写；`ScheduleMain` 本地演示对话按 08 契约改为真实会话 + 工具（S9b），不保留本地规则/静态模型 chip |

**明确不改**：`schedule-workbench` 仓库任何受版本控制文件；不新增 commit、不建分支、不合并。

---

## 5. AI tool 契约设计

### 5.1 共同约定

- 工具签名：`src/mini_harness/tools/schedule_tools.py` 导出 `schedule_tool_definitions(...)`；`additionalProperties: false`；schema 不含 `model/tier`。
- 传输：工具经 loopback 调宿主自持 Schedule API（`BASE = MINIHNS_SCHEDULE_URL`，默认 `http://127.0.0.1:3210`，仅 loopback；`trust_env=False`，不读环境代理；`X-Schedule-Actor: ai` 由工具层强制注入，模型不可指定；`expectedVersion` 入 body/query）。迁移后宿主 API 与工具同进程/本地回环，语义不变。
- 响应头：所有成功/失败响应带 `X-Schedule-Epoch`、`X-Schedule-Revision`；SSE `/api/schedule/events` 发 `schedule/ready` / `schedule/changed` / `schedule/resync`（256 帧环形缓冲，`Last-Event-ID: <epoch>:<revision>`）。
- 工具结果统一 `ToolResult`：
  - `outcome="OK"`：`content = {"ok":true,"tool":...,"epoch":...,"revision":...}` + 业务字段；写请求 `status="applied"|"pending"`（**pending 不是错误**）。
  - `outcome="TOOL_ARGS_INVALID"`：本地参数校验失败（含 `additionalProperties` 违例、必填缺失、`expectedVersion` 缺失）。
  - `outcome="TOOL_IO_FAILED"`：API 4xx 业务错误；`outcome="NETWORK_ERROR"`：连接失败/超时/5xx（`retryable=true`）；`content` 保留结构化 error。
  - 错误信封：`{"ok":false,"tool":...,"error":{"code","detail","retryable","field","details","epoch","revision"}}`。

### 5.2 工具清单（既有 6 个 + 迁移新增 3 个）

| 工具 | 读/写 | 并发 | 参数（关键约束） | 语义 / 后端 |
| --- | --- | --- | --- | --- |
| `schedule_get_state` | 读 | parallel | `includePending?: boolean=false` | `GET /api/schedule/state`；`includePending` 时再取 `GET /api/schedule/proposals?state=pending`；返回 workspace/today/rangeStart/rangeEnd/projects/items/stages/activeTimer + epoch/revision |
| `schedule_list_items` | 读 | parallel | `projectId?`, `kind?`, `status?`, `stageId?`, `assigneeId?`, `dateFrom?`, `dateTo?`, `includeUndated?=true`, `includeReview?=true`, `limit?=100 (1..200)` | 必须给 `projectId` 或日期区间，且日期不可显式 null；`dateFrom<=dateTo`；按 `plainDate` 空值最后 → `plainDate` → `startsAt` → `id` 升序；摘要字段固定，不透传未知字段 |
| `schedule_get_item` | 读 | parallel | `id` (recordId) | `GET /api/schedule/items/{id}`；404 `SCHEDULE_ITEM_NOT_FOUND` |
| `schedule_create_item` | 写 | exclusive | 必填 `title(1..80)`, `kind(milestone|task|time_block)`, `projectId`；可选 `id`, `plainDate`, `endsDate`, `startsAt`, `endsAt`, `stageId`, `status`, `estimatedMinutes(>=0)`, `timelineRank`, `assigneeId`, `refTaskId` | `POST /api/schedule/items` + Actor ai；`manual_each` → 202 pending（返回 proposalId/operationId）；`auto_apply` → 201 applied + audit；显式 `id` 已存在 → 409 `SCHEDULE_ITEM_EXISTS`（不覆盖）；显式 `id` 存在同 id pending proposal 时返回原 pending（幂等重试）；验 `assigneeId` 必须存在成员；时间/跨度规则同 B4 |
| `schedule_update_item` | 写 | exclusive | 必填 `id`, `expectedVersion(>=1)`；部分字段同 create（显式 `null` 清空可清字段，省略保留；`projectId` 不可 null） | `PUT /api/schedule/items/{id}` + Actor ai + expectedVersion；CAS 冲突 409 `SCHEDULE_VERSION_CONFLICT`；`manual_each` → 202 pending；`auto_apply` → 200 applied + audit；改 kind 离开 time_block 必须同时清时间/清 endsDate 规则同 core |
| `schedule_delete_item` | 写 | exclusive | 必填 `id`, `expectedVersion` | `DELETE ...` + Actor ai + `?expectedVersion`；`manual_each` → 409 `SCHEDULE_APPROVAL_REQUIRED`（不删、不建 proposal）；`auto_apply` → 200 `{deleted:true}`（沿用既有删除不写 audit）；人类 DELETE 仍 204 |
| **`schedule_reschedule_item`**（新增） | 写 | exclusive | 必填 `id`, `expectedVersion`, `plainDate`(YYYY-MM-DD)；可选 `endsDate`(YYYY-MM-DD|null), `startsAt`, `endsAt`, `preserveSpan?: boolean=true` | `POST /api/schedule/items/{id}/reschedule` + Actor ai。语义：定点改期；若 item 有 `endsDate` 且 `endsDate` 未显式给出且 `preserveSpan=true`，按 `plainDate` 位移量同步平移 `endsDate`（保长，007.4）；`startsAt/endsAt` 省略则保留原时段（time_block），显式 null 清空，显式给值必须成对且遵守 B4；跨天/早于当前日期均合法；走 CAS 与 AI 策略（manual_each → pending put_item 提案） |
| **`schedule_reclaim_item`**（新增） | 写 | exclusive | 必填 `id`, `expectedVersion` | `POST /api/schedule/items/{id}/reclaim` + Actor ai。原子清空 `plainDate`、`endsDate`、`startsAt`、`endsAt`（收回收件箱）；status 不变；已是收件箱且无时间/跨度 → 200 applied 无写入、revision 不推进（幂等无操作）；CAS 同其他写；`manual_each` → pending 提案 |
| **`schedule_list_rollover`**（新增） | 读 | parallel | 可选 `projectId?`, `limit?=50 (1..200)` | `GET /api/schedule/rollover`；返回 `today` 与逾期未完成项：`plainDate` 非空、`status != done`、`(endsDate ?? plainDate) < today`；只读，不自动处置；模型再对单条调用 `schedule_reschedule_item` / `schedule_update_item(status=done)` / `schedule_reclaim_item` |

**明确不提供给 AI 的工具/操作**（人类专属）：approve/reject proposal（AI 不能批准自己的提案）、修改 `aiWritePolicy`、导入/清空工作区、删除项目/阶段、导出全量数据（如导出另走人类 UI）；`schedule_delete_item` 受 `manual_each` 409 限制；`schedule_*` 不写会话事件日志，只改 schedule 工作区。

### 5.3 权限模型

- `actor` 由工具/宿主边界决定：浏览器路由默认 `human`；工具调用恒为 `ai`；`X-Schedule-Actor` 只由宿主/工具注入，外部不可伪造（web 层已在请求头 strip 处理）。
- `aiWritePolicy` 两档（沿用现有语义，不新增）：
  - `manual_each`：AI create/update/reschedule/reclaim → 只写 `proposals/<id>.json`（operation `put_item` + `baseVersion`），返回 202 pending；人类在收件箱“待确认”批准后落 item + audit（policy=manual_each），拒绝仅改 proposal 状态、不写 item/audit；AI delete → 409 `SCHEDULE_APPROVAL_REQUIRED`。
  - `auto_apply`：AI 写直接落 item + audit（policy=auto_apply）；delete 直接删（无 audit）；reschedule/reclaim 同 update。
- 工具围栏：读工具 `mutates=False, concurrency="parallel"`；写工具 `mutates=True, concurrency="exclusive"`，走既有工具审批/围栏（不新开旁路）；`requires_network=False`（本地回环）；只接受 loopback base。
- 人类 API：无 `X-Schedule-Actor` 保持旧行为（POST 201 `{item}`、PUT 200 `{item}`、DELETE 204 空体），旧 UI 不回归。

### 5.4 幂等与冲突处理

| 场景 | 语义 |
| --- | --- |
| 读工具 | 天然幂等；返回 `epoch/revision` 供后续写携带 |
| create 带显式 `id` | 若 canonical 已存在 → 409 `SCHEDULE_ITEM_EXISTS`，不覆盖；若已有同 id 的 pending proposal → 返回该 pending（202，同一 proposalId/operationId）；因此重试安全 |
| create 不带 `id` | 宿主生成 UUID；重复调用会新建（**非幂等**，工具描述明确要求“可能重试时请自带稳定 id”） |
| update/reschedule/reclaim/delete | 必须带 `expectedVersion`（来自最近一次读的 item.version）；不匹配 → 409 `SCHEDULE_VERSION_CONFLICT`，`details={expectedVersion,actualVersion}`，不落盘、不写 audit、不推进 revision；模型必须重读后再决定，不得盲目重试 |
| 原始 HTTP 路由不带 `expectedVersion` | 保留旧 UI 的 last-write-wins；仅工具层强制必填（兼容旧壳/旧测试，见 D-5） |
| reclaim 已是收件箱 | 无写入，返回 applied 原样 item，revision 不推进 |
| pending proposal 批准 | 按 `baseVersion` 校验；期间人类改过 item → 409 `SCHEDULE_VERSION_CONFLICT`（不落盘）；reject 记 rejected，proposal 状态按全 applied/全 rejected/混合 `partially_applied` 归并（需从关闭的 PR #6 语义移植，sunday 侧实现） |
| 删除幂等 | 不存在的 item DELETE → 404 `SCHEDULE_ITEM_NOT_FOUND`（人类 204 兼容待核：现 workbench 对不存在返回 404? 现路由 `deleteItem` false → 404，保留）；重复删除第二次 404，调用方按已删处理 |
| revision/SSE | 每次已提交写恰好 +1；校验失败/409/无写入不推进；一次多实体写（approve：item 后 proposal；timer stop：item 后 timer）逐条发事件 |

### 5.5 错误语义表

| HTTP | code | retryable | 触发 | 工具 outcome |
| ---: | --- | --- | --- | --- |
| 400 | `SCHEDULE_INVALID_ARGUMENT` | false | 字段/枚举/id/时间/跨度/actor/expectedVersion 非法；未知字段 | `TOOL_ARGS_INVALID` 或 `TOOL_IO_FAILED`（API 侧） |
| 404 | `SCHEDULE_ITEM_NOT_FOUND` / `SCHEDULE_PROJECT_NOT_FOUND` / `SCHEDULE_STAGE_NOT_FOUND` / `SCHEDULE_PROPOSAL_NOT_FOUND` / `SCHEDULE_OPERATION_NOT_FOUND` | false | 资源不存在 | `TOOL_IO_FAILED` |
| 409 | `SCHEDULE_VERSION_CONFLICT` | false | CAS 冲突（含 proposal baseVersion） | `TOOL_IO_FAILED` |
| 409 | `SCHEDULE_APPROVAL_REQUIRED` | false | AI delete 撞 `manual_each` | `TOOL_IO_FAILED` |
| 409 | `SCHEDULE_ITEM_EXISTS` | false | create 显式 id 已存在 | `TOOL_IO_FAILED` |
| 409 | `SCHEDULE_OPERATION_NOT_PENDING` | false | 批准/拒绝非 pending operation | `TOOL_IO_FAILED` |
| 409 | `SCHEDULE_PROJECT_DUPLICATE` | false | 项目重名/重 id | `TOOL_IO_FAILED` |
| 503 | `SCHEDULE_UNAVAILABLE` | true | 存储/上游不可用 | `NETWORK_ERROR` |
| 500 | `SCHEDULE_INTERNAL` | false | 未预期错误，不泄露路径 | `TOOL_IO_FAILED` |

兼容约定：旧路由同时保留 `{"error":"..."}` 字符串 + 追加 `errorDetail`；SSE/错误均带 epoch/revision。

### 5.6 宿主 API 路径清单（迁移后 sunday 自持）

- 保持现有 shell 调用面：`GET /api/schedule/state`、`GET /api/schedule/items/{id}`、`POST /api/schedule/items`、`PUT /api/schedule/items/{id}`、`DELETE /api/schedule/items/{id}`、`/api/schedule/projects[/{id}]`、`/api/schedule/stages[/{id}]`、`/api/schedule/timer/{start,pause,resume,stop}`、`PATCH /api/schedule/workspace`、`/api/schedule/export|import`、`/api/schedule/proposals?state=pending`、`POST /api/schedule/proposals/{proposalId}/operations/{operationId}/{approve|reject}`、`GET /api/schedule/events`（SSE）。
- 新增动作路由（供 AI 工具与壳共用）：`POST /api/schedule/items/{id}/reschedule`、`POST /api/schedule/items/{id}/reclaim`、`GET /api/schedule/rollover`。
- 兼容别名：`/api/schedule/items` 等路径保持不变；host 内部路由仍可叫 `/schedule/*`，由 web 统一剥 `/api` 转发。移除对 `MINIHNS_SCHEDULE_URL` 的外部 workbench 依赖（或保留只读兼容开关，待裁 D-5）。

---

## 6. 第一片（可独立验收，≤400 行 / ≤20 文件）

### 6.1 切法：复制零依赖纯时间/日历基础库 + 测试 + 模块边界

选择理由：最小风险、无新依赖、不碰 workbench、不碰宿主 API 与 UI 接线；先把“源仓测试→sunday 测试”的复制通道、来源清单和独立边界钉住，后续大模块按同一模板切片。

**文件清单（源行数 measured）**：

| 目标文件（mini-harness 仓库） | 来源（workbench `690eed0`） | 行数 | 备注 |
| --- | --- | ---: | --- |
| `shell/src/schedule/core/wall-clock.ts` | `packages/core/src/wall-clock.ts` | 15 | 逐字节复制 |
| `shell/src/schedule/core/time-track.ts` | `web/app/lib/time-track.ts` | 34 | 逐字节复制 |
| `shell/src/schedule/core/format-minutes.ts` | `web/app/lib/format-minutes.ts` | 35 | 逐字节复制 |
| `shell/src/schedule/core/month-grid.ts` | `web/app/lib/month-grid.ts` | 52 | 逐字节复制 |
| `shell/tests/schedule/core/wall-clock.test.ts` | `tests/core/wall-clock.test.ts` | 32 | 仅改 import 为相对路径 `../../../src/schedule/core/wall-clock` |
| `shell/tests/schedule/core/time-track.test.ts` | `tests/web/time-track.test.ts` | 52 | 仅改 import 路径 |
| `shell/tests/schedule/core/format-minutes.test.ts` | `tests/web/format-minutes.test.ts` | 38 | 仅改 import 路径 |
| `shell/tests/schedule/core/month-grid.test.ts` | `tests/web/month-grid.test.ts` | 59 | 仅改 import 路径 |
| `shell/tests/schedule/boundary.test.ts`（新） | — | ~15 | 断言 `shell/src/schedule/**` 不 import `../core`（会话内核）、`stores/app`、Node 内置模块 |
| `shell/src/schedule/SOURCE.md`（或 `source-manifest.json`） | — | ~15 | 记录源仓库 + 提交 `690eed0` + 每个文件源路径与 SHA256 |

合计：**约 352 行 / 10 文件**（源+已有测试实测 317 行 + 新增约 35 行），≤400 行 / ≤20 文件。

### 6.2 验收标准（可执行）

1. `cd shell && npx tsc --noEmit` 退出码 0。
2. `cd shell && npx vitest run tests/schedule` 退出码 0；复制的 4 个测试文件用例数与 workbench 原文件一致（wall-clock 4、time-track 4、format-minutes 4、month-grid 5，全部为值级断言）。
3. `shell/src/schedule/core/*.ts` 与 frozen `690eed0` 源文件逐字节一致（`sha256sum` 相同，清单可复核）；测试文件与原文件 diff 仅 import 说明符行。
4. `shell/src/schedule/**` 无对 `shell/src/core/**`、`shell/src/stores/app.ts`、Node 内置模块、`mini_harness` 的 import；`shell/package.json` 无依赖变更；`boundary.test.ts` 通过。
5. `git diff --shortstat` 改动行 ≤400、文件 ≤20；单 change 分支、draft PR，不合并；workbench 仓库 `git status --short` 为空且无新提交。
6. 既有 shell 测试不回归（`npx vitest run` 全绿）。

### 6.3 第一片的非目标

- 不引入 zod 或其他依赖；不复制 domain schema 校验（需要 D-2 裁决）。
- 不实现宿主 API、不实现 AI 工具扩展、不接线任何 UI 视图/商店。
- 不修改 `schedule-workbench` 任何文件。

### 6.4 后续切片路线（建议顺序；每片开工前实测行数）

| 片 | 内容 | 依赖 / 并行 | 预估风险 |
| --- | --- | --- | --- |
| S2 | 复制第二批纯函数：`week-start`、`month-slots`、`capacity`、`timer-math`（+ 拼接其测试） | 依赖 S1 模板；读调研可与 S3 并行 | 中：`week-start` 测试依赖 core schema/`diffIsoDays`，需同片先带类型/最小依赖或调整测试夹具（不得改断言值） |
| S3 | 宿主 `schedule_workbench` 最小闭环：JSON store + `GET /state` + 项目/阶段/成员 + item CRUD + `reschedule`/`reclaim` + CAS + proposal/audit + 错误信封 | 前置 D-1；写路径单线程，不与 S4 并行写同文件 | 高：827 行服务语义 + AI 策略/审计/级联；必须按 workbench 场景逐条转 pytest |
| S4 | 宿主补齐 SSE/epoch/revision/`GET item`/proposals 路由/`refTaskId` + 工具层 6+3 工具与权限测试；移除外部 workbench 代理依赖 | 依赖 S3；可与 S5 的只读 UI 调研并行 | 高：并发/冲突/幂等/SSE 重放；契约测试钉值 |
| S5 | shell 视图/库迁移：`timeline-layout`/`board-view`/`table-view` 拆片复制 + 矩阵/月/周/时间线/看板/收件箱/检查器/顺延/计时组件适配合并；大文件拆 PR | 依赖 S1/S2；与 S4 写域不同可并行（shell vs Python） | 高：4 个文件 >400 行、5k+ 组件行；需按视图切 ≥15 片或人裁 |
| S6 | 日程助手接入真实会话 + `schedule_*` 工具（S9b），移除 S9a 本地演示文案/静态模型 chip；e2e/UAT/真实端点/变异/Learning Gate | 依赖 S4、S5 | 中高：会话壳复用、不新增内核协议；与内核边界测试 |

---

## 7. 待裁决 / 风险

| # | 事项 | 推荐默认 | 代价 / 需谁裁 |
| --- | --- | --- | --- |
| D-1 | **宿主 API 载体**：Python 宿主自持（A，推荐） vs vendored TS core + Node sidecar（B） vs 继续外部 workbench 服务（C，不选） | A | B 双运行时/门禁分裂/PR 超限；A 需把 827 行服务与测试移植成 Python，存在双实现漂移 → 用共享 JSON 夹具+契约测试钉；属方向/边界，建议 L3 确认 |
| D-2 | 是否给 shell 新增 `zod` 依赖（复制 domain schema 用） | 不新增；权威校验在 Python 宿主，shell 仅保留 TS 类型与显示校验 | 若坚持“原样复制 core schema”则需批准新运行时依赖（触发停点④） |
| D-3 | 大文件 400 行/20 文件硬约束如何处理 | 不豁免：大文件按逻辑拆片/重写为多个小模块（S5 拆 ≥15 片） | 耗时增加、与“原样复制”有偏差；若要整文件复制需人裁豁免 |
| D-4 | schedule 数据根与旧数据迁移方式 | 独立目录（如 `<workspace>/schedule/` 或 `MINIHNS_SCHEDULE_ROOT`），沿用 workbench JSON 布局；旧数据走现有 import（先备份、重复 id 拒绝） | 需要决定根路径与是否自动迁移；不写会话日志；跨设备/重启一致性 |
| D-5 | API 兼容范围：是否保留旧无 `expectedVersion` 的 last-write-wins 与旧响应体；是否保留 `MINIHNS_SCHEDULE_URL` 外部代理兼容开关 | 保留旧路由 LWW + 响应兼容；工具层强制 `expectedVersion`；移除默认外部依赖（可留显式开关，默认关闭） | 兼容代码增加分支；若彻底删外部代理，依赖旧 workbench 的本地环境会断 |
| D-6 | 命名冲突：现有 `mini_harness.schedule` 是**定时调度器（scheduler）** | 新模块用 `mini_harness.schedule_workbench`（排班工作台），与合同 08 的“排班=schedule / 调度器=scheduler”口径对齐并在模块 docstring 标注 | 若直接叫 `schedule` 会与 cron scheduler 混淆，后续命令/API 命名冲突 |
| D-7 | AI 工具默认暴露还是 opt-in；proposal reject 是否纳入（PR #6 附带） | 沿用 exp 现状默认注册；reject 纳入（pending 提案闭环必需） | opt-in 会降低可用性；默认暴露增加模型误用面，靠权限/策略兜底 |
| D-8 | E2E 基线 362 用例未实跑 | 在独立窗口跑一次 `pnpm --filter web exec playwright test` 留档（不占 3210/3211 冲突） | 需 Playwright 浏览器与构建时间；不跑则迁移前后只能比 unit/契约 |
| R-1 | 双实现漂移（TS 显示/纯函数 vs Python 权威校验） | Python 宿主单一写漏斗；shell 校验仅作提示；契约测试用同一批 workbench 值级夹具驱动两侧 | 中：需要维护夹具同步 |
| R-2 | S8a/S9a 现有测试全 mock，真实联调从未对冻结 workbench 跑通（§4.2） | S3/S4 先落真实端点验收再合 S5；禁止把 mock 绿当真实可用 | 高：若直接接外部服务会出现 404/绕过 AI 策略/无 CAS |
| R-3 | AI 权限绕过：模型能否经由 `schedule_update_item` 改 `aiWritePolicy`/审批 | 工具 schema 不含这些字段/工具；approve/reject 仅 UI 人类路径；写工具走 `mutates=True` 围栏 | 若后续新增导入/删除项目工具需重新评审 |
| R-4 | 幂等：无 `id` 的 create 重试会重复；pending 同 id 去重只覆盖显式 id | 工具描述要求可能重试时带稳定 `id`；S4 加测试覆盖 ITEM_EXISTS 与 pending 幂等 | 不支持不带 id 的强幂等；如需 `Idempotency-Key` 另立 ADR |
| R-5 | 排期/回收语义细节（跨天保长、清空时字段组合）在 workbench 原测试中部分只由 e2e 钉住 | 以 `use-rollover.ts`/`timeline-layout.ts`/`rollover.spec.ts` 的值为准转成宿主单测；S3 先补 RED 用例 | 中：漏一条会破坏 007.4 或 005.5 回归 |

---

## 8. 本次实测命令与证据

```text
# workbench（9d51e01 产品树，与 690eed0 产品源码一致）
pnpm install --frozen-lockfile     -> success (11.1s)
pnpm run test                      -> 38 test files, 260 tests passed (12.83s)
pnpm run typecheck                 -> exit 0
pnpm --filter @schedule-workbench/core run typecheck -> exit 0
pnpm --filter web run typecheck    -> exit 0
git diff --stat 9d51e01 origin/trial/agent-rd -> 11 files changed, 347 insertions(+), 36 deletions(-)
git status --short                 -> 空（CLEAN）

# mini-harness（仅 fetch 读远端引用，未改工作树）
git ls-remote origin               -> 确认 exp/agent-team-0.1.5=1d6c1b81、trial/agent-rd=4ecb2f8 等
git show origin/exp/agent-team-0.1.5:... -> 读取 S8a/S9a 组件、runtime/store、schedule_tools.py、08/09 文档
git status --short                 -> 空（MINI_CLEAN）；当前分支 trae/agent-9d19a830dc7784f1（未切换/未建分支）
```

**产物路径**：`/home/trae/plans/schedule-workbench-migration-20261229/PLAN.md`（本文件）。

**未做事项确认**：未修改两个仓库任何受版本控制文件；未创建产品分支；未合并/推送；未修改 workbench 源码；未跑 workbench E2E（已在 §3.1、§7 D-8 标注）。
