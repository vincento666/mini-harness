# Tasks

壳测试三层（vitest core/runtime、组件 RTL、Playwright E2E）；**不新增 Python 缝、不改 `src/`、不新增运行时依赖**。先红后绿，一次提交只覆盖同一 seam 上相邻的 1–2 个 task。

## 1. 主题对比度与可达性（审计 U1/U2/U3/U5）

- [x] 1.1 判据：从 `src/index.css` 解析两套 `--n-*`，断言 `--n-500`（暗色）与 `--n-600`（两套）对各自 `--n-950` 的对比度 ≥ 4.5；当前值必红（`shell/tests/theme-contrast.test.ts`）
- [x] 1.2 调整暗色 `--n-500: 140`、`--n-600: 122`，浅色 `--n-600: 102`，到 1.1 绿
- [x] 1.3 判据：围栏卡 `showCodes=true` 时 chip 使用中性对调配色、`showCodes=false` 不渲染（RTL）；全局 `:focus-visible` 环存在且 5 处输入不再 `outline-none`（静态断言）
- [x] 1.4 实现 chip 配色、`:focus-visible` 规则、移除输入 `outline-none`，到 1.3 绿

## 2. 列表信息（审计 U7/U10）

- [x] 2.1 判据：`relativeTime` 的刚刚/分钟/小时/天与坏值回落（vitest，`shell/tests/core/time.test.ts`）
- [x] 2.2 实现 `core/time.ts`，到 2.1 绿
- [x] 2.3 判据：会话项显示 `turns` 徽标（0 省略）与相对时间、标题 `title`；加载中显示「正在加载会话…」（RTL）
- [x] 2.4 实现 SessionSidebar 信息与加载态，到 2.3 绿

## 3. 只读回放与续聊（S4 本体，审计 U8）

- [x] 3.1 判据：`resumeSession` 成功替换列表条目为 idle 并重开活流；`SESSION_BUSY`/`SESSION_NOT_FOUND`/其它分别返回 busy/not-found/error 且 `resumeError` 明确；`selectSession` 清错误；resuming 期间不重复请求（vitest，`shell/tests/stores/app.test.ts`）
- [x] 3.2 实现 `runtime/controller.requestResume` 与 store 状态/动作，到 3.1 绿
- [x] 3.3 判据：ended 会话 composer 显示「继续此会话」、resuming 禁用、错误红字；会话头显示「只读回放」徽标（RTL）
- [x] 3.4 实现 Composer 只读条与会话头徽标，到 3.3 绿

## 4. 响应式底线（审计 U4/U6）

- [x] 4.1 判据：<720px 左栏默认不可见、点「会话」后可见、遮罩可关；<1000px 右栏展开覆盖中栏（中栏宽度不变）；≥ 断点 DOM 与现状一致（Playwright 375/900/1440 三视口）
- [x] 4.2 实现 App 覆盖层、SessionSidebar/RightRail 断点类，到 4.1 绿
- [x] 4.3 判据：会话项/关闭/记忆/计量切换行命中区 ≥ 24px（Playwright 量 `getBoundingClientRect`）
- [x] 4.4 实现内边距调整，到 4.3 绿

## 5. E2E 与门禁

- [x] 5.1 判据：ended 会话 → 点「继续此会话」→ mock `/resume` 200 → composer 可输入、发消息后流式到达（且不再请求 `/history/events`）；失败按 **code** 断言文案（`SESSION_BUSY` / `SESSION_NOT_FOUND` / `WORKSPACE_MISSING`）；两主题焦点环 2px（Playwright）
- [x] 5.2 补齐 E2E 与 mock 端点，到 5.1 绿；`npx vitest run`、`npm run typecheck`、`bash scripts/shell-gates.sh` 全绿

## 6. 收尾（固定四项）

- [ ] 6.1 真实端点验收（真实 host + 真实模型：回放 ended 会话 → 继续此会话 → 续聊一轮；375/900 视口；两主题对比度采样；记录 `docs/verification/shell-s4-history-real-endpoint.md`）
- [ ] 6.2 UAT 验收（独立代理跑与独立判决，非实现者；场次手册 `docs/verification/shell-s4-history-uat.md` 在 propose 时立骨架；需人的场次先问）
- [ ] 6.3 变异测试一轮（记录 `docs/verification/shell-s4-history-mutation.md`；覆盖验证契约坏法清单 7 条）
- [ ] 6.4 Learning Gate（教训写 `docs/lessons.md` 收件箱；可执行项带执行器，判断类一进一出）
