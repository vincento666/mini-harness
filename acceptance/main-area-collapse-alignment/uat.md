# main-area-collapse-alignment：独立 UAT 复判（1.9）

- **本轮结论：PASS（折叠块修复复验）**
  - D1 完成 / 停止行底部发丝线：**已修复**
  - D2 事件行箭头到标题间距：**已修复（6px）**
  - D3 事件行底色 / 边框：**已修复（透明、四边 0）**
- **整体 change 仍未满足归档条件**：1.8 真实端点仍 `BLOCKED`（无 `OPENROUTER_API_KEY`），见 `main-area-collapse-alignment-real-endpoint.md`；是否作为合并豁免由人裁决。
- 复验 head：`change/collapse-core` `38d63c8`、`change/collapse-e2e` `d2edbea`（证据分支 merge 后 `f30af01`）
- 首轮 head：`collapse-core` `f34d1e8` / `collapse-e2e` `a0176f6` / `collapse-evidence` `88358a2`（首轮结论 ISSUES，见文末「首轮问题 → 处置」）
- 执行与判决：测试工程师独立会话（非实现者）；未采信实现者自述，判据全部来自本轮实测 DOM / 计算样式 / 几何 / 截图
- 栈：`minihns host` 19451 + `minihns web` 19461 + 重建后的 `shell/dist`；Playwright Chromium 1440×900、`reducedMotion: reduce`
- 夹具：本轮自行构造的 4 份日志（`main-area-collapse-alignment/independent/fixtures/`），覆盖 ABORTED、工具增删 diff、compaction、长 URL / 长串
- 原始数值：`main-area-collapse-alignment/independent/results.json`（round 2）与 `independent/round2/`（日志、截图）

## 门禁实测（d2edbea，2026-12-19）

| 检查 | 命令 | 结果 |
|---|---|---|
| 类型 | `npx tsc --noEmit` | 退出 0 |
| 单测 | `npx vitest run` | **737 passed / 737**，91 files |
| 折叠 E2E | `npx playwright test e2e/collapse-rows.spec.ts` | **4 passed**（新增完成 / 已停止发丝线、事件行无底色无边框 6px 三条断言） |
| 全量 E2E | `npx playwright test` | **87 passed / 5 skipped / 0 failed**（5 条为 `session-hierarchy-audit` 在未设 `E2E_EVIDENCE=1` 时的既有条件跳过） |
| 范围 | `git diff --name-only origin/integration/nightly-2026-12-18...HEAD -- src/` | 0 行；`src/mini_harness` 零改动 |

> 环境说明（与首轮相同）：默认 Python 3.13 + 镜像源缺 `aiohttp 3.14.5` 会让 `uv` 解析失败；改用 Python 3.12 + 官方 PyPI 按 `uv.lock` 同步、并设 `UV_NO_SYNC=1` 后通过。属环境/镜像问题，不计产品缺陷。

## 重点逐项判决（round 2）

| 场 | 用户重点 | 实测值 | 判决 |
|---|---|---|---|
| U1 | 折叠态正文不进 DOM | 轮折叠：`turn-stats=0`、`reasoning-row=0`、`tool-row=0`；工具折叠：`+N −N` 不在 DOM；压缩折叠：计数 / 摘要不在 DOM；事件折叠：`event-json=0` | PASS |
| U2 | 统计只在展开态且单行 | `turn-stats` `lines=1`、`white-space/flex-wrap: nowrap`、`scrollWidth=clientWidth=774`；工具 `.step-meta` 与标题中心同高、`+4 −1` 单行 | PASS |
| U3 | 箭头 12×12 / stroke 1.7 / 距标题 6px / 折叠 0° 展开 90° | 轮 / 思考 / 工具 / 压缩 / **事件** 均 `12×12`、`1.7px`、折叠 0°、展开 90°、间距 **6px** | PASS |
| U4 | hover / focus 只提亮文字与箭头 | 轮 / 工具 / 压缩 / 事件：标题与箭头同升 `rgb(249,250,251)`，`background=rgba(0,0,0,0)`，`underline=none`；键盘 focus 环 `2px solid rgb(173,178,184)`、offset 1px | PASS |
| U5 | 「已完成，用时 …」 | 实测 `已完成，用时 13 秒`；无聚合标题 | PASS |
| U6 | 「已停止」静态行不可点 | `data-static=true`、`buttons=0`、`chevrons=0`、`region=0`；hover 前后标题色 / 底色不变；点击无展开；底部发丝线 `box-shadow` 已渲染 | PASS |
| U7 | 长串与 URL 断行不溢出 | 思考正文、工具 diff 三处 `<pre>`、压缩摘要、事件 JSON 均 `scrollWidth <= clientWidth` + `overflow-wrap: anywhere`；画布无横向滚动 | PASS |
| U8 | 标题前无图标、助手消息头纯文本、左缘对齐 | 轮标题 / 助手消息头 `svg/img=0`；助手正文透明、边框 0、圆角 0；标题与正文左缘同为 453.5px | PASS |

## D1 / D2 / D3 关闭证据

### D1 完成 / 停止行底部发丝线 — 已修复

- 代码：`shell/src/shell.css:1175` 已改为 `box-shadow: inset 0 -1px 0 var(--border-l2);`
- 实测完成轮：`rgba(255, 255, 255, 0.12) 0px -1px 0px 0px inset`
- 实测停止轮：`rgba(255, 255, 255, 0.12) 0px -1px 0px 0px inset`
- 回归断言：`collapse-rows.spec.ts` 的 `expectHairline` 覆盖完成行与「已停止」行；本轮 **4/4 passed**
- 截图：`independent/round2/stopped-row.png`、`independent/round2/done-expanded.png`

### D2 事件行箭头间距 — 已修复

- 代码：`shell/src/components/EventTimeline.tsx:67` 的 `event-toggle` 由 `gap-2` 改为 `gap-1.5`（6px）
- 实测：`eventGap.gap=6`，箭头 `12×12`、`stroke 1.7px`、折叠 0°、展开 90°
- 回归断言：`collapse-rows.spec.ts` 事件行用例本轮通过

### D3 事件行底色 / 边框 — 已修复

- 代码：`shell/src/components/EventTimeline.tsx:61` 去掉 `rounded border ... bg-surface/60`
- 实测：`background=rgba(0, 0, 0, 0)`、四边 `0px`、`border-radius=0px`；hover 后底色仍透明、无下划线，标题与箭头同升 `label-primary`
- 回归断言：`collapse-rows.spec.ts` 事件行用例本轮通过

## 首轮问题 → 处置

| 首轮问题 | 处置 | 本轮判决 |
|---|---|---|
| D1 发丝线未渲染（`rgb(var(--border-l2))` 非法） | `38d63c8` 改为 `var(--border-l2)` | 关闭，PASS |
| D2 事件行箭头间距 8px | `38d63c8` 改 `gap-1.5` | 关闭，PASS |
| D3 事件行常驻底色 + 边框 | `38d63c8` 去掉卡片类 | 关闭，PASS |
| D4 实现者证据链接指向别的沙箱 | 本报告与 `independent/` 作为可复核替代；建议后续把 README 改成相对链接 | 观察项，未阻断 |

## 覆盖缺口（未阻断本轮）

- 首轮记录的工具计数变异 B 覆盖缺口，本轮用独立夹具复测通过（工具折叠时 `+\d+ −\d+` 不在 DOM、展开后同一行），但该断言仍只在本轮证据脚本中，未进仓库门禁；建议后续补进 `collapse-rows.spec.ts`。
- 1.8 真实端点未跑（无凭据），本轮无法替代。

## 复跑

```bash
cd shell
UV_PYTHON=3.12 UV_NO_SYNC=1 npx tsc --noEmit
UV_PYTHON=3.12 UV_NO_SYNC=1 npx vitest run
UV_PYTHON=3.12 UV_NO_SYNC=1 npx playwright test e2e/collapse-rows.spec.ts
UV_PYTHON=3.12 UV_NO_SYNC=1 npx playwright test
```

独立 UAT 栈与脚本见 `main-area-collapse-alignment/independent/README.md`。
