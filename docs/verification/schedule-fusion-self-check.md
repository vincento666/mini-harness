# 日程融合 C 切片 · 独立验收与截图自检

**日期**：2026-12-28 · **分支**：`test/schedule-fusion-verification`（base `exp/agent-team-0.1.5@defec11b`）
**依据**：08 契约（`docs/schedule-fusion-prototype@5da7e81` §6/§7/§8/§9）、A1 `#224`、A2 `#225`、workbench `#6`/`#7`
**证据口径**：以下均为本轮实测（`measured`）；未覆盖项显式标 `未跑/待补`，不记作通过。

## 运行方式与隔离

- 命令：`cd shell && SCHEDULE_WORKBENCH_DIR=<workbench checkout> UV_FROZEN=1 npx playwright test --config=e2e/playwright.schedule.config.ts --reporter=line`
- 独立配置：`shell/e2e/playwright.schedule.config.ts`；端口 host `19442` / web `19452` / workbench `19451`（不占默认 19411/19421、P1.5 19412/19422、resume 19413/19423、开发 workbench 3210/3211）
- 数据隔离：workbench root 固定 `shell/.e2e-schedule/workbench-root`，`SCHEDULE_WORKBENCH_TODAY=2026-12-25`；每个用例前由 `shell/e2e/fixtures/schedule-fusion.ts` 重置夹具；不触碰 002 基线 PNG
- 配置不进门禁默认套件：spec 仅在独立配置设置 `SCHEDULE_FUSION_SUITE=1` 时运行（默认配置下跳过，免误跑宿主/web）
- 真实 B2 复跑（A2 `88d3b82` + workbench B1a `c4f2b53`/B1b `89caed3` + B2 `f426278e`，临时 worktree 合并）：同一命令 → `2 failed`；卡在 web → host 代理路径错位（见下节），未通过
- 初步实测（仅 A2 + workbench + 临时契约形状本地代理，未入库）：`2 passed (19.2s)`；下表 PASS 为该初步实测结果，**B2 修复并复跑前不得作为验收通过**
- 夹具：`personal` / `alpha` 两项目、`todo/doing/review/done` 四阶段、7 条 item（含验收块 `R1`、收件箱 `U1`、里程碑 `A2`）

## B2 缺陷记录（阻塞验收，未改 `src/**`）

- 现象：B2 `f426278e` 下经 `minihns web` 访问 `/api/schedule/*` 全部 404；`minihns host` 直连 `/api/schedule/state` 为 200，直连 `/schedule/state` 为 404
- 根因：`web.py:340-352` 以 `remainder = raw_path[len("/api"):]` 去掉 `/api` 前缀后转发，host 实际收到 `/schedule/state`；而 `host.py:107/448` 把日程代理注册在 `/api/schedule/{tail:.*}`（host 其它路由均在根路径 `/health`、`/sessions` 等）
- 最小复现：
  1. 起 workbench `19451`（隔离夹具 root）、host `19442`（`MINIHNS_SCHEDULE_URL=http://127.0.0.1:19451`）、web `19452`（`--upstream http://127.0.0.1:19442`）
  2. `curl -H "Authorization: Bearer <host-token>" http://127.0.0.1:19442/api/schedule/state` → `200`
  3. `curl -H "Authorization: Bearer <web-token>" http://127.0.0.1:19452/api/schedule/state` → `404`
- 旁证：host 直连 `/api/schedule/events` → 200、`PUT /api/schedule/items/P1` → 200；B2 `tests/test_schedule_tools.py` → `3 passed`；错位仅在 host↔web 路径前缀
- 待 B2 侧择一修复（host 路由改 `/schedule/...`，或 web 对 `/api/schedule` 保留 `/api` 前缀）；C 侧已在配置中给 host 传入 `MINIHNS_SCHEDULE_URL`，修复后复跑原命令并回填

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
