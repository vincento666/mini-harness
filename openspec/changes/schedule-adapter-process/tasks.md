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

- 自写行数（`git diff --numstat 8c16a88c HEAD` + PR-6，剔除 lockfile 958、openspec 文档、逐字节副本 2,168）：**+1,075**（非测试 +667）。
- 对照上一轮估算基线 1,000–1,400 与「减 50%」目标 500–700：含测试未达标（非测试 667 落在目标区间内）。人审 2026-12-31 裁「接受实测、不删功能、不削覆盖」。
- 未达标主因：独立核对的 5 项补正净增约 88 行（undo 记录 ids 精度、`ScheduleError`、4 条断言）；契约测试覆盖 21 个 op + 8 条行为用例本身 408 行。

## 收尾

- [ ] 7.1 真实端点验收：起适配进程打真实 HTTP 端点跑 A5–A8
- [ ] 7.2 UAT 验收（独立代理跑判）
- [ ] 7.3 变异测试一轮
- [ ] 7.4 Learning Gate
