---
status: proposed
---

# schedule 适配层取 Node 适配进程 + workbench core 可改副本（双运行时）

**日期**：2026-12-30 · **基线**：mini-harness `origin/main@17a81158`（`change/workbench-migration-s2c` 已推 origin、未合）；schedule-workbench 冻结源 `trial/agent-rd@690eed0`。**本地仓库基线注记**：11 契约记本地 `233705f`；本地 main 现为 `04b6e1e`（`233705f` 是 initial import），本轮实测 `690eed0` 与 `04b6e1e` 的 `packages/`、`web/`、`src/`、`tests/cli`、`tests/skill` 产品源码零差异（`git diff --stat 690eed0 main -- packages web src tests/cli tests/skill` 空输出，measured），与 `main@9d51e01` 亦零产品差异。
**状态**：proposed，待人审；本文只确认形态与代价，不含实现代码。
**实现进展（2026-12-30）**：`schedule-integrations-config` 的 apply 已在分支 `change/schedule-integrations-config-impl`（自 `origin/main@17a81158` 切出；未 push、未开 PR、未合入）落地两件事——① `[integrations.schedule]`（`enabled` / `url` / `timeout`）按 P-1..P-4 同时门控六个 `schedule_*` 工具与 `host.py` 的 `/schedule/*` 代理；② §2 第 2 条的 A-7 现状缺口已补齐，补法归属＝工具侧生成（写工具必填 `reason` + 提问前现读 `GET /api/state` 产出状态 / schema / 上下文 / 改动理由）+ 内核派发钩子（`ToolDefinition.approval_brief`，并入 `detail` 与 `approval/request` 载荷新字段 `brief`）+ 壳审批条渲染（记录见 `openspec/changes/schedule-integrations-config/tasks.md`「A-7 补法归属（实现记录）」）。**本 ADR 的形态决策（Node 适配进程 + vendored core 副本）仍未实施**，`status` 保持 `proposed`；适配层与副本属另起的 PR。
**证据标注**：`measured` = 本轮在仓库或冻结源实测；`inferred` = 由实测推断；`待核` = 未核实，需人确认。

## 0. 一句话结论

按 11 契约（`docs/agent-team/11-schedule-adapter-contract-2026-12-30.md`）A-1：**schedule 适配层 = 一个 Node 适配进程 + workbench core 的可改副本（vendored，基线 `690eed0`）**，对外暴露 mini 契约面（HTTP + SSE）；**放弃** Python 自持（迁移规划 §4.3 方案 A）与纯 HTTP 转发（方案 C）。这是 09 §7 兜底条款要求的 ADR：vendored / 双栈「须立 ADR 记录双栈与同步代价，不得默认化」；同时它**改写迁移规划 §4.3 的 D-1 推荐（Python 宿主自持）与 §4.4 的「重写（宿主权威）」处置**（迁移规划原表两者均标「待裁决/待人确认」；A-1 已于 2026-12-30 经人审确认，D-1 由本 ADR 改写为方案 B，§4.4 处置按本 ADR 生效）。代价是双运行时与副本维护，逐项记录在下文，不默认化。

## 1. 上下文与依据

- **11 契约 A-1**（measured：契约 §1、§3、§8）：排班服务留在 workbench 侧（TS），mini 只经协议 + 适配层访问；不做 Python 重写、不动 mini 内核、不引入插件容器；运行假设单 agent、序列有序、last-write-wins。
- **09 §7**（measured）：默认选 B「本地服务 / 不选 vendored」；候选 A「vendored 包」的代价写明「mini 变成 Python + Node/TS 双运行时，生产需装 Node/tsx」「上游修复要反复 re-vendor，易漂移」「mypy/ruff/coverage 不覆盖 TS；需另建 Node 门禁」「单 PR 体积超 400 行/20 文件需豁免或大拆分」。§7 条件 6 的兜底原文：「若 mini 侧无法在发版对齐前完成 headless 服务抽取/适配，可临时降级为 vendored 包，但须立 ADR 记录双栈与同步代价，不得默认化（待核）」——本 ADR 即该 ADR。
- **09 §8**（measured）：`schedule-workbench` 冻结在 `trial/agent-rd@690eed0`，不再开 change/PR、不合入任何提交；能力改动（`refTaskId`、事件总线等）由 mini `exp` 承接，不回 workbench 改。
- **为什么不能纯转发/不能 Python 自持**：冻结源 `690eed0` 缺少 11 契约要求的全部新增面——`web/app/api` 16 个 route 无 `GET /items/{id}`（`items/[id]/route.ts` 只有 PUT/DELETE，measured）、无 `events`/`proposals` 路由、无 `expectedVersion`/CAS、无 `refTaskId`、无 `errorDetail`/`epoch`/`revision`（本轮 `git grep` 实测 core 与 `web/app/api` 无这些符号，仅注释里的 "undo" 字样）；`schedule-service.ts:142-145` 的 human 分支直接写、不建提案不写 audit（measured）。Python 自持则要把 827 行 `schedule-service.ts` 与既有测试（迁移规划 §2.3 记 260 条）重写为 Python，形成第二套实现与漂移风险。
- **与 `docs/handoff/workbench-migration-plan.md` §4.4 / §6.4 / §7 的改写对照**（本 ADR 生效后）：
  - §4.4 处置：`packages/core/src/application/schedule-service.ts`、`transfer.ts`、`json-files.ts` 由「重写（宿主权威）/重写（宿主）」改为 **vendored core 副本 + 补丁 P1/P2**；`web/app/api/**` 16 routes（1,023 行，迁移规划 §2.2 measured）由「重写（宿主路由）」改为 **适配进程实现 11 契约面（P3–P7）**；已迁入 shell 的纯函数/计算库（S1/S2/S2b/S2c）不变。
  - §6.4 切片：S3 从「宿主 Python 闭环」改为「适配层 + 契约」，S4 的 proposals 相关项取消（11 §7 原文）；S5/S6 的脚本/切片是否保留由后续实现 change 对齐，本 ADR 不裁。
  - §7 待裁决项：D-1 经 2026-12-30 人审确认（A-1）由本 ADR 改写为方案 B（Node 适配进程 + vendored core，即 D-1 表里的「vendored TS core + Node sidecar」）；D-3 的默认「不豁免」已被本次人审推翻：vendored core 1,494 行整包一个 PR 获一次豁免（仅限该 PR；适配层与补丁 P1–P7 另起 PR，见 §3 第 6 条）；D-2（shell 是否新增 zod）、D-4（数据根）、D-5（API 兼容范围与 `MINIHNS_SCHEDULE_URL` 兼容开关）、D-6（模块命名）归后续实现 change（其中 `MINIHNS_SCHEDULE_URL` 已裁 P-4（2026-12-30）：迁移窗口内配置 `url` 显式优先、env 兜底，窗口结束移除 env，env 优先级写入 spec）；D-7 的「工具默认暴露还是 opt-in」已裁 P-1（2026-12-30：`enabled` 缺省 `true`，保留现有工具面）；其附带项「proposal reject 是否纳入」仍由 P6（proposals 列表/approve/reject 端点不启用）覆盖；D-8（E2E 基线未跑）保持待核。

## 2. 决策

1. **A-1 形态**：Node 适配进程 + workbench core 可改副本（vendored，基线 `690eed0`），对外暴露 11 契约的 HTTP + SSE 面。宿主 `cli/host.py` 继续做同源代理（`/schedule/*`），`cli/web.py` 的 `/api/*` 泛化转发不变（measured：`host.py:674` `_schedule_proxy`；`web.py` 既有转发面无需按模块改）。
2. **不动的边界**：mini 内核（`loop` / `events` / `provider` / `session` / `tools` 管线 / `mini_harness.schedule` cron 调度器）、会话事件日志、A–F 六条不变量不改；排班数据不进会话事件日志；写操作一律 `mutates=True` 走 mini 既有审批门；**actor 由适配层在边界判定，不信转发来的头**（measured：`x-schedule-actor` 不在 `host.py:140-144` 的 `_SCHEDULE_STRIP`，也不在 `web.py:59-77` 的 `_FORWARD_STRIP`，浏览器请求可透传）。
   - **审批内容对齐（A-7 已采纳契约条款；详见 11 §7.1）**：保留审批门；`schedule_*` 写操作进入审批时，审批内容 SHALL 至少含 ①**状态**（目标 item 当前字段值与 `version`、是否已被他人改动/读取新鲜度）②**schema**（本次写入字段名/类型/必填约束、未知字段被 `z.object` 非 strict 静默丢弃的风险、是否级联影响 stage/project）③**上下文**（日期范围、项目/阶段、`refTaskId` 关联任务及摘要）④**改动理由**（agent 对本次改动的理由）。补法归属（工具侧 / 内核与壳 / 适配层如何组合）不在契约面定死，由实现 change 决定并记录。
   - **现状缺口（measured，实现阶段必须补齐，不因条款已采纳而视为已解决）**：审批载荷只有 `step_id`/`tool_call_id`/`name`/`arguments`（`turn_loop.py:394-405`；`HostApprovalGate` 不保留 `detail`，`session/host.py:1938-1955`）；schedule 工具无 `target_path`/`approval_detail` 覆写，审批 `question` 为空串（`schedule_tools.py:79-122`、`fences.py:412-415`、`dispatch.py:147-161`）；壳只渲染工具名与 `approvalTarget()`（仅识别 `command`/`file_path`/`path`/`task`，`Composer.tsx:352-360,447-499`），schedule 参数命中不到，不显示状态/schema/上下文/理由；`PendingApproval` 无 detail 字段（`core/pending.ts:32-39`），应答只回 `{decision}`（`stores/app.ts:1247-1276`、`runtime/controller.ts:201-214`）。
   - **补法归属（不在契约面定死，由实现 change 决定并记录）**：可能的落点包括工具侧（覆写 `approval_detail()`、加 `reason`、审批前预读目标 item）、内核/壳（载荷与渲染）及适配层（只读预检/校验）的组合；具体如何组合由实现 change 决定并记录，本 ADR 不预设固定方案。
3. **不做**：生命周期 / 热更新、插件容器、第三方代码进内核或壳上下文、模块反向调内核；不回写 schedule-workbench（09 §8）。
4. **壳端连带改动（11 §7，方案 A，归后续 change，不在本轮）**：契约面不暴露 proposals/approve/reject；壳收件箱**保留** `shell/src/components/schedule/Inbox.tsx:5-18` 待排期区，只删待确认子区及其数据链路——`shell/src/runtime/schedule.ts:53-63`（`fetchPendingProposals`/`decideProposal`）、`shell/src/stores/schedule.ts` 的 `pendingProposals`/`decide`/`loadPending`（:9,12,13,25,36-38,64,94-99）与 `entity === "proposal"` SSE 分支（:116）、`shell/src/components/schedule/Inbox.tsx:19-22`（连 :4/:6 取用点）；`shell/tests/schedule-views.test.tsx` 与 e2e `shell/e2e/schedule-fusion.spec.ts:142-175` 删或改写（e2e 断言依赖冻结源不存在的 202 pending / approve HTTP 契约）；**保留** `SchedulePane.tsx:34` 收件箱按钮与 `Inspector.tsx:46`「回收收件箱」（`inspector-to-inbox`）。若保留旧调用，未暴露的 `/schedule/proposals*` 会 404。壳现有 undo 栈（`stores/schedule.ts:70,81-85`）改调服务端 `/schedule/undo`、`/redo`（A-6 兼容期待核）。本 ADR 只记录归属，不实施。

## 3. 双运行时（Python + Node）与代价

- **形态**：mini 宿主/CLI/工具/壳仍 Python（壳为 React/TS 构建产物），排班 core 副本 + 适配进程是 Node/TS；core 使用 `node:fs` / `node:crypto` / `zod`（measured：`packages/core` 13 文件 / 1,494 行，迁移规划 §2.1；`storage/json-files.ts:1-3` 实测）。运行与开发都需要 Node 与 Node 依赖（生产需装 Node/tsx，09 §7 候选 A 表）。
- **接受的双栈代价**（不得默认化，逐项披露）：
  1. **工具链与依赖双份**：Python（uv）+ Node（pnpm/包锁）两套安装、锁文件与升级节奏；发布/部署体积与运行时要求增加 Node。
  2. **维护双实现边界**：同一边界两侧两种语言，跨仓契约只能靠契约测试与跨仓验收钉住。
  3. **上游同步代价**：副本不是自动跟随上游；上游 `690eed0` 已冻结，补丁清单与单向重放见 §4。
  4. **门禁分裂**：mypy / ruff / coverage 不覆盖 TS，需另加 tsc + vitest + 跨仓库验收，见 §5。
  5. **故障面**：适配进程失败、端口、token、版本偏移；上游不可达以结构化 `SCHEDULE_UNAVAILABLE`（retryable=true）返回，不崩回合（09 §7 候选 A 故障面行；08 §3 错误表）。
  6. **PR 体积（已裁：豁免，2026-12-30）**：副本 13 文件 / 1,494 行（measured）超过单 PR ≤400 行 / ≤20 文件（09 §7 条件 5）。人审已裁：豁免**仅限 vendored core 整包这一个 PR**；适配层与补丁 P1–P7 另起 PR，仍受 ≤400 行 / ≤20 文件约束。理由：§5 第 4 条（跨仓库验收，即 §5.4）要求「未修改文件与 `690eed0` 的 SHA-256 一致、修改文件差异只等于 P1–P7」（A-8 的收件箱落点参数由适配层映射到 core 既有接口，无需新增补丁，对账范围不扩大），整包进同一提交才能做漂移检查；迁移规划 D-3 的默认「不豁免」被本次人审推翻。
- **边界收敛**：只接受 loopback（09 §7 条件 4；11 §1；08 §3），无鉴权、不对外暴露；单写者假设（11 §0 / §2.1）；不做生命周期/热更新，进程启停与端口管理归实现 change（不写进本 ADR 的决策）。

## 4. 副本同步策略（A-5）

- **上游**：`schedule-workbench` `trial/agent-rd@690eed0` 只读、已冻结（09 §8，measured）；只做**单向重放**；禁止向 workbench 开 PR/分支/回写。
- **副本范围**：只 vendored `packages/core`（13 文件，measured）；`web/app/api/**` 16 route（1,023 行，迁移规划 §2.2 measured）与 `web/app/adapters/http-adapter.ts` 不进入副本，由适配进程按 11 契约面实现。
- **相对冻结源 `690eed0` 的补丁清单（全部有意偏差，随 ADR 落盘）**：

| # | 冻结源位置 | 补丁内容（不写实现代码） | 依据与实测 |
| --- | --- | --- | --- |
| P1 | `packages/core/src/domain/item.ts:106` `itemBaseSchema`（`z.object`，无 `.strict()`） | 增加可选 `refTaskId`（`schemaVersion` 保持 1，缺省即未关联）；正则与是否建索引已裁 A-3（2026-12-30）：与 item id 同款正则；先不建索引 | 11 §2、§3、§5；实测 `z.object` 未知字段被静默丢弃，必须改 schema |
| P2 | `packages/core/src/application/schedule-service.ts` | core 新增服务端权威 **undo/redo**：每次已提交写生成一条 undo 记录（操作类型 + 前像 + 受影响 id 集），落盘；新写清空 redo 栈；覆盖 item 增删改、project、stage（add/rename/recolor/move/delete 含级联清 `stageId`）、workspace 设置、timer 四动作（回写 `actualMinutes`）、import；clear-workspace 已裁排除出契约面；逆写按正向逆序、中途失败停在中间态并返回结构化错误、不自动回滚；undo/redo 也发 SSE、revision 各自 +1。**import 的逆操作**复用 `transfer.ts` 现有 `backupsRoot/<iso>` 整目录备份与 `listBackupDirs`（measured：`transfer.ts:32-72`，备份在 `:49-51`）；**clear-workspace 的冻结源 `web/app/api/clear-workspace/route.ts` 是 test-only 端点**（仅 `SCHEDULE_WORKBENCH_ENABLE_TEST_ENDPOINTS=1` 时启用，直接 `rm(getWorkspaceRoot())`、不建备份，measured）——**已裁（2026-12-30）：排除出契约面**，不纳入 undo/redo 覆盖。记录形状、落盘位置、栈深度、是否覆盖 timer 按 **A-2 已裁（2026-12-30）**：落盘并覆盖全部写操作（含 timer）；栈深度在实现 change 定有限值并记录 | 11 §4；实测 core 无 undo/redo 函数、16 route 无 undo 端点（`git grep` 实测仅注释）；clear-workspace 无备份实测 |
| P3 | 适配进程（不修改冻结源码） | 新增 `GET /schedule/items/{id}`：从 state 筛出该 item，不存在回 404 `SCHEDULE_ITEM_NOT_FOUND` | 11 §2、§3；实测 `web/app/api/items/[id]/route.ts` 只有 PUT/DELETE |
| P4 | 适配进程（不修改冻结源码） | 适配层自维护 `X-Schedule-Epoch` / `X-Schedule-Revision`（每个响应携带；已提交的写恰好 +1，校验失败/409/无写入不推进）；发 SSE `schedule/ready` / `changed` / `resync`（`Last-Event-ID: <epoch>:<revision>`）；错误信封同时带旧 `{"error": "..."}` 与 `errorDetail{code,detail,retryable,field,details,epoch,revision}`（measured：宿主现状仅 `{"error":{code,detail}}`，`host.py:319-321`）。SSE 重放缓冲范围与 `requiresResync` 触发条件按 **A-4 已裁（2026-12-30）**：单写者下缓冲最近 N 条，跳号即 `requiresResync`；N 由实现 change 定有限小值 | 11 §2.1、§3；实测冻结源无 events 路由、无 epoch/revision/errorDetail；壳消费端已就绪（measured：`stores/schedule.ts:101-117` 处理 epoch 变化、revision 回退、跳号与 `requiresResync`） |
| P5 | 适配进程（不修改冻结源码） | `PUT /schedule/items/{id}` 收到 `expectedVersion` 即忽略（LWW）仍回 200；CAS / 409 `SCHEDULE_VERSION_CONFLICT` 归未来迭代 | 11 §2、§3、§6.1；实测 core 全文无 CAS |
| P6 | 适配进程（不修改冻结源码） | 不启用 proposals 列表 / approve / reject / `X-Schedule-Actor: ai` / AI delete 409；契约面不暴露，走 human 语义；`PATCH /schedule/workspace` 不开放 `aiWritePolicy` 改写 | 11 §2、§3、§6；实测 `schedule-service.ts:142-145` human 分支直接写、不建提案不写 audit |
| P7 | 适配进程（不修改冻结源码） | `POST /schedule/items` 透传（允许显式 `id`，供 undo 恢复；`expectedVersion` 不适用）；`GET /schedule/export`、`POST /schedule/import`、projects/stages CRUD、timer 四动作透传 | 11 §2；实测 `items/route.ts` 已允许显式 `id`（undo restore 注释） |
- **A-8 收件箱落点参数不新增补丁**：冻结源 core 无显式 `inbox` 符号，但已具备写入/读取收件箱条目的全部能力——无日期 item 即 inbox 条目：`packages/core/src/domain/item.ts:106-141` 的 `plainDate` 可选；`packages/core/src/application/schedule-service.ts:119-178` `putItem` 直接落盘无日期 item，`:180-204` `listItems` 返回全部 canonical items（含无日期），`:306-314` `getItem`/`deleteItem`；web 侧收件箱只是无日期 item 的派生视图（`web/app/components/inbox.tsx:82` `filter((n) => !n.date)`、`web/app/api/items/route.ts:40`、`web/app/api/items/[id]/route.ts:177-198` 清除 `plainDate`）。因此 A-8 的「是否落收件箱」参数由适配层映射到 core 既有接口：落=写入时省略 `plainDate`（更新时清除），不落=带 `plainDate` 直写；`proposals` 列表 / approve / reject 端点仍按 P6 不启用。不需要新增补丁，对账范围仍为 P1–P7。

- **owner（A-5，已裁 2026-12-30）**：mini-harness `exp/agent-team-0.1.5` 侧 schedule 适配层维护者，单写者；workbench 仓库 `690eed0` 无写者。
- **同步节奏（A-5，已裁 2026-12-30）**：冻结期不做周期合并，只做单向重放 P1–P7；补丁清单随本 ADR + 副本代码的 `SOURCE`/manifest 记录（每文件上游路径 + `690eed0` 基线 + SHA-256，实现 change 落）；解冻或换基线走新 ADR 经人审后单向重放；每次补丁或重放都重跑 §5 全部门禁与跨仓验收。迁移规划 §2.3 的冻结源测试（`tests/core` 17 文件 / 92 用例，measured，本轮复核；`tests/web` 13 文件，迁移规划记 116 用例、本轮按直接 `test(` 计数得 113，口径待核）作为副本验收来源，不整体搬进上游。

## 5. 门禁分裂

- **既有 Python 门禁不覆盖 TS**：`scripts/gates.sh` 跑 `ruff format --diff src tests`、`ruff check src tests`、`mypy --strict src`、`coverage run -m pytest -q`（measured）；覆盖率门槛 `--fail-under=94` 在 `scripts/coverage-report.sh:15`（measured）——两者都看不到 vendored core 与适配层；09 §7 候选 A 表已写明「mypy/ruff/coverage 不覆盖 TS；需另建 Node 门禁」。
- **副本与适配层必须新增的验收**：
  1. `tsc --noEmit`（适配层 + 副本）退出码 0；
  2. `vitest run` 退出码 0，至少覆盖：从冻结源移植/复制的 `tests/core`（92 用例 baseline，measured）与必要的契约测试；
  3. 契约测试覆盖 11 §2 / §2.1 / §4：`GET /items/{id}`、LWW 忽略 `expectedVersion`、SSE `ready`/`changed`/`resync` 与 `Last-Event-ID`、`errorDetail`、epoch/revision 推进规则、undo/redo、`refTaskId`、proposals 不暴露；
  4. **跨仓库验收**：未修改文件与 `690eed0` 的 SHA-256 一致、修改文件差异只等于 P1–P7（漂移检查；对账范围不因 A-8 扩大）；以冻结源 `690eed0` 的 core/web 测试口径作参照（迁移规划 §3.1 命令与 §3.3 B1–B10 硬判据）；
  5. 与 08 §6 仍适用的 API-1..API-9 中属于 11 契约范围者对齐（如 API-1 `refTaskId`、API-6/8 等按 11 契约裁剪）。
- shell 既有 `cd shell && npx tsc --noEmit && npx vitest run` 门禁不变；Python 四道门不变（不新增第七个测试 seam，测试落既有 seam ② 工具契约与 ⑥ CLI 黑盒，11 §7）。

## 6. 选项对比与被否决的选项

**被否决的两条**：

- **Python 自持（迁移规划 §4.3 方案 A，09 §7「本地服务 / 不选择 vendored」的默认路径）**：需把 827 行 TS 服务与 260 条既有测试重写为 Python，工作量与双实现漂移风险大；且与 11 契约「排班服务留在 workbench 侧（TS）」不一致。
- **纯 HTTP 转发外部 workbench 服务（方案 C）**：要求冻结 workbench 服务继续运行，与其「只作迁移源、不再开发/运行」方向冲突；且 `690eed0` 缺 `GET item`、SSE、`errorDetail`、`expectedVersion`、`refTaskId`、proposals 等 11 契约能力（measured，见 §1），不能靠它满足现有壳契约。

**选中**：Node 适配进程 + 可改副本——复用冻结源 core 语义与测试，保持 mini 内核纯 Python、不引插件容器；代价按 §3 显式披露。

## 7. 回滚与代价

- **回滚**：停适配进程；回退 mini 暴露的 schedule 契约面；排班数据留在 workbench 工作区 JSON（`workspace.json` / `items` / `projects` / `proposals` / `audit`），不写会话事件日志，无数据迁移（09 §6 行，inferred，待实现确认）。副本与补丁是 git 跟踪代码，回滚即 revert；`690eed0` 只读不变。
- **不可逆点**：一旦落盘补丁（如 `refTaskId` 新字段），旧版 core 读到带新字段的 item 时按 `z.object` 非 strict 静默丢弃——数据不丢文件但字段语义降级（inferred，实现时需验证）；undo 记录落盘后旧版无对应读取器。

## 8. 决策记录（2026-12-30 已裁项）

| # | 事项 | 本 ADR 状态 |
| --- | --- | --- |
| A-1 | 适配层形态：Node 适配进程 + core 可改副本，放弃 Python 自持与纯 HTTP 转发 | **已裁：确认（2026-12-30）**：形态为独立 Node 适配进程 + workbench core 可改副本（vendored，基线 `690eed0`）；Python 自持与纯 HTTP 转发已否决 |
| A-2 | undo/redo 记录形状、落盘位置、栈深度、是否覆盖 timer | **已裁（2026-12-30）**：落盘并覆盖全部写操作；栈深度在实现 change 定有限值并记录 |
| A-3 | `refTaskId` 正则与是否索引 | **已裁（2026-12-30）**：与 item id 同款正则；先不建索引 |
| A-4 | SSE 重放缓冲范围与 `requiresResync` 触发条件 | **已裁（2026-12-30）**：单写者下缓冲最近 N 条，跳号即 `requiresResync`；N 由实现 change 定有限小值 |
| A-5 | 副本补丁清单 owner 与上游同步节奏 | **已裁（2026-12-30）**：owner 为 exp 侧适配层维护者（单写者）；冻结期不做周期合并，只做单向重放 P1–P7，补丁清单随 ADR + SOURCE manifest 记录；解冻或换基线走新 ADR |
| A-6 | 壳 undo 栈迁移兼容期 | **已裁（2026-12-30）**：一次性切换，不留双写 |
| — | vendored core 1,494 行超过 400 行/20 文件 PR 上限：豁免还是分批 | **已裁：豁免（2026-12-30）**——仅限 vendored core 整包这一个 PR；适配层与补丁 P1–P7 另起 PR，仍受 ≤400 行 / ≤20 文件约束；理由见 §3 第 6 条（§5.4 漂移检查），迁移规划 D-3 默认「不豁免」被本次人审推翻 |
| — | clear-workspace 是否进契约面及其撤销：冻结源该路由 test-only 且不建备份（measured） | **已裁（2026-12-30）**：排除出契约面（冻结源该路由 test-only 且不建备份） |
| A-7 | 审批内容对齐（状态/schema/上下文/改动理由）与补法归属 | **已采纳（2026-12-30）**：审批内容 SHALL 齐备状态 / schema / 上下文 / 改动理由（11 §7.1）；补法归属不在契约面定死，由实现 change 决定并记录；现状缺口（仅工具名 + 原始 arguments，见 §2.2）待实现阶段补齐，不视为已解决 |
| A-8 | 工具侧 proposals 对齐：写入 API 可选收件箱落点参数 + 会话内确认卡片（两列开关模型 + 全盘否定） | **已裁（2026-12-30，23:16 补充决定覆盖前款）**：确认卡实质是一张表格，每条日程写入一行，行内两个互相独立的开关——「是否采纳」与「是否落 inbox」，默认两个都勾选。逐条三种结果与默认行为：未采纳＝不执行（不写入）；采纳且落 inbox＝生成收件箱条目，由人在 workbench 自带 inbox 挑落点；采纳但不落 inbox＝直接落盘写入；默认两个都勾。agent 按人在卡片上两个开关的结果调用写入 API（落 inbox 用「是否落收件箱」参数；不落直接落盘）。除逐条开关外，卡片还支持「全盘否定」——人在卡片上填写意见，整批写入计划作废、一条都不执行（包括已勾选的），agent 依据意见重新生成一份新的日程安排提案卡片，新卡片重新走勾选。确认入口不是独立面板页，而是专属日程管理助手在会话里发出的一张消息卡片，形态与 mini 现有审批卡片一致，属于 mini 侧「选择类询问消息卡片」（询问人类并收集选择与意见的消息）；卡片逐条列出一批日程写入（写入计划／提案），每条一行 + 两个开关，默认两个都勾选；决策、规划、提案全部在 mini-harness（新的 sunday）侧完成。与 mini 审批门的关系：这张卡片就是 mini 审批门在日程写入上的呈现，每条必须展示 A-7 要求的四类信息（状态 / schema / 上下文 / 改动理由），否则审批门不成立；A-7 的现状缺口因此是卡片实现的前置。契约面只要求支持「整批否决 + 填写意见 + 重新生成」；更细的否决粒度（例如部分否决）、意见是否必填、重新生成的轮次上限由实现 change 定，不在契约面定死。形态约束：不新增独立面板页；壳不恢复已删的收件箱「待确认区」，11 §7「壳只删待确认区、保留待排期区」不变；卡片是复用现有审批卡片机制还是新增一种卡片类型，承载方式由实现 change 定，不在契约面定死。workbench 侧不启用 proposals 列表 / approve / reject 端点，也不需要 workbench 侧收件箱落地范围策略配置，P6 的「不启用 proposals/approve/reject、actor=ai」保持不变。两层交界：mini 审批门＝写权限闸门（能不能改、该不该改）；两个开关（是否采纳 / 是否落 inbox）＝agent 按人类决策传的参数，不是第二次授权；收件箱条目由人在 workbench 自带 inbox 中挑选落点（2026-12-30 已裁）。A-8 参数由适配层映射 core 既有接口，不新增补丁，对账范围仍为 P1–P7 |
| P-1 | `[integrations.schedule]` 的 `enabled` 默认值 | **已裁（2026-12-30）**：`true`（保留现有工具面） |
| P-2 | `enabled` 门控范围 | **已裁（2026-12-30）**：`schedule_*` 工具与 `host.py` 的 `/schedule/*` 代理同时门控 |
| P-3 | `timeout` 单位与语义 | **已裁（2026-12-30）**：秒、正有限浮点、缺省 `10.0`（覆盖读超时；connect/write/pool 维持 2/5/2） |
| P-4 | `MINIHNS_SCHEDULE_URL` 兼容窗口 | **已裁（2026-12-30）**：迁移窗口内配置 `url` 显式优先、env 兜底，窗口结束移除 env；env 优先级写进 spec |
| — | 壳 change 归属 | **已裁（2026-12-30）**：单独立壳 change；先做收件箱收窄，undo 改服务端等 A-2/A-6 与 P2 落地后再做 |
| — | 收件箱条目由人在哪里挑选 | **已裁（2026-12-30）**：由人在 workbench 自带的 inbox 里挑选——workbench 已有 inbox 产品功能，适配层做 API 对接即可，不需要新建收件箱 UI；mini 壳不恢复「待确认区」，方案 A（壳只删待确认区、保留待排期区）保持不变；11 §7 不改 |
| — | 未勾选条目的语义（不执行 vs 直接落盘写入） | **已裁（2026-12-30，23:13）**：语义由两个独立开关决定——未采纳＝不执行（不写入）；采纳且落 inbox＝生成收件箱条目由人在 workbench 自带 inbox 挑落点；采纳但不落 inbox＝直接落盘写入；不再需要人裁 |
