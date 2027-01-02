# schedule-adapter-cas：proposal

> 基线 `origin/main@b19e0e25`（已 rebase；#295／#296／#297 已合入）；分支 `change/schedule-adapter-cas`（工作树 `.worktrees/feat-cas-20270102`；**未 push、未开 PR、未合 main**）。**本轮已进 apply 期**（2027-01-02 12:24 用户裁 D-1…D-7 全按推荐）：tasks §1–§4 已实现，**§5 收尾四项留给下一条任务**。依据 11 契约（`docs/agent-team/11-schedule-adapter-contract-2026-12-30.md`）、08 契约（`docs/agent-team/08-schedule-fusion-contract.md`）、ADR-0082（`docs/adr/0082-schedule-adapter-node-process-with-vendored-core.md`）与 F8 现场记录（`docs/verification/schedule-integrations-config-real-endpoint.md:335`，在分支 `change/schedule-integrations-config-impl`）。
> 分叉处的 D-1…D-7 已按推荐裁定并落地，**理由与取舍见 design §8**。

## 术语

- **CAS**：compare-and-swap——写入方带上它读到的版本，服务端只在当前版本仍等于该值时才落盘，否则回冲突。
- **expectedVersion**：客户端声明的「我基于哪个版本改」的正整数；省略即放弃乐观并发保护（沿用 last-write-wins）。
- **适配进程**：`sidecar/schedule-adapter/src/adapter.ts`（Node，独立进程，对外只暴露 11 契约面）。
- **core 副本**：`sidecar/schedule-adapter/vendor/core/`（冻结基线 `690eed0` 的 `packages/core` 可改副本，补丁 P1–P7 已登记）。
- **LWW**：last-write-wins，后写覆盖先写。

## Why

F8（2027-01-02 §3.1 真实端点复验）：对真实适配进程先用一次无条件写把条目版本推到 `2`，再带**过期**的 `expectedVersion=1` 写，服务端**照写成功**（`version` 2 → 3，revision 6 → 7），没有 409 `SCHEDULE_VERSION_CONFLICT`。

根因不是传输丢字段，而是**适配进程写路由显式丢弃它**：`sidecar/schedule-adapter/src/adapter.ts:190` 的 `const { expectedVersion: _ignored, inbox, ...patch } = payload;`（POST 同形在 `:171`，DELETE 路由 `:215` 连查询参数都不解析，`:375` 只取 path）。字段一路无损到达适配层才被剥离。

这是**契约设计**而非缺陷：11 契约 §2 明写「收到 `expectedVersion` **即忽略**（LWW），仍回 200」，§3 把「`expectedVersion` 409 / CAS」列为**未来迭代**，ADR-0082 P5 同口径，`schedule-adapter-process` 规格还有一条 Requirement 把它钉死（`spec.md:129`）。代价是：**乐观并发保护在适配进程这一层实际不存在**（人类在壳上同时编辑会被 agent 的写静默覆盖），且与 08 契约已定义的语义有落差——08 契约 §2/§3 早就写明「不匹配→409 `SCHEDULE_VERSION_CONFLICT`，`details={expectedVersion,actualVersion}`，不落盘不写 audit、不推进 revision」。

用户 2027-01-02 11:03 裁：F2 归 #297 的 canonical-route 线，F8 **单开一条 CAS change**。

## What Changes

1. **CAS 语义进契约面**：`PUT /schedule/items/{id}`（body）与 `DELETE /schedule/items/{id}`（查询参数）接受可选 `expectedVersion`；与目标 item 当前 `version` 不一致时回 **409 `SCHEDULE_VERSION_CONFLICT`**，错误信封带 `details={expectedVersion,actualVersion}`、`field="expectedVersion"`；**不落盘、不写 audit、不推进 revision、不发 SSE `changed`**。
2. **省略即 LWW**（兼容旧 UI）：不带 `expectedVersion` 的写维持现状语义，逐点等价，零回归。
3. **非法值即 400**：`expectedVersion` 非正整数 → 400 `SCHEDULE_INVALID_INPUT`（沿用适配层既有词），零写入。
4. **落点二选一，本轮只给推荐**：推荐把「比较 + 写入」下沉到 core 副本做成补丁 **P8**（比较与写落在 core 的 per-root 串行队列内，真正原子）；退路是只在适配层前置校验（不动副本，但存在 TOCTOU 窗口）。取舍见 design §4。
5. **契约面同步**（**均需人审**）：11 契约 §2 表两行（PUT、DELETE）、§3 缺口表一行、§6 边界 1；08 契约 §2/§3 加「适配层已实现」口径；ADR-0082 P5 行；mini 侧审批简报里「适配层忽略 `expectedVersion`，不能假定 CAS」这句文案。
6. **确认卡路径的读法**：ADR-0083 §3.4 以「workbench 返回码」为冲突权威；CAS 落地后 `SCHEDULE_VERSION_CONFLICT` 自然成为冲突码，纳入「同一 intent 内调整重试」集合；**G3 式执行前预检仍不恢复**（已被 2026-12-31 16:53 取消）。

## 明确不做

- 不实现 `POST /schedule/items` 的创建态 CAS（`expectedVersion` 对创建不适用，08 契约同口径）。
- 不给 projects / stages / workspace / timer 加 `expectedVersion`（契约面只定义在 items 上）。
- 不做跨条目批量 CAS、不做事务、不做版本历史查询端点。
- 不恢复 ADR-0083 已取消的 G3「执行前重读比对前像」预检。
- 不改 mini 内核（`src/mini_harness/loop/**` 等）、不新增 durable 事件类型、不改会话事件日志口径。
- 不动已开 PR 的分支（#291 / #297 等）；本分支只新增本 change 目录与 UAT 骨架。
- 不 push、不建 PR、不合 main。

## 改动白名单（唯一写者）

本分支只写 `openspec/changes/schedule-adapter-cas/**` 与 `docs/verification/schedule-adapter-cas-uat.md`。
apply 期的落地面（另立分支、经人审后执行）：`sidecar/schedule-adapter/src/adapter.ts`、`sidecar/schedule-adapter/vendor/core/src/application/schedule-service.ts`（P8）、`sidecar/schedule-adapter/vendor/SOURCE.md`（登记 P8）、`sidecar/schedule-adapter/tests/**`、`docs/agent-team/11-*.md`、`docs/agent-team/08-*.md`、`docs/adr/0082-*.md`、`src/mini_harness/tools/schedule_tools.py`（审批简报文案）。

## 可执行验收

| # | 判据（可观察值） | 怎么跑 |
| --- | --- | --- |
| A1 | 带过期 `expectedVersion` 的 PUT → 409 `SCHEDULE_VERSION_CONFLICT`、`details={expectedVersion,actualVersion}`；item 文件字节不变、audit 数不变、revision 不前进、不发 `changed` | 适配层契约测试 + 真实端点 |
| A2 | 带过期 `expectedVersion` 的 DELETE → 同上 409，item 仍在 | 同上 |
| A3 | 带**正确** `expectedVersion` 的 PUT/DELETE → 成功，写后 `version` +1 | 同上 |
| A4 | **不带** `expectedVersion` 的写 → 与基线逐点等价（仍是 LWW、仍 200/204），零回归 | 既有契约测试全绿 + 对照 |
| A5 | 非法 `expectedVersion`（0 / 负数 / 非整数）→ 400 `SCHEDULE_INVALID_INPUT`，零写入 | 契约测试 |
| A6 | 副本对账：P8 登记进 `SOURCE.md`，`python3 scripts/check-vendored-core-drift.py` 退出码 0（其余文件仍 OK） | 漂移检查脚本 |
| A7 | mini 侧：写工具带 `expectedVersion` 时不再声称「不能假定 CAS」；4xx 仍结构化为 `TOOL_IO_FAILED` + 原码 | `pytest tests/test_schedule_tools.py` |
| A8 | 规格校验通过 | `npx -y @fission-ai/openspec@2.4.1 validate schedule-adapter-cas --strict` |

## 依赖与阻塞

| 项 | 状态 | 处置 |
| --- | --- | --- |
| 人审 D-1…D-7（design §8） | **未回** | 涉及契约面改动、错误码启用、core 副本改动，未回之前 apply 不得开工（tasks §0） |
| `schedule-adapter-process` 未归档 | 阻塞归档期 delta | 主规格 `openspec/specs/schedule-adapter-process/` 尚不存在，本 change 的 `MODIFIED` delta 需在它先归档后才生效（design §8.1；实测 openspec INFO） |
| F1（canonical `/api/*`）/ F7 未合入 | 阻塞 apply 期切分支 | 两者改同一段路由代码，apply 期在其合入后切分支或先 rebase（design §9） |

## 回滚

`git revert` 整支 change：适配层回到「忽略 `expectedVersion`、仍 LWW」，11/08 契约与 ADR-0082 P5 行回改。**已写下的历史数据不受影响**（`version` 字段是既有字段，CAS 不新增落盘格式）。无迁移、无协议面**新增**（`SCHEDULE_VERSION_CONFLICT` 是 08 契约早有的码）。

## 可逆性

**代码与契约完全可逆**；回滚后 409 `SCHEDULE_VERSION_CONFLICT` 不再出现，客户端回到静默覆盖。唯一不可逆的是期间被拒绝的写入——客户端需重试（人可接受重试；agent 需按 ADR-0083 §3.4 调整）。

## 证据标注

| 说法 | 标注 |
| --- | --- |
| 适配进程在 `adapter.ts:190` 显式剥离 `expectedVersion`（POST `:171`、DELETE 路由 `:215` 不解析查询串） | measured（读码，基线 `6917a46f`） |
| mini 侧确实发出 `expectedVersion`（`schedule_tools.py:117`、`:98`、`:162`） | measured（读码） |
| core 的 `putItem` 无版本断言；唯一的版本冲突断言在 proposal apply 路径（`schedule-service.ts:228-231`），不在契约面 | measured（读码） |
| core 有 per-root 串行队列（`schedule-service.ts:846-859` 的 `serialize` / `commitWrite`） | measured（读码） |
| 过期 `expectedVersion` 写入照写成功（version 2→3、revision 6→7、无 409） | measured（`docs/verification/schedule-integrations-config-real-endpoint.md:335`，分支 `change/schedule-integrations-config-impl`） |
| 11 契约把 CAS 列为「未来迭代」、ADR-0082 P5 记「即忽略（LWW）」 | measured（读文档） |
| 08 契约早已定义 409 `SCHEDULE_VERSION_CONFLICT` 与 `details={expectedVersion,actualVersion}` | measured（读文档） |
| 只在适配层前置校验存在 TOCTOU 窗口（比较与写不在同一串行队列内） | inferred（由 `serialize` 只包住 `commitWrite` 推出） |

## DSH 对齐

无 DSH 对应物（排班服务无 DSH 对应物，11 §7 引用纪律）。六条不变量不受影响：排班数据不进会话事件日志、不进工具管线、不参与围栏与上下文预算。
