# shell-s4-history：design

## 1. 边界

纯壳改动：`shell/src/**` + `shell/index.css`（实为 `shell/src/index.css`）+ 测试。零 `src/`（Python）、零协议、零依赖。续聊只调既有 `POST /sessions/{id}/resume`；只读回放已由 S0/S3 实现，本 change 只补「从只读切到活会话」的状态迁移。

## 2. 楼层与接缝

- `core/time.ts`（新）：`relativeTime(iso, nowMs)` 纯函数，返回 `刚刚 / N 分钟前 / N 小时前 / N 天前`；`NaN` 或未来时间返回 `刚刚`。
- `runtime/controller.ts`：新增 `requestResume(sessionId): Promise<SessionEntry>`（`POST /sessions/{id}/resume`，无请求体）。
- `stores/app.ts`：
  - 新状态 `resuming: boolean`、`resumeError: string | null`。
  - `resumeSession(sessionId)`：非当前会话或正在 resume 时直接返回 `no-session`；调 `requestResume`；成功把该条 `SessionEntry` 替换进 `sessions`，置 `resuming=false`，再走 `startStream(sessionId)`（此时 `status !== "ended"`，走活流两段式）；`ApiError.code` 为 `SESSION_BUSY` / `SESSION_NOT_FOUND` 时返回对应枚举并写 `resumeError`，其余 code 写 `resumeError = "${code}: ${detail}"`；`UnauthorizedError` 复用现有 401 处理（回 token 弹窗）。
  - `selectSession` 清 `resumeError` 与 `resuming`。
- `components/Composer.tsx`：`ended` 分支的只读条加「继续此会话」按钮（`data-testid="composer-resume"`）、`resuming` 时禁用并显示「正在恢复…」、`resumeError` 用红字显示。
- `components/SessionCanvas.tsx`：会话头加「只读回放」徽标（`data-testid="readonly-badge"`，仅 `status === "ended"`）。
- `components/SessionSidebar.tsx`：每项补 `turns` 徽标与 `relativeTime`，标题 `title`；加载态「正在加载会话…」。
- `App.tsx`：响应式骨架——`sidebarOpen` 本地状态 + 两个覆盖层遮罩；`<main>` 顶部窄屏「会话」按钮。
- `components/RightRail.tsx`：`open` 时加 `max-[999px]:absolute` 抽屉类。
- `src/index.css`：对比度 token 调整、`:focus-visible` 环。
- 5 处输入控件的 `outline-none` 移除（改由全局焦点环接管）。

## 3. 语义与形状

### 3.1 resume 契约

- 请求：`POST /sessions/{id}/resume`，无体；鉴权同其余端点。
- 成功：200 + `SessionEntry`（`status: "idle"`）。壳以响应替换列表项，不依赖轮询。
- 失败：`Failure` → 现有错误信封 `{code, detail}`；壳按 `code` 分类，**文案必须显式**：
  - `SESSION_BUSY` → 「会话仍在运行，无法恢复」；
  - `SESSION_NOT_FOUND` → 「宿主里找不到这个会话」；
  - 其它 → `${code}: ${detail}`。
- 成功后的连接：与「打开一个 idle 会话」完全同路径（`loadSnapshot` → `connectLiveSession`），不对 resume 特化。

### 3.2 只读态

- 判定唯一来源：`sessions.find(id).status === "ended"`（与 S0 一致）。
- 只读期间 composer 的 textarea 仍 `disabled`，发送/停止按钮不出现；「继续此会话」是唯一主动作。
- 回放完成横幅（`stream-end` 的「回放完成」）保留。

### 3.3 列表项

- `turns` 徽标：`turns > 0` 显示 `{turns} 轮`，0 省略。
- 时间：`created_at` 的相对时间；无 `nowMs` 刷新时只在渲染时计算（不引第二计时器）。
- 状态点三态不变；待决琥珀态无数据源，不实现。

### 3.4 响应式断点（PRD §4.1）

- `max-width: 999px`：右栏展开时 `position: absolute; inset-block: 0; right: 0; width: 20rem; z-index: 30; box-shadow`，覆盖在中栏上；出现全屏遮罩（`bg-black/40`），点击关闭。收起态仍是 40px 占位条。
- `max-width: 719px`：左栏默认 `display: none`；中栏顶部出现「会话」按钮，点击后左栏以 `fixed; inset-block: 0; left: 0; width: 15rem; z-index: 30` 覆盖，带遮罩。
- ≥ 断点时类名不生效，DOM 与现状一致（侧栏常显、右栏占位）。
- 不用 JS 监听视口；只用带 `max-[…]` 变体的类与两份遮罩。遮罩是 `<button aria-label="关闭…">`，可键盘关闭。

### 3.5 对比度与焦点

- 暗色：`--n-500: 140 140 140`（对 `#0a0a0a` ≈ 5.9:1）、`--n-600: 122 122 122`（≈ 4.6:1）。
- 浅色：`--n-600: 102 102 102`（对白 ≈ 5.7:1）；`--n-500` 保持 82（7.8:1）。
- 其余 token 不动，避免整体观感漂移。
- `:where(button, a, input, textarea, select, [tabindex]):focus-visible { outline: 2px solid rgb(var(--n-400)); outline-offset: 1px; }`；`--n-400` 两主题分别对背景 ≥ 3:1（非文本对比）。
- 围栏调试 chip：`bg-neutral-900 text-neutral-100`（两主题均中性对调，≥ 12:1）。

### 3.6 点击目标

- 会话项 `py-1`（20→28px 高）；会话关闭按钮 `py-0.5`（20→24px）；记忆切换 `py-1`（22→28px）；计量切换 `py-0.5`（16→24px）。纯展示徽标（`message-source`、`chip-*`）不放大，避免正文行高漂移。

## 4. 测试与门禁

- vitest：`core/time` 相对时间、store `resumeSession` 四类结果（busy/not-found/成功/网络）、`sessions` 条目替换、成功后走活流路径、`selectSession` 清错误；`tests/theme-contrast.test.ts` 读 `src/index.css` 断言两主题 `--n-500/600` 对 `--n-950` 的对比度 ≥ 4.5。
- RTL：Composer 只读条（按钮、禁用、错误、resuming）、SessionCanvas 只读徽标、Sidebar turns/时间/加载态。
- Playwright：ended 会话 → 点「继续此会话」→ mock `/resume` 200 → composer 恢复可输入、列表状态转 idle、发出消息后流式到达；`/resume` 409/404 的文案；375/900 视口下中栏宽度 ≥ 280px、左栏默认隐藏/可打开、右栏展开不挤压中栏；两主题焦点环存在。
- 门禁不变：`npx vitest run`、`npm run typecheck`、`bash scripts/shell-gates.sh`。

## 5. 不新增的机制

- 不加视图切换动画、不加 `matchMedia` 监听、不加新 store 切片来镜像 `sessions`、不在组件里直接 fetch。
