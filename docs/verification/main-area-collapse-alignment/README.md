# 主会话区折叠行统一对齐 — 验证与证据

分支：`change/collapse-evidence`（栈在 `change/collapse-e2e` → `change/collapse-core` 上） · base：`integration/nightly-2026-12-18`
范围：只改 `shell/` 与 `docs/prototype/`，`src/mini_harness` 零改动。

## 2026-12-18 补充口径（人裁）

- **恢复轮标题「已完成，用时 …」**：推翻 `interaction-summary-collapse` 里移除用时的条款；壳里重新显示，格式 `已完成，用时 5 分 17 秒`，时长取 `turn/start.ts → turn/end.ts`，`formatDuration` 输出秒 / 分秒 / 时分。
- **统计只在展开后**：折叠态只有标题；步数、工具调用数、文件数、回合 token/s 都在展开体里，且同一行不换行。
- **删系统图标**：轮标题前不再渲染图标；原型里「已完成」前与「mini-harness · 14:32」前的手形图标删除；助手消息头改为纯文本、无框无底色。
- **自然左对齐**：轮标题、助手消息头、展开统计都从画布左缘起排，不再留 24/34px 图标缩进。
- **「已停止」**：`ABORTED` 收口渲染为与「已完成」同构的静态标题行（含底部发丝分割线），无按钮、无 hover、无箭头、无展开体。
- **字体/间距**沿用已确认的 dsh token：标题 13/20、weight 500、`label-secondary`；meta 11/16、`label-caption`；hover 升 `label-primary`；箭头 12px / 1.7 / `label-tertiary`。

## 块与修法

| 块 | 折叠态 | 展开态 |
|---|---|---|
| 轮标题 | `已完成，用时 …` + 箭头；标题前无图标；底部发丝线 | 统计同一行；过程行按原顺序出现 |
| 已停止 | `已停止`；无按钮/箭头/hover/展开 | 无展开体 |
| 思考行 | `已深度思考` + 箭头；正文与计时不在 DOM | 正文 + `14:37 · 6s` 计时 |
| 工具行 | 标题 + 箭头；`+N −N` 不在 DOM | 参数、结果、diff；长串 `anywhere` |
| 事件回显 | `#seq + 类型` + 箭头；payload 不在 DOM | payload JSON |
| 压缩行 | `已压缩` + 箭头；条数/token 不在 DOM | 条数、token、摘要 |

## 几何判据（实测）

`shell/e2e/collapse-rows.spec.ts` 用 `getBoundingClientRect` + `getComputedStyle` 钉住：

- 箭头盒 `12 × 12`，`stroke-width = 1.7`，颜色 `rgb(173, 178, 184)`（`label-tertiary`）。
- 折叠态旋转 `0°`（指向右），展开态 `90°`（指向下）。
- 箭头左缘 − 标题右缘 = `6px`（固定间距）；箭头右缘到画布/行尾 `650px`（不随内容漂到行尾）。
- 轮统计 `flex-wrap: nowrap`、`white-space: nowrap`，所有子项同一 `y`（`lines = 1`），`scrollWidth == clientWidth`。
- 展开体 `overflow-wrap: anywhere`、`scrollWidth <= clientWidth`；长 URL / 无空格长词不横向溢出。
- hover：标题与箭头同时升到 `rgb(249, 250, 251)`（`label-primary`），`background = rgba(0, 0, 0, 0)`，`text-decoration-line = none`。
- 原型：`titleLeft == headLeft == assistantHeadLeft`（453），`markCount = 0`、`assistantIconCount = 0`；已停止 `buttons = 0`、`chevrons = 0`。

原始值：`geometry.json`、`geometry-analysis.json`、`geometry-prototype.json`。

## 三态截图

壳（完成块，标题已恢复）：

- [折叠](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/01-analysis-collapsed.png)
- [展开轮标题](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/01-analysis-expanded-turn.png)
- [hover](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/01-analysis-hover.png)
- [展开思考行](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/01-analysis-expanded-row.png)
- [完成块折叠](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/02-done-collapsed.png)
- [完成块展开（统计单行）](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/02-done-expanded.png)
- [完成块 hover 思考行](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/02-done-hover.png)
- [完成块 hover 标题](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/02-done-title-hover.png)

原型（「已完成，用时 5 分 17 秒」，无图标、纯文本消息头）：

- [折叠](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/03-proto-done-collapsed.png)
- [展开](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/03-proto-done-expanded.png)
- [hover](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/03-proto-done-hover.png)
- [已停止](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/04-proto-stopped.png)

## 复跑

```bash
cd shell
UV_FROZEN=1 npx tsc --noEmit
UV_FROZEN=1 npx vitest run
UV_FROZEN=1 E2E_EVIDENCE=1 npx playwright test e2e/collapse-rows.spec.ts
UV_FROZEN=1 npx playwright test          # 全量
```

`E2E_EVIDENCE=1` 才会重写本目录的截图与 JSON；CI 默认不写盘。
