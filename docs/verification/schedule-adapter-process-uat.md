# schedule-adapter-process UAT 场次与观察表

**状态**：**已由独立代理执行并判决（2026-12-31）**。
**判据来源**：`openspec/changes/schedule-adapter-process/proposal.md` 的可执行验收 A1–A9、`tasks.md` §7.1–§7.2。
**本文件的读数来源**：**转录自 `openspec/changes/schedule-adapter-process/tasks.md` §7.1–§7.2 的原始记录**（归档期补立，2027-01-02）。本轮归档**未重跑**这些场次，故逐项证据等级按「读到」计，不标为「跑到」。

> 归档期补立这份手册的原因：`scripts/check-change.sh` 要求 `docs/verification/<change-id>-uat.md` 存在、含「原始证据」栏与判决；而本 change 的收尾记录当初留在 change 目录的 `tasks.md` §7 内，未另立手册。补立时只做转录，**不新增实测、不改判据、不补 PASS**。

## 人专场次

0 个 —— 纯副本 / 适配进程 / 契约面，无 tty 交互、无屏幕观感。

## 场次

| 场次 | 做法 | 期望观察 |
| --- | --- | --- |
| U1 副本对账 | `python3 scripts/check-vendored-core-drift.py` | 退出码 0；`共 32 项：OK 29 / PATCHED 3 / DRIFT 0 / MISSING 0 / EXTRA 0 / PATCH_UNKNOWN 0`；3 个 PATCHED 恰为 P1 / P2 所涉文件 |
| U2 补丁不新增 core 源文件 | 列 `sidecar/schedule-adapter/vendor/core/` 全部文件 | 仍只有 15 个 core 文件（13 个 `src/**/*.ts` + `package.json` + `tsconfig.json`） |
| U3 refTaskId 往返 | 经适配进程写带 `refTaskId` 的 item 再读回 | `refTaskId` 一致；`schemaVersion` 仍为 1；不带 `refTaskId` 的 item 不受影响 |
| U4 undo/redo 覆盖 21 写函数 | 参数化用例逐 op「写 → undo → redo」 | 每 op 复原到写前 / 写后内容；级联写按逆序恢复；第 51 次写后 undo 栈只余 50 条；新写后 redo 返回结构化错误；逆写中途失败停在中间态不自动回滚 |
| U5 契约面外端点 | 请求 proposals 列表 / approve / reject / `clear-workspace` / `seed-fixtures` | 一律 404，带错误信封 |
| U6 错误信封与 epoch/revision | 已提交写 / 校验失败 400 各一次 | 错误体同时含 `error` 与 `errorDetail{code,detail,retryable,field,details,epoch,revision}`；已提交写 revision 恰好 +1；校验失败不推进 revision |
| U7 SSE 事件面 | 订阅 events → 写两次 → 断开 → 带 `Last-Event-ID` 重连；再用超缓冲的 `Last-Event-ID` 连一次 | 收到 `ready` / `changed`；重连补齐断线期间 revision 更大的事件；超缓冲或换 epoch 收到 `resync` 且 `requiresResync` 为真 |
| U8 LWW 现状 | `PUT /schedule/items/{id}` 带与当前版本不符的 `expectedVersion` | 写入生效并回 200、revision +1、不返回 409（CAS 由后续 change 进入契约面） |
| U9 收件箱落点 | 带「落收件箱」参数写 / 不带且带 `plainDate` 写 / 更新时清除 `plainDate` | 落＝无 `plainDate`；不落＝带 `plainDate` 直写 |
| U10 actor 与 aiWritePolicy | 带 `x-schedule-actor: ai` 写；`PATCH /schedule/workspace` 带 `aiWritePolicy` | 写入直接落盘、不生成 proposals 条目、不返回 409；`aiWritePolicy` 不被写入 |
| U11 冻结源测试基线 | 漂移检查对 `vendor/tests/core` 17 文件逐字节对账 | OK 17 / BAD 0；改动一个字节且未登记补丁即判 DRIFT |
| U12 Node 门禁与契约测试 | `sidecar/schedule-adapter/scripts/gate.sh` | `tsc --noEmit` 退出码 0；vitest 128 passed / 1 failed（失败只许是钉住的那 1 条） |
| U13 真实端点复验 | 起真实进程 `node dist/src/main.js`（随机端口 + 临时数据根）打真实 HTTP | 24 项检查全 PASS（§7.1 的 A5 5 项 / A6 7 项 / A7 6 项 / A8 3 项 + timer start·stop + undo·redo 各 revision +1 + 空栈 undo 409 且 revision 不推进） |

## 观察表（转录自 `tasks.md` §7.1–§7.2 的独立代理记录）

| 场次 | 原始证据（读数 / 观察值） | 判决 |
| --- | --- | --- |
| U1 | 漂移检查退出码 0；末行 `共 32 项：OK 29 / PATCHED 3 / DRIFT 0 / MISSING 0 / EXTRA 0 / PATCH_UNKNOWN 0`；独立代理独立做 sha256 对账 32 项（OK 29，3 个 PATCHED 恰为 P1·P2） | PASS |
| U2 | 副本文件清单核对：15 个 core 文件（13 个 `src/**/*.ts` + `package.json` + `tsconfig.json`），无新增源文件 | PASS |
| U3 | `refTaskId` 随写往返、`schemaVersion` 保持 1、不带该字段的 item 不受影响 | PASS |
| U4 | 21 个 op 逐个「写 → undo → redo」全通过；级联逆序恢复、新写清 redo、栈深 50、中途失败停在中间态三组断言均成立 | PASS |
| U5 | 契约面外端点不暴露（proposals / approve / reject / `clear-workspace` / `seed-fixtures`） | PASS |
| U6 | 独立起进程 62 项 HTTP 检查全过；错误信封双形状与 epoch/revision 语义符合 §7.1 的 A5 / A6 口径 | PASS |
| U7 | SSE `ready` / `changed` / `resync`、`Last-Event-ID` 重放补齐、跳号 `requiresResync` 三项均成立（§7.1 A6 7 项） | PASS |
| U8 | 带过期 `expectedVersion` 仍 200、写入生效、revision +1（§7.1 A7 6 项中的 LWW 项） | PASS（现状：LWW，CAS 不在本轮） |
| U9 | 落收件箱＝省略 / 不落＝带 `plainDate` 直写 / 更新清除 `plainDate`（§7.1 A8 3 项） | PASS |
| U10 | 转发 `x-schedule-actor: ai` 不改语义；`aiWritePolicy` 单独提交 400、与其它字段同提交时被忽略（§7.1 A7 6 项） | PASS |
| U11 | 冻结源 `tests/core` 17 文件 / 2,168 行逐字节纳入，sha256 与 `690eed0` 一致（OK 17 / BAD 0） | PASS |
| U12 | `gate.sh`：`tsc --noEmit` 退出码 0；vitest 128 passed / 1 failed（失败为钉住的 `stage-wip-limit.test.ts`「013.2 the delete / undo restore …」，副本范围外读盘，2026-12-31 人审裁） | PASS |
| U13 | 真实进程 24 项检查全 PASS；对照修前基线（`origin/main@6917a46f`）的差异逐项已核 | PASS |

**总结判决（转录自 `tasks.md` §7.2）**：独立代理执行，A1–A9 **全 PASS**；独立 sha256 对账 32 项（OK 29，3 个 PATCHED 恰为 P1·P2）；契约面外端点不暴露 PASS；独立起进程 62 项 HTTP 检查全过；钉住失败三项核对成立（含临时副本注入实验：出现钉住外失败时门禁 exit 1）；主目录 `change/workbench-migration-s2c` / `ad71eec7` / 13 行未动；源仓 status 0 行。**总体结论「可归档」**，低级项见 `tasks.md` §收尾发现 1–6。

## 局限与未覆盖

- 逐项原始输出（命令全文与响应原文）**未随实现分支留存**，本表按 `tasks.md` §7.1–§7.2 的记载转录；需要逐字原始输出时只能回到实现分支的对应提交重跑。
- 变异测试有 2 条存活（M8：SSE 缓冲深度 64 无用例钉住；M13：`PUT items` 剥离 `expectedVersion` 未被钉住），判为**覆盖缺口**，见 `schedule-adapter-process-mutation.md`。
- 未做真机 UI 场次（本 change 不触屏）。

## Learning Gate

- 可执行：2 条 —— ① 冻结源测试树进副本时先扫越界读盘，执行器落 `scripts/check-vendored-core-drift.py`；② 钉住式门禁补通过数下限，执行器落 `sidecar/schedule-adapter/scripts/gate.sh`。
- 判断：2 条 —— 裁副本范围要连测试树的文件依赖一起裁；自写行数口径要写明（已写进 `tasks.md` 的体积实测节）。
- 一次性：2 条 —— `uv` / `node` / `openspec` 不在默认 PATH；源仓 HEAD `04b6e1e` 与基线 `690eed0` 非同一提交但相关路径零差异。
- **未写入 `docs/lessons.md`**：该文件是 tracked 且在本 change 声明写域之外（当时收件箱 13/15 已贴线），按「写域外停下回报」记在 `tasks.md` §7.4，待人裁；本轮归档不补写。
