# 验证契约

**日期**：2026-12-31。本 change 的人审页；**不写实现代码**。

**实现状态（2026-12-31）**：整包落地已完成于分支 `change/schedule-vendored-core`（自 `origin/main@17a81158` 切出；**未 push、未开 PR、未合入**）。A1–A6 判据均已实跑；收尾四项见 `tasks.md` §4。

## 目标

把 schedule-workbench 冻结基线 `trial/agent-rd@690eed0` 的 `packages/core` 原样落成 mini 侧可改副本，并让「副本是否漂移」在任何机器上都能用一份清单复核；不写适配进程、不打补丁。

## 可观察行为

1. 副本目录里有 15 个文件（13 个 TS / 1,494 行 + `package.json` + `tsconfig.json`），与冻结基线逐字节一致
2. 漂移检查以 `SOURCE.md` 清单为唯一真源，判得出 OK / PATCHED / DRIFT / MISSING / EXTRA / PATCH_UNKNOWN
3. 副本不进入内核与壳、不引入 Node 依赖、不接任何运行路径；源仓保持只读

## 判据（seam 映射）

| 行为 | 判据 | 证据等级 |
| --- | --- | --- |
| 1 | 不新增 seam（副本不进 mini 七个 seam）：`python3 scripts/check-vendored-core-drift.py` 退出码 0、15 项 OK；13 个 TS 合计 1,494 行 | 跑到 |
| 2 | 负向自测：改 1 字节 → DRIFT(1)；登记补丁 → PATCHED(0)；删文件 → MISSING(1)；清单外新增 → EXTRA(1)；清单无条目 → 退出码 2 | 跑到 |
| 3 | `src/mini_harness/**` 与 `shell/src/**` 无 `sidecar/` 引用；本 PR 无 `node_modules/`、锁文件、依赖安装脚本；源仓 `git status --porcelain` 为空且 HEAD 未变 | 读到 + 跑到 |

## 坏法清单（变异种子）

1. 复制时顺手「整理」副本（改 import 后缀、去注释、重排导出）——sha256 立刻不等，判据 A1 会红
2. 漂移检查改成读源仓本地路径或联网取 `690eed0`——换机器即失效，判据 A1/A2 不成立
3. 把补丁 P1–P7 提前打进副本但不在补丁表登记——差异被当成漂移（或反过来：登记了不存在的补丁路径）
4. 把副本放进 `src/` 或 `shell/`，或顺手装 Node 依赖、接线运行路径——越出本轮范围
5. 把 `web/app/api/**` 路由或 `http-adapter.ts` 一起拷进来——副本范围超出 `packages/core`

## 不验什么

- 适配进程、11 契约面、补丁 P1–P7 的行为（另起 PR）
- Node 门禁（`tsc --noEmit` / `vitest run`）与冻结源 `tests/core` 92 用例移植（ADR-0082 §5；本轮不建 Node 门禁）
- 壳收件箱收窄、undo 改服务端、审批内容对齐（A-7）——归后续 change

## 待裁决

- 无。体积豁免依据与范围已裁（2026-12-30，09 §7 条件 5 / ADR-0082 §3 第 6 条，仅限本 PR）。
