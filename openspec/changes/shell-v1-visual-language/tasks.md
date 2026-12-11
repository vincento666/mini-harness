# Tasks

## 1. 语义 token 与字体基线

- [x] 1.1 写 `tests/tokens.test.ts`：两主题八个语义 token 存在、`--surface`/`--fg` 解析值等于 `--n-950`/`--n-100`、`fg-muted/on-surface`、`fg-muted/on-hover`、`fg-secondary/on-surface` ≥ 4.5、`surface-hover ≠ surface`、字体栈声明且 `body` 引用；先红
- [x] 1.2 `index.css` 增语义 token（能别名则 `var(--n-*)`）+ `body` 改取 `--surface`/`--fg` + 字体栈 + 抗锯齿；`tailwind.config.js` 暴露 `surface*` / `line*` / `fg*`；转绿

## 2. ProcessRow

- [x] 2.1 写 `tests/components/ProcessRow.test.tsx`：收起不渲染展开体、`aria-expanded`、点行展开、动作按钮不展开、Esc 收起回焦、`data-*` 透传、`collapsible={false}` 无 disclosure/chevron/region；先红
- [x] 2.2 实现 `src/components/ProcessRow.tsx`（覆盖层按钮 + 32px + 6px 圆角 + 容器 hover + chevron 旋转 + 24px 引导线展开体 + `-surface`/`-summary` 测量锚点 + 静态形态）；转绿

## 3. 三处迁移

- [x] 3.1 `ReasoningRow` 改用 `ProcessRow`（保留三段式跟随、`aria-live`、141px 上限、既有锚点），既有测试转绿
- [x] 3.2 `ToolRow` 改用 `ProcessRow`（图标槽、ghost 动作按钮、展开体去 `border-t`、新增 `data-expanded` 与 `aria-expanded` 同步），既有测试转绿
- [ ] 3.3 `SessionCanvas` 的 `TaskSummaryRow` 改用 `ProcessRow`（`collapsible` 两形态、统计留摘要行 + `task-stats`/`task-timing` 锚点）；把 `SessionCanvas.test.tsx` 两处 `fireEvent.click(getByTestId("task-summary"))` 改为点行内 `button[aria-expanded]`，静态形态断言改为「无 `button[aria-expanded]`」，不降覆盖

## 4. 正文与单行状态

- [ ] 4.1 助手正文去卡片、用户消息改 `surface-raised`；「来源」改 ghost
- [ ] 4.2 `retry-row` / `attempt-row` / `command-result` 去边框（琥珀文字保留）；补 RTL 断言（含 `fence-card` 仍有边框类）

## 5. 浏览器几何判据

- [ ] 5.1 写 `e2e/v1-visual.spec.ts`：32–36px、无边框、无阴影、6px 圆角、静置透明、hover 只改容器底与摘要色（含「悬停展开体不提亮摘要」反向断言）、展开体 1px 引导线 + 24px 缩进 + 无圆角、chevron 90°（`poll`）、reduced-motion `0s`、助手正文透明、动作按钮 ≥24px 且不展开
- [ ] 5.2 跑 `npx vitest run`、`npm run typecheck`、`bash scripts/shell-gates.sh` 全绿；跑 `e2e/v1-visual.spec.ts` 绿

## 6. 收尾

- [ ] 6.1 真实端点验收（拉起 host + web，真实 OpenRouter 会话里看过程行与正文）
- [ ] 6.2 UAT 验收（独立代理跑与独立判决，非实现者；场次手册 `docs/verification/shell-v1-visual-language-uat.md` 已在 propose 立骨架）
- [ ] 6.3 变异测试一轮（记录 `docs/verification/shell-v1-visual-language-mutation.md`）
- [ ] 6.4 Learning Gate
