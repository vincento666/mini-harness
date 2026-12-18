# main-area-collapse-alignment：主会话区折叠行统一口径

> 基线：`integration/nightly-2026-12-18`。只改 `shell/` 与 `docs/prototype/`；`src/mini_harness` 零改动。

## Why

主会话区的 disclosure 各自实现：轮标题的运行中预览会把正文塞回 DOM，过程行箭头挂在 actions 之后漂到行尾，工具/压缩/事件折叠态仍显示计数或 payload，hover 只亮文字不亮箭头。用户已确认一套统一口径，需要一次性对齐并留下几何判据。

## What Changes

- 新增共用 `Chevron`：12px 盒、1.7 描边、`label-tertiary`；折叠指右（`›`），展开顺时针 90° 指下（`⌄`）。
- 所有 disclosure（轮标题、思考行、工具行、事件回显、压缩行）折叠态只留标题行；正文、payload、计数、计时都不进 DOM。
- 计数只在展开后出现，并与标题同一行不换行；展开体长串/URL/无空格长词不横向溢出。
- 箭头紧跟标题（固定间距），不随内容长度漂到行尾；hover/focus 只让文字与箭头一起变亮，不加底色、不加下划线。
- 轮标题删除运行中 `turn-preview` 与「无预览就自动摊开」；统计行 `flex-wrap: nowrap`。
- 同步 `docs/prototype` 的完成轮标题为「已完成，用时 5 分 17 秒」，并统一箭头、hover、无下划线。

## Impact

- 影响能力：`web-shell`（画布折叠行）。
- 影响文件：`shell/src/components/{Chevron,ProcessRow,ReasoningRow,ToolRow,TurnGroup,SessionCanvas,EventTimeline,CompactionRow}.tsx`、`shell/src/shell.css`、对应单测与 E2E、`docs/prototype/`。
- 不影响：kernel、host、协议、日志形状、发布线。

## 不做什么

- 不恢复交互级「已完成，用时 …」总标题：`interaction-summary-collapse` 已按主规格移除，本轮只把完成态轮标题与原型对齐。
- 不给代码块（`CodeBlock` 的长代码折叠）改成折叠态不渲染代码：它是内容预览，不是过程 disclosure。
- 不加「关闭折叠」开关，不改键盘语义（Enter/Space/Esc 保持）。
