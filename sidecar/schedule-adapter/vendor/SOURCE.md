# sidecar/schedule-adapter/vendor/core 来源清单

- 源仓库：`schedule-workbench`（本地 `/Users/vincento/work/develop/schedule-workbench`，**只读**）；冻结基线 `trial/agent-rd@690eed0` ＝ 提交 `690eed0b4e1a2b3057721ea54ae663c3815ff590`（09 §8；ADR-0082 §4）。
- 副本范围：只 `packages/core` —— 13 个 TS 文件 / 1,494 行（measured），另带 core 自带的 `package.json` 与 `tsconfig.json`，保持 core 自身可解析（`rootDir: src`、`include: src/**/*.ts`、内部相对 import 带 `.js` 后缀）。
- 迁移纪律：逐字节复制；不改源仓、不切源仓分支、不回写 workbench（09 §8 / ADR-0082 §4）。补丁 P1–P2（core 文件）与 P8（CAS）逐条登记在下表，只做该补丁所需改动，不顺手重构。
- 漂移检查：`python3 scripts/check-vendored-core-drift.py`（以本清单的 sha256 为准，**不依赖源仓本地路径**、不联网；退出码 0 通过 / 1 有漂移 / 2 清单或用法错）。
- 落点依据：ADR-0082 未写死路径；不进 `shell/`（D-2 不给壳加 zod，壳有 import 边界测试），不进 `src/`（内核保持纯 Python，外部模块只经适配层通信），`sidecar/` 与已裁的独立 Node 适配进程形态一致。
- 与 `shell/src/schedule/SOURCE.md` 的关系：那份是 S1–S2c 已迁入壳的纯函数/计算库切片，本清单是 A-1 形态下 core 整包的可改副本，两者写域不重叠；`wall-clock.ts` 两处 sha256 同为 `e9781b30…`，可互为佐证。

## 文件清单（逐字节复制；sha256 为冻结基线 `690eed0` 的值）

| 目标（mini-harness） | 来源（workbench） | sha256 |
| --- | --- | --- |
| `sidecar/schedule-adapter/vendor/core/package.json` | `packages/core/package.json` | `e8d258826bd9b441d4fd6b9060002033e8d6743f5ef0a81250c057e778c80769` |
| `sidecar/schedule-adapter/vendor/core/src/application/schedule-service.ts` | `packages/core/src/application/schedule-service.ts` | `cb6c82f18a43d6e1bab4ac3358d0e1016f1cf151bca49772d3aedeb1c9ae97e5` |
| `sidecar/schedule-adapter/vendor/core/src/application/transfer.ts` | `packages/core/src/application/transfer.ts` | `1ad810749a65bd9e7eea305d28e2b74a932e867e4fb20196fb9d91d1c0b19f62` |
| `sidecar/schedule-adapter/vendor/core/src/domain/audit.ts` | `packages/core/src/domain/audit.ts` | `02551cf5aee6d0ffbcc968d911811cf098e0529980d117c4900159a988bd0815` |
| `sidecar/schedule-adapter/vendor/core/src/domain/item.ts` | `packages/core/src/domain/item.ts` | `cf61f8af41370ddb196ab28ac3a99b351f47058ab8f805de7c9cecd8fdb2334d` |
| `sidecar/schedule-adapter/vendor/core/src/domain/project.ts` | `packages/core/src/domain/project.ts` | `543cabda5a810f7a790e318b06877320641607d7922a2fee0a5c408918767363` |
| `sidecar/schedule-adapter/vendor/core/src/domain/proposal.ts` | `packages/core/src/domain/proposal.ts` | `af342bcb840e0db950d2c2394843a32dbb61bf11422056cd50c89a976d55db55` |
| `sidecar/schedule-adapter/vendor/core/src/domain/stage.ts` | `packages/core/src/domain/stage.ts` | `f7cf6dac2e41792e28ab4511d234742c89bf16f8f303964e5a0ad5eeb86765c7` |
| `sidecar/schedule-adapter/vendor/core/src/domain/workspace.ts` | `packages/core/src/domain/workspace.ts` | `da029be6bba03959847531dbbcb13e7a89081fd87f52557cbf0c4e398eb581f5` |
| `sidecar/schedule-adapter/vendor/core/src/index.ts` | `packages/core/src/index.ts` | `7814f5a17ac46ff13b0b2683a1208cf24f507a9197aac7403df5585f002becdb` |
| `sidecar/schedule-adapter/vendor/core/src/storage/json-files.ts` | `packages/core/src/storage/json-files.ts` | `c3b7fc38418ff50444b40cb491169e123154daff27f9bdc2329254ccf1b08725` |
| `sidecar/schedule-adapter/vendor/core/src/timeline-rank.ts` | `packages/core/src/timeline-rank.ts` | `ad452579c186fa35823e94f6aaf1947c6abe543c9b7dd9d3ff861a9fb7c2053d` |
| `sidecar/schedule-adapter/vendor/core/src/today.ts` | `packages/core/src/today.ts` | `00e90fbc81c245b43e465c1c98654bf74be681fd7f82637cb597516ebf7d5edd` |
| `sidecar/schedule-adapter/vendor/core/src/wall-clock.ts` | `packages/core/src/wall-clock.ts` | `e9781b30bb440e22aaa6eb8f5cff095d245fdc6a0216e27ab3c9fcf6e8691e76` |
| `sidecar/schedule-adapter/vendor/core/tsconfig.json` | `packages/core/tsconfig.json` | `3880dd26d3d29bb499bd3fac8328076b811b1839696b6a6a4d379d570cb61365` |
| `sidecar/schedule-adapter/vendor/tests/core/delete-project.test.ts` | `tests/core/delete-project.test.ts` | `ef104b1b9de008885c7b6b1f11b8474dcef03036420a7b1ac35790722971a242` |
| `sidecar/schedule-adapter/vendor/tests/core/cas-version.test.ts` | （P8 新增用例，无上游基线——见补丁表 P8） | `abfda90cab51845e11264c3820ff7dd9333c2f966d4414d333030db0c7501318` |
| `sidecar/schedule-adapter/vendor/tests/core/item-actual-minutes.test.ts` | `tests/core/item-actual-minutes.test.ts` | `df72632cad97a30814ae7a7decefebd00f4fa83fb9235d4d06b3f3cacecf6c98` |
| `sidecar/schedule-adapter/vendor/tests/core/item-ends-date.test.ts` | `tests/core/item-ends-date.test.ts` | `b33d318bd5f752bec9707725c545eb5aa00082f9959b28650c3d359246b25179` |
| `sidecar/schedule-adapter/vendor/tests/core/item-estimated-minutes.test.ts` | `tests/core/item-estimated-minutes.test.ts` | `c321939ff8bd6ac2cf65970e3124ab712e8749b10cccba4cfa2955b79a022222` |
| `sidecar/schedule-adapter/vendor/tests/core/item-time.test.ts` | `tests/core/item-time.test.ts` | `fd39fcd7052ac6c9cd071da91daf3a2090b6c56027a025a95026929132e2a55b` |
| `sidecar/schedule-adapter/vendor/tests/core/package-smoke.test.ts` | `tests/core/package-smoke.test.ts` | `609e7d5868595905f5ebf81a21e3aef0d6719275dedf04483dae0720e36e72e2` |
| `sidecar/schedule-adapter/vendor/tests/core/put-project.test.ts` | `tests/core/put-project.test.ts` | `d71df1b7f4666c58a57e25f864ea5ebf0b2cd669ab31bc74feaa17e4cf693452` |
| `sidecar/schedule-adapter/vendor/tests/core/stage-wip-limit.test.ts` | `tests/core/stage-wip-limit.test.ts` | `9327e415ff6863812886eb5087bcaf8ac6f15fdce9faeaff3e7083128b4325a1` |
| `sidecar/schedule-adapter/vendor/tests/core/stages.test.ts` | `tests/core/stages.test.ts` | `8ff96d8a63fe7267e8ad6554c9764fbfe24cfb27cad699af96b3b2e57a1404d7` |
| `sidecar/schedule-adapter/vendor/tests/core/team-dimension.test.ts` | `tests/core/team-dimension.test.ts` | `a476422568942594fa3789b760a328129963c478357e1674f9790bdee75a1965` |
| `sidecar/schedule-adapter/vendor/tests/core/timer.test.ts` | `tests/core/timer.test.ts` | `a059540135675feed7779bd6d1a73ca3ed9d7901505ea38acc4a05789aa39703` |
| `sidecar/schedule-adapter/vendor/tests/core/today.test.ts` | `tests/core/today.test.ts` | `194126cc6aba68f6c2f8a6ef249a0ce2d37afeb832eb5da3e8e5609d703e81dd` |
| `sidecar/schedule-adapter/vendor/tests/core/wall-clock.test.ts` | `tests/core/wall-clock.test.ts` | `164028ffd6ef9ecf9b342fce77676e493b50010c88d10a73ad742855bf268260` |
| `sidecar/schedule-adapter/vendor/tests/core/workspace-capacity.test.ts` | `tests/core/workspace-capacity.test.ts` | `0b394571ff1a299c30496215cfe7fed6913357b053c0ce0d0494058fe90c8e3f` |
| `sidecar/schedule-adapter/vendor/tests/core/workspace-stages-schema.test.ts` | `tests/core/workspace-stages-schema.test.ts` | `926ca5ded63e8a998032d05da10a6840e6d9b3d98379814b99a0e9e69f88d086` |
| `sidecar/schedule-adapter/vendor/tests/core/workspace-timer-schema.test.ts` | `tests/core/workspace-timer-schema.test.ts` | `072ebcdf2e6a0b598387a33b4c05ffbe005fa86db45d70d78e8abf8cf468b93d` |
| `sidecar/schedule-adapter/vendor/tests/core/workspace-week-start.test.ts` | `tests/core/workspace-week-start.test.ts` | `8bd1b6b422c2fa9d37042e650f6c976d675b9ad6607be05efa894d076165baf2` |

## 已声明补丁（有意偏差，P1–P2 / P8）

P1–P2、P8 逐条登记（补丁号 + 目标文件 + 说明 + 补丁后 sha256）；漂移检查对已登记文件校验**补丁后 sha256**（与源不同只是必要条件，内容必须等于本表登记值），未登记的差异一律判漂移；补丁行缺 sha256 判清单错（退出码 2）。同一文件有多条补丁时以**最后一条**为准（P8 叠加在 P2 之上，`schedule-service.ts` 的当前值以 P8 行为准）。

| 补丁 | 目标文件 | 说明 | 补丁后 sha256 |
| --- | --- | --- | --- |
| P1 | `sidecar/schedule-adapter/vendor/core/src/domain/item.ts` | `itemBaseSchema` 增加可选 `refTaskId`（`recordIdSchema` 同款正则；A-3 不建索引；`schemaVersion` 保持 1，缺省即未关联） | `bcd599494c8f03c033b253ba1340686d142944142933183370e25789657e9633` |
| P2 | `sidecar/schedule-adapter/vendor/core/src/application/schedule-service.ts` | 新增服务端权威 undo/redo：写入口埋点 + 表驱动 `commitWrite` + `undo`/`redo`；记录落 `<root>/undo/journal.json`，栈深度 50，新写清 redo，逆写按正向逆序，中途失败停中间态不自动回滚；记录器用 `AsyncLocalStorage` + 同 root 串行队列（无模块级可变状态，并发写各留一条记录） | `74bbee1536be7d26285adc05b1c02a09d0ec415ae098b770e8335ba30132e45a` |
| P2 | `sidecar/schedule-adapter/vendor/core/src/index.ts` | 具名导出 `commitWrite` / `undo` / `redo` | `b95ad7139f0d6fb4e13d5f69087a920da7ac0b0e3dd11d1e22c0215ad5f832f8` |
| P8 | `sidecar/schedule-adapter/vendor/core/src/application/schedule-service.ts` | **CAS（compare-and-swap）**：`putItem` / `deleteItem` 接受可选 `expectedVersion`，**比较与写落在同一 per-root 串行队列内**（复用 `serialize`），版本不符抛 `ScheduleError("SCHEDULE_VERSION_CONFLICT", "version conflict for {id}: expected {x}, found {y}")` 并带 `meta={field:"expectedVersion", details:{expectedVersion,actualVersion}}`；冲突时不落盘、不写 audit、不写 undo journal。`ScheduleError` 增可选 `meta` 位（4 参）以承载 field/details。**叠加在 P2 之上**，本行 sha256 为 P2+P8 后的当前值 | `01df81f9abda46d5bb8fa9b7bcf97bafe3eda1c9bea527c8aa1dd6a2375185e8` |
| P8 | `sidecar/schedule-adapter/vendor/tests/core/cas-version.test.ts` | **P8 新增副本用例**（上游无此文件）：并发同 `expectedVersion` 两次写恰好一成一拒、`version` 只 +1、audit 不增；过期版本写与删均被拒；省略 `expectedVersion` 保持 LWW | `abfda90cab51845e11264c3820ff7dd9333c2f966d4414d333030db0c7501318` |

## 未纳入副本（记录）

- `web/app/api/**` 16 个 route（1,023 行）与 `web/app/adapters/http-adapter.ts`：不进副本，由适配进程按 11 契约面实现（ADR-0082 §4）。
- `tests/core`（17 文件 / 92 用例）与 `tests/web`：作为后续副本验收来源，本轮不搬（ADR-0082 §4 同步节奏）。
- 适配进程、Node 依赖安装与 Node 门禁（tsc / vitest）：在 `sidecar/schedule-adapter/` 下另起提交，不进副本目录。

## 复核记录（2026-12-31）

- 复制方式：源仓 `git show 690eed0:<path>` 逐文件导出原始 blob 字节（不经源仓工作树、不切分支、不改源仓）。
- 结果：15 个文件的副本 sha256 与源 blob sha256 全部一致（OK=15 / BAD=0）；13 个 TS 合计 1,494 行，与 ADR-0082 §3 第 6 条的实测口径一致。
- 源仓复核：`git status --porcelain` 为空，HEAD 仍在 `main`（未切分支、未回写）。
- 漂移检查实跑：`python3 scripts/check-vendored-core-drift.py` 退出码 0（15 项 OK / 0 漂移）。
- PR-1（2026-12-31）：P1 落地；漂移检查退出码 0（PATCHED 1 / OK 14）。
- PR-2a / 2b（2026-12-31）：P2 落地（表驱动覆盖 21 个写函数 + import 逆操作复用备份）；漂移检查退出码 0（PATCHED 3 / OK 12）；`tsc --noEmit` 退出码 0；`vitest run` 25/25。
- PR-2 补正（2026-12-31）：undo 记录 ids 精度（stage op 记具体 stage id、import 记受影响 item/project id）；`undo`/`redo` 抛带 `code` 的 `ScheduleError`；`vitest run` 29/29。
- 返工（2026-12-31）：P2 的写记录器改 `AsyncLocalStorage` + 同 root 串行队列（并发写各留一条 undo 记录）；补丁表补「补丁后 sha256」列，漂移检查从「与源不同即放行」改为「内容必须等于登记的补丁后哈希」。
