# shell/src/schedule 来源清单

- 源仓库：`schedule-workbench`（本地 `/Users/vincento/work/develop/schedule-workbench`，提交 `233705f`）
- 迁移纪律：只复制，不改源仓；`core/` 下逐字节复制（依赖 workbench 私有类型/模块时只改 import 或最小适配并在下方记录），测试只改 import 说明符与必要适配，断言值不变。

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
