# schedule-adapter-cas：tasks

> 每个任务是一个 red → green 单切片，括号里是它测的 seam。一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。
> **本轮状态（2027-01-02）：只到提案**——本 change 目录、design 选项与 UAT 骨架已落，**未 apply、未写实现代码、未 push、未开 PR、未合 main**。
> §0 的 D-1…D-7 人审未回之前，1.x 全部不得开工（涉及契约面改动、协议面错误码启用、core 副本改动）。

## 0. 开工前置（全部需人审回话）

- [ ] 0.1 **D-1** 11 契约是否进 CAS 条款（改 §2 表 PUT/DELETE 两行、§3 缺口表一行、§6 边界 1）—— 人审回话
- [ ] 0.2 **D-2** 落点：core 副本补丁 P8（推荐）｜只动适配层前置校验—— 人审回话
- [ ] 0.3 **D-3** 错误码：`SCHEDULE_VERSION_CONFLICT`（推荐，08 契约既有码）｜复用适配层 `SCHEDULE_CONFLICT`—— 人审回话
- [ ] 0.4 **D-4** ADR 形式：扩 ADR-0082 补丁表（推荐）｜新立 ADR-0084—— 人审回话
- [ ] 0.5 **D-5** 创建态 `POST /schedule/items` 带 `expectedVersion` 是否 400（推荐 400）—— 人审回话
- [ ] 0.6 **D-6** 确认卡路径是否恢复执行前预检（推荐不恢复，只纳入冲突码集合）—— 人审回话
- [ ] 0.7 **D-7** mini 侧审批简报文案是否随之改（推荐改）—— 人审回话
- [ ] 0.8 **分支基准**：F1（canonical `/api/*`，分支 `change/schedule-adapter-canonical-route`）与 F7 未合入且改同一段路由代码 —— apply 期在其合入后切分支，或先 rebase
- [ ] 0.9 UAT 场次骨架 `docs/verification/schedule-adapter-cas-uat.md` 已落（随本 change），apply 期按实测填值
- [ ] 0.10 **归档序硬前置** —— 实测 `openspec validate schedule-adapter-cas --strict` 通过但给 INFO：`schedule-adapter-process` 主规格尚未存在（该 change 未归档），本 change 的 `MODIFIED` delta 在归档期才生效。归档序必须是 `schedule-adapter-process` 先归档 → 本 change 再 sync（见 design §8.1）

## 1. 契约面（先红后绿：先改规格再改代码）

- [ ] 1.1 规格 delta：`specs/schedule-adapter-process/spec.md` 的 `MODIFIED`（Requirement「人类并发编辑按 LWW」→「按 expectedVersion 做 CAS 判定」）+ `ADDED`（冲突结果形状、revision 不推进、省略即 LWW）—— 判据：`openspec validate schedule-adapter-cas --strict` 退出码 0
- [ ] 1.2 11 契约 §2 表 PUT 行改写 —— 判据：文档行与 1.1 规格逐句对齐（人工对读表）
- [ ] 1.3 11 契约 §2 表 DELETE 行补 `expectedVersion` 查询参数与 409 —— 同上
- [ ] 1.4 11 契约 §3 缺口表「`expectedVersion` 409 / CAS」行分类改写 —— 同上
- [ ] 1.5 11 契约 §6 边界 1 改写（含「未声明仍是 LWW」的部分生效口径） —— 同上
- [ ] 1.6 08 契约 §2/§3 加「适配层已实现」口径（不动既有 `SCHEDULE_INVALID_ARGUMENT` 与适配层 `SCHEDULE_INVALID_INPUT` 的词不一致，另记） —— 同上
- [ ] 1.7 ADR-0082 §4 补丁表：P5 行改写 + 新增 P8 行（目标文件、说明、补丁后 sha256） —— 判据：`python3 scripts/check-vendored-core-drift.py` 退出码 0
- [ ] 1.8 ADR-0083 §3.4 / §8 风险行同步（`SCHEDULE_VERSION_CONFLICT` 入冲突码集合） —— 判据：与 1.5 逐句对读

## 2. core 副本补丁 P8（seam：core 单元测试；**仅在 D-2 = B 时开工**）

- [ ] 2.1 红：core 测试新增一例——同 `expectedVersion` 的两次并发写，第二次冲突、`version` 只 +1、audit 不增 —— 判据：`vendor/tests/core/` 对应用例红
- [ ] 2.2 绿：`putItem` / `deleteItem` 接受可选 `expectedVersion`，**比较与写在同一 per-root 串行队列内**（复用 `schedule-service.ts:846-859` 的 `serialize`） —— 判据：2.1 转绿
- [ ] 2.3 冲突抛错形状对齐 core 既有 proposal 路径文案（`version conflict for {id}: expected {x}, found {y}`） —— 判据：core 用例逐字断言
- [ ] 2.4 `SOURCE.md` 登记 P8（补丁后 sha256）+ 漂移对账通过 —— 判据：`python3 scripts/check-vendored-core-drift.py` 退出码 0
- [ ] 2.5 副本文件数与 core 源文件数不变（P8 MUST NOT 新增 core 源文件） —— 判据：`vendor/core/` 文件清单比对

## 3. 适配进程（seam：适配层契约测试）

- [ ] 3.1 红：`PUT /schedule/items/:id` 带过期 `expectedVersion` → 期望 409 `SCHEDULE_VERSION_CONFLICT` + `details={expectedVersion,actualVersion}` + 零写入 —— 判据：`adapter.test.ts` 用例红
- [ ] 3.2 绿：适配层解析并传递 `expectedVersion`，把 core 冲突映射成 409 + 双形状错误信封（`error` 与 `errorDetail{code,detail,retryable,field,details,epoch,revision}`） —— 判据：3.1 转绿
- [ ] 3.3 红→绿：`DELETE /schedule/items/:id?expectedVersion=N` 过期 → 409，item 仍在 —— 判据：用例红转绿
- [ ] 3.4 红→绿：适配层解析查询参数（当前 `:375` 只取 path，查询串整段丢弃） —— 判据：DELETE 用例转绿
- [ ] 3.5 红→绿：非法 `expectedVersion`（0 / 负数 / 非整数）→ 400 `SCHEDULE_INVALID_INPUT` + `field="expectedVersion"` + 零写入 —— 判据：用例红转绿
- [ ] 3.6 409 不推进 revision、不发 SSE `schedule/changed` —— 判据：用例断言响应头 revision 与订阅端收到的帧
- [ ] 3.7 **零回归对照**：不带 `expectedVersion` 的写与基线逐点等价（仍 LWW、仍 200/204） —— 判据：既有 `adapter.test.ts` 全绿 + 新增对照用例
- [ ] 3.8 适配层门禁：`sidecar/schedule-adapter/scripts/gate.sh` 的 `tsc --noEmit` 与 vitest 全绿 —— 判据：退出码 0

## 4. mini 侧（seam ② 工具契约）

- [ ] 4.1 红→绿：写工具带 `expectedVersion` 命中 409 → `TOOL_IO_FAILED` + 原码 + `details` 透传 —— 判据：`tests/test_schedule_tools.py` 用例红转绿
- [ ] 4.2 红→绿：审批简报文案改写（去掉「适配层忽略 `expectedVersion`，不能假定 CAS」，写明 CAS 判定与冲突码） —— 判据：审批简报快照用例红转绿
- [ ] 4.3 Python 四道门（pytest / ruff / mypy / coverage）全绿 —— 判据：退出码 0

## 5. 收尾

- [ ] 5.1 真实端点验收 —— `docs/verification/schedule-adapter-cas-real-endpoint.md`（起真进程复现 F8 场景：先无条件写推版本 → 带过期 `expectedVersion` 写 → 必须 409、文件字节不变、revision 不前进、不发 `changed`；含修前对照 0/N 与并发对照「恰好一成一冲突」）
- [ ] 5.2 UAT 验收 —— `docs/verification/schedule-adapter-cas-uat.md` 填实测值；独立代理跑与判决，人专场次升级问人
- [ ] 5.3 变异测试一轮 —— 至少 5 个单点变异（比较恒真 / 删 `details` / 409 也推进 revision / DELETE 不校验 / 错误码写错）要求全杀，每变异后按 sha256 还原
- [ ] 5.4 Learning Gate —— 按 `docs/lessons.md` 现行容量消化（**注意该文件已贴线，本轮未动**）
- [ ] 5.5 归档 —— sync delta 进主规格 `schedule-adapter-process`，`openspec validate --all --strict` 全绿；不在本任务书范围
