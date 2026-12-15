# shell-v6-visual-alignment：tasks

一个红绿循环一次提交；一个提交最多覆盖同一 seam 上相邻的 3 个 task。本 change 全部改动在 `shell/` 与文档，不触碰 `src/mini_harness`。

判据先在真实旧代码上跑红（`git stash` 或变异式改坏验证），再实现到绿；每条先写测试再写实现。

## 1. 设置单层 `Dialog` 与齿轮图标（壳组件，`shell/tests/components`）

- [x] 1.1 `icons.tsx` 的 `gear` 重画为带齿外轮廓 + 内圆（16px、currentColor、stroke 1.5）；`settings-open` 的 aria-label / title / testid 不变；旧「圆 + 8 放射线」结构不再存在；先红 → 转绿
- [x] 1.2 `Dialog` 删除 `ownDialogRole`，固定由卡片持有 `role="dialog"` / `aria-modal` / `aria-labelledby` / 唯一 `dialog-close`（打开焦点落 `dialog-close`、Esc / 遮罩 / 关闭按钮、Tab 回绕、关闭回焦）；先红 → 转绿
- [x] 1.3 `SettingsPanel` 退化为纯内容面：删 `role="dialog"` / `aria-modal` / `aria-labelledby` / `settings-close` 文字按钮 / `onClose` prop / 第二层 `bg-surface p-1`（根节点四边 `padding: 0px`）；`NewSessionPanel` 去 `border-b bg-surface-raised p-3`、`NewWorkspacePanel` 去 `rounded border border-line bg-surface-raised p-2`；风险确认同形；四个 `Dialog` 浮窗各只有一个 dialog 且无第二关闭**图标**控件（表单动作「取消」「确认」不算关闭控件、保留既有行为）；补 Tab 首尾回绕与点击遮罩关闭且无新请求用例；先红 → 转绿
- [x] 1.4 既有测试迁移：`SidebarLayout.test.tsx`（`dialog` 断言从 `settings-panel` 改为 `settings-dialog` 包含 `settings-panel`）、`Settings.test.tsx` 去掉 `onClose` 传参；判据值不变；先红 → 转绿

## 2. composer 输入卡与卡下统计行（壳组件 + E2E）

- [x] 2.1 `Composer` 重构为「提示 / 错误行 → 接管条或输入卡 → `UsageBar`」顺序：`composer-card`（`rounded-lg border border-line bg-surface pt-2 gap-3`、无 `overflow-hidden`），卡内上层 `relative` + 无独立描边的 `composer-input`（`min-h-9`、`text-sm leading-6`、`padding: 4px 8px 0 14px`），底行 `.composer-tools`（`justify-between gap-2 px-2 pt-1 pb-2`）+ 容器查询保留；`/` 与 `@` 面板、模型 / 权限浮层仍锚定可用；先红 → 转绿
- [x] 2.2 底行左侧 `permission-select`、右侧 `model-select` 与发送 / 停止按钮；`IconButton` 新增可选 `shape="circle"`（`rounded-full`），发送 / 停止 32×32 圆形（发送 primary、停止 danger）；既有 testid / aria-label / title 不变；先红 → 转绿
- [x] 2.3 `UsageBar` 改为卡下统计行：`text-xs --fg-muted tabular-nums px-2 py-[1px]`，按序输出轮/步（`usage-turns`/`usage-steps`）、速率（`usage-rate` 口径不变）、四桶合计（`usage-total`）、缓存命中率（`usage-cache-hit`，1 位小数）、占用百分比（`usage-occupancy-percent`，`data-level`、`title` 三元组、红态 `occupancy-risk`）、折叠注记（`usage-folded`）；无 usage 显示 `usage-empty` 且不渲染 `usage-toggle`；点击 `usage-toggle` 开账单；先红 → 转绿
- [x] 2.4 四桶分项（`usage-input` / `usage-cache-read` / `usage-cache-write` / `usage-output` / `usage-reasoning`）与占用条（`usage-occupancy` + `data-level` / `data-ratio` / `title` / `reserve-line`）移入 `UsageBillPanel`；统计行内不得出现这些锚点；`UsageBillPanel.test.tsx` 补断言：打开后四桶锚点值与 `collectUsage` 一致、占用条 `data-level` / `data-ratio` / `title` 三元组与 `reserve-line` `left = reserve/window*100%`、有 usage 无 window 时二者均不渲染；账单既有行为（导出、合计、按轮）不变；先红 → 转绿
- [x] 2.5 `core/metering.ts` 新增/复用纯函数：轮计数（`turn/start` 条数，去重键 `payload.turn_id`，缺字段按出现顺序编号）、步计数（`collectUsage().steps.length`，只计带 usage 的响应）、缓存命中率（1 位小数、分母 0 → `0.0%`）、占用百分比文字；单测覆盖 0 / 常规 / 分母 0 / 两个不同 `turn_id` / 缺 `turn_id` 各一例；先红 → 转绿
- [x] 2.6 既有测试迁移：`UsageBar.test.tsx`（统计行按段文本含无速率夹具、四桶与占用条在账单内、阈值与 `title`、空态含无 `usage-folded`、折叠注记）、`Composer*.test.tsx` 的 DOM 顺序 / 选择器定位、`Replay.test.tsx`（改为点开 `usage-toggle` 后断言四桶 / 占用，保留游标前缀断言）；判据值按新规格；先红 → 转绿
- [x] 2.7 E2E（`composer.spec.ts` / `permission-switch.spec.ts` / `s3-view.spec.ts` / `s5-accounting.spec.ts`）：量卡几何（圆角 / 边框 / 底色 / 上内距 / gap）、输入在底行上方、`usage-bar` 在卡下方；底行 x 顺序与 32×32 圆形按钮；460/461 容器的 chip 文案显隐；`s5-accounting` 的占用条断言改到打开账单后；`s3-view` 的占用红态在统计行 / 账单处分别验证；先红 → 转绿

## 3. 过程行 24px 与共享扫光时钟（CSS 静态测试 + 壳组件 + E2E）

- [x] 3.1 `ProcessRow` / `TurnGroup`：摘要行 `min-h-6 px-2 leading-6`（24px 行高、去 `py-1`、去 `rounded-md hover:bg-surface-hover` 与整块 hover 底，`border-radius: 0`），hover 只升 `-summary` 文字色；chevron / Esc / 区域锚点不变；先红 → 转绿
- [x] 3.2 展开体：`ml-6 py-1 pl-1` + `space-y-0.5`，去 `border-l border-line`（两处组件）；子行图标仍对齐「展开体左缘 + 12px」；先红 → 转绿
- [x] 3.3 `index.css` 扫光改为共享时钟：`@property --sweep-phase`（`inherits: true`）+ `.sweep-host` 唯一 `animation: sweep-phase 1.6s linear infinite` + `@keyframes sweep-phase`（100% → -100%）；`.status-shimmer` / `.icon-sweep` / `.kapok-sweep` 删除各自 animation，改为消费 `var(--sweep-phase)` 的 position；端点仍只引用 `--fg-muted` / `--fg-secondary`；reduced-motion 停钟并保留静态退化；先红 → 转绿
- [x] 3.4 `TurnGroup` 外层 `turn-block` 在 `view.running` 时挂 `.sweep-host`，非活跃轮不挂；四处（父标题、子标题、字符图标槽、木棉高亮层）不各自挂 animation；先红 → 转绿
- [x] 3.5 静态测试改写 `status-shimmer.test.ts`：`@property`、唯一时钟规则、三个类无 `animation` 声明、端点 token、无十六进制、对比度 ≥4.5、reduced-motion 齐全；`TurnGroup.test.tsx` / `ProcessRow.test.tsx` 的类名断言迁移；先红 → 转绿
- [x] 3.6 E2E（`v1-visual.spec.ts` **改写既有旧断言并扩量**：旧断言 32–36px / 圆角 6px / `border-left-width: 1px` / hover 底 `--surface-hover` 改为 24±1px / `border-radius: 0` / `border-left-width: 0` / hover 底透明）：过程行 24±1px、静置 / hover 底色透明、hover 文字升档、展开体 border-left 0 / padding 4px 0 4px 4px / 子行间距 2px、chevron 90°、reduced-motion；运行中轮 `turn-block` 的 animation 属性（name/duration/linear/infinite），同一时刻四处 `--sweep-phase` 相等且四处自身 animation none；上一轮无动画；reduced-motion 时钟停用、标题实色、木棉高亮层隐藏；先红 → 转绿

## 4. Markdown 节奏、链接与用户消息（壳组件 + E2E）

- [x] 4.1 `MarkdownText` 类值对齐：p `my-4`；h1/h2 `mt-8 mb-4 text-lg`、h3 `mt-8 mb-4 text-sm`、h4 `my-4 text-sm`；列表 `my-4 pl-[18px] [&>li+li]:mt-1.5`（解析器扁平无嵌套，不写嵌套类）；引用 `mt-4 border-l-2 border-line pl-[14px]`；hr `my-8 h-[0.5px] border-0 bg-line`；行内 code `rounded border-[0.5px] border-line bg-surface-hover px-[5px] font-mono text-[12px]`（圆角 4px）；链接默认 `no-underline`、hover / focus-visible `underline decoration-dotted underline-offset-[3px]`；标题两级字号、解析 / 安全 / 流式行为不变；先红 → 转绿
- [x] 4.2 `SessionCanvas` 用户消息容器 `rounded-md bg-surface-raised px-3 py-2` → `rounded-xl bg-surface-raised px-4 py-2.5`；助手正文保持无底色 / 无边框 / 无圆角；先红 → 转绿
- [x] 4.3 组件测试迁移：`MarkdownText.test.tsx`（类 token 与两级字号）与 `SessionCanvas.test.tsx`（用户消息新几何）；`v3-render.spec.ts` 增加计算样式判据（各 margin / padding / border / height / 链接下划线与 dotted / offset；用户消息 radius 12px、padding 10px 16px、底色 surface-raised、border 0；助手正文透明）；先红 → 转绿

## 5. 侧栏会话行与时间 / 菜单同槽互换（壳组件 + E2E）

- [x] 5.1 `SessionSidebar` 会话行：去 `rounded bg-surface-raised p-2`、改单行 28px（`min-h-7 px-1.5`）+ 透明底 + hover / focus-within / 菜单打开底色 `--surface-hover`；移除 `turns` 徽标（`session-turns-*` 不再渲染）；先红 → 转绿
- [x] 5.2 trailing 槽位（grid 叠放不塌缩）：静置显示相对时间、菜单触发器 `invisible`；hover / `focus-within` / 菜单打开时时间 `invisible`、同一槽位显示 24×24 `session-menu-<id>` 按钮（菜单打开时即使移开指针仍显示且行保持底色）；菜单动作（复制 / 关闭，`ended` 只剩复制）与确认语义不变；先红 → 转绿
- [x] 5.3 既有测试迁移：`SessionSidebar.test.tsx`（去掉 turns 徽标断言、保留时间 / 标题 / 菜单断言）、`SidebarLayout.test.tsx`（菜单 / 分组判据保持）、`permission-switch.spec.ts` 侧栏几何断言（28±1px、hover 置换、≥24×24）；先红 → 转绿
- [x] 5.4 E2E（`s6-session.spec.ts` / `permission-switch.spec.ts` 扩量）：静置时间可见 / 按钮不可见；hover 后时间隐藏 / 按钮可见且命中区 ≥24×24；移开恢复；键盘 Tab 聚焦同样置换；菜单打开移开指针仍显示按钮且行底 `--surface-hover`；`session-turns-*` 数量 0；先红 → 转绿

## 6. 文档同步（PRD）

- [x] 6.1 `docs/prd-web-shell.md` §4.2（左栏会话行单行 28px、时间 ↔ 菜单互换、无 turns 徽标，turns 进统计行；底部「当前会话 token 计量条」句改为卡下统计行）、§4.3（composer 输入卡上下两层、卡下统计行）、§4.5.1（过程行 24px、hover 仅升文字无底色、无引导线）、§4.6（Markdown 节奏、用户消息 `rounded-xl` 10px 16px 带底色）、§5 F5（底行左权限右模型 + 发送）、§5 F12（计量位置、占用条与四桶进账单）按本 change 改口；先检查与主规格无矛盾 → 改
- [x] 6.2 检查提案 / 设计 / 规格里所有「DSH ...」引用仅含一手事实（用户消息带气泡底色、过程行 24px、hover 只升文字、session 行 28px / trailing 时间与菜单），无夸大对齐；如发现不符先改文档再提交

## 7. 门禁

- [x] 7.1 `cd shell && npm run test && npm run typecheck` 全绿
- [x] 7.2 `SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 全绿（含 dist 重建与全部 Playwright 配置）
- [x] 7.3 `uv run ruff format --diff src tests && uv run ruff check src tests && uv run mypy --strict src` 退出码 0（本 change 无 src 改动，仍过门）
- [x] 7.4 `uv run coverage erase && uv run coverage run -m pytest -q && uv run coverage combine && uv run coverage report --fail-under=94` 全绿（无 `src/` 改动，回归确认） —— 当前执行环境受限：1530 passed / 7 failed（7 例全为本机无法嵌套 `sandbox-exec` / `--os-write-deny` 探针；`src/` 零改动）；待脱沙箱环境补跑或人裁；2026-12-15 人裁接受为本机环境受限 PWF，继续归档
- [x] 7.5 `openspec validate shell-v6-visual-alignment --strict` 全绿；`git diff --name-only main...HEAD -- src/` 为空；`GET /api/health` 的 `protocol` 仍为 `1`、无新增 durable 事件类型

## 8. 收尾（change 末尾固定四项）

- [x] 8.1 真实端点验收：用真实 provider（OpenRouter `qwen/qwen3.8-27b`，密钥读环境变量）跑一场含 Markdown 标题 / 列表 / 引用 / 围栏与一条写操作的消息，核对设置单层、composer 卡与统计行、Markdown 节奏、用户消息气泡、侧栏行与时间 / 菜单在真实端点下成立；记 `docs/verification/shell-v6-visual-alignment-real-endpoint.md`
- [x] 8.2 UAT 验收：独立代理（非实现者）跑并独立判决，场次骨架 `docs/verification/shell-v6-visual-alignment-uat.md`；涉及屏幕观感 / 审美的场次先问人「继续代跑还是人来跑」（独立代理首轮 6 PASS / 3 FAIL；U1/U3/U5 修复后复验 9 PASS / 0 FAIL / 0 PWF）
- [x] 8.3 变异测试一轮：按 `verification-contract.md` 的坏法清单逐项改坏实现 → 跑测试确认至少一条红 → 还原（先看 `git status`）→ 记 `docs/verification/shell-v6-visual-alignment-mutation.md`；存活聚类补判据（12/12 全杀，见 `docs/verification/shell-v6-visual-alignment-mutation.md`）
- [x] 8.4 Learning Gate：把本轮可复用教训分「可执行 / 判断 / 一次性」写进 `docs/lessons.md` 收件箱；无可晋升写 `NO-PROMOTION`（结果：收件箱 15/15 满、全文 260/260 达预算，不新增条目；三条 UAT 缺口均在同一 change 落为组件/E2E 判据，L-194 补 `Reconfirmed: docs/verification/shell-v6-visual-alignment-uat.md`）
