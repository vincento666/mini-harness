# 11 · schedule 适配层契约（协议优先 · 单 agent · 服务端 undo/redo）

**日期**：2026-12-30 · **状态**：已人审（人审日期 2027-01-01）；本文只定契约，不含实现代码
**基线**：mini-harness `origin/main` @ `17a81158`（`change/workbench-migration-s2c` 已推 origin、未合，含 S1/S2a/S2b/S2c 与迁移计划文档）；schedule-workbench 冻结源 `trial/agent-rd@690eed0`（产品源码与远端 `main@9d51e01`、本地 `233705f` 零差异，实测）
**输入**：`08-schedule-fusion-contract.md` · `09-branching-and-migration.md` §7/§8 · `docs/handoff/workbench-migration-plan.md` §6.4/§7 · S3 开工输入盘点（宿主现状 / 壳调用面 / 冻结源语义 / 缺口清单）
**证据标注**：`measured` = 在仓库或源码实测；`inferred` = 由实测推断；`待核` = 未核实，需人确认。
**实现进展（2026-12-30）**：§7.1 的 A-7 现状缺口已在 `schedule-integrations-config` 的 apply 分支补齐（分支 `change/schedule-integrations-config-impl`，自 `origin/main@17a81158` 切出；未 push／未开 PR／未合入），补法归属记录在该 change 的 `tasks.md`「A-7 补法归属（实现记录）」。本文契约条款不变；§1 的适配层形态仍未实施。
**同步记录（2027-01-02，只改文档与契约面）**：按 `openspec/changes/schedule-adapter-cas`（2027-01-02 人审 D-1…D-7 全按推荐）落地 CAS：§2 表 `POST`／`PUT`／`DELETE` 三行（带 `expectedVersion` 按 CAS 判定，不等回 409 `SCHEDULE_VERSION_CONFLICT`；省略即 LWW；创建态带该字段回 400）、§3 缺口表 CAS 行（未来迭代 → 本 change 实现，落点＝core 副本补丁 P8）、§2.1（点名 CAS 409 不推进 revision）、§6 边界 1（LWW 部分生效 + 与 ADR-0083 §3.4 冲突码集合对齐）、§7.1 第 1 条（去掉「适配层忽略 `expectedVersion`，不能假定 CAS」）。
**同步记录（2027-01-01，只改文档）**：按 `docs/adr/0083-confirm-card-consumes-approval-gate.md`（第三轮修订 `51ae613b`）§9 清单与 2026-12-31 用户裁决同步本文：§1（硬规则指针与排班日志口径）、§2/§2.1（多字段 PATCH 的 revision 计数）、§4（单行撤销、失败状态码）、§6（LWW 边界 1）、§7.1（A-7 收窄）、§8（A-8 行）、新增 §9（适配层契约口径）。**第 3 行状态已按用户 2027-01-01 裁决升级为「已人审（人审日期 2027-01-01）」；已裁与未裁逐项见 §8 各行与 §9.3。**

---

## 0. 一句话结论

排班服务**留在 workbench 侧（TS）**，mini 只经**协议 + 适配层**访问：不做 Python 重写、不动 mini 内核、不引入插件容器。运行假设是**单 agent、序列有序、last-write-wins**（**带 `expectedVersion` 的写例外：服务端做 CAS 判定，见 §2**）；提案/审计线不启用；`undo`/`redo` 由 core 新增并作为**服务端权威**；`refTaskId` 现在加可选字段（通路先铺，写入方等 mini 任务账本）。落地前置是**立 ADR**（双运行时 + 副本同步策略）。

## 1. 形态与边界

- **适配层** = 一个 Node 适配进程 + workbench core 的**可改副本**（vendored），对外暴露本文的 mini 契约面（HTTP + SSE）。宿主 `cli/host.py` 继续做同源代理（`/schedule/*`），`cli/web.py` 的 `/api/*` 泛化转发不变（measured：无需按模块改）。
- **不动**：mini 内核（`loop` / `events` / `provider` / `session` / `tools` 管线 / `mini_harness.schedule` cron 调度器）、会话事件日志、A–F 六条不变量。
- **硬规则**：**不得为排班新立 durable 日志／事件类型**（不新增排班专用的事件类型、日志流、落盘审计文件；内核事件词表封闭，`openspec/specs/event-log/spec.md:67`）；**确认卡计划正文不落盘、只在进程内存暂存（按 `plan_id`）**；**工具调用与返回按内核既有事件记录**（`tool/call` / `tool/result` 落 durable 属正常，读工具回显整份排班、非确认卡写路径的参数与结果保持既有行为，不必脱敏）；排班数据本身（item 正文）不进会话事件日志；写操作一律 `mutates=True` 走 mini 既有审批门——**经确认卡（`mode:'plan'`）批准的 item 写，审批门消费确认卡结论、不再逐条弹审批，其余写操作不变**（审批门在 schedule 写上消费确认卡结论的判定与护栏见 `docs/adr/0083-confirm-card-consumes-approval-gate.md` §2／§3，该判定为「对不变量 E 的解释」，用户 2026-12-31 18:3x 已接受、ADR-0083 已人审 2027-01-01）；**actor 由适配层在边界判定，不信转发来的头**（measured：`x-schedule-actor` 不在 `host.py:140-144` 的 `_SCHEDULE_STRIP`，也不在 `web.py:59-77` 的 `_FORWARD_STRIP`，浏览器请求可透传）。
  - 依据：日志口径见用户 2026-12-31 22:0x 澄清（取代 21:4x 过紧读法）；计划正文进程内存见用户 2026-12-31 18:3x 裁决；确认卡消费审批门见 ADR-0083 §9.1 第 1 项。
- **不做**：生命周期 / 热更新、插件容器、第三方代码进内核或壳上下文、模块反向调内核。

## 2. mini 期望的 API 面

**前缀口径（2027-01-02 07:32 用户裁，F1；本轮实现落地）**：**canonical 上游路径 = `/api/*`**（08 契约 §4 的工具调用路径）。适配进程**同时暴露 `/api/*` 与 `/schedule/*`**：两条前缀剥前缀后落同一张路由表（同一份实现），端点集合不随前缀变化；旧的 `/schedule/*` 不废弃、不回归。mini 侧工具的 `/api/*` 请求路径、`cli/host.py` 的转发目标、壳侧路径均**不改**。

| 方法 + 路径（浏览器侧带 `/api` 前缀） | 请求 / 响应要点 | workbench 现状（measured） | 适配层动作 |
| --- | --- | --- | --- |
| `GET /schedule/state` | `{workspace,today,rangeStart,rangeEnd,projects,items,stages,activeTimer}` | 有（`web/app/api/state/route.ts`） | 透传 + 补 epoch/revision 头 |
| `GET /schedule/items/{id}` | `{item}` | **无**（`items/[id]/route.ts` 只有 PUT/DELETE） | 从 `state` 筛出该 item；不存在回 404 `SCHEDULE_ITEM_NOT_FOUND` |
| `POST /schedule/items` | 整条创建；允许显式 `id`（为 undo 恢复） | 有 | 透传；`expectedVersion` 不适用——**带了就回 400 `SCHEDULE_INVALID_INPUT`（`field="expectedVersion"`）且零写入**，不静默忽略 |
| `PUT /schedule/items/{id}` | 部分更新（沿用 core 合并语义）；响应 `{item}` | 有 | 带 `expectedVersion` 时按 **CAS** 判定：与目标 item 当前 `version` 相等才落盘，不等回 **409 `SCHEDULE_VERSION_CONFLICT`**（`details={expectedVersion,actualVersion}`、`field="expectedVersion"`、`retryable=false`），**不落盘、不写 audit、不推进 revision、不发 SSE `changed`**；**省略 `expectedVersion` 时保持 LWW**（仍回 200） |
| `DELETE /schedule/items/{id}` | 204 | 有 | 透传；**可选查询参数 `expectedVersion`**（正整数）：与目标 item 当前 `version` 不等回 **409 `SCHEDULE_VERSION_CONFLICT`**（同上形状、零写入、item 仍在）；省略即 LWW |
| `projects`、`stages` CRUD | 沿用 core 语义（slug 回退、级联、幂等） | 有 | 透传 |
| `PATCH /schedule/workspace` | `dailyCapacityMinutes` / `weekStart` / 团队维度（多字段见 §2.1 应用顺序） | 有 | 透传；**不开放** `aiWritePolicy` 改写：带 `aiWritePolicy` 的请求**忽略**该字段（不写入）；**仅带 `aiWritePolicy`**（剥离后无有效字段）回 **400 `SCHEDULE_INVALID_INPUT` 且零写入**（详见 §9.1）；**未传 `memberName` 且开启团队维度时补默认 `"Member"`**（不追随冻结源 `strings.settings.teamMemberDefaultName` 的「我」，有意为之，见 §9.2） |
| `POST /schedule/timer/{start,pause,resume,stop}` | start 带 `{itemId,mode}`；stop 回传回写后的 item | 有 | 透传 |
| `GET /schedule/export` · `POST /schedule/import` | 导出 `{workspace,projects,items}`；导入前整目录备份 | 有（`transfer.ts`） | 透传；导入的逆操作复用备份 |
| `GET /schedule/events`（SSE） | `schedule/ready` / `changed` / `resync`；`Last-Event-ID: <epoch>:<revision>` | **无**（无任何 events 路由） | 适配层发事件（见 §2.1） |
| `POST /schedule/undo` · `POST /schedule/redo` | 见 §4 | **无** | core 新增 + 适配层暴露 |
| **不启用** | proposals 列表 / approve / reject / `X-Schedule-Actor: ai` / AI delete 409 | core 有 actor 分支与 approve | 走 human 语义；契约面不暴露 |

**`includePending` 已移除（2027-01-02 07:32 用户裁，F7；本轮实现落地）**：`/api/proposals` 在 workbench 与适配进程上都不存在（见上表「不启用」行）。mini 侧 `schedule_get_state` 不再接受 `includePending` 入参，不再请求 `/api/proposals`，不再回填 `pendingProposals`；工具契约描述同步改写。协议面减法，端点集合不变。

### 2.1 错误信封、epoch/revision 与事件

- **错误信封**：所有错误同时带旧 `{"error": "..."}` 与 `errorDetail{code,detail,retryable,field,details,epoch,revision}`（measured：宿主现状只有 `{"error":{code,detail}}`，`host.py:319-321`）。
- **epoch/revision**：适配层自维护。每个响应带 `X-Schedule-Epoch` / `X-Schedule-Revision`；**已提交的写恰好 +1**，校验失败 / 409 / 无写入不推进（**CAS 冲突 409 `SCHEDULE_VERSION_CONFLICT` 属「409 / 无写入」这一类：revision 不前进、不发 `schedule/changed`**）。**多字段 PATCH 按「每次 core 写各 +1」计**（2027-01-01 复核口径，现状实测一致）：`PATCH /schedule/workspace` 的每个有效字段各自落到一次 core 写、各推进一次 revision 并发一条 `schedule/changed`（两个合法字段 → revision +2，请求响应头为最终值）；「一次写恰好 +1」在这里读作「一次 core 写 +1」，不是「一次 HTTP 请求 +1」。多字段**应用顺序**与**部分失败**见 §9.1。
- **SSE**：单写者假设下，所有写都经适配层，事件由适配层发出（`changed` 带 `entity/action/id/item/project/stage/workspace/activeTimer/requiresResync`）。壳侧消费端已就绪（measured：`stores/schedule.ts:101-117` 处理 epoch 变化、revision 回退、跳号与 `requiresResync`）。`Last-Event-ID` 重放缓冲（A-4 已裁 2026-12-30）：单写者下缓冲最近 N 条，跳号即 `requiresResync`；N 由实现 change 定有限小值。

## 3. 缺口分类

| 缺口 | 分类 | 依据 |
| --- | --- | --- |
| `GET /items/{id}` | 纯翻译 | 冻结源无该路由（measured） |
| 错误信封 `errorDetail` + epoch/revision 头 | 纯翻译 | 适配层包装 |
| SSE `/events` | 适配层发（单写者可靠） | 冻结源无 events 路由（measured） |
| `expectedVersion` 409 / CAS | **本 change 实现**（`schedule-adapter-cas`，2027-01-02 人审 D-1…D-7） | 落点＝**core 副本补丁 P8**（比较与写落在 core 的 per-root 串行队列内，原子）；判据＝与目标 item 当前 `version` 严格相等才落盘，不等回 409 `SCHEDULE_VERSION_CONFLICT`、零写入；省略即 LWW |
| `refTaskId` | **TS 加法补丁** | `itemBaseSchema` 是 `z.object` 且无 `.strict()`（`domain/item.ts:106`）→ 未知字段被**静默丢弃**，必须改 schema |
| proposals / approve / reject / `actor=ai` / AI delete 409 | **不启用** | core 的 human 分支直接写、不建提案、不写 audit（`schedule-service.ts:142-145`）；reject 本来也不存在 |
| `undo` / `redo` | **TS 新增（服务端权威）** | core 无 undo/redo 函数；16 个路由无 undo 端点；web 客户端只有快照栈且无 redo（measured） |

## 4. undo / redo 语义（core 新增）

- **权威在服务端**。壳现有的 undo 栈（`stores/schedule.ts`）改为调端点，避免两套撤销。
- **覆盖范围**（逆操作）：item 增删改；project；stage（add / rename / recolor / move / delete，含级联清 `stageId`）；workspace 设置；timer 四动作（回写 `actualMinutes`）；import（逆操作 = 恢复备份）。**clear-workspace 已裁（2026-12-30）排除出契约面**（冻结源该路由 test-only 且不建备份）。
- **A-2 已裁（2026-12-30）**：每次已提交的写产生一条 undo 记录（操作类型 + 前像 + 受影响 id 集），**落盘**并覆盖全部写操作；`POST /undo`、`POST /redo`；栈深度在实现 change 定有限值并记录；新写入清空 redo 栈。
- **级联**：逆写顺序 = 正向的逆序；中途失败**停在中间态**并返回结构化错误，不自动回滚。
- **单行撤销（2026-12-31 16:53 用户已裁，ADR-0083 §6／§7／§9.1 第 6 项）**：**不提供「撤销整批」入口**，只做单行撤销——服务端一次 undo 只撤一条已提交的写，人在结果态逐行灵活撤销／调整；**不得引入批量 undo 语义**（原型结果态 footer 的整批撤销按钮不作实现依据）。撤销不消耗也不退回凭证：撤销后该行回到执行前状态，若要重做需重新生成计划（新 `plan_id`）。
- **失败状态码（2027-01-01 复核口径，现状实测一致）**：`POST /schedule/undo` / `POST /schedule/redo` 逆写中途失败（停在中间态）回 **409 `SCHEDULE_UNDO_FAILED` / `SCHEDULE_REDO_FAILED`**，`retryable=false`（见 §9.1；08 契约 §3 错误表已补此两行）。空栈（无记录可撤／可重做）回 409、不推进 revision。**人在卡片／日程行上点「撤销」＝人的显式动作，不再走审批门**（human 语义直接调端点）；**agent 发起的 undo / redo 仍须 `mutates=True` 走审批门**（ADR-0083 §4.1／§6）。
- **与导入备份**：import 的逆操作复用 `transfer.ts` 已有的 `backupsRoot/<iso>` 整目录备份与 `listBackupDirs`。
- **事件**：undo / redo 也发 SSE，revision 各自 +1。
- 已裁（2026-12-30）：前像落盘（记录形状/落盘位置随 A-2 实现落定）；与 `proposals/` `audit/` 目录的关系由实现 change 定；已覆盖 timer；壳侧 undo 栈一次切换、不留双写（A-6 已裁 2026-12-30，**待复核**——见 §8 与 §9.3）。

## 5. refTaskId 通路

- **现在加**：`itemSchema` 增加可选 `refTaskId`（`schemaVersion` 保持 1，缺省即未关联），适配层透传。
- **已有消费端**：壳 6 个组件与工具 schema 已在读（`runtime/schedule.ts:6,106`、`schedule_tools.py:35,107,188`、`Inbox.tsx`、`ScheduleChip.tsx`、`GanttView.tsx`、`TableView.tsx`、`BoardView.tsx`），今天恒为 `undefined`，加字段后立刻生效。
- **写入方未落地**：mini 的任务账本在 `10-roadmap-next` 是 P3，尚未实现；本轮只铺读通路，不产生业务价值。
- 已裁（2026-12-30，A-3）：正则与 item id 同款；先不建索引。

## 6. 三条必须写进契约的边界

1. **人类并发编辑 = LWW（部分生效）**：客户端**省略** `expectedVersion` 时仍是后写覆盖（LWW）；客户端**声明** `expectedVersion` 时由服务端做 CAS 判定——版本不符即 409 `SCHEDULE_VERSION_CONFLICT`、零写入、不推进 revision（**只覆盖「经适配进程、带声明」的写**；绕过适配进程直写同一数据根的写入者不在本契约承诺内）。**冲突码集合与 ADR-0083 §3.4 对齐**：`SCHEDULE_VERSION_CONFLICT` 属确认卡路径的冲突码，agent 在同一 intent 内调整并重试覆盖。**确认卡路径（2026-12-31 16:53／16:55 用户已裁，ADR-0083 §9.1 第 7 项）**：确认卡路径**不做 mini 侧执行前预检**（原 G3「执行前重读比对前像」取消，计划内部不冲突就直接写）；写入冲突以 **workbench 返回码**为权威判定（如「已有计划无法覆盖」这类冲突码）；冲突后 agent 在**同一 intent 内**（同一目标条目 + 同一操作类型，仅时间／时长可调；落 inbox 参数、目标条目、操作类型均不可调）调整并重试覆盖，**不回落逐条审批门、不整批中止**；**调整后的实际写入结果必须回卡可见**（结果态行内显示实际写入值与「已按冲突调整」标记）并留痕；越界（换目标／换操作类型／改落 inbox 参数／无冲突码的自主改参数）必须**重新勾选**（新计划行／新 `plan_id`）；调整重试有上限（上限由实现 change 定）。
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
- **收窄（2026-12-31 16:48 用户改口径；对 2026-12-30 20:46 A-7 裁决的部分推翻；ADR-0083 §9.1 第 2 项）**：四类信息要求**保留给非确认卡路径的逐条 mini 审批门**（审批条内容仍须齐备）；**确认卡路径（`mode:'plan'`）豁免展示**——卡片不展示 A-7 四类信息（状态／schema／上下文／改动理由），「不补 A-7 展开区」不再是阻塞。确认卡路径「审批门成立」的前提收窄为：人**逐行可见待审条目本身**（时间／项目／操作／冲突）+ ADR-0083 §3.3 的 G0–G2、G4–G5 其余各条（G3 已于 16:53 取消）。**用户 2026-12-31 18:3x 已裁（O-6）**：A-7 **不整体去掉**——四类信息保留给非确认卡路径的逐条审批门，确认卡路径豁免展示（本节即时按此执行）；ADR-0083 已人审（2027-01-01），其 §10 O-6 行已按 2026-12-31 18:3x 裁决标为已裁（不整体去掉）；若今后要改判为整体去掉，须走改判流程并一并收口本节与 ADR-0082 §2 第 2 条 A-7 子条。
- **保留审批门**：§1 硬规则不变——写操作一律 `mutates=True` 走 mini 既有审批门（经确认卡批准的 item 写，审批门消费确认卡结论、不再逐条弹审批，其余写操作不变，见 §1）；本节只定「审批内容应含什么」，不取消审批。
- **契约条款（SHALL，适用于非确认卡路径）**：任何 `schedule_*` 写工具（`schedule_create_item` / `schedule_update_item` / `schedule_delete_item`）进入 mini 审批门时，审批内容 SHALL 至少含：
  1. **状态**：目标 item 当前字段值与 `version`；是否已被他人改动（或标注读取时间与新鲜度；**带 `expectedVersion` 时服务端做 CAS 判定，冲突回 409 `SCHEDULE_VERSION_CONFLICT`——不带该参数则仍是 LWW，不能假定有保护**）；创建时列出目标项目与初始字段。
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
- **实现记录（2026-12-30，apply 阶段）**：补法归属已定并落地＝**工具侧生成**（三个写工具的 args：非确认卡路径必填 `reason`、确认卡路径（带 `planId`/`rowId`）禁带 `reason` 且 `_approval_brief` 返回空串；提问前现读 `GET /api/state` 产出四类信息）+ **内核派发钩子**（`ToolDefinition.approval_brief`；`approval/request` 落盘载荷新增 `brief`，审批 `question` 带简报）+ **壳审批条渲染**（`PendingApproval.brief`）；适配层不参与。上文「现状缺口」里与审批内容相关的各条在实现分支上已补齐（载荷新增 `brief`；写工具有 `reason` 与提问前预读链路；`PendingApproval` 有 `brief`、审批条渲染简报）；`HostApprovalGate` 不保留 `detail`、应答只回 `{decision}` 两条未改——简报走 `approval/request` 落盘与 `question`，不经这两处。详见 `openspec/changes/schedule-integrations-config/tasks.md`「A-7 补法归属（实现记录）」。

## 8. 决策记录（2026-12-30 已裁项）

| # | 事项 | 本契约状态 |
| --- | --- | --- |
| A-1 | 适配层形态确认：Node 适配层 + core 副本（放弃 Python 自持与纯 HTTP 转发） | **已裁：确认（2026-12-30）**：形态为独立 Node 适配进程 + workbench core 可改副本（vendored，基线 `690eed0`）；Python 自持与纯 HTTP 转发已否决 |
| A-2 | undo / redo 记录形状、落盘位置、栈深度、是否覆盖 timer | **已裁（2026-12-30）**：落盘并覆盖全部写操作；栈深度在实现 change 定有限值并记录 |
| A-3 | `refTaskId` 正则与是否索引 | **已裁（2026-12-30）**：与 item id 同款正则；先不建索引 |
| A-4 | SSE 重放缓冲范围与 `requiresResync` 触发条件 | **已裁（2026-12-30）**：单写者下缓冲最近 N 条；跳号即 `requiresResync`；N 由实现 change 定有限小值 |
| A-5 | 副本补丁清单的 owner 与上游同步节奏 | **已裁（2026-12-30）**：owner 为 exp 侧适配层维护者（单写者）；冻结期不做周期合并，只做单向重放 P1–P7，补丁清单随 ADR + SOURCE manifest 记录；解冻或换基线走新 ADR |
| A-6 | 壳 undo 栈迁移的兼容期 | **已裁（2026-12-30）**：一次性切换，不留双写 |
| A-7 | 审批内容对齐（状态 / schema / 上下文 / 改动理由） | **已采纳（2026-12-30）**：审批内容 SHALL 齐备状态 / schema / 上下文 / 改动理由；补法归属不在契约面定死，由实现 change 决定并记录；现状缺口待实现阶段补齐。**收窄（2026-12-31 16:48 用户改口径；对 2026-12-30 20:46 A-7 裁决的部分推翻；ADR-0083 §9.1 第 2 项）**：四类信息**保留给非确认卡路径的逐条 mini 审批门**（审批条内容仍须齐备），**确认卡路径豁免展示**（卡片不展示四类信息）；**用户 2026-12-31 18:3x 已裁（O-6）**：A-7 **不整体去掉**（四类信息保留给非确认卡路径的逐条审批门、确认卡路径豁免展示）；ADR-0083 已人审（2027-01-01），其 §10 O-6 行已按 2026-12-31 18:3x 裁决标为已裁 |
| A-8 | 工具侧 proposals 对齐：写入 API 可选收件箱落点参数 + 会话内确认卡片（两列开关模型 + 全盘否定） | **已裁（2026-12-30，23:16 补充决定覆盖前款）**：确认卡实质是一张表格，每条日程写入一行，行内两个互相独立的开关——「是否采纳」与「是否落 inbox」，**采纳默认勾选、落 inbox 默认关**（**2026-12-31 11:0x 用户改默认值，推翻 2026-12-30 23:16 的「默认两个都勾选」**）。逐条三种结果与默认行为：未采纳＝不执行（不写入）；采纳且落 inbox＝生成收件箱条目，由人在 workbench 自带 inbox 挑落点；采纳但不落 inbox＝直接落盘写入；**默认：采纳默认勾选、落 inbox 默认关**。agent 按人在卡片上两个开关的结果调用写入 API（落 inbox 用「是否落收件箱」参数；不落直接落盘）。除逐条开关外，卡片还支持「全盘否定」——人在卡片上填写意见，整批写入计划作废、一条都不执行（包括已勾选的），agent 依据意见重新生成一份新的日程安排提案卡片，新卡片重新走勾选。确认入口不是独立面板页，而是专属日程管理助手在会话里发出的一张消息卡片，形态与 mini 现有审批卡片一致，属于 mini 侧「选择类询问消息卡片」（询问人类并收集选择与意见的消息）；卡片逐条列出一批日程写入（写入计划／提案），每条一行 + 两个开关，采纳默认勾选、落 inbox 默认关；决策、规划、提案全部在 mini-harness（新的 sunday）侧完成。与 mini 审批门的关系：这张卡片就是 mini 审批门在日程写入上的呈现；**审批门成立的前提＝人逐行可见待审条目本身（时间／项目／操作／冲突）+ G0–G2、G4–G5 其余各条**（删去「每条必须展示四类信息，否则审批门不成立」；**2026-12-31 16:48：对 2026-12-30 20:46 A-7／A-8 裁决的部分推翻**；G3 已于 16:53 取消）。**凭证机制与 intent 1:1**：人在卡上勾选采纳＝批准，凭证＝一条「已采纳的计划行」`(plan_id, row_id)`，由人的动作产生、不跨计划／会话／agent 复用，审批门在派发前逐次校验、fail-closed；批准范围按 **intent 1:1**——同一目标条目 + 同一操作类型内允许冲突后调整时间／时长重试，换目标／换操作类型／改落 inbox 参数必须重新勾选（`docs/adr/0083-confirm-card-consumes-approval-gate.md` §3、§3.4）。契约面只要求支持「整批否决 + 填写意见 + 重新生成」：**整批否决＝该 `plan_id` 全部凭证作废、一条都不执行（含已勾选的）；重新生成＝新 `plan_id` 重新走勾选，旧计划不可复活；意见走引用回复、不新增卡片内意见输入框**，按「**支持意见、不强制必填**」记录；更细的否决粒度（例如部分否决）、重新生成的轮次上限由实现 change 定，不在契约面定死。形态约束：不新增独立面板页；壳不恢复已删的收件箱「待确认区」，11 §7「壳只删待确认区、保留待排期区」不变；卡片是复用现有审批卡片机制还是新增一种卡片类型，承载方式由实现 change 定，不在契约面定死。workbench 侧不启用 proposals 列表 / approve / reject 端点，也不需要 workbench 侧收件箱落地范围策略配置，P6 的「不启用 proposals/approve/reject、actor=ai」保持不变。两层交界：mini 审批门＝写权限闸门（能不能改、该不该改）；两个开关（是否采纳 / 是否落 inbox）＝agent 按人类决策传的参数，不是第二次授权；收件箱条目由人在 workbench 自带 inbox 中挑选落点（2026-12-30 已裁）。A-8 参数由适配层映射 core 既有接口，不新增补丁，对账范围仍为 P1–P7 |
| P-1 | `[integrations.schedule]` 的 `enabled` 默认值 | **已裁（2026-12-30）**：`true`（保留现有工具面） |
| P-2 | `enabled` 门控范围 | **已裁（2026-12-30）**：`schedule_*` 工具与 `host.py` 的 `/schedule/*` 代理同时门控 |
| P-3 | `timeout` 单位与语义 | **已裁（2026-12-30）**：秒、正有限浮点、缺省 `10.0`（覆盖读超时；connect/write/pool 维持 2/5/2） |
| P-4 | `MINIHNS_SCHEDULE_URL` 兼容窗口 | **已裁（2026-12-30）**：迁移窗口内配置 `url` 显式优先、env 兜底，窗口结束移除 env；env 优先级写进 spec |
| — | clear-workspace 是否进契约面及其撤销 | **已裁（2026-12-30）**：排除出契约面（冻结源该路由 test-only 且不建备份） |
| — | 壳 change 归属 | **已裁（2026-12-30）**：单独立壳 change；先做收件箱收窄，undo 改服务端等 A-2/A-6 与 P2 落地后再做 |
| — | 收件箱条目由人在哪里挑选 | **已裁（2026-12-30）**：由人在 workbench 自带的 inbox 里挑选——workbench 已有 inbox 产品功能，适配层做 API 对接即可，不需要新建收件箱 UI；mini 壳不恢复「待确认区」，方案 A（壳只删待确认区、保留待排期区）保持不变；11 §7 不改 |
| — | 未勾选条目的语义（不执行 vs 直接落盘写入） | **已裁（2026-12-30，23:13）**：语义由两个独立开关决定——未采纳＝不执行（不写入）；采纳且落 inbox＝生成收件箱条目由人在 workbench 自带 inbox 挑落点；采纳但不落 inbox＝直接落盘写入；不再需要人裁 |

**2026-12-31 裁决补充（只增不改，逐项标状态；ADR-0083 §9 与用户 2026-12-31 裁决）**

| # | 事项 | 本契约状态 |
| --- | --- | --- |
| — | 确认卡与日程卡的关系 | **已裁（2026-12-31 11:0x）**：收敛为**同一张卡**——卡片类型仍只有 `kind:'schedule'` 一种，内部加批量模式 `mode:'plan'`（多行待确认、执行前）与既有 `mode:'created'` / `mode:'resched'`（单行结果态）；不新增卡片类型。行内两个独立控件：采纳（勾选，默认勾选）+ 落 inbox（开关，默认关）；表头批量控件＝单个三态 inbox 开关 + 文字描述，不改两个独立按钮；**不做长按拖动**；**不新增卡片内意见输入框**（意见走引用回复）；卡片头不加批次摘要「将执行 N 条 · 其中 M 条落 inbox」、`planId` 不渲染、计划级改动理由不展示；计划态不显示「已排期／已改期」标签 |
| — | 审批门消费确认卡结论（对不变量 E 的解释） | **已裁（2026-12-31 18:3x 用户接受 ADR-0083 判定「解释」不修订 E；ADR-0083 §2／§3）**：人在卡上勾选＝批准，审批门凭确认卡凭证返回批准、不再逐条弹审批；凭证 `(plan_id,row_id)` 由人的动作产生；护栏 G0–G2、G4–G5（G3 已取消）。**该判定已人审（2027-01-01；O-7 已接受）**；11 §1「一律」在本 ADR 下仍字面成立（门仍在派发前判定），该读法已随 ADR-0083 人审确认（2027-01-01） |
| — | 撤销粒度 | **已裁（2026-12-31 16:53）**：**不提供「撤销整批」入口**，只做单行撤销（服务端一次 undo 撤一条）；不得引入批量 undo 语义；执行仍按人勾选的行执行；整批否决按 A-8 保留 |
| — | 冲突判定与调整重试 | **已裁（2026-12-31 16:53／16:55）**：确认卡路径不做 mini 侧执行前预检（原 G3 取消）；冲突以 **workbench 返回码**为权威判定；冲突后 agent 在**同一 intent 内**（同一目标条目 + 同一操作类型，仅时间／时长可调）调整并重试覆盖，不回落逐条审批门、不整批中止；**调整后的实际写入结果必须回卡可见**；换目标／换操作类型／改落 inbox 参数必须重新勾选（新计划行／新 `plan_id`） |
| — | 确认卡过期与计时器 | **已裁（2026-12-31 16:53／18:3x）**：同提问卡机制但**不持久化**——进程结束即销毁、立刻过期；**计划正文进程内存暂存（按 `plan_id`）、不落盘、不进会话事件日志**；过期判定**惰性**、不新增独立定时器；过期后该 `plan_id` 全部凭证失效、只留「重新生成」。**TTL 具体值（O-2）、重试上限与已成功行不重跑（O-3）、计划态「调整时间」后凭证是否作废（O-4）、成员只读不持有凭证（O-5）按建议口径由实现 change 定并写进 spec（2026-12-31 18:3x ⑥）**（ADR-0083 §10 已同步标注） |
| — | 排班日志与事件口径 | **已裁（2026-12-31 22:0x 澄清，取代 21:4x 过紧读法）**：不得为排班新立 durable 日志／事件类型；确认卡计划正文不落盘、只在进程内存（按 `plan_id`）；工具调用与返回按内核既有事件记录（`tool/call` / `tool/result` 落 durable 属正常）；读工具回显整份排班、非确认卡写路径的参数与结果保持既有行为，不必脱敏 |
| — | 适配层缺省成员名 | **已裁（2026-12-31 16:14）**：开启团队维度且未传 `memberName` 时给 `"Member"`（冻结源 `strings.settings.teamMemberDefaultName` 为「我」）——**差异有意为之、不追随冻结源**，见 §9.2；不要当成 bug 去对齐 |
| O-1 | 计划正文载体 | **已裁（2026-12-31 18:3x）**：计划正文进程内存暂存（按 `plan_id`）、不落盘、不进会话事件日志；进程结束即销毁、立刻过期 |
| O-2 / O-3 / O-4 / O-5 | TTL 值；重试上限与已成功行不重跑；计划态调整时间后凭证作废；成员只读不持有凭证 | **按建议口径由实现 change 定并写进 spec（18:3x ⑥）；契约面未钉具体值**（ADR-0083 §10 已改为「按建议口径由实现 change 定并写进 spec」；建议：TTL 由实现 change 定｜不允许重跑已成功行｜计划态改计划行后凭证作废｜成员不持有凭证） |
| O-6 | A-7 四类信息是否整体去掉 | **已裁（2026-12-31 18:3x）**：不整体去掉，按建议读法保留给非确认卡路径、确认卡豁免展示（见 §7.1） |
| O-7 | ADR-0083 判「解释」是否被接受 | **已接受（2026-12-31 18:3x）**；ADR-0083 已人审（2027-01-01），其 §11 B-1 记为「已人审确认（2027-01-01）」；若今后改判推翻则属修订 E |
| O-8 / O-9 | 过期是否需服务端独立定时器；过期／否决／取代留痕的事件形状 | **已裁（2026-12-31 18:3x）**：O-8 惰性判定、不新增独立定时器；O-9 不得新造事件类型（确实必须新增属协议变更，停下回报待人审） |

## 9. 适配层契约口径（2027-01-01 复核遗留 4 条与缺省成员名）

> 本节按委托口径补齐 2027-01-01 复核遗留的 4 条契约口径与缺省成员名口径（**只改文档**；现状口径均已在 `change/schedule-vendored-core` 分支的实现分支上实测一致，来源：`sidecar/schedule-adapter/src/adapter.ts`、`tests/adapter.test.ts`、`openspec/changes/schedule-adapter-process/specs/schedule-adapter-process/spec.md`）。4 条口径是复核遗留的契约钉值，不新增裁决；缺省成员名是 2026-12-31 16:14 用户已裁口径。

### 9.1 复核遗留四条

| # | 事项 | 本契约钉的口径 | 现状实测（`measured`，实现分支） | 原先措辞是否覆盖 |
| --- | --- | --- | --- | --- |
| 1 | 多字段 PATCH 的 revision 计数 | `PATCH /schedule/workspace` 的**每个有效字段各自落到一次 core 写、各推进一次 revision** 并发一条 `schedule/changed`；两个合法字段 → revision +2，请求响应头为最终值；「一次写恰好 +1」只指一次 core 写，不是一次 HTTP 请求。校验失败 / 仅带面外字段（见第 3 条）/ 无写入不推进 | `adapter.ts:310-316` 按 `ops` 逐次 `commitWrite` + `advance`（每次 `advance` revision+1 并发 `changed`）；`advance` 注释「多写请求按次推进，不等整请求成功」（`adapter.ts:51-62`） | **覆盖不全**（§2.1 原只写「已提交的写恰好 +1」，有两种读法）→ 已按「每次 core 写各 +1」写死（§2.1、本节） |
| 2 | undo / redo 失败的 HTTP 状态码 | 逆写中途失败（停在中间态）回 **409 `SCHEDULE_UNDO_FAILED` / `SCHEDULE_REDO_FAILED`**，`retryable=false`；空栈（无记录可撤／可重做）回 409；均不推进 revision | `adapter.ts:28-31` `SCHEDULE_UNDO_FAILED: 409`、`SCHEDULE_REDO_FAILED: 409`；`retryable = status >= 500`（`adapter.ts:124`）→ 4xx 为 false；`adapter.test.ts:349-361`「undo 中途失败回 409 … retryable=false」；`schedule-adapter-process` spec §undo/redo「中途失败 SHALL 停在中间态并返回结构化错误」 | **未覆盖**（§4 只写「返回结构化错误」、未定状态码；08 契约 §3 错误表无此两行）→ 已补（§4、本节、08 契约 §3 错误表） |
| 3 | 仅带 `aiWritePolicy` 的 PATCH 状态码 | 带 `aiWritePolicy` 的请求**忽略该字段**（不写入、不报错），随有效字段一起时正常处理有效字段（200）；**仅带 `aiWritePolicy`**（剥离后无有效字段）回 **400 `SCHEDULE_INVALID_INPUT` 且零写入**（revision 不推进） | `adapter.ts:280` `const { aiWritePolicy: _ignored, ...patch } = payload`；`:306-308` 无有效字段抛 `SCHEDULE_INVALID_INPUT`；`:22` 400；`tests/adapter.test.ts:154-170`（与 `dailyCapacityMinutes` 同提交 → 200 且 `aiWritePolicy` 保持原值）；实现分支 tasks 7.1「`aiWritePolicy` 单独提交 400、与其它字段同提交时被忽略」 | **相互矛盾**（§2「透传；不开放 `aiWritePolicy` 改写」未定 400/200；08 契约 §3 `PATCH /api/workspace` 写「允许 `aiWritePolicy`」）；已按实测+冻结源 route 语义钉「400 且零写入」→ 已补（§2、本节） |
| 4 | 多字段应用顺序 | `PATCH /schedule/workspace` 有效字段**应用顺序＝`dailyCapacityMinutes` → `weekStart` → `enableTeam`（含 `memberName`）**；前置校验全部通过后才写（被拒的 PATCH 不动工作区）；部分失败停在该字段、已写字段保留（不做自动回滚，由 undo 兜底） | `adapter.ts:279-317`：先校验全部字段、再按 `ops` 顺序逐次 `commitWrite`：`set_daily_capacity_minutes` → `set_week_start` → `enable_team_dimension`；冻结源顺序为 `weekStart → capacity → enableTeam`；任务 7.1 记录实现分支顺序 | **未覆盖**（§2 无顺序，§6.3「级联非原子」只说跨文件不原子）→ 已补（§2、本节） |

- **与 08 契约的关系**：第 2 条的两行错误码补进 08 契约 §3 错误表；第 3 条与 08 契约 §3 `PATCH /api/workspace` 的差异（08 契约「允许 `aiWritePolicy`」是 A/B 阶段设计口径，已被 P6 不开放改写覆盖）已在 08 契约该行注明按 11 契约与 P6 执行。
- **与 ADR-0082 的关系**：P6 行与 §4 P2、P5 已含对应口径（P6「不开放 `aiWritePolicy` 改写」、P2「中途失败停在中间态并返回结构化错误」、P5「LWW」），不重复。

### 9.2 缺省成员名（2026-12-31 16:14 用户已裁，有意为之，不追随冻结源）

- **口径**：`PATCH /schedule/workspace` 开启团队维度（`enableTeam: true`）且**未传 `memberName`** 时，适配层给 **`"Member"`**。
- **与冻结源的差异**：冻结源 `strings.settings.teamMemberDefaultName` 为「我」；本契约有意**不追随**冻结源，统一用 `"Member"`。
- **不要当成 bug 去对齐**：这是 2026-12-31 16:14 用户已裁口径（「统一用 `"Member"`，不改」），以后不把它当 bug 去「对齐冻结源」。
- **实测锚点**：`adapter.ts:300` `const rawName = patch.memberName === undefined ? "Member" : patch.memberName;`；未传或传空串以外的非空串按原值 trim 后写入，空串/非字符串回 400 `SCHEDULE_INVALID_INPUT`（`adapter.ts:301-303`）。

### 9.3 未裁项与状态说明（逐项列明，避免误读为已裁／已人审）

- **本文整体状态已为「已人审（人审日期 2027-01-01）」**（第 3 行已升级）；ADR-0083 亦已人审（2027-01-01）。本文逐项标注已裁与未裁，整份契约按已人审归档。
- **ADR-0083 §10 的 O-1…O-9**：
  - **已由用户 2026-12-31 18:3x 裁决收口**：O-1（计划正文进程内存暂存、不持久化）、O-6（A-7 四类信息不整体去掉）、O-7（接受 ADR-0083 判「解释」不修订 E）、O-8（惰性判定、不新增独立定时器）、O-9（不得新造事件类型；若确实必须新增才能留痕，属协议变更，停下回报待人审）。
  - **按建议口径交由实现 change 定并写进 spec（18:3x ⑥）**：O-2 TTL 具体值、O-3 失败行／冲突调整重试上限与「已成功行不重跑」（建议不允许重跑）、O-4 计划态「调整时间」后该行凭证作废（建议作废）、O-5 成员会话只读且不持有凭证（建议是）。**契约面尚未钉具体值，仍未钉死**。
  - **已人审确认的读法**：O-7 的「解释」判定已随 ADR-0083 人审确认（2027-01-01；ADR-0083 `status: accepted`，§11 B-1「已人审确认（2027-01-01）」）。ADR-0083 §10 表格已按 2026-12-31 18:3x 裁决回改：O-1/O-6/O-7/O-8/O-9 标为已裁，O-2…O-5 标为按建议口径由实现 change 定并写进 spec。若今后改判推翻「解释」判定，属修订 E。
- **§8 已裁（2026-12-30）、本条仍标「待复核」的项**（本文整体已于 2027-01-01 人审；下列各项的「已裁（2026-12-30）」记载保持不动，复核与否见 §9.3）：**A-2、A-3、A-4、A-5、A-6**（undo/redo 记录形状与栈深度｜refTaskId 正则与索引｜SSE 重放缓冲｜副本补丁 owner 与同步节奏｜壳 undo 栈兼容期）、**P-1、P-2、P-3、P-4**（`enabled` 默认值｜门控范围｜`timeout` 语义｜`MINIHNS_SCHEDULE_URL` 兼容窗口）、**clear-workspace 排除出契约面**、**壳 change 归属**。委托口径把这些列为「仍未裁」，但 §8 记载为 **2026-12-30 已裁**；本契约不改其已裁记载（保持 §8 原文），只在此标注为**待复核项**——若人审要改判为未裁或推翻，另行指示。**A-1、A-7、A-8 已裁并已按 2026-12-31 裁决收窄（见 §1、§7.1、§8）；本文整体已人审（2027-01-01）。**
- **实现 change 留白（不定死、由实现 change 记录）**：凭证核验的具体落点、确认卡 TTL 与重试上限的具体值、冲突调整重试上限、`clear-workspace` 之外的实现细节；见 ADR-0083 §10 与 §12.4。
