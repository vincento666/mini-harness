# schedule-vendored-core：tasks

> **状态（2026-12-31）**：整包落地已完成（分支 `change/schedule-vendored-core`，自 `origin/main@17a81158` 切出；**未 push、未开 PR、未合入**）。本 change 不写实现代码，任务是复制与对账切片；不新增测试 seam（副本不进 mini 的七个 seam）。
> 判据编号对齐 `proposal.md` 的可执行验收 A1–A6。

## 0. 开工前置

- [x] 0.1 人审已裁 A-1 形态（2026-12-30）与本 PR 体积豁免（09 §7 条件 5 / ADR-0082 §3 第 6 条，仅限本 PR）
- [x] 0.2 分支基线：自 `origin/main@17a81158` 切 `change/schedule-vendored-core`；写域＝`sidecar/schedule-adapter/vendor/**`、`scripts/check-vendored-core-drift.py`、`openspec/changes/schedule-vendored-core/**`、`docs/verification/schedule-vendored-core-uat.md`；不触碰 `src/`、`shell/`、`schedule-workbench`
- [x] 0.3 落点确认：ADR-0082 未写死路径；`origin/main` 无既有 `sidecar/` 或 `vendor/`，`.gitignore` 不忽略该路径

## 1. 整包复制（判据 A1 / A5）

- [x] 1.1 用源仓 `git show 690eed0:<path>` 逐文件导出原始 blob 字节到 `sidecar/schedule-adapter/vendor/core/`（13 个 TS + `package.json` + `tsconfig.json`）；源仓不切分支、不改工作树
- [x] 1.2 逐文件对账：副本 sha256 与源 blob sha256 全部一致（OK=15 / BAD=0）；13 个 TS 合计 1,494 行（与 ADR-0082 §3 第 6 条实测口径一致）
- [x] 1.3 源仓复核：`git status --porcelain` 为空、HEAD 未变（仍 `main`）

## 2. 来源清单与漂移检查（判据 A1–A4）

- [x] 2.1 写 `sidecar/schedule-adapter/vendor/SOURCE.md`（源仓库、ref、每文件源路径与 sha256、已声明补丁表、未纳入范围、复核记录）
- [x] 2.2 写 `scripts/check-vendored-core-drift.py`（以清单为唯一真源、不依赖源仓本地路径；判 OK / PATCHED / DRIFT / MISSING / EXTRA / PATCH_UNKNOWN；退出码 0 / 1 / 2）
- [x] 2.3 实跑通过：仓库根退出码 0（15 项 OK / 0 漂移）
- [x] 2.4 负向自测（`--root` 指向 `.tmp/` 下的临时副本，跑完已清理）：改 1 字节 → DRIFT（退出码 1）；补丁表登记 → PATCHED（退出码 0）；删文件 → MISSING（1）；清单外新增 → EXTRA（1）；清单无条目 → 退出码 2

## 3. 规格与校验（判据 A6）

- [x] 3.1 写 `openspec/changes/schedule-vendored-core/`（`.openspec.yaml` / `proposal.md` / `tasks.md` / `specs/schedule-vendored-core/spec.md` / `verification-contract.md`）与 UAT 骨架 `docs/verification/schedule-vendored-core-uat.md`
- [x] 3.2 `openspec validate schedule-vendored-core --strict` 通过

## 4. 收尾

- [ ] 4.1 真实端点验收 —— 不适用：本轮不接线任何运行路径（副本不进程、不进工具面），没有可打真实端点的行为
- [ ] 4.2 UAT 验收 —— 场次骨架已立（`docs/verification/schedule-vendored-core-uat.md`），待独立代理跑与判决；本轮不代跑
- [ ] 4.3 变异测试一轮 —— 以 2.4 的四种坏法自测替代（改字节 / 删文件 / 清单外新增 / 清单损坏各判一次）；归档前如需正式变异记录再补
- [ ] 4.4 Learning Gate —— 归档前补
