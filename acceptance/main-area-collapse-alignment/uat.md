# main-area-collapse-alignment：独立 UAT 复判（1.9）

- **结论：ISSUES**（2 项明确偏差 + 1 项待裁决观察项；真实端点另见 `main-area-collapse-alignment-real-endpoint.md`，状态 BLOCKED）
- 被执行分支：`change/collapse-evidence` `88358a2`（栈：`collapse-e2e` `a0176f6` → `collapse-core` `f34d1e8`；base `integration/nightly-2026-12-18` `ce4544c`）
- 执行与判决：测试工程师独立会话（非实现者）；未采信实现者自述，全部判据由本轮实测 DOM / 计算样式 / 几何 / 截图得出
- 栈：`minihns host` 19451 + `minihns web` 19461 + 重建后的 `shell/dist`；Playwright Chromium 1440×900、`reducedMotion: reduce`
- 夹具：本轮自行构造的 4 份日志（`independent/fixtures/`），覆盖 ABORTED、工具增删 diff、compaction、长 URL / 无空格长串；不复用实现者的 E2E 断言作为判决依据
- 原始数值：[results.json](main-area-collapse-alignment/independent/results.json)；用例与夹具：[independent/](main-area-collapse-alignment/independent/README.md)

## 门禁实测（本分支，2026-12-19）

| 检查 | 命令 | 结果 |
|---|---|---|
| 类型 | `npx tsc --noEmit` | 退出 0 |
| 单测 | `npx vitest run` | **737 passed / 737**，91 files |
| 折叠 E2E | `npx playwright test e2e/collapse-rows.spec.ts` | **2 passed** |
| 全量 E2E | `npx playwright test` | **85 passed / 5 skipped / 0 failed**（5 条为 `session-hierarchy-audit` 在未设 `E2E_EVIDENCE=1` 时的既有条件跳过） |
| 范围 | `git diff --name-only origin/integration/nightly-2026-12-18...HEAD -- src/` | 0 行；`src/mini_harness` 零改动 |

> 环境说明：首次 `vitest` 有 1 例 `kernel-diff` 失败，原因是本机默认 Python 3.13 + 镜像源缺 `aiohttp 3.14.5`，`uv` 解析失败；改用 Python 3.12 + 官方 PyPI 按 `uv.lock` 同步、并设 `UV_NO_SYNC=1` 后同一用例通过。属环境/镜像问题，不计产品缺陷。

## 场次与判决

| 场 | 用户重点 | 观察（实测值） | 判决 |
|---|---|---|---|
| U1 | 折叠态正文不进 DOM | 轮折叠：`turn-stats=0`、`reasoning-row=0`、`tool-row=0`；工具折叠：`+N −N` 不在 DOM；压缩折叠：`compaction-count` / `compaction-summary` 均不在 DOM，行文本仅「已压缩」；事件折叠：`event-json=0` | PASS |
| U2 | 统计只在展开态且单行 | 轮展开后 `turn-stats`：子项 top 去重 `lines=1`、`white-space: nowrap`、`flex-wrap: nowrap`、`scrollWidth=clientWidth=774`；工具展开后 `.step-meta` 与标题中心同高（差 ≤1px），`+4 −1` 单行 | PASS |
| U3 | 箭头 12×12 / stroke 1.7 / 距标题 6px / 折叠 0° 展开 90° | 轮 / 思考 / 工具 / 压缩：`12×12`、`stroke-width=1.7px`、`color=rgb(173,178,184)`、折叠 0°、展开 90°、**间距均 6px**；**事件行间距实测 8px** | **ISSUES（事件行间距）** |
| U4 | hover 与 focus 只提亮文字与箭头（无底色、无下划线） | 轮 / 工具 / 压缩 / 事件：hover 与键盘 focus 后标题与箭头同为 `rgb(249,250,251)`，`background=rgba(0,0,0,0)`，`underline=none`；键盘 focus 环 `outline: 2px solid rgb(173,178,184)`、offset 1px | PASS |
| U5 | 「已完成，用时 …」已恢复 | 轮标题实测 `已完成，用时 13 秒`；无「已读取文件」聚合标题 | PASS |
| U6 | 「已停止」静态行不可点 | `data-static=true`；块内 `buttons=0`、`chevrons=0`、`role=region=0`；hover 前后标题色 / 底色不变；点击后仍无展开体。**但底部发丝线未渲染**（见 D1） | **ISSUES（发丝线）** |
| U7 | 长串与 URL 断行不溢出 | 思考正文、工具 diff 三处 `<pre>`、压缩摘要、事件 JSON 均 `scrollWidth <= clientWidth` 且 `overflow-wrap: anywhere`；画布 `scrollWidth=clientWidth=774`，无横向滚动 | PASS |
| U8 | 标题前无图标、助手消息头纯文本、左缘对齐 | 轮标题与助手消息头 `svg/img=0`；助手 `.msg-body` `background=rgba(0,0,0,0)`、`border=0px`、`radius=0px`；轮标题左缘 453.5 = 助手正文左缘 453.5 = 画布内容左缘 | PASS |

## 缺陷与观察

### D1（明确偏差，中）「已完成 / 已停止」底部发丝线没有渲染

- 位置：`shell/src/shell.css:1175`
  `.turn-head.is-terminal { box-shadow: inset 0 -1px 0 rgb(var(--border-l2)); }`
- 原因：`--border-l2` 是完整颜色值（`rgba(255,255,255,0.12)` / `rgba(0,0,0,0.12)`，见 `shell/src/index.css:182`、`:243`），再包一层 `rgb(...)` 后声明非法，计算值退化为 `none`。
- 实测：完成轮 `boxShadow="none"`；停止轮 `boxShadow="none"`（`independent/results.json` 的 `T1.before.boxShadow`、`T2.turnBoxShadow`）。
- 对照：原型 `docs/prototype/app.css:187` 写的是 `box-shadow: inset 0 -1px 0 var(--border-l2)`，原型截图可见该线。
- 影响：违反本 change「已停止与已完成同构 + 底部发丝分割线」的 Requirement；两张证据截图 `independent/stopped-row.png`、`independent/done-expanded.png` 均看不到标题下分割线。
- 建议修法：去掉 `rgb()` 包装，改为 `var(--border-l2)`；并补一条计算样式断言（`box-shadow` 含 `inset`）防回归。

### D2（明确偏差，低）事件回显箭头距标题 8px，未与过程行统一为 6px

- 位置：`shell/src/components/EventTimeline.tsx:67` 的 `event-toggle` 使用 `gap-2`（8px）；轮标题、思考行、工具行、压缩行均为 6px。
- 实测：`eventGap.gap=8`；其余四处均 `6`（`independent/results.json` 的 `T2`/`T3`）。
- 影响：与本 change 任务 1.4「箭头与过程行同款」及本轮验收口径「距标题 6px」不一致。
- 建议修法：把序号、类型、箭头包进 6px 的标题组，或单独给箭头 `margin-left` 调到 6px；补一条事件行几何断言。

### D3（观察，待裁决）事件回显行仍是带底色的卡片

- 实测：`.event-row` 计算底色 `rgba(21,21,23,0.6)`、`border-left: 1px`、`border-radius: 4px`；hover 前后底色不变。
- 该卡片样式是 change 之前就有的；hover / focus 本身只升文字与箭头（U4 PASS）。若把规格里的「行底色保持透明」严格套到事件回显行，则此处也不满足；若只约束 hover 不新增底色，则通过。请人裁决是否纳入本 change。

### D4（证据质量）实现者 README 的截图链接不可移植

- `docs/verification/main-area-collapse-alignment/README.md` 中所有截图链接指向 `/workspace/mini-harness-a2la4vn3/...`（实现者沙箱），其他环境无法打开。
- 建议改为仓库相对链接；本轮截图见 `independent/`，与本报告一并提交。

## 覆盖缺口

- 实现者 `mutation.md` 已记录：变异 B（工具计数折叠不可见）只被组件单测杀死，`collapse-rows.spec.ts` 没有 `+N −N` 工具行夹具。
- 本轮用独立夹具补测通过（工具折叠时 `+\d+ −\d+` 不在 DOM，展开后同一行），但该断言只存在于本轮证据脚本，未进仓库门禁；建议后续把它补进 `collapse-rows.spec.ts`，否则删掉 `ProcessRow.test.tsx` 那条后变异 B 会存活。

## 复跑

```bash
cd shell
UV_PYTHON=3.12 UV_NO_SYNC=1 npx tsc --noEmit
UV_PYTHON=3.12 UV_NO_SYNC=1 npx vitest run
UV_PYTHON=3.12 UV_NO_SYNC=1 npx playwright test e2e/collapse-rows.spec.ts
UV_PYTHON=3.12 UV_NO_SYNC=1 npx playwright test
```

独立 UAT 栈与脚本见 `main-area-collapse-alignment/independent/README.md`。
