# schedule-adapter-cas：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。
> **本轮状态（2027-01-02 18:xx，§5 收尾轮）**：D-1…D-7 人审已回（2026-01-02 12:24 用户裁「全按推荐，继续走 apply 期」）；**§1–§4 已实现**（契约面 → core 副本 P8 → 适配层 → mini 侧）；**§5 收尾四项已做**：§5.1 真实端点复验（三态 3/3 PASS，修前对照 0/3）、§5.2 独立代理 UAT、§5.3 变异 7/7 全杀、§5.4 Learning Gate（lessons.md 合并进 L-202／L-205／L-206，260/260 行、校验通过）。分支 `change/schedule-adapter-cas`，**已 rebase 到 `origin/main@abe7cd55`（#287／#288／#289／#290／#299 已合入）**；U7/U8 已在最终 HEAD 的干净工作树上由独立子代理重跑；**已 push 到 origin 并开 PR（base=main，未合并）**。

## 0. 开工前置（人审已回）

- [x] 0.1 **D-1** 11 契约进 CAS 条款（改 §2 表 PUT/DELETE 两行、§3 缺口表一行、§6 边界 1）—— 人审 2027-01-02 回「进」→ 已落 §1.2／1.3／1.4／1.5
- [x] 0.2 **D-2** 落点：**core 副本补丁 P8**（比较与写落在 per-root 串行队列内）—— 人审回「P8」→ 已落 §2
- [x] 0.3 **D-3** 错误码：沿用 08 契约既有 `SCHEDULE_VERSION_CONFLICT`（409），`details={expectedVersion,actualVersion}`、`field="expectedVersion"` —— 人审回「既有码」→ 已落 §3
- [x] 0.4 **D-4** ADR 形式：扩 ADR-0082 补丁表（P5 改写 + 新增 P8），**不新立 ADR** —— 人审回「扩 ADR-0082」→ 已落 §1.7
- [x] 0.5 **D-5** 创建态 `POST /schedule/items` 带 `expectedVersion` → 400 `SCHEDULE_INVALID_INPUT`、零写入 —— 人审回「400」→ 已落 §3（适配层 + 规格 delta）
- [x] 0.6 **D-6** 确认卡路径**不恢复**执行前预检（G3），只把 `SCHEDULE_VERSION_CONFLICT` 纳入冲突码集合 —— 人审回「不恢复」→ 已落 §1.8
- [x] 0.7 **D-7** mini 侧审批简报文案随之改（去掉「适配层忽略 `expectedVersion`，不能假定 CAS」）—— 人审回「改」→ 契约侧已落 §1.2–§1.5／§7.1，工具侧见 §4.2 的**跨分支遗留**
- [x] 0.8 **分支基准**：本分支已 **rebase 到 `origin/main@abe7cd55`**（#287／#288／#289／#290／#299 均已合入 main）。rebase 冲突只有一处（`src/mini_harness/tools/schedule_tools.py`），按**并集**解：保留 #289 的 `_ConfirmRef`／`_InboxField` 类层级与确认卡引用（`planId`/`rowId`）、保留 #290 的 `log_policy` 挂载与 #289 的确认卡工具 `schedule_confirm_write_plan`，同时叠加本 change 的 `expectedVersion` 字段与其 CAS 口径文案；`shell/src` 无冲突（#287／#288 的客户端改动原样保留，diff 为空）。另有一处变基残留（`UpdateItemArgs` 块里的 `<<<<<<< HEAD` 行）由变基提交带入，已在本轮单独提交清掉
- [x] 0.9 UAT 场次骨架 `docs/verification/schedule-adapter-cas-uat.md` 已落（随提案），**实测值待 §5.2 独立代理填**
- [ ] 0.10 **归档序硬前置**（未动，仍阻塞归档期 delta）：`schedule-adapter-process` 主规格尚未存在（该 change 未归档），本 change 的 `MODIFIED` delta 在归档期才生效 —— 归档序必须是 `schedule-adapter-process` 先归档 → 本 change 再 sync（design §8.1）

## 1. 契约面（先红后绿：先改规格再改代码）

- [x] 1.1 规格 delta：`specs/schedule-adapter-process/spec.md` 的 `MODIFIED`（Requirement「人类并发编辑按 LWW」→「按 expectedVersion 做 CAS 判定」）+ `ADDED`（冲突结果形状、revision 不推进、省略即 LWW）—— 判据：`openspec validate schedule-adapter-cas --strict` 退出码 0
- [x] 1.2 11 契约 §2 表 PUT 行改写（CAS 判定 / 409 形状 / 省略即 LWW）—— 判据：与 1.1 规格逐句对齐
- [x] 1.3 11 契约 §2 表 DELETE 行补 `expectedVersion` 查询参数与 409 —— 同上
- [x] 1.4 11 契约 §3 缺口表「`expectedVersion` 409 / CAS」行分类改写（未来迭代 → 本 change 实现，落点＝P8）—— 同上
- [x] 1.5 11 契约 §6 边界 1 改写（LWW 部分生效 + 与 ADR-0083 §3.4 冲突码集合对齐）—— 同上
- [x] 1.6 08 契约 §2／§3 加「适配层已实现」口径（`SCHEDULE_INVALID_ARGUMENT` vs 适配层 `SCHEDULE_INVALID_INPUT` 的词不一致**另记，不在本 change 范围**）—— 同上
- [x] 1.7 ADR-0082 §4 补丁表：P5 行改写 + 新增 P8 行 —— 判据：`python3 scripts/check-vendored-core-drift.py` 退出码 0
- [x] 1.8 ADR-0083 §3.4（冲突码集合）／§8 风险行（部分生效）／§2「写前必读 CAS」行／G3 行同步 —— 判据：与 1.5 逐句对读

## 2. core 副本补丁 P8（seam：core 单元测试）

- [x] 2.1 红：core 测试新增用例——同 `expectedVersion` 的两次并发写，第二个冲突、`version` 只 +1、audit 不增 —— `vendor/tests/core/cas-version.test.ts` 4 条用例
- [x] 2.2 绿：`putItem` / `deleteItem` 接受可选 `expectedVersion`，**比较与写在同一 per-root 串行队列内**（复用 `serialize`）—— 判据：2.1 转绿
- [x] 2.3 冲突抛错形状对齐 core 既有 proposal 路径文案（`version conflict for {id}: expected {x}, found {y}`）—— core 用例逐字断言
- [x] 2.4 `SOURCE.md` 登记 P8（补丁后 sha256 `01df81f9…`）+ 新增用例文件登记 —— 判据：`python3 scripts/check-vendored-core-drift.py` 退出码 0（OK 30 / PATCHED 3 / DRIFT 0 / EXTRA 0）
- [x] 2.5 副本**未新增 core 源文件**（P8 只改 `schedule-service.ts` 一个源文件；新增的只有 `vendor/tests/core/cas-version.test.ts` 用例文件，已登记）—— 判据：`vendor/core/` 文件清单比对

## 3. 适配进程（seam：适配层契约测试）

- [x] 3.1 红→绿：`PUT /schedule/items/:id` 带过期 `expectedVersion` → 409 `SCHEDULE_VERSION_CONFLICT` + `details={expectedVersion,actualVersion}` + 零写入 —— `adapter.test.ts`「A1 CAS」
- [x] 3.2 绿：适配层解析并传递 `expectedVersion`（不再剥离），把 core 冲突映射成 409 + 双形状错误信封（`error` 与 `errorDetail{code,detail,retryable,field,details,epoch,revision}`）—— 判据：A1 转绿
- [x] 3.3 红→绿：`DELETE /schedule/items/:id?expectedVersion=N` 过期 → 409，item 仍在 —— `adapter.test.ts`「A2 CAS」
- [x] 3.4 红→绿：适配层解析查询参数（`req.url` 改用 `URL` 解析，`searchParams` 传入路由）—— 判据：DELETE 用例转绿
- [x] 3.5 红→绿：非法 `expectedVersion`（0／负数／非整数／非数字串）→ 400 `SCHEDULE_INVALID_INPUT` + `field="expectedVersion"` + 零写入 —— `adapter.test.ts`「A5 CAS」
- [x] 3.6 409 不推进 revision、不发 SSE `schedule/changed` —— A1 断言响应头 revision 与 SSE 重放无 `changed` 帧
- [x] 3.7 **零回归对照**：不带 `expectedVersion` 的写与基线逐点等价（仍 LWW、仍 200/204）—— `adapter.test.ts`「A4 CAS」+ 既有写面用例改为不带 `expectedVersion`
- [x] 3.8 适配层门禁：`sidecar/schedule-adapter/scripts/gate.sh` 的 `tsc --noEmit` 与 vitest 全绿 —— 判据：退出码 0（vitest 149 passed / 1 条既知钉住失败；下限由 138 抬到 149）

## 4. mini 侧（seam ② 工具契约）

- [x] 4.1 红→绿：写工具命中 409 → `TOOL_IO_FAILED` + 原码 + `details` 透传 —— 判据：`tests/test_schedule_tools.py`（既有 409 用例 + 新增 CAS 文案/透传用例）红转绿
- [x] 4.2 红→绿：审批简报文案改写 —— **已落**（#291 合入后一并改）：`schedule_tools.py` 的 `_FIELD_SCHEMA["expectedVersion"]`（「适配层可能忽略，不能假定 CAS」→「带则服务端做 CAS 判定，版本不符回 409 `SCHEDULE_VERSION_CONFLICT`；不带即 LWW」）、审批简报状态行（「适配层忽略 expectedVersion，不能假定 CAS」→「带 expectedVersion 时服务端做 CAS 判定，版本不符回 409 `SCHEDULE_VERSION_CONFLICT」；未带则仍是 last-write-wins）、两个写工具的 `expectedVersion` 字段说明与工具描述；**并改掉 #291 留下的「简报里必须出现『不能假定 CAS』」那条断言**（改为断言出现 CAS 口径、且**不再**出现「不能假定 CAS」）；11 契约 §7.1 第 1 条同一句也已改
- [x] 4.3 Python 四道门（pytest / ruff / ruff format / mypy --strict / 覆盖率）全绿 —— 判据：退出码 0

## 5. 收尾（本轮做，2027-01-02 18:xx）

- [x] 5.1 真实端点验收 —— `docs/verification/schedule-adapter-cas-real-endpoint.md`：真适配进程（node 子进程、随机端口、临时数据根、真实落盘文件）复现 F8 场景。**CAS 三态 3/3 PASS**（带正确 `expectedVersion` 200／version+1／revision+1／一条 `changed` 帧；带过期 409 + `errorDetail.code=SCHEDULE_VERSION_CONFLICT` + `details={expectedVersion,actualVersion}` + 零写入 + revision 不前进 + 无 `changed` 帧；不带 `expectedVersion` 仍 LWW 200）；**修前对照（origin/main@abe7cd55 同请求）0/3——返回 200 且照写，version 1→2**，F8 症状原样复现
- [x] 5.2 UAT 验收 —— `docs/verification/schedule-adapter-cas-uat.md`：**独立子代理执行**，九场 **9/9 PASS**（U1 409 拒绝零写入／U2 200 version+1／U3 省略即 LWW／U4 删除过期 409 item 仍在／U5 非法值 0/-1/1.5 → 400 `SCHEDULE_INVALID_INPUT` `field=expectedVersion`／U6 并发恰好一成一拒、version 只 +1（非 misses）／U7 mini 侧 `TOOL_IO_FAILED` + 原码 + `details` 透传／U8 审批简报 CAS 口径、旧短语全文检索为 False／**U9＝SHELL-3 成立**：壳收到 409 后 `writeItem` 返回 false、本地 item 未被覆盖、`undoStack` 未增、错误区显示 `SCHEDULE_VERSION_CONFLICT`）。局限 L2–L5 已如实记在手册里（U8 未走真机 UI 截图、U9 用 mock fetch、未测 `POST` 带 `expectedVersion`→400、未逐字节比对 `audit/`）。**U7/U8 已于 2027-01-02 18:5x 由独立子代理在最终 HEAD `67531186` 的干净工作树上重跑（U7 `TOOL_IO_FAILED` + `SCHEDULE_VERSION_CONFLICT` + `details={expectedVersion:3,actualVersion:4}` 原样透传，并带正确版本的对照写 `outcome=OK`；U8 update/delete 两条审批简报的【状态】行含 version=5 与 CAS 口径、【schema】行含 expectedVersion 语义、旧短语全文检索 False）——上一轮取自含未提交修复工作树的 U7/U8 证据已作废（原文保留在手册执行记录 R4-B），权威读数见 R4-A**
- [x] 5.3 变异测试一轮 —— `docs/verification/schedule-adapter-cas-mutation.md`：**7 个单点变异全部被杀（7/7）**，覆盖任务点名的五类（比较方向 M1／适配层剥离 `expectedVersion` M2／409 改成 200 M3／错误码写错 M4／per-root 串行队列被绕过 M5）另加两项（省略即误报冲突 M6／DELETE 不校验 M7）；基线复核 149 passed / 1 已钉住失败、不降
- [x] 5.4 Learning Gate —— 按 `docs/lessons.md` 现行容量消化：**不新增条目**（收件箱已 15/15 贴线），改为把本轮可复用教训并进现有三条：**L-202**（真实端点复验必须带修前对照、三态要一次跑齐）、**L-205**（并发控制的变异要覆盖「字段被剥离／比较方向反／队列被绕过」三类退化）、**L-206**（并发控制的契约要写三态与被拒请求零副作用；上游不认识该字段时不得静默剥离＝F8）。`scripts/check-lessons.py` 通过：全文 **260/260 行**、收件箱 15/15、规则表 18/20
- [ ] 5.5 归档 —— sync delta 进主规格 `schedule-adapter-process`，`openspec validate --all --strict` 全绿；不在本任务书范围

## 实施记录（2027-01-02，apply 期）

### 落点与语义对应

| 契约条款 | 实现落点 | 文件 |
| --- | --- | --- |
| 带 `expectedVersion` 时按 CAS 判定（PUT body／DELETE 查询参数） | core 副本 `putItem` / `deleteItem` 增可选 `expectedVersion`，**比较在 per-root 串行队列内**（`serialize` → `commit` → op），不匹配抛 `ScheduleError("SCHEDULE_VERSION_CONFLICT", …)` 带 `meta={field,details}` | `vendor/core/src/application/schedule-service.ts`（补丁 **P8**） |
| 409 形状（`code`／`detail`／`retryable=false`／`field`／`details`／epoch／revision） | 适配层 `fail()` 读 `ScheduleError.meta` 组装 `errorDetail`，并保留旧形状 `error` | `sidecar/schedule-adapter/src/adapter.ts` |
| 零写入 / 不推进 revision / 不发 `changed` | 冲突在 core op 内抛出 → `commit` 不写 journal → 适配层不产生 `changed` → 不调 `advance()` | 同上 + core |
| 省略即 LWW（零回归） | `expectedVersion` 省略时 core 不做比较；适配层不剥离字段但不下传比较值 | 同上 |
| 非法值 400 `SCHEDULE_INVALID_INPUT` + `field="expectedVersion"` | 适配层 `parseExpectedVersion()` 前置校验（0／负数／非整数／非数字串） | `sidecar/schedule-adapter/src/adapter.ts` |
| 创建态 `POST` 带 `expectedVersion` 回 400 | `POST /items` 路由显式拒绝 | 同上 |
| 并发一成一拒 | 比较与写在同一队列 → 后到者读到已 +1 的 `version` → 被拒 | core P8 |

### 门禁实测读数（本轮）

| 门禁 | 命令 | 结果 |
| --- | --- | --- |
| sidecar 门禁 | `bash sidecar/schedule-adapter/scripts/gate.sh` | 退出码 **0**（vitest 149 passed / 1 条既知钉住失败；下限 138 → 149） |
| TS 类型 | `npx tsc --noEmit`（sidecar） | 退出码 **0** |
| 副本漂移对账 | `python3 scripts/check-vendored-core-drift.py` | 退出码 **0**（OK 30 / PATCHED 3 / DRIFT 0 / MISSING 0 / EXTRA 0 / PATCH_UNKNOWN 0） |
| Python 四道门 | `ruff format --diff` / `ruff check` / `mypy --strict src` / `pytest` + 覆盖率 | ruff／format／mypy **退出码 0**；**本 change 相关的 `tests/test_schedule_tools.py` 10 passed**；全量 pytest **2202 passed / 28 failed / 13 skipped**，28 条失败**全部落在 `test_bash_tool` / `test_cli_commands` / `test_cli_host` / `test_cli_host_attachments` / `test_cli_run` / `test_cli_serve` / `test_team_cancel_propagation` / `test_turn_cancel`**，**schedule 相关 0 条失败**；**同一失败集合在「把我的改动 stash 掉」的基线上原样复现（28 failed / 176 passed，同文件分布）**，属沙箱/子进程/取消时序的既有环境失败，不是本 change 引入。覆盖率 `TOTAL 94.68%`（地板 94） |
| 依赖方向 | `python3 scripts/check-import-boundaries.py` | 退出码 **0** |
| 规格结构 | `openspec validate schedule-adapter-cas --strict` | valid（退出码 **0**；仍有 INFO：`schedule-adapter-process` 主规格未归档，`MODIFIED` delta 归档期才生效——见 0.10） |
| 归档前校验 | `scripts/check-change.sh schedule-adapter-cas` | **红**（缺 `docs/verification/schedule-adapter-cas-contract.md`、`-mutation.md`、UAT 实测值与「Attention」段；另 tasks §5 四项未勾）——**属 §5 收尾项，不是本轮回归** |

### 遗留与阻塞（留给下一条任务／跨分支）

1. **§5 收尾四项已做完**（本轮 2027-01-02 18:xx）：真实端点复验（3/3，修前对照 0/3）、独立代理 UAT（9/9 PASS，含 SHELL-3）、变异 7/7 全杀、Learning Gate（lessons.md 并进 L-202／L-205／L-206，260/260 行）。
2. **壳侧第一次会遇到 409**：CAS 落地后人类并发编辑会真回 409；08 契约 SHELL-3「壳收到 409 不覆盖本地状态」**已在 §5 的独立代理 UAT 里验过（U9 PASS）**——`writeItem` 收到 409 返回 false、本地 item 未被覆盖、`undoStack` 未增、错误区显示 `SCHEDULE_VERSION_CONFLICT`。局限：U9 用 mock fetch 验本地状态机，未做壳↔真实适配进程的端到端。
3. **`schedule-integrations-config` change 目录里的历史措辞**（`openspec/changes/schedule-integrations-config/tasks.md` 记着「适配层忽略 expectedVersion，不能假定 CAS」）**未改**——那是另一条已合入 change 的历史实现记录，不在本 change 写域；口径以本 change 的 11／08 契约与 ADR-0082 P8 为准。
4. **归档序**：`schedule-adapter-process` 必须先归档，本 change 的 `MODIFIED` delta 再 sync（0.10）。
5. **收尾前须再确认 `origin/main` 是否变动**（本轮末已确认并 rebase 到 `abe7cd55`）。
