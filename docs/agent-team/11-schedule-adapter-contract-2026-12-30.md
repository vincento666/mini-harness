# 11 · schedule 适配层契约（协议优先 · 单 agent · 服务端 undo/redo）

**日期**：2026-12-30 · **状态**：契约草案 v0.1，待人审；本文只定契约，不含实现代码
**基线**：mini-harness `origin/main` @ `17a81158`（`change/workbench-migration-s2c` 已推 origin、未合，含 S1/S2a/S2b/S2c 与迁移计划文档）；schedule-workbench 冻结源 `trial/agent-rd@690eed0`（产品源码与远端 `main@9d51e01`、本地 `233705f` 零差异，实测）
**输入**：`08-schedule-fusion-contract.md` · `09-branching-and-migration.md` §7/§8 · `docs/handoff/workbench-migration-plan.md` §6.4/§7 · S3 开工输入盘点（宿主现状 / 壳调用面 / 冻结源语义 / 缺口清单）
**证据标注**：`measured` = 在仓库或源码实测；`inferred` = 由实测推断；`待核` = 未核实，需人确认。
**实现进展（2026-12-30）**：§7.1 的 A-7 现状缺口已在 `schedule-integrations-config` 的 apply 分支补齐（分支 `change/schedule-integrations-config-impl`，自 `origin/main@17a81158` 切出；未 push／未开 PR／未合入），补法归属记录在该 change 的 `tasks.md`「A-7 补法归属（实现记录）」。本文契约条款不变；§1 的适配层形态仍未实施。

---

## 0. 一句话结论

排班服务**留在 workbench 侧（TS）**，mini 只经**协议 + 适配层**访问：不做 Python 重写、不动 mini 内核、不引入插件容器。运行假设是**单 agent、序列有序、last-write-wins**；提案/审计线不启用；`undo`/`redo` 由 core 新增并作为**服务端权威**；`refTaskId` 现在加可选字段（通路先铺，写入方等 mini 任务账本）。落地前置是**立 ADR**（双运行时 + 副本同步策略）。

## 1. 形态与边界

- **适配层** = 一个 Node 适配进程 + workbench core 的**可改副本**（vendored），对外暴露本文的 mini 契约面（HTTP + SSE）。宿主 `cli/host.py` 继续做同源代理（`/schedule/*`），`cli/web.py` 的 `/api/*` 泛化转发不变（measured：无需按模块改）。
- **不动**：mini 内核（`loop` / `events` / `provider` / `session` / `tools` 管线 / `mini_harness.schedule` cron 调度器）、会话事件日志、A–F 六条不变量。
- **硬规则**：排班数据不进会话事件日志；写操作一律 `mutates=True` 走 mini 既有审批门；**actor 由适配层在边界判定，不信转发来的头**（measured：`x-schedule-actor` 不在 `host.py:140-144` 的 `_SCHEDULE_STRIP`，也不在 `web.py:59-77` 的 `_FORWARD_STRIP`，浏览器请求可透传）。
- **不做**：生命周期 / 热更新、插件容器、第三方代码进内核或壳上下文、模块反向调内核。

## 2. mini 期望的 API 面

| 方法 + 路径（浏览器侧带 `/api` 前缀） | 请求 / 响应要点 | workbench 现状（measured） | 适配层动作 |
| --- | --- | --- | --- |
| `GET /schedule/state` | `{workspace,today,rangeStart,rangeEnd,projects,items,stages,activeTimer}` | 有（`web/app/api/state/route.ts`） | 透传 + 补 epoch/revision 头 |
| `GET /schedule/items/{id}` | `{item}` | **无**（`items/[id]/route.ts` 只有 PUT/DELETE） | 从 `state` 筛出该 item；不存在回 404 `SCHEDULE_ITEM_NOT_FOUND` |
| `POST /schedule/items` | 整条创建；允许显式 `id`（为 undo 恢复） | 有 | 透传；`expectedVersion` 不适用 |
| `PUT /schedule/items/{id}` | 部分更新（沿用 core 合并语义）；响应 `{item}` | 有 | 收到 `expectedVersion` **即忽略**（LWW），仍回 200 |
| `DELETE /schedule/items/{id}` | 204 | 有 | 透传 |
| `projects`、`stages` CRUD | 沿用 core 语义（slug 回退、级联、幂等） | 有 | 透传 |
| `PATCH /schedule/workspace` | `dailyCapacityMinutes` / `weekStart` / 团队维度 | 有 | 透传；**不开放** `aiWritePolicy` 改写 |
| `POST /schedule/timer/{start,pause,resume,stop}` | start 带 `{itemId,mode}`；stop 回传回写后的 item | 有 | 透传 |
| `GET /schedule/export` · `POST /schedule/import` | 导出 `{workspace,projects,items}`；导入前整目录备份 | 有（`transfer.ts`） | 透传；导入的逆操作复用备份 |
| `GET /schedule/events`（SSE） | `schedule/ready` / `changed` / `resync`；`Last-Event-ID: <epoch>:<revision>` | **无**（无任何 events 路由） | 适配层发事件（见 §2.1） |
| `POST /schedule/undo` · `POST /schedule/redo` | 见 §4 | **无** | core 新增 + 适配层暴露 |
| **不启用** | proposals 列表 / approve / reject / `X-Schedule-Actor: ai` / AI delete 409 | core 有 actor 分支与 approve | 走 human 语义；契约面不暴露 |

### 2.1 错误信封、epoch/revision 与事件

- **错误信封**：所有错误同时带旧 `{"error": "..."}` 与 `errorDetail{code,detail,retryable,field,details,epoch,revision}`（measured：宿主现状只有 `{"error":{code,detail}}`，`host.py:319-321`）。
- **epoch/revision**：适配层自维护。每个响应带 `X-Schedule-Epoch` / `X-Schedule-Revision`；**已提交的写恰好 +1**，校验失败 / 409 / 无写入不推进。
- **SSE**：单写者假设下，所有写都经适配层，事件由适配层发出（`changed` 带 `entity/action/id/item/project/stage/workspace/activeTimer/requiresResync`）。壳侧消费端已就绪（measured：`stores/schedule.ts:101-117` 处理 epoch 变化、revision 回退、跳号与 `requiresResync`）。`Last-Event-ID` 重放缓冲（A-4 已裁 2026-12-30）：单写者下缓冲最近 N 条，跳号即 `requiresResync`；N 由实现 change 定有限小值。

## 3. 缺口分类

| 缺口 | 分类 | 依据 |
| --- | --- | --- |
| `GET /items/{id}` | 纯翻译 | 冻结源无该路由（measured） |
| 错误信封 `errorDetail` + epoch/revision 头 | 纯翻译 | 适配层包装 |
| SSE `/events` | 适配层发（单写者可靠） | 冻结源无 events 路由（measured） |
| `expectedVersion` 409 / CAS | **未来迭代** | core 全文无 CAS（measured）；现在按 LWW 忽略 |
| `refTaskId` | **TS 加法补丁** | `itemBaseSchema` 是 `z.object` 且无 `.strict()`（`domain/item.ts:106`）→ 未知字段被**静默丢弃**，必须改 schema |
| proposals / approve / reject / `actor=ai` / AI delete 409 | **不启用** | core 的 human 分支直接写、不建提案、不写 audit（`schedule-service.ts:142-145`）；reject 本来也不存在 |
| `undo` / `redo` | **TS 新增（服务端权威）** | core 无 undo/redo 函数；16 个路由无 undo 端点；web 客户端只有快照栈且无 redo（measured） |

## 4. undo / redo 语义（core 新增）

- **权威在服务端**。壳现有的 undo 栈（`stores/schedule.ts`）改为调端点，避免两套撤销。
- **覆盖范围**（逆操作）：item 增删改；project；stage（add / rename / recolor / move / delete，含级联清 `stageId`）；workspace 设置；timer 四动作（回写 `actualMinutes`）；import（逆操作 = 恢复备份）。**clear-workspace 已裁（2026-12-30）排除出契约面**（冻结源该路由 test-only 且不建备份）。
- **A-2 已裁（2026-12-30）**：每次已提交的写产生一条 undo 记录（操作类型 + 前像 + 受影响 id 集），**落盘**并覆盖全部写操作；`POST /undo`、`POST /redo`；栈深度在实现 change 定有限值并记录；新写入清空 redo 栈。
- **级联**：逆写顺序 = 正向的逆序；中途失败**停在中间态**并返回结构化错误，不自动回滚。
- **与导入备份**：import 的逆操作复用 `transfer.ts` 已有的 `backupsRoot/<iso>` 整目录备份与 `listBackupDirs`。
- **事件**：undo / redo 也发 SSE，revision 各自 +1。
- 已裁（2026-12-30）：前像落盘（记录形状/落盘位置随 A-2 实现落定）；与 `proposals/` `audit/` 目录的关系由实现 change 定；已覆盖 timer；壳侧 undo 栈一次切换、不留双写（A-6）。

## 5. refTaskId 通路

- **现在加**：`itemSchema` 增加可选 `refTaskId`（`schemaVersion` 保持 1，缺省即未关联），适配层透传。
- **已有消费端**：壳 6 个组件与工具 schema 已在读（`runtime/schedule.ts:6,106`、`schedule_tools.py:35,107,188`、`Inbox.tsx`、`ScheduleChip.tsx`、`GanttView.tsx`、`TableView.tsx`、`BoardView.tsx`），今天恒为 `undefined`，加字段后立刻生效。
- **写入方未落地**：mini 的任务账本在 `10-roadmap-next` 是 P3，尚未实现；本轮只铺读通路，不产生业务价值。
- 已裁（2026-12-30，A-3）：正则与 item id 同款；先不建索引。

## 6. 三条必须写进契约的边界

1. **人类并发编辑 = LWW**：后写覆盖，agent 不做冲突检测（CAS 归未来迭代）。若人类同时在 workbench UI 编辑，agent 的写会覆盖。
2. **撤销 / 重做语义自定**：服务端权威；失败不回滚；redo 栈；级联逆写顺序。
3. **级联非原子**：单次写是文件级原子（`storage/json-files.ts:21-23` 临时文件 + rename），但删阶段先逐个清 items 的 `stageId` 再删 stage、删项目级联删 items——跨文件不原子，进程中途退出会留中间态，修复方式是 undo 或重放。

## 7. 前置、治理与连带改动

- **立 ADR**（前置）：双运行时（Python + Node）、副本与冻结源 `690eed0` 的补丁清单与同步节奏、门禁分裂（mypy / ruff / coverage 不覆盖 TS；副本与适配层需 tsc + vitest 与跨仓库验收）。依据 `09` §7 兜底条款：vendored / 双栈须「立 ADR 记录双栈与同步代价，不得默认化」。
- **配置形状**：`[integrations.schedule]`（enabled / url / timeout）属 `openspec/specs/config-layering` 的规格变更 → 走 change + 人审；本轮不做（现状是环境变量 `MINIHNS_SCHEDULE_URL` + `assembly.py:109` 无条件注册）。
- **测试**：落在既有 seam ②（工具契约）与 ⑥（CLI 黑盒），**不新增 seam**。
- **壳连带改动（方案 A，归后续壳 change，不在本轮实施）**：收件箱**保留** `shell/src/components/schedule/Inbox.tsx:5-18` 待排期区（含排今天/排明天与 `schedule-inbox-pop`），只删待确认子区及其数据链路：
  - 删 `shell/src/runtime/schedule.ts:53-63`（`fetchPendingProposals` / `decideProposal`）；
  - `shell/src/stores/schedule.ts` 删 `pendingProposals`（:9,25）、`loadPending`（:12,36-38,64）、`decide`（:13,94-99）与 `entity === "proposal"` SSE 分支（:116）；
  - `shell/src/components/schedule/Inbox.tsx:19-22` 待确认子区（连 :4/:6 的 `pendingProposals` / `pending` 取用点按实现清理）；
  - 相关测试：`shell/tests/schedule-views.test.tsx` 的 proposal fixture 与待确认用例（:10,16,22-24,45-47）删或改；e2e `shell/e2e/schedule-fusion.spec.ts:142-175` 删或改写（其断言依赖 202 pending 与 `/operations/{id}/approve|reject` HTTP 契约，冻结源 `690eed0` 没有）；
  - **保留** `shell/src/components/schedule/SchedulePane.tsx:34` 收件箱按钮与 `shell/src/components/schedule/Inspector.tsx:46`「回收收件箱」（`inspector-to-inbox`）；undo 栈改调服务端端点。
- **与 S3 的关系**：S3 从「宿主 Python 闭环」改为「适配层 + 契约」；S4 的 proposals 相关项取消。
- **引用纪律**：本文不引用 DSH 实现（排班服务无 DSH 对应物）；一手依据为冻结源 `690eed0` 源码与 `08` 契约。

### 7.1 审批内容对齐（A-7 已采纳契约条款）

- **采纳结论（2026-12-30 人审）**：A-7 已采纳。mini 审批门的审批内容必须齐备 **状态 / schema / 上下文 / 改动理由**；补法归属（工具侧 / 内核与壳 / 适配层如何组合）**不在契约面定死**，由实现 change 决定并记录。
- **保留审批门**：§1 硬规则不变——写操作一律 `mutates=True` 走 mini 既有审批门；本节只定「审批内容应含什么」，不取消审批。
- **契约条款（SHALL）**：任何 `schedule_*` 写工具（`schedule_create_item` / `schedule_update_item` / `schedule_delete_item`）进入 mini 审批门时，审批内容 SHALL 至少含：
  1. **状态**：目标 item 当前字段值与 `version`；是否已被他人改动（或标注读取时间与新鲜度；注意 P5 下适配层忽略 `expectedVersion`，不能假定 CAS）；创建时列出目标项目与初始字段。
  2. **schema**：本次写入涉及字段名、类型、必填/约束（如 `plainDate` 为 date、`estimatedMinutes` 为 `ge=0` 整数、`refTaskId` 匹配 id 正则）；是否可能因 core `itemBaseSchema` 为 `z.object` 非 strict 而静默丢弃未知字段；该写是否级联影响 stage/project（删 stage 会清 items 的 `stageId`、删 project 会级联删 items）。
  3. **上下文**：日期范围（`plainDate` / `endsDate` 或 state 的 `rangeStart` / `rangeEnd`）、所属项目/阶段、`refTaskId` 关联任务及其摘要（若关联）。
  4. **改动理由**：agent 对本次改动的理由（为何做此改动）。
- **现状实测（实现阶段必须补齐的缺口，不因条款已采纳而视为已解决）**：
  - 审批载荷只有 `step_id` / `tool_call_id` / `name` / `arguments`（measured：`turn_loop.py:394-405`；`tool/call` 与 `approval/request` 同形状，仅 `exit_plan_mode` 额外带 `purpose` / `plan`）；`HostApprovalGate.request` 收到 `detail` 但不保存、不回传（measured：`session/host.py:1938-1955`）；CLI 门只打印「允许 {tool_name} 改动 {detail}」（`fences.py:304-309`）。
  - schedule 工具未覆写 `target_path()` / `approval_detail()`（`schedule_tools.py:79-122`）；`judge_fence` 对无路径写工具在 `ask` 档返回 `NEEDS_APPROVAL` 且 `detail=""`（`fences.py:412-415`），`dispatch` 得到的 `question` 为空串（`dispatch.py:147-161`、`registry.py:21-26`）。
  - 壳 `PendingApproval` 只有 `kind/id/stepId/name/args/seq`（`core/pending.ts:32-39`）；审批条只显示工具名与 `approvalTarget()`，后者仅识别 `args.command` / `args.file_path` / `args.path` / `args.task`（`Composer.tsx:352-360,447-499`），schedule 参数不含这些键 → 返回 `null`，**不显示**目标 item 状态/版本、写入字段 schema、上下文或理由。
  - `decideApproval` / `requestApproval` 只回传 `{decision}`（`stores/app.ts:1247-1276`、`runtime/controller.ts:201-214`），无字段级确认或拒绝理由。
  - `schedule_*` 工具定义与 args 无「改动理由」字段，也没有审批前预读目标 item 生成摘要的链路（measured：`schedule_tools.py:79-122,210-217`）；`schedule_get_state` / `schedule_get_item` 只是读工具，未接入审批展示。
- **结论**：状态 / schema / 上下文 / 改动理由当前均**拿不到**——审批卡仅见工具名（`Composer.tsx:457`）且 `approvalTarget()` 对 schedule 参数为 `null`；工具 args 虽含 `id` / `expectedVersion` / `plainDate` 等字段，审批卡不展示，也没有当前 item 状态、schema 说明、`refTaskId` 关联摘要或改动理由。
- **补法归属（不在契约面定死，由实现 change 决定并记录）**：可能的落点包括工具侧（覆写 `approval_detail()` 或新增 `reason` 字段、调用前读目标 item 生成状态/schema 摘要）、内核/壳（把审批摘要写入 `approval/request` 并在审批条渲染，必要时扩展 `PendingApproval`）与适配层（只读预检/校验与 schema 说明，供工具侧组装）；具体如何组合、是否改内核审批载荷形状、是否新增工具参数，由实现 change 决定并记录，不作为本契约的硬判据。
- **实现记录（2026-12-30，apply 阶段）**：补法归属已定并落地＝**工具侧生成**（三个写工具的 args 必填 `reason`；提问前现读 `GET /api/state` 产出四类信息）+ **内核派发钩子**（`ToolDefinition.approval_brief`；`approval/request` 落盘载荷新增 `brief`，审批 `question` 带简报）+ **壳审批条渲染**（`PendingApproval.brief`）；适配层不参与。上文「现状缺口」里与审批内容相关的各条在实现分支上已补齐（载荷新增 `brief`；写工具有 `reason` 与提问前预读链路；`PendingApproval` 有 `brief`、审批条渲染简报）；`HostApprovalGate` 不保留 `detail`、应答只回 `{decision}` 两条未改——简报走 `approval/request` 落盘与 `question`，不经这两处。详见 `openspec/changes/schedule-integrations-config/tasks.md`「A-7 补法归属（实现记录）」。

## 8. 决策记录（2026-12-30 已裁项）

| # | 事项 | 本契约状态 |
| --- | --- | --- |
| A-1 | 适配层形态确认：Node 适配层 + core 副本（放弃 Python 自持与纯 HTTP 转发） | **已裁：确认（2026-12-30）**：形态为独立 Node 适配进程 + workbench core 可改副本（vendored，基线 `690eed0`）；Python 自持与纯 HTTP 转发已否决 |
| A-2 | undo / redo 记录形状、落盘位置、栈深度、是否覆盖 timer | **已裁（2026-12-30）**：落盘并覆盖全部写操作；栈深度在实现 change 定有限值并记录 |
| A-3 | `refTaskId` 正则与是否索引 | **已裁（2026-12-30）**：与 item id 同款正则；先不建索引 |
| A-4 | SSE 重放缓冲范围与 `requiresResync` 触发条件 | **已裁（2026-12-30）**：单写者下缓冲最近 N 条；跳号即 `requiresResync`；N 由实现 change 定有限小值 |
| A-5 | 副本补丁清单的 owner 与上游同步节奏 | **已裁（2026-12-30）**：owner 为 exp 侧适配层维护者（单写者）；冻结期不做周期合并，只做单向重放 P1–P7，补丁清单随 ADR + SOURCE manifest 记录；解冻或换基线走新 ADR |
| A-6 | 壳 undo 栈迁移的兼容期 | **已裁（2026-12-30）**：一次性切换，不留双写 |
| A-7 | 审批内容对齐（状态 / schema / 上下文 / 改动理由） | **已采纳（2026-12-30）**：审批内容 SHALL 齐备状态 / schema / 上下文 / 改动理由；补法归属不在契约面定死，由实现 change 决定并记录；现状缺口待实现阶段补齐 |
| A-8 | 工具侧 proposals 对齐：写入 API 可选收件箱落点参数 + 会话内确认卡片（两列开关模型 + 全盘否定） | **已裁（2026-12-30，23:16 补充决定覆盖前款）**：确认卡实质是一张表格，每条日程写入一行，行内两个互相独立的开关——「是否采纳」与「是否落 inbox」，默认两个都勾选。逐条三种结果与默认行为：未采纳＝不执行（不写入）；采纳且落 inbox＝生成收件箱条目，由人在 workbench 自带 inbox 挑落点；采纳但不落 inbox＝直接落盘写入；默认两个都勾。agent 按人在卡片上两个开关的结果调用写入 API（落 inbox 用「是否落收件箱」参数；不落直接落盘）。除逐条开关外，卡片还支持「全盘否定」——人在卡片上填写意见，整批写入计划作废、一条都不执行（包括已勾选的），agent 依据意见重新生成一份新的日程安排提案卡片，新卡片重新走勾选。确认入口不是独立面板页，而是专属日程管理助手在会话里发出的一张消息卡片，形态与 mini 现有审批卡片一致，属于 mini 侧「选择类询问消息卡片」（询问人类并收集选择与意见的消息）；卡片逐条列出一批日程写入（写入计划／提案），每条一行 + 两个开关，默认两个都勾选；决策、规划、提案全部在 mini-harness（新的 sunday）侧完成。与 mini 审批门的关系：这张卡片就是 mini 审批门在日程写入上的呈现，每条必须展示 A-7 要求的四类信息（状态 / schema / 上下文 / 改动理由），否则审批门不成立；A-7 的现状缺口因此是卡片实现的前置。契约面只要求支持「整批否决 + 填写意见 + 重新生成」；更细的否决粒度（例如部分否决）、意见是否必填、重新生成的轮次上限由实现 change 定，不在契约面定死。形态约束：不新增独立面板页；壳不恢复已删的收件箱「待确认区」，11 §7「壳只删待确认区、保留待排期区」不变；卡片是复用现有审批卡片机制还是新增一种卡片类型，承载方式由实现 change 定，不在契约面定死。workbench 侧不启用 proposals 列表 / approve / reject 端点，也不需要 workbench 侧收件箱落地范围策略配置，P6 的「不启用 proposals/approve/reject、actor=ai」保持不变。两层交界：mini 审批门＝写权限闸门（能不能改、该不该改）；两个开关（是否采纳 / 是否落 inbox）＝agent 按人类决策传的参数，不是第二次授权；收件箱条目由人在 workbench 自带 inbox 中挑选落点（2026-12-30 已裁）。A-8 参数由适配层映射 core 既有接口，不新增补丁，对账范围仍为 P1–P7 |
| P-1 | `[integrations.schedule]` 的 `enabled` 默认值 | **已裁（2026-12-30）**：`true`（保留现有工具面） |
| P-2 | `enabled` 门控范围 | **已裁（2026-12-30）**：`schedule_*` 工具与 `host.py` 的 `/schedule/*` 代理同时门控 |
| P-3 | `timeout` 单位与语义 | **已裁（2026-12-30）**：秒、正有限浮点、缺省 `10.0`（覆盖读超时；connect/write/pool 维持 2/5/2） |
| P-4 | `MINIHNS_SCHEDULE_URL` 兼容窗口 | **已裁（2026-12-30）**：迁移窗口内配置 `url` 显式优先、env 兜底，窗口结束移除 env；env 优先级写进 spec |
| — | clear-workspace 是否进契约面及其撤销 | **已裁（2026-12-30）**：排除出契约面（冻结源该路由 test-only 且不建备份） |
| — | 壳 change 归属 | **已裁（2026-12-30）**：单独立壳 change；先做收件箱收窄，undo 改服务端等 A-2/A-6 与 P2 落地后再做 |
| — | 收件箱条目由人在哪里挑选 | **已裁（2026-12-30）**：由人在 workbench 自带的 inbox 里挑选——workbench 已有 inbox 产品功能，适配层做 API 对接即可，不需要新建收件箱 UI；mini 壳不恢复「待确认区」，方案 A（壳只删待确认区、保留待排期区）保持不变；11 §7 不改 |
| — | 未勾选条目的语义（不执行 vs 直接落盘写入） | **已裁（2026-12-30，23:13）**：语义由两个独立开关决定——未采纳＝不执行（不写入）；采纳且落 inbox＝生成收件箱条目由人在 workbench 自带 inbox 挑落点；采纳但不落 inbox＝直接落盘写入；不再需要人裁 |
