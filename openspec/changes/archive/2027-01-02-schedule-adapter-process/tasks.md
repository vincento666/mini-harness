# schedule-adapter-process：tasks

> 判据编号对齐 `proposal.md` 的可执行验收 A1–A9。分支 `change/schedule-vendored-core`（**未 push、未开 PR、未合入**）。每个 PR 一个本地提交；体积上限 ≤400 行 / ≤20 文件（PR-6 豁免）。
> 写域＝`sidecar/schedule-adapter/**`、`scripts/check-vendored-core-drift.py`、`openspec/changes/schedule-adapter-process/**`、`.gitignore`；不触碰 `src/`、`shell/`、`schedule-workbench`、`scripts/gates.sh`。

## PR-1 · P1 refTaskId + 补丁登记 + 本 change

- [x] 1.1 `itemBaseSchema` 增加可选 `refTaskId`（同款正则、不建索引、`schemaVersion` 保持 1）
- [x] 1.2 `SOURCE.md` 已声明补丁表登记 P1，并把「本轮不打补丁」的旧表述改为现行口径
- [x] 1.3 漂移检查实跑：PATCHED 1 / OK 14 / 退出码 0（判据 A1）
- [x] 1.4 本 change 建好并过 `openspec validate schedule-adapter-process --strict`（判据 A9）

## PR-2a · P2 undo 引擎 + item/project 写点

- [x] 2a.1 `schedule-service.ts`：统一记录形状 + 写入口埋点 + 表驱动 `commitWrite`（item/project 4 个 op）+ `undo`/`redo` + 落盘 `<root>/undo/journal.json`（栈深度 50）
- [x] 2a.2 `index.ts` 具名导出 `commitWrite` / `undo` / `redo`
- [x] 2a.3 `SOURCE.md` 登记 P2（`schedule-service.ts`、`index.ts`）
- [x] 2a.4 参数化契约测试：item/project 的 写 → undo → redo（判据 A4）

## PR-2b · P2 stage/workspace/timer/import 写点

- [x] 2b.1 表驱动补齐其余 17 个 op（含 import 逆操作复用 `transfer.ts` 备份）
- [x] 2b.2 参数化契约测试覆盖全部 21 个 op + 级联逆序 + 栈深度 + 新写清 redo + 中途失败不自动回滚（判据 A4）
- [x] 2b.3 独立核对补正（2026-12-31）：undo 记录 ids 精度（stage op 记具体 stage id、import 记受影响 item/project id）+ refTaskId 往返用例 + 逆序恢复断言 + 结构化错误 `code` 形状 + 空栈 undo/redo 不落记录

## PR-3 · 适配进程骨架 + 只读面 + 依赖与门禁

- [x] 3.1 `sidecar/schedule-adapter/package.json` + `pnpm-lock.yaml`（pnpm 10.28.2）+ `tsconfig.json`（PR-3a；lockfile 958 行体积豁免，用户 2026-12-31 09:46 裁）；`vitest.config.ts` 与 `.gitignore` 随 PR-6
- [x] 3.2 `src/adapter.ts`：`node:http` 单文件路由表、错误信封、epoch/revision 头、actor 边界
- [x] 3.3 只读面：`GET state` / `GET items/{id}` / `GET export`（判据 A5）
- [x] 3.4 `scripts/gate.sh`：`tsc --noEmit` + `vitest run` + 漂移检查（判据 A1–A3；PR-6 落地，vitest 步骤钉住 1 条已知失败，见 6.3）

## PR-4a · items 写面

- [x] 4a.1 `POST / PUT / DELETE items`；PUT 沿用 core 合并语义（缺省保留、显式 null 清除）；LWW 忽略 `expectedVersion`（判据 A7）
- [x] 4a.2 A-8 收件箱落点参数映射（判据 A8）；actor 边界用例（判据 A7）

## PR-4b · projects / stages / workspace / timer / import 写面

- [x] 4b.1 projects CRUD、stages CRUD（rename / recolor / move / wipLimit / delete）、`PATCH workspace`（不开放 `aiWritePolicy`）、timer 四动作、import
- [x] 4b.2 契约面外端点 404 用例（判据 A7）

## PR-5 · SSE + undo/redo 端点

- [x] 5.1 `GET /schedule/events`：`ready` / `changed` / `resync`、`Last-Event-ID` 重放、缓冲 64、跳号 `requiresResync`（判据 A6）
- [x] 5.2 `POST /schedule/undo` · `POST /schedule/redo`：发事件且 revision 各自 +1

## PR-6 · tests/core 逐字节基线（体积豁免）

- [x] 6.1 17 文件 / 2,168 行逐字节纳入，sha256 与 `690eed0` 一致（OK 17 / BAD 0）
- [x] 6.2 纳入 `SOURCE.md` 清单与漂移检查对账口径（判据 A1）：`共 32 项：OK 29 / PATCHED 3 / DRIFT 0 / MISSING 0 / EXTRA 0 / PATCH_UNKNOWN 0`
- [x] 6.3 门禁 `vitest run`：128 passed / 1 failed（判据 A3，2026-12-31 人审裁）——92 条基线用例 91 通过，钉住 1 条 `stage-wip-limit.test.ts` 的「013.2 the delete / undo restore …」：它读冻结源 `web/app/prototype/workspace.tsx`，按 ADR-0082 §4 不在副本范围；`gate.sh` 只放行这一条，其余失败一律红。本轮契约测试 37 条全通过

## 体积实测（2026-12-31 人审接受偏差）

- 口径：只计新增行；剔除 lockfile 958、openspec 文档、逐字节副本（`vendor/core` 整包与 `vendor/tests/core` 2,168 行）；vendor 补丁按 `schedule-service.ts` +187 / `item.ts` +1 / `index.ts` +1 计。
- 实测（`git diff --numstat 8c16a88c HEAD`，含 PR-6 与 `a26240e7`）：**+1,077 / −19**（14 文件）；其中非测试 **+669 / −19**（12 文件）。按「增+删」计为 1,096（非测试 688）。
- 对照上一轮估算基线 1,000–1,400 与「减 50%」目标 500–700：含测试未达标（非测试 669 落在目标区间内）。人审 2026-12-31 裁「接受实测、不删功能、不削覆盖」。
- 未达标主因：独立核对的 5 项补正净增约 88 行（undo 记录 ids 精度、`ScheduleError`、4 条断言）；契约测试覆盖 21 个 op + 8 条行为用例本身 408 行。

## 收尾

- [x] 7.1 真实端点验收：起真实进程 `node dist/src/main.js`（随机端口 + 临时数据根）打真实 HTTP，24 项检查全 PASS——A5 5 项（state / `items/{id}` 200 与 404 `SCHEDULE_ITEM_NOT_FOUND` + 双形状信封 / export / epoch·revision 头）、A6 7 项（已提交写 revision 恰好 +1 ×2、校验失败 400 不推进、SSE `ready`·`changed`、`Last-Event-ID` 重放补齐 2 条、换 epoch `requiresResync`）、A7 6 项（LWW 忽略 `expectedVersion` 仍 200、proposals·approve·reject 404、转发 `x-schedule-actor: ai` 不改语义、`aiWritePolicy` 单独提交 400、与其它字段同提交时被忽略）、A8 3 项（落收件箱省略 / 不落直写 / 更新清除 `plainDate`）、timer start·stop、undo·redo 各 revision +1、空栈 undo 409 且 revision 不推进
- [x] 7.2 UAT 验收（独立代理跑判，2026-12-31）：A1–A9 全 PASS；独立 sha256 对账 32 项（OK 29，3 个 PATCHED 恰为 P1·P2）；契约面外端点不暴露 PASS；独立起进程 62 项 HTTP 检查全过；钉住失败三项核对成立（含临时副本注入实验：出现钉住外失败时门禁 exit 1）；主目录 `change/workbench-migration-s2c` / `ad71eec7` / 13 行未动；源仓 status 0 行。总体结论「可归档」，低级项见下
- [x] 7.3 变异测试一轮：13 个单点变异，**11 杀 / 2 活 / 0 跳过**（每个变异后按 sha256 校验还原）。存活：M8（SSE 缓冲深度 64 无用例钉住）、M13（`expectedVersion` 透传给 core 属当前等价变异，`itemBaseSchema` 非 `.strict()`）。过程中发现并修掉门禁缺陷：`tsc` 产物 `dist/*.test.js` 被 vitest 默认 include 命中，构建后门禁跑 258 条并误红 → `a26240e7` 加 `test.exclude`
- [x] 7.4 Learning Gate：可执行 2 条（① 冻结源测试树进副本时先扫越界读盘，执行器落 `check-vendored-core-drift.py`；② 钉住式门禁补通过数下限，执行器落 `gate.sh`）、判断 2 条（裁副本范围要连测试树的文件依赖一起裁；自写行数口径要写明——本轮已写进上节）、一次性 2 条（`uv`/`node`/`openspec` 不在默认 PATH；源仓 HEAD `04b6e1e` 与基线 `690eed0` 非同一提交但相关路径零差异）。**未写入 `docs/lessons.md`**：该文件是 tracked 且在本 change 声明写域之外（收件箱 13/15），按「写域外停下回报」记在此处，待人裁

## 收尾发现（2026-12-31，均非阻塞，未自行修）

1. 低 · 测试缺口 M8：SSE 缓冲深度 64 无用例钉住（`src/adapter.ts:51`）。
2. 低 · 测试缺口 M13：`PUT items` 剥离 `expectedVersion` 未被钉住（`src/adapter.ts:177`）；当前靠 core 非 `.strict()` 静默丢弃保证 LWW。
3. 低 · 门禁不校验通过数：`scripts/gate.sh` 只判「有无钉住外失败」，用例被删或全跳过仍 exit 0（建议加通过数下限断言）。
4. 低 · 语义边界：仅带 `aiWritePolicy` 的 `PATCH /schedule/workspace` 回 400（视为无有效 op）；契约只写「该字段不被写入」，未定 400/200。
5. 低 · 写域外路径遗留：`docs/verification/schedule-vendored-core-uat.md` 与 `openspec/changes/schedule-vendored-core/**` 来自起点提交 `8c16a88c`（上一轮 vendored core），本轮提交未触碰。
6. 信息 · 体积数字更正：PR-6 记录时写的 +1,075 是 `a26240e7` 之前的数；含该修复后为 +1,077（非测试 +669），已在上节更正。
