# Tasks

## 1. 纯函数与时钟（先红后绿，各自一提交）

- [ ] 1.1 写 `tests/elapsed.test.ts`：`formatElapsed(0) === "1s"`、`999ms → "1s"`、`12_400ms → "13s"`、无前导零、负值夹 0；先红
- [ ] 1.2 实现 `src/core/elapsed.ts`（向上取整到秒、1s 下限）；转绿
- [ ] 1.3 写 `tests/clock.test.ts`：`visibilityState === "hidden"` 时 3 秒零 `onTick`、切回 `visible` 后恢复、`stop()` 后停止；先红
- [ ] 1.4 改 `src/runtime/clock.ts`：隐藏时跳过 tick；转绿
- [ ] 1.5 写 `tests/phase-clock.test.tsx`：`key` 由 `"awaiting:5"` 变 `"retry:5"`（seq 不变）时重锚、`nowMs` 推进不改锚点、`null` 返 `null`；先红
- [ ] 1.6 实现 `src/runtime/phase-clock.ts`（`usePhaseClock(key, nowMs)`，键为 `phase:seq`）；转绿

## 2. 点阵木棉

- [ ] 2.1 写 `tests/components/KapokIcon.test.tsx`：六条 `clipPath` `path` 的 `d` 与 `docs/kapok-dot-icon.svg` 逐字相等、静态层 `opacity=0.35`、高亮层仅 `running` 时出现且 `opacity=0.85` 与 `className` 含 `kapok-sweep`、`data-running` 反映 prop、全层 `aria-hidden`、两实例 id 不同；先红
- [ ] 2.2 实现 `src/components/KapokIcon.tsx`（六段路径 + `pattern` 逐字照抄、`useId()` 隔离、两层）；转绿

## 3. 状态行

- [ ] 3.1 写 `tests/components/StatusRow.test.tsx`：静默行无 `border*`/`rounded` 类、容器含 `text-fg-muted`、`status-text` 带 `aria-live="polite"`、`status-elapsed` 与 `···` 均 `aria-hidden`、时长文案 `· {n}s`、detail 截断、`awaiting` 相位 10s/30s 提示中性色、`retry` 相位整行文本匹配 `/^正在重试（第 \d+ 次）\s*· \d+s\s*···$/` 且行内只有一个计时节点、图标 `data-running="true"`；`attempt-row` 的琥珀回归断言放 `SessionCanvas.test.tsx`；**不断颜色**（jsdom 无 CSS）；先红
- [ ] 3.2 重写 `src/components/StatusRow.tsx`（图标 + 文案 + 时长 + `···` + detail + 提示；props 收缩为 `view` + `nowMs`，内部用 `usePhaseClock("phase:seq")`）；改 `SessionCanvas`：停传 `sinceMs`（清掉孤儿 `phaseRecord`），并只在 `phase.phase` 为 `awaiting` / `retry` 时渲染 `StatusRow`；转绿（含六种非白名单相位的 records 断言）

## 4. 扫光 CSS

- [ ] 4.1 写 `tests/status-shimmer.test.ts`：三个类与两个 keyframes 存在、`1.6s linear infinite`、渐变端点只引用 `--fg-muted` / `--fg-secondary`（无十六进制、无 `--a-*` / `--r-*`）、reduced-motion 三处退化齐全、两端对 `--surface` 两主题对比度 ≥ 4.5（复用 tokens 解析器）；先红
- [ ] 4.2 在 `src/index.css` 加 `.status-shimmer` / `.icon-sweep` / `.kapok-sweep`、两个 keyframes 与 `prefers-reduced-motion` 退化；转绿（`tests/tokens.test.ts` 仍绿）

## 5. 过程行图标三态与文案

- [ ] 5.1 `tests/components/ProcessRow.test.tsx` 追加：`sweepIcon` 时图标槽带 `icon-sweep`、默认不带、不影响 hover/展开/动作按钮；先红 → `ProcessRow` 增 `sweepIcon` prop（`running` 不叫这个名，避免与木棉混用）转绿
- [ ] 5.2 `ReasoningRow`：图标槽放 `<KapokIcon running={running} />` 且不传 `sweepIcon`；运行中文案 `正在思考 · {n}s···`，定稿 `已深度思考`；新增 `nowMs` prop 并改 `SessionCanvas:336` 的调用；更新既有断言（含 `aria-live` 只覆盖状态词、图标槽不含 `icon-sweep`）；既有跟随与 141px 判据不降覆盖
- [ ] 5.3 `ToolRow`：把 `card.status === "running"` 作为 `sweepIcon`；断言运行中图标槽带 `icon-sweep`、`ok` / `failed` 不带

## 6. 浏览器判据与门禁

- [ ] 6.1 写 `e2e/v2-status.spec.ts`：先量运行态（四边 `0px`、`boxShadow: none`、透明底、高度 `[32, 72]`、图标 16×16 且 `data-running="true"`、`background-clip` 含 `text`、`animation-duration: 1.6s`、`linear`、`infinite`、`kapok-sweep` 的 `maskImage` 含 `linear-gradient`、图标与容器 `color` 等于解析后的 `--fg-muted`）；再 `emulateMedia({ reducedMotion: "reduce" })` 断 `animation-name: none`、`···` 仍在、`kapok-sweep` 的 `display === "none"`；再断重试成功后 `status-row` 为 0、`retry-row` 出现且 `animationName === "none"`；最后断助手正文与行内动作按钮 `animationName === "none"` 且 `backgroundClip` 不含 `text`
- [ ] 6.2 `cd shell && npm run build && npx vitest run && npm run typecheck && SHELL_GATES_SKIP_INSTALL=1 bash scripts/shell-gates.sh` 全绿；跑 `e2e/v2-status.spec.ts` 与既有 E2E 回归

## 7. 收尾

- [ ] 7.1 真实端点验收（host + web，真实会话里看扫光与木棉，记录 `docs/verification/shell-v2-status-visuals-real-endpoint.md`）
- [ ] 7.2 UAT 验收（独立代理跑与独立判决；场次手册 `docs/verification/shell-v2-status-visuals-uat.md` 已在 propose 立骨架）
- [ ] 7.3 变异测试一轮（记录 `docs/verification/shell-v2-status-visuals-mutation.md`）
- [ ] 7.4 Learning Gate
