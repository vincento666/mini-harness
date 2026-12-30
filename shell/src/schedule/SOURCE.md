# shell/src/schedule 来源清单

- 源仓库：`schedule-workbench`（本地 `/Users/vincento/work/develop/schedule-workbench`，提交 `233705f`）
- 迁移纪律：只复制，不改源仓；`core/` 下逐字节复制（依赖 workbench 私有类型/模块时只改 import 或最小适配并在下方记录），测试只改 import 说明符与必要适配，断言值不变。
- 基线核验（2026-12-30 实测）：`233705f` 与远端 `main@9d51e01`、冻结基线 `trial/agent-rd@690eed0` 属同一条线性历史（`233705f → 9d51e01 → 690eed0`，`690eed0` 是 main head 的后代）；三者产品源码路径（`packages/`、`web/app/`、`src/`、`tests/{core,web,cli,skill}`）两两 diff 为空，本清单全部源文件与已复制测试的 blob sha256 三处一致，因此**不需要重新复制**，基线提交沿用 `233705f`。源仓本地另有 docs-only 提交 `04b6e1e`（`docs/audits/`），产品源码未变。

| 目标（sunday 仓库） | 来源（workbench） | sha256 |
| --- | --- | --- |
| `shell/src/schedule/core/wall-clock.ts` | `packages/core/src/wall-clock.ts` | `e9781b30bb440e22aaa6eb8f5cff095d245fdc6a0216e27ab3c9fcf6e8691e76` |
| `shell/src/schedule/core/time-track.ts` | `web/app/lib/time-track.ts` | `6b00021f9c73a650a343b644551dae21eeb91cd4177932f0fba87a1b278fdfe6` |
| `shell/src/schedule/core/format-minutes.ts` | `web/app/lib/format-minutes.ts` | `d5c300fded1287941313278f99fac8b3ecdff7e642a5eccda1fa9e461602870f` |
| `shell/src/schedule/core/month-grid.ts` | `web/app/lib/month-grid.ts` | `ec13a4372eb6ce5df9597885e05876d2f8adc2878bd4fd280eadf7f881b565d3` |

测试（只改 import 路径）：

- `shell/tests/schedule/core/wall-clock.test.ts` ← `tests/core/wall-clock.test.ts`（4 用例）
- `shell/tests/schedule/core/time-track.test.ts` ← `tests/web/time-track.test.ts`（4 用例）
- `shell/tests/schedule/core/format-minutes.test.ts` ← `tests/web/format-minutes.test.ts`（4 用例）
- `shell/tests/schedule/core/month-grid.test.ts` ← `tests/web/month-grid.test.ts`（5 用例）

边界守卫：`shell/tests/schedule/boundary.test.ts` —— `shell/src/schedule/**` 不得 import `shell/src/core/**`（会话内核）、`shell/src/stores/app`、Node 内置模块、`@schedule-workbench`、`mini_harness`。

## 第二片（S2a）：week-start

| 目标（sunday 仓库） | 来源（workbench） | sha256 |
| --- | --- | --- |
| `shell/src/schedule/core/week-start.ts` | `web/app/lib/week-start.ts` | `27444ee6dbc55fd4e7eb5e5d9cbec01176c3a249b34952a2af6689928b428272` |

- `shell/tests/schedule/core/week-start.test.ts` ← `tests/web/week-start.test.ts`（9 用例）。适配：import 改到 `schedule/core`；`diffIsoDays` 因 `timeline-layout.ts` 尚未迁移改用本地独立 UTC 日期差实现；`workspaceSchema.shape.weekStart.options` 改钉 `WEEK_STARTS` 运行时列表；断言值不变。

## 第二片（S2b）：month-slots 与 capacity

| 目标（sunday 仓库） | 来源（workbench） | sha256 |
| --- | --- | --- |
| `shell/src/schedule/core/month-slots.ts` | `web/app/lib/month-slots.ts` | `71e01416a117a86cf6f9e3e07f967e26d252c5631bcd748223628749952cf251` |
| `shell/src/schedule/core/capacity.ts` | `web/app/lib/capacity.ts` | `9416b5fe6e6514b2e8a834375fdc99c3c5b0c93bd11326c298395503180a40a7` |

- `shell/src/schedule/core/types.ts`：`FixtureNode` 最小类型切片，来自 `web/app/fixtures.ts`（去掉未被这两个模块使用的字段后其余逐项一致）。
- `shell/tests/schedule/core/month-slots.test.ts` ← `tests/web/month-slots.test.ts`（6 用例）：只改 import 路径与类型导入。
- `shell/tests/schedule/core/capacity.test.ts` ← `tests/web/capacity.test.ts`（6 用例，原 7 个）：只改 import 路径与类型导入；原 `web fallback matches the core service-layer default` 因 `@schedule-workbench/core` 未迁移而暂缺，保留注释说明。

## 第二片（S2c）：timer-math、ActiveTimer 与 strings.timer

| 目标（sunday 仓库） | 来源（workbench） | sha256 |
| --- | --- | --- |
| `shell/src/schedule/core/timer-math.ts` | `web/app/lib/timer-math.ts` | `50cb03dd15597f56c472685323145c0e744e47b217d7b9b6bdc194c179fa47a4` |
| `shell/src/schedule/core/strings.ts`（仅 `timer` 块） | `web/app/lib/strings.ts`（`timer` 块，源文件整体 sha256 如下） | `b1eb846b1e00af6e9c34a2403f45fbbf28ed1a654e8fab85280c141c1ac220f0` |

- `shell/src/schedule/core/strings.ts`：**只迁 `timer` 一块**（源 207–228 行逐字节一致），其余文案未迁移；`timer-math.ts` 以 `typeof strings["timer"]` 注入文案，因此该模块仍无运行时相对 import。
- `shell/src/schedule/core/types.ts`：新增 `TimerMode` / `ActiveTimer` 最小类型切片，来自 `packages/core/src/domain/workspace.ts` 的 `timerModeSchema` / `activeTimerSchema`（`z.infer` 展开，不引入 zod）。
- `timer-math.ts` 适配：只改两条类型 import——`@schedule-workbench/core` 的 `ActiveTimer` 与 `../fixtures.js` 的 `FixtureNode` 合并为 `./types.js`；`./strings.js` 原样保留。
- `shell/tests/schedule/core/timer-remaining.test.ts` ← `tests/web/timer-remaining.test.ts`（9 用例）：只改 import 路径与类型导入，断言值不变。
- `shell/tests/schedule/core/progress-display.test.ts` ← `tests/web/progress-display.test.ts`（13 用例）：只改 import 路径与类型导入，断言值不变。

未迁移 / 待办记录：

- `tests/web/time-to-minutes.test.ts`（钉住三份 `timeToMinutes` 副本一致）未迁移；`timer-math.ts` 与已迁的 `capacity.ts` 各带一份 `timeToMinutes`，与 `week-agenda-layout.ts` 那份的一致性目前无测试钉。
- 宿主 `shell/src/runtime/schedule.ts` 已有宽松 `ActiveTimer`（除 `itemId` 外皆可选），与本片严格类型同名不同模块，本片不统一；`shell/src/components/schedule/Inspector.tsx` 的计时文案仍是内联中文，未改接 `strings.timer`。
