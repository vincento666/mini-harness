---
status: accepted（已人审，2027-01-01）
---

# schedule 适配层取 Node 适配进程 + workbench core 可改副本（双运行时）

**日期**：2026-12-30 · **基线**：mini-harness `origin/main@17a81158`（`change/workbench-migration-s2c` 已推 origin、未合）；schedule-workbench 冻结源 `trial/agent-rd@690eed0`。**本地仓库基线注记**：11 契约记本地 `233705f`；本地 main 现为 `04b6e1e`（`233705f` 是 initial import），本轮实测 `690eed0` 与 `04b6e1e` 的 `packages/`、`web/`、`src/`、`tests/cli`、`tests/skill` 产品源码零差异（`git diff --stat 690eed0 main -- packages web src tests/cli tests/skill` 空输出，measured），与 `main@9d51e01` 亦零产品差异。
**状态**：已人审（人审日期 2027-01-01）；本文只确认形态与代价，不含实现代码。
**实现进展（2026-12-30）**：`schedule-integrations-config` 的 apply 已在分支 `change/schedule-integrations-config-impl`（自 `origin/main@17a81158` 切出；未 push、未开 PR、未合入）落地两件事——① `[integrations.schedule]`（`enabled` / `url` / `timeout`）按 P-1..P-4 同时门控六个 `schedule_*` 工具与 `host.py` 的 `/schedule/*` 代理；② §2 第 2 条的 A-7 现状缺口已补齐，补法归属＝工具侧生成（写工具必填 `reason` + 提问前现读 `GET /api/state` 产出状态 / schema / 上下文 / 改动理由）+ 内核派发钩子（`ToolDefinition.approval_brief`，并入 `detail` 与 `approval/request` 载荷新字段 `brief`）+ 壳审批条渲染（记录见 `openspec/changes/schedule-integrations-config/tasks.md`「A-7 补法归属（实现记录）」）。**本 ADR 的形态决策（Node 适配进程 + vendored core 副本）仍未实施**；适配层与副本属另起的 PR（ADR 本身已于 2027-01-01 人审通过，`status` 见 frontmatter）。
**证据标注**：`measured` = 本轮在仓库或冻结源实测；`inferred` = 由实测推断；`待核` = 未核实，需人确认。
**同步记录（2027-01-02，CAS change）**：按 `openspec/changes/schedule-adapter-cas`（2027-01-02 人审 D-1…D-7 全按推荐）改 §4 补丁表——**P5 行改写**（原「`expectedVersion` 即忽略（LWW）」的口径由 P8 取代，确认卡路径那部分不动）、**新增 P8 行**（CAS 落在 core 副本 `schedule-service.ts`，比较与写在 per-root 串行队列内；适配层只做契约包装）；并把各处「P1–P7」的对账范围补为「P1–P7 与 P8」。**不新立 ADR**（人审 D-4）。
**同步记录（2027-01-01，只改文档）**：按 `docs/adr/0083-confirm-card-consumes-approval-gate.md`（第三轮修订 `51ae613b`）§9.2 清单与 2026-12-31 用户裁决同步本文：§2 第 2 条（审批门消费确认卡结论指针）、A-7 子条（收窄）、§4 A-8 段（落 inbox 参数不是凭证、冲突调整不得改它）、§4 P2（单行撤销）、§4 P5（确认卡路径不做 mini 侧预检、冲突按 workbench 返回码）、§8 A-8 行、§9.1（缺省成员名）。**frontmatter `status` 已按用户 2027-01-01 裁决升级为 `accepted`（已人审，人审日期 2027-01-01）；§8 豁免行与 §3 第 6 条里误写的「§5.4」编号已改为「§5 编号列表第 4 项」。** 已裁与未裁逐项见 §8 各行与 §9.1（§9.2）。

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
  - §7 待裁决项：D-1 经 2026-12-30 人审确认（A-1）由本 ADR 改写为方案 B（Node 适配进程 + vendored core，即 D-1 表里的「vendored TS core + Node sidecar」）；D-3 的默认「不豁免」已被本次人审推翻：vendored core 1,494 行整包一个 PR 获一次豁免（仅限该 PR；适配层与补丁 P1–P7 与 P8 另起 PR，见 §3 第 6 条）；D-2（shell 是否新增 zod）、D-4（数据根）、D-5（API 兼容范围与 `MINIHNS_SCHEDULE_URL` 兼容开关）、D-6（模块命名）归后续实现 change（其中 `MINIHNS_SCHEDULE_URL` 已裁 P-4（2026-12-30）：迁移窗口内配置 `url` 显式优先、env 兜底，窗口结束移除 env，env 优先级写入 spec）；D-7 的「工具默认暴露还是 opt-in」已裁 P-1（2026-12-30：`enabled` 缺省 `true`，保留现有工具面）；其附带项「proposal reject 是否纳入」仍由 P6（proposals 列表/approve/reject 端点不启用）覆盖；D-8（E2E 基线未跑）保持待核。

## 2. 决策

1. **A-1 形态**：Node 适配进程 + workbench core 可改副本（vendored，基线 `690eed0`），对外暴露 11 契约的 HTTP + SSE 面。宿主 `cli/host.py` 继续做同源代理（`/schedule/*`），`cli/web.py` 的 `/api/*` 泛化转发不变（measured：`host.py:674` `_schedule_proxy`；`web.py` 既有转发面无需按模块改）。
2. **不动的边界**：mini 内核（`loop` / `events` / `provider` / `session` / `tools` 管线 / `mini_harness.schedule` cron 调度器）、会话事件日志、A–F 六条不变量不改；**不得为排班新立 durable 日志／事件类型**，确认卡计划正文不落盘、只在进程内存（按 `plan_id`），工具调用与返回按内核既有事件记录（2026-12-31 22:0x 澄清；与 11 §1 同步）；排班数据本身不进会话事件日志；写操作一律 `mutates=True` 走 mini 既有审批门——**经确认卡（`mode:'plan'`）批准的 item 写，审批门消费确认卡结论、不再逐条弹审批，其余写操作不变**（`docs/adr/0083-confirm-card-consumes-approval-gate.md` §2／§3；该判定为「对不变量 E 的解释」、ADR-0083 已人审 2027-01-01）；**actor 由适配层在边界判定，不信转发来的头**（measured：`x-schedule-actor` 不在 `host.py:140-144` 的 `_SCHEDULE_STRIP`，也不在 `web.py:59-77` 的 `_FORWARD_STRIP`，浏览器请求可透传）。
   - **审批内容对齐（A-7 已采纳契约条款；详见 11 §7.1）**：保留审批门；`schedule_*` 写操作进入审批时，审批内容 SHALL 至少含 ①**状态**（目标 item 当前字段值与 `version`、是否已被他人改动/读取新鲜度）②**schema**（本次写入字段名/类型/必填约束、未知字段被 `z.object` 非 strict 静默丢弃的风险、是否级联影响 stage/project）③**上下文**（日期范围、项目/阶段、`refTaskId` 关联任务及摘要）④**改动理由**（agent 对本次改动的理由）。补法归属（工具侧 / 内核与壳 / 适配层如何组合）不在契约面定死，由实现 change 决定并记录。
     - **收窄（2026-12-31 16:48 用户改口径；对 2026-12-30 20:46 A-7 裁决的部分推翻；ADR-0083 §9.2 第 2 项）**：四类信息要求**保留给非确认卡路径的逐条 mini 审批门**（审批条内容仍须齐备），**确认卡路径（`mode:'plan'`）豁免展示**；确认卡路径「审批门成立」的前提＝人**逐行可见待审条目本身**（时间／项目／操作／冲突）+ ADR-0083 §3.3 的 G0–G2、G4–G5 其余各条（G3 已于 16:53 取消）。**用户 2026-12-31 18:3x 已裁（O-6）：A-7 不整体去掉**——四类信息保留给非确认卡路径的逐条审批门、确认卡路径豁免展示；ADR-0083 已人审（2027-01-01），其 §10 O-6 行已按 2026-12-31 18:3x 裁决标为已裁。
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
  6. **PR 体积（已裁：豁免，2026-12-30）**：副本 13 文件 / 1,494 行（measured）超过单 PR ≤400 行 / ≤20 文件（09 §7 条件 5）。人审已裁：豁免**仅限 vendored core 整包这一个 PR**；适配层与补丁 P1–P7 与 P8 另起 PR，仍受 ≤400 行 / ≤20 文件约束。理由：§5 编号列表第 4 条（跨仓库验收）要求「未修改文件与 `690eed0` 的 SHA-256 一致、修改文件差异只等于 P1–P7 与 P8」（A-8 的收件箱落点参数由适配层映射到 core 既有接口，无需新增补丁，对账范围不扩大），整包进同一提交才能做漂移检查；迁移规划 D-3 的默认「不豁免」被本次人审推翻。
- **边界收敛**：只接受 loopback（09 §7 条件 4；11 §1；08 §3），无鉴权、不对外暴露；单写者假设（11 §0 / §2.1）；不做生命周期/热更新，进程启停与端口管理归实现 change（不写进本 ADR 的决策）。

## 4. 副本同步策略（A-5）

- **上游**：`schedule-workbench` `trial/agent-rd@690eed0` 只读、已冻结（09 §8，measured）；只做**单向重放**；禁止向 workbench 开 PR/分支/回写。
- **副本范围**：只 vendored `packages/core`（13 文件，measured）；`web/app/api/**` 16 route（1,023 行，迁移规划 §2.2 measured）与 `web/app/adapters/http-adapter.ts` 不进入副本，由适配进程按 11 契约面实现。
- **相对冻结源 `690eed0` 的补丁清单（全部有意偏差，随 ADR 落盘）**：

| # | 冻结源位置 | 补丁内容（不写实现代码） | 依据与实测 |
| --- | --- | --- | --- |
| P1 | `packages/core/src/domain/item.ts:106` `itemBaseSchema`（`z.object`，无 `.strict()`） | 增加可选 `refTaskId`（`schemaVersion` 保持 1，缺省即未关联）；正则与是否建索引已裁 A-3（2026-12-30）：与 item id 同款正则；先不建索引 | 11 §2、§3、§5；实测 `z.object` 未知字段被静默丢弃，必须改 schema |
| P2 | `packages/core/src/application/schedule-service.ts` | core 新增服务端权威 **undo/redo**：每次已提交写生成一条 undo 记录（操作类型 + 前像 + 受影响 id 集），落盘；新写清空 redo 栈；覆盖 item 增删改、project、stage（add/rename/recolor/move/delete 含级联清 `stageId`）、workspace 设置、timer 四动作（回写 `actualMinutes`）、import；clear-workspace 已裁排除出契约面；逆写按正向逆序、中途失败停在中间态并返回结构化错误、不自动回滚；undo/redo 也发 SSE、revision 各自 +1。**import 的逆操作**复用 `transfer.ts` 现有 `backupsRoot/<iso>` 整目录备份与 `listBackupDirs`（measured：`transfer.ts:32-72`，备份在 `:49-51`）；**clear-workspace 的冻结源 `web/app/api/clear-workspace/route.ts` 是 test-only 端点**（仅 `SCHEDULE_WORKBENCH_ENABLE_TEST_ENDPOINTS=1` 时启用，直接 `rm(getWorkspaceRoot())`、不建备份，measured）——**已裁（2026-12-30）：排除出契约面**，不纳入 undo/redo 覆盖。记录形状、落盘位置、栈深度、是否覆盖 timer 按 **A-2 已裁（2026-12-30）**：落盘并覆盖全部写操作（含 timer）；栈深度在实现 change 定有限值并记录。**撤销不做整批（2026-12-31 16:53 用户已裁；ADR-0083 §9.2 第 5 项）**：**不提供「撤销整批」入口**，只做单行撤销（服务端一次 undo 撤一条已提交的写），**不得引入批量 undo 语义**；**失败状态码（2027-01-01 复核口径，实现分支实测）**：逆写中途失败回 **409 `SCHEDULE_UNDO_FAILED` / `SCHEDULE_REDO_FAILED`**、`retryable=false`，空栈回 409、不推进 revision | 11 §4；实测 core 无 undo/redo 函数、16 route 无 undo 端点（`git grep` 实测仅注释）；clear-workspace 无备份实测 |
| P3 | 适配进程（不修改冻结源码） | 新增 `GET /schedule/items/{id}`：从 state 筛出该 item，不存在回 404 `SCHEDULE_ITEM_NOT_FOUND` | 11 §2、§3；实测 `web/app/api/items/[id]/route.ts` 只有 PUT/DELETE |
| P4 | 适配进程（不修改冻结源码） | 适配层自维护 `X-Schedule-Epoch` / `X-Schedule-Revision`（每个响应携带；已提交的写恰好 +1，校验失败/409/无写入不推进）；发 SSE `schedule/ready` / `changed` / `resync`（`Last-Event-ID: <epoch>:<revision>`）；错误信封同时带旧 `{"error": "..."}` 与 `errorDetail{code,detail,retryable,field,details,epoch,revision}`（measured：宿主现状仅 `{"error":{code,detail}}`，`host.py:319-321`）。SSE 重放缓冲范围与 `requiresResync` 触发条件按 **A-4 已裁（2026-12-30）**：单写者下缓冲最近 N 条，跳号即 `requiresResync`；N 由实现 change 定有限小值 | 11 §2.1、§3；实测冻结源无 events 路由、无 epoch/revision/errorDetail；壳消费端已就绪（measured：`stores/schedule.ts:101-117` 处理 epoch 变化、revision 回退、跳号与 `requiresResync`） |
| P5 | 适配进程（不修改冻结源码） | **P5 保留 + CAS 移入 P8（2027-01-02 人审 D-2／D-4，`schedule-adapter-cas` change）**：原「`PUT /schedule/items/{id}` 收到 `expectedVersion` 即忽略（LWW）仍回 200；CAS 归未来迭代」的口径**由 P8 取代**——`expectedVersion` 不再被忽略，CAS 判定与落点见 P8 行。**确认卡路径（2026-12-31 16:53／16:55 用户已裁；ADR-0083 §9.2 第 6 项）**：**不做 mini 侧预检**（原 G3 取消，计划内部不冲突就直接写）；写入冲突以 **workbench 返回码**为权威判定（如「已有计划无法覆盖」），冲突后 agent 在**同一 intent 内**（同一目标条目 + 同一操作类型，仅时间／时长可调）调整并重试覆盖、**不回落逐条审批门、不整批中止**，余下勾选行照常执行；**调整后的实际写入结果必须回卡可见**；换目标／换操作类型／改落 inbox 参数必须重新勾选（ADR-0083 §3.4） | 11 §2、§3、§6.1；实测 core 全文无 CAS；CAS 落点见 P8 |
| P6 | 适配进程（不修改冻结源码） | 不启用 proposals 列表 / approve / reject / `X-Schedule-Actor: ai` / AI delete 409；契约面不暴露，走 human 语义；`PATCH /schedule/workspace` 不开放 `aiWritePolicy` 改写（**仅带 `aiWritePolicy` 回 400 `SCHEDULE_INVALID_INPUT` 且零写入；随有效字段同提交时忽略该字段**，见 §9.2 第 3 条与 11 §2／§9.1） | 11 §2、§3、§6；实测 `schedule-service.ts:142-145` human 分支直接写、不建提案不写 audit |
| P7 | 适配进程（不修改冻结源码） | `POST /schedule/items` 透传（允许显式 `id`，供 undo 恢复；`expectedVersion` 不适用）；`GET /schedule/export`、`POST /schedule/import`、projects/stages CRUD、timer 四动作透传 | 11 §2；实测 `items/route.ts` 已允许显式 `id`（undo restore 注释） |
| **P8** | **core 副本**（`packages/core/src/application/schedule-service.ts`，叠加在 P2 之上）+ 适配层薄包装 | **CAS（compare-and-swap）**：副本的 `putItem` / `deleteItem` 接受可选 `expectedVersion`，**比较与写落在同一 per-root 串行队列内**（复用 `serialize`），与目标 item 当前 `version` 不等即抛 `SCHEDULE_VERSION_CONFLICT`（`version conflict for {id}: expected {x}, found {y}`，带 `field="expectedVersion"`、`details={expectedVersion,actualVersion}`），**不落盘、不写 audit、不写 undo journal、不推进 revision、不发 SSE `changed`**；省略 `expectedVersion` 保持 LWW；非法值（非正整数）回 400 `SCHEDULE_INVALID_INPUT`、零写入；创建态 `POST` 带 `expectedVersion` 回 400、零写入（不静默忽略）。适配层只做契约包装：解析 body/查询参数、映射 409 与双形状错误信封，不做队列外的前置比较（避免 TOCTOU）。**落点选择理由**：只有把比较放进 core 的串行队列才是原子 CAS；副本可改是 A-1 已裁形态，故走补丁登记与漂移对账通道，不新立 ADR（人审 D-4） | 11 §2、§3、§6.1；08 契约 §2／§3（`SCHEDULE_VERSION_CONFLICT` 与 `details` 形状是 08 契约既有码，本 change 是**实现**它而非新造码）；人审 D-1…D-7（2027-01-02，全按推荐）；实测见 `openspec/changes/schedule-adapter-cas/tasks.md` §2／§3 |
- **A-8 收件箱落点参数不是凭证（2026-12-31 16:55 口径；ADR-0083 §9.2 第 4 项）**：该参数**不是凭证**、也不是第二次授权；凭证只由采纳勾选产生（`(plan_id, row_id)`，ADR-0083 §3.1）；**冲突调整重试不得改落 inbox 参数**（16:55 口径：仅时间／时长可调；改落 inbox 参数属超出 intent 范围，必须重新勾选）。
- **A-8 收件箱落点参数不新增补丁**：冻结源 core 无显式 `inbox` 符号，但已具备写入/读取收件箱条目的全部能力——无日期 item 即 inbox 条目：`packages/core/src/domain/item.ts:106-141` 的 `plainDate` 可选；`packages/core/src/application/schedule-service.ts:119-178` `putItem` 直接落盘无日期 item，`:180-204` `listItems` 返回全部 canonical items（含无日期），`:306-314` `getItem`/`deleteItem`；web 侧收件箱只是无日期 item 的派生视图（`web/app/components/inbox.tsx:82` `filter((n) => !n.date)`、`web/app/api/items/route.ts:40`、`web/app/api/items/[id]/route.ts:177-198` 清除 `plainDate`）。因此 A-8 的「是否落收件箱」参数由适配层映射到 core 既有接口：落=写入时省略 `plainDate`（更新时清除），不落=带 `plainDate` 直写；`proposals` 列表 / approve / reject 端点仍按 P6 不启用。不需要新增补丁，对账范围仍为 P1–P7 与 P8。

- **owner（A-5，已裁 2026-12-30）**：mini-harness `exp/agent-team-0.1.5` 侧 schedule 适配层维护者，单写者；workbench 仓库 `690eed0` 无写者。
- **同步节奏（A-5，已裁 2026-12-30）**：冻结期不做周期合并，只做单向重放 P1–P7 与 P8；补丁清单随本 ADR + 副本代码的 `SOURCE`/manifest 记录（每文件上游路径 + `690eed0` 基线 + SHA-256，实现 change 落）；解冻或换基线走新 ADR 经人审后单向重放；每次补丁或重放都重跑 §5 全部门禁与跨仓验收。迁移规划 §2.3 的冻结源测试（`tests/core` 17 文件 / 92 用例，measured，本轮复核；`tests/web` 13 文件，迁移规划记 116 用例、本轮按直接 `test(` 计数得 113，口径待核）作为副本验收来源，不整体搬进上游。

## 5. 门禁分裂

- **既有 Python 门禁不覆盖 TS**：`scripts/gates.sh` 跑 `ruff format --diff src tests`、`ruff check src tests`、`mypy --strict src`、`coverage run -m pytest -q`（measured）；覆盖率门槛 `--fail-under=94` 在 `scripts/coverage-report.sh:15`（measured）——两者都看不到 vendored core 与适配层；09 §7 候选 A 表已写明「mypy/ruff/coverage 不覆盖 TS；需另建 Node 门禁」。
- **副本与适配层必须新增的验收**：
  1. `tsc --noEmit`（适配层 + 副本）退出码 0；
  2. `vitest run` 退出码 0，至少覆盖：从冻结源移植/复制的 `tests/core`（92 用例 baseline，measured）与必要的契约测试；
  3. 契约测试覆盖 11 §2 / §2.1 / §4：`GET /items/{id}`、LWW 忽略 `expectedVersion`、SSE `ready`/`changed`/`resync` 与 `Last-Event-ID`、`errorDetail`、epoch/revision 推进规则、undo/redo、`refTaskId`、proposals 不暴露；
  4. **跨仓库验收**：未修改文件与 `690eed0` 的 SHA-256 一致、修改文件差异只等于 P1–P7 与 P8（漂移检查；对账范围不因 A-8 扩大）；以冻结源 `690eed0` 的 core/web 测试口径作参照（迁移规划 §3.1 命令与 §3.3 B1–B10 硬判据）；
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
| A-5 | 副本补丁清单 owner 与上游同步节奏 | **已裁（2026-12-30）**：owner 为 exp 侧适配层维护者（单写者）；冻结期不做周期合并，只做单向重放 P1–P7 与 P8，补丁清单随 ADR + SOURCE manifest 记录；解冻或换基线走新 ADR |
| A-6 | 壳 undo 栈迁移兼容期 | **已裁（2026-12-30）**：一次性切换，不留双写 |
| — | vendored core 1,494 行超过 400 行/20 文件 PR 上限：豁免还是分批 | **已裁：豁免（2026-12-30）**——仅限 vendored core 整包这一个 PR；适配层与补丁 P1–P7 与 P8 另起 PR，仍受 ≤400 行 / ≤20 文件约束；理由见 §3 第 6 条（§5 编号列表第 4 项「跨仓库验收」漂移检查），迁移规划 D-3 默认「不豁免」被本次人审推翻 |
| — | clear-workspace 是否进契约面及其撤销：冻结源该路由 test-only 且不建备份（measured） | **已裁（2026-12-30）**：排除出契约面（冻结源该路由 test-only 且不建备份） |
| A-7 | 审批内容对齐（状态/schema/上下文/改动理由）与补法归属 | **已采纳（2026-12-30）**：审批内容 SHALL 齐备状态 / schema / 上下文 / 改动理由（11 §7.1）；补法归属不在契约面定死，由实现 change 决定并记录；现状缺口（仅工具名 + 原始 arguments，见 §2.2）待实现阶段补齐，不视为已解决 |
| A-8 | 工具侧 proposals 对齐：写入 API 可选收件箱落点参数 + 会话内确认卡片（两列开关模型 + 全盘否定） | **已裁（2026-12-30，23:16 补充决定覆盖前款）**：确认卡实质是一张表格，每条日程写入一行，行内两个互相独立的开关——「是否采纳」与「是否落 inbox」，**采纳默认勾选、落 inbox 默认关**（**2026-12-31 11:0x 用户改默认值，推翻 2026-12-30 23:16 的「默认两个都勾选」**）。逐条三种结果与默认行为：未采纳＝不执行（不写入）；采纳且落 inbox＝生成收件箱条目，由人在 workbench 自带 inbox 挑落点；采纳但不落 inbox＝直接落盘写入；**默认：采纳默认勾选、落 inbox 默认关**。agent 按人在卡片上两个开关的结果调用写入 API（落 inbox 用「是否落收件箱」参数；不落直接落盘）。除逐条开关外，卡片还支持「全盘否定」——人在卡片上填写意见，整批写入计划作废、一条都不执行（包括已勾选的），agent 依据意见重新生成一份新的日程安排提案卡片，新卡片重新走勾选。确认入口不是独立面板页，而是专属日程管理助手在会话里发出的一张消息卡片，形态与 mini 现有审批卡片一致，属于 mini 侧「选择类询问消息卡片」（询问人类并收集选择与意见的消息）；卡片逐条列出一批日程写入（写入计划／提案），每条一行 + 两个开关，采纳默认勾选、落 inbox 默认关；决策、规划、提案全部在 mini-harness（新的 sunday）侧完成。与 mini 审批门的关系：这张卡片就是 mini 审批门在日程写入上的呈现；**审批门成立的前提＝人逐行可见待审条目本身（时间／项目／操作／冲突）+ G0–G2、G4–G5 其余各条**（删去「每条必须展示四类信息，否则审批门不成立」；**2026-12-31 16:48：对 2026-12-30 20:46 A-7／A-8 裁决的部分推翻**；G3 已于 16:53 取消）。**凭证机制与 intent 1:1**：人在卡上勾选采纳＝批准，凭证＝一条「已采纳的计划行」`(plan_id, row_id)`，由人的动作产生、不跨计划／会话／agent 复用；批准范围按 **intent 1:1**——同一目标条目 + 同一操作类型内允许冲突后调整时间／时长重试，换目标／换操作类型／改落 inbox 参数必须重新勾选（`docs/adr/0083-confirm-card-consumes-approval-gate.md` §3、§3.4）。契约面只要求支持「整批否决 + 填写意见 + 重新生成」：**整批否决＝该 `plan_id` 全部凭证作废、一条都不执行（含已勾选的）；重新生成＝新 `plan_id` 重新走勾选，旧计划不可复活；意见走引用回复、不新增卡片内意见输入框**，按「**支持意见、不强制必填**」记录；更细的否决粒度（例如部分否决）、重新生成的轮次上限由实现 change 定，不在契约面定死。形态约束：不新增独立面板页；壳不恢复已删的收件箱「待确认区」，11 §7「壳只删待确认区、保留待排期区」不变；卡片是复用现有审批卡片机制还是新增一种卡片类型，承载方式由实现 change 定，不在契约面定死。workbench 侧不启用 proposals 列表 / approve / reject 端点，也不需要 workbench 侧收件箱落地范围策略配置，P6 的「不启用 proposals/approve/reject、actor=ai」保持不变。两层交界：mini 审批门＝写权限闸门（能不能改、该不该改）；两个开关（是否采纳 / 是否落 inbox）＝agent 按人类决策传的参数，不是第二次授权；收件箱条目由人在 workbench 自带 inbox 中挑选落点（2026-12-30 已裁）。A-8 参数由适配层映射 core 既有接口，不新增补丁，对账范围仍为 P1–P7 与 P8 |
| P-1 | `[integrations.schedule]` 的 `enabled` 默认值 | **已裁（2026-12-30）**：`true`（保留现有工具面） |
| P-2 | `enabled` 门控范围 | **已裁（2026-12-30）**：`schedule_*` 工具与 `host.py` 的 `/schedule/*` 代理同时门控 |
| P-3 | `timeout` 单位与语义 | **已裁（2026-12-30）**：秒、正有限浮点、缺省 `10.0`（覆盖读超时；connect/write/pool 维持 2/5/2） |
| P-4 | `MINIHNS_SCHEDULE_URL` 兼容窗口 | **已裁（2026-12-30）**：迁移窗口内配置 `url` 显式优先、env 兜底，窗口结束移除 env；env 优先级写进 spec |
| — | 壳 change 归属 | **已裁（2026-12-30）**：单独立壳 change；先做收件箱收窄，undo 改服务端等 A-2/A-6 与 P2 落地后再做 |
| — | 收件箱条目由人在哪里挑选 | **已裁（2026-12-30）**：由人在 workbench 自带的 inbox 里挑选——workbench 已有 inbox 产品功能，适配层做 API 对接即可，不需要新建收件箱 UI；mini 壳不恢复「待确认区」，方案 A（壳只删待确认区、保留待排期区）保持不变；11 §7 不改 |
| — | 未勾选条目的语义（不执行 vs 直接落盘写入） | **已裁（2026-12-30，23:13）**：语义由两个独立开关决定——未采纳＝不执行（不写入）；采纳且落 inbox＝生成收件箱条目由人在 workbench 自带 inbox 挑落点；采纳但不落 inbox＝直接落盘写入；不再需要人裁 |

**2026-12-31 裁决补充（只增不改，逐项标状态；ADR-0083 §9 与用户 2026-12-31 裁决）**

| # | 事项 | 本 ADR 状态 |
| --- | --- | --- |
| — | 确认卡与日程卡的关系 | **已裁（2026-12-31 11:0x）**：同一张卡——`kind:'schedule'` 一种卡片类型，内部加批量模式 `mode:'plan'`；行内两个独立控件（采纳默认勾选、落 inbox 默认关）；表头＝单个三态 inbox 开关 + 文字描述，不做长按拖动；不新增卡片内意见输入框（意见走引用回复）；卡片头不加批次摘要、`planId` 不渲染、计划级改动理由不展示 |
| — | 审批门消费确认卡结论（对不变量 E 的解释） | **已裁（2026-12-31 18:3x 用户接受 ADR-0083 判「解释」不修订 E；ADR-0083 §2／§3）**：人在卡上勾选＝批准，审批门凭确认卡凭证返回批准、不再逐条弹审批；凭证 `(plan_id,row_id)` 由人的动作产生；护栏 G0–G2、G4–G5（G3 已取消）。**该「解释」判定已人审确认（ADR-0083 O-7 已接受，ADR-0083 已人审 2027-01-01）** |
| — | 撤销粒度 | **已裁（2026-12-31 16:53）**：不提供「撤销整批」入口，只做单行撤销（见 §4 P2）；不得引入批量 undo 语义 |
| — | 冲突判定与调整重试 | **已裁（2026-12-31 16:53／16:55）**：确认卡路径不做 mini 侧预检（原 G3 取消）；冲突以 workbench 返回码为权威判定；同一 intent 内（同一目标条目 + 同一操作类型，仅时间／时长可调）调整重试覆盖、不回落逐条审批门、不整批中止；结果回卡可见；换目标／换操作类型／改落 inbox 参数必须重新勾选（见 §4 P5、§4 A-8 段） |
| — | 确认卡过期与计时器 | **已裁（2026-12-31 16:53／18:3x）**：同提问卡机制但不持久化——进程结束即销毁、立刻过期；计划正文进程内存暂存（按 `plan_id`）、不落盘、不进会话事件日志；过期判定惰性、不新增独立定时器；过期后该 `plan_id` 全部凭证失效、只留「重新生成」。**TTL 值、重试上限、计划态改计划行后凭证是否作废、成员只读是否不持有凭证（ADR-0083 O-2…O-5）按建议口径由实现 change 定并写进 spec，契约面未钉具体值** |
| — | 排班日志与事件口径 | **已裁（2026-12-31 22:0x 澄清）**：不得为排班新立 durable 日志／事件类型；确认卡计划正文不落盘、只在进程内存（按 `plan_id`）；工具调用与返回按内核既有事件记录（`tool/call` / `tool/result` 落 durable 属正常）；读工具回显整份排班、非确认卡写路径的参数与结果保持既有行为，不必脱敏 |
| — | 适配层缺省成员名 | **已裁（2026-12-31 16:14）**：开启团队维度且未传 `memberName` 时给 `"Member"`（冻结源 `strings.settings.teamMemberDefaultName` 为「我」）——**差异有意为之、不追随冻结源**，见 §9.1 |
| — | O-6 / O-7 / O-8 / O-9 | **用户 2026-12-31 18:3x 已裁**：**O-6** A-7 不整体去掉（四类信息保留给非确认卡路径的逐条审批门、确认卡路径豁免展示）；**O-7** 接受 ADR-0083 判「解释」不修订 E；**O-8** 惰性判定、不新增独立定时器；**O-9** 不得新造事件类型（确实必须新增才能留痕属协议变更，停下回报待人审）。**ADR-0083 已人审（2027-01-01），其 §10 表已按 2026-12-31 18:3x 裁决回改：O-6/O-7/O-8/O-9 标为已裁** |
| — | O-2 / O-3 / O-4 / O-5 | **按建议口径由实现 change 定并写进 spec（18:3x ⑥）；契约面未钉具体值**（ADR-0083 §10 已改为「按建议口径由实现 change 定并写进 spec」）：**O-2** TTL 值、**O-3** 重试上限与已成功行不重跑、**O-4** 计划态调整时间后凭证作废、**O-5** 成员只读是否不持有凭证 |

## 9. 适配层契约口径

### 9.1 缺省成员名（2026-12-31 16:14 用户已裁，有意为之，不追随冻结源）

- **口径**：`PATCH /schedule/workspace` 开启团队维度（`enableTeam: true`）且**未传 `memberName`** 时，适配层给 **`"Member"`**。
- **与冻结源差异**：冻结源 `strings.settings.teamMemberDefaultName` 为「我」；本 ADR 有意**不追随**冻结源，统一用 `"Member"`。
- **不要当成 bug 去对齐**：这是 2026-12-31 16:14 用户已裁口径（「统一用 `"Member"`，不改」），以后不把它当 bug 去「对齐冻结源」。
- **实测锚点**：`sidecar/schedule-adapter/src/adapter.ts:300` `const rawName = patch.memberName === undefined ? "Member" : patch.memberName;`（实现分支 `change/schedule-vendored-core`；未传或非空串按原值 trim 后写入，空串/非字符串回 400 `SCHEDULE_INVALID_INPUT`）。

### 9.2 复核遗留四条（与 11 契约 §9.1 一致；只写口径，不改 P1–P7 与 P8 范围）

| # | 事项 | 口径 | 现状实测 | ADR-0082 原措辞是否覆盖 |
| --- | --- | --- | --- | --- |
| 1 | 多字段 PATCH 的 revision 计数 | `PATCH /schedule/workspace` 每个有效字段各自落到一次 core 写、各推进一次 revision 并发一条 `schedule/changed`；两个合法字段 → revision +2；「一次写恰好 +1」＝一次 core 写，不是一次 HTTP 请求 | `adapter.ts:310-316` 逐次 `commitWrite` + `advance` | 覆盖不全（P4 写「已提交的写恰好 +1」有两种读法）→ 以 11 契约 §2.1／§9.1 为准 |
| 2 | undo / redo 失败的 HTTP 状态码 | 逆写中途失败（停在中间态）回 **409 `SCHEDULE_UNDO_FAILED` / `SCHEDULE_REDO_FAILED`**、`retryable=false`；空栈回 409；不推进 revision | `adapter.ts:28-31`、`:124`；`adapter.test.ts:349-361` | P2 只写「返回结构化错误」未定状态码 → 已补（§4 P2） |
| 3 | 仅带 `aiWritePolicy` 的 PATCH 状态码 | 带 `aiWritePolicy` 的请求忽略该字段（不写入、不报错）；**仅带 `aiWritePolicy`**（剥离后无有效字段）回 **400 `SCHEDULE_INVALID_INPUT` 且零写入** | `adapter.ts:280`、`:306-308`、`:22`；`tests/adapter.test.ts:154-170` | P6「不开放 `aiWritePolicy` 改写」未定状态码 → 已补（P6 附 §9.2；§4 P6 行加指针） |
| 4 | 多字段应用顺序 | `PATCH /schedule/workspace` 有效字段应用顺序＝`dailyCapacityMinutes` → `weekStart` → `enableTeam`（含 `memberName`）；前置校验全部通过后才写；部分失败停在该字段、已写字段保留（不做自动回滚，由 undo 兜底） | `adapter.ts:279-317`（冻结源顺序为 `weekStart → capacity → enableTeam`） | 未覆盖（ADR-0082 无 workspace PATCH 行）→ 以 11 契约 §9.1 为准，本节记录 |

