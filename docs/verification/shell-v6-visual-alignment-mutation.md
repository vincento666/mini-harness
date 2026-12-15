# shell-v6-visual-alignment：变异一轮

- 日期：2026-12-15
- 方式：每次只改一处实现（改变可观察行为），跑对应判据确认变红；随后 `git checkout -- <file>` 还原并确认 `git diff` 干净。基线：完整壳门禁（`shell-gates.sh`）与组件测试全绿；本轮结束后 `git status --short` 仅剩既有的两个未跟踪评审文件。
- 变异脚本与逐条原始日志在 `/tmp/run_mutations.py`、`/tmp/mutation-results.json`、`/tmp/mutation-M*.log`。

| # | 变异（改法） | 判据（运行命令） | 结果 |
|---|---|---|---|
| M1 | 无 usage 分支追加 `<span data-testid="usage-folded">`（统计行无 usage 仍渲染折叠注记） | `npx vitest run tests/components/UsageBar.test.tsx` | KILLED（1 failed / 8 passed；「无 usage 时显示 —，不渲染 toggle、占用条与折叠注记」） |
| M2 | `UsageBillPanel` 占用条 `title` 删掉 `/ reserve ${...}`（只给两项） | `npx vitest run tests/components/UsageBar.test.tsx` | KILLED（1 failed / 8 passed；「占用条与百分比的 title 同时给出已用、window、reserve」） |
| M3 | `.status-shimmer` 规则体再挂 `animation: sweep-phase 1.6s linear infinite`（假共享时钟） | `npx vitest run tests/status-shimmer.test.ts` | KILLED（1 failed / 5 passed；「三个扫光类只消费 var(--sweep-phase)，不各自声明 animation」） |
| M4 | 会话行时间去掉 `group-hover/session:invisible group-focus-within/session:invisible`（hover 不置换） | `npx vitest run tests/components/SessionSidebar.test.tsx` | KILLED（1 failed / 22 passed；「会话行无 turns 徽标、单行 28px，时间与菜单同槽互换」） |
| M5 | `SettingsPanel` 根节点重新加 `role="dialog" aria-modal="true"`（假单层） | `npx vitest run tests/components/SidebarLayout.test.tsx` | KILLED（1 failed / 6 passed；弹窗内 `role="dialog"` 数量变 2，期望 1） |
| M6 | `MarkdownText` 段落 `my-4` → `my-2`（实测 margin 退回 8px） | `npx playwright test e2e/v3-render.spec.ts -g 正文排版节奏 --reporter=line` | KILLED（1 failed；p `margin-top` Received 8 vs 期望 16） |
| M7 | `ProcessRow` 摘要行重新加 `hover:bg-surface-hover`（残留整块 hover 底） | `npx vitest run tests/components/ProcessRow.test.tsx` | KILLED（1 failed / 5 passed；「摘要行 24px 无圆角无 hover 底色，展开体纯缩进无引导线」） |
| M8 | `index.css` 容器查询阈值 `460px` → `400px`（460px 容器仍显示 chip 文案） | `npx playwright test e2e/composer.spec.ts -g 空白不发 --reporter=line` | KILLED（1 failed；460px 下 `model-label` 计算 `display: block` 而非 `none`） |
| M9 | `SettingsPanel` 根节点重新加 `p-1` | `npx vitest run tests/components/SidebarLayout.test.tsx` | KILLED（1 failed / 6 passed；「内容面不带第二层外框」） |
| M10 | `Dialog` 遮罩 `onMouseDown` 去掉 `event.preventDefault()`（点遮罩关闭不回焦） | `npx playwright test -c playwright.p15.config.ts e2e/permission-switch.spec.ts -g 设置浮窗 --reporter=line` | KILLED（1 failed；点遮罩关闭后 `settings-open` 未聚焦） |
| M11 | 权限 chip `title` 改为 `undefined` | `npx vitest run tests/components/Composer.test.tsx` | KILLED（1 failed / 11 passed；「权限与模型 chip 始终带全名 title」） |
| M12 | 子行 `ProcessRow` Esc 处理去掉 `event.stopPropagation()`（连环收起父轮） | `npx vitest run tests/components/TurnGroup.test.tsx` | KILLED（1 failed / 15 passed；「嵌套子行展开时 Esc 只收子行、回焦子行按钮，父轮保持展开」） |

结论：**12/12 全杀，无存活变异**。M10–M12 对应 UAT 复验后新增的三条缺口修复，均有判据守卫。还原后工作树回到基线（仅 `architecture-review-2026-12-12*.md` 未跟踪文件，与本 change 无关）。
