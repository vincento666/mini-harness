# 日程融合 C 切片 · 独立验收与截图自检

**日期**：2026-12-28 · **分支**：`test/schedule-fusion-verification`（base `exp/agent-team-0.1.5@defec11b`）
**依据**：08 契约（`docs/schedule-fusion-prototype@5da7e81` §6/§7/§8/§9）、A1 `#224`、A2 `#225`、workbench `#6`/`#7`
**证据口径**：以下均为本轮实测（`measured`）；未覆盖项显式标 `未跑/待补`，不记作通过。

## 运行方式与隔离

- 终态复跑命令：`cd shell && SCHEDULE_WORKBENCH_DIR=/tmp/workbench npx playwright test --config=e2e/playwright.schedule.config.ts --reporter=line`
- 集成栈（临时 worktree 合并，不改 B2 分支、不 push `exp`）：A2 `2092e7a` + workbench B1a `c4f2b53`/B1b `89caed3` + B2 `c712f04`（修复后 head）；**真实实现，无临时代理**
- 结果：**`2 passed (25.9s)`**（退出码 0）；日志关键行：
  - `[WebServer] host 监听 http://127.0.0.1:19442`
  - `[WebServer] web 监听 http://127.0.0.1:19452 -> http://127.0.0.1:19442`
  - `[1/2] [chromium] › e2e/schedule-fusion.spec.ts:48:1 › 全链路：入口→助手→五视图→范围过滤→检查器写入→409→SSE→撤销`
  - `[2/2] [chromium] › e2e/schedule-fusion.spec.ts:142:1 › 收件箱待确认：manual_each 下 AI 提案批准/拒绝`
  - `  2 passed (25.9s)`
- 类型检查：`cd shell && npx tsc --noEmit` → 退出码 0
- 默认配置隔离：`cd shell && UV_FROZEN=1 SCHEDULE_WORKBENCH_DIR=/tmp/workbench npx playwright test --config=playwright.config.ts e2e/schedule-fusion.spec.ts --reporter=line` → `2 skipped`，退出码 0
- 缺陷闭环：B2 `f426278e` 曾因 `web.py` 去掉 `/api` 前缀导致 host `/api/schedule` 代理 404（`2 failed`，最小复现已在 PR #227/#228 记录）；B2 `ab0a1cd` 把 host 路由改到 `/schedule/*` 后同一命令全绿；本轮用修复后 B2 `c712f04`（路径/端口/强制过滤收紧）复跑仍全绿；C 侧未改 `src/**`
- 独立配置：`shell/e2e/playwright.schedule.config.ts`；端口 host `19442` / web `19452` / workbench `19451`（不占默认 19411/19421、P1.5 19412/19422、resume 19413/19423、开发 workbench 3210/3211）
- 数据隔离：workbench root 固定 `shell/.e2e-schedule/workbench-root`，`SCHEDULE_WORKBENCH_TODAY=2026-12-25`；每个用例前由 `shell/e2e/fixtures/schedule-fusion.ts` 重置夹具；不触碰 002 基线 PNG
- 配置不进门禁默认套件：spec 仅在独立配置设置 `SCHEDULE_FUSION_SUITE=1` 时运行（默认配置下跳过，免误跑宿主/web）
- 夹具：`personal` / `alpha` 两项目、`todo/doing/review/done` 四阶段、7 条 item（含验收块 `R1`、收件箱 `U1`、里程碑 `A2`）

## 逐模块自检表

| 模块 / 契约项 | 判据与实测证据（testid / 截图） | 结果 |
| --- | --- | --- |
| 左栏日程入口（SHELL-1） | 点击 `schedule-open` → `schedule-main` + `schedule-pane` 可见，`right-tab-schedule` `aria-selected=true`；截图 `01-assistant-matrix.png` | PASS |
| 右栏 `schedule` tab（SHELL-1） | `right-tab-schedule`「日程」激活，宽 620 档右栏渲染日程面板；刷新/会话切换持久化由 A1/A2 单测覆盖 | PASS |
| 主区日程助手壳（§8-8） | 标题「日程助手」、开场白、3 建议胶囊、composer 占位（A1 实现）；截图 `01`–`08` | PASS（壳层） |
| 五视图 · 矩阵（SHELL-2） | `schedule-matrix`；`matrix-day-*` 计数 28、`matrix-day-2026-12-25` 标「今」、`schedule-item-R1` `data-kind=review` 且含「验收 · 周报验收」；截图 `01` | PASS |
| 五视图 · 日历月/周/时间线 | `schedule-calendar-month` / `schedule-calendar-week` / `schedule-calendar-timeline` 逐一切换可见；截图 `02`–`04` | PASS |
| 五视图 · 甘特 / 表格 / 看板 | `gantt-row-P1`；`schedule-table`；`board-col-todo` 含「撰写周报」（看板列取 workspace stages）；截图 `05`–`07` | PASS |
| 个人 / 团队 / 全部过滤 | 表格：个人出 `P1/U1/R1`、无 `A1`；团队出 `A1`、无 `P1`；全部两者都有；`aria-pressed` 同步；回个人再验 | PASS |
| 检查器写入（SHELL-2） | 点 `schedule-row-P1` → `inspector-title` 改「撰写周报（已改）」→ PUT `/api/schedule/items/P1` 带 `expectedVersion:1`、200，行文本同步 | PASS |
| 409 保留编辑（SHELL-3） | 进程外改磁盘把 P1 推到 v3（不广播）→ 界面改「冲突编辑」→ 真实 PUT 409 `SCHEDULE_VERSION_CONFLICT`「expected 2, found 3」；输入保持「冲突编辑」、行未显示外部值 | PASS |
| SSE 即时刷新（SHELL-3） | 经 web 代理 PUT P1 → 无刷新界面行/检查器更新为「SSE 即时刷新」（v4），SSE revision 连续 +1 应用 | PASS |
| 撤销（SHELL-4） | 点 `schedule-undo` → 逆写带 `expectedVersion:4`，标题回「撰写周报」、持久化 `version:5`、错误区清空、撤销按钮禁用 | PASS |
| 收件箱与待确认（§8-10/§9） | `manual_each` 下 AI 建两项 → 202 `pending` 且 `items` 无新增；`schedule-inbox` 展示两待确认；批准项入收件箱、拒绝项不入库；截图 `08-inbox-pending.png` | PASS |
| 无多余控件/文案（SHOT-1） | 截图与 DOM 无静态模型 chip、无 `.appr-mini`/`.receipt-grp`/成员热切/引用按钮；§9.2 标待补项均未上线 | PASS |
| 1440×900 截图 | 8 张 PNG 存 `docs/verification/schedule-fusion-screenshots/`；用例内回读 PNG 头断言每张均为 1440×900 | PASS |
| 计时（SHELL-5）/ 模型热切（SHELL-6）/ 审批卡（SHELL-7） | 按任务链不在 C 本轮范围；SHELL-5 由 A2 单测覆盖，SHELL-6/7 复用既有 p15 套件（本轮未跑，不记通过） | 未跑 |
| 未实现原型模块（团队 tab、导入导出、拖拽等） | 08 §9 标待补/未实现；确认未画死交互、未新增文案 | 符合（未上线） |

## 截图（1440×900）

`01-assistant-matrix.png` · `02-calendar-month.png` · `03-calendar-week.png` · `04-calendar-timeline.png` · `05-gantt.png` · `06-table.png` · `07-board.png` · `08-inbox-pending.png`
