# 验证契约

**日期**：2026-12-31（归档期补立于 2027-01-02）。本 change 的人审页；不写实现代码。

**实现状态（2026-12-31）**：适配进程与 core 可改副本整包落地于分支 `change/schedule-vendored-core`（自 `origin/main@17a81158` 切出）；该分支已并入 main（PR #286）。本 change 的规格与收尾记录仍留在 `openspec/changes/schedule-adapter-process/`，本轮做归档（目录移入 `openspec/changes/archive/`、delta 同步进 `openspec/specs/schedule-adapter-process/spec.md`）。

## 目标

在冻结基线 `trial/agent-rd@690eed0` 的 `packages/core` 可改副本之上打补丁 P1–P7，并实现一个独立的 Node 适配进程，只暴露 11 契约 §2 的端点面；副本相对基线的每个差异可由一份清单逐项对账，未登记的差异判漂移。

## 可观察行为

1. 副本相对冻结基线的差异逐条登记进 `SOURCE.md` 的「已声明补丁」表并对应 ADR-0082 §4 的 P1–P7；未登记的差异判 DRIFT（`scripts/check-vendored-core-drift.py` 退出码 0）
2. `itemBaseSchema` 带可选 `refTaskId` 往返不丢，`schemaVersion` 保持 1
3. core 提供服务端权威 undo/redo（表驱动覆盖 21 个写函数，栈深 50，新写清 redo，逆写按逆序，中途失败停在中间态不自动回滚）
4. 适配进程只暴露 11 §2 的契约面端点；契约面外端点 404；`aiWritePolicy` 不可改写；`X-Schedule-Actor` 不改变写入语义
5. 每个响应带 `X-Schedule-Epoch` / `X-Schedule-Revision`；错误同时给 `error` 与 `errorDetail`；已提交写 revision 恰好 +1，校验失败 / 409 / 无写入不推进
6. `GET /schedule/events` 发 `ready` / `changed` / `resync`；`Last-Event-ID` 重放缓冲内更大 revision 的事件；缓冲 64 条；跳号或换 epoch 要求 resync
7. 本轮人类并发编辑按 LWW：`expectedVersion` 被忽略仍回 200
8. 收件箱落点由参数决定（落＝省略 `plainDate`、不落＝带 `plainDate` 直写）
9. 冻结源 `tests/core`（17 文件 / 2,168 行）逐字节纳入并纳入漂移对账

## 判据（seam 映射）

| 行为 | 判据 | 证据等级 |
| --- | --- | --- |
| 1 | `python3 scripts/check-vendored-core-drift.py` 退出码 0；末行 `共 32 项：OK 29 / PATCHED 3 / DRIFT 0 / MISSING 0 / EXTRA 0 / PATCH_UNKNOWN 0`；3 个 PATCHED 恰为 P1–P2 所涉文件 | 跑到 |
| 2 | 经适配进程写带 `refTaskId` 的 item 再读回，`refTaskId` 一致且 `schemaVersion` 仍为 1 | 跑到 |
| 3 | 21 个写函数逐个「写 → undo → redo」复原；级联写逆序恢复；第 51 次写后 undo 栈只余 50 条；新写后 redo 返回结构化错误；逆写中途失败保留已完成的逆写 | 跑到 |
| 4 | 契约面外端点（proposals / approve / reject / `clear-workspace` / `seed-fixtures`）一律 404；带 `aiWritePolicy` 的 `PATCH /schedule/workspace` 该字段不被写入；转发 `x-schedule-actor: ai` 不生成 proposals 条目、不返回 409 | 跑到 |
| 5 | 成功写 revision 恰好 +1；校验失败 400 不推进；错误体同时含 `error` 与 `errorDetail{code,detail,retryable,field,details,epoch,revision}` | 真实应用复现（起真实进程打真实 HTTP，24 项检查全 PASS） |
| 6 | 订阅 events 后写一次收到一条 `schedule/changed`，其 revision 等于响应头 revision；`Last-Event-ID` 重连补齐断线期间事件；换 epoch 或超缓冲的 `Last-Event-ID` 收到 `schedule/resync` 且 `requiresResync` 为真 | 真实应用复现 |
| 7 | `PUT /schedule/items/{id}` 带与当前版本不符的 `expectedVersion` 仍写入生效并回 200、revision +1、不返回 409 | 真实应用复现 |
| 8 | 带「落收件箱」参数创建/更新的 item 落盘无 `plainDate`；不落则带 `plainDate` 直写；更新时清除 `plainDate` | 真实应用复现 |
| 9 | 冻结源 `tests/core` 的 sha256 与 `690eed0` 一致（OK 17 / BAD 0）；改动基线测试文件一个字节且未登记补丁即判 DRIFT | 跑到 |

## 坏法清单（变异种子）

1. 复制副本时顺手「整理」（改 import 后缀、去注释、重排导出）——sha256 立刻不等，判据 1 变红
2. 补丁只改实现不登记进 `SOURCE.md` 补丁表——差异被当成漂移
3. 补丁表登记了不存在的补丁路径——漂移检查口径失真
4. undo 引擎只覆盖 item/project，漏 stage / workspace / timer / import——21 写函数覆盖不全，判据 3 变红
5. undo 栈不封顶或新写不清 redo——判据 3 变红
6. 适配进程把 `expectedVersion` 一律剥掉却仍按 200 返回，且不在规格里钉住 LWW 现状——本轮行为合法，但会掩盖 CAS 缺口的真实形状（F8 的症状来源）
7. 契约面外端点被暴露（proposals / approve / reject / `clear-workspace`）——判据 4 变红
8. `X-Schedule-Actor` 被信任、写入改成 proposals 流程——违反 11 §2「workbench 侧不启用 proposals」，判据 4 变红
9. 已提交写使 revision 跳 2，或校验失败也推进 revision——判据 5 变红
10. SSE 不发 `resync`，或缓冲超过 64 条不裁——判据 6 变红
11. 冻结源测试树不纳入副本，漂移检查对测试文件失效——判据 9 变红

## 不验什么

- **CAS / 409 `SCHEDULE_VERSION_CONFLICT`**：本 change 明确钉住现状为 LWW（`expectedVersion` 被忽略），CAS 由后一条 change `schedule-adapter-cas` 进入契约面，并 `MODIFIED` 本规格的对应 Requirement。
- **workbench 侧 proposals 列表 / approve / reject / `X-Schedule-Actor: ai` / AI delete 409 / `aiWritePolicy` 改写**（11 §2/§3 已裁不启用）。
- **生命周期 / 热更新 / 插件容器 / 第三方代码进内核或壳上下文**（11 §1）。
- **冻结源 web 路由的 UI 级守卫**（标题长度上限、项目重名 409、显式 id 撞已存在项目 409）与 state 路由的「首次访问自动建默认工作区」——不在 11 契约面内；core 的 zod 校验仍全覆盖字段类型与约束。

## Attention

- **本 change 的收尾记录留在 change 目录内**（`tasks.md` §7.1–§7.4），归档期未另立独立 UAT 手册；本文件与 `schedule-adapter-process-uat.md` / `-mutation.md` 三份文档的读数均**转录自 `openspec/changes/schedule-adapter-process/tasks.md` §7 的原始记录**，不新增实测、不改判据。
- **独立代理 UAT 的执行者与判决者**在 §7.2 只记到「独立代理跑判，A1–A9 全 PASS，总体结论『可归档』」这一层，逐项原始输出未随实现分支留存；本轮归档不重跑，故 UAT 表按 §7.2 的记载分组转录，证据等级按「读到」计，不标为「跑到」。
- **变异测试有 2 条存活**（M8：SSE 缓冲深度 64 无用例钉住；M13：`PUT items` 剥离 `expectedVersion` 未被钉住），均为低优先级覆盖缺口，已在 `tasks.md` §收尾发现 1/2 记明，本轮归档不改实现、不补用例，遗留登记见 PR 正文。
- **本 change 不新增运行时依赖、不改 mini 内核行为、不触碰密钥与网络暴露面**；`scripts/check-import-boundaries.py` 在 `origin/main@abe7cd55` 上退出码 0，本轮无新增红项。
- **CAS 语义的现状缺陷**：本规格把人类并发编辑钉成 LWW（`expectedVersion` 被忽略仍回 200）。这不是本 change 引入的缺陷，而是本 change 交付时的**契约面现状**；真实端点复验证明该现状在适配层确实成立（带过期 `expectedVersion` 写入照写成功），后续由 `schedule-adapter-cas` change `MODIFIED` 本 Requirement。

## 待裁决

- 无。本 change 的判据（A1–A9）与体积口径均已在 2026-12-31 人审接受偏差（体积实测 +1,077 / −19，非测试 +669 / −19）；Learning Gate 的教训条目未写入 `docs/lessons.md`（该文件在本 change 声明写域之外、收件箱当时已贴线），按「写域外停下回报」记在 `tasks.md` §7.4。
