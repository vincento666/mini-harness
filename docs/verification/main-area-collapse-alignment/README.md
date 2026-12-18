# 主会话区折叠行统一对齐 — 验证与证据

分支：`change/collapse-evidence`（栈在 `change/collapse-e2e` → `change/collapse-core` 上） · base：`integration/nightly-2026-12-18`
提交：`290a828`（核心）/ `640daaa`（E2E）/ evidence 提交（本文与截图）
范围：只改 `shell/` 与 `docs/prototype/`，`src/mini_harness` 零改动。

## 口径与落点

| 块 | 折叠态原问题 | 本次修法 |
|---|---|---|
| 轮标题（`TurnGroup`） | 运行中会渲染 `turn-preview` 正文；没有预览行的轮被自动摊开；统计 `flex-wrap: wrap` 可堆叠；箭头 16px 槽、`label-caption`、只有文字可点 | 删除 preview 与自动摊开；折叠只留「图标 + 标题 + 箭头」；统计只在展开后出现，`nowrap` 单行；箭头 12px、`1.7` 描边、`label-tertiary`，并进标题按钮 |
| 过程行（`ProcessRow`） | 箭头挂在 actions 之后漂到行尾；`summaryLayer` 可换行，meta 计数折叠态可见 | 箭头紧跟标题（固定 6px）；meta 只在展开后同一行出现；不再换行；hover/focus 只升文字与箭头颜色 |
| 已深度思考（`ReasoningRow`） | 折叠态渲染首行摘要与计时 | 折叠态只有「正在思考 / 已深度思考 + 箭头」；正文与计时都只在展开后进 DOM |
| 工具调用行（`ToolRow`） | 折叠态显示 `+N −N`；结果只 `pre-wrap` | 计数随展开出现；参数/结果/diff 加 `overflow-wrap:anywhere`，长串不横向溢出 |
| 事件回显（`EventTimeline`） | 折叠态渲染 payload 摘要；箭头在行尾且颜色不同 | 折叠只留 `#seq + 类型 + 箭头`；payload 只在展开后进 DOM；箭头与过程行同款 |
| 压缩行（`CompactionRow`） | 折叠态显示「N 条 · token」；文本箭头 `▸/▾` | 折叠只有「已压缩 + 箭头」；条数/token 只在展开后出现；摘要可断长词 |
| 消息内工具结果 | 结果在工具行展开体里，跟随工具行 disclosure | 同上；折叠态结果不进 DOM |

共用的箭头在 `shell/src/components/Chevron.tsx`：折叠指向右（`›`），展开顺时针 90° 指向下（`⌄`），不会出现左向或向上箭头；大小/线宽/颜色与「已深度思考」右侧箭头完全一致。

### 关于「已完成，用时 …」块

`integration/nightly-2026-12-18` 上，交互级总标题已被 `interaction-summary-collapse` 移除，主规格明确要求轮标题 **MUST NOT** 含用时/次数（`openspec/specs/web-shell/spec.md` 的「过程状态行与轮完成折叠」）。因此当前壳里没有「已完成，用时 …」这个块；同类完成态由轮标题承担（截图中的「已读取文件」）。

为了按用户给的口径交付「已完成，用时 …」的三态证据，原型 `docs/prototype/scenes/07-chat-message-flow.html` 的完成轮标题已改成 `已完成，用时 5 分 17 秒`，并与壳共用同一套箭头/间距/折行规则；三态截图见 `03-proto-done-*.png`。若要让壳重新显示这个标题，需要单独裁决（会推翻现有规格），本 PR 不擅自恢复。

## 几何判据（实测）

`shell/e2e/collapse-rows.spec.ts` 用 `getBoundingClientRect` + `getComputedStyle` 钉住：

- 箭头盒 `12 × 12`，`stroke-width = 1.7`，颜色 `rgb(173, 178, 184)`（`label-tertiary`）。
- 折叠态旋转 `0°`（指向右），展开态 `90°`（指向下）。
- 箭头左缘 − 标题右缘 = `6px`（固定间距）；箭头右缘到行尾 `667px`（不随内容漂到行尾）。
- 轮统计 `flex-wrap: nowrap`、`white-space: nowrap`，所有子项同一 `y`（`lines = 1`），`scrollWidth == clientWidth`。
- 展开体 `overflow-wrap: anywhere`、`scrollWidth <= clientWidth`；长 URL / 无空格长词不横向溢出。
- hover：标题与箭头同时升到 `rgb(249, 250, 251)`（`label-primary`），`background = rgba(0, 0, 0, 0)`，`text-decoration-line = none`。

原始值：`geometry.json`、`geometry-analysis.json`、`geometry-prototype.json`。

## 三态截图

壳（分析块）：

- [折叠](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/01-analysis-collapsed.png)
- [展开轮标题](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/01-analysis-expanded-turn.png)
- [hover](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/01-analysis-hover.png)
- [展开思考行](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/01-analysis-expanded-row.png)

壳（完成块）：

- [折叠](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/02-done-collapsed.png)
- [展开（统计单行）](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/02-done-expanded.png)
- [hover 思考行](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/02-done-hover.png)
- [hover 轮标题](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/02-done-title-hover.png)

原型（「已完成，用时 …」）：

- [折叠](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/03-proto-done-collapsed.png)
- [展开](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/03-proto-done-expanded.png)
- [hover](computer:///workspace/mini-harness-a2la4vn3/docs/verification/main-area-collapse-alignment/03-proto-done-hover.png)

## 复跑

```bash
cd shell
UV_FROZEN=1 npx tsc --noEmit
UV_FROZEN=1 npx vitest run
UV_FROZEN=1 E2E_EVIDENCE=1 npx playwright test e2e/collapse-rows.spec.ts
UV_FROZEN=1 npx playwright test          # 全量 90 条
```

`E2E_EVIDENCE=1` 才会重写本目录的截图与 JSON；CI 默认不写盘。
